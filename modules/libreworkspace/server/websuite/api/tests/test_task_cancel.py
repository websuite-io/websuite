import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import task_cancel
from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"
TASK_DETAILS = "unix.unix_scripts.unix.get_task_details"
ALL_TASKS = "unix.unix_scripts.unix.get_all_tasks"
MODULES = "unix.unix_scripts.unix.get_software_modules"

QUEUED = "task_2026_10_12_120000_0001_tmpab12_setup_dummy.sh"
RUNNING = "task_2026_10_12_120000_0002_tmpcd34_setup_hang.sh"


class QueueDirMixin:
    def setUp(self):
        super().setUp()
        self.tasks_dir = tempfile.mkdtemp()
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))
        patcher = patch.object(task_utils, "TASKS_DIR", self.tasks_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tasks_dir, True)

    def _put(self, folder, name, content="echo hi\n"):
        path = os.path.join(self.tasks_dir, folder, name)
        with open(path, "w") as handle:
            handle.write(content)
        return path


class CancelQueuedTests(QueueDirMixin, TestCase):
    def test_a_queued_task_is_moved_to_completed_with_exit_code_130(self):
        self._put("Queued", QUEUED, "export ADMIN_PASSWORD='geheim'\necho hi\n")

        self.assertEqual(task_cancel.cancel(QUEUED, "Administrator"), "queued")

        self.assertFalse(os.listdir(os.path.join(self.tasks_dir, "Queued")))
        completed = os.path.join(self.tasks_dir, "Completed", QUEUED)
        with open(completed) as handle:
            content = handle.read()
        self.assertEqual(content.splitlines()[0], "130")
        self.assertNotIn("geheim", content)
        self.assertEqual(task_cancel.cancelled_by(QUEUED), "Administrator")
        self.assertIn(QUEUED, task_cancel.cancelled_names())

    def test_the_cancelled_task_no_longer_makes_the_app_busy(self):
        self._put("Queued", QUEUED)
        task_cancel.cancel(QUEUED, "Administrator")

        self.assertEqual(task_utils.busy_app_ids(["dummy"]), set())

    def test_an_unknown_task_is_not_found(self):
        with self.assertRaises(task_cancel.NotFound):
            task_cancel.cancel(QUEUED, "Administrator")

    def test_a_completed_task_cannot_be_cancelled(self):
        self._put("Completed", QUEUED, "0\n")
        with self.assertRaises(task_cancel.AlreadyFinished):
            task_cancel.cancel(QUEUED, "Administrator")

    def test_a_running_task_without_process_is_reported(self):
        self._put("Running", RUNNING)
        with patch.object(task_cancel, "find_task_pid", return_value=None):
            with self.assertRaises(task_cancel.ProcessNotFound):
                task_cancel.cancel(RUNNING, "Administrator")


class CommandLineTests(TestCase):
    SCRIPT = "/var/lib/libre-workspace/tasks/Running/" + RUNNING

    def test_the_plain_queue_command_line_matches(self):
        self.assertTrue(task_cancel.runs_script(["/usr/bin/bash", self.SCRIPT], self.SCRIPT))

    def test_an_emulated_command_line_matches(self):
        """amd64 machine on an ARM host: the interpreter appears twice."""
        args = ["/usr/bin/bash", "/usr/bin/bash", self.SCRIPT]
        self.assertTrue(task_cancel.runs_script(args, self.SCRIPT))

    def test_other_processes_do_not_match(self):
        self.assertFalse(task_cancel.runs_script(["/usr/bin/bash", "setup_dummy.sh"], self.SCRIPT))
        self.assertFalse(task_cancel.runs_script(["less", self.SCRIPT], self.SCRIPT))
        self.assertFalse(task_cancel.runs_script([self.SCRIPT], self.SCRIPT))
        self.assertFalse(task_cancel.runs_script([], self.SCRIPT))


@unittest.skipUnless(sys.platform.startswith("linux"), "needs /proc")
class CancelRunningTests(QueueDirMixin, TestCase):
    def test_the_whole_process_tree_is_terminated(self):
        script = self._put("Running", RUNNING, "sleep 600 &\nwait\n")
        process = subprocess.Popen(["/usr/bin/bash", script])
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and len(task_cancel.process_tree(process.pid)) < 2:
            time.sleep(0.05)
        tree = task_cancel.process_tree(process.pid)
        self.assertGreaterEqual(len(tree), 2, "sleep did not start")

        self.assertEqual(task_cancel.find_task_pid(RUNNING), process.pid)
        self.assertEqual(task_cancel.cancel(RUNNING, "Administrator"), "running")

        self.assertIsNotNone(process.wait(timeout=5))
        self.assertTrue(all(not task_cancel._alive(pid) for pid in tree))
        self.assertEqual(task_cancel.cancelled_by(RUNNING), "Administrator")


@override_settings(**LOCAL_AUTH)
class CancelEndpointTests(QueueDirMixin, TestCase):
    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _cancel(self, name=QUEUED):
        return self.client.post(f"/api/v2/tasks/{name}/cancel/")

    def test_a_plain_user_may_not_cancel(self):
        self._login(admin=False)
        self._put("Queued", QUEUED)

        self.assertEqual(self._cancel().status_code, 403)
        self.assertTrue(os.path.exists(os.path.join(self.tasks_dir, "Queued", QUEUED)))

    def test_an_administrator_cancels_a_queued_task(self):
        self._login()
        self._put("Queued", QUEUED)

        response = self._cancel()

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["previous_status"], "queued")

    def test_an_invalid_name_is_not_found(self):
        self._login()
        self.assertEqual(self._cancel("not-a-task.sh").status_code, 404)

    def test_an_unknown_task_is_not_found(self):
        self._login()
        self.assertEqual(self._cancel().status_code, 404)

    def test_a_finished_task_is_a_conflict(self):
        self._login()
        self._put("Completed", QUEUED, "0\n")
        self.assertEqual(self._cancel().status_code, 409)

    def test_list_and_detail_report_the_cancellation(self):
        self._login()
        self._put("Queued", QUEUED)
        self._cancel()

        raw = {
            "filename": QUEUED,
            "status": "Completed",
            "created_at_str": "2026-10-12 12:00:00",
            "name": "tmpab12_setup_dummy",
            "success": False,
        }
        with patch(ALL_TASKS, return_value=[raw]), patch(MODULES, return_value=[{"id": "dummy"}]):
            entry = self.client.get("/api/v2/tasks/").json()["tasks"][0]
        self.assertTrue(entry["cancelled"])

        details = {"status": "Completed", "exit_code": "130", "log": "Task was cancelled."}
        with patch(TASK_DETAILS, return_value=details):
            detail = self.client.get(f"/api/v2/tasks/{QUEUED}/").json()
        self.assertTrue(detail["cancelled"])
        self.assertIn("Abgebrochen von Administrator.", detail["log"])
