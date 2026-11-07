import hashlib
import json
import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import app_roots, overlay
from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

SETUP = "#!/bin/bash\necho hallo\n"


@override_settings(**LOCAL_AUTH)
class AppFileWriteTests(TestCase):
    """PUT /api/v2/apps/<id>/files/

    Editing setup_<id>.sh before installing is the whole point of "erweiterte
    Installation", so this is the one place where the portal writes into
    /usr/lib. Everything that guards that write is checked here.
    """

    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.instances = os.path.join(self.base, "root")
        self.overlays = os.path.join(self.base, "overlays")
        os.makedirs(os.path.join(self.modules, "jitsi"))
        os.makedirs(os.path.join(self.instances, "jitsi"))

        self._write("jitsi/setup_jitsi.sh", SETUP, executable=True)
        self._write("jitsi/jitsi.conf", 'id="jitsi"\n')

        with open(os.path.join(self.instances, "jitsi", ".env"), "w") as handle:
            handle.write("HTTP_PORT=30323\n")

        # An empty queue, so "is this app busy" answers without the real one.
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

    def _write(self, relative, content, executable=False):
        path = os.path.join(self.modules, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        if executable:
            os.chmod(path, 0o755)
        return path

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _put(self, app_id="jitsi", **body):
        payload = {"root": "module", "path": "setup_jitsi.sh", "content": "neu\n"}
        payload.update(body)
        return self.client.put(
            f"/api/v2/apps/{app_id}/files/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def _content(self, relative):
        with open(os.path.join(self.modules, relative), "r", encoding="utf-8") as handle:
            return handle.read()

    @staticmethod
    def _sha(text):
        return hashlib.sha256(text.encode()).hexdigest()

    # -- permissions -------------------------------------------------------

    def test_anonymous_is_refused(self):
        self.assertEqual(self._put().status_code, 403)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)

    def test_a_plain_user_is_refused(self):
        self._login(admin=False)
        self.assertEqual(self._put().status_code, 403)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)

    # -- writing -----------------------------------------------------------

    def test_writing_replaces_the_content(self):
        self._login()
        response = self._put(content="#!/bin/bash\necho anders\n")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), "#!/bin/bash\necho anders\n")
        self.assertEqual(response.json()["sha256"], self._sha("#!/bin/bash\necho anders\n"))

    def test_an_executable_script_stays_executable(self):
        self._login()
        self._put(content="neu\n")

        self.assertTrue(os.access(os.path.join(self.modules, "jitsi/setup_jitsi.sh"), os.X_OK))

    def test_no_temporary_file_is_left_behind(self):
        self._login()
        self._put(content="neu\n")

        leftovers = [n for n in os.listdir(os.path.join(self.modules, "jitsi")) if n.startswith(".lw-")]
        self.assertEqual(leftovers, [])

    # -- refusals ----------------------------------------------------------

    def test_traversal_is_not_found(self):
        self._login()
        self.assertEqual(self._put(path="../../geheim.txt").status_code, 404)

    def test_a_missing_file_is_not_created(self):
        self._login()
        self.assertEqual(self._put(path="gibtesnicht.sh").status_code, 404)
        self.assertFalse(os.path.exists(os.path.join(self.modules, "jitsi/gibtesnicht.sh")))

    def test_a_symlink_is_not_written_through(self):
        self._login()
        os.symlink(os.path.join(self.base, "geheim.txt"), os.path.join(self.modules, "jitsi", "link.sh"))
        with open(os.path.join(self.base, "geheim.txt"), "w") as handle:
            handle.write("streng geheim")

        response = self._put(path="link.sh")

        # The link resolves outside the module, so containment already refuses.
        self.assertIn(response.status_code, (403, 404))
        with open(os.path.join(self.base, "geheim.txt")) as handle:
            self.assertEqual(handle.read(), "streng geheim")

    def test_a_unit_file_is_refused(self):
        self._login()
        self._write("jitsi/meins.service", "[Unit]\n")

        response = self._put(path="meins.service")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "not_writable")

    def test_the_instance_root_is_read_only_by_default(self):
        self._login()
        with patch.object(app_roots, "ALLOW_INSTANCE_WRITE", False):
            response = self._put(root="instance", path=".env", content="HTTP_PORT=1\n")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "not_writable")

    def test_the_instance_root_can_be_unlocked(self):
        self._login()
        with patch.object(app_roots, "ALLOW_INSTANCE_WRITE", True):
            response = self._put(root="instance", path=".env", content="HTTP_PORT=1\n")

        self.assertEqual(response.status_code, 200)

    def test_a_file_larger_than_the_limit_is_refused(self):
        self._login()
        with patch.object(app_roots, "MAX_WRITE_BYTES", 16):
            response = self._put(content="x" * 100)

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)

    def test_a_changed_file_is_not_overwritten_blindly(self):
        self._login()
        stale = self._sha("etwas ganz anderes")

        response = self._put(content="neu\n", expected_sha256=stale)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "stale_content")
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)

    def test_the_matching_checksum_is_accepted(self):
        self._login()
        response = self._put(content="neu\n", expected_sha256=self._sha(SETUP))

        self.assertEqual(response.status_code, 200)

    def test_writing_is_blocked_while_a_task_runs(self):
        self._login()
        path = os.path.join(self.tasks_dir, "Queued", "task_2026_09_05_120000_0001_setup_jitsi.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        response = self._put(content="neu\n")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "action_running")
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)

    # -- the overlay -------------------------------------------------------

    def test_the_shipped_version_is_kept_on_the_first_edit(self):
        self._login()
        self._put(content="erste\n")
        self._put(content="zweite\n")

        # orig/ holds what shipped, not the previous edit -- otherwise a second
        # save would lose the ability to go back.
        self.assertEqual(overlay.original("jitsi", "setup_jitsi.sh").decode(), SETUP)
        self.assertEqual(overlay.stored("jitsi", "setup_jitsi.sh").decode(), "zweite\n")
        self.assertEqual(overlay.changed_files("jitsi"), ["setup_jitsi.sh"])

    def test_the_editor_is_named_in_the_record(self):
        self._login()
        self._put(content="neu\n")

        entry = overlay.read_meta("jitsi")["setup_jitsi.sh"]
        self.assertEqual(entry["user"], "Administrator")
        self.assertTrue(entry["at"])

    def test_a_package_update_shows_up_as_drift(self):
        self._login()
        self._put(content="angepasst\n")
        # apt puts the shipped file back.
        self._write("jitsi/setup_jitsi.sh", SETUP)

        root = app_roots.app_root("jitsi")
        self.assertEqual(overlay.drift("jitsi", root), ["setup_jitsi.sh"])

        overlay.apply("jitsi", root)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), "angepasst\n")
        self.assertEqual(overlay.drift("jitsi", root), [])

    def test_resetting_restores_what_shipped(self):
        self._login()
        self._put(content="angepasst\n")

        response = self.client.delete("/api/v2/apps/jitsi/overlay/?path=setup_jitsi.sh")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._content("jitsi/setup_jitsi.sh"), SETUP)
        self.assertEqual(overlay.changed_files("jitsi"), [])

    def test_resetting_an_untouched_file_is_not_found(self):
        self._login()
        self.assertEqual(
            self.client.delete("/api/v2/apps/jitsi/overlay/?path=jitsi.conf").status_code, 404
        )

    # -- reading -----------------------------------------------------------

    def test_reading_reports_the_checksum_and_whether_it_may_be_written(self):
        self._login()
        payload = self.client.get("/api/v2/apps/jitsi/files/?path=setup_jitsi.sh").json()

        self.assertEqual(payload["sha256"], self._sha(SETUP))
        self.assertTrue(payload["writable"])
        self.assertFalse(payload["overlay"])

    def test_the_instance_root_is_listed_one_level_at_a_time(self):
        self._login()
        os.makedirs(os.path.join(self.instances, "jitsi", "cfg", "web"))

        payload = self.client.get("/api/v2/apps/jitsi/files/?root=instance&dir=").json()

        self.assertEqual({e["name"] for e in payload["entries"]}, {"cfg", ".env"})
        self.assertFalse(payload["truncated"])
        # The nested folder only appears when it is asked for.
        deeper = self.client.get("/api/v2/apps/jitsi/files/?root=instance&dir=cfg").json()
        self.assertEqual([e["name"] for e in deeper["entries"]], ["web"])
