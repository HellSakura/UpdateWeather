"""Full-screen HW-75 HID reports. The first byte is the report ID."""
import hid
from PIL import Image


def image_to_packets(image: Image.Image) -> list[bytes]:
    if image.size != (128, 296):
        raise ValueError("设备画面必须为 128×296 像素。")
    pixels = image.convert("L").point(lambda p: 255 if p >= 128 else 0, "1").tobytes()
    header = bytes.fromhex("013e8d2508072a8825080b1080251a8025")
    reports = [header + pixels[:47]]
    for start in range(47, len(pixels), 62):
        chunk = pixels[start:start + 62]
        # The final report includes one trailing zero in the protocol length.
        prefix = b"\x01\x3e" if len(chunk) == 62 else b"\x01\x28"
        reports.append(prefix + chunk.ljust(62, b"\0"))
    return reports


def list_devices():
    return [d for d in hid.enumerate(0x1D50, 0x615E) if d.get("usage_page") == 65300]


def send_image(image):
    reports = image_to_packets(image)
    devices = list_devices()
    if not devices:
        raise RuntimeError("未找到 HW-75，请检查 USB 连接和扩展固件")
    if len(devices) > 1:
        raise RuntimeError("检测到多台 HW-75，请只连接需要更新的设备")
    device = hid.device()
    device.open_path(devices[0]["path"])
    try:
        query = bytes.fromhex("010504080112").ljust(64, b"\0")
        if device.write(query) != 64 or not device.read(1000, 2000):
            raise RuntimeError("设备未响应，请检查固件后重试")
        for report in reports:
            if device.write(report) != len(report):
                raise RuntimeError("画面传输中断，请重新连接设备")
    finally:
        device.close()
