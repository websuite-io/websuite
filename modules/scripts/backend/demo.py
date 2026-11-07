"""
Demo-Daten der Skripte (Core 1.3.7, Skript 1.0) - das Telefonskript mit Verzweigung und das Videoskript
(`public/demo.py`, wie `scripts_demo`) fuer beide Demo-Konten. Dazu, damit „im Team“ etwas zeigt: das
Telefonskript der Leitung ist mit der Gruppe „Vertrieb (Demo)“ geteilt (lesen), und beide Konten haben
schon geuebt - die Leitung fast alles, das Team die Haelfte, ein Teil ist faellig.

Mit `scale` > 1 (Leistungstest, Core 1.3.8) kommen `100 * (scale - 1)` Skripte mit je drei Abschnitten
dazu: bis zu `MASS_PER_ACCOUNT` fuer die Leitung, der Rest bei stillgelegten Konten `leistung-skripte-…`
mit ebenso vielen - wie ein grosser Vertrieb, nicht ein Mensch mit 100 000 Skripten (die Liste laedt alle
eigenen und geteilten auf einmal). Geloescht wird mit der Vorgabe.
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.i18n import tr_later

from ..public.demo import create_demo_phone_script, create_demo_video_script
from .models import LearningProgress, Script, ScriptSection

GROUP = "Vertrieb (Demo)"
#: Je Konto: Anteil der geuebten Abschnitte und wie sicher sie sitzen (0..15).
PRACTICE = (("admin", 1.0, 13), ("team", 0.5, 7))


def _practice(context, scripts: dict) -> None:
    rng = context.random("scripts")
    phone = scripts["admin"]
    sections = list(ScriptSection.objects.filter(script=phone).order_by("section_order"))
    for role, share, level in PRACTICE:
        user = getattr(context, role)
        for index, section in enumerate(sections):
            if index >= max(1, round(len(sections) * share)):
                break
            score = max(1, min(15, level + rng.randint(-2, 2)))
            due = context.now + timedelta(days=rng.randint(-2, 5))
            LearningProgress.objects.update_or_create(
                user=user, section=section,
                defaults={"reliability_score": score, "speech_score": max(0, score - rng.randint(0, 3)),
                          "last_practiced": context.now - timedelta(days=rng.randint(0, 6)), "due_at": due,
                          "cue_level": 1 + min(4, score // 4), "interval_min": 60 * 24},
            )


def _share(context, script) -> None:
    from django.contrib.auth.models import Group

    from core.backend.platform.models import Share

    Group.objects.get_or_create(name=GROUP)
    group = Group.objects.get(name=GROUP)
    for user in (context.admin, context.team):
        user.groups.add(group)
    Share.objects.get_or_create(table="scripts", row_id=script.pk, group=GROUP, defaults={"level": "read"})


#: So viele Skripte legt der Leistungstest hoechstens je Konto an - das Vierfache des Ziels fuer 1.0 (500).
MASS_PER_ACCOUNT = 2000


def _owners(context, count: int) -> list:
    """Die Leitung und so viele stillgelegte Konten, dass keines mehr als `MASS_PER_ACCOUNT` Skripte hat."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    owners = [context.admin]
    for n in range(1, -(-count // MASS_PER_ACCOUNT)):
        user, created = User.objects.get_or_create(username=f"leistung-skripte-{n:03d}", defaults={"is_active": False})
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        owners.append(user)
    return owners


def _mass(context) -> int:
    """Viele Skripte fuer den Leistungstest - schnell, ohne Signale je Zeile."""
    count = 100 * (context.scale - 1)
    if count <= 0:
        return 0
    owners = _owners(context, count)
    scripts = Script.objects.bulk_create(
        [Script(user=owners[i // MASS_PER_ACCOUNT], title=f"Leistung {i:05d}", kind=Script.PHONE) for i in range(count)]
    )
    ScriptSection.objects.bulk_create(
        [ScriptSection(user=s.user, script=s, section_order=n, title=f"Teil {n + 1}",
                       section_text="Guten Tag, ich rufe wegen Ihres Termins an.") for s in scripts for n in range(3)]
    )
    return count


def create(context) -> dict:
    users = [context.admin, context.team]
    phones = {}
    for role, user in (("admin", context.admin), ("team", context.team)):
        phones[role] = create_demo_phone_script(user)
        create_demo_video_script(user)
    _share(context, phones["admin"])
    _practice(context, phones)
    extra = _mass(context)
    return {"summary": tr_later("{count} Skripte", count=2 * len(users) + extra)}
