"""marketfiyati.org.tr (TÜBİTAK) toplayıcısı.

Kapsam: A101, BİM, ŞOK, Hakmar, Tarım Kredi (+ Migros, CarrefourSA).
Site, ürünleri marketler arası zaten eşleştiriyor: bir ürün kimliği altında
her marketin en yakın şubesindeki fiyatı geliyor.

Kullanım:
    python marketfiyati.py                       # tüm kategoriler
    python marketfiyati.py --menu "Süt Ürünleri ve Kahvaltılık"
    python marketfiyati.py --lat 41.04 --lon 28.90 --km 5    # ayarlardakinden farklı konum

Çıktı: data/raw/marketfiyati_YYYY-MM-DD.csv (her satır = ürün × market)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.marketfiyati.org.tr/api"
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://marketfiyati.org.tr",
    "Referer": "https://marketfiyati.org.tr/",
    "User-Agent": "Mozilla/5.0 (kisisel fiyat karsilastirma)",
}
PAGE_SIZE = 25          # API'nin izin verdiği en büyük sayfa
DELAY_S = 1.5           # istekler arası bekleme; siteyi yormamak için
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ortak import RAW  # noqa: E402  (veri klasörü)

from ortak import ayarlar  # noqa: E402

# Varsayılan konum: ayarlar.json (kurulum.py) içindeki konum.
_K = ayarlar()["konum"]
DEFAULT_LAT, DEFAULT_LON, DEFAULT_KM = _K["enlem"], _K["boylam"], _K["km"]

FIELDS = [
    "urun_id", "urun_adi", "marka", "miktar", "ana_kategori", "menu_kategori",
    "alt_kategoriler", "market", "sube", "fiyat", "birim_fiyat", "birim_fiyat_metin",
    "indirimde", "kampanya", "veri_zamani", "arama_kategorisi", "gorsel",
]


def _request(method: str, path: str, body: dict | None = None, retries: int = 3):
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(retries):
        req = urllib.request.Request(API + path, data=data, headers=HEADERS, method=method)
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 418:  # WAF engeli: uzun bekle
                print(f"  ! erişim engeli (418), {60 * (attempt + 1)} sn bekleniyor", file=sys.stderr)
                time.sleep(60 * (attempt + 1))
            elif e.code >= 500:
                time.sleep(5 * (attempt + 1))
            else:
                raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    return None


def leaf_categories(menu_filter: str | None = None) -> list[list[str]]:
    tree = _request("GET", "/v3/info/categories")["content"]
    out: list[list[str]] = []

    def walk(node, path):
        p = path + [node["name"]]
        if not node["children"]:
            out.append(p)
        for c in node["children"]:
            walk(c, p)

    for top in tree:
        if menu_filter and top["name"] != menu_filter:
            continue
        walk(top, [])
    return out


def search_all(keyword: str, loc: dict, depots: list[str]) -> list[dict]:
    products, page = [], 0
    while True:
        d = _request("POST", "/v2/search",
                     {"keywords": keyword, "pages": page, "size": PAGE_SIZE, **loc, "depots": depots})
        time.sleep(DELAY_S)
        if not d or not d.get("content"):
            break
        products.extend(d["content"])
        page += 1
        if page * PAGE_SIZE >= d.get("numberOfFound", 0):
            break
    return products


def to_rows(p: dict, search_cat: str) -> list[dict]:
    rows = []
    for o in p.get("productDepotInfoList") or []:
        rows.append({
            "urun_id": p.get("id"),
            "urun_adi": p.get("title"),
            "marka": p.get("brand"),
            "miktar": p.get("refinedVolumeOrWeight"),
            "ana_kategori": p.get("main_category"),
            "menu_kategori": p.get("menu_category"),
            "alt_kategoriler": "; ".join(p.get("categories") or []),
            "market": o.get("marketAdi"),
            "sube": o.get("depotName"),
            "fiyat": o.get("price"),
            "birim_fiyat": o.get("unitPriceValue"),
            "birim_fiyat_metin": o.get("unitPrice"),
            "indirimde": o.get("discount"),
            "kampanya": o.get("promotionText"),
            "veri_zamani": o.get("indexTime"),
            "arama_kategorisi": search_cat,
            "gorsel": p.get("imageUrl"),
        })
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--menu", help="Yalnızca bu üst kategori (ör. 'Süt Ürünleri ve Kahvaltılık')")
    ap.add_argument("--lat", type=float, default=DEFAULT_LAT)
    ap.add_argument("--lon", type=float, default=DEFAULT_LON)
    ap.add_argument("--km", type=float, default=DEFAULT_KM)
    ap.add_argument("--limit", type=int, default=0, help="Test için en fazla N alt kategori")
    args = ap.parse_args()

    loc = {"latitude": args.lat, "longitude": args.lon, "distance": args.km}
    # Şube listesi verilmezse site bazı marketleri (ör. Tarım Kredi) atlıyor;
    # web arayüzü gibi yakındaki şubeleri açıkça gönderiyoruz.
    nearest = _request("POST", "/v2/nearest", loc) or []
    depots = [d["id"] for d in nearest]
    if not depots:
        sys.exit("Bu konumun yakınında şube bulunamadı (ya da site yanıt vermedi). --km değerini büyütün.")
    print(f"{len(depots)} yakın şube: " + ", ".join(sorted({d['marketName'] for d in nearest})))
    leaves = leaf_categories(args.menu)
    if args.limit:
        leaves = leaves[: args.limit]
    print(f"{len(leaves)} alt kategori taranacak")

    seen: dict[str, tuple[dict, str]] = {}
    for i, path in enumerate(leaves, 1):
        kw = path[-1]
        found = search_all(kw, loc, depots)
        new = 0
        for p in found:
            if p.get("id") not in seen:
                seen[p["id"]] = (p, " > ".join(path))
                new += 1
        print(f"[{i}/{len(leaves)}] {' > '.join(path)}: {len(found)} sonuç, {new} yeni (toplam {len(seen)})")

    out_dir = RAW
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"marketfiyati_{dt.date.today().isoformat()}.csv"
    n = 0
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p, cat in seen.values():
            for r in to_rows(p, cat):
                w.writerow(r)
                n += 1
    print(f"Bitti: {len(seen)} ürün, {n} fiyat satırı -> {out}")


if __name__ == "__main__":
    main()
