"""Fiyat toplama: seçili marketlerin toplayıcılarını çalıştırır, sonra Excel'i üretir.

Kullanım:
    python topla.py              # tam tarama (marketfiyati.org.tr nedeniyle 2,5-3,5 saat sürebilir)
    python topla.py --hizli      # deneme: her kaynaktan küçük bir parça (birkaç dakika)
    python topla.py --sadece File,Mopaş      # yalnızca bu kaynaklar (+ Excel)
Günlük: <veri klasörü>/logs/topla_YYYY-MM-DD.log
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ortak import KLASOR, MARKETFIYATI_ZINCIRLERI, ayarlar, kurulu_mu  # noqa: E402


def adimlar(a: dict, hizli: bool) -> list[tuple[str, list[str], int]]:
    m = set(a["marketler"])
    s = [("Bakanlık taklit-tağşiş listesi", ["taklit_tagsis.py"], 600)]
    if a["boykot_hatirlatmasi"]:
        s.append(("boykot.co listesi", ["boykot.py"], 900))
    if "File" in m:
        s.append(("File", ["file_market.py"] + (["--limit", "1"] if hizli else []), 1200))
    if "Mopaş" in m:
        s.append(("Mopaş", ["mopas.py"] + (["--limit", "2"] if hizli else []), 1800))
    if "Happy Center" in m:
        s.append(("Happy Center", ["happy_center.py"] + (["--limit", "1"] if hizli else []), 3600))
    if m & set(MARKETFIYATI_ZINCIRLERI):
        s.append(("marketfiyati.org.tr (" + ", ".join(x for x in a["marketler"] if x in MARKETFIYATI_ZINCIRLERI) + ")",
                  ["marketfiyati.py"] + (["--limit", "3"] if hizli else []), 5 * 3600))
    s.append(("Excel", ["excel.py"], 1200))
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hizli", action="store_true", help="Deneme amaçlı küçük tarama")
    ap.add_argument("--sadece", help="Virgülle adım adları (ör. File,Mopaş); Excel her zaman eklenir")
    args = ap.parse_args()
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    if not kurulu_mu():
        print("Önce kurulum.py ile konum ve marketleri ayarlayın.")
        return 2
    steps = adimlar(ayarlar(), args.hizli)
    if args.sadece:
        want = [w.strip().casefold() for w in args.sadece.split(",")]
        steps = [s for s in steps if s[0] == "Excel" or any(w in s[0].casefold() for w in want)]

    logs = KLASOR / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / f"topla_{dt.date.today().isoformat()}.log"
    failed = []
    with log.open("a", encoding="utf-8") as f:
        def say(msg: str) -> None:
            line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
            if sys.stdout:  # pythonw.exe ile pencere açmadan çalışırken konsol yok
                print(line, flush=True)
            f.write(line + "\n")
            f.flush()

        say(f"Fiyat toplama başladı (veri klasörü: {KLASOR})" + (" [hızlı deneme]" if args.hizli else ""))
        for name, script_args, timeout in steps:
            ok = False
            for attempt in (1, 2):  # geçici bağlantı kopmalarına karşı bir kez daha dene
                t0 = time.time()
                say(f"-> {name}" + (" (2. deneme)" if attempt == 2 else ""))
                try:
                    p = subprocess.run([sys.executable, "-u", str(HERE / script_args[0]), *script_args[1:]],
                                       cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                       timeout=timeout, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                    f.write(p.stdout[-4000:] + p.stderr[-4000:] + "\n")
                    ok = p.returncode == 0
                    tail = (p.stdout.strip().splitlines() or [""])[-1]
                    say(f"   {'tamam' if ok else 'HATA (kod %d)' % p.returncode} ({time.time() - t0:.0f} sn) {tail}")
                    if not ok:
                        say("   " + (p.stderr.strip().splitlines() or [""])[-1])
                except subprocess.TimeoutExpired:
                    say(f"   ZAMAN AŞIMI ({timeout} sn)")
                if ok or args.hizli:
                    break
                time.sleep(120)
            if not ok:
                failed.append(name)
        say("Bitti." + (f" Başarısız adımlar: {', '.join(failed)}" if failed else " Tüm adımlar başarılı."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
