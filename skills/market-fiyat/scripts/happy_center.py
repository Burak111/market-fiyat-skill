"""Happy Center toplayıcısı (happycenter.com.tr, sunucuda oluşturulan HTML).

Giriş ya da şube seçimi gerekmez; liste sayfaları "Mağaza Fiyatı"nı gösterir.
Sitede indirim öncesi fiyat yok; kampanyalar ürün adında yazar ("3 Al 2 Öde").

Kullanım:
    python happy_center.py            # tüm katalog (~350 sayfa)
    python happy_center.py --limit 1  # test: her alt kategoriden 1 sayfa

Çıktı: data/raw/happy_YYYY-MM-DD.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.happycenter.com.tr"
HEADERS = {"User-Agent": "Mozilla/5.0 (kisisel fiyat karsilastirma)"}
DELAY_S = 1.0
MAX_PAGES = 300
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ortak import RAW  # noqa: E402  (veri klasörü)

# İkinci seviye kategoriler (ana sayfadaki menüden, 22.11.2026).
CATEGORIES = [
    "Taze_Ürünler/Manav",
    "Taze_Ürünler/Kasap_-_Şarküter_-_Açık_Bakliyat",
    "Taze_Ürünler/Sütlük_Grubu",
    "Taze_Ürünler/Kahvaltılık",
    "Taze_Ürünler/Yoğurt_-_Dondurma",
    "Kuru_Gıda/Çay_-_Şeker_-_Bakliyat_-_Un_-_Makarna",
    "Kuru_Gıda/Çorba_-_Sıvı_Yağlar_-_Margarin",
    "Kuru_Gıda/Atıştırmalık",
    "Kuru_Gıda/Konserve_-_Soslar_-_Unlu_Mamüller",
    "Kuru_Gıda/İçecek_Grubu",
    "Gıda_Dışı/Temizlik",
    "Gıda_Dışı/Temizlik_Yardımcıları",
    "Gıda_Dışı/Kozmetik",
    "Gıda_Dışı/Hijyen_Bezleri_-_Bebe_Ürünleri",
    "Gıda_Dışı/Tekstil_-_Kitap_-_Pet_-_Oyuncak",
]

FIELDS = [
    "urun_id", "urun_adi", "miktar", "kategori", "alt_kategori", "market", "fiyat",
    "birim_fiyat", "birim", "satis_birimi", "kampanya", "veri_zamani", "url", "gorsel",
]

CARD_RE = re.compile(
    r'class="artiSimgesi"[^>]*urun-id="(?P<id>\d+)".*?'
    r'<div class="price">.*?<a href="(?P<url>[^"]+)">(?P<price>[\d.,]+)</a>.*?'
    r'<img id="thumb-\d+" src="(?P<img>[^"]*)"[^>]*title="(?P<name>[^"]*)".*?'
    r'class="addToCart"[^>]*birim="(?P<birim>\d)"',
    re.S,
)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import parse_size  # noqa: E402  (ortak gramaj okuyucu)
# "%2,5 Yağlı" gibi içerik oranlarını kampanya saymamak için yüzde ifadeleri dışarıda.
PROMO_RE = re.compile(r"\b\d+\s*Al\s*\d+\s*Öde\b|\bİndirim\w*\b|\bHediye\w*\b", re.I)


def fetch(path: str, retries: int = 3) -> str | None:
    url = BASE + urllib.parse.quote(path, safe="/?=&")
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
                return r.read().decode("utf-8", "ignore")
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    return None


def parse_price(txt: str) -> float:
    return float(txt.replace(".", "").replace(",", "."))


def to_row(m: re.Match, cat_path: str, now: str) -> dict:
    name = html.unescape(m["name"]).strip()
    price = parse_price(m["price"])
    birim = "kg" if m["birim"] == "2" else "adet"
    size_txt, unit_price, unit = "", None, ""
    if birim == "kg":  # tartılı ürün: fiyat 1 kg için
        size_txt, unit_price, unit = "1 kg", price, "TL/kg"
    else:
        txt, q, b = parse_size(name)
        if q:
            size_txt, unit_price, unit = txt, round(price / q, 2), f"TL/{b}"
    top, sub = cat_path.split("/", 1)
    promo = PROMO_RE.search(name)
    return {
        "urun_id": m["id"],
        "urun_adi": name,
        "miktar": size_txt,
        "kategori": top.replace("_", " "),
        "alt_kategori": sub.replace("_", " "),
        "market": "happy_center",
        "fiyat": price,
        "birim_fiyat": unit_price if unit_price is not None else "",
        "birim": unit,
        "satis_birimi": birim,
        "kampanya": promo.group(0) if promo else "",
        "veri_zamani": now,
        "url": BASE + m["url"],
        "gorsel": m["img"],
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Test için kategori başına en fazla N sayfa")
    args = ap.parse_args()

    now = dt.datetime.now().strftime("%d.%m.%Y %H:%M")
    rows: dict[str, dict] = {}
    for cat in CATEGORIES:
        page, before = 1, len(rows)
        while page <= (args.limit or MAX_PAGES):
            s = fetch(f"/{cat}?page={page}")
            time.sleep(DELAY_S)
            if not s:
                print(f"  ! {cat} sayfa {page} alınamadı", file=sys.stderr)
                break
            found = [m for m in CARD_RE.finditer(s)]
            new = [m for m in found if m["id"] not in rows]
            if not found or not new:  # son sayfayı geçince site aynı/boş sayfa döner
                break
            for m in new:
                rows[m["id"]] = to_row(m, cat, now)
            page += 1
        print(f"  {cat}: {page - 1} sayfa, {len(rows) - before} ürün (toplam {len(rows)})")

    out_dir = RAW
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"happy_{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows.values())
    print(f"Bitti: {len(rows)} ürün -> {out}")


if __name__ == "__main__":
    main()
