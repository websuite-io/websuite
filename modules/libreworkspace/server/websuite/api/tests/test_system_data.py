"""Server 0.1.5: Daten aus dem System (SMART, RAID, LVM, Updates, Units, Timer, Cockpit), Verlaeufe
aus PCP und das Protokoll (Anmeldungen, Befehle, sudo-Sitzungen).

Alle Programme sind gemockt - die Tests laufen ohne smartctl, apt, systemctl, pmrep, ausearch:

    python -m django test websuite.api.tests.test_system_data --settings=websuite.settings
"""

import json
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from websuite.api import pcp_history, protocol, system_health, views_health, views_protocol

SCAN = {"devices": [
    {"name": "/dev/sda", "type": "sat"},
    {"name": "/dev/nvme0", "type": "nvme"},
    {"name": "/dev/sdb; rm -rf /", "type": "sat"},
    {"name": "/dev/../etc/passwd", "type": "sat"},
    {"name": "/dev/sdc", "type": "sat --foo"},
]}
SDA = {
    "model_name": "WDC WD40EFRX", "smart_status": {"passed": True}, "temperature": {"current": 34},
    "power_on_time": {"hours": 21000}, "user_capacity": {"bytes": 4000787030016},
    "ata_smart_attributes": {"table": [
        {"id": 5, "name": "Reallocated_Sector_Ct", "raw": {"value": 8}},
        {"id": 197, "name": "Current_Pending_Sector", "raw": {"value": 0}},
    ]},
}
NVME = {"model_name": "Samsung 980", "smart_status": {"passed": True}, "temperature": {"current": 41},
        "nvme_smart_health_information_log": {"critical_warning": 0, "media_errors": 0, "percentage_used": 3}}

MDSTAT = """Personalities : [raid1] [linear]
md0 : active raid1 sdb1[1] sda1[0]
      976630464 blocks super 1.2 [2/2] [UU]
      bitmap: 1/8 pages [4KB], 65536KB chunk

md1 : active raid1 sdd1[1](F) sdc1[0]
      976630464 blocks super 1.2 [2/1] [U_]
      [=>...................]  recovery =  8.5% (83000000/976630464) finish=80.1min speed=185000K/sec

unused devices: <none>
"""

LVS = {"report": [{"lv": [
    {"lv_name": "root", "vg_name": "vg0", "lv_attr": "-wi-ao----", "lv_size": "53687091200", "data_percent": ""},
    {"lv_name": "data", "vg_name": "vg0", "lv_attr": "rwi-a-r-p-", "lv_size": "107374182400", "data_percent": ""},
]}]}

APT = """Listing...
openssl/stable-security 3.0.15-1~deb12u1 amd64 [upgradable from: 3.0.14-1~deb12u2]
curl/stable 7.88.1-10+deb12u8 amd64 [upgradable from: 7.88.1-10+deb12u7]
docker-ce/bookworm 5:27.3.1-1~debian.12~bookworm amd64 [upgradable from: 5:27.3.0-1~debian.12~bookworm]
WARNING: apt does not have a stable CLI interface. Use with caution in scripts.
"""

FAILED = [{"unit": "backup.service", "load": "loaded", "active": "failed", "sub": "failed",
           "description": "Sicherung mit password=geheim123"}]
TIMERS = [
    {"next": 1761800000000000, "left": 1, "last": 1761700000000000, "passed": 1, "unit": "apt-daily.timer",
     "activates": "apt-daily.service"},
    {"next": 0, "left": 0, "last": 0, "passed": 0, "unit": "fstrim.timer", "activates": "fstrim.service"},
]


def done(stdout="", code=0):
    data = stdout.encode() if isinstance(stdout, str) else stdout
    return SimpleNamespace(stdout=data, stderr=b"", returncode=code)


class FakeHost:
    """subprocess.run wie die Programme antworten - und was gefragt wurde."""

    def __init__(self, **answers):
        self.answers = answers
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(list(args))
        assert not kwargs.get("shell"), "nie mit Shell"
        assert kwargs.get("timeout"), "immer mit Frist"
        assert isinstance(args, list)
        key = args[0]
        if key == "smartctl" and "--scan-open" in args:
            return done(json.dumps(self.answers.get("scan", SCAN)))
        if key == "smartctl":
            device = args[-1]
            # Bit 6 im Rueckgabewert: Fehler im Log - die Antwort zaehlt trotzdem.
            return done(json.dumps({"/dev/sda": SDA, "/dev/nvme0": NVME}.get(device, {})), 64)
        if key == "lvs":
            return done(self.answers.get("lvs", json.dumps(LVS)))
        if key == "apt":
            return done(self.answers.get("apt", APT))
        if key == "systemctl" and args[1] == "list-units":
            return done(self.answers.get("failed", json.dumps(FAILED)))
        if key == "systemctl" and args[1] == "list-timers":
            return done(self.answers.get("timers", json.dumps(TIMERS)))
        if key == "systemctl" and args[1] == "show":
            return done(self.answers.get("show", "Id=cockpit.socket\nLoadState=loaded\nActiveState=active\n\n"
                                                 "Id=pmcd.service\nLoadState=loaded\nActiveState=active\n\n"
                                                 "Id=pmlogger.service\nLoadState=loaded\nActiveState=failed\n\n"
                                                 "Id=pmproxy.service\nLoadState=not-found\nActiveState=inactive\n"))
        return done("", 1)


def everywhere(fake):
    """Alle Programme gibt es, ``subprocess.run`` ist die Attrappe."""
    return [patch("websuite.api.system_health.shutil.which", return_value="/usr/bin/x"),
            patch("websuite.api.system_health.subprocess.run", side_effect=fake)]


class SystemHealthTests(SimpleTestCase):
    def run_with(self, fake, func, *args):
        patches = everywhere(fake)
        for p in patches:
            p.start()
        try:
            return func(*args)
        finally:
            for p in patches:
                p.stop()

    def test_smart_only_checked_devices_and_findings(self):
        fake = FakeHost()
        result = self.run_with(fake, system_health.smart)
        asked = [c[-1] for c in fake.calls if c[0] == "smartctl" and "--scan-open" not in c]
        self.assertEqual(asked, ["/dev/sda", "/dev/nvme0"])
        disks = {d["device"]: d for d in result["disks"]}
        self.assertEqual(disks["sda"]["state"], "warning")
        self.assertEqual(disks["sda"]["problems"], {"reallocated": 8})
        self.assertEqual(disks["sda"]["temperature"], 34)
        self.assertEqual(disks["nvme0"]["state"], "ok")
        self.assertEqual(disks["nvme0"]["wear_percent"], 3)

    def test_smart_failed_and_missing(self):
        failing = dict(SDA, smart_status={"passed": False})
        with patch("websuite.api.system_health.shutil.which", return_value=None):
            self.assertEqual(system_health.smart(), {"available": False, "disks": []})
        fake = FakeHost()
        patches = everywhere(fake)
        for p in patches:
            p.start()
        try:
            with patch.dict(SDA, failing):
                self.assertEqual(system_health.smart_one("/dev/sda", "sat")["state"], "failed")
        finally:
            for p in patches:
                p.stop()

    def test_broken_and_huge_outputs_do_not_break(self):
        fake = FakeHost(scan={"devices": "kaputt"}, lvs="{nicht json", apt="\x00" * 10,
                        failed="[1, 2, {\"unit\": 5}]", timers='{"a": 1}')
        self.assertEqual(self.run_with(fake, system_health.smart)["disks"], [])
        self.assertEqual(self.run_with(fake, system_health.lvm)["volumes"], [])
        self.assertEqual(self.run_with(fake, system_health.updates)["count"], 0)
        self.assertEqual(self.run_with(fake, system_health.failed_units)["units"][0]["unit"], "5")
        self.assertFalse(self.run_with(fake, system_health.timers)["available"])
        huge = "openssl/stable-security 3.0.15 amd64 [upgradable from: 3.0.14]\n" * 200_000
        fake = FakeHost(apt=huge)
        result = self.run_with(fake, system_health.updates)
        self.assertLessEqual(len(result["packages"]), system_health.MAX_PACKAGES)
        self.assertTrue(result["truncated"])

    def test_raid_degraded_and_resync(self):
        arrays = {a["name"]: a for a in system_health.raid(MDSTAT)["arrays"]}
        self.assertEqual(arrays["md0"]["health"], "ok")
        self.assertEqual(arrays["md0"]["status"], "UU")
        self.assertEqual(arrays["md1"]["health"], "failed")
        self.assertEqual(arrays["md1"]["sync"], "recovery 8.5%")
        self.assertEqual(system_health.raid("")["arrays"], [])

    def test_lvm_health_from_attr(self):
        volumes = {v["name"]: v for v in self.run_with(FakeHost(), system_health.lvm)["volumes"]}
        self.assertEqual(volumes["root"]["health"], "ok")
        self.assertEqual(volumes["data"]["health"], "failed")  # Stelle 9 „p“: Teil fehlt

    def test_updates_security_first(self):
        result = self.run_with(FakeHost(), system_health.updates)
        self.assertEqual((result["count"], result["security"]), (3, 1))
        self.assertEqual(result["packages"][0]["name"], "openssl")
        self.assertEqual(result["packages"][0]["from"], "3.0.14-1~deb12u2")

    def test_units_and_timers_redacted(self):
        result = self.run_with(FakeHost(), system_health.units)
        self.assertNotIn("geheim123", json.dumps(result))
        timers = result["timers"]["timers"]
        self.assertEqual(timers[0]["unit"], "apt-daily.timer")
        self.assertTrue(timers[0]["next"].endswith("Z"))
        self.assertIsNone(timers[1]["next"])

    def test_cockpit_state(self):
        fake = FakeHost()
        with patch("websuite.api.system_health.port_open", return_value=True) as port:
            result = self.run_with(fake, system_health.cockpit)
        port.assert_called_once_with(9090)
        self.assertEqual(result, {"installed": True, "active": True, "listening": True,
                                  "pcp": {"pmcd": True, "pmlogger": False, "pmproxy": None}})

    def test_hanging_program_is_unavailable(self):
        with patch("websuite.api.system_health.shutil.which", return_value="/usr/bin/x"), \
             patch("websuite.api.system_health.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("apt", 60)):
            self.assertFalse(system_health.updates()["available"])


PMREP = """Time,"kernel.all.load-1 minute","kernel.all.load-5 minute","kernel.all.cpu.idle","hinv.ncpu","mem.util.available","mem.physmem","disk.all.read_bytes","disk.all.write_bytes","network.all.in.bytes","network.all.out.bytes"
2026-10-30T10:00:00,0.50,0.40,100000,4,4000000,8000000,1000,2000,10000,20000
2026-10-30T10:01:00,0.70,0.45,302000,4,2000000,8000000,1600,2600,16000,26000
2026-10-30T10:02:00,kaputt,,,4,,8000000,1000,,,
"""


class PcpHistoryTests(SimpleTestCase):
    def test_pmrep_csv_to_points(self):
        raw = pcp_history.parse_pmrep_csv(PMREP)
        points = pcp_history.points(raw, 60)
        self.assertEqual(len(points), 3)
        second = points[1]
        self.assertEqual(second["load"], 0.7)
        self.assertEqual(second["mem"], 75.0)
        # Leerlauf 202000 ms in 60 s auf 4 Kernen: 3366,7 ms/s -> 15,8 % belegt
        self.assertAlmostEqual(second["cpu"], 15.83, places=1)
        self.assertEqual(second["disk_read"], 600 / 60 * 1024)
        self.assertEqual(second["net_out"], 100.0)
        # Zaehler zurueckgesetzt (Neustart): keine negative Rate
        self.assertIsNone(points[2]["disk_read"])
        self.assertIsNone(points[0]["cpu"])

    def test_pmrep_garbage(self):
        self.assertIsNone(pcp_history.parse_pmrep_csv(""))
        self.assertIsNone(pcp_history.parse_pmrep_csv("x\n\x00\x01"))
        self.assertIsNone(pcp_history.parse_pmrep_csv("Time,foo\nnicht-zeit,1\n"))

    def test_pmrep_call_without_shell(self):
        calls = []

        def fake(args, **kwargs):
            calls.append((args, kwargs))
            return done(PMREP)

        with patch.object(pcp_history, "archive_dir", return_value="/var/log/pcp/pmlogger/host"), \
             patch("websuite.api.pcp_history.shutil.which", return_value="/usr/bin/pmrep"), \
             patch("websuite.api.pcp_history.subprocess.run", side_effect=fake), \
             patch.object(pcp_history, "from_pmproxy", return_value=None):
            result = pcp_history.history("7d")
        args, kwargs = calls[0]
        self.assertFalse(kwargs.get("shell"))
        self.assertTrue(kwargs.get("timeout"))
        self.assertIn("-168hours", args)
        self.assertEqual(result["source"], "pmlogger")
        self.assertEqual(result["range"], "7d")

    def test_pmproxy_series(self):
        rows = {
            "kernel.all.load": [{"series": "s1", "instance": "i1", "timestamp": 1761818400000, "value": "0.5"},
                                {"series": "s1", "instance": "i5", "timestamp": 1761818400000, "value": "9"}],
            "mem.util.available": [{"series": "s2", "timestamp": 1761818400.0, "value": "2000000"}],
            "mem.physmem": [{"series": "s3", "timestamp": 1761818400.0, "value": "8000000"}],
        }

        def fake_get(path, **params):
            if path == "/series/ping":
                return {"success": True}
            if path == "/series/instances":
                return [{"instance": "i1", "name": "1 minute"}, {"instance": "i5", "name": "5 minute"}]
            metric = params["expr"].split("[")[0]
            self.assertIn("[start:-24h,interval:600s]", params["expr"])
            return rows.get(metric, [])

        with patch.object(pcp_history, "_get", side_effect=fake_get):
            result = pcp_history.history("24h")
        self.assertEqual(result["source"], "pmproxy")
        self.assertEqual(result["points"][0]["load"], 0.5)
        self.assertEqual(result["points"][0]["mem"], 75.0)

    def test_without_pcp(self):
        with patch.object(pcp_history, "_get", side_effect=OSError("refused")), \
             patch.object(pcp_history, "archive_dir", return_value=None):
            result = pcp_history.history("bogus")
        self.assertEqual(result, {"source": None, "range": "24h", "step": 600, "points": []})


AUDIT = """----
type=PROCTITLE msg=audit(1761818400.123:501): proctitle=6D7973716C002D7047656865696D
type=EXECVE msg=audit(1761818400.123:501): argc=3 a0="mysql" a1="-pGeheim123secret" a2=2D652053454C45435420310A
type=CWD msg=audit(1761818400.123:501): cwd="/root"
type=SYSCALL msg=audit(1761818400.123:501): arch=c000003e syscall=59 success=yes exit=0 a0=55 a1=55 a2=55 a3=0 items=2 ppid=10 pid=11 auid=0 uid=0 gid=0 euid=0 suid=0 fsuid=0 egid=0 sgid=0 fsgid=0 tty=pts0 ses=4 comm="mysql" exe="/usr/bin/mariadb" subj=unconfined key="exec_user"
----
type=EXECVE msg=audit(1761818460.000:502): argc=2 a0="sh" a1="-c"
type=SYSCALL msg=audit(1761818460.000:502): arch=c000003e syscall=59 success=yes exit=0 ppid=1 pid=12 auid=4294967295 uid=33 tty=(none) ses=4294967295 comm="sh" exe="/bin/dash" subj=docker-default (enforce) key="exec_service"
----
type=EXECVE msg=audit(1761818470.000:503): argc=2 a0="curl" a1_len=8 a1[0]="http://" a1[1]="x.org"
type=SYSCALL msg=audit(1761818470.000:503): arch=c000003e syscall=59 success=no exit=-13 ppid=1 pid=13 auid=4294967295 uid=33 tty=(none) ses=4294967295 comm="curl" exe="/usr/bin/curl" subj=unconfined key="exec_service"
"""

JOURNAL = [
    {"__REALTIME_TIMESTAMP": "1761818400000000", "SYSLOG_IDENTIFIER": "sshd",
     "MESSAGE": "Accepted publickey for admin from 10.8.0.2 port 51234 ssh2: ED25519 SHA256:abc"},
    {"__REALTIME_TIMESTAMP": "1761818500000000", "SYSLOG_IDENTIFIER": "sshd",
     "MESSAGE": "Failed password for invalid user oracle from 203.0.113.9 port 4444 ssh2"},
    {"__REALTIME_TIMESTAMP": "1761818600000000", "SYSLOG_IDENTIFIER": "sshd-session",
     "MESSAGE": "Invalid user test from 203.0.113.9 port 4445"},
    {"__REALTIME_TIMESTAMP": "1761818700000000", "SYSLOG_IDENTIFIER": "cockpit-session",
     "MESSAGE": "pam_unix(cockpit:session): session opened for user admin(uid=1000) by (uid=0)"},
    {"__REALTIME_TIMESTAMP": "1761818800000000", "SYSLOG_IDENTIFIER": "cockpit-session",
     "MESSAGE": "pam_unix(cockpit:auth): authentication failure; logname= uid=0 euid=0 tty= ruser= rhost=10.8.0.3  user=admin"},
    {"__REALTIME_TIMESTAMP": "1761818900000000", "SYSLOG_IDENTIFIER": "sshd", "MESSAGE": [1, 2, 3]},
    {"SYSLOG_IDENTIFIER": "sshd", "MESSAGE": "Accepted password for x from 1.2.3.4 port 1"},
]

SUDO_LIST = """Oct 30 10:00:00 2026 : admin : TTY=/dev/pts/0 ; CWD=/home/admin ; USER=root ; TSID=000001 ; COMMAND=/bin/bash
Oct 30 11:00:00 2026 : admin : TTY=/dev/pts/1 ; CWD=/home/admin ; USER=root ; TSID=00/00/02 ; COMMAND=/usr/bin/mysql -ptopsecret123
Oct 30 12:00:00 2026 : evil : TTY=/dev/pts/1 ; CWD=/ ; USER=root ; TSID=../../etc ; COMMAND=/bin/sh
kaputte Zeile
"""


class ProtocolTests(SimpleTestCase):
    def runner(self, outputs):
        calls = []

        def fake(args, **kwargs):
            calls.append((list(args), kwargs))
            assert not kwargs.get("shell") and kwargs.get("timeout")
            text = outputs.get(args[0], "")
            kwargs["stdout"].write(text.encode() if isinstance(text, str) else text)
            return SimpleNamespace(returncode=0)

        return calls, [patch("websuite.api.protocol.shutil.which", return_value="/usr/bin/x"),
                       patch("websuite.api.protocol.subprocess.run", side_effect=fake)]

    def with_patches(self, patches, func, *args):
        for p in patches:
            p.start()
        try:
            return func(*args)
        finally:
            for p in patches:
                p.stop()

    def test_logins(self):
        calls, patches = self.runner({"journalctl": "\n".join(json.dumps(e) for e in JOURNAL) + "\nkein json\n"})
        result = self.with_patches(patches, protocol.logins, "week", "")
        rows = result["logins"]
        self.assertEqual([(r["via"], r["ok"], r["user"]) for r in rows], [
            ("cockpit", False, "admin"), ("cockpit", True, "admin"), ("ssh", False, "test"),
            ("ssh", False, "oracle"), ("ssh", True, "admin")])
        self.assertEqual(rows[-1]["from"], "10.8.0.2")
        self.assertIn("-7d", calls[0][0])
        filtered = self.with_patches(self.runner({"journalctl": "\n".join(json.dumps(e) for e in JOURNAL)})[1],
                                     protocol.logins, "today", "oracle")
        self.assertEqual(len(filtered["logins"]), 1)

    def test_commands_redacted_and_kinds(self):
        calls, patches = self.runner({"ausearch": AUDIT})
        with patch("websuite.api.protocol._name", side_effect=lambda uid: {"0": "root", "33": "www-data"}.get(str(uid), "")):
            result = self.with_patches(patches, protocol.commands, "today", "", "")
        rows = result["commands"]
        text = json.dumps(rows)
        self.assertNotIn("Geheim123secret", text)
        by_exe = {r["exe"]: r for r in rows}
        self.assertEqual(by_exe["/usr/bin/mariadb"]["kind"], "user")
        self.assertEqual(by_exe["/usr/bin/mariadb"]["user"], "root")
        self.assertIn("SELECT 1", by_exe["/usr/bin/mariadb"]["command"])
        self.assertEqual(by_exe["/bin/dash"]["kind"], "container")
        self.assertEqual(by_exe["/bin/dash"]["as"], "www-data")
        self.assertEqual(by_exe["/usr/bin/curl"]["command"], "curl http://x.org")
        self.assertFalse(by_exe["/usr/bin/curl"]["ok"])
        self.assertEqual([c[0][-1] for c in calls], ["exec_user", "exec_service"])
        self.assertEqual(calls[0][1]["env"]["LC_ALL"], "C")

    def test_commands_filter_kind_and_bad_user(self):
        calls, patches = self.runner({"ausearch": AUDIT})
        result = self.with_patches(patches, protocol.commands, "month", "x; rm -rf /", "container")
        self.assertEqual([r["kind"] for r in result["commands"]], ["container"])
        self.assertEqual([c[0][-1] for c in calls], ["exec_service"])
        self.assertIn("this-month", calls[0][0])

    def test_huge_output_keeps_the_newest(self):
        block = AUDIT * 20000  # > 4 MB
        _calls, patches = self.runner({"ausearch": block + AUDIT.replace("1761818470", "1861818470")})
        result = self.with_patches(patches, protocol.commands, "today", "", "service")
        self.assertTrue(result["commands"][0]["time"].startswith("2028"))
        self.assertLessEqual(len(result["commands"]), protocol.MAX_ROWS)

    def test_sessions_list_and_replay(self):
        calls, patches = self.runner({"sudoreplay": SUDO_LIST})
        with patch("websuite.api.protocol.os.path.isdir", return_value=True):
            result = self.with_patches(patches, protocol.sessions, "")
        ids = [r["id"] for r in result["sessions"]]
        self.assertEqual(ids, ["00/00/02", "000001"])
        self.assertNotIn("topsecret123", json.dumps(result))
        replay = "\x1b[01;32mroot@host\x1b[00m:~# cat .env\r\nDB_PASSWORD=supergeheim\r\n\x07"
        calls, patches = self.runner({"sudoreplay": replay})
        with patch("websuite.api.protocol.os.path.isdir", return_value=True):
            one = self.with_patches(patches, protocol.session, "000001")
            self.assertIsNone(protocol.session("../../etc/shadow"))
            self.assertIsNone(protocol.session("/etc"))
            self.assertIsNone(protocol.session("-h"))
        self.assertNotIn("supergeheim", one["text"])
        self.assertNotIn("\x1b", one["text"])
        self.assertIn("root@host:~# cat .env\n", one["text"])
        self.assertEqual(calls[0][0][-1], "000001")

    def test_status_without_auditd(self):
        with patch("websuite.api.protocol.shutil.which", return_value=None), \
             patch("websuite.api.protocol.os.path.isdir", return_value=False):
            self.assertEqual(protocol.status(), {"audit": False, "locked": False, "sudo_io": False,
                                                 "days": None, "configured": False})


class ViewTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.factory = APIRequestFactory()

    def call(self, view, path, admin=True, **kwargs):
        request = self.factory.get(path)
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_admin=admin, is_active=True))
        return view(request, **kwargs)

    def test_only_admins(self):
        for view, path, kwargs in ((views_health.system, "/s", {}), (views_health.history, "/h", {}),
                                   (views_health.cockpit, "/c", {}), (views_protocol.logins, "/l", {}),
                                   (views_protocol.commands, "/c", {}), (views_protocol.sessions, "/s", {}),
                                   (views_protocol.session, "/s", {"tsid": "000001"}),
                                   (views_protocol.status, "/st", {})):
            self.assertEqual(self.call(view, path, admin=False, **kwargs).status_code, 403, view)

    def test_history_cached_and_range_checked(self):
        with patch.object(pcp_history, "history", return_value={"source": None}) as history:
            self.call(views_health.history, "/h?range=1h")
            self.call(views_health.history, "/h?range=1h")
            self.call(views_health.history, "/h?range=;drop")
        self.assertEqual([c.args[0] for c in history.call_args_list], ["1h", "24h"])

    def test_unknown_session_404(self):
        with patch.object(protocol, "session", return_value=None):
            self.assertEqual(self.call(views_protocol.session, "/s", tsid="x").status_code, 404)
