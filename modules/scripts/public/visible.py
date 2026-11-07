"""Ob ein Konto ein Skript sieht - fuer Module, die eine Skript-Kennung speichern (CRM-Anrufe)."""


def visible_script_title(user, script_id) -> str | None:
    """
    Der Titel des Skripts, wenn das Konto es sieht (eigen oder geteilt, derselbe Weg wie `/api/db`),
    sonst `None` - auch fuer eine unlesbare Kennung.
    """
    from django.core.exceptions import ValidationError

    from core.backend.database.sharing import condition
    from core.backend.registry import TABLES

    from modules.scripts.backend.models import Script

    if not script_id:
        return None
    try:
        found = Script.objects.filter(condition(TABLES["scripts"], user)).filter(pk=script_id).first()
    except (ValueError, ValidationError):
        return None
    return found.title if found is not None else None


def visible_sections(user, script_id, section_ids) -> list[tuple[str, str]] | None:
    """
    Titel und Text der Abschnitte `section_ids` eines Skripts, das das Konto sieht (eigen oder
    geteilt), in der genannten Reihenfolge, als `[(titel, text)]` - fuer `scripts.coach` (1.0).
    `None`, wenn es das Skript fuer das Konto nicht gibt oder ein Abschnitt nicht dazugehoert -
    dieselbe Antwort wie „gibt es nicht“, auch fuer unlesbare Kennungen.
    """
    import uuid

    from core.backend.database.sharing import condition
    from core.backend.registry import TABLES

    from modules.scripts.backend.models import Script, ScriptSection

    try:
        script_pk = uuid.UUID(str(script_id))
        ids = [uuid.UUID(str(value)) for value in section_ids]
    except (TypeError, ValueError):
        return None
    script = Script.objects.filter(condition(TABLES["scripts"], user)).filter(pk=script_pk).first()
    if script is None or not ids:
        return None
    found = {s.pk: s for s in ScriptSection.objects.filter(script=script, pk__in=ids)}
    if len(found) != len(set(ids)):
        return None
    return [(found[pk].title or "", found[pk].section_text or "") for pk in dict.fromkeys(ids)]
