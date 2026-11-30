"""Toplanan ham fiyat dosyalarından haftalık Excel tablosunu üretir.

Tüm yollar veri klasörüne göredir (bkz. ortak.py; varsayılan ~/MarketFiyat).

Girdi (her kaynak için en yeni dosya):
    data/raw/marketfiyati_*.csv   A101, BİM, ŞOK, Hakmar, Tarım Kredi, Migros, CarrefourSA
    data/raw/mopas_*.csv
    data/raw/file_*.csv
    data/raw/happy_*.csv
    data/kalite/taklit_tagsis_*.csv
Çıktı:
    Market_Fiyatlari.xlsx                 (her zaman en güncel)
    excel/Market_Fiyatlari_YYYY-MM-DD.xlsx (arşiv)
    data/history/fiyat_gecmisi.csv        (her çalıştırmada eklenir)

Kullanım: python excel.py
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:  # Excel üretmek için gerekli; oneri.py yalnızca veri okuyucularını kullanır, openpyxl'siz de çalışır
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
    HAVE_OPENPYXL = True
except ImportError:
    HAVE_OPENPYXL = False

sys.path.insert(0, str(Path(__file__).resolve().parent))
from boykot import Matcher  # noqa: E402
from ortak import HIST, KALITE, KLASOR, RAW, ayarlar  # noqa: E402

AYAR = ayarlar()
BOYKOT = AYAR["boykot_hatirlatmasi"]

MARKET_NAMES = {
    "a101": "A101", "bim": "BİM", "sok": "ŞOK", "hakmar": "Hakmar", "tarim_kredi": "Tarım Kredi",
    "migros": "Migros", "carrefour": "CarrefourSA", "mopas": "Mopaş", "file": "File",
    "happy_center": "Happy Center",
}
MARKET_ORDER = ["File", "A101", "BİM", "ŞOK", "Hakmar", "Tarım Kredi", "Mopaş", "Happy Center",
                "Migros", "CarrefourSA"]

# Ortak ana kategoriler (marketfiyati.org.tr menüsüyle aynı).
CATS = ["Meyve ve Sebze", "Et, Tavuk ve Balık", "Süt Ürünleri ve Kahvaltılık", "Temel Gıda",
        "Atıştırmalık ve Tatlı", "İçecek", "Temizlik Ürünleri", "Kişisel Bakım", "Diğer Ürünler"]

FILE_CAT = {
    "Meyve Sebze": "Meyve ve Sebze", "Et Tavuk Balık": "Et, Tavuk ve Balık", "İçecek": "İçecek",
    "Kahvaltılık Şarküteri": "Süt Ürünleri ve Kahvaltılık", "Süt ve Süt Ürünleri": "Süt Ürünleri ve Kahvaltılık",
    "Temel Gıda": "Temel Gıda", "Fırın Pastane": "Temel Gıda", "Atıştırmalık": "Atıştırmalık ve Tatlı",
    "Hazır Yemek": "Temel Gıda", "Dondurma": "Atıştırmalık ve Tatlı", "Kişisel Bakım": "Kişisel Bakım",
    "Kağıt Ürünleri": "Temizlik Ürünleri", "Ev Temizliği": "Temizlik Ürünleri",
    "Mutfak Malzemeleri": "Diğer Ürünler", "Bebek": "Diğer Ürünler", "Evcil Dostlar": "Diğer Ürünler",
}
HAPPY_CAT = {
    "Manav": "Meyve ve Sebze", "Kasap - Şarküter - Açık Bakliyat": "Et, Tavuk ve Balık",
    "Sütlük Grubu": "Süt Ürünleri ve Kahvaltılık", "Kahvaltılık": "Süt Ürünleri ve Kahvaltılık",
    "Yoğurt - Dondurma": "Süt Ürünleri ve Kahvaltılık",
    "Çay - Şeker - Bakliyat - Un - Makarna": "Temel Gıda", "Çorba - Sıvı Yağlar - Margarin": "Temel Gıda",
    "Atıştırmalık": "Atıştırmalık ve Tatlı", "Konserve - Soslar - Unlu Mamüller": "Temel Gıda",
    "İçecek Grubu": "İçecek", "Temizlik": "Temizlik Ürünleri", "Temizlik Yardımcıları": "Temizlik Ürünleri",
    "Kozmetik": "Kişisel Bakım", "Hijyen Bezleri - Bebe Ürünleri": "Kişisel Bakım",
    "Tekstil - Kitap - Pet - Oyuncak": "Diğer Ürünler",
}
MOPAS_TOP = {
    "Sebze, Meyve": "Meyve ve Sebze", "Kırmızı Et, Beyaz Et": "Et, Tavuk ve Balık",
    "Süt, Kahvaltılık": "Süt Ürünleri ve Kahvaltılık", "İçecekler": "İçecek",
    "Deterjan, Temizlik": "Temizlik Ürünleri", "Bebek": "Diğer Ürünler", "Ev, Pet": "Diğer Ürünler",
}
MOPAS_SNACK = ("Bisküvi", "Çikolata", "Sakız", "Unlu Mamül, Tatlı")


def mopas_cat(path: str) -> str:
    parts = [p.strip() for p in (path or "").split(">")]
    top, sub = parts[0], parts[1] if len(parts) > 1 else ""
    if top in MOPAS_TOP:
        return MOPAS_TOP[top]
    if top == "Gıda, Şekerleme":
        return "Atıştırmalık ve Tatlı" if sub.startswith(MOPAS_SNACK) else "Temel Gıda"
    if top == "Kağıt, Kozmetik":
        return "Temizlik Ürünleri" if sub == "Kağıt Ürünleri" else "Kişisel Bakım"
    return "Diğer Ürünler"


def latest(pattern: str, folder: Path = RAW) -> Path | None:
    """En yeni tarih adlı dosya (yoksa None)."""
    files = sorted(folder.glob(pattern))
    return files[-1] if files else None


def num(x):
    try:
        return round(float(x), 2) if x not in (None, "") else None
    except ValueError:
        return None


def norm_unit(u: str) -> str:
    u = (u or "").strip().lower().replace("tl/", "")
    return {"lt": "L", "l": "L", "kg": "kg", "adt": "adet", "adet": "adet"}.get(u, u)


def rows_marketfiyati(p: Path):
    for r in csv.DictReader(p.open(encoding="utf-8-sig")):
        unit = (r["birim_fiyat_metin"] or "").split("/")[-1]
        cat = r["menu_kategori"] if r["menu_kategori"] in CATS else "Diğer Ürünler"
        yield {
            "Market": MARKET_NAMES.get(r["market"], r["market"]), "Ürün": r["urun_adi"], "Marka": r["marka"],
            "Miktar": r["miktar"], "Ana Kategori": cat, "Alt Kategori": r["ana_kategori"],
            "Fiyat (TL)": num(r["fiyat"]), "Eski Fiyat (TL)": None, "İndirimde": r["indirimde"] == "True",
            "Birim Fiyat (TL)": num(r["birim_fiyat"]), "Birim": norm_unit(unit), "Kampanya": r["kampanya"],
            "Üretici": "", "İçindekiler": "", "Şube": r["sube"], "Veri Zamanı": r["veri_zamani"],
        }


def rows_mopas(p: Path):
    for r in csv.DictReader(p.open(encoding="utf-8-sig")):
        disc = r["indirimde"] == "True"
        path = r["kategori_yolu"] or ""
        yield {
            "Market": "Mopaş", "Ürün": r["urun_adi"], "Marka": r["marka"], "Miktar": r["miktar"],
            "Ana Kategori": mopas_cat(path), "Alt Kategori": path.split(">")[-1].strip(),
            "Fiyat (TL)": num(r["fiyat"]), "Eski Fiyat (TL)": num(r["liste_fiyati"]) if disc else None,
            "İndirimde": disc, "Birim Fiyat (TL)": num(r["birim_fiyat"]), "Birim": norm_unit(r["birim"]),
            "Kampanya": "", "Üretici": "", "İçindekiler": "", "Şube": "Anadolu yakası", "Veri Zamanı": r["veri_zamani"],
        }


def rows_file(p: Path):
    for r in csv.DictReader(p.open(encoding="utf-8-sig")):
        disc = r["indirimde"] == "True"
        tags = {"firsat": "Fırsat", "yeni": "Yeni", "glutensiz": "Glutensiz"}
        yield {
            "Market": "File", "Ürün": r["urun_adi"], "Marka": r["urun_adi"].split()[0] if r["urun_adi"] else "",
            "Miktar": "", "Ana Kategori": FILE_CAT.get(r["kategori"], "Diğer Ürünler"),
            "Alt Kategori": r["alt_kategori"], "Fiyat (TL)": num(r["fiyat"]),
            "Eski Fiyat (TL)": num(r["liste_fiyati"]) if disc else None, "İndirimde": disc,
            "Birim Fiyat (TL)": num(r["birim_fiyat"]), "Birim": norm_unit(r["birim"]),
            "Kampanya": ", ".join(tags[t] for t in r["etiketler"].split(";") if t in tags),
            "Üretici": r["uretici"], "İçindekiler": r["icindekiler"], "Şube": "Online (mağaza fiyatı)",
            "Veri Zamanı": r["veri_zamani"],
        }


def rows_happy(p: Path):
    for r in csv.DictReader(p.open(encoding="utf-8-sig")):
        yield {
            "Market": "Happy Center", "Ürün": r["urun_adi"], "Marka": r["urun_adi"].split()[0] if r["urun_adi"] else "",
            "Miktar": r["miktar"], "Ana Kategori": HAPPY_CAT.get(r["alt_kategori"], "Diğer Ürünler"),
            "Alt Kategori": r["alt_kategori"], "Fiyat (TL)": num(r["fiyat"]), "Eski Fiyat (TL)": None,
            "İndirimde": bool(r["kampanya"]), "Birim Fiyat (TL)": num(r["birim_fiyat"]),
            "Birim": norm_unit(r["birim"]), "Kampanya": r["kampanya"], "Üretici": "", "İçindekiler": "",
            "Şube": "Mağaza fiyatı", "Veri Zamanı": r["veri_zamani"],
        }


COLS = ["Market", "Ürün", "Marka", "Miktar", "Ana Kategori", "Alt Kategori", "Fiyat (TL)",
        "Eski Fiyat (TL)", "İndirimde", "Birim Fiyat (TL)", "Birim", "Kampanya", "Üretici",
        "İçindekiler"] + (["Boykot (boykot.co)"] if BOYKOT else []) + ["Şube", "Veri Zamanı"]
WIDTH = {"Market": 13, "Ürün": 46, "Marka": 14, "Miktar": 10, "Ana Kategori": 24, "Alt Kategori": 22,
         "Fiyat (TL)": 11, "Eski Fiyat (TL)": 11, "İndirimde": 10, "Birim Fiyat (TL)": 12, "Birim": 7,
         "Kampanya": 18, "Üretici": 30, "İçindekiler": 50, "Boykot (boykot.co)": 16, "Şube": 22, "Veri Zamanı": 17}

FONT = "Arial"
if HAVE_OPENPYXL:
    HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
    HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
    BODY_FONT = Font(name=FONT, size=10)
    TITLE_FONT = Font(name=FONT, bold=True, size=14, color="1F4E78")
    NOTE_FONT = Font(name=FONT, size=10, italic=True, color="595959")
    THIN = Border(bottom=Side(style="thin", color="BFBFBF"))


def write_table(ws, cols, rows, name, widths=None, money=(), first_row=1):
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=first_row, column=j, value=c)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for i, r in enumerate(rows, first_row + 1):
        for j, c in enumerate(cols, 1):
            v = r.get(c)
            if isinstance(v, bool):
                v = "Evet" if v else ""
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = BODY_FONT
            if c in money:
                cell.number_format = '#,##0.00;-#,##0.00;"-"'
    last = first_row + max(len(rows), 1)
    ref = f"A{first_row}:{get_column_letter(len(cols))}{last}"
    t = Table(displayName=name, ref=ref)
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(t)
    ws.freeze_panes = ws.cell(row=first_row + 1, column=3)
    for j, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(c, 14)
    ws.row_dimensions[first_row].height = 30


def append_history(rows, today: str) -> list[dict]:
    HIST.parent.mkdir(parents=True, exist_ok=True)
    fields = ["Tarih", "Market", "Ürün", "Fiyat (TL)", "Birim Fiyat (TL)", "Birim"]
    old = list(csv.DictReader(HIST.open(encoding="utf-8-sig"))) if HIST.exists() else []
    old = [r for r in old if r["Tarih"] != today]  # aynı gün tekrar çalışırsa üzerine yaz
    new = [{"Tarih": today, **{k: r[k] for k in fields[1:]}} for r in rows if r["Fiyat (TL)"]]
    with HIST.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(old + new)
    return old + new


def price_changes(hist: list[dict], today: str):
    dates = sorted({r["Tarih"] for r in hist})
    if len(dates) < 2:
        return None, []
    prev = dates[-2]
    by = defaultdict(dict)
    for r in hist:
        if r["Tarih"] in (prev, today):
            by[(r["Market"], r["Ürün"])][r["Tarih"]] = float(r["Fiyat (TL)"])
    out = []
    for (m, u), d in by.items():
        if prev in d and today in d and d[prev] and abs(d[today] - d[prev]) >= 0.01:
            out.append({"Market": m, "Ürün": u, "Önceki Fiyat (TL)": d[prev], "Güncel Fiyat (TL)": d[today],
                        "Değişim (TL)": round(d[today] - d[prev], 2), "Değişim (%)": (d[today] - d[prev]) / d[prev]})
    out.sort(key=lambda r: r["Değişim (%)"])
    return prev, out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not HAVE_OPENPYXL:
        sys.exit("openpyxl kurulu değil: pip install openpyxl")
    today = dt.date.today().isoformat()
    sources = [("marketfiyati_*.csv", rows_marketfiyati), ("mopas_*.csv", rows_mopas),
               ("file_*.csv", rows_file), ("happy_*.csv", rows_happy)]
    rows, used = [], []
    for pat, fn in sources:
        p = latest(pat)
        if p:
            part = list(fn(p))
            rows += part
            used.append((p.name, len(part)))
            print(f"{p.name}: {len(part)} satır")
        else:
            print(f"! {pat} bulunamadı")
    # aynı market+ürün+fiyat tekrarlarını at (marketfiyati'de birden çok aramada aynı ürün gelir)
    seen, uniq = set(), []
    for r in rows:
        k = (r["Market"], r["Ürün"], r["Fiyat (TL)"], r["Şube"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    # Kategori içinde ürün adına göre: aynı ürünün farklı marketlerdeki fiyatları alt alta gelir.
    rows = sorted(uniq, key=lambda r: (CATS.index(r["Ana Kategori"]), (r["Ürün"] or "").casefold(),
                                       MARKET_ORDER.index(r["Market"]) if r["Market"] in MARKET_ORDER else 99))
    rows = [r for r in rows if r["Market"] in AYAR["marketler"]]
    boykot = Matcher() if BOYKOT else None
    blanked = 0
    for r in rows:
        if boykot:
            hit = boykot.find(r["Ürün"] or "", r["Marka"] or "")
            r["Boykot (boykot.co)"] = hit["marka"] if hit else ""
        if r["İçindekiler"] and len(r["İçindekiler"]) > 1000:  # okunabilirlik
            r["İçindekiler"] = r["İçindekiler"][:1000] + "…"
        # Akla yatkın olmayan birim fiyatlar, ürün adındaki hatalı gramajdan gelir
        # (ör. "Su 0.75 ml"): yanıltmasın diye boş bırakılır.
        up = r["Birim Fiyat (TL)"]
        if up is not None and r["Birim"] in ("kg", "L") and not (5 <= up <= 20000):
            r["Birim Fiyat (TL)"] = None
            blanked += 1
    print(f"Akla yatkın olmayan {blanked} birim fiyat boş bırakıldı")

    hist = append_history(rows, today)
    prev, changes = price_changes(hist, today)

    wb = Workbook()
    wb.calculation.fullCalcOnLoad = True  # Özet'teki formüller Excel açılırken hesaplansın
    # --- Özet ---
    ws = wb.active
    ws.title = "Özet"
    ws["A1"] = f"Haftalık Market Fiyatları ({AYAR['konum']['ad']})"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Oluşturulma: {dt.datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws["A2"].font = NOTE_FONT
    hdr = ["Market", "Ürün sayısı", "İndirimdeki ürün", "İndirim oranı"] + (["boykot.co listesinde"] if BOYKOT else [])
    chain_slug = {"A101": "a101", "BİM": "bim", "ŞOK": "şok", "CarrefourSA": "carrefour", "Migros": "migros",
                  "File": "file", "Hakmar": "hakmar", "Tarım Kredi": "tarım kredi", "Mopaş": "mopaş",
                  "Happy Center": "happy center"}
    for j, h in enumerate(hdr, 1):
        c = ws.cell(row=4, column=j, value=h)
        c.font, c.fill = HEAD_FONT, HEAD_FILL
    markets = [m for m in MARKET_ORDER if any(r["Market"] == m for r in rows)]
    for i, m in enumerate(markets, 5):
        ws.cell(row=i, column=1, value=m).font = BODY_FONT
        ws.cell(row=i, column=2, value=f"=COUNTIFS('Tüm Ürünler'!$A:$A,$A{i})").font = BODY_FONT
        ws.cell(row=i, column=3, value=f"=COUNTIFS('Tüm Ürünler'!$A:$A,$A{i},'Tüm Ürünler'!$I:$I,\"Evet\")").font = BODY_FONT
        c = ws.cell(row=i, column=4, value=f"=IF(B{i}=0,0,C{i}/B{i})")
        c.font, c.number_format = BODY_FONT, "0.0%"
        if boykot:
            ws.cell(row=i, column=5, value="Evet" if chain_slug.get(m) in boykot.brands else "").font = BODY_FONT
        for j in range(1, len(hdr) + 1):
            ws.cell(row=i, column=j).border = THIN
    tot = 5 + len(markets)
    ws.cell(row=tot, column=1, value="Toplam").font = Font(name=FONT, bold=True, size=10)
    ws.cell(row=tot, column=2, value=f"=SUM(B5:B{tot - 1})").font = Font(name=FONT, bold=True, size=10)
    ws.cell(row=tot, column=3, value=f"=SUM(C5:C{tot - 1})").font = Font(name=FONT, bold=True, size=10)
    c = ws.cell(row=tot, column=4, value=f"=IF(B{tot}=0,0,C{tot}/B{tot})")
    c.font, c.number_format = Font(name=FONT, bold=True, size=10), "0.0%"

    notes = [
        "Sayfalar",
        "Tüm Ürünler: seçili marketlerin bütün ürünleri. Başlıklardaki ok ile filtreleyin (ör. Ana Kategori, Market) ya da Ctrl+F ile ürün arayın.",
        "İndirimdekiler: bu hafta indirimde ya da kampanyada olan ürünler.",
        "Fiyat Değişimi: önceki çalıştırmaya göre fiyatı değişen ürünler (ikinci haftadan itibaren dolar).",
        "Taklit-Tağşiş: Tarım ve Orman Bakanlığı'nın hileli ürün listesi (marka ve ürün adıyla).",
        "",
        "Nasıl okunur",
        "Karşılaştırma için Birim Fiyat (TL) sütununu kullanın: TL/kg, TL/L ya da TL/adet. Paket boyları farklı olduğu için Fiyat sütunu yanıltabilir.",
        "Mopaş meyve-sebzede fiyatı 500 g için verir; Birim Fiyat sütununda 1 kg'a çevrildi.",
        "Happy Center indirim öncesi fiyatı göstermez; İndirimde = Evet yalnızca adında kampanya yazan ürünler içindir (ör. 3 Al 2 Öde).",
        "File'da Üretici ve İçindekiler sütunları doludur (File uygulamasının verisi).",
    ] + (["Boykot (boykot.co): markası boykot.co listesinde olan ürünler; yalnızca hatırlatma amaçlıdır. Gerekçeler boykot.co'daki marka sayfalarında."]
         if BOYKOT else []) + [
        "Birim Fiyat boşsa gramaj ürün adından okunamamıştır ya da akla yatkın değildir (kg/L için 5–20.000 TL dışı).",
        "",
        "Kaynaklar",
        "A101, BİM, ŞOK, Hakmar, Tarım Kredi, Migros, CarrefourSA: marketfiyati.org.tr (TÜBİTAK), "
        f"{AYAR['konum']['ad']} çevresinde {AYAR['konum']['km']:g} km içindeki en yakın şubeler.",
        "Mopaş: mopas.com.tr (Anadolu yakası mağazası). File: File Market uygulamasının sunucusu. Happy Center: happycenter.com.tr.",
        "Taklit-Tağşiş: guvenilirgida.tarimorman.gov.tr.",
    ]
    r0 = tot + 2
    for k, t in enumerate(notes):
        c = ws.cell(row=r0 + k, column=1, value=t)
        c.font = Font(name=FONT, bold=True, size=11, color="1F4E78") if t in ("Sayfalar", "Nasıl okunur", "Kaynaklar") else BODY_FONT
    r1 = r0 + len(notes) + 1
    ws.cell(row=r1, column=1, value="Kullanılan dosyalar").font = Font(name=FONT, bold=True, size=11, color="1F4E78")
    for k, (n, cnt) in enumerate(used, 1):
        ws.cell(row=r1 + k, column=1, value=f"{n}: {cnt} satır").font = NOTE_FONT
    ws.column_dimensions["A"].width = 16
    for col in "BCDE":
        ws.column_dimensions[col].width = 18

    # --- Tüm Ürünler ---
    ws = wb.create_sheet("Tüm Ürünler")
    write_table(ws, COLS, rows, "TumUrunler", WIDTH, money=("Fiyat (TL)", "Eski Fiyat (TL)", "Birim Fiyat (TL)"))

    # --- İndirimdekiler ---
    ws = wb.create_sheet("İndirimdekiler")
    disc = [dict(r) for r in rows if r["İndirimde"]]
    for r in disc:
        old, new = r["Eski Fiyat (TL)"], r["Fiyat (TL)"]
        r["İndirim (%)"] = (old - new) / old if old and new and old > new else None
    disc.sort(key=lambda r: (-(r["İndirim (%)"] or 0)))
    dcols = ["Market", "Ürün", "Ana Kategori", "Fiyat (TL)", "Eski Fiyat (TL)", "İndirim (%)",
             "Birim Fiyat (TL)", "Birim", "Kampanya", "Şube"]
    write_table(ws, dcols, disc, "Indirimdekiler", {**WIDTH, "İndirim (%)": 11},
                money=("Fiyat (TL)", "Eski Fiyat (TL)", "Birim Fiyat (TL)"))
    for i in range(2, len(disc) + 2):
        ws.cell(row=i, column=6).number_format = "0%"

    # --- Fiyat Değişimi ---
    ws = wb.create_sheet("Fiyat Değişimi")
    ccols = ["Market", "Ürün", "Önceki Fiyat (TL)", "Güncel Fiyat (TL)", "Değişim (TL)", "Değişim (%)"]
    if prev:
        ws["A1"] = f"{prev} ile {today} arasında fiyatı değişen ürünler (en çok düşenler üstte)"
    else:
        ws["A1"] = "Henüz karşılaştırılacak önceki hafta yok. Bu sayfa ikinci haftalık güncellemeden itibaren dolacak."
    ws["A1"].font = NOTE_FONT
    write_table(ws, ccols, changes, "FiyatDegisimi",
                {"Market": 13, "Ürün": 46, "Önceki Fiyat (TL)": 14, "Güncel Fiyat (TL)": 14,
                 "Değişim (TL)": 12, "Değişim (%)": 12},
                money=("Önceki Fiyat (TL)", "Güncel Fiyat (TL)", "Değişim (TL)"), first_row=3)
    for i in range(4, len(changes) + 4):
        ws.cell(row=i, column=6).number_format = "0.0%"

    # --- Taklit-Tağşiş ---
    ws = wb.create_sheet("Taklit-Tağşiş")
    tp = latest("taklit_tagsis_*.csv", KALITE)
    trows = list(csv.DictReader(tp.open(encoding="utf-8-sig"))) if tp else []
    tmap = {"DuyuruTarihi": "Duyuru Tarihi", "Marka": "Marka", "UrunAdi": "Ürün", "Uygunsuzluk": "Uygunsuzluk",
            "UrunGrupAdi": "Ürün Grubu", "FirmaAdi": "Firma", "FirmaIl": "İl", "PartiSeriNo": "Parti/Seri No",
            "liste": "Liste"}
    trows = [{tmap[k]: re.sub(r"<br\s*/?>", " ", (v or "")).replace("</br>", " ").strip() for k, v in r.items() if k in tmap}
             for r in trows]
    write_table(ws, list(tmap.values()), trows, "TaklitTagsis",
                {"Duyuru Tarihi": 12, "Marka": 30, "Ürün": 38, "Uygunsuzluk": 40, "Ürün Grubu": 24,
                 "Firma": 40, "İl": 14, "Parti/Seri No": 16, "Liste": 30})

    out_dir = KLASOR / "excel"
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = out_dir / f"Market_Fiyatlari_{today}.xlsx"
    wb.save(archive)
    main_out = KLASOR / "Market_Fiyatlari.xlsx"
    try:
        shutil.copyfile(archive, main_out)
    except PermissionError:  # dosya Excel'de açıksa
        main_out = KLASOR / f"Market_Fiyatlari_YENI_{today}.xlsx"
        shutil.copyfile(archive, main_out)
        print("! Market_Fiyatlari.xlsx açık olduğu için yeni dosya adıyla kaydedildi.")
    c = Counter(r["Market"] for r in rows)
    print("Market dağılımı:", dict(c))
    print(f"Bitti: {len(rows)} satır, {len(disc)} indirim, {len(changes)} fiyat değişimi -> {main_out}")


if __name__ == "__main__":
    main()
