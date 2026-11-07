import json
import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import app_manifest, app_roots, envfile, overlay
from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

ENV = (
    "# Port des Webservers\n"
    "HTTP_PORT=30323\n"
    "\n"
    "export JWT_APP_SECRET='geheim'\n"
    'PUBLIC_URL="https://meet.example.de"  # kommentar\n'
)


class EnvFileTests(TestCase):
    """The parser has to hand the file back byte for byte; everything else
    would rewrite a file that setup scripts append to with echo."""

    def test_a_file_survives_a_round_trip(self):
        self.assertEqual(envfile.render(envfile.parse_env(ENV)), ENV)

    def test_only_the_changed_value_moves(self):
        lines, unknown = envfile.apply_values(envfile.parse_env(ENV), {"HTTP_PORT": "30324"})

        self.assertEqual(unknown, [])
        result = envfile.render(lines)
        self.assertIn("# Port des Webservers\nHTTP_PORT=30324\n", result)
        self.assertIn("export JWT_APP_SECRET='geheim'\n", result)
        self.assertIn('PUBLIC_URL="https://meet.example.de"  # kommentar\n', result)

    def test_windows_line_endings_stay(self):
        lines, _unknown = envfile.apply_values(envfile.parse_env("A=1\r\nB=2\r\n"), {"A": "3"})
        self.assertEqual(envfile.render(lines), "A=3\r\nB=2\r\n")

    def test_a_value_with_spaces_is_quoted(self):
        lines, _unknown = envfile.apply_values(envfile.parse_env("NAME=\n"), {"NAME": "Erika M"})
        self.assertEqual(envfile.render(lines), "NAME='Erika M'\n")

    def test_a_dollar_sign_is_not_left_expandable(self):
        lines, _unknown = envfile.apply_values(envfile.parse_env("A=\n"), {"A": "$HOME"})
        # Single quotes: nothing inside is expanded when the file is sourced.
        self.assertEqual(envfile.render(lines), "A='$HOME'\n")

    def test_an_unknown_key_is_reported_not_invented(self):
        lines, unknown = envfile.apply_values(envfile.parse_env("A=1\n"), {"B": "2"})
        self.assertEqual(unknown, ["B"])
        self.assertEqual(envfile.render(lines), "A=1\n")

    def test_lines_that_are_not_assignments_are_preserved(self):
        text = "kaputte zeile\nA=1\n"
        self.assertEqual(envfile.render(envfile.parse_env(text)), text)

    def test_the_comment_above_a_key_belongs_to_it(self):
        entries = envfile.entries_of(envfile.parse_env(ENV))
        self.assertEqual(entries[0]["comment"], "# Port des Webservers")
        self.assertIsNone(entries[1]["comment"])


@override_settings(**LOCAL_AUTH)
class AppEnvEndpointTests(TestCase):
    """GET/PUT /api/v2/apps/<id>/env/"""

    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.instances = os.path.join(self.base, "root")
        self.overlays = os.path.join(self.base, "overlays")
        os.makedirs(os.path.join(self.modules, "jitsi"))
        os.makedirs(os.path.join(self.instances, "jitsi"))
        self._module("jitsi/jitsi.conf", 'id="jitsi"\n')
        self._instance(".env", ENV)

        self.tasks_dir = os.path.join(self.base, "tasks")
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))

        app_manifest._cache.clear()
        for patcher in (
            patch.object(app_roots, "MODULES_DIR", self.modules),
            patch.object(app_roots, "INSTANCE_DIR", self.instances),
            patch.object(overlay, "OVERLAY_DIR", self.overlays),
            patch.object(task_utils, "TASKS_DIR", self.tasks_dir),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _module(self, relative, content):
        path = os.path.join(self.modules, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    def _instance(self, relative, content):
        path = os.path.join(self.instances, "jitsi", relative)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    def _read_instance(self, relative=".env"):
        with open(os.path.join(self.instances, "jitsi", relative), encoding="utf-8") as handle:
            return handle.read()

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _put(self, entries, app_id="jitsi"):
        return self.client.put(
            f"/api/v2/apps/{app_id}/env/",
            data=json.dumps({"entries": entries}),
            content_type="application/json",
        )

    def test_a_plain_user_is_refused(self):
        self._login(admin=False)
        self.assertEqual(self.client.get("/api/v2/apps/jitsi/env/").status_code, 403)

    def test_the_instance_env_is_found(self):
        self._login()
        payload = self.client.get("/api/v2/apps/jitsi/env/").json()

        self.assertEqual(payload["source"], "instance")
        self.assertEqual(payload["path"], ".env")
        self.assertEqual([e["key"] for e in payload["entries"]], ["HTTP_PORT", "JWT_APP_SECRET", "PUBLIC_URL"])

    def test_a_secret_never_leaves_the_server(self):
        self._login()
        payload = self.client.get("/api/v2/apps/jitsi/env/").json()
        secret = next(e for e in payload["entries"] if e["key"] == "JWT_APP_SECRET")

        self.assertTrue(secret["secret"])
        self.assertIsNone(secret["value"])
        self.assertTrue(secret["has_value"])
        self.assertNotIn("geheim", json.dumps(payload))

    def test_saving_keeps_comments_and_order(self):
        self._login()
        response = self._put([{"key": "HTTP_PORT", "value": "30324"}])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self._read_instance(),
            ENV.replace("HTTP_PORT=30323", "HTTP_PORT=30324"),
        )

    def test_an_empty_secret_keeps_the_stored_one(self):
        self._login()
        self._put([{"key": "JWT_APP_SECRET", "value": ""}])

        self.assertIn("JWT_APP_SECRET='geheim'", self._read_instance())

    def test_a_new_secret_replaces_it(self):
        self._login()
        self._put([{"key": "JWT_APP_SECRET", "value": "neu"}])

        self.assertIn("JWT_APP_SECRET='neu'", self._read_instance())

    def test_a_file_with_a_secret_is_not_world_readable(self):
        self._login()
        self._put([{"key": "HTTP_PORT", "value": "30324"}])

        mode = os.stat(os.path.join(self.instances, "jitsi", ".env")).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_an_unknown_key_is_refused(self):
        self._login()
        response = self._put([{"key": "GIBTESNICHT", "value": "1"}])

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "env_key_unknown")
        self.assertEqual(self._read_instance(), ENV)

    def test_a_newline_in_a_value_is_refused(self):
        self._login()
        # Would otherwise end the "export KEY='...'" line the queue script is
        # built from and start a new statement.
        response = self._put([{"key": "HTTP_PORT", "value": "1\nrm -rf /"}])

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self._read_instance(), ENV)

    def test_saving_is_blocked_while_a_task_runs(self):
        self._login()
        path = os.path.join(self.tasks_dir, "Queued", "task_2026_09_05_120000_0001_setup_jitsi.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        response = self._put([{"key": "HTTP_PORT", "value": "30324"}])

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self._read_instance(), ENV)

    def test_before_installation_the_module_template_is_used(self):
        self._login()
        shutil.rmtree(os.path.join(self.instances, "jitsi"))
        self._module("jitsi/env.example", "HTTP_PORT=8000\n")

        payload = self.client.get("/api/v2/apps/jitsi/env/").json()

        self.assertEqual(payload["source"], "template")
        self.assertEqual(payload["root"], "module")

    def test_editing_the_template_is_recorded_in_the_overlay(self):
        self._login()
        shutil.rmtree(os.path.join(self.instances, "jitsi"))
        self._module("jitsi/env.example", "HTTP_PORT=8000\n")

        self._put([{"key": "HTTP_PORT", "value": "8080"}])

        self.assertEqual(overlay.changed_files("jitsi"), ["env.example"])
        self.assertEqual(overlay.original("jitsi", "env.example").decode(), "HTTP_PORT=8000\n")

    def test_an_app_without_any_settings_file_says_so(self):
        self._login()
        shutil.rmtree(os.path.join(self.instances, "jitsi"))

        self.assertEqual(self.client.get("/api/v2/apps/jitsi/env/").status_code, 404)
