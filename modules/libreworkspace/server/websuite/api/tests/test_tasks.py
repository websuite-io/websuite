from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

ALL_TASKS = "unix.unix_scripts.unix.get_all_tasks"
TASK_DETAILS = "unix.unix_scripts.unix.get_task_details"
MODULES = "unix.unix_scripts.unix.get_software_modules"

VALID = "task_2026_09_05_120000_0001_tmpab12_setup_nextcloud.sh"


def raw_task(filename=VALID, status="Running", **extra):
    entry = {
        "filename": filename,
        "status": status,
        "created_at_str": "2026-09-05 12:00:00",
        "name": filename.replace("task_2026_09_05_120000_0001_", "").replace(".sh", ""),
        "display_name": "Setup Nextcloud",
        "status_color_hex": "#17a2b8",
        "status_text": "Running",
    }
    entry.update(extra)
    return entry


@override_settings(**LOCAL_AUTH)
class TaskListTests(TestCase):
    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _get(self, tasks, modules=None):
        with patch(ALL_TASKS, return_value=tasks), patch(
            MODULES, return_value=modules if modules is not None else [{"id": "nextcloud"}]
        ):
            return self.client.get("/api/v2/tasks/")

    def test_anonymous_is_refused(self):
        with patch(ALL_TASKS) as all_tasks:
            response = self.client.get("/api/v2/tasks/")

        self.assertEqual(response.status_code, 403)
        all_tasks.assert_not_called()

    def test_a_plain_user_is_refused(self):
        """Task logs quote whatever the setup scripts print, as root."""
        self._login(admin=False)
        with patch(ALL_TASKS) as all_tasks:
            response = self.client.get("/api/v2/tasks/")

        self.assertEqual(response.status_code, 403)
        all_tasks.assert_not_called()

    def test_an_administrator_sees_the_queue(self):
        self._login()
        payload = self._get([raw_task()]).json()

        self.assertEqual(len(payload["tasks"]), 1)
        entry = payload["tasks"][0]
        self.assertEqual(entry["id"], VALID)
        self.assertEqual(entry["name"], "Setup Nextcloud")
        self.assertEqual(entry["status"], "running")

    def test_the_status_words_of_the_old_portal_are_translated(self):
        self._login()
        tasks = [
            raw_task(filename="task_2026_09_05_120000_0001_a.sh", status="Queued"),
            raw_task(filename="task_2026_09_05_120000_0002_b.sh", status="Running"),
            raw_task(
                filename="task_2026_09_05_120000_0003_c.sh", status="Completed", success=True
            ),
        ]
        entries = self._get(tasks).json()["tasks"]

        self.assertEqual([e["status"] for e in entries], ["queued", "running", "completed"])

    def test_the_hex_colours_of_the_old_portal_are_dropped(self):
        self._login()
        entry = self._get([raw_task()]).json()["tasks"][0]

        self.assertNotIn("status_color_hex", entry)
        self.assertNotIn("status_text", entry)

    def test_an_app_task_is_linked_to_its_app(self):
        self._login()
        entry = self._get([raw_task()]).json()["tasks"][0]

        self.assertEqual(entry["kind"], "app")
        self.assertEqual(entry["app_id"], "nextcloud")

    def test_a_backup_is_a_system_task(self):
        self._login()
        entry = self._get(
            [raw_task(filename="task_2026_09_05_120000_0001_backup.sh")]
        ).json()["tasks"][0]

        self.assertEqual(entry["kind"], "system")
        self.assertIsNone(entry["app_id"])


@override_settings(**LOCAL_AUTH)
class TaskDetailTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)

    def test_a_running_task_returns_its_log(self):
        details = {"filename": VALID, "status": "Running", "log": "Reading package lists...\n"}
        with patch(TASK_DETAILS, return_value=details):
            payload = self.client.get(f"/api/v2/tasks/{VALID}/").json()

        self.assertEqual(payload["status"], "running")
        self.assertIn("package lists", payload["log"])
        self.assertIsNone(payload["success"])

    def test_a_finished_task_reports_its_exit_code(self):
        details = {
            "filename": VALID,
            "status": "Completed",
            "log": "fertig",
            "exit_code": "0",
            "start_time": "2026-09-05 12:00:00",
            "duration": "1.50",
            "end_time": "2026-09-05 12:01:30",
        }
        with patch(TASK_DETAILS, return_value=details):
            payload = self.client.get(f"/api/v2/tasks/{VALID}/").json()

        self.assertEqual(payload["exit_code"], 0)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["duration"], "1.50")

    def test_a_failed_task_is_not_a_success(self):
        details = {"filename": VALID, "status": "Completed", "log": "kaputt", "exit_code": "1"}
        with patch(TASK_DETAILS, return_value=details):
            payload = self.client.get(f"/api/v2/tasks/{VALID}/").json()

        self.assertEqual(payload["exit_code"], 1)
        self.assertFalse(payload["success"])

    def test_the_script_is_never_handed_out(self):
        """It carries the environment as export lines, ADMIN_PASSWORD included."""
        details = {
            "filename": VALID,
            "status": "Completed",
            "log": "fertig",
            "exit_code": "0",
            "script": "export ADMIN_PASSWORD='geheim'",
        }
        with patch(TASK_DETAILS, return_value=details):
            response = self.client.get(f"/api/v2/tasks/{VALID}/")

        self.assertNotIn("script", response.json())
        self.assertNotIn(b"geheim", response.content)

    def test_a_missing_task_is_not_found(self):
        with patch(TASK_DETAILS, return_value=None):
            response = self.client.get(f"/api/v2/tasks/{VALID}/")

        self.assertEqual(response.status_code, 404)

    def test_a_name_that_leaves_the_directory_never_reaches_the_disk(self):
        with patch(TASK_DETAILS) as details:
            response = self.client.get("/api/v2/tasks/..%2F..%2Fetc%2Fpasswd/")

        self.assertEqual(response.status_code, 404)
        details.assert_not_called()

    def test_a_name_that_does_not_match_the_scheme_is_refused(self):
        with patch(TASK_DETAILS) as details:
            response = self.client.get("/api/v2/tasks/beliebig.sh/")

        self.assertEqual(response.status_code, 404)
        details.assert_not_called()


class TaskHelperTests(TestCase):
    """The pure helpers, without the HTTP layer."""

    def test_only_the_generated_scheme_counts_as_a_filename(self):
        self.assertTrue(task_utils.is_valid_filename(VALID))
        self.assertFalse(task_utils.is_valid_filename("../../etc/passwd"))
        self.assertFalse(task_utils.is_valid_filename("task_2026_09_05_120000_0001_x.txt"))
        self.assertFalse(task_utils.is_valid_filename(""))

    def test_the_longest_matching_app_id_wins(self):
        """Otherwise an app whose id is a prefix of another would claim the task."""
        ids = ["mail", "mailu"]
        self.assertEqual(task_utils.app_id_of("tmpx_setup_mailu", ids), "mailu")
        self.assertEqual(task_utils.app_id_of("tmpx_setup_mail", ids), "mail")

    def test_every_install_path_is_recognised(self):
        ids = ["nextcloud"]
        for name in [
            "tmpx_setup_nextcloud",
            "tmpx_remove_nextcloud",
            "tmpx_rebuild_nextcloud",
            "install_addon_nextcloud",
            "uninstall_addon_nextcloud",
        ]:
            self.assertEqual(task_utils.app_id_of(name, ids), "nextcloud", name)

    def test_the_temp_file_prefix_is_stripped_from_the_name(self):
        """mkstemp's random part may start with an underscore or carry capitals,
        both of which upstream's ^tmp[a-z0-9]+_ misses. The old portal then
        shows "Tmp 6Bg1Bou Setup Nextcloud"."""
        for raw in [
            "tmp_6bg1bou_setup_nextcloud",
            "tmp6Bg1Bou_setup_nextcloud",
            "tmpab12_setup_nextcloud",
        ]:
            self.assertEqual(task_utils.display_name_of(raw), "Setup Nextcloud", raw)

        self.assertEqual(task_utils.display_name_of("tmpxy_remove_mail"), "Remove Mail")

    def test_a_whole_queue_file_name_is_reduced_to_the_action(self):
        """The action endpoint knows only the file name it found in the queue,
        the listing knows the script part -- both must read the same."""
        self.assertEqual(display_from_file := task_utils.display_name_of(VALID), "Setup Nextcloud")
        self.assertEqual(
            display_from_file, task_utils.display_name_of("tmpab12_setup_nextcloud")
        )

    def test_a_name_without_a_temp_prefix_is_left_alone(self):
        self.assertEqual(task_utils.display_name_of("backup"), "Backup")
        self.assertEqual(task_utils.display_name_of("install_addon_vaultwarden"), "Install Addon Vaultwarden")
        self.assertEqual(task_utils.display_name_of(""), "")

    def test_a_system_task_belongs_to_no_app(self):
        self.assertIsNone(task_utils.app_id_of("backup", ["nextcloud"]))

    def test_the_creation_time_can_be_read_from_the_file_name(self):
        self.assertEqual(task_utils.created_at_of(VALID), "2026-09-05 12:00:00")
        self.assertIsNone(task_utils.created_at_of("beliebig.sh"))


class ModuleActionNameTests(TestCase):
    """queue.queue_action names a module's own settings action
    lwaction_<app>_<action>, so the queue can tell whose it is."""

    def test_such_a_task_belongs_to_its_app(self):
        name = "task_2026_09_06_101500_0007_tmpab12_lwaction_mcp_apply.sh"
        self.assertEqual(task_utils.app_id_of(name, ["mcp", "matrix"]), "mcp")

    def test_an_app_id_with_an_underscore_is_matched_too(self):
        name = "task_2026_09_06_101500_0007_tmpab12_lwaction_samba_dc_set_domain.sh"
        self.assertEqual(task_utils.app_id_of(name, ["samba_dc", "mcp"]), "samba_dc")

    def test_the_display_name_splits_on_the_known_app(self):
        # Both halves may contain underscores, so the split is only unambiguous
        # once the app is known -- guessing would give "Samba: Dc Set Domain".
        name = "task_2026_09_06_101500_0007_tmpab12_lwaction_samba_dc_set_domain.sh"
        self.assertEqual(task_utils.display_name_of(name, "samba_dc"), "Samba Dc: Set Domain")
        self.assertEqual(task_utils.display_name_of(name), "Lwaction Samba Dc Set Domain")

    def test_such_a_task_marks_the_app_busy(self):
        summary = task_utils.to_summary(
            {
                "filename": "task_2026_09_06_101500_0007_tmpab12_lwaction_mcp_apply.sh",
                "name": "task_2026_09_06_101500_0007_tmpab12_lwaction_mcp_apply.sh",
                "status": "Queued",
            },
            ["mcp"],
        )
        self.assertEqual(summary["kind"], "app")
        self.assertEqual(summary["name"], "Mcp: Apply")
