"""
Dienstkonten (Core 1.3.8) anlegen - fuer Einstellungen → Konten (`groups_api.py`) und fuer Module, die ein Programm
anbinden (Automationen: n8n, Activepieces). Was ein Dienstkonto ist und darf: `platform.models.ServiceAccount`.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify

from core.backend.platform.models import ServiceAccount


def create(label: str, *, created_by=None):
    """Ein neues Dienstkonto `dienst-<label>` (mit Zaehler, wenn der Name vergeben ist) - mit „Daten exportieren“,
    ohne das kein Schluessel gilt. Weitere Rechte und Gruppen gibt ein Administrator wie jedem Konto."""
    from core.backend.platform.exports import grant_export

    User = get_user_model()
    base = f"dienst-{slugify(label)[:40] or 'konto'}"
    username, n = base, 1
    while User.objects.filter(username=username).exists():
        n += 1
        username = f"{base}-{n}"
    with transaction.atomic():
        user = User.objects.create_user(username=username)
        ServiceAccount.objects.create(user=user, label=label[:100], created_by=created_by)
    grant_export(username)
    return user


def ensure(label: str, *, created_by=None):
    """Das aktive Dienstkonto mit diesem Namen - oder ein neues. Ein abgeschaltetes kommt nie still zurueck."""
    found = ServiceAccount.objects.select_related("user").filter(label=label, user__is_active=True).first()
    return found.user if found is not None else create(label, created_by=created_by)


def grant_module_access(user, modules) -> list[str]:
    """
    Das Dienstkonto darf diese Module sehen: ist eines auf Gruppen beschraenkt (Einstellungen → Module, „Freigabe“),
    kommt es in diese Gruppen. Nur fuer Administratoren freigegebene Module bleiben zu - ein Dienstkonto ist nie
    Administrator. Gibt zurueck, welche Gruppen dazukamen.
    """
    from django.contrib.auth.models import Group

    from core.backend.registry.access import ADMINS, EVERYONE, default_access, groups_for

    added = []
    for module in modules:
        wanted = groups_for(module) or ((ADMINS,) if default_access(module) == "admin" else ())
        if not wanted or EVERYONE in wanted:
            continue
        for name in wanted:
            if name == ADMINS:
                continue
            group = Group.objects.filter(name=name).first()
            if group is not None and not user.groups.filter(pk=group.pk).exists():
                user.groups.add(group)
                added.append(name)
    return added
