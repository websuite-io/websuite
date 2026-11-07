"""
Was der Server sagt, in der Sprache dessen, der fragt.

Die Oberflaeche uebersetzt seit 25.10.2026 alles mit `t()`; die Meldungen des
Servers (`HttpError(400, "…")`, Mails, Schritte des Installers) waren deutsch,
und auf Englisch stand dann ein deutscher Satz mitten in der Seite.

**Warum der Server selbst uebersetzt** und nicht nur einen Schluessel schickt,
den die Seite uebersetzt: Nicht nur die Seite liest die Meldungen. Ein Skript
mit API-Schluessel, MCP und Mails haben keine Seite dazwischen. So bleibt die
Antwort `{"detail": "…"}`, wie django-ninja sie schickt, und kein Leser muss
etwas Neues lernen.

**Warum Woerterbuecher und nicht gettext:** `.po`/`.mo` brauchen `msgfmt` beim
Bauen und einen zweiten Weg neben `messages.ts`. Hier steht der deutsche Satz im
Code (er ist Vorgabe und Rueckfall), das Englische daneben in `messages.py`:

    from core.backend.i18n import tr

    raise HttpError(400, tr("Das Modul {name} gibt es nicht.", name=name))

    # modules/crm/backend/messages.py
    en = {"Das Modul {name} gibt es nicht.": "There is no module {name}."}

Die Kataloge: der des Core in `core/backend/i18n/messages.py`, sonst
`messages.py` neben der `apps.py` jeder installierten App (Modul, Erweiterung,
Core-Erweiterung) - der Core sucht sie ueber die App-Liste von Django und kennt
kein Modul beim Namen. Fehlt ein Satz, steht der deutsche da;
`test_i18n.py` meldet jeden `tr("…")` ohne Englisch.

Welche Sprache gilt, setzt `middleware.LanguageMiddleware` je Anfrage, mit
Djangos `translation.activate` - damit sprechen auch Djangos eigene Meldungen
(die Passwortregeln) die Sprache des Kontos.
"""

import re
from importlib import import_module
from importlib.util import find_spec

from django.apps import apps
from django.conf import settings
from django.utils import translation

#: Die Sprachen, die es gibt. Deutsch ist Vorgabe und immer vollstaendig.
LANGUAGES = ("de", "en")
DEFAULT = "de"

_PLACEHOLDER = re.compile(r"\{(\w+)\}")

_catalogs: dict[str, dict[str, str]] | None = None


def _load() -> dict[str, dict[str, str]]:
    """Alle Kataloge, einmal gelesen: der des Core, dann die der Apps."""
    from . import messages as core_messages

    merged: dict[str, dict[str, str]] = {lang: {} for lang in LANGUAGES if lang != DEFAULT}
    sources = [core_messages]
    for config in apps.get_app_configs():
        name = f"{config.name}.messages"
        if not config.name.startswith(("core.", "modules.", "products.")):
            continue
        try:
            found = find_spec(name)
        except ModuleNotFoundError:
            found = None
        if found is not None:
            sources.append(import_module(name))
    for source in sources:
        for lang in merged:
            merged[lang].update(getattr(source, lang, {}) or {})
    return merged


def catalogs() -> dict[str, dict[str, str]]:
    global _catalogs
    if _catalogs is None:
        # Vor `django.setup()` (Einstellungen, Start) gibt es keine Apps - dann deutsch,
        # und beim naechsten Mal noch einmal versuchen.
        if not apps.ready:
            return {}
        _catalogs = _load()
    return _catalogs


def reset() -> None:
    """Die Kataloge neu lesen (Tests)."""
    global _catalogs
    _catalogs = None


def fill(text: str, values: dict) -> str:
    """`{name}` einsetzen - nur Namen, kein `format()` (kein `{0.__class__}` aus Daten)."""
    if not values:
        return text
    return _PLACEHOLDER.sub(lambda m: str(values[m[1]]) if m[1] in values else m[0], text)


def current() -> str:
    """Die Sprache, die gerade gilt - `de` oder `en`. Ohne Django-Einstellungen die Vorgabe."""
    if not settings.configured:
        return DEFAULT
    lang = (translation.get_language() or DEFAULT)[:2]
    return lang if lang in LANGUAGES else DEFAULT


def tr(text: str, /, **values) -> str:
    """
    `text` (deutsch) in der Sprache, die gerade gilt, mit `{name}` aus `values`.

    Ein Satz ohne Eintrag kommt deutsch zurueck. Darum ist `tr` auch fuer
    Meldungen ungefaehrlich, die (noch) keiner uebersetzt hat.
    """
    return show(text, values)


def show(text: str, values: dict) -> str:
    """Wie `tr`, aber mit einem Satz, der nicht im Quelltext steht - ein gespeicherter (`tr_later`)."""
    lang = current()
    if lang != DEFAULT:
        text = catalogs().get(lang, {}).get(text, text)
    return fill(text, values)


def tr_later(text: str, /, **values) -> dict:
    """
    Ein Satz, der erst beim Anzeigen uebersetzt wird: `{"key": text, "values": values}`. Fuer Texte, die
    gespeichert werden (Ergebnis der Demo-Daten) und dann in der Sprache dessen erscheinen sollen, der sie
    liest - gelesen mit `show(key, values)`. Der Scan (`scan.py`) prueft ihn wie `tr`.
    """
    return {"key": text, "values": values}


def from_header(header: str) -> str:
    """
    Die Sprache aus `Accept-Language`, nach der Regel der Oberflaeche
    (`core/frontend/i18n/i18n.svelte.ts`): Deutsch, wenn der Browser Deutsch
    nennt, sonst Englisch. Ohne Kopf (Skript, curl) die Vorgabe.
    """
    if not header.strip():
        return DEFAULT
    tags = [part.split(";")[0].strip().lower() for part in header.split(",")]
    if any(tag == "de" or tag.startswith("de-") for tag in tags):
        return "de"
    return DEFAULT if tags == ["*"] else "en"


def chosen_language(user) -> str | None:
    """Die Sprache, die ein Konto gewaehlt hat (`user_settings.language`) - oder None."""
    if user is None or not getattr(user, "pk", None):
        return None
    from core.backend.platform.models import UserSettings

    chosen = UserSettings.objects.filter(user_id=user.pk).values_list("language", flat=True).first()
    return chosen if chosen in LANGUAGES else None


def language_of(user, header: str = "") -> str:
    """Die Sprache eines Kontos, sonst die aus dem Kopf."""
    return chosen_language(user) or from_header(header)


def recipient_language(user) -> str:
    """
    Fuer eine Mail an `user`: die Sprache seines Kontos, sonst die, die gerade gilt -
    wer ein Konto anlegt oder ein Passwort anfordert, spricht meist die Sprache des Empfaengers.
    """
    return chosen_language(user) or current()


def use_account_language(user, request) -> None:
    """
    Fuer diese Anfrage die Sprache des Kontos setzen - wo das Konto erst nach der
    Middleware bekannt ist (API-Schluessel, MCP). Zurueckgesetzt wird in der Middleware.
    """
    translation.activate(language_of(user, request.headers.get("Accept-Language", "")))


def override(lang: str):
    """`with override("en"): …` - fuer Mails an jemand anderen als den Fragenden."""
    return translation.override(lang if lang in LANGUAGES else DEFAULT)

