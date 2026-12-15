"""Each layer has a stable bounding box in physical panel pixels."""
import base64
import re
from .dynamic import (DEFAULTS, FORMATS, MODES, PANELS, RULES, clock_now, draw_panel,
                      expand, shown, slots, today_data)
from functools import lru_cache
from math import ceil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

WIDTH, HEIGHT = 128, 296
ASSETS = Path(__file__).resolve().parent.parent / "img"
SAMPLE = dict(temp_min="18", temp_max="26", temp_now="22", text_day="晴",
              text_night="多云", icon_day="100", icon_night="151", text_now="晴", icon_now="150",
              city="天津", feels_like="24", humidity="63", sunrise="06:32", sunset="17:15")
SAMPLE["days"] = [SAMPLE.copy(), dict(SAMPLE, text_day="小雨", icon_day="305", temp_max="23"),
                  dict(SAMPLE, text_day="多云", icon_day="101", temp_min="17")]
# Name, native dimensions, optional origin on the classic layout
CATALOG = {
    "date": ("日期", 120, 14, (4, 9)),
    "weekday": ("星期", 100, 16, (14, 32)),
    "day_icon": ("白天图标", 52, 52, (6, 96)),
    "night_icon": ("夜间图标", 52, 52, (70, 96)),
    "day_text": ("白天天气", 60, 24, (2, 158)),
    "night_text": ("夜间天气", 60, 24, (66, 158)),
    "temp_min": ("最低温度", 44, 14, (10, 196)),
    "temp_max": ("最高温度", 44, 14, (74, 196)),
    "current_label": ("当前气温标题", 104, 24, (12, 220)),
    "current_temp": ("当前温度", 44, 14, (42, 261)),
    "wave": ("天气分隔符", 12, 24, (58, 158)),
    "wave2": ("温度分隔符", 12, 24, (58, 190)),
    "clock": ("时钟", 88, 22, None),
    "text": ("自定义文字", 96, 20, None),
    "image": ("图片", 72, 72, None),
    "line": ("直线", 104, 1, None),
    "year_month": ("年月", 58, 12, None),
    "year": ("年份", 59, 26, None),
    "month": ("月份", 57, 26, None),
    "day": ("日期数字", 57, 32, None),
    "week": ("星期文字", 59, 32, None),
    "primary_icon": ("当前时段图标", 52, 52, None),
    "secondary_icon": ("下一时段图标", 30, 30, None),
    "feels_like": ("体感温度", 52, 28, None),
    "humidity": ("相对湿度", 36, 21, None),
    "panel": ("信息栏", 120, 78, None),
}
FONTS = {"fusion": ("缝合像素", "fusion-pixel-10px-monospaced-zh_hans.ttf", 10),
         "ark": ("方舟像素", "ark-pixel-12px-monospaced-zh_hans.ttf", 12)}
TYPE_LAYERS = {"day_text", "night_text", "text", "feels_like", "humidity", *FORMATS}


def layer(kind):
    _, w, h, origin = CATALOG[kind]
    x, y = origin or ((WIDTH - w) // 2, (HEIGHT - h) // 2)
    if kind == "clock":
        y = 60
    item = dict(DEFAULTS, kind=kind, x=x, y=y, w=w, h=h, visible=True, invert=False)
    if kind in FORMATS:
        item["format"] = FORMATS[kind][0]
    if kind == "panel":
        item.update(panel="forecast", text="记得给花浇水", y=215)
    item["aspect"] = None if kind == "line" else [w, h]
    if kind in TYPE_LAYERS:
        item["font"] = "fusion"
    if kind == "text":
        item["text"] = "你好，世界"
    return item


def classic():
    return [layer(k) for k, entry in CATALOG.items() if entry[3]]


def date_header():
    # Align the top of the year/month and the baseline of the weekday
    # with the five-times magnified Ark digits on the left.
    items = []
    for kind, x, y, w, h, fmt in (
        ("day", 6, 4, 60, 60, "{day}"),
        ("year_month", 66, 12, 58, 12, "{year}.{month}"),
        ("week", 66, 30, 58, 24, "{weekday}"),
    ):
        items.append(dict(layer(kind), x=x, y=y, w=w, h=h, aspect=[w, h],
                          font="ark", format=fmt, group="日期"))
    return items


def day_night():
    items = date_header()
    def put(kind, x, y, w=None, h=None, **options):
        i = layer(kind)
        i.update(x=x, y=y, w=w or i["w"], h=h or i["h"], **options)
        if i["aspect"]:
            i["aspect"] = [i["w"], i["h"]]
        items.append(i)

    for y in (68, 160, 211):
        put("line", 4, y, 120)
    put("text", 3, 76, 52, 13, text="体感温度", font="ark")
    put("feels_like", 3, 93, font="ark")
    put("text", 3, 126, 52, 13, text="高 {temp_max}°", font="ark")
    put("text", 3, 142, 52, 13, text="低 {temp_min}°", font="ark")
    put("primary_icon", 68, 76)
    put("text", 62, 131, 64, 26, text="{phase} {primary}")
    put("text", 3, 169, 36, 12, text="气温")
    put("text", 41, 169, 36, 12, text="湿度")
    put("text", 3, 184, 36, 21, text="{temp_now}°")
    put("humidity", 41, 184)
    put("secondary_icon", 89, 164)
    put("text", 84, 196, 40, 10, text="{next}")
    put("panel", 4, 215)
    return items


def constrain(item):
    for coord, dimension, limit in (("x", "w", WIDTH), ("y", "h", HEIGHT)):
        item[dimension] = min(limit, max(1, item[dimension]))
        item[coord] = min(limit - item[dimension], max(0, item[coord]))
    return item


def resize(item, width=None, height=None, corner="br"):
    """Keep the opposite corner fixed and round only the final pixel sizes."""
    left, top = "l" in corner, "t" in corner
    x = item["x"] + (item["w"] if left else 0)
    y = item["y"] + (item["h"] if top else 0)
    max_w, max_h = x if left else WIDTH-x, y if top else HEIGHT-y
    if item.get("aspect"):
        a, b = item["aspect"]
        if width is None:
            scale = height / b
        elif height is None:
            scale = width / a
        else:
            # Project the pointer onto the locked diagonal.
            scale = (width*a + height*b) / (a*a + b*b)
        scale = min(scale, max_w/a, max_h/b)
        width, height = a*scale, b*scale
    w = item["w"] if width is None else max(1, min(max_w, round(width)))
    h = item["h"] if height is None else max(1, min(max_h, round(height)))
    item.update(x=x-w if left else x, y=y-h if top else y, w=w, h=h)


def validate(items):
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("布局应包含 0 到 100 个图层")
    result = []
    for obj in items:
        item = layer(obj["kind"])
        if "format" in item and obj.get("format", item["format"]) not in FORMATS[item["kind"]]:
            raise ValueError("日期格式无效")
        for field, default in item.items():
            if field in ("aspect", "font"):
                continue
            if field in (*DEFAULTS, "format") and field not in obj:
                continue
            if type(obj.get(field)) is not type(default):
                raise ValueError("图层属性无效")
            item[field] = obj[field]
        if (item["mode"] not in MODES or item["rule"] not in RULES or len(item["group"]) > 32
                or not 0 <= item["start"] < 1440 or not 0 <= item["end"] < 1440
                or item.get("panel", "forecast") not in PANELS):
            raise ValueError("显示规则或信息栏无效")
        constrain(item)
        aspect = obj.get("aspect", [item["w"], item["h"]] if item["aspect"] else None)
        if aspect is not None and not (isinstance(aspect, list) and len(aspect) == 2
                                       and all(type(v) is int and 1 <= v <= HEIGHT for v in aspect)):
            raise ValueError("图层宽高比无效")
        item["aspect"] = aspect
        if "font" in item:
            item["font"] = obj.get("font", "fusion")
            if item["font"] not in FONTS:
                raise ValueError("未知像素字体")
        if item["kind"] == "image":
            item["bits"] = obj["bits"]
            if not isinstance(item["bits"], str) or len(base64.b64decode(item["bits"], validate=True)) != 4736:
                raise ValueError("图片数据损坏")
        if len(item.get("text", "")) > 64:
            raise ValueError("文字最多 64 个字符")
        result.append(item)
    return result


def picture(path):
    with Image.open(path) as source:
        if source.width * source.height > 25000000:
            raise ValueError("请选择小于 2500 万像素的图片")
        rgba = ImageOps.exif_transpose(source).convert("RGBA")
        white = Image.new("L", rgba.size, 255)
        white.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
    item = layer("image")
    item["w"], item["h"] = ImageOps.contain(white, (WIDTH, HEIGHT)).size
    item["aspect"] = [item["w"], item["h"]]
    item["x"], item["y"] = (WIDTH - item["w"]) // 2, (HEIGHT - item["h"]) // 2
    item["bits"] = base64.b64encode(white.resize((WIDTH, HEIGHT)).convert("1").tobytes()).decode()
    return item


@lru_cache(maxsize=96)
def asset(filename):
    with Image.open(ASSETS / filename) as im:
        return im.convert("L")


@lru_cache(maxsize=2)
def typeface(key):
    _, filename, pixels = FONTS[key]
    return ImageFont.truetype(str(ASSETS / filename), pixels)


@lru_cache(maxsize=256)
def lettering(text, face, size, wrap=False):
    """Fit whole pixel cells. Prefer integer magnification and balanced lines."""
    text = text[:64] or " "
    font = typeface(face)
    missing = bytes(font.getmask(chr(0x10ffff)))
    if any(bytes(font.getmask(c)) == missing for c in text):
        other = typeface("ark" if face == "fusion" else "fusion")
        if all(bytes(other.getmask(c)) != bytes(other.getmask(chr(0x10ffff))) for c in text):
            font = other
    w, h = size
    best = None
    for rows in range(1, (len(text) if wrap else 1)+1):
        cols = ceil(len(text)/rows)
        lines = [text[i:i+cols] for i in range(0, len(text), cols)]
        width = max(1, max(ceil(font.getlength(s)) for s in lines))
        height = len(lines)*font.size
        fit = min(w/width, h/height)
        scale = int(fit) if fit >= 1 else fit
        if best is None or scale > best[0]:
            best = scale, lines, width, height
        if len(lines)*font.size > h and scale < best[0]:
            break
    scale, lines, width, height = best
    ink = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(ink)
    for row, line in enumerate(lines):
        draw.text(((width-round(font.getlength(line)))//2, row*font.size), line, font=font, fill=0)
    target = max(1, round(width*scale)), max(1, round(height*scale))
    part = ink.resize(target, Image.Resampling.NEAREST)
    frame = Image.new("L", size, 255)
    frame.paste(part, ((w-part.width)//2, (h-part.height)//2))
    return frame


def strip(value, temperature=False):
    parts = [asset((("minus" if temperature else "line") if c == "-" else c) + ".png") for c in value]
    if temperature:
        parts.append(asset("temp_unit.png"))
    im = Image.new("L", (sum(i.width for i in parts), 14), 255)
    x = 0
    for part in parts:
        im.paste(part, (x, 0))
        x += part.width
    return im


def weather_icon(code, text, size):
    if re.fullmatch(r"[0-9]{3,4}", code) and (ASSETS / (code + ".jpg")).is_file():
        return ImageOps.pad(asset(code + ".jpg"), size, method=Image.Resampling.NEAREST, color=255)
    return lettering(text, "fusion", size, True)


def content(item, data, now):
    k = item["kind"]
    size = item["w"], item["h"]
    if k == "panel":
        return draw_panel(item, data, now, lettering, weather_icon)
    if k in ("primary_icon", "secondary_icon"):
        periods = slots(data, now, item["mode"])
        return weather_icon(*periods[1 if k == "primary_icon" else 3], size)
    if k in FORMATS or k in ("text", "feels_like", "humidity"):
        pattern = {"feels_like": "{feels_like}°", "humidity": "{humidity}%"}.get(k, item.get("format",item.get("text")))
        value = expand(pattern, data, now, item["mode"])
        return lettering(value, item["font"], size, k == "text" and len(value) > 6)
    if k == "date":
        return strip(now.date().isoformat())
    if k == "weekday":
        return asset("Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()[now.weekday()] + ".png")
    if k in ("temp_min", "temp_max", "current_temp"):
        return strip(str(int(data["temp_now" if k == "current_temp" else k])), True)
    if k.endswith(("_icon", "_text")):
        period, mode = k.split("_")
        text = data["text_" + period]
        if mode == "icon":
            code = data["icon_" + period]
            if re.fullmatch(r"[0-9]{3,4}", code) and (ASSETS / (code + ".jpg")).is_file():
                return asset(code + ".jpg")
        return lettering(text, item.get("font", "fusion"), (item["w"], item["h"]), True)
    if k == "image":
        return Image.frombytes("1", (WIDTH, HEIGHT), base64.b64decode(item["bits"])).convert("L")
    if k == "line":
        return Image.new("L", (1, 1), 0)
    return asset("nowtemp.png" if k == "current_label" else "wave.png")


def render_display(items, data, now=None):
    now = now or clock_now(data)
    data = today_data(data or {}, now)
    screen = Image.new("L", (WIDTH, HEIGHT), 255)
    for item in items:
        if not shown(item, data, now):
            continue
        kind = item["kind"]
        size = (item["w"], item["h"])
        image = content(item, data, now)
        if kind in TYPE_LAYERS or kind == "panel" or (kind.endswith("_icon") and image.size == size):
            part = image
        elif kind in ("image", "line"):
            part = image.resize(size, Image.Resampling.NEAREST)
        else:
            _, w, h, _ = CATALOG[kind]
            bbox = ImageOps.invert(image).getbbox()
            if bbox:
                image = image.crop(bbox)
            if image.width > w or image.height > h:
                image = ImageOps.contain(image, (w, h), method=Image.Resampling.NEAREST)
            frame = Image.new("L", (w, h), 255)
            frame.paste(image, ((w-image.width)//2, (h-image.height)//2))
            part = frame.resize(size, Image.Resampling.NEAREST)
        x, y = item["x"], item["y"]
        if item["invert"]:
            part = ImageOps.invert(part)
        elif kind != "image":
            part = ImageChops.darker(part, screen.crop((x, y, x+size[0], y+size[1])))
        screen.paste(part, (x, y))
    return screen.point(lambda v: 255 if v >= 128 else 0, "1")
