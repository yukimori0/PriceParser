from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

_DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_INT_RE = re.compile(r"^[+-]?\d+$")

_DECIMAL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_GROUP_SEPARATORS = str.maketrans("", "", " \u00a0\u202f")
_UNIT_RATE_PRECISION = Decimal("0.000001")


class CbrParseError(Exception):
    pass


@dataclass(frozen=True)
class ParsedRate:
    code: str
    name: str
    nominal: int
    value: Decimal
    unit_rate: Decimal


@dataclass(frozen=True)
class ParsedRates:
    date: date
    rates: list[ParsedRate]


def parse(xml: bytes) -> ParsedRates:
    try:
        root = ET.fromstring(xml)
    except (ET.ParseError, LookupError, ValueError) as ex:
        raise CbrParseError("Ответ ЦБ не является корректным XML.") from ex

    if _local_name(root.tag) != "ValCurs":
        raise CbrParseError("В ответе ЦБ нет элемента ValCurs.")

    date_text = root.get("Date")
    rates_date = _parse_date(date_text)
    if rates_date is None:
        raise CbrParseError(f"Некорректная дата в ответе ЦБ: '{date_text or ''}'.")

    rates = [_parse_valute(valute) for valute in root.findall("Valute")]
    return ParsedRates(rates_date, rates)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_date(text: str | None) -> date | None:
    if text is None or not _DATE_RE.match(text):
        return None
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        return None


def _parse_valute(valute: ET.Element) -> ParsedRate:
    code = _required(valute, "CharCode").upper()
    name = _required(valute, "Name")

    nominal_text = _required(valute, "Nominal")
    nominal = int(nominal_text) if _INT_RE.match(nominal_text) else 0
    if nominal <= 0:
        raise CbrParseError(f"Некорректный номинал {code}: '{nominal_text}'.")

    value = _parse_decimal(_required(valute, "Value"), code)

    unit_element = valute.find("VunitRate")
    if unit_element is None:
        unit_rate = (value / nominal).quantize(_UNIT_RATE_PRECISION, rounding=ROUND_HALF_EVEN).normalize()
    else:
        unit_rate = _parse_decimal((unit_element.text or "").strip(), code)

    return ParsedRate(code, name, nominal, value, unit_rate)


def _required(valute: ET.Element, element: str) -> str:
    child = valute.find(element)
    text = (child.text or "").strip() if child is not None else ""
    if not text:
        raise CbrParseError(f"У валюты {valute.get('ID') or ''} нет поля {element}.")
    return text


def _parse_decimal(text: str, code: str) -> Decimal:
    normalized = text.strip().translate(_GROUP_SEPARATORS).replace(",", ".")
    if _DECIMAL_RE.match(normalized):
        try:
            return Decimal(normalized)
        except InvalidOperation:
            pass
    raise CbrParseError(f"Некорректное значение курса {code}: '{text}'.")
