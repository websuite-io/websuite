"""The task queue must not keep the admin password in plain text (roadmap v0.6)."""

import glob
import os
import shutil
import stat
import tempfile
from unittest.mock import patch

from django.test import SimpleTestCase

from unix.unix_scripts import utils

PASSWORD = "Sicher-2026!"


class TaskSecretTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.env_file = os.path.join(self.tmp, "libre-workspace.env")
        with open(self.env_file, "w") as handle:
            handle.write(f"export DOMAIN=int.de\nexport ADMIN_PASSWORD='{PASSWORD}'\n")
        self.script = os.path.join(self.tmp, "setup_demo.sh")
        with open(self.script, "w") as handle:
            handle.write("echo hello\n")
        for name, value in [("TASKS_DIR", os.path.join(self.tmp, "tasks")), ("ENV_FILE", self.env_file)]:
            patcher = patch.object(utils, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _queued(self):
        files = glob.glob(os.path.join(self.tmp, "tasks", "Queued", "*.sh"))
        self.assertEqual(len(files), 1)
        return files[0]

    def test_password_from_env_file_is_not_written(self):
        utils.add_task(self.script, {"DOMAIN": "int.de", "ADMIN_PASSWORD": PASSWORD})

        path = self._queued()
        content = open(path).read()
        self.assertNotIn(PASSWORD, content)
        self.assertIn(f"set -a; . {self.env_file}; set +a", content)
        self.assertIn("export DOMAIN='int.de'", content)
        self.assertIn("echo hello", content)

    def test_task_file_is_root_only(self):
        utils.add_task(self.script, {"DOMAIN": "int.de"})

        self.assertEqual(stat.S_IMODE(os.stat(self._queued()).st_mode), 0o600)

    def test_secret_not_in_env_file_is_still_passed(self):
        """An action parameter has no other source -- it must stay, protected by 0600."""
        utils.add_task(self.script, {"LW_ARG_PASSWORD": "only-here"})

        content = open(self._queued()).read()
        self.assertIn("export LW_ARG_PASSWORD='only-here'", content)
        self.assertNotIn("set -a", content)

    def test_changed_password_is_exported_as_given(self):
        """If the caller passes a different value, it wins over the file."""
        utils.add_task(self.script, {"ADMIN_PASSWORD": "neu-2026!"})

        self.assertIn("export ADMIN_PASSWORD='neu-2026!'", open(self._queued()).read())
