import plistlib
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from weather_app.startup import LABEL, VALUE_NAME, set_startup, startup_path
from weather_app.storage import clean_settings


class StartupTests(unittest.TestCase):
    def test_default_and_validate_login_setting(self):
        self.assertFalse(clean_settings({})["launch_at_login"])
        self.assertTrue(clean_settings({"launch_at_login": True})["launch_at_login"])
        for invalid in ("true", 1, None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                clean_settings({"launch_at_login": invalid})

    def test_macos_launch_agent_is_written_and_removed(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            with patch("weather_app.startup.startup_command",
                       return_value=["/Applications/Weather Desk", "--background"]):
                set_startup(True, platform="darwin", home=home)
                path = startup_path(home)
                self.assertEqual(plistlib.loads(path.read_bytes()), {
                    "Label": LABEL,
                    "ProgramArguments": ["/Applications/Weather Desk", "--background"],
                    "RunAtLoad": True,
                    "KeepAlive": False,
                })
                set_startup(False, platform="darwin", home=home)
                self.assertFalse(path.exists())

    def test_windows_run_value_is_scoped_to_current_user(self):
        class FakeRegistry:
            HKEY_CURRENT_USER = object()
            KEY_SET_VALUE = 2
            KEY_QUERY_VALUE = 1
            REG_SZ = 1

            def __init__(self):
                self.values = {}
                self.deleted = []

            def CreateKeyEx(self, root, path, reserved, access):
                self.path = path
                return self

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def SetValueEx(self, key, name, reserved, kind, value):
                self.values[name] = (kind, value)

            def DeleteValue(self, key, name):
                if name not in self.values:
                    raise FileNotFoundError(name)
                self.deleted.append(name)
                del self.values[name]

        registry = FakeRegistry()
        with patch.dict(sys.modules, winreg=registry), patch(
                "weather_app.startup.startup_command",
                return_value=[r"C:\Program Files\Weather Desk\WeatherDesk.exe", "--background"]):
            set_startup(True, platform="win32")
            self.assertEqual(registry.path, r"Software\Microsoft\Windows\CurrentVersion\Run")
            self.assertIn(VALUE_NAME, registry.values)
            self.assertIn('"C:\\Program Files\\Weather Desk\\WeatherDesk.exe"',
                          registry.values[VALUE_NAME][1])
            self.assertTrue(registry.values[VALUE_NAME][1].endswith(" --background"))
            set_startup(False, platform="win32")
            self.assertEqual(registry.deleted, [VALUE_NAME])

    def test_unsupported_platform_fails_clearly(self):
        with self.assertRaisesRegex(OSError, "Windows 和 macOS"):
            set_startup(True, platform="linux")


if __name__ == "__main__":
    unittest.main()
