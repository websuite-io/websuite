"""Meldungen des Servers in der Sprache dessen, der fragt - und kein `tr("…")` ohne Englisch."""

import json
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export
from django.utils import translation

from core.backend import i18n
from core.backend.i18n import fill, from_header, tr
from core.backend.i18n.scan import problems
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, UserSettings

CORE = Path(__file__).resolve().parents[2]


@pytest.fixture
def konto(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


# --- Die Regel fuer den Kopf ------------------------------------------------


@pytest.mark.parametrize(
    ("header", "lang"),
    [
        ("", "de"),
        ("de", "de"),
        ("de-AT,en;q=0.5", "de"),
        ("en-US,en;q=0.9,de;q=0.1", "de"),  # nennt Deutsch - wie die Oberflaeche
        ("en-US,en;q=0.9", "en"),
        ("fr-FR", "en"),
        ("*", "de"),
    ],
)
def test_sprache_aus_dem_kopf_wie_in_der_oberflaeche(header, lang):
    assert from_header(header) == lang


# --- tr ----------------------------------------------------------------------


def test_tr_uebersetzt_und_setzt_ein():
    with translation.override("en"):
        assert tr("Das Modul {name} gibt es nicht.", name="'crm'") == "There is no module 'crm'."
    with translation.override("de"):
        assert tr("Das Modul {name} gibt es nicht.", name="'crm'") == "Das Modul 'crm' gibt es nicht."


def test_ohne_eintrag_bleibt_der_deutsche_satz():
    with translation.override("en"):
        assert tr("Ein Satz, den keiner kennt: {x}.", x=1) == "Ein Satz, den keiner kennt: 1."


def test_platzhalter_nur_mit_namen():
    """Kein `format()`: ein Wert aus Daten darf nichts auswerten."""
    assert fill("{a} und {a.__class__} und {b}", {"a": "{0}"}) == "{0} und {a.__class__} und {b}"


# --- Je Anfrage --------------------------------------------------------------


def test_die_seite_bekommt_die_sprache_aus_dem_kopf(client, konto):
    assert client.login(username="anna", password="geheim123")
    deutsch = client.get("/api/bugreports", HTTP_ACCEPT_LANGUAGE="de")
    englisch = client.get("/api/bugreports", HTTP_ACCEPT_LANGUAGE="en")
    assert deutsch.status_code == englisch.status_code == 403
    assert deutsch.json()["detail"] == "Fehlermeldungen sehen nur Administratoren."
    assert englisch.json()["detail"] == "Only administrators can see bug reports."
    assert englisch["Content-Language"] == "en"


def test_djangos_eigene_meldungen_folgen(client, konto):
    """Die Passwortregeln kommen von Django - auch sie in der Sprache der Anfrage."""
    assert client.login(username="anna", password="geheim123")

    def change(lang):
        return client.post(
            "/api/auth/password",
            data=json.dumps({"current_password": "geheim123", "new_password": "kurz"}),
            content_type="application/json",
            HTTP_ACCEPT_LANGUAGE=lang,
        ).json()["detail"]

    assert "kurz" in change("de").lower() or "zeichen" in change("de").lower()
    assert "short" in change("en").lower()


def test_ein_schluessel_spricht_die_sprache_seines_kontos(client, konto):
    """Ein Programm schickt seine eigene Sprache - es zaehlt die, die das Konto gewaehlt hat."""
    UserSettings.objects.create(user=konto, language="en")
    grant_export("anna")  # Schluessel gelten nur mit dem Recht „Daten exportieren“
    secret = new_secret()
    ApiKey.objects.create(user=konto, name="skript", prefix=secret[:10], key_hash=digest(secret))
    response = client.get("/api/bugreports", HTTP_AUTHORIZATION=f"Bearer {secret}", HTTP_ACCEPT_LANGUAGE="de")
    assert response.status_code == 403
    assert response.json()["detail"] == "Only administrators can see bug reports."


def test_nach_der_anfrage_gilt_wieder_die_vorgabe(client, konto):
    assert client.login(username="anna", password="geheim123")
    client.get("/api/bugreports", HTTP_ACCEPT_LANGUAGE="en")
    assert i18n.current() == "de"


# --- Vollstaendig ------------------------------------------------------------


def test_jeder_satz_des_core_hat_englisch():
    """Jeder `tr("…")` in `core/` hat einen Eintrag, mit denselben Platzhaltern."""
    assert problems(CORE) == []


def test_kein_eintrag_ist_leer():
    assert [k for k, v in i18n.catalogs()["en"].items() if not v.strip()] == []
