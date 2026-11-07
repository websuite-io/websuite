"""
Was die Demo tut - Konten, Unternehmen, Anlegen, Zuruecksetzen, naechtlicher Lauf.

Die Daten selbst legen die Module an (`register_demo_data`, je `backend/demo.py`); hier entstehen
nur die Konten und Unternehmen, die sie brauchen, und der Ablauf dazu. Jeder Weg hierher - API,
Zeitplan, Test - geht durch `require_demo` des Core: ohne `MODULSTACK_DEMO=1` wird nichts angelegt
und nichts geloescht.
"""

from __future__ import annotations

import os
import secrets

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from core.backend.database.companies import first_company
from core.backend.platform import demo as core_demo
from core.backend.platform.models import Company

from .models import DemoState

ADMIN, TEAM = "demo-admin", "demo-team"
#: Die Zugaenge des Kunden-Portals, die dessen Demo anlegt - fuer die Anzeige.
PORTAL = ("kunde-demo", "it-demo", "kunde-nord")
#: Die Unternehmen der Demo: (Name, Kurzzeichen, Farbe). Das erste ist das Haupt-Unternehmen.
COMPANIES = [("Muster Digital GmbH", "MD", "series-1"), ("Nordlicht Service GmbH", "NL", "series-3")]


def env_password() -> str:
    return (os.environ.get("MODULSTACK_DEMO_PASSWORD") or "").strip()


def new_password() -> str:
    return secrets.token_urlsafe(12)


def passwords(state: DemoState) -> dict:
    """Die Passwoerter der Demo-Konten - aus der Umgebung oder einmal zufaellig erzeugt und gemerkt."""
    fixed = env_password()
    if fixed:
        return {"admin": fixed, "team": fixed, "portal": fixed}
    changed = False
    for field in ("admin_password", "team_password", "portal_password"):
        if not getattr(state, field):
            setattr(state, field, new_password())
            changed = True
    if changed:
        state.save()
    return {"admin": state.admin_password, "team": state.team_password, "portal": state.portal_password}


def renew_passwords(state: DemoState) -> None:
    state.admin_password = state.team_password = state.portal_password = ""
    passwords(state)


def accounts(state: DemoState) -> tuple:
    """Die Demo-Konten anlegen oder auf den Stand bringen (Passwort, aktiv, Rolle) - auch nach Besuchern."""
    User = get_user_model()
    words = passwords(state)
    found = []
    for username, staff, first, last, password in ((ADMIN, True, "Alex", "Admin", words["admin"]),
                                                   (TEAM, False, "Tara", "Team", words["team"])):
        user = User.objects.filter(username=username).first() or User(username=username)
        user.first_name, user.last_name, user.email = first, last, f"{username}@example.com"
        user.is_staff, user.is_superuser, user.is_active = staff, False, True
        user.set_password(password)
        user.save()
        # Gruppen und Einzelrechte zurueck auf leer - was ein Besucher daran aenderte, gilt nicht mehr.
        user.groups.clear()
        user.user_permissions.clear()
        found.append(user)
    core_demo.mark_accounts(found)
    return tuple(found)


def companies() -> list:
    """Zwei Unternehmen (Core 1.3.5): das erste heisst wie die Demo, das zweite kommt dazu."""
    main = first_company()
    out = []
    for index, (name, short, color) in enumerate(COMPANIES):
        company = main if index == 0 else Company.objects.filter(short=short).first()
        if company is None:
            company = Company(short=short)
        if index == 0 and Company.objects.filter(short=short).exclude(pk=main.pk).exists():
            short = company.short
        company.name, company.short, company.color, company.active = name, short, color, True
        # Die Einstellungen des Portals auf die Vorgabe - Adresse, Absender, Code-Anmeldung, Logo.
        company.portal_host, company.mail_from, company.portal_code_login, company.logo = "", "", True, ""
        company.portal_two_factor = False
        company.groups = ["*"]
        company.position = index
        company.save()
        out.append(company)
    return out


def context(state: DemoState) -> core_demo.DemoContext:
    admin, team = accounts(state)
    return core_demo.DemoContext(admin=admin, team=team, companies=companies(), passwords=passwords(state))


def _remember_kept(state: DemoState) -> None:
    """Beim ersten Mal: wer schon da war (der Betreiber), bleibt bei jedem Zuruecksetzen."""
    if state.generated_at is not None:
        return
    state.kept_users = list(get_user_model().objects.exclude(username__in=(ADMIN, TEAM, *PORTAL))
                            .values_list("pk", flat=True))
    state.save()


def operators(state: DemoState) -> set:
    """Die Konten des Betreibers: die vor der ersten Demo da waren und jeder Superuser ohne Demo-Markierung."""
    return core_demo.operator_ids(state.kept_users or [])


def _remove_visitors(state: DemoState) -> int:
    """Konten, die seit der ersten Demo dazukamen (Besucher), gehen - die des Betreibers bleiben."""
    extra = get_user_model().objects.exclude(pk__in=operators(state)).exclude(username__in=(ADMIN, TEAM))
    return extra.delete()[0]


def remember_modules() -> None:
    """Den Stand der Module (an/aus) merken - beim Anlegen und Zuruecksetzen durch den Betreiber."""
    from django.conf import settings

    from core.backend.registry.state import read_state

    found = read_state(settings.DATA_DIR)
    state = DemoState.load()
    state.disabled_modules = sorted(found.disabled) if found is not None else None
    state.save(update_fields=["disabled_modules"])


def restore_modules() -> bool:
    """Den gemerkten Stand der Module wiederherstellen (nachts). `True`, wenn sich etwas aenderte."""
    from dataclasses import replace

    from django.conf import settings

    from core.backend.registry.state import read_state, write_state

    wanted = DemoState.load().disabled_modules
    found = read_state(settings.DATA_DIR)
    if wanted is None or found is None or set(wanted) == set(found.disabled):
        return False
    write_state(settings.DATA_DIR, replace(found, disabled=frozenset(wanted)))
    return True


def generate(*, reset: bool) -> list[dict]:
    """Anlegen (erstes Mal) oder alles zuruecksetzen und neu anlegen. Ohne Demo-Instanz `DemoRefused`."""
    core_demo.require_demo()
    state = DemoState.load()
    _remember_kept(state)
    ctx = context(state)
    if reset:
        core_demo.clear(ctx)
        with transaction.atomic():
            _remove_visitors(state)
        # Schluessel, Sitzungen, Einstellungen, Links, Webhooks, Zusatzfelder, Dateien (Core).
        core_demo.clear_platform(operators(state))
        ctx = context(state)
    results = core_demo.run(ctx)
    state.generated_at = timezone.now()
    state.last_run = results
    state.save()
    return results


def nightly() -> str:
    """Der Zeitplan `demo.nightly` (alle 15 Minuten): einmal je Nacht zur eingestellten Stunde zuruecksetzen."""
    if not core_demo.is_demo_instance():
        return ""
    state = DemoState.load()
    now = timezone.localtime()
    if not state.nightly or state.generated_at is None or now.hour != state.reset_hour \
            or state.last_nightly == now.date():
        return ""
    restore_modules()
    results = generate(reset=True)
    state = DemoState.load()
    state.last_nightly = now.date()
    state.save(update_fields=["last_nightly"])
    failed = [r["module"] for r in results if not r["ok"]]
    return f"zurückgesetzt, {len(results)} Module" + (f", gescheitert: {', '.join(failed)}" if failed else "")
