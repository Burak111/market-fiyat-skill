"""Alışveriş listesi için market karşılaştırması ve sepet önerisi.

Liste bir JSON dosyasıdır (örnek: ../references/ornek_liste.json). Her kalem:
    {"ad": "Labne", "miktar": 400, "birim": "g",          # g, kg, ml, L, adet
     "ara": "labne", "haric": "poğaça|börek",            # ürün adında aranacak / dışlanacak (regex)
     "icerik": "fındık"}                                 # isteğe bağlı: içindekilerde yüzdesi aranacak madde
     "kalite": true}                                     # isteğe bağlı: kaliteye duyarlı kalem (ana marketten alınır)

Kullanım:  python oneri.py liste.json [--cikti KLASOR] [--ana-market Migros]
Çıktı:     ekrana özet + <çıktı klasörü>/<liste>_<tarih>.md (varsayılan <veri klasörü>/oneriler/)
"""
from __future__ import annotations

import datetime as dt
import itertools
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import excel as bx  # noqa: E402
from boykot import Matcher, reason  # noqa: E402
from ortak import KLASOR, ayarlar  # noqa: E402
from units import parse_size  # noqa: E402

AYAR = ayarlar()
MARKETS = AYAR["marketler"]
BOYKOT = AYAR["boykot_hatirlatmasi"]
TO_BASE = {"g": ("kg", 0.001), "kg": ("kg", 1), "ml": ("L", 0.001), "L": ("L", 1), "adet": ("adet", 1)}
CHAIN_BOYKOT = {"A101": "a101", "BİM": "bim", "ŞOK": "şok", "CarrefourSA": "carrefour"}


def low(s: str) -> str:
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def count_from_name(name: str) -> int | None:
    m = re.search(r"(\d+)\s*['’]?\s*(li|lı|lu|lü|adet)\b", low(name))
    return int(m.group(1)) if m else None


def load_rows() -> list[dict]:
    rows = []
    for pat, fn in [("marketfiyati_*.csv", bx.rows_marketfiyati), ("mopas_*.csv", bx.rows_mopas),
                    ("file_*.csv", bx.rows_file), ("happy_*.csv", bx.rows_happy)]:
        p = bx.latest(pat)
        if p:
            rows += list(fn(p))
    seen, out = set(), []
    for r in rows:
        k = (r["Market"], r["Ürün"], r["Fiyat (TL)"])
        if k not in seen and r["Fiyat (TL)"]:
            seen.add(k)
            out.append(r)
    return [r for r in out if r["Market"] in MARKETS]


def pkg_qty(r: dict, base: str) -> float | None:
    """Paketteki miktar (temel birimde). Adet için ürün adındaki sayıdan."""
    if base == "adet":
        return count_from_name(r["Ürün"]) or (1 if r["Birim"] == "adet" else None)
    up, u = r["Birim Fiyat (TL)"], r["Birim"]
    if up and u == base and r["Fiyat (TL)"]:
        return r["Fiyat (TL)"] / up
    q = parse_size(r["Ürün"])
    return q[1] if q[2] == base else None


def ingredient_pct(text: str, key: str) -> str:
    if not text or not key:
        return ""
    m = re.search(rf"{key}[^(%]{{0,40}}\(?\s*%\s*(\d+(?:[.,]\d+)?)", low(text))
    if not m:
        m = re.search(rf"%\s*(\d+(?:[.,]\d+)?)\s*{key}", low(text))
    return f"%{m.group(1)}" if m else ""


def main(list_path: str, out_dir: str | None = None, ana: str | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    items = json.loads(Path(list_path).read_text(encoding="utf-8"))
    rows = load_rows()
    if not rows:
        sys.exit(f"Fiyat verisi yok ({KLASOR / 'data' / 'raw'}). Önce topla.py ile fiyatları toplayın.")
    boy = Matcher() if BOYKOT else None
    today = dt.date.today().isoformat()

    best: dict[str, dict[str, dict]] = {}       # kalem -> market -> en iyi aday
    details: dict[str, list[dict]] = {}
    for it in items:
        base, k = TO_BASE[it["birim"]]
        need = it["miktar"] * k
        inc, exc = re.compile(it["ara"], re.I), re.compile(it["haric"], re.I) if it.get("haric") else None
        cands = []
        for r in rows:
            n = low(r["Ürün"])
            if not inc.search(n) or (exc and exc.search(n)):
                continue
            q = pkg_qty(r, base)
            if not q or q <= 0 or q > need * 2.5:  # ihtiyacın 2,5 katından büyük paketleri önerme
                continue
            n_pkg = max(1, round(need / q))
            hit = boy.find(r["Ürün"], r["Marka"] or "") if boy else None
            prod_hit = None if hit or not boy else (boy.find_producer(r.get("Üretici") or "") if r.get("Üretici") else None)
            # Tutar = ihtiyaç kadar miktarın bedeli (birim fiyat × ihtiyaç): farklı paket boyları adil karşılaştırılsın.
            cands.append({**r, "paket": q, "adet_paket": n_pkg, "tutar": round(r["Fiyat (TL)"] / q * need, 2),
                          "birim_tl": r["Fiyat (TL)"] / q, "boykot": hit, "uretici_boykot": prod_hit,
                          "icerik_yuzde": ingredient_pct(r.get("İçindekiler", ""), it.get("icerik", ""))})
        cands.sort(key=lambda c: c["birim_tl"])
        details[it["ad"]] = cands
        per = {}
        for c in cands:
            per.setdefault(c["Market"], c)  # her marketin en ucuz (birim) adayı
        best[it["ad"]] = per

    names = [it["ad"] for it in items]

    quality = {it["ad"] for it in items if it.get("kalite")}
    # Ana market: kullanıcının alışverişin çoğunu yaptığı yer. Seçilmemişse listeyi en çok karşılayan market.
    ana_arg = ana
    ana = ana or AYAR["ana_market"]
    if ana not in MARKETS:
        ana = max(MARKETS, key=lambda m: (sum(1 for n in names if m in best[n]),
                                           -sum(best[n][m]["tutar"] for n in names if m in best[n])))

    def basket(markets: tuple[str, ...], keep_file_quality: bool = False):
        """keep_file_quality: kaliteye duyarlı kalemler ana markette varsa oradan alınır."""
        total, picks, missing = 0.0, {}, []
        for n in names:
            opts = [best[n][m] for m in markets if m in best[n]]
            if not opts:
                missing.append(n)
                continue
            if keep_file_quality and n in quality and ana in best[n] and ana in markets:
                c = best[n][ana]
            else:
                c = min(opts, key=lambda c: c["tutar"])
            picks[n] = c
            total += c["tutar"]
        return total, picks, missing

    file_total, file_picks, file_missing = basket((ana,))
    covered = [n for n in names if n not in file_missing]
    # İki market: ana marketin bulunduğu ürünlerde karşılaştırma adil olsun diye aynı kalemler üzerinden
    pairs = []
    for a, b in itertools.combinations(MARKETS, 2):
        t, p, miss = basket((a, b))
        t_cov = sum(p[n]["tutar"] for n in covered if n in p)
        pairs.append((len(miss), t, a, b, p, miss, t_cov))
    pairs.sort(key=lambda x: (x[0], x[1]))
    best_pair = pairs[0]
    file_pairs = sorted([x for x in pairs if ana in (x[2], x[3])], key=lambda x: (x[0], x[1]))
    best_file_pair = file_pairs[0]
    # Önerilen: ana market + bir market, kaliteye duyarlı kalemler ana marketten
    rec = []
    for m in MARKETS:
        if m == ana:
            continue
        t, p, miss = basket((ana, m), keep_file_quality=True)
        rec.append((len(miss), t, ana, m, p, miss, sum(p[n]["tutar"] for n in covered if n in p)))
    rec.sort(key=lambda x: (x[0], x[1]))
    best_rec = rec[0]
    clean = [x for x in rec if CHAIN_BOYKOT.get(x[3]) not in boy.brands] if boy else []
    best_clean = clean[0] if clean else None

    out_dir = Path(out_dir) if out_dir else KLASOR / "oneriler"
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / f"{Path(list_path).stem}_{today}.md"
    L = [f"# Sepet karşılaştırması: {Path(list_path).stem} ({today})", "",
         f"Ana market: {ana}" + ("" if AYAR["ana_market"] or ana_arg else " (ayarlarda yok; listeyi en çok karşılayan market seçildi)"),
         "",
         "Toplamlar iki türlü verilir: 'ihtiyaç kadar' = birim fiyat × ihtiyaç (paket boylarını adil karşılaştırmak için); "
         "'kasada' = alınacak paket sayısı × paket fiyatı (gerçekte ödenecek). Sepet seçimi 'ihtiyaç kadar' tutara göre yapılır. "
         "'ÖNERİLEN' sepette kaliteye duyarlı kalemler ana marketten alındığı için toplam, ikili listesindeki en ucuz seçenekten biraz yüksek olabilir.",
         ""]

    def basket_md(title, total, picks, missing):
        tr = lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        kasa = sum(picks[n]["adet_paket"] * picks[n]["Fiyat (TL)"] for n in picks)
        L.append(f"## {title}: {tr(total)} TL (ihtiyaç kadar) · kasada {tr(kasa)} TL")
        L.append("| Kalem | Market | Ürün (paket fiyatı) | Paket | İhtiyaç kadar | Kasada | Birim fiyat | İndirim |"
                 + (" Boykot |" if boy else ""))
        L.append("|---|---|---|---|---|---|---|---|" + ("---|" if boy else ""))
        for n in names:
            if n in picks:
                c = picks[n]
                disc = ""
                if c["Eski Fiyat (TL)"] and c["Eski Fiyat (TL)"] > c["Fiyat (TL)"]:
                    disc = f"%{100 * (1 - c['Fiyat (TL)'] / c['Eski Fiyat (TL)']):.0f}"
                elif c["İndirimde"]:
                    disc = c["Kampanya"] or "evet"
                bk = c["boykot"]["marka"] if c["boykot"] else (
                    f"üretici: {c['uretici_boykot']['marka']} şirketi" if c.get("uretici_boykot") else "")
                L.append(f"| {n} | {c['Market']} | {c['Ürün']} ({c['Fiyat (TL)']:.2f}) | {c['adet_paket']} | {c['tutar']:.2f} | {c['adet_paket'] * c['Fiyat (TL)']:.2f} | "
                         f"{c['Birim Fiyat (TL)'] or ''} {c['Birim'] or ''} | {disc} |" + (f" {bk} |" if boy else ""))
            else:
                L.append(f"| {n} | — | bu marketlerde bulunamadı | | | | | |" + (" |" if boy else ""))
        L.append("")

    basket_md(f"Yalnızca {ana}", file_total, file_picks, file_missing)
    basket_md(f"En ucuz iki market: {best_pair[2]} + {best_pair[3]}", best_pair[1], best_pair[4], best_pair[5])
    basket_md(f"{ana} + en iyi ikinci market (yalnızca fiyat): {best_file_pair[2]} + {best_file_pair[3]}",
              best_file_pair[1], best_file_pair[4], best_file_pair[5])
    basket_md(f"ÖNERİLEN: {ana} + {best_rec[3]} (kaliteye duyarlı ürünler {ana} marketinden)", best_rec[1], best_rec[4], best_rec[5])
    if best_clean and best_clean[3] != best_rec[3]:
        basket_md(f"ÖNERİLEN (boykot.co listesinde olmayan marketle): {ana} + {best_clean[3]}",
                  best_clean[1], best_clean[4], best_clean[5])
    L.append(f"Diğer '{ana} + X' seçenekleri (kalite kuralıyla): " + "; ".join(
        f"{x[3]} {x[1]:.2f} TL" + (f" (eksik {len(x[5])})" if x[5] else "") for x in rec[:6]))
    L.append("")

    L.append("## İkili market seçenekleri (eksik kalem sayısı, toplam)")
    for miss_n, t, a, b, _, miss, t_cov in pairs[:12]:
        L.append(f"- {a} + {b}: {t:.2f} TL ({ana} marketinde de olan kalemler: {t_cov:.2f} TL)"
                 + (f", eksik: {', '.join(miss)}" if miss else ""))
    L.append("")
    L.append("## Kalem bazında adaylar (birim fiyata göre, her marketten en iyi 2)")
    for n in names:
        it = next(i for i in items if i["ad"] == n)
        L.append(f"### {n} ({it['miktar']} {it['birim']})")
        per_m = defaultdict(list)
        for c in details[n]:
            if len(per_m[c["Market"]]) < 2:
                per_m[c["Market"]].append(c)
        for m in MARKETS:
            for c in per_m.get(m, []):
                extra = []
                if c["icerik_yuzde"]:
                    extra.append(f"{it.get('icerik')} {c['icerik_yuzde']}")
                if c.get("Üretici"):
                    extra.append(f"üretici: {c['Üretici']}")
                if c["boykot"]:
                    extra.append(f"boykot.co: {c['boykot']['marka']}")
                elif c.get("uretici_boykot"):
                    extra.append(f"boykot.co: üreticisi {c['uretici_boykot']['marka']} şirketi")
                if c["Eski Fiyat (TL)"]:
                    extra.append(f"eski fiyat {c['Eski Fiyat (TL)']}")
                L.append(f"- {m}: {c['Ürün']} — {c['Fiyat (TL)']} TL ({c['birim_tl']:.2f} TL/{TO_BASE[it['birim']][0]})"
                         + (f" · {' · '.join(extra)}" if extra else ""))
        L.append("")

    # Boykot hatırlatması
    flagged = {}
    for n in names:
        for c in details[n][:40]:
            for h in (c["boykot"], c.get("uretici_boykot")):
                if h:
                    flagged[h["slug"]] = h
    if boy:
        for m, slug in CHAIN_BOYKOT.items():
            if m in MARKETS and slug in boy.brands:
                flagged[boy.brands[slug]["slug"]] = boy.brands[slug]
        L.append("## boykot.co hatırlatması (yalnızca bilgi)")
        for slug, b in flagged.items():
            L.append(f"- **{b['marka']}** ({b['kategori']}): {reason(slug) or 'gerekçe okunamadı'} — {b['url']}")
    md.write_text("\n".join(L), encoding="utf-8")

    print(f"Ana market: {ana}")
    print(f"Yalnızca {ana}: {file_total:.2f} TL ({len(covered)}/{len(names)} kalem, eksik: {', '.join(file_missing) or '-'})")
    print(f"En ucuz ikili: {best_pair[2]} + {best_pair[3]} = {best_pair[1]:.2f} TL; {ana} marketinde olan kalemlerde {best_pair[6]:.2f} TL"
          f" (fark {file_total - best_pair[6]:.2f} TL); eksik: {', '.join(best_pair[5]) or '-'}")
    print(f"{ana} + {best_file_pair[3] if best_file_pair[2] == ana else best_file_pair[2]} = {best_file_pair[1]:.2f} TL;"
          f" {ana} marketinde olan kalemlerde {best_file_pair[6]:.2f} TL (fark {file_total - best_file_pair[6]:.2f} TL)")
    print(f"ÖNERİLEN {ana} + {best_rec[3]} (kalite kuralı) = {best_rec[1]:.2f} TL; {ana} marketinde olan kalemlerde {best_rec[6]:.2f} TL"
          f" (fark {file_total - best_rec[6]:.2f} TL); eksik: {', '.join(best_rec[5]) or '-'}")
    if best_clean:
        print(f"ÖNERİLEN (boykot listesinde olmayan zincirle) {ana} + {best_clean[3]} = {best_clean[1]:.2f} TL; {ana} marketinde olan kalemlerde"
              f" {best_clean[6]:.2f} TL (fark {file_total - best_clean[6]:.2f} TL); eksik: {', '.join(best_clean[5]) or '-'}")
    print(f"Ayrıntılı rapor: {md}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Alışveriş listesi için market karşılaştırması")
    ap.add_argument("liste", help="Alışveriş listesi (JSON)")
    ap.add_argument("--cikti", help="Raporun yazılacağı klasör (varsayılan <veri klasörü>/oneriler)")
    ap.add_argument("--ana-market", help="Bu çalıştırma için ana market (ayarlardakini geçersiz kılar)")
    a = ap.parse_args()
    main(a.liste, a.cikti, a.ana_market)
