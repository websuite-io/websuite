import os
import shutil
import tempfile
from unittest.mock import patch

from django.test import SimpleTestCase

from websuite.api import addon_configs, app_roots


class AddonConfigFreshnessTests(SimpleTestCase):
    """Another worker changed a module; this one must stop serving its cache."""

    def setUp(self):
        self.modules_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.modules_dir, True)
        os.makedirs(os.path.join(self.modules_dir, "dummy"))
        self.conf = os.path.join(self.modules_dir, "dummy", "dummy.conf")
        with open(self.conf, "w") as handle:
            handle.write('name="Dummy"\n')
        patcher = patch.object(app_roots, "MODULES_DIR", self.modules_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

        import unix.unix_scripts.unix as unix

        self.cache = unix.addon_config_cache
        self.saved = dict(self.cache)
        self.addCleanup(self._restore)
        addon_configs.fresh()  # the baseline this worker has seen
        self.cache["dummy"] = {"name": "Dummy"}

    def _restore(self):
        self.cache.clear()
        self.cache.update(self.saved)

    def _touch(self, path, step=10**9):
        stat = os.stat(path)
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + step))

    def test_nothing_changed_keeps_the_cache(self):
        addon_configs.fresh()
        self.assertIn("dummy", self.cache)

    def test_an_edited_conf_clears_the_cache(self):
        self._touch(self.conf)
        addon_configs.fresh()
        self.assertNotIn("dummy", self.cache)

    def test_a_new_module_clears_the_cache(self):
        os.makedirs(os.path.join(self.modules_dir, "neu"))
        self._touch(self.modules_dir)
        addon_configs.fresh()
        self.assertNotIn("dummy", self.cache)

    def test_a_new_file_in_a_module_clears_the_cache(self):
        open(os.path.join(self.modules_dir, "dummy", "dummy.svg"), "w").close()
        self._touch(os.path.join(self.modules_dir, "dummy"))
        addon_configs.fresh()
        self.assertNotIn("dummy", self.cache)

    def test_forget_clears_at_once(self):
        addon_configs.forget()
        self.assertNotIn("dummy", self.cache)
