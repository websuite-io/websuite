"""Update, full add-on removal, the action lock and failed installs (roadmap v0.6).

Independent of the machine: module directories and .conf files are faked, and
upstream's add_task writes into a temporary queue.
"""

import glob
import json
import os
import shutil
import tempfile
import threading
import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from unix.unix_scripts import utils as unix_utils
from websuite.api import app_roots
from websuite.api import tasks as task_utils
from websuite.api import views_apps

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

MODULES = "unix.unix_scripts.unix.get_software_modules"
CATALOG = "addon_center.utils.get_all_available_addons"
REMOVE = "unix.unix_scripts.unix.remove_module"
TRIGGER = "unix.unix_scripts.unix.trigger_cron_service"
SET_VALUE = "unix.unix_scripts.unix.set_value"
ENV_VARS = "unix.unix_scripts.unix.get_env_sh_variables"


def module(app_id, installed=True):
    return {"id": app_id, "name": app_id.title(), "installed": installed,
            "rebuild_function_available": False, "automaticUpdates": True}


@override_settings(**LOCAL_AUTH)
class LifecycleTests(TestCase):
    def setUp(self):
        cache.delete(views_apps.CATALOG_CACHE_KEY)
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.tasks = os.path.join(self.base, "tasks")
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks, folder))
        self.modules = os.path.join(self.base, "modules")
        os.makedirs(self.modules)

        for target, name, value in [
            (task_utils, "TASKS_DIR", self.tasks),
            (unix_utils, "TASKS_DIR", self.tasks),
            (unix_utils, "ENV_FILE", os.path.join(self.base, "none.env")),
            (app_roots, "MODULES_DIR", self.modules),
        ]:
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in [(ENV_VARS, {"DOMAIN": "int.de"}), (TRIGGER, None)]:
            patcher = patch(name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

        User = get_user_model()
        User.objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)

    def make_module(self, app_id, system=False, update=True):
        folder = os.path.join(self.modules, app_id)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, f"{app_id}.conf"), "w") as handle:
            handle.write(f'id="{app_id}"\n' + ('system_module="true"\n' if system else ""))
        if update:
            with open(os.path.join(folder, f"update_{app_id}.sh"), "w") as handle:
                handle.write("echo update\n")

    def post(self, app_id, action):
        return self.client.post(f"/api/v2/apps/{app_id}/action/", json.dumps({"action": action}),
                                content_type="application/json")

    def queued(self):
        return sorted(glob.glob(os.path.join(self.tasks, "Queued", "*.sh")))

    def apps(self, *modules):
        with patch(MODULES, return_value=list(modules)), patch(CATALOG, return_value=[]):
            return {a["id"]: a for a in self.client.get("/api/v2/apps/").json()["apps"]}

    # -- update ------------------------------------------------------------

    def test_update_is_offered_when_the_module_has_an_update_script(self):
        self.make_module("vaultwarden")
        self.make_module("samba_dc", system=True)
        self.make_module("noscript", update=False)

        apps = self.apps(module("vaultwarden"), module("samba_dc"), module("noscript"))

        self.assertIn("update", apps["vaultwarden"]["actions"])
        self.assertNotIn("update", apps["samba_dc"]["actions"], "would update the whole system")
        self.assertNotIn("update", apps["noscript"]["actions"])

    def test_update_queues_package_upgrade_and_update_script(self):
        self.make_module("vaultwarden")
        with patch(MODULES, return_value=[module("vaultwarden")]), patch(CATALOG, return_value=[]):
            response = self.post("vaultwarden", "update")

        self.assertEqual(response.status_code, 202, response.content)
        self.assertEqual(response.json()["task"]["app_id"], "vaultwarden")
        [task] = self.queued()
        self.assertIn("update_vaultwarden", os.path.basename(task))
        content = open(task).read()
        self.assertIn("apt-get install -y --only-upgrade libre-workspace-module-vaultwarden", content)
        self.assertIn("update_vaultwarden.sh", content)
        self.assertIn("on_module_vaultwarden_installed_or_updated.sh", content)

    def test_a_queued_update_marks_the_app_busy(self):
        self.make_module("vaultwarden")
        open(os.path.join(self.tasks, "Queued", "task_2026_10_11_120000_0001_tmpx_update_vaultwarden.sh"), "w").close()

        self.assertTrue(self.apps(module("vaultwarden"))["vaultwarden"]["busy"])

    # -- uninstall ---------------------------------------------------------

    def test_uninstalling_an_addon_also_removes_its_package(self):
        self.make_module("vaultwarden")

        def remove(app_id):
            open(os.path.join(self.tasks, "Queued", f"task_2026_10_11_120000_0001_tmpx_remove_{app_id}.sh"), "w").close()

        with patch(MODULES, return_value=[module("vaultwarden")]), patch(CATALOG, return_value=[]), \
                patch(REMOVE, side_effect=remove):
            response = self.post("vaultwarden", "uninstall")

        self.assertEqual(response.status_code, 202, response.content)
        names = [os.path.basename(p) for p in self.queued()]
        self.assertEqual(len(names), 2)
        self.assertIn("remove_vaultwarden", names[0])
        self.assertIn("uninstall_addon_vaultwarden", names[1])
        self.assertIn("apt-get remove -y libre-workspace-module-vaultwarden", open(self.queued()[1]).read())

    def test_a_system_module_gets_no_apt_step(self):
        self.make_module("nextcloud", system=True)
        with patch(MODULES, return_value=[module("nextcloud")]), patch(CATALOG, return_value=[]), \
                patch(REMOVE, return_value=None):
            self.post("nextcloud", "uninstall")

        self.assertEqual(self.queued(), [])

    # -- lock --------------------------------------------------------------

    def test_actions_wait_for_the_lock(self):
        self.make_module("vaultwarden")
        held = threading.Event()

        def hold():
            with task_utils.action_lock():
                held.set()
                time.sleep(0.5)

        thread = threading.Thread(target=hold)
        thread.start()
        held.wait()
        started = time.monotonic()
        with patch(MODULES, return_value=[module("vaultwarden")]), patch(CATALOG, return_value=[]):
            response = self.post("vaultwarden", "update")
        thread.join()

        self.assertEqual(response.status_code, 202)
        self.assertGreaterEqual(time.monotonic() - started, 0.3)

    def test_second_action_after_the_first_is_refused(self):
        self.make_module("vaultwarden")
        with patch(MODULES, return_value=[module("vaultwarden")]), patch(CATALOG, return_value=[]):
            first = self.post("vaultwarden", "update")
            second = self.post("vaultwarden", "update")

        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.json()["error"]["code"], "action_running")
        self.assertEqual(len(self.queued()), 1)

    # -- failed install ----------------------------------------------------

    def test_last_failed_task_is_reported(self):
        self.make_module("vaultwarden")
        with open(os.path.join(self.tasks, "Completed", "task_2026_10_11_120000_0001_tmpx_setup_vaultwarden.sh"), "w") as handle:
            handle.write("1\n2026-10-11 12:00:00\n0.5\n2026-10-11 12:00:30\nboom\n")

        app = self.apps(module("vaultwarden"))["vaultwarden"]

        self.assertEqual(app["last_task"]["exit_code"], 1)
        self.assertFalse(app["last_task"]["success"])

    # -- automatic updates ---------------------------------------------------

    def test_automatic_updates_switch(self):
        self.make_module("vaultwarden")
        with patch(MODULES, return_value=[module("vaultwarden")]), patch(CATALOG, return_value=[]), \
                patch(SET_VALUE) as set_value:
            response = self.client.post("/api/v2/apps/vaultwarden/auto-updates/", {"enabled": False},
                                        content_type="application/json")
            bad = self.client.post("/api/v2/apps/vaultwarden/auto-updates/", {"enabled": "ja"},
                                   content_type="application/json")

        self.assertEqual(response.status_code, 200)
        set_value.assert_called_once_with("VAULTWARDEN_AUTOMATIC_UPDATES", "False")
        self.assertEqual(bad.status_code, 400)
