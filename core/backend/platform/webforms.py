"""
Einsendungen von Formularen der Webseite lesen - fuer jedes Modul, das sie annimmt (Kampagnen:
Leads, Tickets: Anfragen).

Wie OpnForm sendet (`AbstractIntegrationHandler::formatWebhookData`):

```json
{"form_id": 1, "form_title": "Kontakt", "form_slug": "kontakt",
 "submission": {"E-Mail": "a@b.de", …},                          // alt, nach Feldnamen
 "data": {"<feld-id>": {"name": "E-Mail", "value": "a@b.de", "type": "email"}, …},
 "submission_id": 42, "meta": {…}}
```

Mit Geheimnis schickt OpnForm `X-Webhook-Signature: sha256=<HMAC-SHA256 des Rumpfs>`.
"""

from __future__ import annotations

import hashlib
import hmac
import re

#: Groesser nimmt kein Modul eine Einsendung an.
MAX_BODY = 512 * 1024


def key(name: str) -> str:
    """Ein Feldname zum Vergleichen: klein, ohne Zeichen dazwischen (`E-Mail` → `email`)."""
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("ß", "ss"))


def signature_ok(secret: str, body: bytes, header: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, (header or "").strip())


def _scalar(value) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()


def text(value) -> str:
    """
    Ein Feldwert als Text - Mehrfachauswahl (eine flache Liste) mit Komma, nichts Verschachteltes:
    jeder Wert wird genau einmal gelesen, verschachtelte Listen zaehlen nicht.
    """
    if isinstance(value, list):
        return ", ".join(part for part in map(_scalar, value) if part)
    return _scalar(value)


def parse(body: bytes):
    """Der Rumpf als JSON - `ValueError` auch fuer zu tief Verschachteltes (sonst `RecursionError`)."""
    import json

    try:
        return json.loads(body or b"{}")
    except RecursionError as error:
        raise ValueError("zu tief verschachtelt") from error


def fields(payload: dict) -> dict[str, str]:
    """`{Feldname: Wert}` - aus `data` (neu), sonst aus `submission` (alt)."""
    found: dict[str, str] = {}
    data = payload.get("data")
    if isinstance(data, dict):
        for entry in data.values():
            if isinstance(entry, dict) and entry.get("name"):
                found[str(entry["name"])[:200]] = text(entry.get("value"))[:5000]
    if not found and isinstance(payload.get("submission"), dict):
        found = {str(k)[:200]: text(v)[:5000] for k, v in payload["submission"].items()}
    return found


def pick(values: dict[str, str], names: tuple[str, ...]) -> str:
    """Der erste Wert, dessen Feldname (nach `key`) in `names` steht."""
    by_key = {key(name): value for name, value in values.items()}
    return next((by_key[n] for n in names if by_key.get(n)), "")
