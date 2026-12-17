import configparser
import json
import os
import sys
import tempfile
from pathlib import Path

from .renderer import validate


def data_root():
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "WeatherDesk"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/WeatherDesk"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "weatherdesk"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
    try:
        os.replace(out.name, path)
    finally:
        Path(out.name).unlink(missing_ok=True)


def load_layout(path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("布局文件过大")
    return validate(json.loads(path.read_text(encoding="utf-8")))


WEATHER_FIELDS = ("api_host", "location", "developer_id", "project_id", "credential_id", "private_key_path")


def clean_settings(data):
    if not isinstance(data, dict) or not all(isinstance(data.get(k, ""), str) for k in WEATHER_FIELDS):
        raise ValueError("设置文件损坏")
    minutes = data.get("minutes", 30)
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("推送间隔无效")
    launch = data.get("launch_at_login", False)
    if type(launch) is not bool:
        raise ValueError("登录启动设置无效")
    return dict(minutes=minutes, launch_at_login=launch,
                **{k: data.get(k, "").strip() for k in WEATHER_FIELDS})


def settings(root):
    path = root / "settings.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return clean_settings(data)
    legacy = configparser.ConfigParser(interpolation=None)
    source = Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent
    legacy.read([source.parent / "config.ini", source / "config.ini", root / "config.ini"], encoding="utf-8-sig")
    return clean_settings({k: legacy.defaults().get(k, "") for k in ("location", "api_host")})
