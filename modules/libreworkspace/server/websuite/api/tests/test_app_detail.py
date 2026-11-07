import json
import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import app_manifest, app_roots, overlay, views_apps
from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

MODULES = "unix.unix_scripts.unix.get_software_modules"
CATALOG = "addon_center.utils.get_all_available_addons"
ENV_VARS = "unix.unix_scripts.unix.get_env_sh_variables"


def module(app_id, name, installed=False, rebuild=False):
    return {
        "id": app_id,
        "name": name,
        "installed": installed,
        "rebuild_function_available": rebuild,
        "automaticUpdates": True,
    }


@override_settings(**LOCAL_AUTH)
class AppDetailTests(TestCase):
    """GET /api/v2/apps/<id>/

    The app window builds its sidebar from this response rather than from a
    hard-coded list, so what it contains decides what the user sees.
    """

    def setUp(self):
        cache.clear()
        app_manifest._cache.clear()

        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.instances = os.path.join(self.base, "root")
        self.overlays = os.path.join(self.base, "overlays")
        os.makedirs(os.path.join(self.modules, "jitsi"))
        self._write("jitsi/jitsi.conf", 'id="jitsi"\nname="Jitsi"\nurl="meet"\ndescription="Videokonferenz"\n')

        self.tasks_dir = os.path.join(self.base, "tasks")
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))

        for patcher in (
            patch.object(app_roots, "MODULES_DIR", self.modules),
            patch.object(app_roots, "INSTANCE_DIR", self.instances),
            patch.object(overlay, "OVERLAY_DIR", self.overlays),
            patch.object(task_utils, "TASKS_DIR", self.tasks_dir),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _write(self, relative, content):
        path = os.path.join(self.modules, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    def _instance(self, relative, content=""):
        path = os.path.join(self.instances, "jitsi", relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _detail(self, app_id="jitsi", modules=None, catalog=None, domain="example.de"):
        modules = modules if modules is not None else [module("jitsi", "Jitsi")]
        with patch(MODULES, return_value=modules), patch(CATALOG, return_value=catalog or []), patch(
            ENV_VARS, return_value={"DOMAIN": domain}
        ):
            return self.client.get(f"/api/v2/apps/{app_id}/")

    # -- permissions -------------------------------------------------------

    def test_anonymous_is_refused(self):
        self.assertEqual(self.client.get("/api/v2/apps/jitsi/").status_code, 403)

    def test_a_plain_user_is_refused(self):
        self._login(admin=False)
        self.assertEqual(self._detail().status_code, 403)

    def test_an_unknown_app_is_not_found(self):
        self._login()
        self.assertEqual(self._detail(app_id="gibtesnicht").status_code, 404)

    # -- roots -------------------------------------------------------------

    def test_only_the_module_root_exists_before_installation(self):
        self._login()
        payload = self._detail().json()

        self.assertEqual([root["id"] for root in payload["roots"]], ["module"])
        self.assertTrue(payload["roots"][0]["writable"])
        self.assertTrue(payload["roots"][0]["recursive"])

    def test_the_instance_root_appears_once_it_exists(self):
        self._login()
        self._instance(".env", "HTTP_PORT=1\n")

        payload = self._detail(modules=[module("jitsi", "Jitsi", installed=True)]).json()

        roots = {root["id"]: root for root in payload["roots"]}
        self.assertEqual(set(roots), {"module", "instance"})
        # /root/<id> is a symlink into the live system on several modules, so
        # free file editing there stays off until deliberately enabled.
        self.assertFalse(roots["instance"]["writable"])
        self.assertFalse(roots["instance"]["recursive"])

    # -- settings file -----------------------------------------------------

    def test_an_app_without_a_settings_file_says_so(self):
        self._login()
        self.assertIsNone(self._detail().json()["env"])

    def test_the_instance_env_is_announced(self):
        self._login()
        self._instance(".env", "HTTP_PORT=1\n")

        env = self._detail(modules=[module("jitsi", "Jitsi", installed=True)]).json()["env"]

        self.assertTrue(env["available"])
        self.assertEqual(env["source"], "instance")

    def test_a_compose_file_is_found(self):
        self._login()
        self._instance("docker-compose.yml", "services: {}\n")

        payload = self._detail(modules=[module("jitsi", "Jitsi", installed=True)]).json()

        self.assertEqual(payload["compose"], {"root": "instance", "path": "docker-compose.yml"})

    # -- domain ------------------------------------------------------------

    def test_the_subdomain_is_shown_but_not_editable(self):
        self._login()
        payload = self._detail().json()

        self.assertEqual(payload["domain"]["labels"], ["meet"])
        self.assertEqual(payload["domain"]["full"], ["meet.example.de"])
        # A change would have to touch <id>.conf, /etc/hosts, the Samba DNS
        # zone, the Caddyfile and the app itself -- that is rebuild_<id>.sh.
        self.assertFalse(payload["domain"]["editable"])

    # -- the module's own settings -----------------------------------------

    def test_a_module_without_a_manifest_has_no_pages(self):
        self._login()
        payload = self._detail().json()

        self.assertIsNone(payload["portal"])
        self.assertIsNone(payload["manifest_error"])
        self.assertFalse(payload["has_portal"])

    def test_declared_pages_are_listed(self):
        self._login()
        self._write(
            "jitsi/portal/manifest.json",
            json.dumps(
                {
                    "manifest_version": 1,
                    "pages": [{"id": "demo", "title": "Demo", "file": "pages/demo.html"}],
                }
            ),
        )

        payload = self._detail().json()

        self.assertTrue(payload["has_portal"])
        self.assertEqual(payload["portal"]["pages"], [{"id": "demo", "title": "Demo", "height": None}])

    def test_a_broken_manifest_is_reported_to_the_admin(self):
        self._login()
        self._write("jitsi/portal/manifest.json", "{kein json")

        payload = self._detail().json()

        self.assertIsNone(payload["portal"])
        self.assertIn("JSON", payload["manifest_error"])

    def test_a_declared_database_tool_is_passed_on(self):
        self._login()
        self._write(
            "jitsi/portal/manifest.json",
            json.dumps(
                {"manifest_version": 1, "db_admin": {"label": "phpMyAdmin", "url": "https://db.example.de"}}
            ),
        )

        self.assertEqual(
            self._detail().json()["db_admin"],
            {"label": "phpMyAdmin", "url": "https://db.example.de"},
        )

    # -- overlay and tasks -------------------------------------------------

    def test_edited_files_are_named(self):
        self._login()
        self._write("jitsi/setup_jitsi.sh", "alt\n")
        overlay.record("jitsi", "setup_jitsi.sh", b"neu\n", b"alt\n", "Administrator")

        payload = self._detail().json()

        self.assertEqual(payload["overlay"]["files"], ["setup_jitsi.sh"])
        # The module copy still holds the old version, so it counts as drift.
        self.assertEqual(payload["overlay"]["drift"], ["setup_jitsi.sh"])

    def test_a_running_task_is_handed_to_the_window(self):
        self._login()
        path = os.path.join(self.tasks_dir, "Running", "task_2026_09_05_120000_0001_setup_jitsi.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        payload = self._detail().json()

        self.assertEqual(payload["task"]["app_id"], "jitsi")
        self.assertTrue(payload["busy"])
