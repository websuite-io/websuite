"""Der Uebungsmodus: die Anfrage laeuft wie sonst, gespeichert und gesendet wird nichts (Core 1.3.8)."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core import mail

from core.backend import registry
from core.backend.database import db_api
from core.backend.database.tables import Table
from core.backend.platform import practice
from core.backend.platform.models import ModuleSettings

COLUMNS = ("id", "user_id", "module", "values", "created_at", "updated_at")
UEBEN = {"HTTP_X_MODULSTACK_PRACTICE": "1"}


@pytest.fixture
def tabelle(client, db, monkeypatch):
    tables = dict(registry.TABLES)
    tables["uebung"] = Table(ModuleSettings, COLUMNS)
    monkeypatch.setattr(db_api, "TABLES", tables)
    user = get_user_model().objects.create_user("anna", password="geheim123", is_staff=True)
    assert client.login(username="anna", password="geheim123")
    return user


def anlegen(client, user, **extra):
    return client.post("/api/db/uebung", data=json.dumps({"user_id": user.pk, "module": "probe", "values": {}}),
                       content_type="application/json", **extra)


def test_echt_wird_gespeichert(client, tabelle):
    antwort = anlegen(client, tabelle)
    assert antwort.status_code in (200, 201), antwort.content
    assert ModuleSettings.objects.filter(module="probe").count() == 1
    assert practice.RESPONSE_HEADER not in antwort


def test_geuebt_wird_nichts_gespeichert(client, tabelle):
    antwort = anlegen(client, tabelle, **UEBEN)
    # Die Antwort ist echt - mit Kennung -, gespeichert ist nichts.
    assert antwort.status_code in (200, 201), antwort.content
    assert antwort[practice.RESPONSE_HEADER] == "1"
    assert ModuleSettings.objects.filter(module="probe").count() == 0


def test_fehler_kommen_wie_sonst(client, tabelle):
    antwort = client.post("/api/db/gibt_es_nicht", data="{}", content_type="application/json", **UEBEN)
    assert antwort.status_code == 404 and antwort[practice.RESPONSE_HEADER] == "1"


def test_null_heisst_echt(client, tabelle):
    antwort = anlegen(client, tabelle, HTTP_X_MODULSTACK_PRACTICE="0")
    assert antwort.status_code in (200, 201) and ModuleSettings.objects.filter(module="probe").count() == 1


def test_lesen_geht_im_uebungsmodus(client, tabelle):
    assert client.get("/api/db/uebung", **UEBEN).status_code == 200


def test_nur_angemeldet_und_nur_in_der_sitzung(client, tabelle):
    assert anlegen(client, tabelle, **UEBEN, HTTP_AUTHORIZATION="Bearer abc").status_code == 403
    client.logout()
    assert anlegen(client, tabelle, **UEBEN).status_code == 403
    assert ModuleSettings.objects.count() == 0


def test_nur_angemeldete_pfade(client, tabelle):
    """Andere Pfade koennten Dateien schreiben oder dem Server Auftraege geben - dort gibt es kein Ueben."""
    antwort = client.post("/api/updates/run", **UEBEN)
    assert antwort.status_code == 409 and antwort[practice.RESPONSE_HEADER] == "denied"
    assert client.post("/api/db/uebung", data=b"--x", content_type="multipart/form-data; boundary=x",
                       **UEBEN).status_code == 409
    assert client.post("/api/db/uebung", data="{}", content_type="application/json",
                       HTTP_X_MODULSTACK_PRACTICE="ja").status_code == 400


def test_nichts_nach_aussen(client, tabelle, monkeypatch, settings):
    """Ereignisse stumm, HTTP gesperrt, Mail bleibt drin, on_commit entfaellt."""
    from core.backend.outbound import PracticeBlocked, request
    from core.backend.platform import events

    gemeldet, nach_commit, ergebnisse = [], [], {}

    def ansicht(request_):
        from django.db import transaction
        from django.http import JsonResponse

        monkeypatch.setattr(events, "_handle", lambda body: gemeldet.append(body))
        transaction.on_commit(lambda: nach_commit.append(1))
        try:
            request("GET", "https://example.org/", purpose="probe")
        except PracticeBlocked:
            ergebnisse["http"] = "gesperrt"
        backend = practice.PracticeMailBackend(backend="django.core.mail.backends.locmem.EmailBackend")
        ergebnisse["mail"] = backend.send_messages([mail.EmailMessage("Hallo", "x", to=["a@example.org"])])
        ergebnisse["uebt"] = practice.practicing()
        return JsonResponse({})

    middleware = practice.PracticeMiddleware(ansicht)
    from django.test import RequestFactory

    anfrage = RequestFactory().post("/api/db/uebung", data="{}", content_type="application/json", **UEBEN)
    anfrage.user = tabelle
    antwort = middleware(anfrage)
    assert antwort[practice.RESPONSE_HEADER] == "1"
    assert ergebnisse == {"http": "gesperrt", "mail": 1, "uebt": True}
    assert mail.outbox == [] and nach_commit == [] and gemeldet == []
    assert practice.practicing() is False


def test_mail_geht_ausserhalb_des_uebens_hinaus():
    backend = practice.PracticeMailBackend(backend="django.core.mail.backends.locmem.EmailBackend")
    backend.send_messages([mail.EmailMessage("Hallo", "x", to=["a@example.org"])])
    assert len(mail.outbox) == 1


def test_erledigt_oder_geuebt(client, tabelle):
    """Ein Modul meldet den Schritt nach dem Speichern - im Uebungsmodus gilt er als geuebt."""
    gemerkt = []
    vorher = practice._recorder
    practice.set_recorder(lambda user, step, state: gemerkt.append((user.pk, step, state)))
    try:
        registry.complete_onboarding_step(tabelle, "core.probe")
        assert gemerkt == [(tabelle.pk, "core.probe", "done")]
        from django.http import JsonResponse
        from django.test import RequestFactory

        def ansicht(request_):
            registry.complete_onboarding_step(request_.user, "core.probe")
            return JsonResponse({})

        anfrage = RequestFactory().post("/api/db/uebung", data="{}", content_type="application/json", **UEBEN)
        anfrage.user = tabelle
        practice.PracticeMiddleware(ansicht)(anfrage)
        assert gemerkt[-1] == (tabelle.pk, "core.probe", "practiced")
        with pytest.raises(ValueError):
            registry.complete_onboarding_step(tabelle, "kein schritt")
    finally:
        practice.set_recorder(vorher)


def test_muster_mit_platzhaltern():
    weg = registry.PracticePath("/api/tickets/{id}/comments", "tickets")
    assert weg.matches("/api/tickets/5f3a/comments") and weg.matches("/api/tickets/5f3a/comments/")
    assert not weg.matches("/api/tickets/5f3a/attachments")
    assert not weg.matches("/api/tickets/a/b/comments")
    assert not weg.matches("/api/tickets/5f3a/comments/x")
    assert registry.PracticePath("/api/crm/duplicates/", "crm").matches("/api/crm/duplicates/check")


def test_anmelden_wird_geprueft():
    with pytest.raises(registry.RegistryError):
        registry.register_practice("/kein/api/", module="crm")
    with pytest.raises(registry.RegistryError):
        registry.register_practice("/api/x/{ID}/y", module="crm")
    with pytest.raises(registry.RegistryError):
        registry.register_onboarding_check("tickets.x", lambda user: True, module="crm")


def test_bremsen_gelten_auch_beim_ueben(tabelle, monkeypatch):
    """Was eine Bremse zaehlt, rollt das Ueben nicht mit zurueck - sonst waere ein gebremster Weg unbegrenzt."""
    from datetime import timedelta

    from django.http import JsonResponse
    from django.test import RequestFactory

    from core.backend.accounts import throttle

    def ansicht(request_):
        return JsonResponse({"zu_oft": throttle.too_often("probe-teuer", 2, timedelta(hours=1))})

    middleware = practice.PracticeMiddleware(ansicht)
    antworten = []
    for _ in range(3):
        anfrage = RequestFactory().post("/api/db/uebung", data="{}", content_type="application/json", **UEBEN)
        anfrage.user = tabelle
        antworten.append(json.loads(middleware(anfrage).content)["zu_oft"])
    assert antworten == [False, False, True]
