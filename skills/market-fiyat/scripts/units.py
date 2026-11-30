"""Ürün adından miktar (kg / L) çıkarma: toplayıcıların ortak yardımcısı.

Örnekler:
    "Sütaş Günlük Süt 1 L"                 -> ("1 L", 1.0, "L")
    "İçim Labne 3x180 g"                   -> ("3x180 g", 0.54, "kg")
    "Doğuş Çay Demlik Poşet 100'lüX3.2 gr" -> ("100'lüX3.2 gr", 0.32, "kg")
    "Nescafe Gold Paket 2 Gr 14 Lü"        -> ("2 Gr 14 Lü", 0.028, "kg")
    "Harras Siyah Zeytin 201-230 kg"       -> ("kg", 1.0, "kg")   # 201-230 kalibredir, gramaj değil
"""
from __future__ import annotations

import re

UNIT = {"kg": ("kg", 1), "gr": ("kg", 0.001), "g": ("kg", 0.001), "lt": ("L", 1), "l": ("L", 1),
        "ml": ("L", 0.001), "cl": ("L", 0.01)}
U = r"(kg|gr|g|lt|l|ml|cl)\b"
N = r"(\d+(?:[.,]\d+)?)"
PCS = r"(\d+)\s*['’]?\s*(?:li|lı|lu|lü|adet)(?=[\sxX×]|\W|$)"  # "100'lüX3.2" de yakalansın
# Sayının önünde başka bir rakam ya da "-" varsa (ör. 201-230 kalibre) gramaj sayılmaz.
NOT_RANGE = r"(?<![\d\-–])"

PATTERNS = [
    re.compile(rf"(\d+)\s*[x×]\s*{N}\s*{U}", re.I),                    # 3x180 g
    re.compile(rf"{PCS}\s*[x×]?\s*{N}\s*{U}", re.I),                   # 100'lü x 3.2 gr
    re.compile(rf"{NOT_RANGE}{N}\s*{U}\s*{PCS}", re.I),                # 2 Gr 14 Lü
    re.compile(rf"{NOT_RANGE}{N}\s*{U}", re.I),                        # 400 gr
]


def _f(x: str) -> float:
    return float(x.replace(",", "."))


def parse_size(name: str):
    """(metin, miktar, temel_birim) döndürür; bulunamazsa ("", None, "")."""
    s = name or ""
    m = PATTERNS[0].search(s)
    if m:
        base, k = UNIT[m.group(3).lower()]
        return m.group(0), int(m.group(1)) * _f(m.group(2)) * k, base
    m = PATTERNS[1].search(s)
    if m:
        base, k = UNIT[m.group(3).lower()]
        return m.group(0), int(m.group(1)) * _f(m.group(2)) * k, base
    m = PATTERNS[2].search(s)
    if m:
        base, k = UNIT[m.group(2).lower()]
        return m.group(0), _f(m.group(1)) * k * int(m.group(3)), base
    m = PATTERNS[3].search(s)
    if m:
        base, k = UNIT[m.group(2).lower()]
        q = _f(m.group(1)) * k
        if q > 0:
            return m.group(0), q, base
    if re.search(r"\bkg\s*$", s, re.I):  # "Dana Kuşbaşı kg": tartılı ürün, fiyat 1 kg içindir
        return "kg", 1.0, "kg"
    return "", None, ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for t in ["Sütaş Günlük Süt 1 L", "İçim Labne 3x180 g", "Doğuş Çay Karadeniz Demlik Poşet 100'lüX3.2 gr",
              "Nescafe  Gold  Paket 2 Gr 14 Lü", "Mehmet Efendi Tek Fincanlik 12 li 6 Gr",
              "Harras Gemlik Tipi Siyah Zey. 201-230 kg", "Harras Az Tuzlu Kuru Sele 321-380 kg",
              "Dana Kuşbaşı kg", "Hayat Su Sporcu Kapak 0.75 ml", "Pınar Süt 0 gr", "Avokado"]:
        print(f"{t!r:55} -> {parse_size(t)}")
