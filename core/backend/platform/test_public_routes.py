"""Öffentliche Router: ohne Anmeldung durch die Tür, aber nicht ohne CSRF und nicht abgeschaltet."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django.test import RequestFactory

from core.backend.platform.api import _may_be_public
from core.backend.platform.module_gate import ModuleGateMiddleware, is_public_path
from core.backend.registry import ROUTERS, RegisteredRouter
from core.backend.registry.access import write_access
from core.backend.registry.activation import ExtensionSpec, ModuleSpec, Product


@pytest.fixture(autouse=True)
def router(monkeypatch, settings):
    """`/probe` geschlossen, `/probe/setup` offen - wie Verwaltung und Einrichtung eines Moduls."""
    monkeypatch.setattr(
        "core.backend.platform.module_gate.ROUTERS",
        [*ROUTERS, RegisteredRouter("/probe", object(), "probe"),
         RegisteredRouter("/probe/setup", object(), "probe", public=True),
         RegisteredRouter("/probe/hook", object(), "probe", public=True, webhook=True)],
    )
    yield
    (settings.DATA_DIR / "module_access.json").unlink(missing_ok=True)


@pytest.fixture
def gate():
    return ModuleGateMiddleware(lambda request: JsonResponse({"durch": True}))


def anonym(request):
    request.user = AnonymousUser()
    return request


def test_oeffentlich_ist_nur_der_eigene_praefix():
    assert is_public_path("/api/probe/setup")
    assert is_public_path("/api/probe/setup/code")
    assert not is_public_path("/api/probe")
    assert not is_public_path("/api/probe/setupx")
    assert not is_public_path("/api/db/probe_setup")


def test_lesen_ohne_anmeldung_und_ohne_gruppe_setzt_den_keks(gate, settings):
    write_access(settings.DATA_DIR, {"probe": ("vertrieb",)})
    request = anonym(RequestFactory().get("/api/probe/setup/state"))
    assert gate(request).status_code == 200
    # Die Seite braucht das Zeichen für das erste POST; CsrfViewMiddleware setzt
    # den Keks, weil `get_token()` aufgerufen wurde.
    assert request.META.get("CSRF_COOKIE_NEEDS_UPDATE")
    # Der geschlossene Teil desselben Moduls: ohne Anmeldung weiter zur Anmeldepruefung von
    # django-ninja (401, die Seite leitet zur Anmeldung) - mit Schluessel bleibt er an der Tuer zu.
    assert gate(anonym(RequestFactory().get("/api/probe/info"))).status_code == 200
    mit_schluessel = RequestFactory().get("/api/probe/info", HTTP_AUTHORIZATION="Bearer ms_x")
    assert gate(anonym(mit_schluessel)).status_code == 403


def test_schreiben_braucht_csrf(gate):
    factory = RequestFactory(enforce_csrf_checks=True)
    ohne = gate(anonym(factory.post("/api/probe/setup/code", {}, content_type="application/json")))
    assert ohne.status_code == 403
    assert b"CSRF" in ohne.content

    token = "a" * 32
    mit = factory.post(
        "/api/probe/setup/code", {}, content_type="application/json", HTTP_X_CSRFTOKEN=token
    )
    mit.COOKIES["csrftoken"] = token
    assert gate(anonym(mit)).status_code == 200


def test_abgeschaltet_bleibt_zu(gate, monkeypatch):
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda module: module != "probe")
    assert gate(anonym(RequestFactory().get("/api/probe/setup/state"))).status_code == 404


def test_nur_mit_berechtigung_public(settings):
    settings.PRODUCT = Product(
        name="test",
        modules=(
            ModuleSpec(name="offen", version="1.0.0", requires_core=">=0.1", permissions=("public",)),
            ModuleSpec(name="zu", version="1.0.0", requires_core=">=0.1"),
        ),
        extensions=(
            ExtensionSpec(module="offen", name="teil", version="0.1.0", requires_core=">=0.1",
                          permissions=("public",)),
        ),
    )
    assert _may_be_public("core")
    assert _may_be_public("offen")
    assert _may_be_public("offen.teil")
    assert not _may_be_public("zu")
    assert not _may_be_public("gibtsnicht")


def test_webhook_kommt_ohne_csrf_durch(gate):
    factory = RequestFactory(enforce_csrf_checks=True)
    antwort = gate(anonym(factory.post("/api/probe/hook/geheim", {}, content_type="application/json")))
    assert antwort.status_code == 200
    # Daneben bleibt der normale oeffentliche Router bei seiner Pruefung.
    assert gate(anonym(factory.post("/api/probe/setup/code", {}, content_type="application/json"))).status_code == 403


def test_webhook_nur_oeffentlich(monkeypatch):
    from core.backend.registry import RegistryError, register_router

    monkeypatch.setattr("core.backend.registry.ROUTERS", [])
    with pytest.raises(RegistryError):
        register_router("/x/hook", object(), module="x", webhook=True)
