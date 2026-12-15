from datetime import datetime
import unittest

from weather_app.dynamic import expand, schedule_key, slots, shown, requires_weather
from weather_app.renderer import SAMPLE, day_night, layer, validate, render_display
from weather_app.canvas import move_group


class DayNightTests(unittest.TestCase):
    def test_three_periods_and_boundaries(self):
        for h,m,main,following in [(5,59,"150","100"),(6,0,"100","151"),
                                   (17,59,"100","151"),(18,0,"151","305"),(0,0,"150","100")]:
            now = datetime(2026,12,15,h,m)
            _,large,_,small = slots(SAMPLE,now,"fixed")
            self.assertEqual((large[0],small[0]),(main,following))
        morning = datetime(2026,12,15,6,40)
        self.assertEqual(slots(SAMPLE,morning,"solar")[0],"白天")
        self.assertEqual(slots(SAMPLE,morning,"forecast")[0],"夜间")

    def test_overnight_and_calendar(self):
        obj = dict(layer("text"), rule="hours", start=1320, end=360)
        self.assertTrue(shown(obj,{},datetime(2026,12,16,1)))
        self.assertFalse(shown(obj,{},datetime(2026,12,16,6)))
        self.assertEqual(expand("{ordinal} {time12}",{},datetime(2026,12,11,0),"fixed"),"11th 12:00 AM")
        for mode in ("calendar","memo"):
            info = dict(layer("panel"),panel=mode)
            self.assertFalse(requires_weather(info))
            self.assertEqual(render_display([info],{},datetime(2026,3,31)).getextrema(),(0,255))

    def test_layout_roundtrip_and_movement(self):
        layout=day_night()
        self.assertEqual(validate(layout),layout)
        header = [item for item in layout if item["group"] == "日期"]
        original = [(item["x"], item["y"]) for item in header]
        other = [item.copy() for item in layout if item["group"] != "日期"]
        move_group(layout, layout.index(header[0]), 120, 200)
        self.assertEqual(max(item["x"] + item["w"] for item in header), 128)
        offsets = {(item["x"] - x, item["y"] - y) for item, (x, y) in zip(header, original)}
        self.assertEqual(len(offsets), 1)
        self.assertEqual([item for item in layout if item["group"] != "日期"], other)
        self.assertNotEqual(schedule_key(layout,SAMPLE,datetime(2026,12,15,17,59)),
                            schedule_key(layout,SAMPLE,datetime(2026,12,15,18)))
        self.assertTrue(requires_weather(dict(layer("text"),text="{humidity}%")))
