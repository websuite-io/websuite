"""Server 0.1.5, Stufe 4: Zustand der Weitergabe an einen anderen Server (rsyslog, impstats).

Ohne rsyslog und systemd - Einstellung, Zaehler und Dateien der Warteschlange liegen im Testordner:

    python -m django test websuite.api.tests.test_forwarding --settings=websuite.settings
"""

import os
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from websuite.api import forwarding, views_protocol


def line(moment: float, record: str) -> str:
    return time.strftime("%a %b %d %H:%M:%S %Y", time.localtime(moment)) + ": " + record


def stats(start: float, rows) -> str:
    """rows: (processed, suspended, resumed, queue_size, discarded) je Minute."""
    out = []
    for index, (processed, suspended, resumed, size, discarded) in enumerate(rows):
        moment = start + index * 60
        out.append(line(moment, '{ "name": "global", "origin": "dynstats", "values": { } }'))
        out.append(line(moment, '{ "name": "websuite_fern", "origin": "core.action", "processed": %d, "failed": 0, '
                                '"suspended": %d, "suspended.duration": 0, "resumed": %d }' % (processed, suspended, resumed)))
        out.append(line(moment, '{ "name": "websuite_fern queue[DA]", "origin": "core.queue", "size": %d, "enqueued": 0, '
                                '"full": 0, "discarded.full": 0, "discarded.nf": 0, "maxqsize": 0 }' % (size // 2)))
        out.append(line(moment, '{ "name": "websuite_fern queue", "origin": "core.queue", "size": %d, "enqueued": 9, '
                                '"full": 0, "discarded.full": %d, "discarded.nf": 0, "maxqsize": 9 }' % (size - size // 2, discarded)))
        out.append(line(moment, '{ "name": "action-0-builtin:omfile", "origin": "core.action", "processed": 999 }'))
    return "\n".join(out) + "\n"


class ForwardingTests(SimpleTestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = self.dir.name
        self.spool = os.path.join(self.root, "spool")
        os.mkdir(self.spool)
        self.stats = os.path.join(self.root, "stats.json")
        self.conf = os.path.join(self.root, "weiterleiten.conf")

    def tearDown(self):
        self.dir.cleanup()

    def write_conf(self, **extra):
        values = {"ZIEL": "log.example.org:6514", "PARTNER": "log.example.org", "PUFFER_MB": "2048",
                  "ZAEHLER": self.stats, "PUFFER_ORDNER": self.spool, "WARTESCHLANGE": "websuite_fern",
                  "INTERVALL": "60", **extra}
        with open(self.conf, "w") as handle:
            handle.write("# websuite-host\n" + "".join(f"{k}={v}\n" for k, v in values.items()))

    def status(self):
        with patch.object(forwarding, "CONF", self.conf), patch.object(forwarding, "rsyslog_active", return_value=True):
            return forwarding.status()

    def test_not_configured(self):
        self.assertEqual(self.status(), {"configured": False})

    def test_running_transfer(self):
        self.write_conf()
        start = time.time() - 600
        with open(self.stats, "w") as handle:
            handle.write(stats(start, [(10, 0, 0, 0, 0), (20, 0, 0, 0, 0), (35, 0, 0, 2, 0)]))
        result = self.status()
        self.assertTrue(result["configured"] and result["active"] and result["stats_available"])
        self.assertEqual((result["processed"], result["queue"], result["suspended"]), (35, 2, False))
        self.assertEqual(result["last_success"], result["stats_at"])
        self.assertEqual(result["target"], "log.example.org:6514")
        self.assertEqual(result["max_disk_bytes"], 2048 * 1024 * 1024)
        self.assertFalse(result["dropped_recently"])

    def test_target_away_queue_grows_and_disk_files(self):
        self.write_conf()
        start = time.time() - 3600
        rows = [(50, 0, 0, 0, 0), (60, 0, 0, 0, 0)] + [(60, 1, 0, 100 * i, 0) for i in range(1, 30)] + [(60, 1, 0, 4000, 7)]
        with open(self.stats, "w") as handle:
            handle.write(stats(start, rows))
        for name, size in (("websuite_fern.00000001", 1000), ("websuite_fern.00000002", 500),
                           ("websuite_fern.qi", 99), ("anderes.00000001", 77)):
            with open(os.path.join(self.spool, name), "wb") as handle:
                handle.write(b"x" * size)
        os.symlink("/etc/passwd", os.path.join(self.spool, "websuite_fern.00000003"))
        result = self.status()
        self.assertTrue(result["suspended"])
        self.assertEqual(result["queue"], 4000)
        self.assertEqual(result["disk_bytes"], 1500)
        self.assertTrue(result["dropped_recently"])
        # Die letzte Uebergabe ist die zweite Minute.
        self.assertLess(result["last_success"], result["stats_at"])

    def test_restart_resets_counters(self):
        snapshots = forwarding.parse_stats(stats(1_000_000, [(500, 0, 0, 0, 0), (3, 0, 0, 0, 0), (3, 0, 0, 5, 0)]))
        summary = forwarding.summarize(snapshots)
        self.assertEqual(summary["last_success"], forwarding._iso(snapshots[1]["time"]))

    def test_lines_without_time_get_one_from_mtime(self):
        text = '{"name":"websuite_fern","processed":1}\n{"name":"websuite_fern","processed":2}\n'
        snapshots = forwarding.parse_stats(text, mtime=10_000, interval=60)
        self.assertEqual([s["time"] for s in snapshots], [9940, 10_000])

    def test_garbage_and_huge_files(self):
        self.write_conf()
        with open(self.stats, "w") as handle:
            handle.write("kaputt {nicht json\n" * 50_000)
            handle.write(stats(time.time() - 120, [(1, 0, 0, 0, 0), (2, 0, 0, 0, 0)]))
        result = self.status()
        self.assertEqual(result["processed"], 2)

    def test_bad_conf_values_are_ignored(self):
        self.write_conf(ZIEL="log.example.org:6514; rm -rf /")
        self.assertEqual(self.status(), {"configured": False})
        self.write_conf(ZAEHLER="/var/log/../../etc/shadow", PUFFER_ORDNER="relativ", WARTESCHLANGE="../x")
        result = self.status()
        self.assertTrue(result["configured"])
        self.assertFalse(result["stats_available"])
        self.assertIsNone(result["disk_bytes"])

    def test_stats_symlink_not_followed(self):
        self.write_conf()
        target = os.path.join(self.root, "geheim")
        with open(target, "w") as handle:
            handle.write(stats(time.time(), [(1, 0, 0, 0, 0)]))
        os.symlink(target, self.stats)
        self.assertFalse(self.status()["stats_available"])


class ForwardingViewTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def call(self, admin=True):
        request = APIRequestFactory().get("/f")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_admin=admin, is_active=True))
        return views_protocol.forwarding_status(request)

    def test_only_admins_and_cached(self):
        with patch.object(forwarding, "status", return_value={"configured": False}) as status:
            self.assertEqual(self.call(admin=False).status_code, 403)
            self.assertEqual(self.call().data, {"configured": False})
            self.call()
        self.assertEqual(status.call_count, 1)
