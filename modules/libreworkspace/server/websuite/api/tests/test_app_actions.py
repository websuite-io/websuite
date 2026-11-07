import json
import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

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
SETUP = "unix.unix_scripts.unix.setup_module"
REMOVE = "unix.unix_scripts.unix.remove_module"
REBUILD = "unix.unix_scripts.unix.rebuild_module"
TRIGGER = "unix.unix_scripts.unix.trigger_cron_service"
ADDON_INSTALL = "addon_center.utils.install_addon"


def module(app_id, name, installed=False, rebuild=False):
    return {
        "id": app_id,
        "name": name,
        "installed": installed,
        "rebuild_function_available": rebuild,
        "automaticUpdates": True,
    }


@override_settings(**LOCAL_AUTH)
class AppActionTests(TestCase):
    """POST /api/v2/apps/<id>/action/

    Nothing here may reach the real system: every upstream entry point is
    patched, and the permission tests prove it was never called.
    """

    def setUp(self):
        cache.delete(views_apps.CATALOG_CACHE_KEY)

        # An empty queue on disk, so busy detection and the "which task did I
        # just create" diff work without touching the real one.
        self.tasks_dir = tempfile.mkdtemp()
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))
        self.addCleanup(shutil.rmtree, self.tasks_dir, True)
        patcher = patch.object(task_utils, "TASKS_DIR", self.tasks_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

        # The system modules these tests use, independent of what the machine
        # has in /usr/lib/libre-workspace/modules. Without a module directory an
        # app counts as a catalogue addon and would go to the real apt path.
        self.modules_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.modules_dir, True)
        for app_id in ("nextcloud", "matrix"):
            os.makedirs(os.path.join(self.modules_dir, app_id))
            with open(os.path.join(self.modules_dir, app_id, f"{app_id}.conf"), "w") as handle:
                handle.write(f'id="{app_id}"\nsystem_module="true"\n')
        patcher = patch.object(app_roots, "MODULES_DIR", self.modules_dir)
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

    def _post(self, app_id, action):
        return self.client.post(
            f"/api/v2/apps/{app_id}/action/",
            data=json.dumps({"action": action}),
            content_type="application/json",
        )

    def _queue(self, name):
        """Pretend the queue already holds a task with this script name."""
        path = os.path.join(self.tasks_dir, "Queued", f"task_2026_09_05_120000_0001_{name}.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

    # -- permissions -------------------------------------------------------

    def test_anonymous_is_refused_and_nothing_runs(self):
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP) as setup:
            response = self._post("nextcloud", "install")

        self.assertEqual(response.status_code, 403)
        setup.assert_not_called()

    def test_a_plain_user_is_refused_and_nothing_runs(self):
        self._login(admin=False)
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP) as setup:
            response = self._post("nextcloud", "install")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "permission_denied")
        setup.assert_not_called()

    # -- the three actions -------------------------------------------------

    def test_installing_a_module_queues_its_setup_script(self):
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP, return_value=None) as setup, patch(TRIGGER) as trigger:
            response = self._post("nextcloud", "install")

        self.assertEqual(response.status_code, 202)
        setup.assert_called_once_with("nextcloud")
        # Without the trigger the service would only notice at the next minute.
        trigger.assert_called_once()
        self.assertEqual(response.json()["action"], "install")

    def test_uninstalling_a_module_calls_remove(self):
        self._login()
        with patch(MODULES, return_value=[module("matrix", "Matrix", installed=True)]), patch(
            CATALOG, return_value=[]
        ), patch(REMOVE, return_value=None) as remove, patch(TRIGGER):
            response = self._post("matrix", "uninstall")

        self.assertEqual(response.status_code, 202)
        remove.assert_called_once_with("matrix")

    def test_rebuilding_calls_rebuild(self):
        self._login()
        with patch(
            MODULES, return_value=[module("matrix", "Matrix", installed=True, rebuild=True)]
        ), patch(CATALOG, return_value=[]), patch(REBUILD, return_value=None) as rebuild, patch(
            TRIGGER
        ):
            response = self._post("matrix", "rebuild")

        self.assertEqual(response.status_code, 202)
        rebuild.assert_called_once_with("matrix")

    def test_a_catalogue_only_addon_is_installed_through_apt(self):
        """It does not exist locally, so there is no setup script -- only the
        Debian package the addon centre knows how to fetch."""
        self._login()
        with patch(MODULES, return_value=[]), patch(
            CATALOG, return_value=[{"id": "vaultwarden", "name": "Vaultwarden"}]
        ), patch(ADDON_INSTALL, return_value=None) as install, patch(SETUP) as setup, patch(
            TRIGGER
        ):
            response = self._post("vaultwarden", "install")

        self.assertEqual(response.status_code, 202)
        install.assert_called_once_with("vaultwarden")
        setup.assert_not_called()

    # -- the task that was created ----------------------------------------

    def test_the_response_names_the_task_that_was_queued(self):
        self._login()

        def queue(app_id):
            self._queue(f"tmpab12_setup_{app_id}")

        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP, side_effect=queue), patch(TRIGGER):
            payload = self._post("nextcloud", "install").json()

        task = payload["task"]
        self.assertIsNotNone(task)
        self.assertEqual(task["app_id"], "nextcloud")
        self.assertEqual(task["kind"], "app")
        self.assertEqual(task["status"], "queued")
        # get_all_tasks() has not run yet, so the time comes from the file name.
        self.assertEqual(task["created_at"], "2026-09-05 12:00:00")

    def test_an_earlier_task_is_not_mistaken_for_the_new_one(self):
        """The completed run of a previous action stays in Completed. If the
        baseline ignored that folder, the response would point at it."""
        self._login()
        done = os.path.join(
            self.tasks_dir, "Completed", "task_2026_09_04_100000_0001_tmpold_setup_nextcloud.sh"
        )
        with open(done, "w") as handle:
            handle.write("0\n")

        def queue(app_id):
            self._queue(f"tmpnew_remove_{app_id}")

        with patch(
            MODULES, return_value=[module("nextcloud", "Nextcloud", installed=True)]
        ), patch(CATALOG, return_value=[]), patch(REMOVE, side_effect=queue), patch(TRIGGER):
            payload = self._post("nextcloud", "uninstall").json()

        self.assertIn("remove_nextcloud", payload["task"]["id"])

    def test_a_task_that_never_appeared_is_reported_as_none(self):
        """A development box without the queue directories must still answer."""
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP, return_value=None), patch(TRIGGER):
            payload = self._post("nextcloud", "install").json()

        self.assertIsNone(payload["task"])

    # -- refusals ----------------------------------------------------------

    def test_an_unknown_app_is_not_found(self):
        self._login()
        with patch(MODULES, return_value=[]), patch(CATALOG, return_value=[]), patch(
            SETUP
        ) as setup:
            response = self._post("gibtesnicht", "install")

        self.assertEqual(response.status_code, 404)
        setup.assert_not_called()

    def test_an_action_the_app_does_not_offer_is_refused(self):
        """Nextcloud is not installed here, so there is nothing to uninstall."""
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(REMOVE) as remove:
            response = self._post("nextcloud", "uninstall")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "action_not_available")
        remove.assert_not_called()

    def test_an_unknown_action_fails_validation(self):
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP) as setup:
            response = self._post("nextcloud", "explode")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "validation_failed")
        setup.assert_not_called()

    def test_a_second_action_while_one_is_running_is_refused(self):
        self._login()
        self._queue("tmpab12_setup_nextcloud")

        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP) as setup:
            response = self._post("nextcloud", "install")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "action_running")
        setup.assert_not_called()

    def test_a_warning_from_the_upstream_helper_becomes_an_error(self):
        """setup_module signals a missing script by returning text, not raising."""
        self._login()
        with patch(MODULES, return_value=[module("nextcloud", "Nextcloud")]), patch(
            CATALOG, return_value=[]
        ), patch(SETUP, return_value="WARNING: Setup script not found!"), patch(
            TRIGGER
        ) as trigger:
            response = self._post("nextcloud", "install")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "action_failed")
        self.assertIn("Setup script", response.json()["error"]["detail"])
        trigger.assert_not_called()

    @patch.dict(os.environ, {"DISABLE_DANGEROUS_ADMIN_FUNCTIONS": "True"})
    def test_a_dangerous_addon_stays_blocked(self):
        """The old portal refuses portainer under this switch; so must this one."""
        self._login()
        with patch.object(views_apps, "DISABLE_DANGEROUS_ADMIN_FUNCTIONS", True), patch(
            MODULES, return_value=[]
        ), patch(CATALOG, return_value=[{"id": "portainer", "name": "Portainer"}]), patch(
            ADDON_INSTALL
        ) as install:
            response = self._post("portainer", "install")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "app_disabled")
        install.assert_not_called()


@override_settings(**LOCAL_AUTH)
class AppBusyFlagTests(TestCase):
    """The list marks apps whose action is still in the queue."""

    def setUp(self):
        cache.delete(views_apps.CATALOG_CACHE_KEY)
        self.tasks_dir = tempfile.mkdtemp()
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))
        self.addCleanup(shutil.rmtree, self.tasks_dir, True)
        patcher = patch.object(task_utils, "TASKS_DIR", self.tasks_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)

    def _apps(self, modules):
        with patch(MODULES, return_value=modules), patch(CATALOG, return_value=[]):
            return self.client.get("/api/v2/apps/").json()["apps"]

    def test_an_idle_app_is_not_busy(self):
        self.assertFalse(self._apps([module("nextcloud", "Nextcloud")])[0]["busy"])

    def test_a_running_task_marks_its_app_busy(self):
        path = os.path.join(
            self.tasks_dir, "Running", "task_2026_09_05_120000_0001_tmpx_setup_nextcloud.sh"
        )
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        apps = {a["id"]: a for a in self._apps([module("nextcloud", "Nextcloud"), module("mail", "Mail")])}
        self.assertTrue(apps["nextcloud"]["busy"])
        self.assertFalse(apps["mail"]["busy"])

    def test_a_backup_task_makes_no_app_busy(self):
        path = os.path.join(self.tasks_dir, "Queued", "task_2026_09_05_120000_0001_backup.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        self.assertFalse(self._apps([module("nextcloud", "Nextcloud")])[0]["busy"])
