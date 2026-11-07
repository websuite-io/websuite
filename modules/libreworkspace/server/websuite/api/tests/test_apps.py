import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import app_roots, views_apps

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

MODULES = "unix.unix_scripts.unix.get_software_modules"
CATALOG = "addon_center.utils.get_all_available_addons"


def module(app_id, name, installed=False, rebuild=False):
    return {
        "id": app_id,
        "name": name,
        "installed": installed,
        "rebuild_function_available": rebuild,
        "automaticUpdates": True,
    }


@override_settings(**LOCAL_AUTH)
class AppListTests(TestCase):
    def setUp(self):
        cache.delete(views_apps.CATALOG_CACHE_KEY)

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _apps(self, modules, catalog=None, load_catalog=True):
        query = "?load_catalog=1" if load_catalog else ""
        # _updatable looks for update_<id>.sh in the real module directory, so
        # on a machine with the modules installed "update" would appear too.
        with patch(MODULES, return_value=modules), patch(CATALOG, return_value=catalog or []), \
                patch.object(views_apps, "_updatable", return_value=False):
            return self.client.get(f"/api/v2/apps/{query}").json()

    def test_anonymous_is_refused(self):
        self.assertEqual(self.client.get("/api/v2/apps/").status_code, 403)

    def test_a_missing_app_offers_installation(self):
        self._login()
        payload = self._apps([module("nextcloud", "Nextcloud")])

        self.assertEqual(payload["apps"][0]["actions"], ["install"])
        self.assertEqual(payload["installed_count"], 0)

    def test_an_installed_app_offers_removal_and_rebuild(self):
        self._login()
        payload = self._apps([module("matrix", "Matrix", installed=True, rebuild=True)])

        self.assertEqual(payload["apps"][0]["actions"], ["uninstall", "rebuild"])
        self.assertEqual(payload["installed_count"], 1)

    def test_without_a_rebuild_script_only_removal_is_offered(self):
        self._login()
        payload = self._apps([module("mail", "Mail", installed=True, rebuild=False)])

        self.assertEqual(payload["apps"][0]["actions"], ["uninstall"])

    def test_installed_apps_come_first(self):
        self._login()
        payload = self._apps(
            [
                module("aaa", "AAA"),
                module("zzz", "ZZZ", installed=True),
            ]
        )
        self.assertEqual([a["id"] for a in payload["apps"]], ["zzz", "aaa"])

    def test_the_repository_catalogue_is_appended_as_not_installed(self):
        self._login()
        payload = self._apps(
            [module("nextcloud", "Nextcloud")],
            catalog=[{"id": "vaultwarden", "name": "Vaultwarden", "description": "Passwörter"}],
        )

        by_id = {a["id"]: a for a in payload["apps"]}
        self.assertEqual(by_id["vaultwarden"]["actions"], ["install"])
        self.assertEqual(by_id["vaultwarden"]["source"], "addon")
        # Nothing of a pure catalogue entry exists on this machine yet.
        self.assertFalse(by_id["vaultwarden"]["has_files"])

    def test_a_locally_present_addon_is_not_duplicated_by_the_catalogue(self):
        self._login()
        payload = self._apps(
            [module("vaultwarden", "Vaultwarden", installed=True)],
            catalog=[{"id": "vaultwarden", "name": "Vaultwarden"}],
        )

        self.assertEqual(len(payload["apps"]), 1)
        self.assertTrue(payload["apps"][0]["installed"])

    def test_a_broken_catalogue_does_not_take_the_list_down(self):
        """A missing wget alone is enough to make the upstream helper raise."""
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, side_effect=FileNotFoundError("wget")
        ):
            payload = self.client.get("/api/v2/apps/?load_catalog=1").json()

        self.assertEqual(len(payload["apps"]), 1)
        self.assertIn("wget", payload["catalog_error"])

    def test_the_catalogue_is_not_fetched_unless_asked_for(self):
        """Cold it takes ~18 s -- apt show per package plus a favicon download
        per homepage. The first paint must never wait for that."""
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG
        ) as catalog:
            payload = self.client.get("/api/v2/apps/").json()

        catalog.assert_not_called()
        self.assertFalse(payload["catalog_loaded"])
        self.assertEqual(len(payload["apps"]), 1)

    def test_once_cached_the_catalogue_comes_back_without_asking(self):
        self._login()
        self._apps([module("nextcloud", "Nextcloud")], catalog=[{"id": "vikunja", "name": "Vikunja"}])

        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG
        ) as catalog:
            payload = self.client.get("/api/v2/apps/").json()

        catalog.assert_not_called()
        self.assertTrue(payload["catalog_loaded"])
        self.assertEqual(len(payload["apps"]), 2)

    def test_author_and_homepage_reach_the_response(self):
        self._login()
        payload = self._apps(
            [],
            catalog=[
                {
                    "id": "bookstack",
                    "name": "Bookstack",
                    "maintainer": "Zelkin",
                    "homepage": "https://www.bookstackapp.com/",
                    "version": "0.1.0",
                }
            ],
        )
        app = payload["apps"][0]

        self.assertEqual(app["author"], "Zelkin")
        self.assertEqual(app["homepage"], "https://www.bookstackapp.com/")
        self.assertEqual(app["version"], "0.1.0")

    def test_a_plain_user_may_look_but_not_manage(self):
        self._login(admin=False)
        payload = self._apps([module("nextcloud", "Nextcloud")])

        self.assertFalse(payload["can_manage"])


@override_settings(**LOCAL_AUTH)
class ConfigReadingTests(TestCase):
    """Upstream's get_all_addon_modules() looks for <id>/<id>.conf and therefore
    misses samba_dc, whose file is named samba.conf. Reading whichever .conf is
    present avoids losing the domain controller."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        patcher = patch.object(app_roots, "MODULES_DIR", self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _write(self, app_id, filename, body):
        os.makedirs(os.path.join(self.dir, app_id), exist_ok=True)
        with open(os.path.join(self.dir, app_id, filename), "w", encoding="utf-8") as handle:
            handle.write(body)

    def test_reads_a_conf_whose_name_differs_from_the_folder(self):
        self._write(
            "samba_dc",
            "samba.conf",
            'name="Samba DC"\ndescription="Domänencontroller"\n'
            'system_module="true"\nram_mb="200"\nroot_disk_space_mb="3000"\n',
        )

        conf = views_apps._read_conf("samba_dc")

        self.assertEqual(conf["name"], "Samba DC")
        self.assertEqual(conf["ram_mb"], "200")

    def test_missing_configuration_is_not_fatal(self):
        self.assertEqual(views_apps._read_conf("gibtesnicht"), {})

    def test_metadata_reaches_the_response(self):
        self._write(
            "samba_dc",
            "samba.conf",
            'name="Samba DC"\ndescription="Domänencontroller"\n'
            'system_module="true"\nram_mb="200"\nroot_disk_space_mb="3000"\n',
        )
        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)
        cache.delete(views_apps.CATALOG_CACHE_KEY)

        with patch(MODULES, return_value=[module("samba_dc", "Samba DC")]), patch(
            CATALOG, return_value=[]
        ):
            app = self.client.get("/api/v2/apps/").json()["apps"][0]

        self.assertEqual(app["description"], "Domänencontroller")
        # A module's conf "url" is a subdomain label, never a project page.
        self.assertEqual(app["homepage"], "")
        self.assertEqual(app["ram_mb"], 200)
        self.assertEqual(app["disk_mb"], 3000)
        self.assertEqual(app["source"], "module")
        # The directory exists, so the store may offer its files -- installed or not.
        self.assertTrue(app["has_files"])

    def test_a_module_without_a_local_directory_has_no_files(self):
        """get_software_modules() lists fixed ids (xfce, desktop ...) even when
        the module directory was never shipped to this machine."""
        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)
        cache.delete(views_apps.CATALOG_CACHE_KEY)

        with patch(MODULES, return_value=[module("xfce", "XFCE")]), patch(
            CATALOG, return_value=[]
        ):
            app = self.client.get("/api/v2/apps/").json()["apps"][0]

        self.assertFalse(app["has_files"])
