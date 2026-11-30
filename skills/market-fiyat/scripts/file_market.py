"""File Market toplayıcısı (File Market mobil uygulamasının sunucusu).

Uygulamanın kullandığı `api.filemarket.com.tr/v1/` uçları kategori ve ürün
listesini giriş yapmadan veriyor. Her üründe fiyat, indirimli fiyat, birim fiyat,
içindekiler listesi, menşei ve üretici firma (onay numarasıyla) bulunuyor.

Kullanım:
    python file_market.py            # tüm katalog
    python file_market.py --limit 2  # test: ilk 2 kategori

Çıktı: data/raw/file_YYYY-MM-DD.csv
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

API = "https://api.filemarket.com.tr/v1/"
# Uygulamanın kendi gönderdiği başlıklar (sürüm 1.2.0 / 204).
HEADERS = {
    "Content-Type": "application/json",
    "X-OS": "ANDROID",
    "X-Version": "1.2.0",
    "X-Version-Code": "204",
    "User-Agent": "okhttp/4.12.0",
}
DELAY_S = 1.5
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ortak import RAW  # noqa: E402  (veri klasörü)
# Sanal kategoriler: ürünleri diğer kategorilerde de var, yalnızca etiket olarak işaretlenir.
TAG_CATEGORIES = {"A19": "yeni", "A18": "firsat", "A17": "glutensiz"}

FIELDS = [
    "urun_id", "urun_adi", "kategori", "alt_kategori", "market", "fiyat", "liste_fiyati",
    "indirimde", "birim_fiyat", "birim", "satis_birimi", "etiketler", "icindekiler",
    "mensei", "uretici", "uretici_onay_no", "veri_zamani", "gorsel",
]


def get_json(path: str, retries: int = 3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(API + path, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                return json.loads(body) if body else None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                print(f"  ! {path}: HTTP {e.code}", file=sys.stderr)
                return None
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(5 * (attempt + 1))
    return None


def metadata_value(p: dict, key: str) -> str:
    for block in p.get("metadata") or []:
        for item in block.get("content") or []:
            if (item.get("key") or "").strip().lower() == key.lower():
                return (item.get("value") or "").strip()
    return ""


sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import parse_size  # noqa: E402  (ortak gramaj okuyucu)


def to_row(p: dict, cat: str, sub: str, now: str) -> dict:
    # Bu sunucuda productPrice güncel satış fiyatı; discountedPrice ise (varsa)
    # üstü çizili eski fiyat. Ör. "Harras Labne 2x300 g": productPrice 145, discountedPrice 170.
    a, b = p.get("productPrice"), p.get("discountedPrice")
    vals = [v for v in (a, b) if v]
    final, price = (min(vals), max(vals)) if vals else (None, None)
    vendor = p.get("vendor") or {}
    unit = p.get("contentUnit") or ""
    unit_price = p.get("unitPrice")
    if not unit_price and final and unit.upper() in ("KG", "L"):
        q = parse_size(p.get("productName") or "")[1]
        unit_price = round(final / q, 2) if q else None
    return {
        "urun_id": p.get("id"),
        "urun_adi": (p.get("productName") or "").strip(),
        "kategori": cat,
        "alt_kategori": sub,
        "market": "file",
        "fiyat": final,
        "liste_fiyati": price,
        "indirimde": bool(final and price and final < price),
        "birim_fiyat": unit_price,
        "birim": f"TL/{unit}" if unit else "",
        "satis_birimi": p.get("amountUnit"),
        "etiketler": "",
        "icindekiler": metadata_value(p, "Ürün içeriği"),
        "mensei": metadata_value(p, "Kaynak ülke") or metadata_value(p, "Menşei"),
        "uretici": (vendor.get("name") or "").strip(),
        "uretici_onay_no": vendor.get("approveCode"),
        "veri_zamani": now,
        "gorsel": (p.get("imageURLs") or [None])[0],
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Test için en fazla N gerçek kategori")
    args = ap.parse_args()

    now = dt.datetime.now().strftime("%d.%m.%Y %H:%M")
    cats = get_json("categories") or []
    real = [c for c in cats if c["id"] not in TAG_CATEGORIES]
    tags = [c for c in cats if c["id"] in TAG_CATEGORIES]
    if args.limit:
        real = real[: args.limit]
    print(f"{len(real)} kategori + {len(tags)} etiket kategorisi")

    rows: dict[str, dict] = {}
    for c in real:
        subs = get_json(f"categories/{c['id']}/subcategories") or []
        time.sleep(DELAY_S)
        n = 0
        for s in subs:
            for p in s.get("products") or []:
                if p.get("enabled") is False:
                    continue
                rows.setdefault(p["id"], to_row(p, c["name"], s.get("name", ""), now))
                n += 1
        print(f"  {c['name']}: {len(subs)} alt kategori, {n} ürün (toplam {len(rows)})")

    for c in tags:  # yalnızca etiketle
        subs = get_json(f"categories/{c['id']}/subcategories") or []
        time.sleep(DELAY_S)
        for s in subs:
            for p in s.get("products") or []:
                if p["id"] in rows:
                    r = rows[p["id"]]
                    t = TAG_CATEGORIES[c["id"]]
                    if t not in r["etiketler"].split(";"):
                        r["etiketler"] = ";".join(x for x in (r["etiketler"], t) if x)

    out_dir = RAW
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"file_{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows.values())
    n_disc = sum(1 for r in rows.values() if r["indirimde"])
    print(f"Bitti: {len(rows)} ürün ({n_disc} indirimde) -> {out}")


if __name__ == "__main__":
    main()
