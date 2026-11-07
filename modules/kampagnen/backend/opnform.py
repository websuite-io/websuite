"""
Eine Einsendung von OpnForm lesen.

Wie der Webhook aussieht (OpnForm, `AbstractIntegrationHandler::formatWebhookData`):

```json
{"form_id": 1, "form_title": "Kontakt", "form_slug": "kontakt",
 "submission": {"E-Mail": "a@b.de", …},                          // alt, nach Feldnamen
 "data": {"<feld-id>": {"name": "E-Mail", "value": "a@b.de", "type": "email"}, …},
 "submission_id": 42,
 "meta": {"attribution": {"utm_source": "facebook", "gclid": "…"}}}
```

Mit Geheimnis schickt OpnForm `X-Webhook-Signature: sha256=<HMAC-SHA256 des Rumpfs>`. Felder und
Signatur liest der Core (`core/backend/platform/webforms.py`), hier steht, was nur Leads brauchen.
`meta.attribution` gibt es erst in neueren Fassungen; versteckte Felder mit denselben Namen
(`utm_source` …) gelten deshalb auch - und nur so kommen `li_fat_id` und die Besucher-Kennung
an, die OpnForm nicht kennt.
"""

from __future__ import annotations

from core.backend.platform.webforms import fields, key, parse, signature_ok, text  # noqa: F401 - gemeinsam mit den Tickets

from .models import CLICK_FIELDS, OTHER_PARAMETERS, UTM_FIELDS

PARAMETERS = (*UTM_FIELDS, *CLICK_FIELDS, *OTHER_PARAMETERS)

#: Rolle → Feldnamen, wie sie in Formularen heissen (klein, ohne Zeichen dazwischen).
ROLES = {
    "first_name": ("vorname", "firstname", "givenname"),
    "last_name": ("nachname", "lastname", "familienname", "surname"),
    "full_name": ("name", "vollername", "fullname", "ihrname", "vorundnachname"),
    "email": ("email", "emailadresse", "mail", "ihreemail", "ihreemailadresse"),
    "phone": ("telefon", "telefonnummer", "phone", "tel", "mobil", "handy", "rufnummer"),
    "company": ("firma", "unternehmen", "company", "organisation", "firmenname", "betrieb"),
    "role": ("position", "rolle", "funktion", "jobtitle", "jobtitel"),
    "message": ("nachricht", "message", "anliegen", "kommentar", "bemerkung", "ihrenachricht"),
    "visitor_id": ("besucher", "besucherkennung", "visitorid", "visitor"),
    "landing_page": ("landingpage", "seite", "pageurl", "url"),
}


class InvalidSubmission(ValueError):
    """Die Einsendung laesst sich nicht verwenden - die Meldung geht an OpnForm zurueck."""


def attribution(payload: dict, values: dict[str, str]) -> dict[str, str]:
    """UTM und Klick-Kennungen: `meta.attribution` von OpnForm, sonst versteckte Felder."""
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    given = meta.get("attribution") if isinstance(meta.get("attribution"), dict) else {}
    by_key = {key(name): value for name, value in values.items()}
    out = {}
    for parameter in PARAMETERS:
        value = text(given.get(parameter)) or by_key.get(key(parameter), "")
        if value:
            out[parameter] = value[:300]
    return out


def roles(values: dict[str, str], mapping: dict | None = None) -> dict[str, str]:
    """Rolle → Wert. Die Zuordnung des Formulars geht vor, sonst gilt der Name des Felds."""
    mapping = mapping or {}
    by_key = {key(name): value for name, value in values.items()}
    out = {}
    for role, names in ROLES.items():
        chosen = mapping.get(role)
        if chosen:
            out[role] = values.get(chosen, "") or by_key.get(key(chosen), "")
            continue
        out[role] = next((by_key[n] for n in names if by_key.get(n)), "")
    if out["full_name"] and not (out["first_name"] or out["last_name"]):
        first, _, last = out["full_name"].rpartition(" ")
        out["first_name"], out["last_name"] = first, last
    return out
