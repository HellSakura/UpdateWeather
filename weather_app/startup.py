import os
import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "com.hellosakura.weatherdesk"
VALUE_NAME = "WeatherDesk"


def startup_command():
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).resolve()), "--background"]
    entry = Path(sys.argv[0]).resolve()
    return [str(Path(sys.executable).resolve()), str(entry), "--background"]


def startup_path(home=None):
    home = Path(home or Path.home())
    return home / "Library" / "LaunchAgents" / (LABEL + ".plist")


def set_startup(enabled, platform=None, home=None):
    platform = sys.platform if platform is None else platform
    command = startup_command()
    if platform == "darwin":
        path = startup_path(home)
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            content = {
                "Label": LABEL,
                "ProgramArguments": command,
                "RunAtLoad": True,
                "KeepAlive": False,
            }
            temporary = path.with_suffix(".plist.tmp")
            try:
                with temporary.open("wb") as output:
                    plistlib.dump(content, output)
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
        else:
            path.unlink(missing_ok=True)
        return

    if platform == "win32":
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            if enabled:
                value = subprocess.list2cmdline(command)
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, value)
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return

    raise OSError("登录启动目前支持 Windows 和 macOS")
