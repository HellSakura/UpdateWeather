"""Layout rules are evaluated on a single timestamp per frame."""
import calendar
import re
from datetime import datetime, timedelta, timezone

MODES = {"fixed": "固定 06–18 时", "solar": "日出日落", "forecast": "预报 07–19 时"}
RULES = {"always": "始终显示", "day": "仅白天", "night": "仅夜间",
         "weekday": "周一至周五", "weekend": "周六和周日", "hours": "指定时段",
         "雨": "实况有雨", "雪": "实况有雪", "晴": "实况晴天", "云": "实况多云 / 少云"}
PANELS = {"forecast": "三日预报", "calendar": "像素月历", "memo": "备忘"}
DATES = {"year": "年份", "month": "月份", "day": "日期", "weekday": "星期",
         "time": "时间", "month_en": "英文月份", "ordinal": "英文日期", "weekday_en": "英文星期"}
METRICS = {"city": "城市", "weather": "实况天气", "temp_now": "当前温度", "humidity": "湿度",
           "feels_like": "体感温度", "temp_max": "最高温度", "temp_min": "最低温度",
           "phase": "当前时段", "next": "下一时段", "primary": "本时段天气",
           "secondary": "下时段天气", "sunrise": "日出", "sunset": "日落"}
FORMATS = {
    "year_month": ("{year}.{month}", "{year} / {month}", "{month_en} {year}", "{year}年{month}月"),
    "year": ("{year}", "{yy}", "{year_cn}"),
    "month": ("{month_en}", "{month}", "{month_full}", "{month_cn}"),
    "day": ("{ordinal}", "{day}", "{day_cn}"),
    "week": ("{weekday_en}", "{weekday_caps}", "{weekday}", "{weekday_long}"),
    "clock": ("{time}", "{time12}"),
}
DEFAULTS = {"rule": "always", "start": 540, "end": 1080, "mode": "fixed", "group": ""}
TOKEN = re.compile(r"\{([a-z_0-9]+)\}")
MONTHS = "January February March April May June July August September October November December".split()
WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def clock_now(data):
    offset = (data or {}).get("offset")
    return datetime.now(timezone(timedelta(minutes=offset))) if offset is not None else datetime.now()


def requires_weather(i):
    return (i["kind"] in {"day_icon", "night_icon", "day_text", "night_text", "temp_min",
                          "temp_max", "current_temp", "primary_icon", "secondary_icon", "humidity", "feels_like"}
            or i.get("panel") == "forecast" or i.get("rule") in ("雨","雪","晴","云")
            or (i.get("mode") == "solar" and i.get("rule") in ("day","night"))
            or (i.get("panel","memo") == "memo" and bool(set(TOKEN.findall(i.get("text",""))) & METRICS.keys())))


def schedule_key(items, data, now):
    """Track phase boundaries independently of the regular polling interval."""
    data = today_data(data or {}, now)
    state = []
    for i in items:
        if not i["visible"]:
            continue
        if i["rule"] in ("hours","weekday","weekend","day","night"):
            state.append(shown(i, data, now))
        if (i["kind"] in ("primary_icon","secondary_icon")
                or set(TOKEN.findall(i.get("text",""))) & {"phase","next","primary","secondary"}):
            state.append(period(data, now, i["mode"]))
    return tuple(state)


def minutes(value):
    hour, minute = value.split(":")
    return int(hour)*60 + int(minute)


def today_data(data, now):
    days = data.get("days", [])
    start = next((j for j,d in enumerate(days) if d.get("date") == now.date().isoformat()), 0)
    if not days:
        return data
    return dict(data, **days[start], days=days[start:], previous=days[start-1] if start else None)


def period(data, now, mode):
    start, end = (420, 1140) if mode == "forecast" else (360, 1080)
    if mode == "solar" and data.get("sunrise") and data.get("sunset"):
        start, end = minutes(data["sunrise"]), minutes(data["sunset"])
    minute = now.hour*60 + now.minute
    return "early" if minute < start else "day" if minute < end else "late"


def shown(i, data, now):
    if not i["visible"]:
        return False
    rule = i.get("rule", "always")
    if rule == "always":
        return True
    if rule in ("day", "night"):
        return (period(data, now, i["mode"]) == "day") == (rule == "day")
    if rule in ("weekday", "weekend"):
        return (now.weekday() < 5) == (rule == "weekday")
    if rule == "hours":
        start, end = i["start"], i["end"]
        minute = now.hour*60 + now.minute
        return start <= minute < end if start < end else minute >= start or minute < end
    return rule in data.get("text_now", "")


def slots(data, now, mode):
    def pair(day, key):
        return day.get("icon_"+key, ""), day.get("text_"+key, "—")
    part = period(data, now, mode)
    if part == "day":
        return "白天", pair(data, "day"), "今晚", pair(data, "night")
    if part == "early":
        previous = data.get("previous")
        night = pair(previous, "night") if previous else pair(data, "now")
        return "夜间", night, "今早", pair(data, "day")
    days = data.get("days", [])
    return "夜间", pair(data, "night"), "明早", pair(days[1] if len(days)>1 else {}, "day")


def expand(text, data, now, mode):
    if "{" not in text:
        return text
    cn = "零一二三四五六七八九"
    def number(n):
        tens, one = divmod(n, 10)
        return (cn[tens] if tens > 1 else "") + ("十" if tens else "") + (cn[one] if one else "")
    day = now.day
    suffix = "th" if 11 <= day <= 13 else {1:"st", 2:"nd", 3:"rd"}.get(day%10, "th")
    month, week = MONTHS[now.month-1], WEEK[now.weekday()]
    weekday = "一二三四五六日"[now.weekday()]
    phase, primary, following, secondary = slots(data, now, mode)
    values = {k: data.get(k) or "—" for k in METRICS}
    values.update(year=now.year, yy=f"{now.year%100:02}", year_cn="".join("〇一二三四五六七八九"[int(c)] for c in str(now.year)),
                  month=f"{now.month:02}", month_en=month[:3].upper(), month_full=month, month_cn=number(now.month)+"月",
                  day=f"{day:02}", day_cn=number(day), ordinal=f"{day}{suffix}",
                  weekday="周"+weekday, weekday_long="星期"+weekday, weekday_en=week[:3]+".", weekday_caps=week.upper(),
                  time=f"{now:%H:%M}", time12=f"{now.hour%12 or 12}:{now.minute:02} {'AM' if now.hour<12 else 'PM'}",
                  weather=data.get("text_now","—"), phase=phase, next=following, primary=primary[1], secondary=secondary[1])
    return TOKEN.sub(lambda m: str(values.get(m[1], m[0])), text)


def draw_panel(item, data, now, lettering, icon):
    from PIL import Image, ImageOps, ImageDraw
    frame = Image.new("L", (120, 78), 255)
    draw = ImageDraw.Draw(frame)
    def put(value, x, y, w, h, inverse=False, wrap=False):
        part = lettering(value, "fusion", (w,h), wrap)
        frame.paste(ImageOps.invert(part) if inverse else part, (x,y))
    if item["panel"] == "calendar":
        weeks = calendar.Calendar(0).monthdayscalendar(now.year, now.month)
        for col, name in enumerate("一二三四五六日"):
            put(name, col*17, 0, 16, 11, True)
            for row, week in enumerate(weeks):
                if week[col]:
                    put(str(week[col]), col*17, 12+row*11, 16, 11, week[col]==now.day)
    elif item["panel"] == "memo":
        put("备忘",0,2,30,14,True)
        put(expand(item["text"], data, now, item["mode"]),0,21,120,53,wrap=True)
        draw.line((0,77,119,77),fill=0)
    else:
        for n, title in enumerate(("今天","明天","后天")):
            x = n*40
            put(title,x,1,40,14,n==0)
            if n >= len(data.get("days", [])):
                put("—",x,24,40,20)
                continue
            d = data["days"][n]
            frame.paste(icon(d["icon_day"], d["text_day"], (28,28)),(x+6,18))
            put(d["text_day"], x,47,40,16,wrap=True)
            put(f"{d['temp_min']}/{d['temp_max']}°", x,65,40,12)
    return frame.resize((item["w"],item["h"]),Image.Resampling.NEAREST)
