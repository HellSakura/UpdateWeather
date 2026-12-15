import unittest
from datetime import datetime
from unittest.mock import patch

from PIL import Image

from weather_app.device import image_to_packets, send_image
from weather_app.renderer import SAMPLE, layer, classic, render_display, resize, validate


class RendererTests(unittest.TestCase):
    def test_corner_constraints_and_old_layout(self):
        item = layer("day_icon")
        del item["aspect"]
        for corner in ("tl","bl","tr","br"):
            obj = validate([item])[0]
            resize(obj, 500, 350, corner)
            self.assertEqual(obj["w"], obj["h"])
            self.assertEqual(obj["x"] + (obj["w"] if "l" in corner else 0),
                             58 if "l" in corner else 6)
            self.assertEqual(obj["y"] + (obj["h"] if "t" in corner else 0),
                             148 if "t" in corner else 96)
            self.assertTrue(0 <= obj["x"] <= 128-obj["w"] and 0 <= obj["y"] <= 296-obj["h"])

    @patch("weather_app.renderer.asset", side_effect=AssertionError("weather labels must use fonts"))
    def test_dynamic_weather(self, asset):
        item = dict(layer("day_text"), x=0, y=0)
        samples = set()
        for font in ("fusion","ark"):
            for text in ("晴", "雷阵雨伴有冰雹"):
                image = render_display([dict(item,font=font)], {"text_day":text})
                self.assertIn(0, image.crop((0,0,60,24)).getextrema())
                samples.add(image.tobytes())
        self.assertEqual(len(samples),4)

    def test_complete_frame_round_trip(self):
        image = render_display(classic(), dict(SAMPLE, temp_now="-13", icon_day="999", text_day="冻雨"))
        packets = image_to_packets(image)
        self.assertEqual(len(packets), 77)
        self.assertTrue(all(len(p) == 64 for p in packets))
        self.assertEqual(packets[0][:17].hex(), "013e8d2508072a8825080b1080251a8025")
        self.assertTrue(all(p[:2].hex()=="013e" for p in packets[1:-1]))
        self.assertEqual(packets[-1][:2].hex(), "0128")
        raw = packets[0][17:] + b"".join(p[2:] for p in packets[1:])
        self.assertEqual(raw, image.tobytes()+bytes(23))

    def test_wrong_resolution(self):
        with self.assertRaises(ValueError):
            image_to_packets(Image.new("L", (296,128)))

    def test_black_white_threshold(self):
        image = Image.new("L", (128,296), 128)
        image.putpixel((0,0),127)
        self.assertEqual(image_to_packets(image)[0][17], 127)

    def test_hidden_and_clock(self):
        t = layer("clock")
        now = datetime(2026,12,15,16,0)
        image = render_display([t], {}, now)
        self.assertNotEqual(image.tobytes(), render_display([t], {}, now.replace(minute=1)).tobytes())
        t["visible"] = False
        self.assertEqual(render_display([t], {}, now).tobytes(), bytes([255])*4736)

    @patch("weather_app.device.hid")
    def test_timeout_closes_device(self, hid):
        hid.enumerate.return_value = [dict(usage_page=65300, path=b"screen")]
        dev = hid.device.return_value
        dev.write.return_value = 64
        dev.read.return_value = []
        with self.assertRaises(RuntimeError):
            send_image(render_display(classic(), SAMPLE))
        self.assertEqual(dev.write.call_count, 1)
        dev.close.assert_called_once()
