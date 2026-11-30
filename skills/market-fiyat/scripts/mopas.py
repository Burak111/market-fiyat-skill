"""Mopaş toplayıcısı (mopas.com.tr, SAP Hybris JSON uçları).

Giriş ya da adres gerekmez; sitenin varsayılan mağazası Anadolu yakası (İstanbul).

Kullanım:
    python mopas.py               # tüm katalog (~5.400 ürün, ~230 istek)
    python mopas.py --limit 3     # test: ilk 3 sayfa

Çıktı: data/raw/mopas_YYYY-MM-DD.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://mopas.com.tr"
HEADERS = {"User-Agent": "Mozilla/5.0 (kisisel fiyat karsilastirma)", "Accept": "application/json"}
DELAY_S = 1.0
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ortak import RAW  # noqa: E402  (veri klasörü)

FIELDS = [
    "urun_id", "urun_adi", "marka", "miktar", "kategori_yolu", "market",
    "fiyat", "liste_fiyati", "indirim_orani", "indirimde", "birim_fiyat", "birim",
    "stok", "veri_zamani", "url", "gorsel",
]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import parse_size  # noqa: E402  (ortak gramaj okuyucu)


def get_json(path: str, retries: int = 3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(BASE + path, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(5 * (attempt + 1))
    return None


def to_row(p: dict, now: str) -> dict:
    price = (p.get("price") or {}).get("value")
    disc = (p.get("discountedPrice") or {}).get("value")
    final = disc if disc else price
    # Tartılı ürünlerde (meyve-sebze, şarküteri) fiyat defaultUnitConversion kadar
    # gram içindir, adda "Kg" yazsa bile (ör. "Muz Yerli" 57,47 TL = 500 gr).
    su, conv = (p.get("defaultSalesUnit") or "").lower(), p.get("defaultUnitConversion")
    if su in ("gr", "kg") and conv:
        qty = conv / 1000 if su == "gr" else conv
        base, size_txt = "kg", f"{conv:g} {su}"
    else:
        size_txt, qty, base = parse_size(p.get("name") or "")
    return {
        "urun_id": p.get("code"),
        "urun_adi": p.get("name"),
        "marka": p.get("brandName"),
        "miktar": size_txt,
        "kategori_yolu": p.get("breadCrumb"),
        "market": "mopas",
        "fiyat": final,
        "liste_fiyati": price,
        "indirim_orani": p.get("discount"),
        "indirimde": bool(disc and price and disc < price),
        "birim_fiyat": round(final / qty, 2) if final and qty else "",
        "birim": f"TL/{base}" if base else "",
        "stok": (p.get("stock") or {}).get("stockLevel"),
        "veri_zamani": now,
        "url": BASE + (p.get("url") or ""),
        "gorsel": ((p.get("images") or [{}])[0] or {}).get("url"),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Test için en fazla N sayfa")
    args = ap.parse_args()

    now = dt.datetime.now().strftime("%d.%m.%Y %H:%M")
    rows: dict[str, dict] = {}
    page, total_pages = 0, 1
    while page < total_pages:
        d = get_json(f"/search/results?q=%3Arelevance&page={page}")
        time.sleep(DELAY_S)
        if not d:
            print(f"  ! sayfa {page} alınamadı, atlanıyor", file=sys.stderr)
            page += 1
            continue
        total_pages = d["pagination"]["numberOfPages"]
        if args.limit:
            total_pages = min(total_pages, args.limit)
        for p in d.get("results") or []:
            rows[p["code"]] = to_row(p, now)
        page += 1
        if page % 20 == 0 or page == total_pages:
            print(f"[{page}/{total_pages}] toplam {len(rows)} ürün")

    out_dir = RAW
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"mopas_{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows.values())
    n_disc = sum(1 for r in rows.values() if r["indirimde"])
    print(f"Bitti: {len(rows)} ürün ({n_disc} indirimde) -> {out}")


if __name__ == "__main__":
    main()
