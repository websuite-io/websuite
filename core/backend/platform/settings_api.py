"""
Konto- und Modul-Einstellungen in **einem** Schreibvorgang.

Vorher lagen alle Einstellungen in einer Zeile, und die Einstellungsseite konnte
sie mit einem einzigen PATCH sichern: keine Teilerfolge, keine Reihenfolge. Seit
die Plattform- und die Modulwerte in getrennten Zeilen stehen, waeren das zwei
Anfragen - und wenn die zweite scheitert, haette der Benutzer die Haelfte
gespeichert, ohne es zu merken.

Dieser Endpunkt haelt das alte Versprechen: ein Aufruf, eine Transaktion,
entweder alles oder nichts.
"""

from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform.models import ModuleSettings, UserSettings
from core.backend.registry.state import is_enabled
from core.backend.i18n import tr

router = Router()

#: Was die Plattform an ihrer eigenen Zeile schreiben laesst. Alles andere wird
#: verworfen - eine Spalte, die der Browser nicht kennen soll, soll er auch nicht
#: setzen koennen.
PLATFORM_FIELDS = ("theme", "theme_saved_at", "brightness", "accent", "language")

#: Was `language` sein darf - eine unbekannte Sprache waere eine Oberflaeche
#: ohne Texte.
LANGUAGES = tuple(code for code, _ in UserSettings.LANGUAGES)


@router.post("", auth=django_auth)
def save_settings(request, body: dict = Body(...)):
    """
    `{"platform": {...}, "modules": {"scripts": {...}}}`

    Module werden **einzeln** geschrieben, nicht als ein Blob. Wer nur sein
    eigenes Modul mitsendet, laesst die anderen unberuehrt - das ist der
    Unterschied, der ein gemeinsames JSON-Feld ausgeschlossen hat.
    """
    platform = body.get("platform")
    modules = body.get("modules")

    if platform is not None and not isinstance(platform, dict):
        raise HttpError(400, tr("'platform' muss ein Objekt sein."))
    if modules is not None and not isinstance(modules, dict):
        raise HttpError(400, tr("'modules' muss ein Objekt sein."))

    with transaction.atomic():
        if platform:
            if "language" in platform and platform["language"] not in LANGUAGES:
                raise HttpError(400, tr("Unbekannte Sprache: {language}.", language=repr(platform['language'])))
            defaults = {k: v for k, v in platform.items() if k in PLATFORM_FIELDS}
            UserSettings.objects.update_or_create(user=request.user, defaults=defaults)

        for name, values in (modules or {}).items():
            if not isinstance(values, dict):
                raise HttpError(400, tr("Die Einstellungen von {name} müssen ein Objekt sein.", name=repr(name)))
            if not is_enabled(str(name)):
                raise HttpError(409, tr("Das Modul {name} ist abgeschaltet.", name=repr(name)))
            ModuleSettings.objects.update_or_create(
                user=request.user, module=str(name), defaults={"values": values}
            )

    return {"ok": True}


@router.get("", auth=django_auth)
def read_settings(request):
    """Beides auf einmal, damit die Seite nicht zweimal fragen muss."""
    konto = UserSettings.objects.filter(user=request.user).first()
    module = {
        row.module: row.values
        for row in ModuleSettings.objects.filter(user=request.user)
    }

    return {
        "platform": {
            "theme": konto.theme if konto else {},
            "theme_saved_at": konto.theme_saved_at.isoformat() if konto and konto.theme_saved_at else None,
            "brightness": konto.brightness if konto else UserSettings.SYSTEM,
            "accent": konto.accent if konto else "blau",
            "language": konto.language if konto else "",
        },
        "modules": module,
    }
