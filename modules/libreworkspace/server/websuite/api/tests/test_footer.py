import json
import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite import settings_store

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)

PASSWORD = "pw-for-tests"


@override_settings(**LOCAL_AUTH)
class FooterSettingsTests(TestCase):
    def setUp(self):
        # Never touch the real store at /var/lib/libre-workspace.
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        self.path = os.path.join(directory, "websuite_settings.json")

        patcher = patch.object(settings_store, "STORE_PATH", self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _put(self, payload):
        return self.client.put("/api/v2/footer/", payload, content_type="application/json")

    def test_anonymous_is_refused(self):
        self.assertEqual(self.client.get("/api/v2/footer/").status_code, 403)

    def test_defaults_when_nothing_is_stored(self):
        self._login()
        payload = self.client.get("/api/v2/footer/").json()

        self.assertEqual(payload["support"]["label"], "Support")
        self.assertEqual(payload["links"], [])
        self.assertTrue(payload["can_edit"])

    def test_a_plain_user_may_read_but_not_write(self):
        self._login(admin=False)

        read = self.client.get("/api/v2/footer/")
        self.assertEqual(read.status_code, 200)
        self.assertFalse(read.json()["can_edit"])

        write = self._put({"support": {"contact": "Hotline"}, "links": []})
        self.assertEqual(write.status_code, 403)
        self.assertFalse(os.path.exists(self.path))

    def test_an_admin_stores_support_details_and_links(self):
        self._login()

        response = self._put(
            {
                "support": {
                    "contact": "IT-Abteilung",
                    "email": "hilfe@openmoto.de",
                    "phone": "030 123456",
                    "hours": "Mo–Fr 9–17 Uhr",
                },
                "links": [{"label": "Handbuch", "url": "handbuch.openmoto.de"}],
            }
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["support"]["contact"], "IT-Abteilung")
        # A missing scheme is filled in, as for tiles.
        self.assertEqual(body["links"][0]["url"], "https://handbuch.openmoto.de")

        # And it survives a fresh read.
        again = self.client.get("/api/v2/footer/").json()
        self.assertEqual(again["support"]["email"], "hilfe@openmoto.de")
        self.assertEqual(len(again["links"]), 1)

    def test_unset_support_fields_fall_back_to_the_defaults(self):
        self._login()
        self._put({"support": {"contact": "Nur das"}, "links": []})

        payload = self.client.get("/api/v2/footer/").json()
        self.assertEqual(payload["support"]["label"], "Support")

    def test_an_invalid_email_is_rejected(self):
        self._login()
        response = self._put({"support": {"email": "keine-adresse"}, "links": []})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation_failed")

    def test_the_footer_is_one_line_so_links_are_capped(self):
        self._login()
        links = [{"label": f"L{i}", "url": f"https://x{i}.de"} for i in range(9)]

        self.assertEqual(self._put({"support": {}, "links": links}).status_code, 400)

    def test_a_corrupt_store_falls_back_to_defaults_instead_of_erroring(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")

        self._login()
        response = self.client.get("/api/v2/footer/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["links"], [])


class StoreTests(TestCase):
    def setUp(self):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        self.path = os.path.join(directory, "s.json")
        patcher = patch.object(settings_store, "STORE_PATH", self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_set_value_merges_rather_than_replaces(self):
        settings_store.set_value("a", 1)
        settings_store.set_value("b", {"x": 2})

        self.assertEqual(settings_store.read_all(), {"a": 1, "b": {"x": 2}})

    def test_writes_are_atomic_and_leave_no_temp_files(self):
        settings_store.set_value("a", 1)
        directory = os.path.dirname(self.path)

        self.assertEqual(os.listdir(directory), ["s.json"])
        with open(self.path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), {"a": 1})
