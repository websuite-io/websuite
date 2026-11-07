import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import app_roots, views_apps  # noqa: F401

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"


@override_settings(**LOCAL_AUTH)
class AppFilesTests(TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)

        self.modules = os.path.join(self.root, "modules")
        os.makedirs(os.path.join(self.modules, "nextcloud", "signals"))
        self._write("nextcloud/nextcloud.conf", 'id="nextcloud"\nname="Nextcloud"\n')
        self._write("nextcloud/setup_nextcloud.sh", "#!/bin/bash\necho hallo\n")
        self._write("nextcloud/signals/on_user_created_or_updated.sh", "#!/bin/bash\n")
        os.makedirs(os.path.join(self.modules, "samba_dc"))
        self._write("samba_dc/samba.conf", 'id="samba_dc"\n')

        # A secret outside the modules tree -- nothing may ever reach it.
        with open(os.path.join(self.root, "geheim.txt"), "w", encoding="utf-8") as handle:
            handle.write("streng geheim")

        patcher = patch.object(app_roots, "MODULES_DIR", self.modules)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _write(self, relative, content, mode="w"):
        path = os.path.join(self.modules, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode) as handle:
            handle.write(content)
        return path

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _get(self, app_id, path=None):
        query = f"?path={path}" if path is not None else ""
        return self.client.get(f"/api/v2/apps/{app_id}/files/{query}")

    # -- permissions -------------------------------------------------------

    def test_anonymous_is_refused(self):
        self.assertEqual(self._get("nextcloud").status_code, 403)

    def test_a_plain_user_is_refused(self):
        """These are the shell scripts that run as root during installation."""
        self._login(admin=False)
        self.assertEqual(self._get("nextcloud").status_code, 403)

    # -- listing -----------------------------------------------------------

    def test_lists_files_including_subfolders(self):
        self._login()
        payload = self._get("nextcloud").json()
        paths = sorted(f["path"] for f in payload["files"])

        self.assertEqual(
            paths,
            ["nextcloud.conf", "setup_nextcloud.sh", "signals/on_user_created_or_updated.sh"],
        )

    def test_reports_the_executable_bit(self):
        self._login()
        script = os.path.join(self.modules, "nextcloud", "setup_nextcloud.sh")
        os.chmod(script, 0o755)

        files = {f["path"]: f for f in self._get("nextcloud").json()["files"]}

        self.assertTrue(files["setup_nextcloud.sh"]["executable"])
        self.assertFalse(files["nextcloud.conf"]["executable"])

    # -- reading -----------------------------------------------------------

    def test_reads_a_text_file(self):
        self._login()
        payload = self._get("nextcloud", "setup_nextcloud.sh").json()

        self.assertFalse(payload["binary"])
        self.assertIn("echo hallo", payload["content"])

    def test_a_binary_file_is_reported_rather_than_mangled(self):
        self._login()
        self._write("nextcloud/icon.png", b"\x89PNG\r\n\x1a\n\xff\xfe", mode="wb")

        payload = self._get("nextcloud", "icon.png").json()

        self.assertTrue(payload["binary"])
        self.assertEqual(payload["content"], "")

    def test_an_oversized_file_is_not_sent_inline(self):
        self._login()
        self._write("nextcloud/gross.log", "x" * (app_roots.MAX_INLINE_BYTES + 1))

        payload = self._get("nextcloud", "gross.log").json()

        self.assertTrue(payload["truncated"])
        self.assertEqual(payload["content"], "")

    # -- containment -------------------------------------------------------

    def test_traversal_out_of_the_app_is_refused(self):
        self._login()
        for attempt in [
            "../../geheim.txt",
            "../samba_dc/samba.conf",
            "signals/../../samba_dc/samba.conf",
            "/etc/passwd",
        ]:
            with self.subTest(attempt=attempt):
                response = self._get("nextcloud", attempt)
                self.assertEqual(response.status_code, 404)
                self.assertNotIn("geheim", response.content.decode())

    def test_an_invalid_app_id_is_refused(self):
        self._login()
        for app_id in ["..", "NEXTCLOUD", "next cloud", "gibtesnicht"]:
            with self.subTest(app_id=app_id):
                self.assertEqual(self._get(app_id).status_code, 404)

    def test_a_symlink_pointing_outside_is_not_listed(self):
        self._login()
        os.symlink(
            os.path.join(self.root, "geheim.txt"),
            os.path.join(self.modules, "nextcloud", "durchgriff.txt"),
        )

        listing = self._get("nextcloud").json()
        self.assertNotIn("durchgriff.txt", [f["path"] for f in listing["files"]])

        response = self._get("nextcloud", "durchgriff.txt")
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("geheim", response.content.decode())

    def test_an_app_directory_symlinked_outside_is_refused(self):
        """Otherwise a module could be pointed at /etc and read through."""
        self._login()
        outside = os.path.join(self.root, "aussen")
        os.makedirs(outside)
        with open(os.path.join(outside, "beute.conf"), "w", encoding="utf-8") as handle:
            handle.write("geheim")
        os.symlink(outside, os.path.join(self.modules, "durchgriff"))

        self.assertEqual(self._get("durchgriff").status_code, 404)

    def test_a_symlinked_modules_directory_still_works(self):
        """The development setup symlinks the whole modules tree onto the Mac.
        Resolving only one side of the comparison would reject every path."""
        self._login()
        real = os.path.join(self.root, "echte-module")
        os.makedirs(os.path.join(real, "verlinkt"))
        with open(os.path.join(real, "verlinkt", "verlinkt.conf"), "w", encoding="utf-8") as h:
            h.write('id="verlinkt"')

        link = os.path.join(self.root, "modul-link")
        os.symlink(real, link)

        with patch.object(app_roots, "MODULES_DIR", link):
            payload = self._get("verlinkt").json()

        self.assertEqual([f["path"] for f in payload["files"]], ["verlinkt.conf"])
