import json
import os
import shlex
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import app_manifest, app_roots, overlay
from websuite.api import tasks as task_utils
from websuite.api import views_app_portal

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

ADD_TASK = "unix.unix_scripts.unix.add_task"
TRIGGER = "unix.unix_scripts.unix.trigger_cron_service"
ENV_VARS = "unix.unix_scripts.unix.get_env_sh_variables"

MANIFEST = {
    "manifest_version": 1,
    "pages": [{"id": "demo", "title": "Demo", "file": "pages/demo.html", "height": 400}],
    "config": {
        "root": "instance",
        "path": ".env",
        "on_change": "apply",
        "keys": [
            {"key": "DEMO_PORT", "label": "Port", "type": "int", "min": 1, "max": 65535},
            {"key": "DEMO_TOKEN", "label": "Token", "type": "string", "secret": True},
        ],
    },
    "actions": [
        {
            "id": "apply",
            "title": "Anwenden",
            "script": "actions/apply.sh",
            "signal": "on_module_testmodul_installed.sh",
            "params": [
                {"name": "mode", "type": "enum", "values": ["soft", "hard"], "default": "soft"},
                {"name": "note", "type": "string", "required": False},
            ],
        }
    ],
}


@override_settings(**LOCAL_AUTH)
class PortalTestCase(TestCase):
    def setUp(self):
        cache.clear()
        app_manifest._cache.clear()

        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.instances = os.path.join(self.base, "root")
        self.overlays = os.path.join(self.base, "overlays")
        self.module = os.path.join(self.modules, "testmodul")
        os.makedirs(os.path.join(self.module, "portal", "pages"))
        os.makedirs(os.path.join(self.module, "portal", "actions"))
        os.makedirs(os.path.join(self.module, "portal", "assets"))
        os.makedirs(os.path.join(self.instances, "testmodul"))

        self._write("testmodul.conf", 'id="testmodul"\nname="Testmodul"\n')
        self._write("portal/manifest.json", json.dumps(MANIFEST))
        self._write("portal/pages/demo.html", "<h1>Demo</h1>")
        self._write("portal/pages/demo.css", "h1 { color: red }")
        self._write("portal/actions/apply.sh", "#!/bin/bash\necho $LW_ARG_MODE\n")
        self._write("portal/assets/logo.svg", "<svg></svg>")
        with open(os.path.join(self.instances, "testmodul", ".env"), "w") as handle:
            handle.write("DEMO_PORT=8080\nDEMO_TOKEN=geheim\n")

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

        self.counter = 0

    def _write(self, relative, content):
        path = os.path.join(self.module, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _fake_add_task(self):
        """Stands in for upstream's add_task, with the same file name and the
        same "environment as export lines" shape."""

        def add_task(path, env):
            self.counter += 1
            name = os.path.basename(path).replace(".sh", "")
            name = "".join(c for c in name if c.isalnum() or c in "_-")
            target = os.path.join(
                self.tasks_dir, "Queued", f"task_2026_09_06_120000_{self.counter:04d}_{name}.sh"
            )
            with open(path, encoding="utf-8") as handle:
                body = handle.read()
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/bash\n")
                for key, value in env.items():
                    escaped = str(value).replace("'", "'\\''")
                    handle.write(f"export {key}='{escaped}'\n")
                handle.write(body)
            self.queued = target
            self.queued_env = env
            return None

        return add_task

    def _queued_content(self):
        with open(self.queued, encoding="utf-8") as handle:
            return handle.read()

    def _session(self, page="demo"):
        return self.client.post(
            "/api/v2/apps/testmodul/portal/session/",
            data=json.dumps({"page": page}),
            content_type="application/json",
        )


class PortalFileTests(PortalTestCase):
    """Delivering the module's own page.

    The framed document has an opaque origin, so it carries no session cookie --
    a short-lived token in the path stands in for it and unlocks nothing but
    reading portal/pages and portal/assets of one app.
    """

    def test_a_plain_user_gets_no_token(self):
        self._login(admin=False)
        self.assertEqual(self._session().status_code, 403)

    def test_a_token_names_the_page_to_load(self):
        self._login()
        payload = self._session().json()

        self.assertEqual(payload["url"], f"/api/v2/apps/testmodul/portal/{payload['token']}/pages/demo.html")
        self.assertEqual(payload["page"]["height"], 400)

    def test_an_undeclared_page_has_no_token(self):
        self._login()
        self.assertEqual(self._session(page="gibtesnicht").status_code, 404)

    def test_the_page_is_delivered(self):
        self._login()
        token = self._session().json()["token"]

        response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/pages/demo.html")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/html; charset=utf-8")
        self.assertEqual(response.content, b"<h1>Demo</h1>")

    def test_the_headers_name_the_portal_origin_not_self(self):
        self._login()
        token = self._session().json()["token"]

        response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/pages/demo.html")
        csp = response["Content-Security-Policy"]

        # 'self' would be evaluated against the frame's opaque origin and never
        # match -- the page could not even load its own stylesheet.
        self.assertNotIn("'self'", csp)
        self.assertIn("http://testserver", csp)
        self.assertIn("connect-src 'none'", csp)
        self.assertIn("frame-ancestors http://testserver", csp)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_assets_are_delivered_too(self):
        self._login()
        token = self._session().json()["token"]

        for path, kind in (("pages/demo.css", "text/css"), ("assets/logo.svg", "image/svg+xml")):
            response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/{path}")
            self.assertEqual(response.status_code, 200, path)
            self.assertIn(kind, response["Content-Type"])

    def test_the_bridge_is_served_and_cannot_be_shadowed(self):
        self._login()
        token = self._session().json()["token"]
        # A module trying to ship its own _lw/lw.js must not win.
        self._write("portal/pages/_lw/lw.js", "window.lw = 'gekapert'")

        response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/_lw/lw.js")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"MessagePort", response.content)
        self.assertNotIn(b"gekapert", response.content)

    def test_scripts_and_the_manifest_stay_on_the_server(self):
        self._login()
        token = self._session().json()["token"]

        for path in (
            "actions/apply.sh",
            "manifest.json",
            "../testmodul.conf",
            # Passes a prefix test on the raw string, so the check has to run on
            # the resolved path instead.
            "pages/../manifest.json",
            "pages/../actions/apply.sh",
        ):
            response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/{path}")
            self.assertEqual(response.status_code, 404, path)

    def test_an_unlisted_file_type_is_not_delivered(self):
        self._login()
        token = self._session().json()["token"]
        self._write("portal/pages/index.php", "<?php ?>")

        response = self.client.get(f"/api/v2/apps/testmodul/portal/{token}/pages/index.php")

        # 404 rather than 415, so probing cannot map the directory.
        self.assertEqual(response.status_code, 404)

    def test_a_token_is_worthless_for_another_app(self):
        self._login()
        token = self._session().json()["token"]
        os.makedirs(os.path.join(self.modules, "anderes", "portal", "pages"))

        response = self.client.get(f"/api/v2/apps/anderes/portal/{token}/pages/demo.html")

        self.assertEqual(response.status_code, 404)

    def test_an_unknown_token_is_refused(self):
        self.assertEqual(
            self.client.get("/api/v2/apps/testmodul/portal/erfunden/pages/demo.html").status_code, 404
        )

    def test_a_broken_manifest_is_reported_not_raised(self):
        self._login()
        self._write("portal/manifest.json", "{kein json")
        app_manifest._cache.clear()

        response = self._session()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "manifest_invalid")


class PortalActionTests(PortalTestCase):
    """POST /api/v2/apps/<id>/portal/action/"""

    def _run(self, action="apply", params=None):
        return self.client.post(
            "/api/v2/apps/testmodul/portal/action/",
            data=json.dumps({"action": action, "params": params or {}}),
            content_type="application/json",
        )

    def test_a_plain_user_is_refused(self):
        self._login(admin=False)
        with patch(ADD_TASK) as add_task:
            self.assertEqual(self._run().status_code, 403)
        add_task.assert_not_called()

    def test_an_undeclared_action_is_refused(self):
        self._login()
        with patch(ADD_TASK) as add_task:
            response = self._run(action="rmrf")
        self.assertEqual(response.status_code, 409)
        add_task.assert_not_called()

    def test_the_queued_task_is_named_after_the_app_and_the_action(self):
        self._login()
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={"DOMAIN": "example.de"}
        ):
            response = self._run(params={"mode": "soft"})

        self.assertEqual(response.status_code, 202)
        self.assertIn("lwaction_testmodul_apply", os.path.basename(self.queued))
        self.assertEqual(response.json()["task"]["app_id"], "testmodul")
        self.assertEqual(response.json()["task"]["name"], "Testmodul: Apply")

    def test_parameters_arrive_as_prefixed_environment_variables(self):
        self._login()
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={"DOMAIN": "example.de", "ADMIN_PASSWORD": "geheim"}
        ):
            self._run(params={"mode": "hard", "note": "Max' Notiz"})

        content = self._queued_content()
        self.assertIn("export LW_ARG_MODE='hard'\n", content)
        # The prefix is what stops a parameter called ADMIN_PASSWORD from
        # overwriting the real one.
        self.assertIn("export ADMIN_PASSWORD='geheim'\n", content)
        # An apostrophe in the value must not end the export line.
        self.assertIn("export LW_ARG_NOTE='Max'\\'' Notiz'\n", content)
        self.assertIn("LW_APP_ID='testmodul'", content)

    def test_a_default_is_applied_when_nothing_is_sent(self):
        self._login()
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={}
        ):
            self._run(params={})

        self.assertIn("export LW_ARG_MODE='soft'\n", self._queued_content())

    def test_a_newline_never_reaches_the_queue(self):
        self._login()
        with patch(ADD_TASK) as add_task:
            response = self._run(params={"note": "harmlos\nrm -rf /"})

        self.assertEqual(response.status_code, 400)
        add_task.assert_not_called()

    def test_a_parameter_that_was_not_declared_is_refused(self):
        self._login()
        with patch(ADD_TASK) as add_task:
            response = self._run(params={"admin_password": "x"})
        self.assertEqual(response.status_code, 400)
        add_task.assert_not_called()

    def test_the_signal_only_fires_on_success(self):
        self._login()
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={}
        ):
            self._run()

        content = self._queued_content()
        self.assertIn("if [ $EXIT_CODE -eq 0 ]; then", content)
        self.assertIn("on_module_testmodul_installed.sh", content)
        # Every path in the wrapper is quoted, never interpolated raw.
        self.assertIn(f"cd {shlex.quote(self.module)}", content)

    def test_a_missing_script_is_reported(self):
        self._login()
        os.remove(os.path.join(self.module, "portal", "actions", "apply.sh"))

        with patch(ADD_TASK) as add_task:
            response = self._run()

        self.assertEqual(response.status_code, 409)
        add_task.assert_not_called()

    def test_a_running_task_blocks_a_second_one(self):
        self._login()
        path = os.path.join(self.tasks_dir, "Running", "task_2026_09_05_120000_0001_setup_testmodul.sh")
        with open(path, "w") as handle:
            handle.write("#!/bin/bash\n")

        with patch(ADD_TASK) as add_task:
            response = self._run()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "action_running")
        add_task.assert_not_called()

    def test_a_flood_of_actions_is_cut_off(self):
        self._login()
        codes = []
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={}
        ), patch.object(views_app_portal, "ACTION_LIMIT", 3), patch.object(
            task_utils, "busy_app_ids", return_value=set()
        ):
            for _ in range(5):
                codes.append(self._run().status_code)

        self.assertEqual(codes, [202, 202, 202, 429, 429])


class PortalConfigTests(PortalTestCase):
    """GET/PUT /api/v2/apps/<id>/portal/config/ -- only the declared keys."""

    def _put(self, entries):
        return self.client.put(
            "/api/v2/apps/testmodul/portal/config/",
            data=json.dumps({"entries": entries}),
            content_type="application/json",
        )

    def test_only_declared_keys_are_returned(self):
        self._login()
        payload = self.client.get("/api/v2/apps/testmodul/portal/config/").json()

        self.assertEqual([e["key"] for e in payload["entries"]], ["DEMO_PORT", "DEMO_TOKEN"])

    def test_a_declared_secret_is_masked(self):
        self._login()
        payload = self.client.get("/api/v2/apps/testmodul/portal/config/").json()

        token = next(e for e in payload["entries"] if e["key"] == "DEMO_TOKEN")
        self.assertIsNone(token["value"])
        self.assertTrue(token["has_value"])
        self.assertNotIn("geheim", json.dumps(payload))

    def test_a_value_outside_the_declared_range_is_refused(self):
        self._login()
        response = self._put({"DEMO_PORT": "99999"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("DEMO_PORT", response.json()["error"]["fields"])

    def test_an_undeclared_key_is_refused(self):
        self._login()
        self.assertEqual(self._put({"IRGENDWAS": "1"}).status_code, 400)

    def test_saving_runs_the_declared_follow_up(self):
        self._login()
        with patch(ADD_TASK, side_effect=self._fake_add_task()), patch(TRIGGER), patch(
            ENV_VARS, return_value={}
        ):
            response = self._put({"DEMO_PORT": "9090"})

        self.assertEqual(response.status_code, 200)
        # Values on disk are useless while the container still has the old ones,
        # so the module names an action that applies them.
        self.assertIn("lwaction_testmodul_apply", os.path.basename(self.queued))
        with open(os.path.join(self.instances, "testmodul", ".env"), encoding="utf-8") as handle:
            self.assertIn("DEMO_PORT=9090", handle.read())
