"""Der eigene Dienst fuer modulstack.app: nur mit Schluessel, nur die freigegebenen Routen.

Laeuft nur mit den Einstellungen des Dienstes - DRF uebernimmt die
Anmeldeklassen beim Import der Views, ``override_settings`` kaeme zu spaet:

    python -m django test websuite.api.tests.test_service --settings=websuite.settings_service
"""

import hashlib
import tempfile
import unittest
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings

KEY = "ms-geheimer-schluessel"


@unittest.skipUnless(
    settings.ROOT_URLCONF == "websuite.urls_service", "nur mit websuite.settings_service"
)
class ServiceTests(TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.key_file = str(Path(self.dir.name) / "extension.key")
        Path(self.key_file).write_text(hashlib.sha256(KEY.encode()).hexdigest() + "\n")
        self.override = override_settings(MODULSTACK_KEY_FILE=self.key_file)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.dir.cleanup()

    def get(self, path, key=KEY):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {key}"} if key else {}
        return self.client.get(path, **headers)

    def test_ohne_schluessel_kein_zugang(self):
        self.assertIn(self.get("/api/v2/status/", key=None).status_code, (401, 403))

    def test_falscher_schluessel(self):
        self.assertEqual(self.get("/api/v2/status/", key="falsch").status_code, 401)

    def test_ohne_schluesseldatei_kein_zugang(self):
        Path(self.key_file).unlink()
        self.assertEqual(self.get("/api/v2/status/").status_code, 401)

    def test_mit_schluessel_als_administrator(self):
        response = self.get("/api/v2/tasks/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("tasks", response.json())

    def test_api_schluessel_von_libre_workspace_gelten_nicht(self):
        response = self.client.get("/api/v2/status/", HTTP_API_KEY="irgendein-lw-schluessel")
        self.assertIn(response.status_code, (401, 403))

    def test_anmeldung_einrichtung_und_marke_fehlen(self):
        for path in ("/api/v2/auth/session/", "/api/v2/auth/login/", "/api/v2/setup/state/", "/api/v2/branding/"):
            self.assertEqual(self.get(path).status_code, 404, path)

    def test_portal_ist_nicht_eingehaengt(self):
        for path in ("/", "/idm/login", "/openid/.well-known/openid-configuration", "/admin/"):
            self.assertEqual(self.get(path).status_code, 404, path)
