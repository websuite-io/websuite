"""Vom Testserver in die Produktion: Übernehmen und „direkt oder über den Testserver“ (Business-Produktivserver)."""

import json

from core.backend.platform import edition
from core.extensions.updates.backend import updates_api
from core.backend.platform.test_edition import (  # noqa: F401 - Fixtures
    chefin,
    eintragen,
    frisch,
    herstellerschluessel,
    lizenzserver,
    sauber,
    schluessel,
)


def test_produktion_uebernimmt_die_version_des_testservers(client, settings, chefin, herstellerschluessel,
                                                          lizenzserver, monkeypatch, tmp_path):
    monkeypatch.setattr(updates_api, "STATE_DIR", tmp_path / "state")
    (tmp_path / "state").mkdir()
    monkeypatch.setattr(updates_api, "running_version", lambda: "v1.3.1")
    monkeypatch.setattr(updates_api, "remote_tags", lambda refresh=False: ["v1.3.1"])
    settings.CONTAINER = ""
    update_json = settings.DATA_DIR / "update.json"
    update_json.unlink(missing_ok=True)
    eintragen(settings, schluessel(herstellerschluessel))
    lizenzserver["antwort"] = (200, {"valid": True, "plan": "updates", "test_server": {
        "version": "1.3.2-beta.3", "channel": "beta", "last_seen": "2026-11-07T03:30:00Z", "x": "nicht weiter"}})
    assert edition.check_online(settings.DATA_DIR)["state"] == "ok"
    assert edition.read_record(settings.DATA_DIR)["test_server"] == {
        "version": "1.3.2-beta.3", "channel": "beta", "last_seen": "2026-11-07T03:30:00Z"}
    client.login(username="chefin", password="geheim123")
    frisch(client)
    try:
        test = client.get("/api/updates").json()["test_server"]
        assert test["version"] == "v1.3.2-beta.3" and test["adoptable"] is True
        # Nur genau diese Version, nur frisch angemeldet.
        assert client.post("/api/updates/adopt", data=json.dumps({"version": "v1.3.3"}),
                           content_type="application/json").status_code == 409
        frisch(client, alt=True)
        assert client.post("/api/updates/adopt", data=json.dumps({"version": "v1.3.2-beta.3"}),
                           content_type="application/json").status_code == 403
        frisch(client)
        assert client.post("/api/updates/adopt", data=json.dumps({"version": "v1.3.2-beta.3"}),
                           content_type="application/json").json() == {"requested": True}
        assert json.loads(update_json.read_text())["target"] == "v1.3.2-beta.3"
        assert (settings.DATA_DIR / "update-request").exists()
        # Auf dem Business-Produktivserver: Sicherheit direkt, Funktionen ueber den Testserver.
        assert client.get("/api/updates").json()["policy_allowed"] is True
        antwort = client.put("/api/updates", data=json.dumps(
            {"channel": "business", "auto": True, "policy": {"security": "direct", "features": "test"}}),
            content_type="application/json")
        assert antwort.json()["policy"] == {"security": "direct", "features": "test"}
        assert json.loads(update_json.read_text())["policy"] == {"security": "direct", "features": "test"}
        # „Jetzt aktualisieren“ danach nimmt wieder die neueste im Kanal.
        client.post("/api/updates/run")
        assert "target" not in json.loads(update_json.read_text())
        # Der Testserver selbst sieht nichts zum Uebernehmen.
        client.put("/api/edition", data=json.dumps({"role": "test"}), content_type="application/json")
        assert client.get("/api/updates").json()["test_server"] is None
    finally:
        update_json.unlink(missing_ok=True)
        (settings.DATA_DIR / "update-request").unlink(missing_ok=True)
