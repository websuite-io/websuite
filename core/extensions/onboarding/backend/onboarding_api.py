"""
Onboarding je Modul - eine Erweiterung des Core (`core.onboarding`, `docs/roadmap/v1-3-8/onboarding.md`).

    GET    /api/onboarding                 der eigene Fortschritt: Schritt -> Stand, dazu was Pruefungen erledigt nennen
    PUT    /api/onboarding/steps/{step}    selbst abhaken (`done`), ueberspringen (`skipped`) oder geuebt (`practiced`,
                                           nach einer Uebung ueber `/api/db/` - Erledigtes bleibt erledigt)
    DELETE /api/onboarding?module=crm      neu starten - ein Modul oder (ohne `module`) alles
    PUT    /api/onboarding/modules/{name}  ein Modul an oder aus, fuer alle (Administrator, frisch angemeldet)
    GET    /api/onboarding/team?steps=a,b  wie viele Konten im Team jeden Schritt erledigt haben (Administrator) -
                                           nur Zahlen, keine Namen
    GET    /api/onboarding/samples         Beispieldaten: welche Module sie anbieten, welche angelegt sind (Administrator)
    POST   /api/onboarding/samples/{name}  Beispieldaten eines Moduls anlegen (Administrator, `platform/samples.py`)
    DELETE /api/onboarding/samples/{name}  genau diese wieder entfernen (Administrator, frisch angemeldet)

Welche Schritte es gibt, sagen die Module im Browser (`onboarding` in `register()`); der Server kennt nur
Kennungen. Jeder sieht und aendert nur seinen eigenen Fortschritt. Die Rechte filtern die Liste nur fuer die
Anzeige - ob gespeichert werden darf, entscheidet wie immer die API des Moduls. Nur mit Sitzung.
"""

from __future__ import annotations

import logging
import re

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr

from core.backend.accounts.reauth import require_recent_login

from .models import OnboardingModule, OnboardingProgress, OnboardingSample

router = Router(auth=django_auth)
log = logging.getLogger(__name__)

MODULE = "core.onboarding"
STEP = re.compile(r"^[a-z0-9_-]+(\.[a-z0-9_-]+)+$")
PREFIX = re.compile(r"^[a-z0-9_-]+(\.[a-z0-9_-]+)*$")


def record(user, step: str, state: str) -> None:
    """Fuer `registry.complete_onboarding_step`: echt erledigt schlaegt geuebt, geuebt nie erledigt."""
    from core.backend.registry.state import is_enabled

    if not is_enabled(MODULE) or state not in OnboardingProgress.STATES:
        return
    row, created = OnboardingProgress.objects.get_or_create(user=user, step=step, defaults={"state": state})
    if not created and (state == OnboardingProgress.DONE or row.state == OnboardingProgress.SKIPPED):
        row.state = state
        row.save(update_fields=["state", "at"])


def _checked(user) -> list[str]:
    """Schritte, die eine Pruefung des Moduls schon erledigt nennt - nur eingeschaltete Module."""
    from core.backend.registry import ONBOARDING_CHECKS
    from core.backend.registry.state import is_enabled

    done = []
    for check in ONBOARDING_CHECKS.values():
        if not is_enabled(check.module):
            continue
        try:
            if check.check(user):
                done.append(check.step)
        except Exception:  # noqa: BLE001 - eine kaputte Pruefung darf die Liste nicht verhindern
            log.exception("Onboarding-Pruefung %s scheiterte", check.step)
    return sorted(done)


@router.get("")
def progress(request):
    rows = OnboardingProgress.objects.filter(user=request.user).order_by("step")
    return {"progress": {r.step: {"state": r.state, "at": r.at.isoformat(timespec="seconds")} for r in rows},
            "checked": _checked(request.user),
            # Module, deren Onboarding ein Administrator abgeschaltet hat - fuer alle.
            "off": sorted(OnboardingModule.objects.filter(enabled=False).values_list("module", flat=True))}


@router.put("/steps/{step}")
def mark(request, step: str, body: dict = Body(...)):
    state = body.get("state")
    if not STEP.match(step) or len(step) > 120:
        raise HttpError(400, tr("Unbekannter Schritt."))
    if state not in OnboardingProgress.STATES:
        raise HttpError(400, tr("Unbekannter Stand."))
    if state == OnboardingProgress.PRACTICED:
        record(request.user, step, state)
    else:
        OnboardingProgress.objects.update_or_create(user=request.user, step=step, defaults={"state": state})
    return progress(request)


@router.delete("")
def restart(request, module: str = ""):
    rows = OnboardingProgress.objects.filter(user=request.user)
    if module:
        if not PREFIX.match(module) or len(module) > 120:
            raise HttpError(400, tr("Unbekanntes Modul."))
        rows = rows.filter(step__startswith=f"{module}.")
    rows.delete()
    return progress(request)


@router.put("/modules/{name}")
def switch(request, name: str, body: dict = Body(...)):
    if not request.user.is_staff:
        raise HttpError(403, tr("Das Onboarding schaltet ein Administrator."))
    require_recent_login(request)
    if not re.fullmatch(r"[a-z0-9_-]{1,60}", name) or not isinstance(body.get("enabled"), bool):
        raise HttpError(400, tr("Unbekanntes Modul."))
    OnboardingModule.objects.update_or_create(module=name, defaults={"enabled": body["enabled"]})
    return progress(request)


#: Hoechstens so viele Schritte je Abfrage des Teams.
MAX_TEAM_STEPS = 100


@router.get("/team")
def team(request, steps: str = ""):
    """
    Fortschritt im Team - nur Zahlen: je Schritt, wie viele Konten ihn erledigt oder uebersprungen haben (selbst
    abgehakt oder per Pruefung `who` des Moduls), von wie vielen Mitarbeitern (aktiv, ohne Portal-Konten).
    """
    from django.contrib.auth import get_user_model

    from core.backend.registry import ONBOARDING_CHECKS
    from core.backend.registry.state import is_enabled

    if not request.user.is_staff:
        raise HttpError(403, tr("Den Fortschritt im Team sieht ein Administrator."))
    wanted = [s for s in steps.split(",") if s][:MAX_TEAM_STEPS]
    if any(not STEP.match(s) or len(s) > 120 for s in wanted):
        raise HttpError(400, tr("Unbekannter Schritt."))
    members = set(get_user_model().objects.filter(is_active=True, portal_account__isnull=True,
                                                  service_account__isnull=True)
                  .values_list("pk", flat=True))
    counts = {}
    for step in wanted:
        done = set(OnboardingProgress.objects.filter(
            step=step, state__in=(OnboardingProgress.DONE, OnboardingProgress.SKIPPED)).values_list("user_id", flat=True))
        check = ONBOARDING_CHECKS.get(step)
        if check is not None and check.who is not None and is_enabled(check.module):
            try:
                done |= set(check.who())
            except Exception:  # noqa: BLE001 - eine kaputte Pruefung darf die Zahlen nicht verhindern
                log.exception("Onboarding-Pruefung %s (who) scheiterte", step)
        counts[step] = len(done & members)
    return {"members": len(members), "steps": counts}


def _admin(request, text: str) -> None:
    if not request.user.is_staff:
        raise HttpError(403, text)


def _sample_module(name: str) -> str:
    from core.backend.platform import samples
    from core.backend.registry.state import is_enabled

    if not PREFIX.match(name) or len(name) > 120 or not is_enabled(name) or not samples.offered(name):
        raise HttpError(404, tr("Für dieses Modul gibt es keine Beispieldaten."))
    return name


@router.get("/samples")
def sample_overview(request):
    """Welche eingeschalteten Module Beispieldaten anbieten und welche schon angelegt sind (wie viele, wann)."""
    from core.backend import registry
    from core.backend.platform import samples
    from core.backend.registry.state import is_enabled

    _admin(request, tr("Beispieldaten legt ein Administrator an."))
    made = {r.module: {"count": r.count, "at": r.at.isoformat(timespec="seconds")} for r in OnboardingSample.objects.all()}
    return {"offered": sorted(m for m in registry.DEMO_DATA if is_enabled(m) and samples.offered(m)), "created": made}


@router.post("/samples/{name}")
def sample_create(request, name: str):
    from core.backend.platform import samples

    _admin(request, tr("Beispieldaten legt ein Administrator an."))
    name = _sample_module(name)
    from django.db import IntegrityError, transaction

    results = {r.module: r.result for r in OnboardingSample.objects.exclude(module=name)}
    try:
        # Erst die Zeile, dann die Beispiele, in einer Transaktion: ein zweiter Klick zugleich wartet an der
        # Eindeutigkeit und scheitert dann - nie Beispiele, die nirgends aufgezeichnet sind.
        with transaction.atomic():
            row = OnboardingSample.objects.create(module=name, created_by=request.user)
            made = samples.create(name, request.user, results)
            if not made["count"]:
                raise HttpError(422, tr("Ohne Beispieldaten anderer Module entsteht hier nichts - zuerst dort anlegen."))
            row.rows, row.result, row.count = made["rows"], made["result"], made["count"]
            row.save(update_fields=["rows", "result", "count"])
    except IntegrityError:
        raise HttpError(409, tr("Die Beispieldaten sind schon angelegt."))
    except samples.SampleRefused:
        log.info("Beispieldaten von %s abgelehnt: der Anbieter will mehr als die eigenen Tabellen", name)
        raise HttpError(422, samples.refused_text())
    return sample_overview(request)


@router.delete("/samples/{name}")
def sample_remove(request, name: str):
    from core.backend.platform import samples

    _admin(request, tr("Beispieldaten entfernt ein Administrator."))
    require_recent_login(request)
    if not PREFIX.match(name) or len(name) > 120:
        raise HttpError(404, tr("Für dieses Modul gibt es keine Beispieldaten."))
    row = OnboardingSample.objects.filter(module=name).first()
    if row is None:
        raise HttpError(404, tr("Für dieses Modul gibt es keine Beispieldaten."))
    try:
        samples.remove(row.rows)
    except samples.SamplesInUse as error:
        raise HttpError(409, tr("An den Beispieldaten hängen {count} echte Einträge - erst diese ändern oder löschen.",
                                count=error.count))
    row.delete()
    return sample_overview(request)
