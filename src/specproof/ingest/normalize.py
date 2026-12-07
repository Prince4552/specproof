"""Text normalization shared by the quote locator, verification and retrieval."""

from __future__ import annotations

import re
import unicodedata

_CHAR_MAP = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "‚": "'",
        "‛": "'",
        "′": "'",
        "“": '"',
        "”": '"',
        "„": '"',
        "″": '"',
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "–": "-",
        "—": "-",
        "―": "-",
        "−": "-",
        " ": " ",
        " ": " ",
        " ": " ",
        "×": "x",
        "±": "+/-",
    }
)
_SYMBOLS = (("≥", ">="), ("≤", "<="), ("≠", "!="))
_HYPHEN_BREAK = re.compile(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])")
_WS = re.compile(r"\s+")
_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def normalize_text(text: str, *, casefold: bool = True) -> str:
    """NFKC, ligatures, soft hyphens, hyphenation across line breaks, quotes/dashes, ≥/≤,
    whitespace. Lowercased unless `casefold=False`."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("­", "")
    t = _HYPHEN_BREAK.sub("", t)
    t = t.translate(_CHAR_MAP)
    for a, b in _SYMBOLS:
        t = t.replace(a, b)
    t = _WS.sub(" ", t).strip()
    return t.casefold() if casefold else t


def normalize_word(word: str) -> str:
    return normalize_text(word)


def numbers_in(text: str) -> list[str]:
    """Numbers as canonical strings: '65,000' -> '65000', '96.50' -> '96.5', '-20' -> '-20'."""
    out = []
    t = unicodedata.normalize("NFKC", text).replace("−", "-")
    for m in _NUM.finditer(t):
        raw = m.group(0)
        # A minus sign directly before the number, not part of a range like "0-40" / "0 - 40".
        before = t[: m.start()]
        negative = bool(re.search(r"(?:^|[^0-9A-Za-z)])-$", before)) and not re.search(
            r"\d\s+-$", before
        )
        # A comma followed by exactly three digits is a thousands separator.
        s = re.sub(r",(?=\d{3}(?:\D|$))", "", raw).replace(",", ".")
        if "." in s:
            s = s.rstrip("0").rstrip(".") if not s.endswith(".") else s[:-1]
        s = s.lstrip("0") or "0"
        if s.startswith("."):
            s = "0" + s
        out.append(f"-{s}" if negative and s != "0" else s)
    return out


def numbers_present(needle_text: str, haystack_text: str) -> bool:
    """True when every number in `needle_text` also appears in `haystack_text`."""
    have = set(numbers_in(haystack_text))
    return all(n in have for n in numbers_in(needle_text))
