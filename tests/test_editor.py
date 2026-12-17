import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QTabWidget
from weather_app.app import Desk, application, apply_theme, main
from weather_app.renderer import ASSETS, layer, picture, render_display
from weather_app.storage import load_layout
from weather_app.style import Switch, icon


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

    @patch("weather_app.app.set_startup")
    def test_preferences_tabs_and_login_start(self, set_startup):
        def accept():
            dialog = next(w for w in self.app.topLevelWidgets()
                          if isinstance(w, QDialog) and w.objectName() == "preferences")
            tabs = dialog.findChild(QTabWidget)
            self.assertEqual([tabs.tabText(i) for i in range(tabs.count())],
                             ["通用", "天气与推送"])
            launch = dialog.findChild(Switch, "launchAtLogin")
            self.assertIsNotNone(launch)
            launch.click()
            dialog.accept()

        launch = self.w.config["launch_at_login"]
        QTimer.singleShot(0, accept)
        self.w.configure()
        self.assertNotEqual(self.w.config["launch_at_login"], launch)
        set_startup.assert_called_once_with(not launch)

    def test_light_and_dark_themes_switch_without_tinting_display(self):
        hints = self.app.styleHints()
        self.addCleanup(apply_theme, self.app, hints.colorScheme())
        self.w.preview_at(900)
        self.w.change(visible=False)
        hidden = self.w.layers.currentItem()
        active = next(entry for row in range(self.w.layers.count())
                      if (entry := self.w.layers.item(row)).data(Qt.UserRole) is not None)
        before = self.w.snapshot()
        display = self.w.preview.tobytes()
        image = self.w.canvas.image.copy()
        # Offscreen Qt has no system theme, so exercise the actual signal connection.
        for scheme in (Qt.ColorScheme.Dark, Qt.ColorScheme.Light):
            hints.colorSchemeChanged.emit(scheme)
            self.app.processEvents()
            dark = scheme == Qt.ColorScheme.Dark
            palette = self.w.layers.palette()
            self.assertEqual(palette.color(QPalette.Base).lightness() < 128, dark)
            self.assertEqual(palette.color(QPalette.Text).lightness() > 128, dark)
            tile = self.w.canvas.tile.toImage()
            self.assertEqual(tile.pixelColor(0, 0).lightness() < 128, dark)
            self.assertNotEqual(tile.pixelColor(0, 0), tile.pixelColor(7, 7))
            self.assertEqual(hidden.icon().pixmap(24).toImage(), icon("hidden").pixmap(24).toImage())
            thumbnail = active.icon().pixmap(60, 44).toImage()
            self.assertTrue(any(thumbnail.pixelColor(x, y).alpha() == 0
                                for y in range(thumbnail.height()) for x in range(thumbnail.width())))
            expected = QColor(self.w.layers.palette().color(QPalette.Text))
            self.assertTrue(any(
                thumbnail.pixelColor(x, y).alpha() == 255
                and thumbnail.pixelColor(x, y).getRgb() == expected.getRgb()
                for y in range(thumbnail.height()) for x in range(thumbnail.width())))
            self.assertEqual(self.w.preview.tobytes(), display)
            self.assertEqual(self.w.canvas.image, image)
            self.assertEqual(self.w.snapshot(), before)
            self.assertEqual(self.w.simulated, 900)

    def test_thin_layer_icons_survive_downscaling(self):
        self.w.replace([layer("line"), dict(layer("line"), x=0, y=0, w=1, h=296)])
        layers = self.w.layers
        for row in range(2):
            image = layers.item(row).icon().pixmap(layers.iconSize()).toImage()
            self.assertFalse(image.isNull())
            self.assertGreater(image.pixelColor(image.width() // 2, image.height() // 2).alpha(), 0)

    def test_theme_change_keeps_running_timer_and_pause_icon(self):
        original_scheme = self.app.styleHints().colorScheme()
        try:
            self.w.replace([layer("line")])
            self.w.commit()
            self.w.toggle()
            timer_id = self.w.timer.timerId()
            apply_theme(self.app, Qt.ColorScheme.Dark)
            self.app.processEvents()
            self.assertTrue(self.w.timer.isActive())
            self.assertEqual(self.w.timer.timerId(), timer_id)
            self.assertEqual(self.w.auto_button.icon().pixmap(24).toImage(), icon("pause").pixmap(24).toImage())
        finally:
            self.w.toggle()
            apply_theme(self.app, original_scheme)

    @patch("weather_app.app.set_startup")
    def test_cancel_preferences_does_not_change_login_start(self, set_startup):
        def cancel():
            dialog = next(w for w in self.app.topLevelWidgets()
                          if isinstance(w, QDialog) and w.objectName() == "preferences")
            dialog.findChild(Switch, "launchAtLogin").click()
            dialog.reject()

        config = self.w.config.copy()
        QTimer.singleShot(0, cancel)
        self.w.configure()
        self.assertEqual(self.w.config, config)
        set_startup.assert_not_called()

    @patch("weather_app.app.save", side_effect=OSError("read-only"))
    @patch("weather_app.app.set_startup")
    def test_failed_settings_save_rolls_back_login_start(self, set_startup, save):
        def accept():
            dialog = next(w for w in self.app.topLevelWidgets()
                          if isinstance(w, QDialog) and w.objectName() == "preferences")
            dialog.findChild(Switch, "launchAtLogin").click()
            dialog.accept()

        config = self.w.config.copy()
        QTimer.singleShot(0, accept)
        self.w.configure()
        self.assertEqual(self.w.config, config)
        self.assertEqual([call.args for call in set_startup.call_args_list],
                         [(True,), (False,)])
        save.assert_called_once()

    @patch("weather_app.app.QApplication.exec", return_value=0)
    @patch("weather_app.app.Desk")
    def test_background_start_hides_only_when_tray_is_available(self, desk, execute):
        window = desk.return_value
        window.tray = MagicMock()
        window.tray.isVisible.return_value = True
        with patch("weather_app.app.sys.argv", ["WeatherDesk", "--background"]):
            main()
        window.show.assert_not_called()
        execute.assert_called_once()

        desk.reset_mock()
        execute.reset_mock()
        window = desk.return_value
        window.tray = None
        with patch("weather_app.app.sys.argv", ["WeatherDesk", "--background"]):
            main()
        window.show.assert_called_once()
        execute.assert_called_once()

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
