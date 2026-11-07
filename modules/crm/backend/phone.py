"""
Telefonnummern: gespeichert in Teilen, gewaehlt und angezeigt in zwei Formaten.

Die Regel steht in `docs/module/crm/telefonnummern.md`, und
`modules/crm/frontend/lib/phone.ts` rechnet dieselbe - beide Tests pruefen
dieselben Beispiele.

| Teil        | Beispiel | Regel                                        |
|-------------|----------|----------------------------------------------|
| Land        | `+49`    | Plus und Ziffern                             |
| Vorwahl     | `30`     | Orts- oder Netzvorwahl **ohne** fuehrende 0  |
| Rufnummer   | `1234567`| nur Ziffern                                  |
| Durchwahl   | `12`     | nur Ziffern, optional                        |

- **Waehlen:** `tel:+49301234567;ext=12` - E.164 plus Durchwahl nach RFC 3966.
- **Anzeigen:** `+49 30 1234567-12` - nur zum Lesen, nie zum Waehlen.

Nichts wird still veraendert: eine fuehrende Null in der Vorwahl ist ein
Fehler, kein Grund, sie wegzuschneiden - sonst waehlte man aus einer
falsch erfassten Nummer still eine andere.
"""

import re

NON_DIGITS = re.compile(r"\D")


def check(country: str, area: str, number: str, extension: str = "") -> list[str]:
    """Was an diesen Teilen nicht stimmt - leer, wenn alles passt."""
    problems = []
    if not number and not area:
        return problems
    if not re.fullmatch(r"\+[1-9]\d{0,3}", country or ""):
        problems.append("Die Ländervorwahl beginnt mit + und einer Ziffer außer 0.")
    if area.startswith("0"):
        problems.append("Die Vorwahl steht ohne führende 0 - die Ländervorwahl ersetzt sie.")
    for name, value in (("Vorwahl", area), ("Rufnummer", number), ("Durchwahl", extension)):
        if NON_DIGITS.search(value or ""):
            problems.append(f"{name}: nur Ziffern.")
    if not number:
        problems.append("Die Rufnummer fehlt.")
    return problems


def dial(country: str, area: str, number: str, extension: str = "") -> str:
    """Der `tel:`-Link - leer, solange die Teile nicht stimmen."""
    if not number or check(country, area, number, extension):
        return ""
    link = f"tel:{country}{area}{number}"
    return f"{link};ext={extension}" if extension else link


def display(country: str, area: str, number: str, extension: str = "") -> str:
    """Zum Lesen: `+49 30 1234567-12`."""
    if not number:
        return ""
    text = " ".join(part for part in (country, area, number) if part)
    return f"{text}-{extension}" if extension else text


# --- Aus freier Eingabe (Import, Formular) ---------------------------------------

#: Laendervorwahlen, die eine Nummer ohne Leerzeichen (`+4915…`) eindeutig machen.
COUNTRIES = ("1", "31", "32", "33", "34", "39", "41", "43", "44", "45", "46", "47", "48", "49")


def split_phone(raw: str) -> dict | None:
    """
    `+49 15112345678` -> Land `+49`, Rufnummer `15112345678`, ohne Vorwahl.

    Die Vorwahl laesst sich ohne Verzeichnis nicht sicher abtrennen; leer gewaehlt
    wird dieselbe Nummer. `None`, wenn die Nummer so nicht zu deuten ist - dann
    bleibt das Feld leer, statt eine falsche Nummer zu speichern.
    """
    raw = raw.strip()
    if raw.startswith("00"):
        raw = "+" + raw[2:]
    compact = re.sub(r"[\s/().-]", "", raw)
    if compact.startswith("+"):
        digits = compact[1:]
        if not digits.isdigit():
            return None
        # `+49 151…`: das Leerzeichen trennt das Land ab; sonst die bekannten Vorwahlen.
        spaced = re.match(r"\+(\d{1,3})\s", raw)
        country = spaced.group(1) if spaced else next(
            (c for c in sorted(COUNTRIES, key=len, reverse=True) if digits.startswith(c)), ""
        )
        if not country:
            return None
        national = digits[len(country):].lstrip("0")
    elif compact.startswith("0") and compact.isdigit():
        country, national = "49", compact.lstrip("0")
    else:
        return None
    if len(national) < 5:
        return None
    return {"phone_country": f"+{country}", "phone_area": "", "phone_number": national, "phone_extension": ""}
