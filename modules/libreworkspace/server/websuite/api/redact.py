"""Geheimnisse schwaerzen, bevor Logs und Ausgaben den Server verlassen.

Logs von Containern und Diensten enthalten gelegentlich, was nie hinaus soll:
ein Passwort in einer Verbindungsadresse, ein Token in einer Kopfzeile, einen
privaten Schluessel beim Start. Die Seite „Gesundheit“ zeigt Logzeilen, der
Bericht nimmt sie mit - also wird hier geschwaerzt, in der Erweiterung, bevor
die Antwort an modulstack.app geht.

Bekannte Muster, kein Versprechen: lieber eine harmlose Kennung zu viel
geschwaerzt (lange Hex- oder Base64-Folgen) als ein Schluessel zu wenig.
"""

import re

MASK = "[geschwärzt]"

#: Namen, deren Wert ein Geheimnis ist: ``password=…``, ``"token": "…"``, ``API_KEY: …``.
_SECRET_NAME = (
    r"(?:[A-Za-z0-9_.-]*?(?:passw(?:or)?d|passwort|kennwort|pwd|secret|token|api[_-]?key|apikey|"
    r"access[_-]?key|private[_-]?key|client[_-]?secret|credential|auth[_-]?key|session[_-]?id|cookie)"
    r"[A-Za-z0-9_.-]*)"
)

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|\Z)",
    re.S,
)
_AUTH_HEADER = re.compile(r"(?i)\b((?:proxy-)?authorization\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\r\n,;]+)")
_BEARER = re.compile(r"(?i)\b(bearer|basic|token)\s+[A-Za-z0-9._~+/=-]{8,}")
_URL_CREDENTIALS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^/\s:@]+):[^@\s/]+@")
_QUOTED_PAIR = re.compile(rf"(?i)([\"']{_SECRET_NAME}[\"']\s*[:=]\s*)(\"[^\"]*\"|'[^']*')")
_PAIR = re.compile(rf"(?i)(\b{_SECRET_NAME}\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&\"'}}\]]+)")
#: Befehlszeilen (Server 0.1.5, Protokoll): ``mysql -pGeheim``, ``sshpass -p Geheim``, ``--password Geheim``.
_MYSQL_P = re.compile(r"(?i)(\b(?:mysql|mariadb|mysqldump|mariadb-dump|mysqladmin|mariadb-admin)\b[^\n]*?\s-p)(?!\s)([^\s'\"]+|'[^']*'|\"[^\"]*\")")
_SSHPASS = re.compile(r"(\bsshpass\s+-p\s*)(\S+)")
_FLAG_VALUE = re.compile(rf"(?i)((?<![\w-])--?{_SECRET_NAME}\s+)(?!-)(\"[^\"]*\"|'[^']*'|\S+)")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{32,}\b")
_LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{40,}={0,2}(?![A-Za-z0-9+/_-])")


def _token(match: re.Match) -> str:
    value = match.group(0)
    # Pfade und Woerter ohne Ziffern lassen: ein Token mischt Buchstaben und Ziffern.
    if "/" in value.strip("/") and value.count("/") > 2:
        return value
    if not (re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
        return value
    return MASK


def text(value: str) -> str:
    """Eine Zeile oder ein Block, geschwaerzt."""
    if not value:
        return value
    out = _PRIVATE_KEY.sub("[privater Schlüssel geschwärzt]", value)
    out = _AUTH_HEADER.sub(lambda m: m.group(1) + MASK, out)
    out = _BEARER.sub(lambda m: f"{m.group(1)} {MASK}", out)
    out = _URL_CREDENTIALS.sub(lambda m: f"{m.group(1)}:{MASK}@", out)
    out = _QUOTED_PAIR.sub(lambda m: f'{m.group(1)}"{MASK}"', out)
    out = _PAIR.sub(lambda m: m.group(1) + MASK if MASK not in m.group(2) else m.group(0), out)
    out = _MYSQL_P.sub(lambda m: m.group(1) + MASK, out)
    out = _SSHPASS.sub(lambda m: m.group(1) + MASK, out)
    out = _FLAG_VALUE.sub(lambda m: m.group(1) + MASK if MASK not in m.group(2) else m.group(0), out)
    out = _JWT.sub(MASK, out)
    out = _LONG_HEX.sub(MASK, out)
    out = _LONG_TOKEN.sub(_token, out)
    return out


def lines(values: list[str]) -> list[str]:
    """Logzeilen: ein privater Schluessel ueber mehrere Zeilen wird als Ganzes geschwaerzt."""
    joined = text("\n".join(values))
    return joined.split("\n") if joined else []
