"""Bremse gegen Passwort-Raten: je Konto und Adresse, je Adresse, ueberall wo Django prueft."""

import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.accounts import throttle
from core.backend.platform.models import LoginThrottle

PASSWORD = "Richtig-2026-x"


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True, is_superuser=True)


def login(client, password, ip="203.0.113.5", username="chef"):
    return client.post("/api/auth/login", data=json.dumps({"username": username, "password": password}),
                       content_type="application/json", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR=ip)


def test_sperre_nach_fuenf_fehlversuchen(client, chef):
    for _ in range(throttle.USER_LIMIT):
        assert login(client, "falsch").status_code == 401
    gesperrt = login(client, PASSWORD)
    assert gesperrt.status_code == 429 and "15 Minuten" in gesperrt.json()["detail"]
    # Von einer anderen Adresse kommt der echte Admin weiter hinein - kein Aussperren von aussen.
    assert login(client, PASSWORD, ip="198.51.100.7").status_code == 200


def test_erfolg_setzt_zurueck(client, chef):
    for _ in range(throttle.USER_LIMIT - 1):
        login(client, "falsch")
    assert login(client, PASSWORD).status_code == 200
    client.logout()
    for _ in range(throttle.USER_LIMIT - 1):
        login(client, "falsch")
    assert login(client, PASSWORD).status_code == 200


def test_sperre_laeuft_ab(client, chef):
    for _ in range(throttle.USER_LIMIT):
        login(client, "falsch")
    LoginThrottle.objects.update(blocked_until=timezone.now() - timedelta(seconds=1))
    assert login(client, PASSWORD).status_code == 200


def test_adresse_ueber_viele_konten(client, db):
    for index in range(throttle.IP_LIMIT):
        login(client, "falsch", username=f"gibt-es-nicht-{index}")
    assert login(client, "egal", username="noch-einer").status_code == 429


def test_admin_anmeldung_ebenso(client, chef):
    for _ in range(throttle.USER_LIMIT):
        client.post("/admin/login/", {"username": "chef", "password": "falsch"},
                    REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.9")
    response = client.post("/admin/login/?next=/admin/", {"username": "chef", "password": PASSWORD},
                           REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert response.status_code == 200 and "_auth_user_id" not in client.session  # nicht angemeldet


def test_adresse_vom_browser_nicht_vertraut(rf):
    request = rf.get("/", REMOTE_ADDR="203.0.113.5", HTTP_X_FORWARDED_FOR="10.0.0.1")
    assert throttle.client_ip(request) == "203.0.113.5"  # ohne Proxy davor zaehlt die echte Adresse
    request = rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.5")
    assert throttle.client_ip(request) == "203.0.113.5"  # der letzte Eintrag ist der von Caddy


def test_caddy_im_betrieb_gibt_eine_adresse_weiter():
    """Steht ein Proxy vor Caddy (und Caddy glaubt ihm), zaehlt die Adresse des Browsers, nicht die des Proxys."""
    from pathlib import Path

    snippet = (Path(throttle.__file__).resolve().parents[2] / "deploy" / "linux" / "Caddyfile.snippet").read_text()
    proxy = snippet.split("reverse_proxy 127.0.0.1:@@API_PORT@@ {", 1)[1].split("handle_response", 1)[0]
    assert "header_up X-Forwarded-For {client_ip}" in proxy


def test_bremse_fuer_haeufige_vorgaenge_zaehlt_ueber_die_zeit(db):
    """`too_often`: mehr als `limit` im Fenster - unabhaengig von anderen Zeilen, erst das Fenster setzt zurueck."""
    fenster = timedelta(minutes=10)
    assert [throttle.too_often("probe:1", 3, fenster) for _ in range(4)] == [False, False, False, True]
    assert not throttle.too_often("probe:2", 3, fenster)  # je Schluessel
    LoginThrottle.objects.filter(key="rate:probe:1").update(window_start=timezone.now() - fenster - timedelta(seconds=1))
    assert not throttle.too_often("probe:1", 3, fenster)


def test_ipv6_zaehlt_je_64er_netz(client, chef):
    """Wechselt jemand innerhalb seines /64 die Adresse, zaehlt die Bremse trotzdem weiter."""
    for i in range(throttle.USER_LIMIT):
        assert login(client, "falsch", ip=f"2001:db8:1:2::{i + 1:x}").status_code == 401
    assert login(client, PASSWORD, ip="2001:db8:1:2:ffff::9").status_code == 429
    # Ein anderes /64 ist ein anderer Anschluss.
    assert login(client, PASSWORD, ip="2001:db8:1:3::1").status_code == 200


def test_ip_schluessel():
    from django.test import RequestFactory

    def key(ip):
        return throttle.ip_key(RequestFactory().get("/", REMOTE_ADDR=ip))

    assert key("203.0.113.5") == "203.0.113.5"
    assert key("2001:db8:1:2:aaaa::1") == key("2001:db8:1:2::ffff") == "2001:db8:1:2::/64"
    assert key("::ffff:203.0.113.5") == "203.0.113.5"
