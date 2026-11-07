from types import SimpleNamespace
from unittest.mock import mock_open, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import views_status

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)

GIB = 1024**3


class CpuPercentTests(TestCase):
    """Utilisation is the busy share between two /proc/stat samples, not the
    load average upstream's utils.get_cpu_usage() returns."""

    def test_half_busy(self):
        # 1000 ticks elapsed, 500 of them idle.
        self.assertEqual(views_status._percent_between((0, 0), (1000, 500)), 50)

    def test_fully_idle(self):
        self.assertEqual(views_status._percent_between((0, 0), (1000, 1000)), 0)

    def test_fully_busy(self):
        self.assertEqual(views_status._percent_between((0, 0), (1000, 0)), 100)

    def test_no_elapsed_ticks_is_unusable(self):
        self.assertIsNone(views_status._percent_between((1000, 500), (1000, 500)))

    def test_counter_reset_is_unusable(self):
        """A container restart can move the counters backwards."""
        self.assertIsNone(views_status._percent_between((5000, 2000), (1000, 500)))
        self.assertIsNone(views_status._percent_between((0, 900), (1000, 500)))

    def test_sample_parsing_ignores_guest_columns(self):
        """guest and guest_nice are already counted inside user and nice."""
        line = "cpu  100 20 30 400 50 6 4 10 999 999\n"
        with patch("builtins.open", mock_open(read_data=line)):
            total, idle_all = views_status._read_cpu_sample()

        self.assertEqual(total, 100 + 20 + 30 + 400 + 50 + 6 + 4 + 10)
        self.assertEqual(idle_all, 400 + 50)  # idle + iowait

    def test_second_call_uses_the_cached_sample_without_sleeping(self):
        cache.delete(views_status.CPU_SAMPLE_KEY)

        with patch.object(views_status, "_read_cpu_sample", return_value=(1000, 900)):
            with patch.object(views_status, "time") as fake_time:
                views_status._cpu_percent()          # primes the cache
                self.assertTrue(fake_time.sleep.called)  # first call falls back

        with patch.object(views_status, "_read_cpu_sample", return_value=(2000, 1400)):
            with patch.object(views_status, "time") as fake_time:
                percent = views_status._cpu_percent()
                self.assertFalse(fake_time.sleep.called)

        # 1000 further ticks, 500 idle -> 50% busy
        self.assertEqual(percent, 50)


class DiskStatsTests(TestCase):
    """Upstream divides df's 1 KiB blocks by 1_000_000, which is neither GiB nor
    GB. These come from statvfs and must agree with df -h."""

    def _statvfs(self, total_gib, used_gib, reserved_gib=0.0):
        frsize = 4096
        blocks = int(total_gib * GIB / frsize)
        used_blocks = int(used_gib * GIB / frsize)
        reserved = int(reserved_gib * GIB / frsize)
        return SimpleNamespace(
            f_frsize=frsize,
            f_blocks=blocks,
            f_bfree=blocks - used_blocks,
            f_bavail=blocks - used_blocks - reserved,
        )

    def test_reports_gib_not_the_upstream_mixture(self):
        with patch("os.statvfs", return_value=self._statvfs(70.8, 2.2)):
            stats = views_status._disk_stats("/dev/vdb1", "/")

        self.assertEqual(stats["total_gib"], 70.8)
        self.assertEqual(stats["used_gib"], 2.2)
        self.assertEqual(stats["name"], "vdb1")

    def test_percentage_is_rounded_up_like_df(self):
        # 2.2 of 70.8 GiB is 3.1% -- df displays 4%.
        with patch("os.statvfs", return_value=self._statvfs(70.8, 2.2)):
            self.assertEqual(views_status._disk_stats("/dev/vdb1", "/")["used_percent"], 4)

    def test_root_reserved_blocks_count_as_used_space(self):
        """df computes used/(used+available), so reserved blocks raise the
        percentage even though they are neither used nor available."""
        with patch("os.statvfs", return_value=self._statvfs(100.0, 50.0, reserved_gib=5.0)):
            stats = views_status._disk_stats("/dev/sda1", "/")

        self.assertEqual(stats["used_gib"], 50.0)
        self.assertEqual(stats["used_percent"], 53)  # 50 / (50 + 45)

    def test_tiny_filesystems_are_skipped(self):
        with patch("os.statvfs", return_value=self._statvfs(1.0, 0.1)):
            self.assertIsNone(views_status._disk_stats("/dev/sdb1", "/boot"))

    def test_unreadable_mountpoint_is_skipped(self):
        with patch("os.statvfs", side_effect=OSError):
            self.assertIsNone(views_status._disk_stats("/dev/sdc1", "/gone"))


class MountFilterTests(TestCase):
    MOUNTS = (
        "sysfs /sys sysfs rw 0 0\n"
        "proc /proc proc rw 0 0\n"
        "tmpfs /run tmpfs rw 0 0\n"
        "/dev/vdb1 / ext4 rw 0 0\n"
        "/dev/vdb1 /var/lib/docker ext4 rw 0 0\n"
        "mac /mnt/mac virtiofs rw 0 0\n"
        "/dev/sda1 /data ext4 rw 0 0\n"
    )

    def test_only_real_devices_survive_and_binds_collapse(self):
        with patch("builtins.open", mock_open(read_data=self.MOUNTS)):
            mounts = views_status._mounts()

        self.assertEqual(mounts, [("/dev/vdb1", "/"), ("/dev/sda1", "/data")])


@override_settings(**LOCAL_AUTH)
class StatusEndpointTests(TestCase):
    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/api/v2/status/").status_code, 403)

    def test_authenticated_response_has_the_footer_fields(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")
        cache.delete(views_status.CACHE_KEY)

        payload = self.client.get("/api/v2/status/").json()

        self.assertIn("cpu_percent", payload)
        self.assertIn("ram", payload)
        self.assertIn("primary_disk", payload)
