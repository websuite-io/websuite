import os
import shutil
import tempfile
from unittest.mock import patch

from django.test import TestCase

from websuite.api import app_roots


class AppRootTests(TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.instances = os.path.join(self.base, "root")
        os.makedirs(os.path.join(self.modules, "jitsi"))
        os.makedirs(self.instances)

        patchers = [
            patch.object(app_roots, "MODULES_DIR", self.modules),
            patch.object(app_roots, "INSTANCE_DIR", self.instances),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    # -- module root -------------------------------------------------------

    def test_a_module_directory_resolves(self):
        self.assertEqual(
            app_roots.app_root("jitsi"), os.path.realpath(os.path.join(self.modules, "jitsi"))
        )

    def test_a_symlinked_modules_dir_still_resolves(self):
        # The development setup links /usr/lib/libre-workspace/modules into the
        # checkout; comparing an unresolved base would reject every path.
        link = os.path.join(self.base, "link")
        os.symlink(self.modules, link)
        with patch.object(app_roots, "MODULES_DIR", link):
            self.assertIsNotNone(app_roots.app_root("jitsi"))

    def test_traversal_is_refused(self):
        os.makedirs(os.path.join(self.base, "geheim"))
        self.assertIsNone(app_roots.app_root("../geheim"))

    def test_an_invalid_id_never_reaches_the_disk(self):
        for app_id in ("", "Gross", "mit leerzeichen", "../etc", "a" * 100):
            self.assertIsNone(app_roots.app_root(app_id), app_id)

    def test_an_unknown_root_name_is_refused(self):
        self.assertIsNone(app_roots.app_root("jitsi", "irgendwas"))

    # -- instance root -----------------------------------------------------

    def test_an_instance_directory_resolves(self):
        os.makedirs(os.path.join(self.instances, "jitsi"))
        self.assertIsNotNone(app_roots.app_root("jitsi", "instance"))

    def test_an_instance_symlink_pointing_outside_is_followed(self):
        # /root/nextcloud is a link to /var/www/nextcloud and /root/samba_dc one
        # to /etc/samba; containment against /root would reject both.
        target = os.path.join(self.base, "www", "nextcloud")
        os.makedirs(target)
        os.symlink(target, os.path.join(self.instances, "nextcloud"))

        self.assertEqual(app_roots.app_root("nextcloud", "instance"), os.path.realpath(target))

    def test_an_instance_link_to_a_system_directory_is_refused(self):
        os.symlink("/etc", os.path.join(self.instances, "kaputt"))
        self.assertIsNone(app_roots.app_root("kaputt", "instance"))

    def test_a_missing_instance_directory_is_none(self):
        self.assertIsNone(app_roots.app_root("jitsi", "instance"))

    # -- resolving inside a root -------------------------------------------

    def test_resolve_refuses_to_leave_the_root(self):
        root = app_roots.app_root("jitsi")
        self.assertIsNone(app_roots.resolve(root, "../../etc/passwd"))
        self.assertIsNone(app_roots.resolve(root, "sub/../../.."))

    def test_an_absolute_path_stays_inside_the_root(self):
        # os.path.join() would otherwise drop the root entirely and hand back
        # /etc/passwd; the leading slash is stripped, so it becomes a path below
        # the app that simply does not exist.
        root = app_roots.app_root("jitsi")
        self.assertEqual(app_roots.resolve(root, "/etc/passwd"), os.path.join(root, "etc/passwd"))

    # -- listing -----------------------------------------------------------

    def _touch(self, *parts):
        path = os.path.join(self.modules, "jitsi", *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        return path

    def test_walk_returns_the_whole_tree(self):
        self._touch("setup_jitsi.sh")
        self._touch("signals", "on_user_created_or_updated.sh")

        paths = {entry["path"] for entry in app_roots.walk(app_roots.app_root("jitsi"))}
        self.assertEqual(paths, {"setup_jitsi.sh", "signals/on_user_created_or_updated.sh"})

    def test_list_dir_stays_on_one_level(self):
        self._touch("setup_jitsi.sh")
        self._touch("signals", "on_user_created_or_updated.sh")

        entries, truncated = app_roots.list_dir(app_roots.app_root("jitsi"), "")

        self.assertFalse(truncated)
        # Directories first, then files.
        self.assertEqual([e["name"] for e in entries], ["signals", "setup_jitsi.sh"])
        self.assertEqual([e["kind"] for e in entries], ["dir", "file"])

    def test_a_huge_directory_is_truncated(self):
        for index in range(5):
            self._touch(f"datei{index}.txt")

        with patch.object(app_roots, "MAX_ENTRIES", 3):
            entries, truncated = app_roots.list_dir(app_roots.app_root("jitsi"), "")

        self.assertTrue(truncated)
        self.assertEqual(len(entries), 3)

    # -- what may be written -----------------------------------------------

    def test_the_module_root_is_writable(self):
        target = self._touch("setup_jitsi.sh")
        self.assertIsNone(app_roots.write_refusal("module", app_roots.app_root("jitsi"), target))

    def test_a_symlink_is_never_written_through(self):
        target = self._touch("echt.sh")
        link = os.path.join(self.modules, "jitsi", "verweis.sh")
        os.symlink(target, link)

        self.assertEqual(
            app_roots.write_refusal("module", app_roots.app_root("jitsi"), link), "symlink"
        )

    def test_a_unit_file_stays_read_only(self):
        target = self._touch("meins.service")
        self.assertEqual(
            app_roots.write_refusal("module", app_roots.app_root("jitsi"), target), "denied_type"
        )

    def test_an_ssh_key_stays_read_only(self):
        target = self._touch(".ssh", "authorized_keys")
        self.assertEqual(
            app_roots.write_refusal("module", app_roots.app_root("jitsi"), target), "denied_type"
        )

    def test_the_instance_root_is_read_only_unless_enabled(self):
        target = self._touch("setup_jitsi.sh")
        with patch.object(app_roots, "ALLOW_INSTANCE_WRITE", False):
            self.assertEqual(
                app_roots.write_refusal("instance", app_roots.app_root("jitsi"), target),
                "instance_read_only",
            )
        with patch.object(app_roots, "ALLOW_INSTANCE_WRITE", True):
            self.assertIsNone(
                app_roots.write_refusal("instance", app_roots.app_root("jitsi"), target)
            )

    # -- atomic writing ----------------------------------------------------

    def test_writing_keeps_the_executable_bit_and_leaves_nothing_behind(self):
        target = self._touch("setup_jitsi.sh")
        os.chmod(target, 0o755)

        app_roots.write_atomic(target, b"#!/bin/bash\necho neu\n", mode_from=target)

        with open(target, "rb") as handle:
            self.assertEqual(handle.read(), b"#!/bin/bash\necho neu\n")
        self.assertTrue(os.access(target, os.X_OK))
        leftovers = [n for n in os.listdir(os.path.dirname(target)) if n.startswith(".lw-")]
        self.assertEqual(leftovers, [])
