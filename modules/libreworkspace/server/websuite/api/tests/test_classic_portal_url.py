"""The old portal's address comes from Caddy, not from a hard-coded dev URL (v0.6)."""

from unittest.mock import patch

from django.test import TestCase

ENTRIES = "caddy_configuration.utils.get_all_caddy_entries"


def entry(first_domain):
    return {"name": "Libre Workspace Portal Entry", "first_domain": first_domain}


class ClassicPortalUrlTests(TestCase):
    def url(self, entries):
        with patch(ENTRIES, return_value=entries):
            return self.client.get("/api/v2/auth/session/").json()["classic_portal_url"]

    def test_domain_becomes_https_url(self):
        self.assertEqual(self.url([entry("portal.int.de")]), "https://portal.int.de")

    def test_lite_entry_keeps_its_scheme_and_port(self):
        self.assertEqual(self.url([entry("https://192.168.1.20:23816")]), "https://192.168.1.20:23816")

    def test_unconfigured_server_has_no_url(self):
        self.assertIsNone(self.url([entry(":443")]))
        self.assertIsNone(self.url([]))
