import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption

from weather_app.storage import clean_settings
from weather_app.weather import fetch_weather, issue_token


class WeatherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "test.pem"
        self.key = Ed25519PrivateKey.generate()
        path.write_bytes(self.key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
        self.config = dict(api_host="test.re.qweatherapi.com", location="天津",
                           private_key_path=str(path), project_id="project",
                           developer_id="Q123456789", credential_id="credential")

    def test_signed_claims_and_renewal(self):
        token = issue_token(self.config)
        claims = jwt.decode(token, self.key.public_key(), algorithms=["EdDSA"],
                            issuer="Q123456789", subject="project")
        self.assertEqual(jwt.get_unverified_header(token)["kid"], "credential")
        self.assertLessEqual(claims["exp"]-claims["iat"], 86400)
        with patch("weather_app.weather.time.time", return_value=time.time()+3600):
            self.assertNotEqual(issue_token(self.config), token)

    @patch("weather_app.weather.requests.Session")
    def test_geo_and_weather(self, session):
        client = session.return_value.__enter__.return_value
        client.headers = {}
        response = Mock(status_code=200)
        client.get.return_value = response
        response.json.side_effect = [
            dict(code="200", location=[dict(name="天津", id="101030100", lat="39.09", lon="117.19")]),
            dict(days=[dict(temperatureMin=dict(value=-5.1), temperatureMax=dict(value=7.3),
                            daytime=dict(condition=dict(code=100, text="晴")),
                            nighttime=dict(condition=dict(code=151, text="多云")))]),
            dict(temperature=dict(value=-3.2), condition=dict(text="阴"))]
        data = fetch_weather(self.config)
        self.assertEqual(data["location_id"], "101030100")
        self.assertEqual(data["temp_now"], "-3")
        self.assertEqual(data["temp_min"], "-5")
        self.assertEqual(data["icon_night"], "151")
        self.assertTrue(client.headers["Authorization"].startswith("Bearer "))
        self.assertIn("/daily/39.09/117.19", client.get.call_args_list[1].args[0])
        for call in client.get.call_args_list:
            self.assertFalse(call.kwargs["allow_redirects"])
            self.assertNotIn("key", call.kwargs["params"])

    @patch("weather_app.weather.requests.Session")
    def test_unauthorized_and_host_restriction(self, session):
        with self.assertRaises(ValueError):
            fetch_weather(dict(self.config, api_host="test.qweatherapi.com.invalid"))
        session.assert_not_called()
        client = session.return_value.__enter__.return_value
        client.get.return_value.status_code = 401
        with self.assertRaisesRegex(RuntimeError, "JWT"):
            fetch_weather(dict(self.config, location="117.19,39.09"))
        self.assertEqual(client.get.call_count, 1)
        self.assertIn("/daily/", client.get.call_args.args[0])

    def test_old_key_and_invalid_private_key(self):
        migrated = clean_settings(dict(location="天津", key="legacy"))
        self.assertNotIn("key", migrated)
        self.assertEqual(migrated["location"], "天津")
        Path(self.config["private_key_path"]).write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "Ed25519"):
            issue_token(self.config)
