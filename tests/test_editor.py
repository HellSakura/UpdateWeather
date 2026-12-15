import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from weather_app.app import Desk, application
from weather_app.renderer import ASSETS, layer, picture, render_display
from weather_app.storage import load_layout


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = application()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.w = Desk(self.root, tray=False)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.timer.stop()
        self.w.quitting = True
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_drag_resize_undo_and_nudge(self):
        w = self.w
        c = w.canvas
        initial = w.current.copy()
        p = c.selection().center().toPoint()
        QTest.mousePress(c, Qt.LeftButton, pos=p)
        QTest.mouseMove(c, p+QPoint(18,31))
        QTest.mouseRelease(c, Qt.LeftButton, pos=p+QPoint(18,31))
        self.assertGreater(w.current["x"], initial["x"])
        self.assertGreater(w.current["y"], initial["y"])
        w.undo()
        self.assertEqual(w.current, initial)
        p = c.selection().bottomRight().toPoint()
        QTest.mousePress(c, Qt.LeftButton, pos=p)
        QTest.mouseMove(c, p+QPoint(19,21))
        QTest.mouseRelease(c, Qt.LeftButton, pos=p+QPoint(19,21))
        self.assertGreater(w.current["w"], initial["w"])
        self.assertGreater(w.current["h"], initial["h"])
        c.setFocus()
        QTest.keyClick(c, Qt.Key_Right)
        self.assertEqual(w.current["x"], initial["x"]+1)

    def test_select_does_not_mutate_other_layers(self):
        w = self.w
        before, _ = w.snapshot()
        for n in range(len(before)):
            w.layers.setCurrentRow(n)
        self.assertEqual(w.items, before)
        w.change(x=300,y=-10)
        self.assertEqual(w.current["x"]+w.current["w"],128)
        self.assertEqual(w.current["y"],0)

    def test_proportions_and_font_survive_reload(self):
        w = self.w
        w.add("day_text")
        w.fields["w"].setValue(50)
        self.assertEqual(w.current["h"], 20)
        w.lock.click()
        w.fields["h"].setValue(25)
        self.assertEqual(w.current["w"], 50)
        w.lock.click()
        w.change(font="ark")
        w.fields["w"].setValue(41)
        w.commit()
        w.replace(load_layout(w.path))
        self.assertEqual(w.font_choice.currentData(), "ark")
        w.fields["h"].setValue(30)
        self.assertEqual(w.current["w"], 60)

    def test_blank_and_embedded_image_restore(self):
        w = self.w
        w.replace([])
        self.assertTrue(w.commit())
        self.assertEqual(load_layout(w.path),[])
        w.insert(picture(ASSETS / "desk.png"))
        w.add("text")
        w.change(text="试验")
        self.assertTrue(w.commit())
        restored = Desk(self.root, tray=False)
        self.assertEqual(restored.items, w.items)
        self.assertEqual(restored.preview.tobytes(), w.preview.tobytes())
        restored.deleteLater()

    @patch("weather_app.app.send_image")
    def test_preview_isolated_from_background(self, send):
        w = self.w
        w.replace([dict(layer("text"),text="live",rule="always")])
        w.commit()
        w.preview_at(1234)
        w.run_job("push")
        self.assertFalse(w.busy)
        self.assertFalse(w.send_button.isEnabled())
        w.toggle()
        w.background()
        for _ in range(100):
            QTest.qWait(10)
            if not w.busy:
                break
        send.assert_called_once()
        self.assertEqual(w.simulated,1234)

    @patch("weather_app.app.send_image")
    def test_sample_is_never_sent(self, send):
        self.w.run_job("push")
        send.assert_not_called()
        self.assertFalse(self.w.busy)

    @patch("weather_app.app.send_image")
    def test_background_uses_saved_layout(self, send):
        w = self.w
        w.replace([layer("line")])
        w.commit()
        old = w.preview.tobytes()
        w.change(y=1)
        w.toggle()
        w.close()
        self.assertTrue(w.timer.isActive())
        w.background()
        for _ in range(100):
            QTest.qWait(10)
            if not w.busy:
                break
        self.assertFalse(w.busy)
        self.assertEqual(send.call_args.args[0].tobytes(), old)
        w.toggle()
        w.close()
        self.assertFalse(w.timer.isActive())
