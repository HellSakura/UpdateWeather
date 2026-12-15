"""One short-lived Ed25519 JWT per refresh, scoped to the configured QWeather host."""
import re
import time
from datetime import datetime
from pathlib import Path

import jwt
import requests
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key


def issue_token(config):
    issuer = config["developer_id"].strip()
    project = config["project_id"].strip()
    kid = config["credential_id"].strip()
    if not re.fullmatch(r"Q[A-Za-z0-9]{9}", issuer) or not project or not kid:
        raise ValueError("请核对开发者 ID、项目 ID 和 JWT 凭据 ID")
    try:
        path = Path(config["private_key_path"]).expanduser()
        if not path.is_file() or path.stat().st_size > 16384:
            raise ValueError
        key = load_pem_private_key(path.read_bytes(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError
    except OSError:
        raise ValueError("无法读取私钥，请检查文件位置和读取权限") from None
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise ValueError("请选择有效的未加密 Ed25519 私钥 PEM 文件") from None
    now = int(time.time())
    return jwt.encode({"iss": issuer, "sub": project, "iat": now-30, "exp": now+300},
                      key, algorithm="EdDSA", headers={"kid": kid, "typ": None})


def get_json(session, url, **params):
    try:
        response = session.get(url, params=dict(lang="zh", **params),
                               allow_redirects=False, timeout=(4, 10))
        status = response.status_code
        if status == 200:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("和风天气响应格式错误")
            status = str(data.get("code", "200"))
            if status == "200":
                return data
    except requests.RequestException:
        raise RuntimeError("天气请求失败，请检查网络和 API Host") from None
    errors = {
        "401": "JWT 验证失败，请核对三个 ID、配对公钥及系统时间",
        "402": "请检查和风天气账户余额或配额",
        "403": "访问受限，请核对 API Host、凭据和接口权限",
        "404": "未找到城市或接口，请检查位置与 API Host",
        "429": "天气请求过于频繁，请稍后重试",
    }
    raise RuntimeError(errors.get(str(status), "和风天气请求未成功，请检查服务设置"))


def resolve(session, base, location):
    if "," in location:
        try:
            lon, lat = map(float, location.split(","))
        except ValueError:
            raise ValueError("坐标格式为经度,纬度") from None
        name, code = location, ""
    else:
        geo = get_json(session, base+"/geo/v2/city/lookup", location=location, number=1)
        if not geo.get("location"):
            raise ValueError("没有找到对应城市，请输入更准确的城市名或代码")
        city = geo["location"][0]
        lat, lon = float(city["lat"]), float(city["lon"])
        name, code = city["name"], city["id"]
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("经纬度超出范围")
    return name, code, f"{lat:.2f}/{lon:.2f}"


def daily(row):
    day, night = row["daytime"]["condition"], row["nighttime"]["condition"]
    astro = row.get("astro") or {}
    return dict(date=row.get("forecastStartTime","")[:10],
                sunrise=(astro.get("sunrise") or "")[11:16], sunset=(astro.get("sunset") or "")[11:16],
                temp_min=str(round(row["temperatureMin"]["value"])),
                temp_max=str(round(row["temperatureMax"]["value"])),
                text_day=day["text"], text_night=night["text"],
                icon_day=str(day["code"]), icon_night=str(night["code"]))


def fetch_weather(config):
    host = config["api_host"].strip().lower().removeprefix("https://").rstrip("/")
    location = config["location"].strip().replace("，", ",")
    if not location or not re.fullmatch(r"(?:[a-z0-9-]+\.)+qweatherapi\.com", host):
        raise ValueError("请填写位置及和风控制台的专属 API Host")
    base = "https://" + host
    with requests.Session() as session:
        session.headers["Authorization"] = "Bearer " + issue_token(config)
        try:
            name, code, coords = resolve(session, base, location)
            forecast = get_json(session, f"{base}/weather/v1/daily/{coords}", days=3, localTime="true")
            days = [daily(d) for d in forecast["days"]]
            now = get_json(session, f"{base}/weather/v1/current/{coords}", localTime="true")
            stamp = now.get("validTime") or forecast["days"][0].get("forecastStartTime")
            delta = datetime.fromisoformat(stamp).utcoffset() if stamp else None
            return dict(days[0], days=days, offset=int(delta.total_seconds()/60) if delta is not None else None,
                        city=name, location_id=code, text_now=now["condition"]["text"],
                        icon_now=str(now["condition"].get("code","")),
                        feels_like=str(round(now["feelsLike"]["value"])) if now.get("feelsLike") else "—",
                        humidity=str(round(100*now["humidity"])) if now.get("humidity") is not None else "—",
                        temp_now=str(round(now["temperature"]["value"])),
                        )
        except (KeyError, IndexError, TypeError, OverflowError):
            raise ValueError("天气数据不完整，请稍后再试") from None
