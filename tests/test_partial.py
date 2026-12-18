import unittest
from datetime import datetime
from itertools import count
from unittest.mock import Mock, patch

from PIL import Image

from weather_app.device import MAX_PARTIALS, RefreshState, changed_box, send_image
from weather_app.hw75 import SIZE, VERSION_QUERY, check_display, image_to_packets
from weather_app.renderer import layer, render_display
from weather_app.storage import clean_settings


def report(data):
    return bytes([1, len(data)]) + data.ljust(62, b"\0")


# MessageD2H.version: three version strings and features.eink.
VERSION = report(bytes.fromhex("1108011a0d0a01311201321a013322021001"))


def ack(image_id):
    return report(bytes.fromhex("0608073a0208") + bytes([image_id]))


class ProtocolTests(unittest.TestCase):
    def test_default_off(self):
        self.assertFalse(clean_settings({})["partial_refresh"])
        for invalid in (1, None, "false"):
            with self.assertRaises(ValueError):
                clean_settings({"partial_refresh": invalid})

    def test_one_pixel_bottom_right(self):
        old = Image.new("1", SIZE, 255)
        new = old.copy()
        new.putpixel((127, 295), 0)
        box = changed_box(old, new)
        self.assertEqual(box, (120, 295, 128, 296))
        # x=120, y=295 (varint), width=8, height=1, partial=true.
        encoded = bytes.fromhex("1408072a10080b1a01fe207828a702300838014001")
        self.assertEqual(image_to_packets(new, box=box), [report(encoded)])

    def test_clock_move_and_erasure(self):
        item = layer("clock")
        before = render_display([item], {}, datetime(2026, 12, 18, 9, 59))
        after = render_display([dict(item, x=3)], {}, datetime(2026, 12, 18, 10, 0))
        box = changed_box(before, after)
        self.assertEqual(box[0] % 8, 0)
        self.assertEqual(box[2] % 8, 0)
        restored = before.copy()
        restored.paste(after.crop(box), box)
        self.assertEqual(restored.tobytes(), after.tobytes())
        self.assertIsNone(changed_box(after, restored))

    def test_invalid_regions(self):
        for box in [(-8, 0, 8, 1), (0, 0, 136, 1), (0, 0, 8, 297),
                    (0, -1, 8, 1), (1, 0, 8, 1), (0, 0, 7, 1), (0, 0, 8, 0)]:
            with self.subTest(box=box), self.assertRaises(ValueError):
                image_to_packets(Image.new("1", SIZE), box=box)

    def test_exact_hid_boundary(self):
        image = Image.new("1", SIZE)
        for length in (42, 43, 44):
            packets = image_to_packets(image, box=(0, 0, 8, length))
            self.assertTrue(all(len(p) == 64 for p in packets))
            self.assertEqual([p[1] for p in packets], [61] if length == 42 else [62, length - 43])

    def test_multireport_version(self):
        version = b"\x0a\x3c" + b"A"*60 + bytes.fromhex("12001a0022021001")
        message = bytes([len(version)+4, 8, 1, 26, len(version)]) + version
        device = Mock()
        device.read.side_effect = [report(message[:62]), report(message[62:])]
        check_display(device)
        self.assertEqual(device.read.call_count, 2)


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.hid = self.enterContext(patch("weather_app.device.hid"))
        self.enterContext(patch("weather_app.device._image_ids", count(12)))
        self.info = dict(path=b"screen", usage_page=65300, serial_number="one")
        self.hid.enumerate.return_value = [self.info]
        self.device = self.hid.device.return_value
        self.device.write.return_value = 64
        self.state = RefreshState()
        self.image = Image.new("1", SIZE, 255)
        self.image.putpixel((0, 0), 0)

    def send(self, *replies, **kwargs):
        self.device.reset_mock()
        self.device.read.side_effect = [VERSION, *replies]
        message = send_image(self.image, state=self.state, **kwargs)
        self.device.close.assert_called_once()
        self.assertEqual(self.device.write.call_args_list[0].args[0], VERSION_QUERY)
        return message

    def test_default_full_path(self):
        self.device.read.return_value = [1]
        send_image(self.image)
        self.assertEqual([c.args[0] for c in self.device.write.call_args_list],
                         [VERSION_QUERY, *image_to_packets(self.image)])
        self.device.read.assert_called_once()

    def test_sequence_and_force(self):
        self.assertIn("全屏", self.send(ack(12)))
        self.assertEqual(self.device.write.call_count, 78)
        self.image.putpixel((8, 9), 0)
        self.assertIn("局部刷新 8 × 1", self.send(ack(13)))
        self.assertEqual(self.device.write.call_count, 2)
        self.assertEqual(self.device.write.call_args.args[0],
                         image_to_packets(self.image, box=(8, 9, 16, 10), image_id=13)[0])
        self.device.reset_mock()
        self.assertIn("跳过", send_image(self.image, state=self.state))
        self.device.write.assert_not_called()
        self.assertEqual(self.state.partials, 1)
        self.assertIn("全屏", self.send(ack(14), force_full=True))
        self.assertEqual(self.state.partials, 0)

    def test_large_change_and_ghosting_limit(self):
        self.send(ack(12))
        self.image.paste(0, (0, 0, 128, 148))
        self.assertIn("全屏", self.send(ack(13)))
        for index in range(MAX_PARTIALS):
            self.image.putpixel((index, 200), 0)
            self.assertIn("局部", self.send(ack(14 + index)))
        self.image.putpixel((100, 203), 0)
        self.assertIn("全屏", self.send(ack(14 + MAX_PARTIALS)))
        self.assertEqual(self.state.partials, 0)

    def test_lost_or_wrong_ack_requires_new_full_frame(self):
        self.send(ack(12))
        self.image.putpixel((12, 6), 0)
        with self.assertRaisesRegex(RuntimeError, "超时"):
            self.send([])
        self.device.close.assert_called_once()
        self.assertIsNone(self.state.frame)
        self.assertIn("全屏", self.send(ack(14)))
        self.image.putpixel((6, 6), 0)
        with self.assertRaisesRegex(RuntimeError, "回执"):
            self.send(ack(14))
        self.assertIsNone(self.state.frame)

    def test_interrupted_transfer(self):
        self.send(ack(12))
        self.image.putpixel((6, 6), 0)
        self.device.write.side_effect = [64, 16]
        with self.assertRaisesRegex(RuntimeError, "中断"):
            self.send()
        self.device.close.assert_called_once()
        self.assertIsNone(self.state.frame)

    def test_disconnect_and_replacement(self):
        self.send(ack(12))
        self.info["serial_number"] = "two"
        self.assertIn("全屏", self.send(ack(13)))
        self.hid.enumerate.return_value = []
        with self.assertRaisesRegex(RuntimeError, "未找到"):
            self.send()
        self.assertIsNone(self.state.frame)
        self.hid.enumerate.return_value = [self.info]
        self.assertIn("全屏", self.send(ack(14)))

    def test_missing_display_feature(self):
        self.device.read.return_value = report(bytes.fromhex("0808011a0422020801"))
        with self.assertRaisesRegex(RuntimeError, "墨水屏"):
            send_image(self.image, state=self.state)
        self.device.write.assert_called_once_with(VERSION_QUERY)
        self.device.close.assert_called_once()
