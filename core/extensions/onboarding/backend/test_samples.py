"""
Beispieldaten im Betrieb (`platform/samples.py`, Endpunkte unter `/api/onboarding/samples`): nur Neues in den eigenen
Tabellen, nichts nach aussen, nichts in den Kennzahlen, und entfernt wird genau das, was entstand.

Der Anbieter hier ist einer des Tests - angemeldet fuer `core.onboarding`, dessen Tabellen er beschreibt.
"""

import json
import time

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform import event_log, samples
from core.backend.platform.models import EventRecord

from .models import OnboardingModule, OnboardingSample

MODULE = "core.onboarding"
URL = f"/api/onboarding/samples/{MODULE}"


@pytest.fixture
def chefin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    session = client.session
    session[SESSION_KEY] = int(time.time())
    session.save()
    return client


def anbieter(monkeypatch, create):
    monkeypatch.setitem(registry.DEMO_DATA, MODULE, registry.DemoData(module=MODULE, create=create))


def beispiele(context):
    for name in ("beispiel-a", "beispiel-b"):
        OnboardingModule.objects.create(module=name, enabled=False)
    event_log.record("core.beispiel", source="core")
    return {"summary": "zwei", "namen": ["beispiel-a", "beispiel-b"]}


def test_anlegen_und_genau_das_entfernen(chefin, monkeypatch):
    echt = OnboardingModule.objects.create(module="crm", enabled=True)
    anbieter(monkeypatch, beispiele)
    assert MODULE in chefin.get("/api/onboarding/samples").json()["offered"]

    antwort = chefin.post(URL)
    assert antwort.status_code == 200, antwort.content
    assert antwort.json()["created"][MODULE]["count"] == 2
    assert set(OnboardingModule.objects.values_list("module", flat=True)) == {"crm", "beispiel-a", "beispiel-b"}
    gemerkt = OnboardingSample.objects.get(module=MODULE)
    assert gemerkt.result["namen"] == ["beispiel-a", "beispiel-b"]
    # Ruhig: nichts im Ereignisspeicher - zurueckdatierte Demo-Ereignisse verfaelschten die Kennzahlen.
    assert not EventRecord.objects.filter(kind="core.beispiel").exists()
    # Zweimal gibt es nicht.
    assert chefin.post(URL).status_code == 409

    assert chefin.delete(URL).status_code == 200
    assert list(OnboardingModule.objects.values_list("module", flat=True)) == ["crm"]
    echt.refresh_from_db()
    assert echt.enabled is True
    assert not OnboardingSample.objects.exists()
    assert chefin.delete(URL).status_code == 404


@pytest.mark.parametrize("was", ["konto", "fremde_zeile_aendern", "loeschen", "nach_aussen", "nachlaufend", "kaputt"])
def test_mehr_als_die_eigenen_tabellen_wird_abgelehnt(chefin, monkeypatch, was):
    """Konten, bestehende Zeilen, Loeschen, Netz: abgelehnt und zurueckgerollt - auch was davor entstand."""
    echt = OnboardingModule.objects.create(module="crm", enabled=True)

    def create(context):
        OnboardingModule.objects.create(module="davor")
        if was == "konto":
            get_user_model().objects.create_user("portal-demo", password="Bekannt-2026")
        elif was == "fremde_zeile_aendern":
            OnboardingModule.objects.update_or_create(module="crm", defaults={"enabled": False})
        elif was == "loeschen":
            OnboardingModule.objects.filter(module="crm").delete()
        elif was == "nach_aussen":
            from core.backend.outbound import client

            client.request("GET", "https://example.org/", purpose="test")
        elif was == "nachlaufend":
            from django.db import transaction

            transaction.on_commit(lambda: OnboardingModule.objects.create(module="danach"))
        else:
            raise RuntimeError("fuer die Demo gebaut")
        return {}

    anbieter(monkeypatch, create)
    antwort = chefin.post(URL)
    assert antwort.status_code == 422
    assert "Beispieldaten" in antwort.json()["detail"]
    assert list(OnboardingModule.objects.values_list("module", flat=True)) == ["crm"]
    echt.refresh_from_db()
    assert echt.enabled is True
    assert not get_user_model().objects.filter(username="portal-demo").exists()
    assert not OnboardingSample.objects.exists()


def test_ohne_ergebnis_nichts_gemerkt(chefin, monkeypatch):
    anbieter(monkeypatch, lambda context: {})
    assert chefin.post(URL).status_code == 422
    assert not OnboardingSample.objects.exists()


def test_nur_ein_administrator_entfernen_frisch_angemeldet(chefin, client, monkeypatch):
    anbieter(monkeypatch, beispiele)
    assert chefin.post(URL).status_code == 200
    session = chefin.session
    session[SESSION_KEY] = 0
    session.save()
    assert chefin.delete(URL).status_code == 403
    assert OnboardingModule.objects.filter(module="beispiel-a").exists()

    from django.test import Client

    berta = Client()
    get_user_model().objects.create_user("berta", password="geheim123")
    assert berta.login(username="berta", password="geheim123")
    assert berta.get("/api/onboarding/samples").status_code == 403
    assert berta.post(URL).status_code == 403
    assert berta.delete(URL).status_code == 403


def test_unbekannt_oder_ohne_anbieter(chefin):
    assert chefin.post("/api/onboarding/samples/gibt-es-nicht").status_code == 404
    assert chefin.post("/api/onboarding/samples/..%2Fx").status_code == 404
    assert not samples.offered("gibt-es-nicht")


def test_entfernen_nimmt_nur_beispiele_mit(db):
    """Haengt an einem Beispiel etwas, das keines ist, bleibt alles stehen (`SamplesInUse`)."""
    user = get_user_model().objects.create_user("x")
    rows = {"auth.user": [str(user.pk)]}
    from core.extensions.onboarding.backend.models import OnboardingProgress

    OnboardingProgress.objects.create(user=user, step="crm.a", state="done")
    assert samples.in_use(rows) == 1
    with pytest.raises(samples.SamplesInUse):
        samples.remove(rows)
    assert get_user_model().objects.filter(pk=user.pk).exists()
    OnboardingProgress.objects.all().delete()
    assert samples.in_use(rows) == 0
    assert samples.remove(rows) == 1


def test_aus_heisst_aus(chefin, monkeypatch, settings):
    from core.backend.registry.state import ModuleState, write_state

    anbieter(monkeypatch, beispiele)
    write_state(settings.DATA_DIR, ModuleState((), frozenset({MODULE})))
    assert chefin.post(URL).status_code == 404
    assert not OnboardingModule.objects.exists()


def test_englisch(chefin, monkeypatch):
    anbieter(monkeypatch, lambda context: {})
    antwort = chefin.post(URL, HTTP_ACCEPT_LANGUAGE="en")
    assert json.loads(antwort.content)["detail"].startswith("Nothing is created")


def test_nach_aussen_sperrt_wie_beim_ueben(db, monkeypatch):
    """Nicht ein Fehler irgendwo: der Aufruf nach aussen scheitert an der Sperre (`practice.sealed`)."""
    from core.backend.outbound import client
    from core.backend.outbound.client import PracticeBlocked

    def create(context):
        OnboardingModule.objects.create(module="davor")
        client.request("GET", "https://example.org/", purpose="test")

    anbieter(monkeypatch, create)
    with pytest.raises(samples.SampleRefused) as found:
        samples.create(MODULE, get_user_model().objects.create_user("chefin", is_staff=True))
    assert isinstance(found.value.__cause__, PracticeBlocked)


def test_nur_was_dieser_ablauf_anlegt(db, monkeypatch):
    """Was zur selben Zeit anderswo entsteht, gehoert nicht zu den Beispielen - auch nicht ueber `bulk_create`."""
    import threading

    def create(context):
        OnboardingModule.objects.bulk_create([OnboardingModule(module="masse-a"), OnboardingModule(module="masse-b")])
        # Ein Kollege speichert in einem anderen Thread in dieselbe Tabelle.
        fremd = threading.Thread(target=lambda: OnboardingModule.objects.create(module="kollege"))
        fremd.start()
        fremd.join()
        OnboardingModule.objects.create(module="einzeln")
        return {}

    anbieter(monkeypatch, create)
    made = samples.create(MODULE, get_user_model().objects.create_user("chefin", is_staff=True))
    namen = set(OnboardingModule.objects.filter(pk__in=made["rows"]["core_onboarding.onboardingmodule"])
                .values_list("module", flat=True))
    assert namen == {"masse-a", "masse-b", "einzeln"}


@pytest.mark.parametrize("sql", ["DELETE FROM core_onboarding_onboardingmodule",
                                 "WITH x AS (SELECT 1) DELETE FROM core_onboarding_onboardingmodule",
                                 "DROP TABLE core_onboarding_onboardingmodule"])
def test_nur_einfuegen_und_aendern(db, monkeypatch, sql):
    from django.db import connection

    def create(context):
        OnboardingModule.objects.create(module="davor")
        with connection.cursor() as cursor:
            cursor.execute(sql)

    anbieter(monkeypatch, create)
    with pytest.raises(samples.SampleRefused):
        samples.create(MODULE, get_user_model().objects.create_user("chefin", is_staff=True))
