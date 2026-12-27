"""Deterministic normalizers for Indian monetary amounts, identifiers, and quantities."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_NUMBER_WORDS: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

_SCALE_WORDS: dict[str, Decimal] = {
    "hundred": Decimal("100"),
    "thousand": Decimal("1000"),
    "k": Decimal("1000"),
    "lakh": Decimal("100000"),
    "lakhs": Decimal("100000"),
    "lac": Decimal("100000"),
    "lacs": Decimal("100000"),
    "crore": Decimal("10000000"),
    "crores": Decimal("10000000"),
    "cr": Decimal("10000000"),
}

_CURRENCY_PREFIX_RE = r"(?:₹|rs\.?|inr|rupees?)"
_NUMERIC_TOKEN_RE = r"\d+(?:,\d+)*(?:\.\d+)?"
_SCALE_TOKEN_RE = r"(?:crores?|cr|lakhs?|lacs?|thousand|hundred|k)"
_NUM_WORD_ALT = "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
_SPOKEN_TOKEN_RE = rf"(?:{_NUM_WORD_ALT}|crores?|cr|lakhs?|lacs?|thousand|hundred|and)"

_AMOUNT_PATTERN = re.compile(
    rf"(?:(?P<pre_cur>{_CURRENCY_PREFIX_RE})\s*(?P<pre_num>{_NUMERIC_TOKEN_RE})\s*(?P<pre_scale>{_SCALE_TOKEN_RE})?"
    rf"|(?P<post_num>{_NUMERIC_TOKEN_RE})\s*(?P<post_scale>{_SCALE_TOKEN_RE})\s*(?:{_CURRENCY_PREFIX_RE})?"
    rf"|(?P<unit_num>{_NUMERIC_TOKEN_RE})\s*(?:rs\.?|inr|rupees?)\b"
    rf"|(?P<paise_num>{_NUMERIC_TOKEN_RE})\s*paise\b"
    rf"|(?P<spoken_cur>{_SPOKEN_TOKEN_RE}(?:\s+{_SPOKEN_TOKEN_RE})*)\s*(?:rs\.?|inr|rupees?)\b)",
    re.IGNORECASE,
)

_IDENTIFIER_PATTERN = re.compile(
    r"\b(?:order|bundle|invoice|ticket|ref|reference|item|shipment|id)\s*(?:#|no\.?|number)?\s*"
    r"([A-Za-z]{1,4})[-\s]?(\d{1,8})\b",
    re.IGNORECASE,
)

# Standalone alphanumeric IDs such as B17, B70, INV-42 (used when noun was in an earlier clause).
_BARE_ID_PATTERN = re.compile(r"\b([A-Za-z]{1,4})[-]?(\d{1,8})\b")
_ID_STOPWORDS = frozenset({"RS", "INR", "NO", "ID"})

_QUANTITY_UNITS_RE = (
    r"(?:units?|items?|pieces?|pcs|boxes?|packs?|packets?|bundles?|kg|g|grams?|litres?|liters?|l)"
)

_NUMERIC_QTY_PATTERN = re.compile(
    rf"\b(\d+(?:\.\d+)?)\s*{_QUANTITY_UNITS_RE}\b",
    re.IGNORECASE,
)

# Ambiguous paired numeric quantities like "3 or 30 boxes".
_PAIRED_NUMERIC_QTY_PATTERN = re.compile(
    rf"\b(\d+(?:\.\d+)?)\s+(?:or|and|/)\s+(\d+(?:\.\d+)?)\s*{_QUANTITY_UNITS_RE}\b",
    re.IGNORECASE,
)

_WORD_QTY_PATTERN = re.compile(
    rf"\b({_NUM_WORD_ALT})\s*{_QUANTITY_UNITS_RE}\b",
    re.IGNORECASE,
)

_BARE_NUMBER_WORD_PATTERN = re.compile(
    rf"\b({_NUM_WORD_ALT}|\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)


def _to_decimal(raw: str) -> Decimal | None:
    cleaned = raw.replace(",", "").strip()
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _parse_word_number_phrase(text: str) -> Decimal | None:
    """Parse simple English / Indian-scale spoken number phrases into a Decimal."""
    tokens = re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())
    if not tokens:
        return None

    total = Decimal("0")
    current = Decimal("0")
    saw_number = False

    for tok in tokens:
        if tok == "and":
            continue
        if tok in _NUMBER_WORDS:
            current += Decimal(_NUMBER_WORDS[tok])
            saw_number = True
        elif tok == "hundred":
            current = (current or Decimal("1")) * Decimal("100")
            saw_number = True
        elif tok in _SCALE_WORDS:
            total += (current or Decimal("1")) * _SCALE_WORDS[tok]
            current = Decimal("0")
            saw_number = True
        else:
            parsed = _to_decimal(tok)
            if parsed is not None:
                current += parsed
                saw_number = True
            else:
                return None

    if not saw_number:
        return None
    return total + current


def normalize_inr_amount(value: str | int | float | Decimal) -> Decimal:
    """Normalize an Indian monetary expression to a Decimal value in INR."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Amount must be a finite number.")
        return value.normalize()
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid monetary amount.")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        dec = Decimal(str(value))
        if not dec.is_finite():
            raise ValueError("Amount must be a finite number.")
        return dec.normalize()

    text = value.strip()
    if not text:
        raise ValueError("Amount string must not be empty.")

    extracted = extract_inr_amounts(text)
    if len(extracted) == 1:
        return extracted[0]

    plain = _to_decimal(text)
    if plain is not None:
        if not plain.is_finite():
            raise ValueError("Amount must be a finite number.")
        return plain.normalize()

    stripped = re.sub(
        rf"\b(?:rupees?|inr|rs\.?)\b|₹", "", text, flags=re.IGNORECASE
    ).strip()
    word_val = _parse_word_number_phrase(stripped)
    if word_val is not None:
        return word_val.normalize()

    raise ValueError(f"Could not parse Indian monetary amount: {value!r}")


def extract_inr_amounts(text: str) -> list[Decimal]:
    """Extract normalized INR amounts (numeric and spoken Indian-scale phrases) from text."""
    amounts: list[Decimal] = []
    for match in _AMOUNT_PATTERN.finditer(text):
        if match.group("pre_num"):
            num = _to_decimal(match.group("pre_num"))
            scale_raw = (match.group("pre_scale") or "").lower()
            scale = _SCALE_WORDS.get(scale_raw, Decimal("1"))
            if num is not None:
                amounts.append((num * scale).normalize())
        elif match.group("post_num"):
            num = _to_decimal(match.group("post_num"))
            scale_raw = (match.group("post_scale") or "").lower()
            scale = _SCALE_WORDS.get(scale_raw, Decimal("1"))
            if num is not None:
                amounts.append((num * scale).normalize())
        elif match.group("unit_num"):
            num = _to_decimal(match.group("unit_num"))
            if num is not None:
                amounts.append(num.normalize())
        elif match.group("paise_num"):
            num = _to_decimal(match.group("paise_num"))
            if num is not None:
                amounts.append((num / Decimal("100")).normalize())
        elif match.group("spoken_cur"):
            val = _parse_word_number_phrase(match.group("spoken_cur"))
            if val is not None:
                amounts.append(val.normalize())
    return amounts


def normalize_identifier(value: str) -> str:
    """Normalize an order/bundle identifier (e.g. 'order B-17', 'b17' -> 'B17').

    Distinguishes harmless casing/hyphen/whitespace formatting from real
    corruption such as underscores (`B_17`), missing letter prefixes (`order 17`),
    or substituted prefixes (`PO_17`).
    """
    text = value.strip()
    if not text:
        raise ValueError("Identifier must not be empty.")
    if "_" in text:
        raise ValueError(f"Identifier contains unexpected underscore (possible corruption): {value!r}")
    match = _IDENTIFIER_PATTERN.search(text)
    if match:
        return f"{match.group(1).upper()}{match.group(2)}"
    cleaned = re.sub(
        r"^(?:order|bundle|invoice|ticket|ref|reference|id)\s*(?:#|no\.?|number)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[-\s#]+", "", cleaned).upper()
    if not cleaned:
        raise ValueError(f"Could not normalize identifier: {value!r}")
    return cleaned


def extract_identifiers(text: str, *, include_bare: bool = False) -> list[str]:
    """Extract normalized order/bundle identifiers mentioned in free text."""
    results = [f"{m.group(1).upper()}{m.group(2)}" for m in _IDENTIFIER_PATTERN.finditer(text)]
    if include_bare:
        for m in _BARE_ID_PATTERN.finditer(text):
            prefix = m.group(1).upper()
            if prefix in _ID_STOPWORDS:
                continue
            code = f"{prefix}{m.group(2)}"
            if code not in results:
                results.append(code)
    return results


def normalize_quantity(value: str | int | float | Decimal) -> Decimal:
    """Normalize a quantity expression (e.g. 'three units' or '3') to Decimal."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Quantity must be a finite number.")
        return value.normalize()
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid quantity.")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        dec = Decimal(str(value))
        if not dec.is_finite():
            raise ValueError("Quantity must be a finite number.")
        return dec.normalize()

    text = value.strip()
    if not text:
        raise ValueError("Quantity must not be empty.")

    plain = _to_decimal(text)
    if plain is not None:
        if not plain.is_finite():
            raise ValueError("Quantity must be a finite number.")
        return plain.normalize()

    extracted = extract_quantities(text)
    if len(extracted) == 1:
        return extracted[0]

    stripped = re.sub(
        rf"\b{_QUANTITY_UNITS_RE}\b", "", text, flags=re.IGNORECASE
    ).strip()
    word_val = _parse_word_number_phrase(stripped)
    if word_val is not None:
        return word_val.normalize()

    raise ValueError(f"Could not parse quantity: {value!r}")


def extract_quantities(text: str, *, include_bare: bool = False) -> list[Decimal]:
    """Extract normalized numeric or spoken-word quantities."""
    found: list[tuple[int, Decimal]] = []
    seen_positions: set[int] = set()
    for match in _PAIRED_NUMERIC_QTY_PATTERN.finditer(text):
        n1 = _to_decimal(match.group(1))
        n2 = _to_decimal(match.group(2))
        if n1 is not None:
            found.append((match.start(1), n1.normalize()))
            seen_positions.add(match.start(1))
        if n2 is not None:
            found.append((match.start(2), n2.normalize()))
            seen_positions.add(match.start(2))
    for match in _NUMERIC_QTY_PATTERN.finditer(text):
        if match.start(1) in seen_positions:
            continue
        num = _to_decimal(match.group(1))
        if num is not None:
            found.append((match.start(), num.normalize()))
    for match in _WORD_QTY_PATTERN.finditer(text):
        word = match.group(1).lower()
        found.append((match.start(), Decimal(_NUMBER_WORDS[word]).normalize()))

    if not found and include_bare:
        for match in _BARE_NUMBER_WORD_PATTERN.finditer(text):
            tok = match.group(1).lower()
            if tok in _NUMBER_WORDS:
                found.append((match.start(), Decimal(_NUMBER_WORDS[tok]).normalize()))
            else:
                num = _to_decimal(tok)
                if num is not None:
                    found.append((match.start(), num.normalize()))

    found.sort(key=lambda pair: pair[0])
    return [val for _, val in found]
