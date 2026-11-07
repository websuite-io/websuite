from unittest.mock import patch

from django.test import TestCase

STORE = "app_dashboard.settings.get_all_values"


class BrandingTests(TestCase):
    def test_defaults_when_the_store_is_empty(self):
        """app_dashboard_settings.json does not exist on a fresh instance."""
        with patch(STORE, return_value={}):
            payload = self.client.get("/api/v2/branding/").json()

        self.assertEqual(payload["portal_title"], "WebSuite")
        self.assertEqual(payload["primary_color"], "#0077ED")
        self.assertIsNone(payload["logo_url"])
        self.assertIsNone(payload["forced_theme"])

    def test_stored_values_win(self):
        with patch(STORE, return_value={
            "portal_branding_title": "OpenMoto",
            "primary_color": "#123abc",
            "portal_branding_logo": "logo.png",
            "force_dark_mode": True,
        }):
            payload = self.client.get("/api/v2/branding/").json()

        self.assertEqual(payload["portal_title"], "OpenMoto")
        self.assertEqual(payload["primary_color"], "#123abc")
        self.assertEqual(payload["logo_url"], "/media/logo.png")
        self.assertEqual(payload["forced_theme"], "dark")

    def test_css_injection_in_a_colour_is_dropped(self):
        """base.html:104 interpolates these into an inline <style> unescaped."""
        with patch(STORE, return_value={"primary_color": "red; } body { display:none } /*"}):
            payload = self.client.get("/api/v2/branding/").json()

        self.assertEqual(payload["primary_color"], "#0077ED")
