"""Die Seite „Sicherungen“ (`backups.py`): wer darf, frische Anmeldung, Protokoll, Durchreichen."""

import json
import time

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client
from modules.libreworkspace.backend import client as client_module
from modules.libreworkspace.backend.models import BackupAccess

KEY = "lwms_test"
PASSWORD = "ein-langes-Passwort-17"


class Erweiterung:
    def __init__(self):
        self.requests = []
        self.run_locked = False
        self.kaputt = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/api/v2/backups/":
            return httpx.Response(200, json={"configured": True, "runs": [], "target": "box.example"})
        if path == "/api/v2/backups/browse/":
            return httpx.Response(200, json={"archive": request.url.params["archive"], "path": "", "entries": []})
        if path == "/api/v2/backups/search/":
            return httpx.Response(409, json={"error": {"code": "locked", "detail": "Gesperrt."}})
        if path == "/api/v2/backups/file/":
            return httpx.Response(200, content=b"film" * 1000, headers={
                "Content-Type": "video/mp4", "Content-Disposition": 'attachment; filename="urlaub.mp4"'})
        if path == "/api/v2/backups/restore/":
            return httpx.Response(202, json={"id": "abc123abc123", "target": "/data/urlaub.mp4", "state": "running"})
        if path == "/api/v2/backups/restore/abc123abc123/":
            return httpx.Response(200, json={"id": "abc123abc123", "target": "/data/urlaub.mp4", "state": "done",
                                             "error": ""})
        if path == "/api/v2/backups/restore/fehlt0000000/":
            return httpx.Response(404, json={"error": {"code": "not_found", "detail": "Unbekannter Auftrag."}})
        if path == "/api/v2/backups/run/":
            if self.run_locked:
                return httpx.Response(409, json={"error": {"code": "locked", "detail": "Es läuft schon eine."}})
            return httpx.Response(202, json={"started": True})
        if path == "/api/v2/backups/archives/":
            if self.kaputt:
                return httpx.Response(500, text="Traceback (most recent call last):\n  File \"/opt/lw/backup.py\"")
            return httpx.Response(200, json={"archives": [{"name": "2026-10-19-data", "time": "2026-10-19T03:00"}]})
        if path == "/api/v2/backups/close/":
            return httpx.Response(200, json={"unmounted": True})
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def erweiterung(monkeypatch, settings):
    from modules.libreworkspace.backend.connection import connection_path

    connection_path(settings.DATA_DIR).unlink(missing_ok=True)
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    e = Erweiterung()
    transport = httpx.MockTransport(e.handler)
    monkeypatch.setattr(client_module, "_transport", transport, raising=False)
    monkeypatch.setattr(outbound_client, "_transport", transport)
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return e


def anmelden(client, staff=True):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=staff)
    response = client.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200
    return client


def veralten(client):
    session = client.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()


def test_normale_konten_nicht(client, db, erweiterung):
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/backups").status_code == 403
    assert erweiterung.requests == []


def test_uebersicht_sagt_ob_frisch(client, db):
    body = anmelden(client).get("/api/libreworkspace/backups").json()
    assert body["target"] == "box.example" and body["fresh"] is True


def test_hineinsehen_braucht_frische_anmeldung(client, db, erweiterung):
    konto = anmelden(client)
    veralten(konto)
    antwort = konto.get("/api/libreworkspace/backups/browse?archive=2026-10-19-data")
    assert antwort.status_code == 403 and antwort.json()["code"] == "reauth_required"
    assert not [r for r in erweiterung.requests if "browse" in r.url.path]
    assert konto.post("/api/auth/reauth", data=json.dumps({"password": PASSWORD}),
                      content_type="application/json").status_code == 200
    assert konto.get("/api/libreworkspace/backups/browse?archive=2026-10-19-data").status_code == 200


def test_oeffnen_herunterladen_zurueckholen_stehen_im_protokoll(client, db):
    konto = anmelden(client)
    konto.get("/api/libreworkspace/backups/browse?archive=2026-10-19-data")
    antwort = konto.get("/api/libreworkspace/backups/file?archive=2026-10-19-data&path=data/urlaub.mp4")
    assert b"".join(antwort.streaming_content) == b"film" * 1000
    assert antwort["Content-Type"] == "video/mp4" and "urlaub.mp4" in antwort["Content-Disposition"]
    konto.post("/api/libreworkspace/backups/restore", data=json.dumps({"archive": "2026-10-19-data",
                                                                       "path": "data/urlaub.mp4"}),
               content_type="application/json")
    eintraege = [(e.action, e.path, e.detail) for e in BackupAccess.objects.order_by("at")]
    assert eintraege == [("open", "", ""), ("download", "data/urlaub.mp4", ""),
                         ("restore", "data/urlaub.mp4", "/data/urlaub.mp4")]
    log = konto.get("/api/libreworkspace/backups/log").json()["entries"]
    assert [e["action"] for e in log][0] == "restore" and log[0]["user"] == "chefin"


def test_fehler_der_erweiterung_mit_code(client, db):
    antwort = anmelden(client).get("/api/libreworkspace/backups/search?archive=2026-10-19-data&q=urlaub")
    assert antwort.status_code == 409
    assert antwort.json() == {"detail": "Gesperrt.", "code": "locked"}
    assert not BackupAccess.objects.exists()


@pytest.mark.parametrize("method,path", [
    ("post", "/api/libreworkspace/backups/run"),
    ("get", "/api/libreworkspace/backups/archives"),
    ("get", "/api/libreworkspace/backups/restore/abc123abc123"),
    ("post", "/api/libreworkspace/backups/close"),
])
def test_steuern_nur_administratoren(client, db, erweiterung, method, path):
    konto = anmelden(client, staff=False)
    assert getattr(konto, method)(path).status_code == 403
    assert erweiterung.requests == []


def test_sicherung_starten_geht_an_die_erweiterung_und_ins_protokoll(client, db, erweiterung):
    antwort = anmelden(client).post("/api/libreworkspace/backups/run")
    assert antwort.status_code == 202 and antwort.json() == {"started": True}
    gesendet = erweiterung.requests[-1]
    assert gesendet.method == "POST" and gesendet.url.path == "/api/v2/backups/run/"
    assert gesendet.headers["Authorization"] == f"Bearer {KEY}"
    assert [(e.action, e.username) for e in BackupAccess.objects.all()] == [("run", "chefin")]


def test_sicherung_laeuft_schon_ohne_protokoll(client, db, erweiterung):
    erweiterung.run_locked = True
    antwort = anmelden(client).post("/api/libreworkspace/backups/run")
    assert antwort.status_code == 409 and antwort.json() == {"detail": "Es läuft schon eine.", "code": "locked"}
    assert not BackupAccess.objects.exists()


def test_archive_ohne_frische_anmeldung_und_auf_wunsch_neu_gelesen(client, db, erweiterung):
    konto = anmelden(client)
    veralten(konto)  # die Liste der Archive zeigt keinen Inhalt - dafür reicht Administrator
    antwort = konto.get("/api/libreworkspace/backups/archives")
    assert antwort.status_code == 200 and antwort.json()["archives"][0]["name"] == "2026-10-19-data"
    assert "fresh" not in erweiterung.requests[-1].url.params
    konto.get("/api/libreworkspace/backups/archives?fresh=true")
    assert erweiterung.requests[-1].url.params["fresh"] == "1"
    assert not BackupAccess.objects.exists()


def test_fehler_der_gegenseite_ohne_details(client, db, erweiterung):
    erweiterung.kaputt = True
    antwort = anmelden(client).get("/api/libreworkspace/backups/archives")
    assert antwort.status_code == 502
    text = antwort.content.decode()
    assert "Traceback" not in text and "/opt/" not in text
    assert antwort.json()["detail"]


def test_stand_des_zurueckholens(client, db, erweiterung):
    konto = anmelden(client)
    antwort = konto.get("/api/libreworkspace/backups/restore/abc123abc123")
    assert antwort.status_code == 200 and antwort.json()["state"] == "done"
    assert erweiterung.requests[-1].url.path == "/api/v2/backups/restore/abc123abc123/"
    job = "fehlt0000000"
    fehlt = konto.get(f"/api/libreworkspace/backups/restore/{job}")
    assert fehlt.status_code == 404 and fehlt.json() == {"detail": "Unbekannter Auftrag.", "code": "not_found"}


def test_schliessen_haengt_die_sicherung_aus(client, db, erweiterung):
    antwort = anmelden(client).post("/api/libreworkspace/backups/close")
    assert antwort.status_code == 200 and antwort.json() == {"unmounted": True}
    assert erweiterung.requests[-1].method == "POST"
    assert erweiterung.requests[-1].url.path == "/api/v2/backups/close/"


def test_ohne_verbindung_keine_anfrage(client, db, erweiterung, monkeypatch):
    monkeypatch.delenv("MODULSTACK_LW_EXT_URL")
    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY")
    antwort = anmelden(client).post("/api/libreworkspace/backups/run")
    assert antwort.status_code == 503
    assert erweiterung.requests == [] and not BackupAccess.objects.exists()
