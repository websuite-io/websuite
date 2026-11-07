"""
Begriffe ueberschreiben - `/api/i18n/overrides` (Core 1.3.4, Einstellungen → Begriffe).

Ein Admin ersetzt Texte der Oberflaeche fuer diese Instanz: „Anliegen“ heisst hier „Tickets“. Die
Oberflaeche laedt die eigenen Texte beim Start, `t()` nimmt sie vor dem Katalog
(`core/frontend/i18n/translate.ts`).

- **Lesen ohne Anmeldung** (`ANONYMOUS` im Sicherheitsvertrag): die Anmeldeseite und das Portal zeigen
  Texte, bevor jemand angemeldet ist, und ein Portal-Konto soll dieselben Begriffe sehen
  (`portal_gate.READ_ONLY_PATHS`). Heraus gehen nur die eigenen Texte - Woerter der Oberflaeche,
  keine Daten, kein Name, wer sie schrieb.
- **Schreiben nur Administratoren, nur mit Sitzung** (`SESSION_ONLY` in `access.py`).
- **Text bleibt Text:** kein HTML (`<b>`, `<script>` …) - die Oberflaeche zeigt ohnehin nur Text,
  aber ein Begriff landet auch in Titeln und spaeter vielleicht in Mails. Geprueft wird hier nur die
  Form (Schluessel, Laenge, kein HTML); ob der Schluessel existiert und die Platzhalter passen, kennt
  nur der Katalog im Frontend - dort gilt ein unpassender Text nicht.
"""

import re

from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.i18n import LANGUAGES, tr

from .models import TermOverride

router = Router()

#: Schluessel wie im Katalog: Bereich, Punkte, camelCase (`tickets.list.title`).
KEY = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}$")
#: Ein Tag (`<b>`, `</p>`, `<!--`, `<?`) - „a < b“ bleibt erlaubt.
TAG = re.compile(r"<[A-Za-z/!?]")
MAX_TEXT = 2000
#: Je Sprache - mehr Schluessel hat der Katalog nicht.
MAX_ENTRIES = 10000


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Begriffe ändert nur ein Administrator."))


def overview() -> dict:
    result: dict[str, dict[str, str]] = {lang: {} for lang in LANGUAGES}
    for key, lang, text in TermOverride.objects.values_list("key", "lang", "text"):
        if lang in result:
            result[lang][key] = text
    return result


def clean_text(key: str, text) -> str:
    """Der Text, wie er gespeichert wird - leer heisst: zurueck auf den Katalog."""
    if text is None:
        return ""
    if not isinstance(text, str):
        raise HttpError(400, tr("Der Text zu {key} muss Text sein.", key=key))
    text = text.strip()
    if len(text) > MAX_TEXT:
        raise HttpError(400, tr("Der Text zu {key} ist länger als {max} Zeichen.", key=key, max=MAX_TEXT))
    if TAG.search(text):
        raise HttpError(400, tr("Der Text zu {key} enthält HTML - Begriffe sind nur Text.", key=key))
    if any(ord(c) < 32 and c not in "\n\t" for c in text):
        raise HttpError(400, tr("Der Text zu {key} enthält Steuerzeichen.", key=key))
    return text


def clean_changes(body: dict) -> dict[str, dict[str, str]]:
    """`{"de": {key: text|null}, "en": {…}}` geprueft - ganz oder gar nicht."""
    if not isinstance(body, dict):
        raise HttpError(400, tr("Ungültige Anfrage."))
    changes: dict[str, dict[str, str]] = {}
    for lang, entries in body.items():
        if lang not in LANGUAGES:
            raise HttpError(400, tr("Unbekannte Sprache {lang}.", lang=str(lang)[:8]))
        if not isinstance(entries, dict) or len(entries) > MAX_ENTRIES:
            raise HttpError(400, tr("Ungültige Anfrage."))
        clean: dict[str, str] = {}
        for key, text in entries.items():
            if not isinstance(key, str) or not KEY.match(key):
                raise HttpError(400, tr("Ungültiger Schlüssel {key}.", key=str(key)[:80]))
            clean[key] = clean_text(key, text)
        changes[lang] = clean
    return changes


def apply(changes: dict[str, dict[str, str]], *, replace: bool = False) -> int:
    """Schreiben - leerer Text loescht. `replace`: alles andere faellt weg (Sicherung „ersetzen“)."""
    count = 0
    with transaction.atomic():
        if replace:
            TermOverride.objects.all().delete()
        for lang, entries in changes.items():
            for key, text in entries.items():
                if text:
                    TermOverride.objects.update_or_create(key=key, lang=lang, defaults={"text": text})
                    count += 1
                else:
                    TermOverride.objects.filter(key=key, lang=lang).delete()
        for lang in LANGUAGES:
            if TermOverride.objects.filter(lang=lang).count() > MAX_ENTRIES:
                raise HttpError(400, tr("Mehr als {max} eigene Texte je Sprache gehen nicht.", max=MAX_ENTRIES))
    return count


@router.get("/overrides", auth=None)
def list_overrides(request):
    """Die eigenen Texte dieser Instanz, je Sprache - auch fuer die Anmeldeseite und das Portal."""
    return overview()


@router.put("/overrides")
def set_overrides(request, body: dict = Body(...)):
    """
    Eigene Texte setzen oder zuruecknehmen: `{"de": {"tickets.title": "Anliegen"}, "en": {…}}`;
    `null` oder leer nimmt einen zurueck. Fuer einen Begriff, „Ersetzen in allen Texten“ und das
    Anpassungspaket (YAML) derselbe Weg.
    """
    require_admin(request)
    apply(clean_changes(body))
    return overview()
