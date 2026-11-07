"""Das Symbol einer App: aus media/ oder static/lac/icons/, nur Bilder."""

import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api.views_app_icon import find_icon


class IconTests(TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        root = Path(self.dir.name)
        self.media = root / "media"
        self.static = root / "static"
        (self.static / "lac" / "icons").mkdir(parents=True)
        self.media.mkdir()
        (self.media / "affine.ico").write_bytes(b"ICO")
        (self.static / "lac" / "icons" / "jitsi.webp").write_bytes(b"WEBP")
        (self.static / "lac" / "icons" / "element.webp").write_bytes(b"ELEMENT")
        self.override = override_settings(MEDIA_ROOT=str(self.media), STATIC_ROOT=str(self.static))
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.dir.cleanup()

    def test_addon_aus_media(self):
        self.assertEqual(find_icon("affine").name, "affine.ico")

    def test_modul_aus_static(self):
        self.assertEqual(find_icon("jitsi").name, "jitsi.webp")

    def test_anderer_name(self):
        self.assertEqual(find_icon("matrix").name, "element.webp")

    def test_keins(self):
        self.assertIsNone(find_icon("gibtsnicht"))

    def test_kein_pfad_aus_der_kennung(self):
        self.assertIsNone(find_icon("../../etc/passwd"))
        self.assertIsNone(find_icon("Affine"))

    def test_ausgeliefert_nur_angemeldet(self):
        self.assertIn(self.client.get("/api/v2/apps/affine/icon/").status_code, (401, 403))
        get_user_model().objects.create_superuser("a", password="geheim123")
        self.client.login(username="a", password="geheim123")
        response = self.client.get("/api/v2/apps/affine/icon/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"ICO")
        self.assertEqual(self.client.get("/api/v2/apps/gibtsnicht/icon/").status_code, 404)
