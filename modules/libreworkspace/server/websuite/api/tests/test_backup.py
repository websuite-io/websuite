"""Sicherungen (backup.py, views_backup.py) - ohne echtes Borg: Ordner stehen für das
eingehängte Repository, ein kleines Skript für ``borg list``."""

import io
import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import backup, views_backup

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"


class Tmp(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name, value in (("STATE_DIR", self.tmp / "state"), ("MOUNT_DIR", self.tmp / "state" / "repo"),
                            ("ROOT", self.tmp / "root"), ("CONF", self.tmp / "lw.conf")):
            patcher = patch.object(backup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Ein „eingehängtes“ Archiv: ein gewöhnlicher Ordner.
        self.archive = backup.MOUNT_DIR / "2026-10-19-data"
        (self.archive / "data" / "nextcloud" / "anna" / "files").mkdir(parents=True)
        (self.archive / "data" / "nextcloud" / "anna" / "files" / "urlaub.mp4").write_bytes(b"film" * 100)
        (self.archive / "data" / "notizen.txt").write_text("hallo")
        for name in ("mount", "_touch"):
            patcher = patch.object(backup, name, lambda *a, **k: None)
            patcher.start()
            self.addCleanup(patcher.stop)


class SettingsTests(Tmp):
    def test_liest_wie_die_shell(self):
        """Libre Workspace schreibt ``$`` als ``\\$`` - erst die Shell macht wieder ``$`` daraus."""
        backup.CONF.write_text('BORG_REPOSITORY="ssh://u1@box.example:23/./borg"\nBORG_ENCRYPTION=true\n'
                               'BORG_PASSPHRASE="ab\\$cd"\nBORG_KEY="BORG_KEY 123\nzeile zwei"\n')
        values = backup.settings()
        self.assertEqual(values["BORG_PASSPHRASE"], "ab$cd")
        self.assertEqual(values["BORG_REPOSITORY"], "ssh://u1@box.example:23/./borg")
        self.assertEqual(backup.borg_env(values)["BORG_PASSPHRASE"], "ab$cd")

    def test_ziel_ohne_zugangsdaten(self):
        self.assertEqual(backup.target_label("ssh://u123456@u123456.your-storagebox.de:23/./borg"),
                         "u123456.your-storagebox.de")
        self.assertEqual(backup.target_label("/var/backups/borg"), "lokal")
        self.assertEqual(backup.target_label(""), "")

    def test_ohne_einrichtung_eine_klare_meldung(self):
        with self.assertRaises(backup.BackupError) as caught:
            backup.run_borg({}, "list", "--json")
        self.assertEqual(caught.exception.code, "not_configured")


class StatusTests(TestCase):
    def test_warnungen_sind_keine_fehler(self):
        self.assertEqual(backup.run_status([]), "success")
        self.assertEqual(backup.run_status([
            "/data/proxmox/images/103/vm-103-disk-0.qcow2: file changed while we backed it up",
            "Archive 2026-10-20-system already exists"]), "warning")
        self.assertEqual(backup.run_status(["Remote: ssh: connect to host x port 23: Connection refused"]), "error")


class PathTests(Tmp):
    def test_ordner_ansehen(self):
        listing = backup.browse("2026-10-19-data", "data")
        self.assertEqual([(e["name"], e["type"]) for e in listing["entries"]],
                         [("nextcloud", "dir"), ("notizen.txt", "file")])
        self.assertEqual(listing["entries"][1]["path"], "data/notizen.txt")
        self.assertEqual(listing["entries"][1]["size"], 5)

    def test_kein_weg_hinaus(self):
        for bad in ("../etc", "data/../../x", "data/\0x"):
            with self.assertRaises(backup.BackupError):
                backup.browse("2026-10-19-data", bad)
        with self.assertRaises(backup.BackupError):
            backup.browse("../repo", "")
        (self.archive / "data" / "raus").symlink_to("/etc")
        with self.assertRaises(backup.BackupError) as caught:
            backup.browse("2026-10-19-data", "data/raus")
        self.assertEqual(caught.exception.code, "symlink")

    def test_ordner_als_zip(self):
        stream = b"".join(views_backup._zip_stream(self.archive / "data" / "nextcloud"))
        with zipfile.ZipFile(io.BytesIO(stream)) as z:
            self.assertEqual(z.namelist(), ["nextcloud/anna/files/urlaub.mp4"])
            self.assertEqual(z.read("nextcloud/anna/files/urlaub.mp4"), b"film" * 100)


class RestoreTests(Tmp):
    def test_an_den_alten_ort_wenn_frei(self):
        target, beside = backup.restore_target("data/notizen.txt")
        self.assertEqual((target, beside), (backup.ROOT / "data" / "notizen.txt", False))

    def test_daneben_wenn_dort_etwas_liegt(self):
        (backup.ROOT / "data").mkdir(parents=True)
        (backup.ROOT / "data" / "urlaub.mp4").write_text("neu")
        target, beside = backup.restore_target("data/urlaub.mp4", today="2026-10-20")
        self.assertTrue(beside)
        self.assertEqual(target.name, "urlaub-wiederhergestellt-2026-10-20.mp4")

    def test_nicht_ins_system(self):
        for bad in ("etc/passwd", "root/.ssh/id_rsa", "usr/bin/x", "data", "var"):
            with self.assertRaises(backup.BackupError, msg=bad):
                backup.restore_target(bad)

    def test_kopiert_im_hintergrund(self):
        with patch.object(backup, "nextcloud_scan_path", return_value=None):
            job = backup.start_restore("2026-10-19-data", "data/nextcloud/anna/files/urlaub.mp4")
        for _ in range(50):
            status = backup.restore_status(job["id"])
            if status["state"] != "running":
                break
            time.sleep(0.1)
        self.assertEqual(status["state"], "done", status)
        restored = backup.ROOT / "data" / "nextcloud" / "anna" / "files" / "urlaub.mp4"
        self.assertEqual(restored.read_bytes(), b"film" * 100)


class SearchTests(Tmp):
    def test_findet_nach_namen(self):
        fake = self.tmp / "borg"
        fake.write_text("#!/bin/bash\nprintf '%s\\n' 'd\t0\t2026-10-19T02:00:00\tdata/nextcloud' "
                        "'-\t400\t2026-10-19T02:00:00\tdata/nextcloud/anna/files/Urlaub.mp4' "
                        "'-\t5\t2026-10-19T02:00:00\tdata/notizen.txt'\n")
        fake.chmod(0o755)
        with patch.object(backup, "BORG", str(fake)), \
                patch.object(backup, "settings", return_value={"BORG_REPOSITORY": "/x"}):
            result = backup.search("2026-10-19-data", "urlaub")
        self.assertTrue(result["complete"])
        self.assertEqual([(h["path"], h["size"]) for h in result["hits"]],
                         [("data/nextcloud/anna/files/Urlaub.mp4", 400)])

    def test_zu_kurz(self):
        with self.assertRaises(backup.BackupError):
            backup.search("2026-10-19-data", "u")


@override_settings(**LOCAL_AUTH)
class ViewTests(Tmp):
    def _login(self, admin):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def test_nur_administratoren(self):
        self._login(admin=False)
        for path in ("/api/v2/backups/", "/api/v2/backups/archives/",
                     "/api/v2/backups/browse/?archive=2026-10-19-data"):
            self.assertEqual(self.client.get(path).status_code, 403, path)
        self.assertEqual(self.client.post("/api/v2/backups/run/").status_code, 403)

    def test_ordner_und_datei(self):
        self._login(admin=True)
        listing = self.client.get("/api/v2/backups/browse/?archive=2026-10-19-data&path=data").json()
        self.assertEqual(listing["entries"][0]["name"], "nextcloud")
        response = self.client.get("/api/v2/backups/file/?archive=2026-10-19-data&path=data/notizen.txt")
        self.assertEqual(b"".join(response.streaming_content), b"hallo")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_fehler_mit_code(self):
        self._login(admin=True)
        response = self.client.get("/api/v2/backups/browse/?archive=2026-10-19-data&path=gibts/nicht")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")
