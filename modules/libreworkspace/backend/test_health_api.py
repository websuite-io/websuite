"""Die Seite „Gesundheit“ (`health_api.py`): wer darf, frische Anmeldung, Bericht als Datei, Prompt."""

import json
import time

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client
from modules.libreworkspace.backend.models import Outage

KEY = "lwms_test"
PASSWORD = "ein-langes-Passwort-17"

OVERVIEW = {
    "checked_at": "2026-10-27T10:00:00Z",
    "apps": [{"id": "matrix", "name": "Matrix", "health": "degraded", "url": "https://matrix.example.org/",
              "parts": [{"name": "matrix-db-1", "kind": "container", "state": "down"}]}],
    "system": [],
    "server": {"ram": {"total_mb": 8192, "available_mb": 2048, "used_mb": 6144, "percent": 75.0}},
}

CHECK = {
    "checked_at": "2026-10-27T10:00:00Z",
    "lines": 20,
    "app": {"id": "matrix", "name": "Matrix", "health": "degraded", "url": "https://matrix.example.org/"},
    "checks": [{"id": "reachable", "ok": False, "value": "https://matrix.example.org/", "detail": "HTTP 502"}],
    "parts": [{
        "name": "matrix-db-1", "kind": "container", "state": "down", "raw_state": "exited", "health": "none",
        "restarts": 4, "started_at": None,
        "checks": [{"id": "running", "ok": False, "value": "exited", "detail": ""}],
        # Eine aeltere Erweiterung koennte etwas durchlassen - der Bericht schwaerzt noch einmal.
        "logs": ["FATAL: password authentication failed", "DB_PASSWORD=hunter2", "```boom```"],
        "logs_read": True,
    }],
    "server": OVERVIEW["server"],
}


class Erweiterung:
    def __init__(self):
        self.requests = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/api/v2/health/overview/":
            return httpx.Response(200, json=OVERVIEW)
        if path == "/api/v2/health/apps/matrix/check/":
            return httpx.Response(200, json={**CHECK, "lines": int(request.url.params["lines"])})
        if path == "/api/v2/health/system/":
            return httpx.Response(200, json={"smart": {"available": False, "disks": []}, "updates": {"count": 2}})
        if path == "/api/v2/health/history/":
            return httpx.Response(200, json={"source": "pmlogger", "range": request.url.params["range"], "points": []})
        if path.startswith("/api/v2/health/apps/"):
            return httpx.Response(404, json={"error": {"code": "not_found", "detail": "Unbekannte App."}})
        return httpx.Response(404, text="<html>Not Found</html>")


@pytest.fixture(autouse=True)
def erweiterung(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    e = Erweiterung()
    transport = httpx.MockTransport(e.handler)
    monkeypatch.setattr(outbound_client, "_transport", transport)
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return e


def anmelden(client, staff=True):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=staff, is_superuser=staff)
    response = client.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200
    return client


def veralten(client):
    session = client.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()


def test_uebersicht_mit_einstellung_und_offenen_ausfaellen(client, db):
    Outage.objects.create(app="matrix", app_name="Matrix", state="degraded", started_at=timezone.now())
    body = anmelden(client).get("/api/libreworkspace/health").json()
    assert body["apps"][0]["parts"][0]["name"] == "matrix-db-1"
    assert body["settings"] == {"every": 1, "warn": 85, "critical": 95}
    assert [o["app"] for o in body["open_outages"]] == ["matrix"]


def test_normale_konten_kommen_nicht_hinein(client, db, erweiterung):
    """Das Modul ist nur fuer Administratoren (`"access": "admin"`) - die Tuer des Core sperrt."""
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/health").status_code == 403
    assert konto.get("/api/libreworkspace/health/apps/matrix/check").status_code == 403
    assert erweiterung.requests == []


def test_pruefung_braucht_frische_anmeldung(client, db, erweiterung):
    konto = anmelden(client)
    veralten(konto)
    antwort = konto.get("/api/libreworkspace/health/apps/matrix/check")
    assert antwort.status_code == 403 and antwort.json()["code"] == "reauth_required"
    assert konto.get("/api/libreworkspace/health/apps/matrix/report").json()["code"] == "reauth_required"
    assert erweiterung.requests == []


def test_pruefung_mit_prompt_und_zeilen(client, db, erweiterung):
    body = anmelden(client).get("/api/libreworkspace/health/apps/matrix/check?lines=5000").json()
    assert erweiterung.requests[-1].url.params["lines"] == "200"
    assert body["parts"][0]["checks"][0]["ok"] is False
    assert "Matrix" in body["prompt"] and "Ursache" in body["prompt"]
    assert "hunter2" not in body["prompt"]


def test_bericht_ist_eine_datei_nie_eine_seite(client, db):
    Outage.objects.create(app="matrix", app_name="Matrix", part="matrix-db-1", state="down",
                          started_at=timezone.now())
    antwort = anmelden(client).get("/api/libreworkspace/health/apps/matrix/report")
    assert antwort.status_code == 200
    assert antwort["Content-Type"].startswith("text/markdown")
    assert antwort["Content-Disposition"].startswith('attachment; filename="bericht-matrix-')
    assert "sandbox" in antwort["Content-Security-Policy"] and antwort["X-Content-Type-Options"] == "nosniff"
    text = antwort.content.decode()
    assert "# Bericht zur App Matrix" in text and "matrix-db-1" in text and "läuft noch" in text
    assert "hunter2" not in text
    assert "````" in text  # der Zaun ist laenger als die Backticks im Log


def test_bericht_auf_englisch(client, db):
    antwort = anmelden(client).get("/api/libreworkspace/health/apps/matrix/report", HTTP_ACCEPT_LANGUAGE="en")
    assert "# Report on the app Matrix" in antwort.content.decode()


def test_unbekannte_app_und_alte_erweiterung(client, db, monkeypatch):
    konto = anmelden(client)
    assert konto.get("/api/libreworkspace/health/apps/gibtsnicht/check").json()["detail"] == "Unbekannte App."
    assert konto.get("/api/libreworkspace/health/apps/..%2Fetc/check").status_code == 404
    # Eine Erweiterung von vor Server 0.1.3 kennt `health/` nicht.
    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(lambda r: httpx.Response(404, text="x")))
    antwort = konto.get("/api/libreworkspace/health")
    assert antwort.status_code == 404 and "aktualisieren" in antwort.json()["detail"]


def test_fehler_ohne_interna(client, db, monkeypatch):
    def kaputt(request):
        raise httpx.ConnectError("[Errno 61] Connection refused to 127.0.0.1:11124")

    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(kaputt))
    antwort = anmelden(client).get("/api/libreworkspace/health")
    assert antwort.status_code == 503
    assert "127.0.0.1" not in antwort.json()["detail"] and "Errno" not in antwort.json()["detail"]


def test_ausfaelle_und_einstellung(client, db):
    konto = anmelden(client)
    Outage.objects.create(app="matrix", app_name="Matrix", state="failed", started_at=timezone.now())
    body = konto.get("/api/libreworkspace/health/outages").json()
    assert body["outages"][0]["open"] is True and body["availability"][0]["app"] == "matrix"
    assert body["windows"] == ["24h", "7d", "30d", "90d"]
    put = lambda data: konto.put("/api/libreworkspace/health/settings", data=json.dumps(data),  # noqa: E731
                                 content_type="application/json")
    assert put({"every": 5}).json()["every"] == 5
    assert put({"every": 16}).status_code == 400
    assert put({"warn": 90, "critical": 80}).status_code == 400


def test_kein_schluessel_kommt_an_die_gesundheit(client, db):
    """`session_only`: auch ein Schluessel eines Administrators nicht."""
    from core.backend.platform.test_security_contract import session_only_paths

    assert any("/api/libreworkspace/health".startswith(p) for p in session_only_paths())


def test_daten_aus_dem_system_und_verlauf(client, db, erweiterung):
    """Server 0.1.5: nur lesend durchgereicht, Zeitraum nur aus der Liste."""
    konto = anmelden(client)
    assert konto.get("/api/libreworkspace/health/system").json()["updates"]["count"] == 2
    assert konto.get("/api/libreworkspace/health/history?range=7d").json()["range"] == "7d"
    assert konto.get("/api/libreworkspace/health/history?range=../x").json()["range"] == "24h"
    assert {r.method for r in erweiterung.requests} == {"GET"}


def test_daten_aus_dem_system_nur_fuer_admins(client, db, erweiterung):
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/health/system").status_code == 403
    assert konto.get("/api/libreworkspace/health/history").status_code == 403
    assert erweiterung.requests == []
