"""Die Edition: Community ohne Schluessel, Business mit einem signierten Schluessel."""

import base64
import json
import os
import stat
import time
from datetime import date, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform import edition


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


@pytest.fixture(scope="module")
def herstellerschluessel():
    return Ed25519PrivateKey.generate()


def oeffentlich(private: Ed25519PrivateKey) -> str:
    return b64(private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))


def schluessel(private: Ed25519PrivateKey, **payload) -> str:
    daten = {"edition": "business", "plan": "updates", "customer": "Muster GmbH", **payload}
    body = b64(json.dumps(daten).encode())
    signatur = private.sign(f"{edition.TOKEN_PREFIX}.{body}".encode())
    return f"{edition.TOKEN_PREFIX}.{body}.{b64(signatur)}"


@pytest.fixture(autouse=True)
def sauber(settings, herstellerschluessel):
    """DATA_DIR gilt fuer die ganze Sitzung - kein Schluessel darf liegen bleiben."""
    settings.EDITION_PUBLIC_KEY = oeffentlich(herstellerschluessel)
    settings.LICENSE_KEY = ""
    edition.edition_path(settings.DATA_DIR).unlink(missing_ok=True)
    yield
    edition.edition_path(settings.DATA_DIR).unlink(missing_ok=True)


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)


def frisch(client, *, alt: bool = False):
    session = client.session
    session[SESSION_KEY] = 0 if alt else int(time.time())
    session.save()


# --- Pruefung ---


def test_ohne_schluessel_ist_es_community(settings):
    status = edition.edition_status(settings.DATA_DIR)
    assert status["edition"] == "community"
    assert status["plan"] is None and status["reason"] is None and status["key_hint"] == ""


@pytest.mark.parametrize("plan", edition.PLANS)
def test_gueltiger_schluessel_ist_business(herstellerschluessel, plan):
    daten = edition.verify(schluessel(herstellerschluessel, plan=plan))
    assert daten["plan"] == plan and daten["edition"] == "business"


def test_veraendertes_token_gilt_nicht(herstellerschluessel):
    token = schluessel(herstellerschluessel, plan="updates")
    praefix, body, signatur = token.split(".")
    fremd = b64(json.dumps({"edition": "business", "plan": "support"}).encode())
    with pytest.raises(edition.EditionError) as error:
        edition.verify(f"{praefix}.{fremd}.{signatur}")
    assert error.value.reason == "invalid"


def test_fremd_signiert_gilt_nicht():
    token = schluessel(Ed25519PrivateKey.generate())
    with pytest.raises(edition.EditionError) as error:
        edition.verify(token)
    assert error.value.reason == "invalid"


@pytest.mark.parametrize("muell", ["", "abc", "wsb1.x", "wsb1.x.y.z", "andere.x.y", "wsb1..", "wsb1.!!!.???"])
def test_muell_ist_kein_schluessel(muell):
    with pytest.raises(edition.EditionError):
        edition.verify(muell)


def test_abgelaufen_gilt_nicht(herstellerschluessel):
    gestern = (date.today() - timedelta(days=1)).isoformat()
    with pytest.raises(edition.EditionError) as error:
        edition.verify(schluessel(herstellerschluessel, expires=gestern))
    assert error.value.reason == "expired"
    heute = date.today().isoformat()
    assert edition.verify(schluessel(herstellerschluessel, expires=heute))["plan"] == "updates"


def test_unbekannter_plan_gilt_nicht(herstellerschluessel):
    with pytest.raises(edition.EditionError):
        edition.verify(schluessel(herstellerschluessel, plan="gratis"))


def test_ohne_oeffentlichen_schluessel_gilt_keiner(settings, herstellerschluessel):
    settings.EDITION_PUBLIC_KEY = ""
    with pytest.raises(edition.EditionError) as error:
        edition.verify(schluessel(herstellerschluessel))
    assert error.value.reason == "no_verifier"


def test_ungueltiger_schluessel_macht_community_aber_sperrt_nicht(settings, herstellerschluessel):
    gestern = (date.today() - timedelta(days=1)).isoformat()
    edition.write_record(settings.DATA_DIR, {"key": schluessel(herstellerschluessel, expires=gestern)})
    status = edition.edition_status(settings.DATA_DIR)
    assert status["edition"] == "community" and status["reason"] == "expired"
    assert status["key_hint"]


def test_schluessel_aus_der_installation_gilt(settings, herstellerschluessel):
    settings.LICENSE_KEY = schluessel(herstellerschluessel, plan="support", support={"email": "hilfe@example.org"})
    status = edition.edition_status(settings.DATA_DIR)
    assert status["edition"] == "business" and status["source"] == "env"
    assert status["support"] == {"email": "hilfe@example.org"}


def test_eingetragener_schluessel_geht_vor(settings, herstellerschluessel):
    settings.LICENSE_KEY = schluessel(herstellerschluessel, plan="updates")
    edition.write_record(settings.DATA_DIR, {"key": schluessel(herstellerschluessel, plan="support")})
    status = edition.edition_status(settings.DATA_DIR)
    assert status["plan"] == "support" and status["source"] == "file"


def test_support_angaben_nur_bei_der_lizenz_support(settings, herstellerschluessel):
    settings.LICENSE_KEY = schluessel(herstellerschluessel, plan="updates", support={"email": "x@example.org"})
    assert edition.edition_status(settings.DATA_DIR)["support"] is None


# --- Endpunkte ---


def test_abgemeldet_nichts(client, db):
    assert client.get("/api/edition").status_code == 401
    assert client.put("/api/edition", data="{}", content_type="application/json").status_code == 401
    assert client.delete("/api/edition").status_code == 401


def test_jeder_angemeldete_liest_die_edition_nie_den_schluessel(client, settings, anna, herstellerschluessel):
    token = schluessel(herstellerschluessel, plan="support")
    edition.write_record(settings.DATA_DIR, {"key": token})
    client.login(username="anna", password="geheim123")
    antwort = client.get("/api/edition")
    assert antwort.status_code == 200
    assert antwort.json()["edition"] == "business"
    assert token not in antwort.content.decode()
    assert antwort.json()["key_hint"] == token[-4:]


def test_nur_ein_administrator_traegt_ein(client, settings, anna, chefin, herstellerschluessel):
    token = schluessel(herstellerschluessel)
    client.login(username="anna", password="geheim123")
    frisch(client)
    antwort = client.put("/api/edition", data=json.dumps({"key": token}), content_type="application/json")
    assert antwort.status_code == 403
    assert not edition.edition_path(settings.DATA_DIR).exists()


def test_eintragen_verlangt_frische_anmeldung(client, settings, chefin, herstellerschluessel):
    token = schluessel(herstellerschluessel)
    client.login(username="chefin", password="geheim123")
    frisch(client, alt=True)
    antwort = client.put("/api/edition", data=json.dumps({"key": token}), content_type="application/json")
    assert antwort.status_code == 403 and antwort.json()["code"] == "reauth_required"
    assert not edition.edition_path(settings.DATA_DIR).exists()
    antwort = client.delete("/api/edition")
    assert antwort.status_code == 403 and antwort.json()["code"] == "reauth_required"


def test_ein_schluessel_kommt_nicht_an_die_edition(settings):
    """Mit einem API-Schluessel (`ms_…`) sind Eintragen und Entfernen nicht erreichbar."""
    from core.backend.platform.access import session_only_paths

    assert any("/api/edition".startswith(pfad) for pfad in session_only_paths())


def test_eintragen_speichert_privat_und_zeigt_nur_die_endung(client, settings, chefin, herstellerschluessel):
    token = schluessel(herstellerschluessel, plan="support")
    client.login(username="chefin", password="geheim123")
    frisch(client)
    antwort = client.put("/api/edition", data=json.dumps({"key": token}), content_type="application/json")
    assert antwort.status_code == 200
    body = antwort.json()
    assert body["edition"] == "business" and body["plan"] == "support" and body["source"] == "file"
    assert token not in antwort.content.decode()
    pfad = edition.edition_path(settings.DATA_DIR)
    assert stat.S_IMODE(os.stat(pfad).st_mode) == 0o600
    gespeichert = json.loads(pfad.read_text())
    assert gespeichert["key"] == token and gespeichert["server_id"] and gespeichert["saved_by"] == "chefin"
    assert not pfad.with_suffix(".json.tmp").exists()


def test_ungueltiger_schluessel_wird_nicht_gespeichert_und_nicht_genannt(client, settings, chefin):
    muell = "wsb1.geheim.geheim"
    client.login(username="chefin", password="geheim123")
    frisch(client)
    antwort = client.put("/api/edition", data=json.dumps({"key": muell}), content_type="application/json")
    assert antwort.status_code == 400
    assert muell not in antwort.content.decode()
    assert not edition.edition_path(settings.DATA_DIR).exists()


def test_abgelaufener_schluessel_wird_nicht_gespeichert(client, settings, chefin, herstellerschluessel):
    gestern = (date.today() - timedelta(days=1)).isoformat()
    token = schluessel(herstellerschluessel, expires=gestern)
    client.login(username="chefin", password="geheim123")
    frisch(client)
    antwort = client.put("/api/edition", data=json.dumps({"key": token}), content_type="application/json")
    assert antwort.status_code == 400 and token not in antwort.content.decode()
    assert not edition.edition_path(settings.DATA_DIR).exists()


def test_rolle_nur_mit_schluessel(client, settings, chefin, herstellerschluessel):
    client.login(username="chefin", password="geheim123")
    frisch(client)
    ohne = client.put("/api/edition", data=json.dumps({"role": "test"}), content_type="application/json")
    assert ohne.status_code == 400
    client.put("/api/edition", data=json.dumps({"key": schluessel(herstellerschluessel)}), content_type="application/json")
    mit = client.put("/api/edition", data=json.dumps({"role": "test"}), content_type="application/json")
    assert mit.status_code == 200 and mit.json()["role"] == "test"
    unbekannt = client.put("/api/edition", data=json.dumps({"role": "dev"}), content_type="application/json")
    assert unbekannt.status_code == 400


def test_entfernen_macht_community_und_behaelt_die_kennung(client, settings, chefin, herstellerschluessel):
    client.login(username="chefin", password="geheim123")
    frisch(client)
    client.put("/api/edition", data=json.dumps({"key": schluessel(herstellerschluessel), "role": "test"}),
               content_type="application/json")
    kennung = edition.read_record(settings.DATA_DIR)["server_id"]
    antwort = client.delete("/api/edition")
    assert antwort.status_code == 200
    body = antwort.json()
    assert body["edition"] == "community" and body["role"] == "production" and body["key_hint"] == ""
    assert "key" not in edition.read_record(settings.DATA_DIR)
    assert edition.read_record(settings.DATA_DIR)["server_id"] == kennung


def test_beta_nur_mit_business_schluessel(client, settings, chefin, herstellerschluessel):
    """Den Kanal Beta waehlt nur ein Business-Server (Test oder auf Wunsch Produktion); ohne Schluessel Community."""
    settings.CHANNEL, settings.UPDATE_CHANNEL = "", "community"
    update_json = settings.DATA_DIR / "update.json"
    update_json.unlink(missing_ok=True)
    client.login(username="chefin", password="geheim123")
    frisch(client)

    def waehle(kanal):
        return client.put("/api/updates", data=json.dumps({"channel": kanal, "auto": True}),
                          content_type="application/json")

    try:
        assert waehle("beta").status_code == 403
        assert client.get("/api/updates").json()["channels"] == ["business", "community"]
        client.put("/api/edition", data=json.dumps({"key": schluessel(herstellerschluessel)}),
                   content_type="application/json")
        assert client.get("/api/updates").json()["channels"] == ["beta", "business", "community"]
        assert waehle("beta").json()["channel"] == "beta"
        # Alpha ist rein intern - auch mit Schluessel nicht.
        assert waehle("alpha").status_code == 403
        # Schluessel entfernt: Community.
        client.delete("/api/edition")
        assert json.loads(update_json.read_text())["channel"] == "community"
        assert waehle("beta").status_code == 403
    finally:
        update_json.unlink(missing_ok=True)


def test_alpha_nur_intern(client, settings, chefin):
    """Alpha bei der Installation gewaehlt (Entwicklung des Herstellers): die App sperrt ihn nicht aus."""
    settings.CHANNEL, settings.UPDATE_CHANNEL = "", "alpha"
    (settings.DATA_DIR / "update.json").unlink(missing_ok=True)
    client.login(username="chefin", password="geheim123")
    frisch(client)
    try:
        antwort = client.put("/api/updates", data=json.dumps({"channel": "alpha", "auto": True}),
                             content_type="application/json")
        assert antwort.status_code == 200 and antwort.json()["channels"] == ["alpha", "business", "community"]
        # Einmal weg von Alpha, kommt die App nicht mehr zurueck.
        client.put("/api/updates", data=json.dumps({"channel": "business", "auto": True}),
                   content_type="application/json")
        settings.UPDATE_CHANNEL = "business"
        assert client.put("/api/updates", data=json.dumps({"channel": "alpha", "auto": True}),
                          content_type="application/json").status_code == 403
    finally:
        (settings.DATA_DIR / "update.json").unlink(missing_ok=True)


def test_nichts_zu_speichern(client, chefin):
    client.login(username="chefin", password="geheim123")
    frisch(client)
    assert client.put("/api/edition", data="{}", content_type="application/json").status_code == 400


# --- Werkzeug des Herstellers ---


def test_werkzeug_stellt_schluessel_aus_die_der_server_prueft(settings):
    import importlib.util

    from core.backend.registry.activation import REPO_ROOT

    spec = importlib.util.spec_from_file_location("edition_token", REPO_ROOT / "core" / "tools" / "edition_token.py")
    werkzeug = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(werkzeug)

    privat, oeffentlich = werkzeug.generate()
    settings.EDITION_PUBLIC_KEY = oeffentlich
    token = werkzeug.sign(privat, plan="support", customer="Äpfel & Birnen GmbH", expires="2099-12-31",
                          support={"email": "hilfe@example.org", "reply": "1 Werktag"})
    daten = edition.verify(token)
    assert daten["plan"] == "support" and daten["customer"] == "Äpfel & Birnen GmbH"
    assert daten["support"]["reply"] == "1 Werktag"
    with pytest.raises(ValueError):
        werkzeug.sign(privat, plan="gratis", customer="x")


# --- Der Lizenzserver (Vertrag: docs/roadmap/v1-3/editionen.md) ---------------------------------------

LIZENZ = "https://lizenz.example/api/lizenzen"


@pytest.fixture
def lizenzserver(settings, monkeypatch):
    """Ein Lizenzserver als Attrappe: antwortet, was `antwort` sagt, und merkt sich die Anfragen."""
    import httpx

    from core.backend.outbound import client as outbound

    settings.LICENSE_URL = LIZENZ
    zustand = {"antwort": (200, {"valid": True, "plan": "updates"}), "anfragen": []}

    def handler(request):
        zustand["anfragen"].append(request)
        status, body = zustand["antwort"]
        if status is None:
            raise httpx.ConnectError("weg")
        return httpx.Response(status, json=body)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    return zustand


def eintragen(settings, token):
    edition.write_record(settings.DATA_DIR, {"key": token})


def test_ohne_adresse_wird_nicht_gefragt(settings, herstellerschluessel):
    settings.LICENSE_URL = ""
    eintragen(settings, schluessel(herstellerschluessel))
    assert edition.check_online(settings.DATA_DIR) is None
    assert edition.edition_status(settings.DATA_DIR)["edition"] == "business"


def test_bestaetigt_bleibt_business_und_sendet_nur_das_noetige(settings, herstellerschluessel, lizenzserver):
    token = schluessel(herstellerschluessel)
    eintragen(settings, token)
    assert edition.check_online(settings.DATA_DIR)["state"] == "ok"
    anfrage = lizenzserver["anfragen"][0]
    assert str(anfrage.url) == f"{LIZENZ}/v1/check"
    body = json.loads(anfrage.content)
    assert set(body) == {"key", "server_id", "role", "version", "channel"} and body["key"] == token
    status = edition.edition_status(settings.DATA_DIR)
    assert status["edition"] == "business" and status["online"]["state"] == "ok" and status["reason"] is None


@pytest.mark.parametrize("antwort,grund", [
    ((401, {"valid": False}), "unknown"),
    ((403, {"valid": False, "reason": "revoked"}), "revoked"),
    ((403, {"valid": False, "reason": "servers_max"}), "servers_max"),
    ((403, {"valid": False, "reason": "irgendwas"}), "revoked"),
])
def test_abgelehnt_heisst_community(settings, herstellerschluessel, lizenzserver, antwort, grund):
    eintragen(settings, schluessel(herstellerschluessel))
    lizenzserver["antwort"] = antwort
    edition.check_online(settings.DATA_DIR)
    status = edition.edition_status(settings.DATA_DIR)
    assert (status["edition"], status["reason"]) == ("community", grund)


@pytest.mark.parametrize("ausfall", [(None, None), (503, {}), (429, {"reason": "throttled"})])
def test_nicht_erreichbar_ist_kulanz(settings, herstellerschluessel, lizenzserver, ausfall):
    from datetime import datetime, timezone

    eintragen(settings, schluessel(herstellerschluessel))
    jetzt = datetime.now(timezone.utc)
    edition.check_online(settings.DATA_DIR, now=jetzt - timedelta(days=10))
    lizenzserver["antwort"] = ausfall
    edition.check_online(settings.DATA_DIR, now=jetzt)
    status = edition.edition_status(settings.DATA_DIR)
    assert status["edition"] == "business" and status["online"]["state"] == "unreachable"


def test_nach_30_tagen_ohne_antwort_community(settings, herstellerschluessel, lizenzserver):
    from datetime import datetime, timezone

    eintragen(settings, schluessel(herstellerschluessel))
    jetzt = datetime.now(timezone.utc)
    edition.check_online(settings.DATA_DIR, now=jetzt - timedelta(days=31))
    lizenzserver["antwort"] = (None, None)
    edition.check_online(settings.DATA_DIR, now=jetzt - timedelta(days=1))
    status = edition.edition_status(settings.DATA_DIR)
    assert (status["edition"], status["reason"]) == ("community", "grace_over")
    # Antwortet er wieder, ist alles gut.
    lizenzserver["antwort"] = (200, {"valid": True})
    edition.check_online(settings.DATA_DIR)
    assert edition.edition_status(settings.DATA_DIR)["edition"] == "business"


def test_ein_neuer_schluessel_faengt_von_vorn_an(settings, herstellerschluessel, lizenzserver):
    eintragen(settings, schluessel(herstellerschluessel))
    lizenzserver["antwort"] = (403, {"reason": "revoked"})
    edition.check_online(settings.DATA_DIR)
    record = edition.read_record(settings.DATA_DIR)
    record["key"] = schluessel(herstellerschluessel, customer="Neu GmbH")
    edition.write_record(settings.DATA_DIR, record)
    assert edition.edition_status(settings.DATA_DIR)["edition"] == "business"


def test_der_schluessel_steht_nie_in_der_antwort(settings, herstellerschluessel, lizenzserver, client, chefin):
    token = schluessel(herstellerschluessel)
    client.force_login(chefin, backend="django.contrib.auth.backends.ModelBackend")
    frisch(client)
    eintragen(settings, token)
    response = client.post("/api/edition/check")
    assert response.status_code == 200 and token not in response.content.decode()
    assert response.json()["online"]["state"] == "ok"


def test_jetzt_pruefen_nur_fuer_administratoren(client, anna):
    client.force_login(anna, backend="django.contrib.auth.backends.ModelBackend")
    assert client.post("/api/edition/check").status_code == 403


def test_der_zeitplan_ist_angemeldet():
    from core.backend.registry import SCHEDULES

    assert "core.edition.check" in SCHEDULES


def test_server_abmelden_meldet_beim_lizenzserver_ab_und_wird_community(settings, herstellerschluessel, lizenzserver, client, chefin):
    token = schluessel(herstellerschluessel)
    edition.write_record(settings.DATA_DIR, {"key": token, "server_id": "a1b2c3d4-0000-4000-8000-000000000001"})
    client.force_login(chefin, backend="django.contrib.auth.backends.ModelBackend")
    frisch(client)
    lizenzserver["antwort"] = (200, {"released": True})
    response = client.post("/api/edition/release")
    assert response.status_code == 200 and response.json()["edition"] == "community"
    body = json.loads(lizenzserver["anfragen"][-1].content)
    assert str(lizenzserver["anfragen"][-1].url).endswith("/v1/release") and body["server_id"].startswith("a1b2")
    assert "key" not in edition.read_record(settings.DATA_DIR)


def test_server_abmelden_ohne_antwort_aendert_nichts(settings, herstellerschluessel, lizenzserver, client, chefin):
    token = schluessel(herstellerschluessel)
    edition.write_record(settings.DATA_DIR, {"key": token, "server_id": "a1b2c3d4-0000-4000-8000-000000000001"})
    client.force_login(chefin, backend="django.contrib.auth.backends.ModelBackend")
    frisch(client)
    lizenzserver["antwort"] = (None, None)
    assert client.post("/api/edition/release").status_code == 502
    assert edition.read_record(settings.DATA_DIR)["key"] == token


def test_server_abmelden_mit_schluessel_aus_der_installation(settings, herstellerschluessel, lizenzserver, client, chefin):
    settings.LICENSE_KEY = schluessel(herstellerschluessel)
    edition.write_record(settings.DATA_DIR, {"server_id": "a1b2c3d4-0000-4000-8000-000000000001"})
    client.force_login(chefin, backend="django.contrib.auth.backends.ModelBackend")
    frisch(client)
    lizenzserver["antwort"] = (200, {"released": True})
    assert client.post("/api/edition/release").json()["edition"] == "community"
    assert edition.current_key(settings.DATA_DIR) == ("", None)


def test_server_abmelden_braucht_frische_anmeldung(settings, herstellerschluessel, lizenzserver, client, chefin):
    edition.write_record(settings.DATA_DIR, {"key": schluessel(herstellerschluessel), "server_id": "x" * 36})
    client.force_login(chefin, backend="django.contrib.auth.backends.ModelBackend")
    frisch(client, alt=True)
    assert client.post("/api/edition/release").status_code in (401, 403)


# --- Hinweis bei Community: welche Version Business schon hat -------------------------------------------

def test_community_erfaehrt_die_neueste_business_version(settings, lizenzserver, monkeypatch):
    from datetime import datetime, timezone

    from core.backend.registry import activation

    monkeypatch.setattr(activation, "core_version", lambda *a, **k: "1.3.1")
    jetzt = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)
    lizenzserver["antwort"] = (200, {"version": "1.3.2-beta.1", "released": "2026-11-05T12:00:00Z", "security": True})
    latest = edition.fetch_business_latest(settings.DATA_DIR, now=jetzt)
    assert latest["version"] == "1.3.2-beta.1"
    assert str(lizenzserver["anfragen"][-1].url).endswith("/v1/channel/business/public")
    assert "Authorization" not in lizenzserver["anfragen"][-1].headers
    ahead = edition.business_ahead(settings.DATA_DIR, now=jetzt)
    assert ahead == {"version": "1.3.2-beta.1", "security": True, "business_since_days": 5, "community_in_days": 9,
                     "community_at": "2026-11-19T12:00:00+00:00"}
    assert edition.edition_status(settings.DATA_DIR)["business_ahead"]["version"] == "1.3.2-beta.1"


def test_kein_hinweis_wenn_community_schon_so_neu_ist(settings, lizenzserver, monkeypatch):
    from core.backend.registry import activation

    monkeypatch.setattr(activation, "core_version", lambda *a, **k: "1.3.2")
    lizenzserver["antwort"] = (200, {"version": "1.3.2-beta.1", "released": "2026-11-05T12:00:00Z", "security": False})
    edition.fetch_business_latest(settings.DATA_DIR)
    assert edition.business_ahead(settings.DATA_DIR) is None


@pytest.mark.parametrize("antwort", [(200, {"version": "kaputt", "released": "2026-11-05"}), (503, {}), (None, None),
                                     (200, {"version": "1.3.2", "released": "nie"})])
def test_eine_schlechte_antwort_aendert_nichts(settings, lizenzserver, antwort):
    lizenzserver["antwort"] = antwort
    assert edition.fetch_business_latest(settings.DATA_DIR) is None
    assert "business_latest" not in edition.read_record(settings.DATA_DIR)


def test_produkt_bringt_die_lizenzadresse_mit(tmp_path):
    from core.backend.registry.activation import ActivationError, _https

    assert _https({"license_url": "https://lizenz.example/api/lizenzen/"}, "license_url", "x") == "https://lizenz.example/api/lizenzen"
    with pytest.raises(ActivationError):
        _https({"license_url": "http://lizenz.example"}, "license_url", "x")



def test_anmeldeseite_erfaehrt_nur_die_edition(settings, herstellerschluessel, client, db):
    token = schluessel(herstellerschluessel, customer="Geheim GmbH")
    edition.write_record(settings.DATA_DIR, {"key": token})
    antwort = client.get("/api/auth/config")
    assert antwort.json()["edition"] == "business"
    text = antwort.content.decode()
    assert token not in text and "Geheim GmbH" not in text and token[-4:] not in text


# --- Version vom Testserver uebernehmen ---

@pytest.mark.parametrize("test_server", [
    {"version": "kaputt; rm -rf /"}, {"version": "1.3.2-rc.1"}, {"version": "1" * 60}, "1.3.2", None,
])
def test_testserver_aus_der_antwort_wird_geprueft(settings, herstellerschluessel, lizenzserver, test_server):
    eintragen(settings, schluessel(herstellerschluessel))
    lizenzserver["antwort"] = (200, {"valid": True, "plan": "updates", "test_server": test_server})
    edition.check_online(settings.DATA_DIR)
    assert edition.read_record(settings.DATA_DIR).get("test_server") is None
