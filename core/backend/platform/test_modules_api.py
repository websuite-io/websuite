"""Module ein- und ausschalten: die API und die Tuer davor."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.module_gate import HEADER, module_for_path
from core.backend.registry import ROUTERS, TABLE_OWNERS, RegisteredRouter
from core.backend.registry.activation import ModuleSpec, Product
from core.backend.registry.state import ModuleState, read_state, write_state


@pytest.fixture
def produkt(settings):
    """Ein Produkt aus zwei erfundenen Modulen - der Core wird ohne echte geprueft."""
    settings.PRODUCT = Product(
        name="test",
        modules=(
            ModuleSpec(name="learn", version="1.0.0", requires_core=">=0.1"),
            ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1", depends_on=("learn",)),
        ),
    )
    return settings.PRODUCT


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


@pytest.fixture
def user(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    return client


def post(client, path):
    return client.post(path, data="{}", content_type="application/json")


def test_liste_mit_zustand_und_abhaengigkeiten(user, produkt):
    body = user.get("/api/modules").json()
    assert body["can_manage"] is False
    learn, crm = body["modules"]
    assert learn["enabled"] and crm["enabled"]
    assert learn["required_by"] == ["crm"]
    assert crm["depends_on"] == ["learn"]


def test_schalten_nur_als_administrator(user, produkt):
    assert post(user, "/api/modules/crm/disable").status_code == 403


def test_aus_und_wieder_ein(admin, produkt, settings):
    response = post(admin, "/api/modules/crm/disable")
    assert response.status_code == 200
    assert [m["enabled"] for m in response.json()["modules"]] == [True, False]
    assert read_state(settings.DATA_DIR) == ModuleState(("learn", "crm"), frozenset({"crm"}))

    assert post(admin, "/api/modules/crm/enable").json()["modules"][1]["enabled"] is True


def test_abhaengigkeit_wird_mit_namen_abgelehnt(admin, produkt):
    response = post(admin, "/api/modules/learn/disable")
    assert response.status_code == 409
    assert "'crm' braucht 'learn'" in response.json()["detail"]


def test_kein_schluessel_darf_schalten(admin, produkt):
    secret = admin.post(
        "/api/api-keys", data=json.dumps({"name": "x", "scope": "write"}), content_type="application/json"
    ).json()["secret"]
    admin.logout()
    response = admin.post(
        "/api/modules/crm/disable", HTTP_AUTHORIZATION=f"Bearer {secret}", content_type="application/json"
    )
    assert response.status_code == 401


# --- Die Tuer ---------------------------------------------------------------


@pytest.fixture
def probe_tabelle(monkeypatch):
    """`user_settings` gehoert fuer diesen Test dem Modul `probe`."""
    monkeypatch.setitem(TABLE_OWNERS, "user_settings", "probe")


def test_tabelle_eines_abgeschalteten_moduls_ist_zu(user, probe_tabelle, settings):
    assert user.get("/api/db/user_settings").status_code == 200

    write_state(settings.DATA_DIR, ModuleState(("probe",), frozenset({"probe"})))
    response = user.get("/api/db/user_settings")
    assert response.status_code == 404
    assert response[HEADER] == "probe"
    assert "abgeschaltet" in response.json()["detail"]


def test_pfade_werden_ihrem_modul_zugeordnet(monkeypatch):
    monkeypatch.setitem(TABLE_OWNERS, "probe_rows", "probe")
    ROUTERS.append(RegisteredRouter("/probe", object(), "probe"))
    try:
        assert module_for_path("/api/db/probe_rows") == "probe"
        assert module_for_path("/api/db/probe_rows/7") == "probe"
        assert module_for_path("/api/probe") == "probe"
        assert module_for_path("/api/probe/x") == "probe"
        assert module_for_path("/api/demolition") is None
        assert module_for_path("/api/db/user_settings") is None
        assert module_for_path("/api/info") is None
    finally:
        ROUTERS.pop()


def test_einstellungen_eines_abgeschalteten_moduls_werden_nicht_geschrieben(user, settings):
    write_state(settings.DATA_DIR, ModuleState(("probe",), frozenset({"probe"})))
    response = user.post(
        "/api/settings", data=json.dumps({"modules": {"probe": {"a": 1}}}), content_type="application/json"
    )
    assert response.status_code == 409


# --- Installieren und Deinstallieren ----------------------------------------

import io
import zipfile

from core.backend.installer import jobs
from core.backend.platform import modules_api


@pytest.fixture
def gestartet(monkeypatch):
    """Statt eines Prozesses: merken, welcher Auftrag gestartet worden waere."""
    ids = []
    monkeypatch.setattr(modules_api, "start_job", ids.append)
    return ids


def zip_upload():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("module.json", '{"name": "tickets", "version": "1.0.0", "requires_core": ">=1.0"}')
    buffer.seek(0)
    buffer.name = "tickets.zip"
    return buffer


def test_installieren_legt_einen_auftrag_an_und_startet_ihn(admin, produkt, gestartet, settings):
    response = admin.post("/api/modules/install", {"file": zip_upload()})
    assert response.status_code == 200, response.content
    job = response.json()
    assert job["kind"] == "install" and job["status"] == "queued"
    assert gestartet == [job["id"]]
    assert (jobs.jobs_dir(settings.DATA_DIR) / f"{job['id']}.zip").exists()
    assert admin.get(f"/api/modules/jobs/{job['id']}").json()["id"] == job["id"]
    assert admin.get("/api/modules/jobs/latest").json()["job"]["id"] == job["id"]


def test_nur_ein_auftrag_zur_zeit_auch_ueber_die_api(admin, produkt, gestartet):
    assert admin.post("/api/modules/install", {"file": zip_upload()}).status_code == 200
    response = admin.post("/api/modules/install", {"file": zip_upload()})
    assert response.status_code == 409
    assert "schon" in response.json()["detail"]


def test_installieren_nur_als_administrator(user, produkt, gestartet):
    assert user.post("/api/modules/install", {"file": zip_upload()}).status_code == 403
    assert gestartet == []


def test_tabellen_loeschen_nur_mit_getipptem_namen(admin, produkt, gestartet):
    body = {"drop_tables": True, "confirm": "falsch"}
    response = admin.post("/api/modules/crm/uninstall", data=json.dumps(body), content_type="application/json")
    assert response.status_code == 400
    assert gestartet == []

    body["confirm"] = "crm"
    response = admin.post("/api/modules/crm/uninstall", data=json.dumps(body), content_type="application/json")
    assert response.status_code == 200
    assert response.json()["options"] == {"drop_tables": True}
    assert len(gestartet) == 1


def test_deinstallieren_eines_unbekannten_moduls(admin, produkt, gestartet):
    response = admin.post("/api/modules/gibtsnicht/uninstall", data="{}", content_type="application/json")
    assert response.status_code == 404


def test_ein_auftrag_im_neustart_wird_im_neuen_prozess_fertig(admin, produkt, settings):
    from core.backend.installer import runner

    job = runner.new_job("install", "crm")
    job.status = jobs.RESTARTING
    jobs.save(settings.DATA_DIR, job)
    # `crm` laeuft im (erfundenen) Produkt - der Neustart ist also angekommen.
    assert admin.get(f"/api/modules/jobs/{job.id}").json()["status"] == "done"


def test_modul_des_produkts_fehlt_in_der_datei(admin, produkt, settings):
    """
    `modules.json` nennt nur einen Teil der Module (etwa aus einer früheren Installation) - die
    übrigen laufen trotzdem, weil das Produkt sie bringt (`effective_modules`). Sie müssen sich
    auch schalten lassen; vorher hieß es „nicht installiert“, und der Schalter sprang zurück.
    """
    write_state(settings.DATA_DIR, ModuleState(("learn",), frozenset()))
    response = post(admin, "/api/modules/crm/disable")
    assert response.status_code == 200, response.json()
    state = read_state(settings.DATA_DIR)
    assert state.modules == ("learn", "crm") and state.disabled == {"crm"}
    assert post(admin, "/api/modules/crm/enable").status_code == 200
    assert read_state(settings.DATA_DIR).disabled == frozenset()


def test_erweiterung_mit_weiterem_modul(admin, settings, monkeypatch):
    """`depends_on` einer Erweiterung: ist das weitere Modul aus, ruht sie, und Einschalten nennt den Grund."""
    from core.backend.registry import activation
    from core.backend.registry.activation import ExtensionSpec
    from core.backend.registry.state import is_enabled

    extra = ExtensionSpec(module="crm", name="extra", version="0.1.0", requires_core=">=0.1", depends_on=("projekte",))
    settings.PRODUCT = Product(
        name="test",
        modules=(
            ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1"),
            ModuleSpec(name="projekte", version="0.1.0", requires_core=">=0.1"),
        ),
        extensions=(extra,),
    )
    monkeypatch.setattr(activation, "installed_extensions", lambda name: [
        {"name": "extra", "id": "crm.extra", "version": "0.1.0", "label": "Extra", "depends_on": ["projekte"]}
    ] if name == "crm" else [])

    def extension():
        crm = next(m for m in admin.get("/api/modules").json()["modules"] if m["name"] == "crm")
        return crm["extensions"][0]

    assert extension()["enabled"] is True and extension()["missing"] == [] and is_enabled("crm.extra")
    assert post(admin, "/api/modules/projekte/disable").status_code == 200
    assert extension()["enabled"] is False and extension()["missing"] == ["projekte"]
    assert not is_enabled("crm.extra") and is_enabled("crm")
    antwort = post(admin, "/api/modules/crm/extensions/extra/enable")
    assert antwort.status_code == 409 and "braucht projekte" in antwort.json()["detail"]
    assert post(admin, "/api/modules/projekte/enable").status_code == 200
    assert extension()["enabled"] is True and is_enabled("crm.extra")


@pytest.fixture
def mit_demo_erweiterung(settings, monkeypatch):
    """`crm.muster` gibt es nur auf einer Demo (`"demo_only": true`), `crm.echt` immer."""
    from core.backend.registry import activation
    from core.backend.registry.activation import ExtensionSpec

    settings.PRODUCT = Product(
        name="test",
        modules=(ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1"),),
        extensions=(
            ExtensionSpec(module="crm", name="echt", version="0.1.0", requires_core=">=0.1"),
            ExtensionSpec(module="crm", name="muster", version="0.1.0", requires_core=">=0.1", demo_only=True),
        ),
    )
    monkeypatch.setattr(activation, "installed_extensions", lambda name: [
        {"name": "echt", "id": "crm.echt", "version": "0.1.0", "label": "Echt", "demo_only": False},
        {"name": "muster", "id": "crm.muster", "version": "0.1.0", "label": "Muster", "demo_only": True},
    ] if name == "crm" else [])
    return settings.PRODUCT


def _erweiterungen(client) -> dict:
    crm = next(m for m in client.get("/api/modules").json()["modules"] if m["name"] == "crm")
    return {e["id"]: e["enabled"] for e in crm["extensions"]}


def test_nur_fuer_die_demo_ohne_demo_aus_und_unsichtbar(admin, mit_demo_erweiterung, settings):
    """Ohne `MODULSTACK_DEMO=1`: aus, nicht in der Liste, nicht zu schalten - auch nicht über modules.json."""
    from core.backend.registry.state import is_enabled

    settings.DEMO = False
    assert _erweiterungen(admin) == {"crm.echt": True}
    assert not is_enabled("crm.muster") and is_enabled("crm.echt")
    assert post(admin, "/api/modules/crm/extensions/muster/enable").status_code == 404
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset()))
    assert not is_enabled("crm.muster")


def test_nur_fuer_die_demo_auf_der_demo_an_und_schaltbar(admin, mit_demo_erweiterung, settings):
    from core.backend.registry.state import is_enabled

    settings.DEMO = True
    assert _erweiterungen(admin) == {"crm.echt": True, "crm.muster": True}
    assert is_enabled("crm.muster")
    assert post(admin, "/api/modules/crm/extensions/muster/disable").status_code == 200
    assert _erweiterungen(admin)["crm.muster"] is False and not is_enabled("crm.muster")
    assert post(admin, "/api/modules/crm/extensions/muster/enable").status_code == 200
    assert is_enabled("crm.muster")


def test_nur_fuer_die_demo_aus_heisst_aus(user, mit_demo_erweiterung, settings, monkeypatch):
    """Was der Core nach Kennung schaltet - Tabellen/Router, Zeitpläne - ruht ohne Demo und läuft mit."""
    from core.backend.platform import schedules
    from core.backend.registry import Schedule

    monkeypatch.setitem(TABLE_OWNERS, "user_settings", "crm.muster")
    plan = Schedule(name="crm.muster.zaehlen", label="x", every=5, job=lambda: None, module="crm.muster")

    settings.DEMO = False
    antwort = user.get("/api/db/user_settings")
    assert antwort.status_code == 404 and antwort[HEADER] == "crm.muster"
    assert not schedules.due(plan)

    settings.DEMO = True
    assert user.get("/api/db/user_settings").status_code == 200
    assert schedules.due(plan)


@pytest.fixture
def mit_vorab(settings, monkeypatch):
    """`crm.neu` ist eine Vorab-Funktion (`"preview": true`), `crm.echt` nicht."""
    from core.backend.registry import activation, state
    from core.backend.registry.activation import ExtensionSpec

    settings.PRODUCT = Product(
        name="test",
        modules=(ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1"),),
        extensions=(
            ExtensionSpec(module="crm", name="echt", version="0.1.0", requires_core=">=0.1"),
            ExtensionSpec(module="crm", name="neu", version="0.1.0", requires_core=">=0.1", preview=True),
        ),
    )
    monkeypatch.setattr(activation, "installed_extensions", lambda name: [
        {"name": "echt", "id": "crm.echt", "version": "0.1.0", "label": "Echt", "preview": False},
        {"name": "neu", "id": "crm.neu", "version": "0.1.0", "label": "Neu", "preview": True},
    ] if name == "crm" else [])
    business = {"an": False}
    monkeypatch.setattr(state, "business_edition", lambda data_dir: business["an"])
    return business


def test_vorab_ohne_business_aus_und_unsichtbar(admin, mit_vorab, settings):
    """Community: nicht in der Liste, nicht zu schalten - auch nicht über modules.json."""
    from core.backend.registry.state import is_enabled

    assert _erweiterungen(admin) == {"crm.echt": True}
    assert not is_enabled("crm.neu") and is_enabled("crm.echt")
    assert post(admin, "/api/modules/crm/extensions/neu/enable").status_code == 404
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset(), frozenset(), frozenset({"crm.neu"})))
    assert not is_enabled("crm.neu")


def test_vorab_mit_business_aus_bis_ein_administrator_sie_einschaltet(admin, mit_vorab, settings):
    from core.backend.registry.state import is_enabled, read_state

    mit_vorab["an"] = True
    assert _erweiterungen(admin) == {"crm.echt": True, "crm.neu": False}
    assert not is_enabled("crm.neu")
    assert post(admin, "/api/modules/crm/extensions/neu/enable").status_code == 200
    assert _erweiterungen(admin)["crm.neu"] is True and is_enabled("crm.neu")
    assert read_state(settings.DATA_DIR).enabled == frozenset({"crm.neu"})
    # Schluessel weg: wieder aus, die Wahl bleibt gemerkt.
    mit_vorab["an"] = False
    assert not is_enabled("crm.neu")
    mit_vorab["an"] = True
    assert is_enabled("crm.neu")
    assert post(admin, "/api/modules/crm/extensions/neu/disable").status_code == 200
    assert not is_enabled("crm.neu") and read_state(settings.DATA_DIR).enabled == frozenset()
