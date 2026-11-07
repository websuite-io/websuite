import tempfile
from unittest.mock import patch

from django.test import SimpleTestCase

from websuite.api import hardware


class HardwareTests(SimpleTestCase):
    def test_free_ram_is_mem_available(self):
        with tempfile.NamedTemporaryFile("w", suffix="meminfo", delete=False) as handle:
            handle.write("MemTotal:  8192000 kB\nMemFree:  100000 kB\nMemAvailable:  2048000 kB\n")
        with patch.object(hardware, "MEMINFO", handle.name):
            self.assertEqual(hardware.free_ram_mb(), 2000)

    def test_unreadable_meminfo_is_no_figure(self):
        with patch.object(hardware, "MEMINFO", "/nonexistent/meminfo"):
            self.assertIsNone(hardware.free_ram_mb())

    def test_shortfalls_list_ram_and_disk(self):
        with patch.object(hardware, "free_ram_mb", return_value=100), patch.object(
            hardware, "free_disk_mb", return_value=50
        ):
            missing = hardware.shortfalls({"ram_mb": 200, "disk_mb": 60})

        self.assertEqual(
            missing,
            [
                {"kind": "ram", "required_mb": 200, "free_mb": 100},
                {"kind": "disk", "required_mb": 60, "free_mb": 50},
            ],
        )

    def test_an_unmeasurable_value_holds_nothing_back(self):
        with patch.object(hardware, "free_ram_mb", return_value=None), patch.object(
            hardware, "free_disk_mb", return_value=None
        ):
            self.assertEqual(hardware.shortfalls({"ram_mb": 200, "disk_mb": 60}), [])
