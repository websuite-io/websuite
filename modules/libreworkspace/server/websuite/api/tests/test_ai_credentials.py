"""Der Zugang zum KI-Gateway fuer ein Konto (``views_ai``) - ohne echtes Gateway.

Die meisten Faelle brauchen die Einstellungen des Dienstes (Anmeldung nur mit dem Schluessel
fuer modulstack.app):

    python -m django test websuite.api.tests.test_ai_credentials --settings=websuite.settings_service

Unter ``websuite.settings`` laeuft nur ``PortalSessionTests``: dort darf auch ein Administrator
des Portals mit Sitzung den Schluessel des Gateways nicht holen.
"""

import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings

from websuite.api import views_ai

KEY = "ms-geheimer-schluessel"
URL = "/api/v2/ai/credentials/"
SERVICE = settings.ROOT_URLCONF == "websuite.urls_service"
HAS_AI_SERVICE = importlib.util.find_spec("services.ai_service") is not None


def creds(username, tier="standard", url="https://ai.example.org"):
    return {"gateway_url": url, "master_key": "sk-master", "user_identifier": username, "tier": tier}


class _KeyFile:
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        key_file = Path(self.dir.name) / "extension.key"
        key_file.write_text(hashlib.sha256(KEY.encode()).hexdigest() + "\n")
        self.override = override_settings(MODULSTACK_KEY_FILE=str(key_file))
        self.override.enable()
        self.anna = get_user_model().objects.create_user(username="anna", password="pw-for-tests")

    def tearDown(self):
        self.override.disable()
        self.dir.cleanup()

    def get(self, sub=None, key=KEY, **extra):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {key}"} if key else {}
        query = {"sub": sub} if sub is not None else {}
        return self.client.get(URL, query, **headers, **extra)


@unittest.skipUnless(SERVICE, "nur mit websuite.settings_service")
class ServiceTests(_KeyFile, TestCase):
    def test_ohne_schluessel_kein_zugang(self):
        self.assertIn(self.get(str(self.anna.pk), key=None).status_code, (401, 403))

    def test_falscher_schluessel(self):
        self.assertEqual(self.get(str(self.anna.pk), key="falsch").status_code, 401)

    def test_api_schluessel_von_libre_workspace_gilt_nicht(self):
        response = self.client.get(URL, {"sub": str(self.anna.pk)}, HTTP_API_KEY="lw-schluessel")
        self.assertIn(response.status_code, (401, 403))

    def test_zugang_fuer_das_konto(self):
        with patch.object(views_ai, "_credentials", side_effect=lambda name: creds(name)) as found:
            response = self.get(str(self.anna.pk))
        self.assertEqual(response.status_code, 200, response.content)
        found.assert_called_once_with("anna")
        self.assertEqual(response.json(), {
            "base_url": "https://ai.example.org/v1", "api_key": "sk-master", "tier": "standard", "user": "anna",
        })
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_v1_kommt_nicht_doppelt(self):
        with patch.object(views_ai, "_credentials", return_value=creds("anna", url="https://ai.example.org/v1/")):
            self.assertEqual(self.get(str(self.anna.pk)).json()["base_url"], "https://ai.example.org/v1")

    def test_ohne_zugang_404(self):
        with patch.object(views_ai, "_credentials", return_value=None):
            response = self.get(str(self.anna.pk))
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("sk-", response.content.decode())

    def test_unbekanntes_oder_gesperrtes_konto_404(self):
        self.anna.is_active = False
        self.anna.save()
        with patch.object(views_ai, "_credentials", side_effect=lambda name: creds(name)) as found:
            for sub in (str(self.anna.pk), "999999", "", "anna", "1 OR 1=1", "9" * 100):
                self.assertEqual(self.get(sub).status_code, 404, sub)
            self.assertEqual(self.get().status_code, 404)
        found.assert_not_called()

    @unittest.skipUnless(HAS_AI_SERVICE, "Libre Workspace ohne KI-Gateway")
    def test_stufe_none_und_gateway_aus_404(self):
        for error in (PermissionDenied("none"), ValueError("aus")):
            with patch("services.ai_service.get_user_ai_credentials", side_effect=error):
                self.assertEqual(self.get(str(self.anna.pk)).status_code, 404, error)

    @unittest.skipUnless(HAS_AI_SERVICE, "Libre Workspace ohne KI-Gateway")
    def test_mit_der_stufe_aus_libre_workspace(self):
        from services import ai_service

        with patch.object(ai_service, "get_ai_gateway_config", return_value=("https://ai.example.org", "sk-master")):
            ai_service.set_user_ai_tier("anna", "none")
            self.assertEqual(self.get(str(self.anna.pk)).status_code, 404)
            ai_service.set_user_ai_tier("anna", "pro")
            response = self.get(str(self.anna.pk))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["tier"], "pro")
        with patch.object(ai_service, "get_ai_gateway_config", return_value=("", "")):
            self.assertEqual(self.get(str(self.anna.pk)).status_code, 404)


@unittest.skipIf(SERVICE, "nur mit websuite.settings")
@override_settings(AUTH_LDAP_ENABLED=False, AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"])
class PortalSessionTests(_KeyFile, TestCase):
    def test_sitzung_eines_administrators_reicht_nicht(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")
        with patch.object(views_ai, "_credentials", side_effect=lambda name: creds(name)) as found:
            response = self.get(str(self.anna.pk), key=None)
        self.assertEqual(response.status_code, 403)
        found.assert_not_called()

    def test_ohne_anmeldung_nichts(self):
        self.assertIn(self.get(str(self.anna.pk), key=None).status_code, (401, 403))
