"""Wazuh: API v4 und Indexer nachgebaut (MockTransport) - lesen, melden, Einstellung, TLS - und aus heisst aus."""

import base64
import datetime
import json
import ssl
import time

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client
from core.backend.platform.models import Connection

from . import wazuh

PASSWORD = "ein-langes-Passwort-17"
API = "https://wazuh.example.org:55000"
INDEXER = "https://wazuh.example.org:9200"


def alarm(_id, level, minute, description="sshd: authentication failed.", groups=("sshd",), agent="server", path=None):
    source = {"timestamp": f"2026-10-30T10:{minute:02d}:00.000+0000",
              "rule": {"id": "5710", "level": level, "description": description, "groups": list(groups)},
              "agent": {"id": "001", "name": agent}, "full_log": "Failed password for root from 203.0.113.9"}
    if path:
        source["syscheck"] = {"path": path, "event": "modified"}
    return {"_index": "wazuh-alerts-4.x-2026.10.30", "_id": _id, "_source": source}


class WazuhNachbau:
    """Antwortet wie Wazuh 4.9: API mit JWT, Indexer mit Basic - und merkt sich jede Anfrage."""

    def __init__(self):
        self.requests = []
        self.hits = [alarm("a1", 12, 5, "Integrity checksum changed.", ("ossec", "syscheck"), path="/etc/passwd"),
                     alarm("a2", 7, 3)]
        self.token_calls = 0
        self.valid_token = "jwt-1"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        auth = request.headers.get("Authorization", "")
        if request.url.host == "127.0.0.1":
            return httpx.Response(404, text="x")
        if url.startswith(API):
            path = request.url.path
            if path == "/security/user/authenticate":
                if auth != "Basic " + base64.b64encode(b"websuite-leser:wazuh-pass").decode():
                    return httpx.Response(401, json={"title": "Unauthorized", "detail": "Invalid credentials"})
                self.token_calls += 1
                return httpx.Response(200, json={"data": {"token": self.valid_token}, "error": 0})
            if auth != f"Bearer {self.valid_token}":
                return httpx.Response(401, json={"title": "Unauthorized", "detail": "Invalid token"})
            if path == "/":
                return httpx.Response(200, json={"data": {"title": "Wazuh API REST", "api_version": "4.9.2"}, "error": 0})
            if path == "/agents":
                items = [{"id": "001", "name": "server", "status": "active", "version": "Wazuh v4.9.2",
                          "lastKeepAlive": "2026-10-30T10:09:00+00:00", "ip": "198.51.100.4",
                          "os": {"name": "Debian GNU/Linux", "version": "12"}}]
                if request.url.params.get("name") not in (None, "server"):
                    items = []
                return httpx.Response(200, json={"data": {"affected_items": items, "total_affected_items": len(items),
                                                          "total_failed_items": 0, "failed_items": []},
                                                 "message": "All selected agents information was returned", "error": 0})
            if path == "/syscheck/001/last_scan":
                return httpx.Response(200, json={"data": {"affected_items": [{"start": "2026-10-30T09:00:00Z", "end": "2026-10-30T09:02:00Z"}],
                                                          "total_affected_items": 1}, "error": 0})
            if path == "/syscheck/001":
                return httpx.Response(200, json={"data": {"affected_items": [
                    {"file": "/etc/passwd", "date": "2026-10-30T10:05:00Z", "changes": 3, "type": "file", "size": 1830, "uname": "root"}],
                    "total_affected_items": 1}, "error": 0})
            return httpx.Response(404, json={"title": "Not Found"})
        if url.startswith(INDEXER):
            if auth != "Basic " + base64.b64encode(b"websuite-leser:indexer-pass").decode():
                return httpx.Response(401, json={"error": "Unauthorized"})
            if request.url.path != "/wazuh-alerts-*/_search" or request.method != "POST":
                return httpx.Response(404, json={"error": "no such index"})
            body = json.loads(request.content)
            filters = body["query"]["bool"]["filter"] if "bool" in body["query"] else []
            level = next((f["range"]["rule.level"]["gte"] for f in filters if "rule.level" in f.get("range", {})), 0)
            since = next((f["range"]["timestamp"]["gte"] for f in filters if "timestamp" in f.get("range", {})), "")
            fim_only = any(f.get("term", {}).get("rule.groups") == "syscheck" for f in filters)
            hits = [h for h in self.hits if h["_source"]["rule"]["level"] >= level
                    and (not fim_only or "syscheck" in h["_source"]["rule"]["groups"])
                    and (not since.startswith("2026") or h["_source"]["timestamp"].replace("+0000", "Z") >= since)]
            hits.sort(key=lambda h: h["_source"]["timestamp"], reverse=True)
            return httpx.Response(200, json={"took": 3, "timed_out": False,
                                             "hits": {"total": {"value": len(hits), "relation": "eq"}, "hits": hits[:body.get("size", 10)]}})
        return httpx.Response(404, text="?")


@pytest.fixture(autouse=True)
def nachbau(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    fake = WazuhNachbau()
    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(fake))
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    from django.core.cache import cache

    cache.clear()
    return fake


def verbindungen(db=None, **options):
    api = Connection.objects.create(kind="wazuh", label="Wazuh", url=API, secret="wazuh-pass",
                                    options={"auth": "password", "username": "websuite-leser", **options})
    indexer = Connection.objects.create(kind="wazuh_indexer", label="Indexer", url=INDEXER, secret="indexer-pass",
                                        options={"auth": "password", "username": "websuite-leser"})
    return api, indexer


def einrichten(**changes):
    api, indexer = verbindungen()
    wazuh.write_settings({**wazuh.DEFAULTS, "api": str(api.id), "indexer": str(indexer.id), "agent": "server", **changes})
    return api, indexer


def anmelden(client, staff=True):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=staff, is_superuser=staff)
    assert client.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                       content_type="application/json").status_code == 200
    return client


def test_uebersicht_liest_agent_dateien_und_alarme(db, nachbau):
    einrichten()
    data = wazuh.overview()
    assert data["agent"]["status"] == "active" and data["agent"]["os"] == "Debian GNU/Linux 12"
    assert data["fim"]["last_scan"]["end"] == "2026-10-30T09:02:00Z"
    assert data["fim"]["files"][0] == {"file": "/etc/passwd", "date": "2026-10-30T10:05:00Z", "changes": 3,
                                       "type": "file", "user": "root"}
    assert [a["id"] for a in data["alerts"]["alerts"]] == ["a1", "a2"]
    assert data["alerts"]["alerts"][0]["path"] == "/etc/passwd"
    # Der volle Logtext geht nicht an den Browser.
    assert "203.0.113.9" not in json.dumps(data)
    assert [a["id"] for a in data["fim_events"]["alerts"]] == ["a1"]
    # Nur lesend: an die API nur GET (ausser der Anmeldung), am Indexer nur die Suche.
    for request in nachbau.requests:
        assert request.method == "GET" or request.url.path in ("/security/user/authenticate", "/wazuh-alerts-*/_search")
    # Eine Minute zwischengespeichert, das Token zehn.
    vorher = len(nachbau.requests)
    wazuh.overview()
    assert len(nachbau.requests) == vorher and nachbau.token_calls == 1


def test_stufe_und_agent_filtern(db, nachbau):
    einrichten(min_level=10)
    assert [a["id"] for a in wazuh.overview()["alerts"]["alerts"]] == ["a1"]
    body = json.loads(next(r for r in nachbau.requests if r.url.path.endswith("_search")).content)
    assert {"term": {"agent.name": "server"}} in body["query"]["bool"]["filter"]
    assert "full_log" not in body["_source"]


def test_abgelaufenes_token_wird_erneuert(db, nachbau):
    api, _ = einrichten()
    wazuh.api_get(api, "/")
    nachbau.valid_token = "jwt-2"
    assert wazuh.api_get(api, "/")["data"]["api_version"] == "4.9.2"
    assert nachbau.token_calls == 2


def test_falsches_passwort_ohne_interna(db, nachbau):
    api, _ = einrichten()
    api.secret = "falsch"
    api.save()
    data = wazuh.overview()
    assert data["agent"] is None and data["agent_error"] == "Die Wazuh-API lehnt die Anmeldung ab."
    assert "wazuh.example.org" not in data["agent_error"] and "falsch" not in json.dumps(data)
    assert data["alerts"]["total"] == 2  # der Indexer geht trotzdem


def test_token_statt_passwort(db, nachbau):
    api, _ = verbindungen()
    api.options = {"auth": "token"}
    api.secret = "jwt-1"
    api.save()
    assert wazuh.test_api(api)["ok"] is True
    assert nachbau.token_calls == 0


def test_ohne_indexer_keine_alarme_aber_agent(db, nachbau):
    api, _ = verbindungen()
    wazuh.write_settings({**wazuh.DEFAULTS, "api": str(api.id)})
    data = wazuh.overview()
    assert data["alerts"] is None and data["agent"]["name"] == "server"
    assert wazuh.interval() == 0
    assert wazuh.watch() == "Kein Indexer"


def test_melden_neuer_alarme_einmal(db, nachbau, monkeypatch):
    from core.backend.platform.models import Notification

    gemeldet = []
    monkeypatch.setattr(wazuh.events, "notify", lambda name, data: gemeldet.append((name, data)))
    get_user_model().objects.create_user("admin", password=PASSWORD, is_staff=True)
    get_user_model().objects.create_user("team", password=PASSWORD)
    einrichten(notify_level=12)
    wazuh._write(wazuh.STATE, {"since": "2026-10-30T10:00:00.000Z", "seen": []})
    assert wazuh.interval() == wazuh.EVERY
    assert wazuh.watch() == "1 neue Alarme"
    assert [d["id"] for _, d in gemeldet] == ["a1"] and gemeldet[0][0] == "libreworkspace.wazuh.alarm"
    assert "full_log" not in gemeldet[0][1]
    assert [n.user.username for n in Notification.objects.all()] == ["admin"]
    assert Notification.objects.get().params["level"] == 12
    # Derselbe Alarm kommt nicht zweimal.
    assert wazuh.watch() == "Keine neuen Alarme"
    nachbau.hits.append(alarm("a3", 13, 8, "Rootkit detected."))
    assert wazuh.watch() == "1 neue Alarme"
    assert [d["id"] for _, d in gemeldet] == ["a1", "a3"]


def test_ca_aus_einem_einzeiligen_feld():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Eigene CA")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True).sign(key, hashes.SHA256()))
    pem = cert.public_bytes(serialization.Encoding.PEM).decode()
    flat = pem.replace("\n", "")
    assert wazuh.normalize_ca(flat) == pem
    ssl.create_default_context(cadata=wazuh.normalize_ca(flat))
    for bad in ("kein pem", "-----BEGIN CERTIFICATE-----AAAA-----END CERTIFICATE-----", "-----BEGIN CERTIFICATE-----<x>-----END CERTIFICATE-----"):
        with pytest.raises(ValueError):
            wazuh.normalize_ca(bad)
    assert wazuh.normalize_ca("") == ""


def test_tls_eigene_ca_und_name(db):
    api, _ = verbindungen(ca="", tls_name="wazuh.indexer")
    kwargs = wazuh._tls(api)
    assert kwargs == {"extensions": {"sni_hostname": "wazuh.indexer"}}
    api.options["tls_name"] = "x; rm"
    assert "extensions" not in wazuh._tls(api)


def anlegen(konto, kind, **body):
    return konto.post("/api/connections", data=json.dumps({"kind": kind, "label": "W", **body}),
                      content_type="application/json")


def test_verbindung_anlegen_prueft_und_verraet_kein_geheimnis(client, db, nachbau):
    konto = anmelden(client)
    assert anlegen(konto, "wazuh", url="http://wazuh.example.org:55000", secret="x",
                   options={"auth": "password", "username": "u"}).status_code == 400
    assert anlegen(konto, "wazuh", url=API, secret="x", options={"auth": "password"}).status_code == 400
    assert anlegen(konto, "wazuh", url=API, secret="x", options={"auth": "password", "username": "u", "ca": "kaputt"}).status_code == 400
    ok = anlegen(konto, "wazuh", url=API, secret="wazuh-pass", options={"auth": "password", "username": "websuite-leser"})
    assert ok.status_code == 200 and "wazuh-pass" not in ok.content.decode()
    assert konto.post(f"/api/connections/{ok.json()['id']}/test").json()["ok"] is True


def test_einstellung_nur_frisch_und_geprueft(client, db, nachbau):
    api, indexer = verbindungen()
    konto = anmelden(client)
    put = lambda body: konto.put("/api/libreworkspace/wazuh", data=json.dumps(body),  # noqa: E731
                                 content_type="application/json")
    assert put({"api": str(api.id), "indexer": str(indexer.id), "agent": "server", "min_level": 5}).json()["min_level"] == 5
    assert put({"api": str(indexer.id)}).status_code == 400  # falsche Art
    assert put({"agent": "a b; rm"}).status_code == 400
    assert put({"notify_level": 99}).status_code == 400
    assert put({"min_level": True}).status_code == 400
    session = konto.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()
    assert put({"agent": "anders"}).json()["code"] == "reauth_required"
    assert konto.get("/api/libreworkspace/wazuh").json()["agent"] == "server"
    # Lesen geht ohne frische Anmeldung.
    assert konto.get("/api/libreworkspace/wazuh/overview").json()["agent"]["name"] == "server"


def test_normale_konten_nicht(client, db, nachbau):
    einrichten()
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/wazuh/overview").status_code == 403
    assert konto.get("/api/libreworkspace/wazuh").status_code == 403
    assert nachbau.requests == []


def test_nur_mit_sitzung():
    from core.backend.platform.test_security_contract import session_only_paths

    assert any("/api/libreworkspace/wazuh".startswith(p) for p in session_only_paths())


def test_aus_heisst_aus(client, db, settings, nachbau):
    from core.backend.platform import connections, schedules
    from core.backend.registry import EVENTS, SCHEDULES
    from core.backend.registry.state import ModuleState, write_state

    einrichten()
    konto = anmelden(client)
    assert {"wazuh", "wazuh_indexer"} <= {k.kind for k in connections.available_kinds()}
    assert schedules.due(SCHEDULES["libreworkspace.wazuh.alarme"])
    assert EVENTS["libreworkspace.wazuh.alarm"].module == "libreworkspace.wazuh"
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.wazuh"})))
    assert konto.get("/api/libreworkspace/wazuh/overview").status_code == 404
    assert not {"wazuh", "wazuh_indexer"} & {k.kind for k in connections.available_kinds()}
    assert not schedules.due(SCHEDULES["libreworkspace.wazuh.alarme"])
    assert nachbau.requests == []
