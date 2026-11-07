"""Der KI-Zugang eines Kontos ueber die Erweiterung (`ai.py`) - mit einer nachgebauten statt Netz."""

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module
from core.backend.platform.models import OidcIdentity

from .ai import AiUnavailable, ai_access, ai_subject

KEY = "lwms_test"
ISSUER = "https://portal.example/openid"


@pytest.fixture(autouse=True)
def umgebung(settings, monkeypatch):
    from modules.libreworkspace.backend.connection import connection_path

    connection_path(settings.DATA_DIR).unlink(missing_ok=True)
    settings.MODULSTACK_OIDC = {**settings.MODULSTACK_OIDC, "ISSUER": ISSUER}
    monkeypatch.setattr(client_module, "BACKOFF", (0, 0))


@pytest.fixture
def antwort(monkeypatch):
    """Was die Erweiterung antwortet - `(status, json)`; die Anfragen in `.requests`."""

    class Antwort:
        status, body, requests = 200, {}, []

    a = Antwort()
    a.requests = []

    def handler(request):
        a.requests.append(request)
        return httpx.Response(a.status, json=a.body)

    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(handler))
    return a


@pytest.fixture
def anna(db):
    user = get_user_model().objects.create_user("anna")
    OidcIdentity.objects.create(user=user, issuer=ISSUER, subject="7")
    return user


def test_ohne_verbindung_nichts_gefragt(anna, monkeypatch):
    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY", raising=False)
    assert ai_access(anna) is None


def test_sub_des_eingestellten_anbieters(anna, settings):
    assert ai_subject(anna) == "7"
    settings.MODULSTACK_OIDC = {**settings.MODULSTACK_OIDC, "ISSUER": "https://anderer.example"}
    assert ai_subject(anna) == ""


def test_zugang_und_kein_zugang(anna, antwort):
    antwort.body = {"base_url": "https://ai.example/v1/", "api_key": "sk-x", "tier": "pro", "user": "anna"}
    found = ai_access(anna)
    assert (found.base_url, found.api_key, found.tier, found.user) == ("https://ai.example/v1", "sk-x", "pro", "anna")
    assert "sk-x" not in repr(found)
    request = antwort.requests[0]
    assert request.headers["Authorization"] == f"Bearer {KEY}" and request.url.params["sub"] == "7"
    antwort.body = {"base_url": "javascript:alert(1)"}
    assert ai_access(anna) is None
    antwort.status = 404
    assert ai_access(anna) is None


def test_libre_workspace_weg(anna, antwort):
    antwort.status = 500
    with pytest.raises(AiUnavailable):
        ai_access(anna)
