import json
import os
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings

from websuite.api import app_health, app_roots, views_app_health

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"


def ps_line(name, state, status="", working_dir=""):
    labels = f"com.docker.compose.project.working_dir={working_dir}" if working_dir else ""
    return json.dumps({"Names": name, "State": state, "Status": status, "Labels": labels})


def fake_run(docker_lines=None, units=None):
    """subprocess.run as docker and systemctl would answer."""

    def run(args, **kwargs):
        if args[0] == "docker":
            if docker_lines is None:
                raise FileNotFoundError("docker")
            out = "\n".join(docker_lines) + "\n"
        else:
            out = "\n".join((units or {}).get(unit, "inactive") for unit in args[2:]) + "\n"
        return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")

    return run


def app(app_id, installed=True, last_success=None):
    last = None if last_success is None else {"success": last_success}
    return {"id": app_id, "installed": installed, "last_task": last}


class EvaluateTests(SimpleTestCase):
    def _evaluate(self, apps, docker_lines=None, units=None, compose_dirs=None):
        with patch.object(app_health.subprocess, "run", fake_run(docker_lines, units)):
            return app_health.evaluate(apps, compose_dirs or {})

    def test_all_compose_containers_up_is_running(self):
        lines = [
            ps_line("matrix-synapse-1", "running", "Up 2 hours", "/root/matrix"),
            ps_line("matrix-db-1", "running", "Up 2 hours (healthy)", "/root/matrix"),
        ]
        result = self._evaluate([app("matrix")], lines, compose_dirs={"matrix": "/root/matrix"})

        self.assertEqual(result["matrix"]["health"], "running")
        self.assertEqual(len(result["matrix"]["detail"]), 2)

    def test_one_container_down_is_degraded(self):
        lines = [
            ps_line("a-1", "running", "Up", "/root/a"),
            ps_line("a-2", "exited", "Exited (1) 3 minutes ago", "/root/a"),
        ]
        result = self._evaluate([app("a")], lines, compose_dirs={"a": "/root/a"})
        self.assertEqual(result["a"]["health"], "degraded")

    def test_unhealthy_counts_as_trouble(self):
        lines = [ps_line("a-1", "running", "Up 5 minutes (unhealthy)", "/root/a")]
        result = self._evaluate([app("a")], lines, compose_dirs={"a": "/root/a"})
        self.assertEqual(result["a"]["health"], "degraded")

    def test_everything_down_is_stopped(self):
        lines = [ps_line("a-1", "exited", "Exited (0)", "/root/a")]
        result = self._evaluate([app("a")], lines, compose_dirs={"a": "/root/a"})
        self.assertEqual(result["a"]["health"], "stopped")

    def test_everything_down_after_a_failed_action_is_failed(self):
        lines = [ps_line("a-1", "exited", "Exited (1)", "/root/a")]
        result = self._evaluate(
            [app("a", last_success=False)], lines, compose_dirs={"a": "/root/a"}
        )
        self.assertEqual(result["a"]["health"], "failed")

    def test_containers_of_other_apps_are_not_counted(self):
        lines = [
            ps_line("a-1", "running", "Up", "/root/a"),
            ps_line("b-1", "exited", "Exited", "/root/b"),
        ]
        result = self._evaluate([app("a")], lines, compose_dirs={"a": "/root/a"})
        self.assertEqual(result["a"]["health"], "running")

    def test_docker_run_containers_are_matched_by_name(self):
        lines = [ps_line("collabora", "running", "Up 1 day")]
        result = self._evaluate([app("collabora")], lines)
        self.assertEqual(result["collabora"]["health"], "running")

    def test_native_modules_ask_systemd(self):
        result = self._evaluate(
            [app("mail")], [], units={"postfix": "active", "dovecot": "failed"}
        )
        self.assertEqual(result["mail"]["health"], "degraded")
        self.assertEqual(
            [d["name"] for d in result["mail"]["detail"]], ["postfix", "dovecot"]
        )

    def test_without_docker_a_docker_app_is_unknown(self):
        result = self._evaluate([app("a")], None, compose_dirs={"a": "/root/a"})
        self.assertEqual(result["a"]["health"], "unknown")

    def test_an_app_without_containers_or_units_is_unknown(self):
        result = self._evaluate([app("xfce")], [])
        self.assertEqual(result["xfce"]["health"], "unknown")

    def test_apps_that_are_not_installed_get_no_entry(self):
        result = self._evaluate([app("a", installed=False)], [])
        self.assertEqual(result, {})


class HostToAppTests(SimpleTestCase):
    def setUp(self):
        self.modules_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.modules_dir, True)
        for app_id in ("nextcloud", "matrix"):
            os.makedirs(os.path.join(self.modules_dir, app_id))
        patcher = patch.object(app_roots, "MODULES_DIR", self.modules_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_each_label_maps_to_its_app(self):
        confs = {"nextcloud": {"url": "cloud"}, "matrix": {"url": "matrix,element"}}
        hosts = app_health.host_to_app("firma.de", lambda app_id: confs.get(app_id, {}))

        self.assertEqual(
            hosts,
            {"cloud.firma.de": "nextcloud", "matrix.firma.de": "matrix", "element.firma.de": "matrix"},
        )

    def test_without_a_domain_nothing_matches(self):
        self.assertEqual(app_health.host_to_app("", lambda app_id: {"url": "cloud"}), {})


@override_settings(**LOCAL_AUTH)
class HealthEndpointTests(TestCase):
    def setUp(self):
        cache.delete(views_app_health.HEALTH_CACHE_KEY)
        self.addCleanup(cache.delete, views_app_health.HEALTH_CACHE_KEY)

    def _login(self):
        get_user_model().objects.create_user(username="max", password=PASSWORD)
        self.client.login(username="max", password=PASSWORD)

    def test_anonymous_is_refused(self):
        self.assertEqual(self.client.get("/api/v2/apps/health/").status_code, 403)

    def test_a_signed_in_user_gets_the_states_and_they_are_cached(self):
        self._login()
        answer = {"matrix": {"health": "running", "detail": []}}
        with patch.object(
            views_app_health, "_collect_apps", return_value=([app("matrix")], None, None)
        ), patch.object(views_app_health, "_compose_dirs", return_value={}), patch.object(
            app_health, "evaluate", return_value=answer
        ) as evaluate:
            first = self.client.get("/api/v2/apps/health/")
            second = self.client.get("/api/v2/apps/health/")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), {"apps": answer})
        self.assertEqual(second.json(), {"apps": answer})
        evaluate.assert_called_once()
