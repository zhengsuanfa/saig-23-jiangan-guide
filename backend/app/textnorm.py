from __future__ import annotations

import re
import unicodedata
from typing import Set

_CJK = re.compile(r"[\u3400-\u9fff]")
_LATIN_WORD = re.compile(r"[a-z]+")


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    """NFKC, accent-insensitive (Déming -> deming), lower-case, punctuation -> space."""
    s = unicodedata.normalize("NFKC", s or "")
    s = strip_accents(s).lower()
    s = re.sub(r"[’'`´]s\b", "", s)
    s = re.sub(r"[’'`´]", "", s)
    s = re.sub(r"[^\w\u3400-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def compact(s: str) -> str:
    return norm(s).replace(" ", "")


def detect_lang(text: str) -> str:
    n = norm(text)
    cjk = len(_CJK.findall(n))
    latin = len(_LATIN_WORD.findall(n))
    if cjk == 0:
        return "en"
    if latin == 0:
        return "zh"
    return "zh" if cjk >= latin else "en"


_ZH_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def numbers_in(text: str) -> Set[int]:
    """Integers mentioned in text; '56万' also yields 560000; '8,000' -> 8000."""
    t = unicodedata.normalize("NFKC", text or "")
    out: Set[int] = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*万", t):
        out.add(int(round(float(m.group(1)) * 10000)))
    t2 = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    for m in re.finditer(r"\d+", t2):
        out.add(int(m.group(0)))
    return out


def years_in(text: str) -> Set[int]:
    return {n for n in numbers_in(text) if 1000 <= n <= 2100}
