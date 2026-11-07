"""
Demo-Konten auf einer Demo-Instanz (Core 1.3.7): lesen ja, schreiben nur in Daten - nie an die
Plattform. Ohne `MODULSTACK_DEMO` und fuer den Betreiber (Superuser) aendert sich nichts.
"""

import json
import re
import time

import pytest
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory

from core.backend.accounts.reauth import SESSION_KEY, require_recent_login
from core.backend.platform import demo
from core.backend.platform.access import digest, find_key, new_secret
from core.backend.platform.demo_gate import allowed_for_demo
from core.backend.platform.models import ApiKey, DemoAccount
from core.backend.platform.test_security_contract import FRESH, _routes

PASSWORD = "Demo-Passwort-2026"
ZERO = "00000000-0000-0000-0000-000000000000"

#: Die heiklen Wege, die ein Demo-Konto nie erreicht - zusaetzlich zu `FRESH` des Sicherheitsvertrags.
HEIKEL = [
    ("post", "/api/modules/install", {}),
    ("post", "/api/modules/update", {}),
    ("post", "/api/modules/crm/uninstall", {"confirm": "crm"}),
    ("post", "/api/modules/crm/enable", {"enabled": False}),
    ("put", "/api/updates", {"channel": "beta"}),
    ("post", "/api/api-keys", {"name": "x"}),
    ("delete", f"/api/keys/{ZERO}", {}),
    ("post", "/api/connections", {"kind": "x", "label": "x"}),
    ("post", "/api/webhooks", {"url": "https://x.example", "events": []}),
    ("post", "/api/apps/links", {"label": "x", "url": "https://x.example"}),
    ("post", "/api/groups", {"name": "x"}),
    ("post", "/api/companies/admin", {"name": "X", "short": "XX"}),
    ("post", "/api/brand/logo", {}),
    ("post", "/api/custom-fields", {}),
    ("post", "/api/custom-tables", {}),
    ("put", "/api/i18n/overrides", {}),
    ("post", "/api/account/import", {}),
    ("post", "/api/auth/password", {"current_password": PASSWORD, "new_password": "Neu-Passwort-2026-x"}),
    ("post", "/api/auth/reauth", {"password": PASSWORD}),
    ("post", "/api/license/accept", {}),
]


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def anmelden(client, user):
    """Mit frischer Sitzung - die Sperre haengt nicht an der Frische."""
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    session = client.session
    session[SESSION_KEY] = time.time()
    session.save()


def call(client, method, path, body):
    return getattr(client, method)(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def demo_admin(db, settings):
    settings.DEMO = True
    user = get_user_model().objects.create_user("probe-admin", password=PASSWORD, is_staff=True)
    assert DemoAccount.objects.filter(user=user).exists()  # auf einer Demo: jedes neue Konto
    return user


def test_jeder_heikle_weg_endet_mit_403(client, demo_admin):
    anmelden(client, demo_admin)
    for method, path, body in [*FRESH, *HEIKEL]:
        response = call(client, method, path, body)
        assert response.status_code == 403, (method, path, response.status_code)
        assert response.json().get("code") != "reauth_required", (method, path)


def test_alles_ausser_daten_ist_zu(client, demo_admin):
    """Jeder schreibende Weg des Core und der Module, den die Tuer nicht erlaubt, antwortet 403."""
    anmelden(client, demo_admin)
    for method, route in sorted(set(_routes())):
        if method == "GET" or allowed_for_demo(route, method):
            continue
        url = re.sub(r"\{[^}]+\}", ZERO, route)
        response = getattr(client, method.lower())(url, data="{}", content_type="application/json")
        assert response.status_code == 403 and response.json().get("demo") is True, (method, route)


def test_router_mit_sitzung_unter_einem_modul_bleibt_zu():
    """Zaehlt der Router, dem die Adresse gehoert - nicht irgendeiner darueber (`/crm` vor `/crm/nextcloud`)."""
    from core.backend.registry import ROUTERS, RegisteredRouter

    added = [RegisteredRouter("/beispiel", None, "beispiel"),
             RegisteredRouter("/beispiel/einrichtung", None, "beispiel.x", session_only=True)]
    ROUTERS.extend(added)
    try:
        assert allowed_for_demo("/api/beispiel/daten", "POST") is True
        assert allowed_for_demo("/api/beispiel/einrichtung", "PUT") is False
        assert allowed_for_demo("/api/beispiel/einrichtung/x", "POST") is False
    finally:
        for entry in added:
            ROUTERS.remove(entry)


def test_ausserhalb_der_api_nichts_schreiben_und_kein_admin(client, demo_admin):
    anmelden(client, demo_admin)
    assert client.get("/admin/").status_code == 403
    assert client.post("/mcp", data="{}", content_type="application/json").status_code == 403
    assert client.post("/oauth/authorize", data={}).status_code == 403


def test_lesen_und_eigene_arbeit_gehen(client, demo_admin):
    anmelden(client, demo_admin)
    assert client.get("/api/modules").status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert call(client, "post", "/api/settings", {"accent": "gruen"}).status_code == 200
    assert call(client, "post", "/api/auth/logout", {}).status_code == 200


def test_heikles_im_modul_bricht_ab(rf, demo_admin):
    """`require_recent_login` - die Liste der heiklen Wege auch in Modulen - laesst kein Demo-Konto durch."""
    request = rf.post("/api/irgendein-modul/install")
    request.user = demo_admin
    request.session = {SESSION_KEY: time.time()}
    with pytest.raises(demo.DemoLocked):
        require_recent_login(request)


def test_anmelden_macht_nicht_frisch(demo_admin):
    client = Client()
    client.get("/api/auth/config")
    response = client.post("/api/auth/login", data=json.dumps({"username": "probe-admin", "password": PASSWORD}),
                           content_type="application/json", HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
    assert response.status_code == 200
    assert SESSION_KEY not in client.session


def test_schluessel_eines_demo_kontos_gilt_nicht(demo_admin, settings):
    secret = new_secret()
    ApiKey.objects.create(user=demo_admin, name="alt", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    assert find_key(secret) is None
    settings.DEMO = False
    from core.backend.platform.exports import can_export

    assert (find_key(secret) is not None) == can_export(demo_admin)


def test_passwort_nicht_aendern(client, demo_admin):
    anmelden(client, demo_admin)
    response = call(client, "post", "/api/auth/password",
                    {"current_password": PASSWORD, "new_password": "Neu-Passwort-2026-x"})
    assert response.status_code == 403
    demo_admin.refresh_from_db()
    assert demo_admin.check_password(PASSWORD)


def test_ohne_demo_unveraendert(client, db, settings):
    settings.DEMO = False
    user = get_user_model().objects.create_user("markiert", password=PASSWORD, is_staff=True)
    assert not DemoAccount.objects.filter(user=user).exists()  # ohne Demo markiert niemand
    demo.mark_accounts([user])
    user = get_user_model().objects.get(pk=user.pk)
    assert not demo.demo_locked(user)
    anmelden(client, user)
    assert allowed_for_demo("/api/modules/install", "POST") is False  # gilt nur auf einer Demo
    assert call(client, "post", "/api/api-keys", {"name": "x"}).status_code == 200
    assert call(client, "post", "/api/groups", {"name": "Vertrieb"}).status_code in (200, 201)


def test_betreiber_auf_der_demo_darf(client, db, settings):
    settings.DEMO = True
    chef = get_user_model().objects.create_superuser("betreiber", "b@example.com", PASSWORD)
    assert not DemoAccount.objects.filter(user=chef).exists()
    anmelden(client, chef)
    assert call(client, "post", "/api/api-keys", {"name": "x"}).status_code == 200
    assert call(client, "post", "/api/groups", {"name": "Vertrieb"}).status_code in (200, 201)
    # Ein Konto, das er anlegt, ist auf der Demo ein Demo-Konto.
    neu = get_user_model().objects.create_user("gast")
    assert demo.demo_locked(neu)


@pytest.fixture
def rf():
    return RequestFactory()
