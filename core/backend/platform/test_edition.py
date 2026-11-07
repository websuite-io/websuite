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
