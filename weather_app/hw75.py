"""HW-75 Dynamic USB protocol (xingrz, config/proto/usb_comm.proto, ac52685).

HID report 1 carries a count and up to 62 bytes of a delimited protobuf.
Only the integer and length-delimited fields of Version and EinkImage are used.
"""
from io import BytesIO

from PIL import Image

SIZE = (128, 296)
VERSION_QUERY = bytes.fromhex("010504080112").ljust(64, b"\0")


def _varint(n):
    data = bytearray()
    while n >= 128:
        data.append(128 | (n & 127))
        n >>= 7
    data.append(n)
    return bytes(data)


def _delimited(data):
    return _varint(len(data)) + data


def _reports(message, *, pad):
    data = _delimited(message) + (b"\0" if pad else b"")
    # The receiver dispatches only on a short report, including a zero-length
    # terminator when the encoded message ends exactly on a 62-byte boundary.
    for offset in range(0, len(data) + 1, 62):
        chunk = data[offset:offset + 62]
        yield bytes((1, len(chunk))) + chunk.ljust(62, b"\0")


def monochrome(image: Image.Image):
    if image.size != SIZE:
        raise ValueError("设备画面必须为 128×296 像素。")
    if image.mode == "1":
        return image.copy()
    return image.convert("L").point(lambda p: 255 if p >= 128 else 0, "1")


def image_to_packets(image: Image.Image, *, box=None, image_id=11) -> list[bytes]:
    """Encode a full frame or a byte-aligned PIL crop from that frame."""
    if not 0 <= image_id <= 0xffffffff:
        raise ValueError("画面编号超出范围")
    if image.size != SIZE or image.mode != "1":
        image = monochrome(image)
    payload = b"\x08" + _varint(image_id)
    if box is None:
        # Preserve Weather Desk's original full-frame byte count and final pad.
        bits = image.tobytes()
        payload += b"\x10" + _varint(len(bits)) + b"\x1a" + _delimited(bits)
    else:
        x, y, right, bottom = box
        if not (0 <= x < right <= SIZE[0] and 0 <= y < bottom <= SIZE[1]) or x % 8 or right % 8:
            raise ValueError("局刷区域越界或横向未按 8 像素对齐")
        payload += b"\x1a" + _delimited(image.crop(box).tobytes())
        for tag, value in enumerate((x, y, right - x, bottom - y, 1), start=4):
            payload += bytes((tag << 3,)) + _varint(value)
    return list(_reports(b"\x08\x07\x2a" + _delimited(payload), pad=box is None))


def _read_int(stream):
    result = 0
    for shift in range(0, 35, 7):
        byte = stream.read(1)
        if not byte:
            break
        result |= (byte[0] & 127) << shift
        if byte[0] < 128:
            return result
    raise ValueError("HW-75 响应中的整数无效")


def _fields(data):
    stream = BytesIO(data)
    fields = {}
    while stream.tell() < len(data):
        tag = _read_int(stream)
        field, wire = divmod(tag, 8)
        if field and wire == 0:
            fields[field] = _read_int(stream)
        elif field and wire == 2:
            length = _read_int(stream)
            fields[field] = stream.read(length)
            if len(fields[field]) != length:
                raise ValueError("HW-75 响应不完整")
        else:
            raise ValueError("HW-75 响应格式错误")
    return fields


def _response(device, timeout):
    # D2H has a declared message length. Unlike H2D, it may end on a full report.
    data = bytearray()
    total = None
    while total is None or len(data) < total:
        report = bytes(device.read(64, timeout))
        if not report:
            raise RuntimeError("HW-75 响应超时，请检查连接后重试")
        if len(report) < 2 or report[0] != 1 or not 0 < report[1] <= min(62, len(report) - 2):
            raise ValueError("HW-75 响应包无效")
        data.extend(report[2:2 + report[1]])
        if total is None:
            stream = BytesIO(data)
            length = _read_int(stream)
            if not 0 < length <= 4096:
                raise ValueError("HW-75 响应长度无效")
            start = stream.tell()
            total = start + length
        if len(data) < total and report[1] != 62:
            raise ValueError("HW-75 响应不完整")
        timeout = 300
    return _fields(data[start:total])


def check_display(device):
    reply = _response(device, 2000)
    if reply.get(1) != 1 or not isinstance(reply.get(3), bytes):
        raise RuntimeError("未收到 HW-75 固件信息，请重新连接设备")
    features = _fields(reply[3]).get(4)
    if not isinstance(features, bytes) or _fields(features).get(2) != 1:
        raise RuntimeError("固件未报告墨水屏支持，请检查扩展固件或关闭局部刷新")


def check_ack(device, image_id):
    # handler_eink.c echoes the image id, not a panel-level success flag.
    reply = _response(device, 6000)
    if (reply.get(1) != 7 or not isinstance(reply.get(7), bytes)
            or _fields(reply[7]).get(1) != image_id):
        raise RuntimeError("画面回执不匹配，请重试全屏刷新")
