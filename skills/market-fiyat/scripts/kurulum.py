"""İlk kurulum: veri klasörünü ve ayarlar.json dosyasını oluşturur.

Örnekler:
    python kurulum.py --konum-adi "Kadıköy" --enlem 40.9903 --boylam 29.0290
    python kurulum.py --konum-adi "Ankara Çankaya" --enlem 39.9180 --boylam 32.8630 --km 4 \
        --marketler "A101,BİM,ŞOK,Migros,CarrefourSA,Tarım Kredi,Hakmar" --ana-market Migros --boykot
    python kurulum.py --goster          # mevcut ayarları yaz
"""
from __future__ import annotations

import argparse
import json
import sys

from ortak import (AYAR_DOSYASI, ISTANBUL_ZINCIRLERI, KLASOR, TUM_MARKETLER, ayarlar)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Market fiyat karşılaştırma: ilk kurulum")
    ap.add_argument("--konum-adi")
    ap.add_argument("--enlem", type=float)
    ap.add_argument("--boylam", type=float)
    ap.add_argument("--km", type=float, help="Şube arama yarıçapı (varsayılan 5)")
    ap.add_argument("--marketler", help="Virgülle: " + ", ".join(TUM_MARKETLER))
    ap.add_argument("--ana-market", help="Alışverişin çoğunu yaptığınız market (boş bırakılabilir)")
    ap.add_argument("--boykot", action=argparse.BooleanOptionalAction, default=None,
                    help="boykot.co hatırlatmasını aç/kapat (--boykot / --no-boykot)")
    ap.add_argument("--goster", action="store_true")
    a = ap.parse_args()

    cur = ayarlar()
    if not a.goster:
        if a.konum_adi:
            cur["konum"]["ad"] = a.konum_adi
        if a.enlem is not None:
            cur["konum"]["enlem"] = a.enlem
        if a.boylam is not None:
            cur["konum"]["boylam"] = a.boylam
        if a.km is not None:
            cur["konum"]["km"] = a.km
        if a.marketler:
            secilen = [m.strip() for m in a.marketler.split(",") if m.strip()]
            bilinmeyen = [m for m in secilen if m not in TUM_MARKETLER]
            if bilinmeyen:
                print("Bilinmeyen market: " + ", ".join(bilinmeyen) + "\nGeçerli adlar: " + ", ".join(TUM_MARKETLER))
                return 2
            cur["marketler"] = [m for m in TUM_MARKETLER if m in secilen]
        if a.ana_market is not None:
            if a.ana_market and a.ana_market not in cur["marketler"]:
                print(f"Ana market ({a.ana_market}) seçilen marketler arasında değil.")
                return 2
            cur["ana_market"] = a.ana_market
        if a.boykot is not None:
            cur["boykot_hatirlatmasi"] = a.boykot
        KLASOR.mkdir(parents=True, exist_ok=True)
        AYAR_DOSYASI.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Ayarlar kaydedildi: {AYAR_DOSYASI}")
    print(json.dumps(cur, ensure_ascii=False, indent=1))
    ist = [m for m in cur["marketler"] if m in ISTANBUL_ZINCIRLERI]
    if ist:
        print("Not: " + ", ".join(ist) + " yalnızca İstanbul'da (Mopaş: Anadolu yakası fiyatı). "
              "İstanbul dışındaysanız bunları --marketler ile çıkarın.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
