"""
Nummern lesbar zeigen (Core 1.3.8, „Nummern lesbar zeigen“) - das Gegenstueck zu `design/numbers.ts`.

Angezeigt wird eine Nummer wie `O3305PR1T1` mit Strichen zwischen den Gliedern (`O3305-PR1-T1`);
gespeichert, verlinkt, exportiert und gemailt wird immer die Form ohne Striche. Damit man findet, was man
sieht, nimmt die Suche die Striche wieder heraus: `compact_number("O3305-PR1-T1")` ist `O3305PR1T1`
(`OM-O3305-PR1` eines Unternehmens mit Kurzzeichen wird `OM-O3305PR1`). Der Core kennt kein Modul, nur die
Form: Glieder aus Buchstaben und Zahl, davor hoechstens ein Kurzzeichen mit Strich.
"""

import re

from django.db.models import Q

_COMPANY = re.compile(r"^[A-Z0-9]{2,6}\Z")
_PART = re.compile(r"^[A-Za-z]+\d+\Z")
_PARTS = re.compile(r"[A-Za-z]+\d+")
_CHAIN = re.compile(r"^(?:[A-Za-z]+\d+)+\Z")


def format_number(code: str | None) -> str:
    """`O3305PR1T1` -> `O3305-PR1-T1`; `OM-O3305PR1` -> `OM-O3305-PR1`; was nicht passt, bleibt."""
    value = (code or "").strip()
    company, rest = "", value
    head, dash, tail = value.partition("-")
    if dash and _COMPANY.match(head) and _CHAIN.match(tail):
        company, rest = head + "-", tail
    if not _CHAIN.match(rest):
        return value
    return company + "-".join(_PARTS.findall(rest))


def compact_number(text: str | None) -> str | None:
    """
    Die Form ohne Striche zu einer Nummer, die mit Strichen eingegeben wurde (`O3305-PR1-T1` -> `O3305PR1T1`,
    auch angefangen: `O3305-PR1`) - `None`, wenn der Text keine solche ist.
    """
    text = (text or "").strip()
    parts = text.split("-")
    if len(parts) < 2:
        return None
    company = ""
    if not _PART.match(parts[0]) and _COMPANY.match(parts[0].upper()):
        company, parts = parts[0].upper() + "-", parts[1:]
    if not parts or not all(_PART.match(p) for p in parts):
        return None
    joined = company + "".join(parts)
    return joined if joined != text else None


def number_condition(field: str, text: str | None, lookup: str = "iexact") -> Q | None:
    """Bedingung „`field` ist die Nummer, mit Strichen eingegeben“ - `None`, wenn der Text keine ist."""
    compact = compact_number(text)
    return Q(**{f"{field}__{lookup}": compact}) if compact else None
