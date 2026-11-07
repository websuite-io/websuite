import json
import os
import shutil
import stat
import tempfile
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import setup

GOOD_PASSWORD = "Sicher-2026!"
SERVER_IP = "192.168.1.20"

FULL = {
    "language": "de",
    "apps": ["nextcloud", "matrix"],
    "office": "collabora",
    "access": "local",
}


class SetupTestCase(TestCase):
    """Points every path in setup.py into a temp directory."""

    def setUp(self):
        cache.clear()
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        state = os.path.join(self.tmp, "state")
        modules = os.path.join(self.tmp, "modules")
        os.makedirs(state)
        for app, ram, url in [("nextcloud", 500, "cloud"), ("matrix", 250, "matrix,element"), ("collabora", 500, "office")]:
            os.makedirs(os.path.join(modules, app))
            with open(os.path.join(modules, app, f"{app}.conf"), "w") as handle:
                handle.write(f'id="{app}"\nram_mb="{ram}"\nroot_disk_space_mb="3000"\nurl="{url}"\n')
        self.script = os.path.join(self.tmp, "install.sh")
        with open(self.script, "w") as handle:
            handle.write("echo hi\n")

        paths = {
            "STATE_DIR": state,
            "FLAG_FILE": os.path.join(state, "installation_running"),
            "CODE_FILE": os.path.join(state, "code"),
            "RUN_FILE": os.path.join(state, "run.json"),
            "RUN_ENV_FILE": os.path.join(state, "run.env"),
            "LOG_FILE": os.path.join(state, "setup.log"),
            "ENV_FILE": os.path.join(self.tmp, "etc", "libre-workspace.env"),
            "PORTAL_CONF": os.path.join(self.tmp, "etc", "portal.conf"),
            "ISSUE_FILE": os.path.join(self.tmp, "issue.d", "websuite-setup.issue"),
            "MODULES_DIR": modules,
            "GENERAL_DIR": self.tmp,
            "INSTALL_SCRIPT": self.script,
        }
        for name, value in paths.items():
            patcher = patch.object(setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for target, value in [("server_ip", SERVER_IP), ("_internet", True)]:
            patcher = patch.object(setup, target, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Default: no systemd-run, so starting goes through Popen (see UnitStartTests).
        which = patch.object(setup.shutil, "which", return_value=None)
        which.start()
        self.addCleanup(which.stop)
        env = patch.dict(os.environ, {"WEBSUITE_SETUP_DRY_RUN": ""})
        env.start()
        self.addCleanup(env.stop)

    def verify(self):
        code = setup.get_code()
        response = self.client.post("/api/v2/setup/verify-code/", {"code": code}, content_type="application/json")
        self.assertEqual(response.status_code, 200)

    def start(self, data=None, password=GOOD_PASSWORD):
        payload = dict(data or FULL)
        payload["password"] = password
        return self.client.post("/api/v2/setup/start/", payload, content_type="application/json")


@override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
class CodeTests(SetupTestCase):
    def test_code_is_six_digits_and_root_only(self):
        code = setup.get_code()

        self.assertRegex(code, r"^\d{6}$")
        self.assertEqual(stat.S_IMODE(os.stat(setup.CODE_FILE).st_mode), 0o600)
        self.assertEqual(setup.get_code(), code, "the code must stay the same between requests")

    def test_code_is_written_to_the_console_prompt(self):
        code = setup.get_code()

        with open(setup.ISSUE_FILE) as handle:
            self.assertIn(code, handle.read())

    def test_only_the_local_kiosk_gets_the_code(self):
        remote = self.client.get("/api/v2/setup/state/", HTTP_X_FORWARDED_FOR="192.168.1.50").json()
        local = self.client.get("/api/v2/setup/state/", HTTP_X_FORWARDED_FOR="127.0.0.1").json()

        self.assertIsNone(remote["code"])
        self.assertEqual(local["code"], setup.get_code())

    def test_wrong_code_is_rejected_and_rate_limited(self):
        setup.get_code()
        for _ in range(5):
            response = self.client.post("/api/v2/setup/verify-code/", {"code": "000000x"}, content_type="application/json")
            self.assertEqual(response.json()["error"]["code"], "code_invalid")

        response = self.client.post("/api/v2/setup/verify-code/", {"code": setup.get_code()}, content_type="application/json")
        self.assertEqual(response.status_code, 429)

    def test_steps_need_the_code(self):
        response = self.start()

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "code_required")


@override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
class ValidationTests(SetupTestCase):
    def test_domain_is_normalized(self):
        self.assertEqual(setup.normalize_domain(" https://Cloud.Example.ORG/path "), "cloud.example.org")
        self.assertEqual(setup.normalize_domain("example.org."), "example.org")

    def test_domain_errors(self):
        self.assertIsNone(setup.domain_error("example.org"))
        self.assertEqual(setup.domain_error(""), "domain_required")
        self.assertEqual(setup.domain_error("localhost"), "domain_invalid")
        self.assertEqual(setup.domain_error("my_server.org"), "domain_invalid")
        self.assertEqual(setup.domain_error("192.168.1.2"), "domain_is_ip")
        self.assertEqual(setup.domain_error("example.verylongtldname"), "domain_tld_too_long")
        self.assertEqual(setup.domain_error("portal.example.org:23816"), "domain_invalid")
        self.assertIsNone(setup.domain_error("portal.example.org:23816", allow_port=True))

    def test_unknown_apps_are_rejected(self):
        with self.assertRaises(setup.SetupError) as ctx:
            setup.parse_config({"apps": ["nextcloud", "rm -rf"]})
        self.assertEqual(ctx.exception.fields["apps"], "apps_invalid")

    def test_office_needs_nextcloud(self):
        cfg = setup.parse_config({"apps": ["matrix"], "office": "collabora"})
        self.assertEqual(cfg.office, "")

    def test_no_apps_means_lite(self):
        cfg = setup.parse_config({"apps": [], "access": "local"})
        self.assertTrue(cfg.is_lite)
        self.assertEqual(cfg.access, "lite_port")
        self.assertEqual(cfg.root_domain, "int.de")

    def test_public_needs_a_real_domain(self):
        with self.assertRaises(setup.SetupError) as ctx:
            setup.parse_config({"apps": ["nextcloud"], "access": "public", "domain": "int.de"})
        self.assertEqual(ctx.exception.fields["domain"], "domain_reserved")

    def test_check_reports_fields_without_starting(self):
        self.verify()
        response = self.client.post(
            "/api/v2/setup/check/",
            {"apps": ["nextcloud"], "access": "public", "domain": "", "password": "kurz"},
            content_type="application/json",
        ).json()

        self.assertFalse(response["ok"])
        self.assertEqual(response["fields"]["domain"], "domain_required")
        self.assertEqual(response["fields"]["password"], "password_invalid")
        self.assertFalse(os.path.exists(setup.RUN_FILE))


@override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
class EnvironmentTests(SetupTestCase):
    def test_local_install_environment(self):
        cfg = setup.parse_config(FULL)
        env = setup.install_env(cfg, GOOD_PASSWORD, SERVER_IP)

        self.assertEqual(env["DOMAIN"], "int.de")
        self.assertEqual(env["LDAP_DC"], "dc=int,dc=de")
        self.assertEqual(env["SAMBA_DC"], "samba_dc")
        self.assertEqual(env["NEXTCLOUD"], "nextcloud")
        self.assertEqual(env["MATRIX"], "matrix")
        self.assertEqual(env["JITSI"], "")
        self.assertEqual(env["COLLABORA"], "collabora")
        self.assertEqual(env["ONLYOFFICE"], "")
        self.assertEqual(env["CUSTOM_ACCESS"], "")
        self.assertEqual(env["LANGUAGE_CODE"], "de")

    def test_public_domain_uses_upstream_shortening(self):
        cfg = setup.parse_config({"apps": ["nextcloud"], "access": "public", "domain": "meine-firma.example.org"})
        env = setup.install_env(cfg, GOOD_PASSWORD, SERVER_IP)

        from welcome.views import get_ldap_dc, get_shortend_domain

        self.assertEqual(env["DOMAIN"], "meine-firma.example.org")
        self.assertEqual(env["LDAP_DC"], get_ldap_dc("meine-firma.example.org"))
        self.assertEqual(env["SHORTEND_DOMAIN"], get_shortend_domain("meine-firma.example.org"))

    def test_portal_only_with_a_domain_uses_portal_and_websuite_subdomains(self):
        cfg = setup.parse_config({"apps": [], "access": "lite_domain", "domain": "https://Meine-Firma.de/"})
        env = setup.install_env(cfg, GOOD_PASSWORD, SERVER_IP)

        self.assertEqual(env["CUSTOM_ACCESS"], "portal.meine-firma.de")
        self.assertEqual(env["WEBSUITE_HOST"], "websuite.meine-firma.de")
        self.assertEqual(env["DOMAIN"], "int.de")

    def test_websuite_host_per_access(self):
        local = setup.install_env(setup.parse_config(FULL), GOOD_PASSWORD, SERVER_IP)
        public = setup.install_env(
            setup.parse_config({"apps": ["nextcloud"], "access": "public", "domain": "meine-firma.de"}),
            GOOD_PASSWORD,
            SERVER_IP,
        )
        port = setup.install_env(setup.parse_config({"apps": [], "access": "lite_port"}), GOOD_PASSWORD, SERVER_IP)

        self.assertEqual(local["WEBSUITE_HOST"], "websuite.int.de")
        self.assertEqual(public["WEBSUITE_HOST"], "websuite.meine-firma.de")
        self.assertEqual(port["WEBSUITE_HOST"], "")

    def test_lite_environment(self):
        port = setup.install_env(setup.parse_config({"apps": [], "access": "lite_port"}), GOOD_PASSWORD, SERVER_IP)
        domain = setup.install_env(
            setup.parse_config({"apps": [], "access": "lite_domain", "portal_domain": "portal.example.org"}),
            GOOD_PASSWORD,
            SERVER_IP,
        )

        self.assertEqual(port["CUSTOM_ACCESS"], ":23816")
        self.assertEqual(port["SAMBA_DC"], "")
        self.assertEqual(domain["CUSTOM_ACCESS"], "portal.example.org")


@override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
class StartTests(SetupTestCase):
    def _popen(self):
        process = MagicMock()
        process.pid = 4242
        patcher = patch.object(setup.subprocess, "Popen", return_value=process)
        popen = patcher.start()
        self.addCleanup(patcher.stop)
        return popen

    def test_start_writes_env_file_and_launches_install_sh(self):
        popen = self._popen()
        self.verify()

        response = self.start()

        self.assertEqual(response.status_code, 202)
        args, kwargs = popen.call_args
        self.assertEqual(args[0], ["/usr/bin/bash", self.script])
        self.assertEqual(kwargs["env"]["NEXTCLOUD"], "nextcloud")
        self.assertEqual(kwargs["env"]["ADMIN_PASSWORD"], GOOD_PASSWORD)
        with open(setup.ENV_FILE) as handle:
            content = handle.read()
        self.assertIn("export DOMAIN=int.de\n", content)
        self.assertIn(f"export ADMIN_PASSWORD='{GOOD_PASSWORD}'\n", content)
        self.assertEqual(stat.S_IMODE(os.stat(setup.ENV_FILE).st_mode), 0o600)

    def test_worker_environment_is_not_touched(self):
        self._popen()
        self.verify()

        self.start()

        self.assertNotIn("ADMIN_PASSWORD", os.environ)

    def test_password_is_not_stored_with_the_run(self):
        self._popen()
        self.verify()

        self.start()

        with open(setup.RUN_FILE) as handle:
            self.assertNotIn(GOOD_PASSWORD, handle.read())

    def test_weak_password_does_not_start(self):
        popen = self._popen()
        self.verify()

        response = self.start(password="password")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["fields"]["password"], "password_invalid")
        popen.assert_not_called()
        self.assertFalse(os.path.exists(setup.RUN_FILE))

    def test_quote_in_password_does_not_start(self):
        """Ein ' im Passwort braeche aus der Env-Datei aus, die install.sh als root sourct."""
        popen = self._popen()
        self.verify()

        response = self.start(password="Gut-Passw0rt'; touch /tmp/pwned #")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["fields"]["password"], "password_invalid")
        popen.assert_not_called()

    def test_env_file_refuses_quote(self):
        with self.assertRaises(ValueError):
            setup.write_env_file({"DOMAIN": "int.de", "IP": "10.0.0.1", "ADMIN_PASSWORD": "a'b",
                                  "LDAP_DC": "dc=int,dc=de", "LANGUAGE_CODE": "de"})

    def test_second_start_is_refused(self):
        popen = self._popen()
        self.verify()

        self.assertEqual(self.start().status_code, 202)
        response = self.start()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "already_started")
        self.assertEqual(popen.call_count, 1)

    def test_running_upstream_install_blocks_start(self):
        popen = self._popen()
        self.verify()
        open(setup.FLAG_FILE, "w").close()

        self.assertEqual(self.start().status_code, 409)
        popen.assert_not_called()

    def test_code_is_forgotten_after_start(self):
        self._popen()
        self.verify()
        code = setup.get_code()

        self.start()

        self.assertFalse(os.path.exists(setup.CODE_FILE))
        self.assertNotEqual(setup.get_code(), code)


@override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
class UnitStartTests(SetupTestCase):
    """With systemd the installation runs as its own unit, outside the portal."""

    def test_install_runs_as_transient_unit(self):
        self.verify()
        with patch.object(setup.shutil, "which", return_value="/usr/bin/systemd-run"), \
                patch.object(setup.subprocess, "run") as run, \
                patch.object(setup.subprocess, "Popen") as popen:
            response = self.start()

        self.assertEqual(response.status_code, 202)
        popen.assert_not_called()
        command = run.call_args_list[0].args[0]
        self.assertEqual(command[0], "systemd-run")
        self.assertIn("--unit=websuite-setup", command)
        self.assertIn(f"--property=StandardOutput=append:{setup.LOG_FILE}", command)
        self.assertNotIn(GOOD_PASSWORD, " ".join(command), "password must not be on the command line")
        with open(setup.RUN_ENV_FILE) as handle:
            content = handle.read()
        self.assertIn("export NEXTCLOUD=nextcloud", content)
        self.assertEqual(stat.S_IMODE(os.stat(setup.RUN_ENV_FILE).st_mode), 0o600)
        self.assertEqual(setup.read_run()["unit"], "websuite-setup")

    def test_progress_follows_the_unit(self):
        with open(setup.RUN_FILE, "w") as handle:
            json.dump({"steps": ["basics"], "unit": "websuite-setup", "config": {}, "domain": "int.de", "ip": SERVER_IP}, handle)
        open(setup.LOG_FILE, "w").write("Doing installations basics...\n")
        with patch.object(setup, "_unit_active", return_value=True):
            self.assertEqual(setup.progress(include_log=False)["status"], "running")
        with patch.object(setup, "_unit_active", return_value=False):
            self.assertEqual(setup.progress(include_log=False)["status"], "failed")

    def test_only_a_clear_answer_from_systemd_ends_the_run(self):
        """A timeout or error of systemctl under load is no failed setup (acceptance test v0.6)."""

        def answer(stdout, returncode=0):
            return MagicMock(stdout=stdout, returncode=returncode)

        cases = [
            (answer("active\n"), True),
            (answer("deactivating\n"), True),
            (answer("inactive\n"), False),
            (answer("failed\n"), False),
            (answer("", returncode=1), True),
            (setup.subprocess.TimeoutExpired("systemctl", 10), True),
        ]
        for result, expected in cases:
            with self.subTest(result=result), patch.object(setup.subprocess, "run", side_effect=[result]):
                self.assertEqual(setup._unit_active("websuite-setup"), expected)


class ProgressTests(SetupTestCase):
    def _run(self, log, alive=True, data=None):
        cfg = setup.parse_config(data or FULL)
        run = {
            "started_at": "2026-10-11T10:00:00+00:00",
            "config": cfg.as_dict(),
            "domain": "int.de",
            "custom_access": "",
            "ip": SERVER_IP,
            "steps": setup.planned_steps(cfg, "int.de"),
            "pid": 4242,
        }
        with open(setup.RUN_FILE, "w") as handle:
            json.dump(run, handle)
        with open(setup.LOG_FILE, "w") as handle:
            handle.write(log)
        patcher = patch.object(setup, "_alive", return_value=alive)
        patcher.start()
        self.addCleanup(patcher.stop)

    def states(self, payload):
        return {step["id"]: step["state"] for step in payload["steps"]}

    def test_planned_steps_follow_install_sh(self):
        cfg = setup.parse_config(FULL)
        self.assertEqual(
            setup.planned_steps(cfg, "int.de"),
            ["basics", "redis", "samba_dc", "https", "nextcloud", "collabora", "matrix", "finish", "websuite"],
        )

    def test_idle_without_a_run(self):
        self.assertEqual(setup.progress(include_log=False)["status"], "idle")

    def test_running_step_from_log_markers(self):
        self._run("Starting installation...\nDoing installations basics...\nSetting up redis...\nDoing samba dc installation...\n")

        payload = setup.progress(include_log=False)

        self.assertEqual(payload["status"], "running")
        self.assertEqual(payload["current"], "samba_dc")
        states = self.states(payload)
        self.assertEqual(states["basics"], "done")
        self.assertEqual(states["samba_dc"], "running")
        self.assertEqual(states["nextcloud"], "pending")
        self.assertNotIn("log_tail", payload)

    def test_dead_process_without_end_marker_failed(self):
        self._run("Doing installations basics...\nSetting up redis...\nNextcloud installation...\nboom\n", alive=False)

        payload = setup.progress(include_log=True)

        self.assertEqual(payload["status"], "failed")
        self.assertEqual(self.states(payload)["nextcloud"], "failed")
        self.assertIn("boom", payload["log_tail"])

    def test_end_marker_means_done(self):
        self._run("Doing installations basics...\nEnd of Libre Workspace installation\nSetting up WebSuite...\nEnd of WebSuite installation\nRebooting...\n", alive=False)

        payload = setup.progress(include_log=False)

        self.assertEqual(payload["status"], "done")
        self.assertTrue(payload["rebooting"])
        self.assertTrue(all(state == "done" for state in self.states(payload).values()))

    def test_a_step_that_failed_but_carried_on_is_a_warning(self):
        self._run(
            "Doing installations basics...\nSetting up redis...\nSTEP FAILED: redis (exit code 1)\n"
            "Setting up WebSuite...\nEnd of WebSuite installation\n",
            alive=False,
        )

        payload = setup.progress(include_log=False)

        self.assertEqual(payload["status"], "done")
        self.assertEqual(self.states(payload)["redis"], "warning")
        self.assertEqual(self.states(payload)["basics"], "done")
        self.assertEqual(payload["warnings"], ["redis"])

    def test_install_sh_alone_is_not_done_yet(self):
        """install.sh's own end line comes before the WebSuite step."""
        self._run("Setting up the rest of the libre-workspace...\nEnd of Libre Workspace installation\nSetting up WebSuite...\n")

        payload = setup.progress(include_log=False)

        self.assertEqual(payload["status"], "running")
        self.assertEqual(payload["current"], "websuite")

    def test_portal_only_opens_the_websuite_port(self):
        self._run("", data={"apps": [], "access": "lite_port"})
        run = setup.read_run()
        run["custom_access"] = ":23816"
        with open(setup.RUN_FILE, "w") as handle:
            json.dump(run, handle)

        access = setup.progress(include_log=False)["access"]

        self.assertEqual(access["portal_url"], f"https://{SERVER_IP}:23817")
        self.assertEqual(access["classic_url"], f"https://{SERVER_IP}:23816")

    def test_access_info_for_a_local_server(self):
        self._run("")

        access = setup.progress(include_log=False)["access"]

        self.assertEqual(access["portal_url"], "https://websuite.int.de")
        self.assertEqual(access["classic_url"], "https://portal.int.de")
        self.assertIn({"id": "nextcloud", "url": "https://cloud.int.de"}, access["apps"])
        self.assertIn({"id": "matrix", "url": "https://element.int.de"}, access["apps"])
        self.assertTrue(access["etc_hosts"].startswith(f"{SERVER_IP} int.de cloud.int.de"))
        self.assertEqual(access["cert_url"], "https://cert.int.de/lan.crt")

    def test_progress_stays_readable_after_configuration(self):
        self._run("End of WebSuite installation\n", alive=False)
        with override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=True):
            response = self.client.get("/api/v2/setup/progress/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "done")


class ConfiguredTests(SetupTestCase):
    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=True)
    def test_everything_but_progress_is_closed_after_setup(self):
        self.assertEqual(self.client.get("/api/v2/setup/state/").json(), {"configured": True})
        for url in ("verify-code", "check", "dns-check", "start"):
            response = self.client.post(f"/api/v2/setup/{url}/", {}, content_type="application/json")
            self.assertEqual(response.status_code, 409, url)
            self.assertEqual(response.json()["error"]["code"], "already_configured")

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
    def test_portal_conf_flag_counts_as_configured(self):
        os.makedirs(os.path.dirname(setup.PORTAL_CONF), exist_ok=True)
        with open(setup.PORTAL_CONF, "w") as handle:
            handle.write("export LINUX_ARBEITSPLATZ_CONFIGURED=True\n")

        self.assertTrue(setup.is_configured())

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
    def test_reset_only_in_dry_run(self):
        self.assertEqual(self.client.post("/api/v2/setup/reset/").status_code, 404)


class DnsTests(SetupTestCase):
    PUBLIC_V4 = "203.0.113.7"
    PUBLIC_V6 = "2001:db8::7"

    def _dns(self, answers, ipv6=""):
        """answers: {(host or '*', type): [values]}; '*' matches the wildcard probe."""

        def lookup(host, rtype):
            if (host, rtype) in answers:
                return answers[(host, rtype)]
            if host.startswith("ws-"):
                return answers.get(("*", rtype), [])
            return []

        for target, value in [("_lookup", lookup), ("public_ipv4", lambda: self.PUBLIC_V4), ("public_ipv6", lambda: ipv6)]:
            patcher = patch.object(setup, target, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def states(self, status):
        return {(r["host"], r["type"]): r["state"] for r in status["records"]}

    def test_records_against_the_public_ip(self):
        self._dns({("meine-firma.de", "A"): [self.PUBLIC_V4], ("*", "A"): ["198.51.100.4"]})

        status = setup.dns_status("meine-firma.de", wildcard=True, mail=False)

        self.assertEqual(status["ipv4"], self.PUBLIC_V4)
        self.assertEqual(
            self.states(status),
            {("@", "A"): "ok", ("*", "A"): "wrong"},
        )

    def test_ipv6_rows_only_with_a_global_address(self):
        self._dns({}, ipv6=self.PUBLIC_V6)

        status = setup.dns_status("meine-firma.de", wildcard=True, mail=False)

        self.assertIn(("@", "AAAA"), self.states(status))
        self.assertIn(("*", "AAAA"), self.states(status))
        self.assertTrue(all(s == "missing" for s in self.states(status).values()))

    def test_mx_counts_when_its_target_points_here(self):
        self._dns({("meine-firma.de", "MX"): ["mail.meine-firma.de"], ("mail.meine-firma.de", "A"): [self.PUBLIC_V4]})

        status = setup.dns_status("meine-firma.de", wildcard=False, mail=True)

        self.assertEqual(self.states(status)[("@", "MX")], "ok")

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
    def test_endpoint_needs_at_and_wildcard_even_without_apps(self):
        self._dns({})
        self.verify()

        response = self.client.post(
            "/api/v2/setup/dns-check/",
            {"domain": "meine-firma.de", "apps": []},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {(r["host"], r["type"]) for r in response.json()["records"]},
            {("@", "A"), ("*", "A")},
        )

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
    def test_endpoint_adds_mx_when_mail_is_chosen(self):
        self._dns({})
        self.verify()

        response = self.client.post(
            "/api/v2/setup/dns-check/",
            {"domain": "meine-firma.de", "apps": ["nextcloud", "mail"]},
            content_type="application/json",
        )

        self.assertIn(("@", "MX"), {(r["host"], r["type"]) for r in response.json()["records"]})
