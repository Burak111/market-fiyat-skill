"""Ortak ayarlar: veri klasörü ve kullanıcı ayarları.

Veri klasörü (fiyat dosyaları, Excel, öneriler) şu sırayla belirlenir:
    1. MARKET_FIYAT_KLASOR ortam değişkeni
    2. Kullanıcının ana klasöründe "MarketFiyat" (ör. C:\\Users\\<ad>\\MarketFiyat ya da ~/MarketFiyat)

Ayarlar <veri klasörü>/ayarlar.json dosyasındadır; kurulum.py ile oluşturulur.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

TUM_MARKETLER = ["File", "A101", "BİM", "ŞOK", "Hakmar", "Tarım Kredi", "Mopaş", "Happy Center",
                 "Migros", "CarrefourSA"]
# marketfiyati.org.tr'den gelen zincirler (Türkiye geneli); diğerleri yalnızca İstanbul'da.
MARKETFIYATI_ZINCIRLERI = ["A101", "BİM", "ŞOK", "Hakmar", "Tarım Kredi", "Migros", "CarrefourSA"]
ISTANBUL_ZINCIRLERI = ["File", "Mopaş", "Happy Center"]

VARSAYILAN = {
    "konum": {"ad": "İstanbul (Taksim)", "enlem": 41.0370, "boylam": 28.9850, "km": 5},
    "marketler": TUM_MARKETLER,
    "ana_market": "",            # boşsa: listeyi en çok karşılayan market seçilir
    "boykot_hatirlatmasi": False,
}

KLASOR = Path(os.environ.get("MARKET_FIYAT_KLASOR") or (Path.home() / "MarketFiyat")).expanduser()
RAW = KLASOR / "data" / "raw"
KALITE = KLASOR / "data" / "kalite"
HIST = KLASOR / "data" / "history" / "fiyat_gecmisi.csv"
AYAR_DOSYASI = KLASOR / "ayarlar.json"


def ayarlar() -> dict:
    a = json.loads(json.dumps(VARSAYILAN))
    if AYAR_DOSYASI.exists():
        kayit = json.loads(AYAR_DOSYASI.read_text(encoding="utf-8"))
        for k, v in kayit.items():
            if isinstance(v, dict) and isinstance(a.get(k), dict):
                a[k].update(v)
            else:
                a[k] = v
    a["marketler"] = [m for m in TUM_MARKETLER if m in a["marketler"]]
    return a


def kurulu_mu() -> bool:
    return AYAR_DOSYASI.exists()
