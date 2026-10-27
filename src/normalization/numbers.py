from __future__ import annotations

import math
import re
from decimal import Decimal, InvalidOperation


_EMPTY_VALUES = {"", "-", "--", "—", "–", "n/a", "na", "nan", "null", "none"}
_DOT_GROUPED_INTEGER = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
_COMMA_GROUPED_INTEGER = re.compile(r"^\d{1,3}(?:,\d{3})+$")
_NORMALIZED_NUMBER = re.compile(r"^\d+(?:\.\d+)?$")


def parse_financial_number(value: object) -> Decimal | None:
    """Türkçe/uluslararası finansal sayı gösterimini ``Decimal`` değerine çevir.

    Boş değerler ``None`` olur. Sıfır her zaman gerçek bir sayı olarak korunur.
    Parantezli negatifler ve Unicode eksi işaretleri desteklenir.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean bir değer finansal sayı olarak kullanılamaz")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if math.isinf(value):
            raise ValueError("Sonsuz değer finansal sayı olarak kullanılamaz")
        return Decimal(str(value))

    text = str(value).strip().replace("\xa0", " ")
    if text.casefold() in _EMPTY_VALUES:
        return None

    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1].strip()

    text = text.replace("−", "-").replace("–", "-").replace("—", "-")
    sign = ""
    if text[:1] in {"+", "-"}:
        sign, text = text[0], text[1:]
    if negative:
        if sign:
            raise ValueError(f"Geçersiz finansal sayı: {value!r}")
        sign = "-"

    text = text.replace(" ", "").replace("'", "")
    if not text:
        return None

    if "." in text and "," in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        if _COMMA_GROUPED_INTEGER.fullmatch(text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
    elif "." in text and _DOT_GROUPED_INTEGER.fullmatch(text):
        text = text.replace(".", "")

    if not _NORMALIZED_NUMBER.fullmatch(text):
        raise ValueError(f"Geçersiz finansal sayı: {value!r}")

    try:
        return Decimal(f"{sign}{text}")
    except InvalidOperation as error:
        raise ValueError(f"Geçersiz finansal sayı: {value!r}") from error
