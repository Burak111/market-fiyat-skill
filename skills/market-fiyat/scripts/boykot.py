"""boykot.co boykot listesini indirir (yalnızca hatırlatma amaçlı).

Ana sayfadaki tüm kategori sayfalarını (/c/...) okuyup marka adı, sayfa kısaltması
ve kısa açıklamayı kaydeder. Bir markanın gerekçesini `reason(slug)` ile marka
sayfasından (/d/...) okur ve data/kalite/boykot_gerekce.json dosyasında saklar.

Kullanım:  python boykot.py
Çıktı:     <veri klasörü>/data/kalite/boykot_YYYY-MM-DD.csv
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://www.boykot.co"
HEADERS = {"User-Agent": "Mozilla/5.0 (kisisel fiyat karsilastirma)"}
DELAY_S = 1.0
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ortak import KALITE  # noqa: E402
CACHE = KALITE / "boykot_gerekce.json"

ROW_RE = re.compile(
    r'<h6[^>]*>\s*<a href="https://www\.boykot\.co/d/(?P<slug>[^"]+)">(?P<name>.*?)</a>\s*</h6>\s*'
    r'(?:<p[^>]*>(?P<desc>.*?)</p>)?', re.S)


def fetch(path: str, retries: int = 3) -> str | None:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=HEADERS), timeout=40) as r:
                return r.read().decode("utf-8", "ignore")
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    return None


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def reason(slug: str) -> str:
    """Marka sayfasındaki gerekçenin ilk cümleleri (önbellekli)."""
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if slug in cache:
        return cache[slug]
    s = fetch(f"/d/{slug}", retries=1) or ""  # site kapalıysa uzun beklemesin
    time.sleep(DELAY_S)
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    lines = [clean(x) for x in re.split(r"<[^>]+>", text)]
    lines = [x for x in lines if x]
    out = ""
    for i, x in enumerate(lines):
        if "destekliyor mu?" in x:
            body = []
            for y in lines[i + 1:]:
                if y.startswith(("Boykot ediliyor mu?", "Alternatif", "http")):
                    break
                body.append(y)
            out = " ".join(body)
            break
    out = re.sub(r"https?://\S+", "", out).strip()
    if len(out) > 300:
        out = out[:300].rsplit(" ", 1)[0] + "…"
    if out:  # yalnızca başarılı okumayı önbelleğe yaz
        cache[slug] = out
        KALITE.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _norm(s: str) -> str:
    s = (s or "").replace("İ", "i").replace("I", "ı").casefold()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


class Matcher:
    """Ürünü boykot listesindeki markalarla eşleştirir.

    Kural (yanlış alarmı az tutmak için): ürünün marka alanı listedeki markaya eşitse
    ya da ürün adı o marka adıyla başlıyorsa eşleşir. Ör. "Ülker Çubuk Kraker" -> Ülker.
    """

    # Market rafındaki ürünlerle ilgisi olmayan kategoriler: "Mango" (giyim) meyve mangoyu,
    # "Galaxy" teknoloji ürünlerini yakalamasın diye ürün eşleştirmesinde kullanılmaz.
    SKIP_CATS = ("Giyim", "Moda", "Lüks", "Teknoloji", "Otomotiv", "Finans", "Sigorta", "Konaklama",
                 "Medya", "Enerji", "İşletme", "Süpermarket")
    # Aynı adı taşıyan farklı ürünler için ek koşul (ürün adında geçmeli).
    REQUIRE = {"damak": "çikolata", "galaxy": "çikolata", "max": r"(?!)"}

    def __init__(self, csv_path: Path | None = None):
        p = csv_path or (sorted(KALITE.glob("boykot_2*.csv")) or [None])[-1]
        self.brands: dict[str, dict] = {}   # tüm markalar (market zincirleri dahil)
        self.products: dict[str, dict] = {}  # ürün eşleştirmesinde kullanılanlar
        if p:
            for r in csv.DictReader(p.open(encoding="utf-8-sig")):
                k = _norm(r["marka"])
                if len(k) < 3:
                    continue
                self.brands.setdefault(k, r)
                if not r["kategori"].startswith(self.SKIP_CATS):
                    self.products.setdefault(k, r)
        self._sorted = sorted(self.products, key=len, reverse=True)

    # Üretici firma adı -> boykot.co'daki marka (gerekçelerde geçen sahiplik ilişkileri).
    PRODUCERS = {"akgida": "içim", "ak gida": "içim", "ak gıda": "içim", "danone": "danone", "tikveşli": "danone",
                 "ülker": "ülker", "yıldız holding": "ülker", "pladis": "ülker", "ana gıda": "komili",
                 "nestle": "nestle", "nestlé": "nestle", "unilever": "unilever grup", "procter": "fairy",
                 "henkel": "pril", "mondelez": "kent", "ferrero": "ferrero", "pepsico": "pepsi",
                 "coca cola": "coca cola"}

    def find_producer(self, producer: str) -> dict | None:
        """Özel markalı ürünün üreticisi, listedeki bir markanın şirketi mi?"""
        flat = lambda s: _norm(s).replace("ı", "i")  # "AKGIDA" büyük harfle yazılıyor: ı/i farkını yok say
        n = flat(producer)
        for key, brand in self.PRODUCERS.items():
            if flat(key) in n and brand in self.brands:
                return self.brands[brand]
        return None

    def find(self, product: str, brand: str = "") -> dict | None:
        b, n = _norm(brand), _norm(product)
        for k in ([b] if b in self.products else []) + [k for k in self._sorted if n == k or n.startswith(k + " ")]:
            need = self.REQUIRE.get(k)
            if need and not re.search(need, n):
                continue
            return self.products[k]
        return None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    home = fetch("/") or ""
    cats = sorted(set(re.findall(r'href="https://www\.boykot\.co/c/([^"]+)"', home)))
    rows, seen = [], set()
    for c in cats:
        s = fetch(f"/c/{c}") or ""
        time.sleep(DELAY_S)
        title = clean((re.search(r"<title>(.*?)</title>", s, re.S) or [None, c])[1]).split(" - ")[0]
        n = 0
        for m in ROW_RE.finditer(s):
            key = (m["slug"], c)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"marka": clean(m["name"]), "slug": m["slug"], "aciklama": clean(m["desc"] or ""),
                         "kategori": title, "kategori_slug": c, "url": f"{BASE}/d/{m['slug']}"})
            n += 1
        print(f"  {c}: {n} marka")
    KALITE.mkdir(parents=True, exist_ok=True)
    out = KALITE / f"boykot_{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["marka", "slug", "aciklama", "kategori", "kategori_slug", "url"])
        w.writeheader()
        w.writerows(rows)
    print(f"Bitti: {len({r['slug'] for r in rows})} marka ({len(rows)} satır) -> {out}")


if __name__ == "__main__":
    main()
