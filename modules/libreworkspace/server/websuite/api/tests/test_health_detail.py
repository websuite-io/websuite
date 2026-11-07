"""Gesundheit (Server 0.1.3): Teile je App, Werte des Servers, Pruefung, Schwaerzen.

docker, systemctl und journalctl sind gemockt - die Tests laufen ohne beides:

    python -m django test websuite.api.tests.test_health_detail --settings=websuite.settings
"""

import json
import os
import subprocess
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from websuite.api import health_detail, redact, server_health, views_health


def ps_line(name, state, status="", working_dir=""):
    labels = f"com.docker.compose.project.working_dir={working_dir}" if working_dir else ""
    return json.dumps({"Names": name, "State": state, "Status": status, "Labels": labels})


def inspect(name, status="running", health=None, restarts=0, exit_code=0, ports=None, mounts=None, log=""):
    state = {"Status": status, "ExitCode": exit_code, "StartedAt": "2026-10-27T08:00:00.123456789Z", "Error": ""}
    if health:
        state["Health"] = {"Status": health, "Log": [{"Output": log, "ExitCode": 1}]}
    return {
        "Name": f"/{name}",
        "State": state,
        "RestartCount": restarts,
        "Image": "sha256:" + "a" * 64,
        "Config": {"Image": f"example/{name}:1.2"},
        "NetworkSettings": {"Ports": ports or {}},
        "Mounts": mounts or [],
    }


UNIT_BLOCK = (
    "Id={unit}.service\nLoadState=loaded\nActiveState={active}\nSubState={sub}\nResult={result}\n"
    "ExecMainStatus={code}\nNRestarts={restarts}\nActiveEnterTimestamp=@1761552000\nDescription=x\n"
)


class FakeServer:
    """subprocess.run wie docker, systemctl und journalctl antworten - und was gefragt wurde."""

    def __init__(self, ps=(), inspected=(), units=None, logs=None):
        self.ps = list(ps)
        self.inspected = {i["Name"].lstrip("/"): i for i in inspected}
        self.units = units or {}
        self.logs = logs or {}
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((list(args), kwargs))
        assert not kwargs.get("shell"), "nie mit Shell"
        assert kwargs.get("timeout"), "immer mit Frist"
        out = ""
        if args[:2] == ["docker", "ps"]:
            out = "\n".join(self.ps) + "\n"
        elif args[:2] == ["docker", "inspect"]:
            names = args[4:]
            out = json.dumps([self.inspected[n] for n in names if n in self.inspected])
        elif args[:3] == ["docker", "image", "inspect"]:
            out = "2026-01-01T00:00:00.000Z\n"
        elif args[:2] == ["docker", "logs"]:
            out = self.logs.get(args[-1], "")
        elif args[:2] == ["systemctl", "show"]:
            blocks = []
            for name in args[5:]:
                unit = name.removesuffix(".service")
                if unit in self.units:
                    blocks.append(UNIT_BLOCK.format(unit=unit, **self.units[unit]))
                else:
                    blocks.append(f"Id={name}\nLoadState=not-found\nActiveState=inactive\n")
            out = "\n".join(blocks)
        elif args[0] == "journalctl":
            out = self.logs.get(args[2].removesuffix(".service"), "")
        return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")


def unit(active="active", sub="running", result="success", code=0, restarts=0):
    return {"active": active, "sub": sub, "result": result, "code": code, "restarts": restarts}


APPS = [
    {"id": "matrix", "name": "Matrix", "installed": True, "last_task": None},
    {"id": "mail", "name": "Mail", "installed": True, "last_task": None},
    {"id": "jitsi", "name": "Jitsi", "installed": False, "last_task": None},
]
DIRS = {"matrix": "/root/matrix"}
URLS = {"matrix": "https://matrix.example.org/"}


def matrix_server(**extra):
    ps = [
        ps_line("matrix-synapse-1", "running", "Up 2 hours (healthy)", "/root/matrix"),
        ps_line("matrix-db-1", "running", "Up 2 hours (unhealthy)", "/root/matrix"),
        ps_line("other-1", "running", "Up", "/root/other"),
    ]
    inspected = [
        inspect("matrix-synapse-1", health="healthy", ports={"8008/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8008"}]}),
        inspect("matrix-db-1", health="unhealthy", restarts=4, log="pg_isready: no response"),
    ]
    units = {"postfix": unit(), "dovecot": unit("failed", "failed", "exit-code", 1), "caddy": unit()}
    return FakeServer(ps, inspected, units, **extra)


class OverviewTests(SimpleTestCase):
    def overview(self, server):
        with patch.object(health_detail.subprocess, "run", server), patch.object(
            server_health, "values", return_value={"ram": None}
        ):
            return health_detail.overview(APPS, DIRS, URLS)

    def test_eine_app_aus_mehreren_containern_ist_eine_app_mit_teilen(self):
        result = self.overview(matrix_server())
        matrix = next(a for a in result["apps"] if a["id"] == "matrix")
        self.assertEqual([p["name"] for p in matrix["parts"]], ["matrix-synapse-1", "matrix-db-1"])
        self.assertEqual(matrix["health"], "degraded")
        db = matrix["parts"][1]
        self.assertEqual((db["state"], db["health"], db["restarts"]), ("trouble", "unhealthy", 4))
        self.assertEqual(matrix["parts"][0]["started_at"], "2026-10-27T08:00:00Z")
        self.assertEqual(matrix["url"], "https://matrix.example.org/")

    def test_native_apps_aus_units_und_nicht_installierte_fehlen(self):
        result = self.overview(matrix_server())
        mail = next(a for a in result["apps"] if a["id"] == "mail")
        self.assertEqual([(p["name"], p["kind"], p["state"]) for p in mail["parts"]],
                         [("postfix", "unit", "up"), ("dovecot", "unit", "down")])
        self.assertNotIn("jitsi", [a["id"] for a in result["apps"]])

    def test_systemdienste_ohne_app_nur_wenn_es_sie_gibt(self):
        result = self.overview(matrix_server())
        # caddy gibt es, gehoert zu keiner der Apps; postfix gehoert zu Mail; die anderen fehlen.
        self.assertEqual([s["name"] for s in result["system"]], ["caddy"])
        self.assertEqual(result["system"][0]["started_at"], "2025-10-27T08:00:00Z")

    def test_ohne_docker_bleiben_units(self):
        server = matrix_server()
        server.ps = None

        def run(args, **kwargs):
            if args[0] == "docker":
                raise FileNotFoundError("docker")
            return server(args, **kwargs)

        result = self.overview(run)
        matrix = next(a for a in result["apps"] if a["id"] == "matrix")
        self.assertEqual((matrix["health"], matrix["parts"]), ("unknown", []))


class CheckTests(SimpleTestCase):
    def check(self, server, app_id="matrix", lines=20):
        with patch.object(health_detail.subprocess, "run", server), patch.object(
            server_health, "values", return_value={}
        ), patch.object(health_detail, "reachable", return_value={"id": "reachable", "ok": True}):
            return health_detail.check(app_id, APPS, DIRS, URLS, lines=lines)

    def test_pruefungen_je_teil(self):
        result = self.check(matrix_server())
        db = result["parts"][1]
        checks = {c["id"]: c for c in db["checks"]}
        self.assertTrue(checks["running"]["ok"])
        self.assertFalse(checks["health"]["ok"])
        self.assertEqual(checks["health"]["detail"], "pg_isready: no response")
        self.assertFalse(checks["restarts"]["ok"])
        self.assertIsNone(checks["image"]["ok"])
        synapse = {c["id"]: c for c in result["parts"][0]["checks"]}
        self.assertEqual(synapse["ports"]["value"], "127.0.0.1:8008 → 8008/tcp")

    def test_units_mit_ergebnis_und_journal(self):
        server = matrix_server(logs={"dovecot": "line 1\nline 2\n"})
        result = self.check(server, "mail")
        dovecot = result["parts"][1]
        checks = {c["id"]: c for c in dovecot["checks"]}
        self.assertFalse(checks["running"]["ok"])
        self.assertFalse(checks["result"]["ok"])
        self.assertEqual(dovecot["logs"], ["line 1", "line 2"])
        journal = [args for args, _ in server.calls if args[0] == "journalctl"]
        self.assertIn(["journalctl", "-u", "dovecot.service", "-n", "20", "--no-pager", "-o", "short-iso"], journal)

    def test_logs_geschwaerzt_und_zeilen_begrenzt(self):
        server = matrix_server(logs={"matrix-db-1": "ok\nDB_PASSWORD=hunter2\npostgres://u:geheim@db/x\n"})
        result = self.check(server, lines=5000)
        self.assertEqual(result["lines"], 200)
        logs = result["parts"][1]["logs"]
        self.assertNotIn("hunter2", "\n".join(logs))
        self.assertNotIn("geheim", "\n".join(logs))
        tail = [args for args, _ in server.calls if args[:2] == ["docker", "logs"]]
        self.assertIn(["docker", "logs", "--tail", "200", "--timestamps", "matrix-db-1"], tail)

    def test_volumes_mit_platz(self):
        with tempfile.TemporaryDirectory() as folder:
            server = matrix_server()
            server.inspected["matrix-db-1"]["Mounts"] = [{"Source": folder, "Destination": "/var/lib/postgresql"}]
            result = self.check(server)
        volumes = [c for c in result["parts"][1]["checks"] if c["id"] == "volume"]
        self.assertEqual(len(volumes), 1)
        self.assertIn("/var/lib/postgresql", volumes[0]["detail"])

    def test_unbekannte_oder_nicht_installierte_app(self):
        self.assertIsNone(self.check(matrix_server(), "gibtsnicht"))
        self.assertIsNone(self.check(matrix_server(), "jitsi"))

    def test_nur_teile_der_app_werden_gefragt(self):
        server = matrix_server()
        self.check(server)
        asked = [args[-1] for args, _ in server.calls if args[:2] == ["docker", "logs"]]
        self.assertEqual(sorted(asked), ["matrix-db-1", "matrix-synapse-1"])

    def test_zeilen_voreinstellung(self):
        self.assertEqual(health_detail.clamp_lines(None), 20)
        self.assertEqual(health_detail.clamp_lines("abc"), 20)
        self.assertEqual(health_detail.clamp_lines("0"), 1)
        self.assertEqual(health_detail.clamp_lines("50"), 50)


class ReachableTests(SimpleTestCase):
    def test_ohne_adresse_nur_auskunft(self):
        self.assertIsNone(health_detail.reachable("")["ok"])

    def test_fehler_ohne_interna(self):
        import urllib.error

        with patch.object(health_detail.urllib.request, "urlopen",
                          side_effect=urllib.error.URLError(ConnectionRefusedError("[Errno 111] /etc/x"))):
            result = health_detail.reachable("https://a.example.org/")
        self.assertEqual((result["ok"], result["detail"]), (False, "refused"))

    def test_http_fehler_unter_500_ist_erreichbar(self):
        import urllib.error

        error = urllib.error.HTTPError("https://a.example.org/", 401, "x", {}, None)
        with patch.object(health_detail.urllib.request, "urlopen", side_effect=error):
            self.assertTrue(health_detail.reachable("https://a.example.org/")["ok"])


class ServerValuesTests(SimpleTestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile("w", delete=False)
        handle.write(text)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_ram_und_swap(self):
        meminfo = self.write("MemTotal: 8388608 kB\nMemFree: 1000 kB\nMemAvailable: 2097152 kB\n"
                             "SwapTotal: 1048576 kB\nSwapFree: 524288 kB\n")
        with patch.object(server_health, "MEMINFO", meminfo):
            ram, swap = server_health.memory()
        self.assertEqual((ram["total_mb"], ram["available_mb"], ram["used_mb"], ram["percent"]), (8192, 2048, 6144, 75.0))
        self.assertEqual((swap["used_mb"], swap["percent"]), (512, 50.0))

    def test_nur_echte_dateisysteme_je_geraet_einmal(self):
        mounts = self.write(
            "/dev/sda1 / ext4 rw 0 0\n"
            "tmpfs /run tmpfs rw 0 0\n"
            "overlay /var/lib/docker/overlay2/x/merged overlay rw 0 0\n"
            "/dev/sda1 /var/lib/docker/bind ext4 rw 0 0\n"
            "/dev/sdb1 /mnt/daten xfs rw 0 0\n"
            "proc /proc proc rw 0 0\n"
        )
        with patch.object(server_health, "MOUNTS", mounts):
            self.assertEqual(server_health.mounts(), [("/dev/sda1", "/", "ext4"), ("/dev/sdb1", "/mnt/daten", "xfs")])

    def test_last_laufzeit_neustart(self):
        load = self.write("0.50 0.75 1.00 1/200 1234\n")
        uptime = self.write("93784.12 1000.0\n")
        pkgs = self.write("linux-image\nlinux-image\nlibc6\n")
        with patch.object(server_health, "LOADAVG", load), patch.object(server_health, "UPTIME", uptime), \
                patch.object(server_health, "REBOOT_REQUIRED", pkgs), patch.object(server_health, "REBOOT_PACKAGES", pkgs):
            self.assertEqual(server_health.load()["fifteen"], 1.0)
            self.assertEqual(server_health.uptime_seconds(), 93784)
            self.assertEqual(server_health.reboot(), {"required": True, "packages": ["libc6", "linux-image"]})

    def test_unlesbar_ist_keine_zahl(self):
        with patch.object(server_health, "MEMINFO", "/gibt/es/nicht"), patch.object(server_health, "LOADAVG", "/x"):
            self.assertEqual(server_health.memory(), (None, None))
            self.assertIsNone(server_health.load())


class RedactTests(SimpleTestCase):
    def test_bekannte_muster(self):
        cases = {
            "DB_PASSWORD=hunter2 weiter": "hunter2",
            "connecting to postgres://synapse:s3cr3t@db:5432/synapse": "s3cr3t",
            "Authorization: Bearer abc.def.ghi123456": "abc.def",
            '{"api_key": "xyz123", "name": "ok"}': "xyz123",
            "token=abcdef123": "abcdef123",
            "client_secret: 'zz99'": "zz99",
            "id 0123456789abcdef0123456789abcdef01": "0123456789abcdef",
            "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U": "dozjg",
        }
        for line, secret in cases.items():
            self.assertNotIn(secret, redact.text(line), line)

    def test_befehlszeilen(self):
        """Server 0.1.5: Befehlszeilen im Protokoll und in Logs tragen Passwoerter als Option."""
        cases = {
            "mysql -u root -pGeheim123 nextcloud": "Geheim123",
            "mariadb-dump -p'mit leer' db": "mit leer",
            "sshpass -p hunter2 ssh admin@host": "hunter2",
            "restic --password s3cr3t backup": "s3cr3t",
            "cli --api-key abc999 list": "abc999",
        }
        for line, secret in cases.items():
            self.assertNotIn(secret, redact.text(line), line)
        self.assertEqual(redact.text("mysql -p -u root"), "mysql -p -u root")

    def test_harmloses_bleibt(self):
        for line in ("2026-10-27T10:00:00 Started nginx, ready", "path /var/lib/docker/volumes/matrix_data/_data ok"):
            self.assertEqual(redact.text(line), line)

    def test_privater_schluessel_auch_angeschnitten(self):
        lines = ["x", "-----BEGIN RSA PRIVATE KEY-----", "MIIEabc", "-----END RSA PRIVATE KEY-----", "y"]  # gitleaks:allow - Testbeispiel fuer das Schwaerzen
        self.assertEqual(redact.lines(lines), ["x", "[privater Schlüssel geschwärzt]", "y"])
        self.assertNotIn("abc", "".join(redact.lines(["-----BEGIN OPENSSH PRIVATE KEY-----", "abc"])))  # gitleaks:allow - Testbeispiel fuer das Schwaerzen


class ViewTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, is_active=True)

    def call(self, view, path, admin=True, **kwargs):
        request = self.factory.get(path)
        force_authenticate(request, user=self.user)
        with patch.object(views_health, "cache", SimpleNamespace(get=lambda key: None, set=lambda *a: None)), \
                patch.object(views_health.idm.permissions, "is_system_admin", return_value=admin), patch.object(
            views_health, "_inputs", return_value=(APPS, DIRS, URLS)
        ), patch.object(health_detail.subprocess, "run", matrix_server()), patch.object(
            server_health, "values", return_value={}
        ), patch.object(health_detail, "reachable", return_value={"id": "reachable", "ok": None}):
            return view(request, **kwargs)

    def test_nur_administratoren(self):
        self.assertEqual(self.call(views_health.overview, "/api/v2/health/overview/", admin=False).status_code, 403)
        response = self.call(views_health.app_check, "/x", admin=False, app_id="matrix")
        self.assertEqual(response.status_code, 403)

    def test_uebersicht(self):
        response = self.call(views_health.overview, "/api/v2/health/overview/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([a["id"] for a in response.data["apps"]], ["mail", "matrix"])

    def test_pruefung_und_unbekannte_app(self):
        self.assertEqual(self.call(views_health.app_check, "/x?lines=3", app_id="matrix").data["lines"], 3)
        self.assertEqual(self.call(views_health.app_check, "/x", app_id="gibtsnicht").status_code, 404)
        self.assertEqual(self.call(views_health.app_check, "/x", app_id="../etc").status_code, 404)
