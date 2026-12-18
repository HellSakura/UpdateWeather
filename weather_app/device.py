"""HW-75 display updates. Each editor owns one in-memory refresh history."""
from contextlib import closing
from dataclasses import dataclass
from itertools import count

import hid
from PIL import Image, ImageChops

from .hw75 import SIZE, VERSION_QUERY, check_ack, check_display, image_to_packets, monochrome

MAX_PARTIALS = 20
_image_ids = count(12)


@dataclass
class RefreshState:
    frame: Image.Image | None = None
    identity: tuple | None = None
    partials: int = 0

    def reset(self):
        self.frame = None
        self.identity = None
        self.partials = 0


def changed_box(previous, current):
    """In panel coordinates only X needs alignment (display_sw_rotate.c)."""
    box = ImageChops.logical_xor(previous, current).getbbox()
    if not box:
        return None
    left, top, right, bottom = box
    return left // 8 * 8, top, (right + 7) // 8 * 8, bottom


def list_devices():
    return [d for d in hid.enumerate(0x1D50, 0x615E) if d.get("usage_page") == 65300]


def _single_display():
    devices = list_devices()
    if not devices:
        raise RuntimeError("未找到 HW-75，请检查 USB 连接和扩展固件")
    if len(devices) > 1:
        raise RuntimeError("检测到多台 HW-75，请只连接需要更新的设备")
    return devices[0]


def _transfer(path, frame, box, *, confirm):
    device = hid.device()
    device.open_path(path)
    with closing(device):
        if device.write(VERSION_QUERY) != 64:
            raise RuntimeError("设备未响应，请检查固件后重试")
        if confirm:
            check_display(device)
            image_id = next(_image_ids) & 0xffffffff
        else:
            # Keep the original handshake for older full-refresh firmware.
            if not device.read(1000, 2000):
                raise RuntimeError("设备未响应，请检查固件后重试")
            image_id = 11
        for report in image_to_packets(frame, box=box, image_id=image_id):
            if device.write(report) != len(report):
                raise RuntimeError("画面传输中断，请重新连接设备")
        if confirm:
            check_ack(device, image_id)


def send_image(image, *, state=None, force_full=False):
    """Opt into B firmware by passing a state. Never reuse an uncertain frame."""
    frame = monochrome(image)
    box = None
    try:
        info = _single_display()
        identity = (info["path"], info.get("serial_number"), info.get("release_number"))
        if (state is not None and not force_full and state.frame is not None
                and state.identity == identity):
            box = changed_box(state.frame, frame)
            if box is None:
                return "画面未变化，已跳过刷新"
            x, y, right, bottom = box
            if state.partials >= MAX_PARTIALS or (right - x) * (bottom - y) >= SIZE[0] * SIZE[1] // 2:
                box = None
        _transfer(info["path"], frame, box, confirm=state is not None)
    except Exception:
        if state is not None:
            state.reset()
        raise

    if state is not None:
        state.identity = identity
        state.frame = frame
        state.partials = state.partials + 1 if box else 0
    if box:
        return f"已发送到 HW-75 · 局部刷新 {right - x} × {bottom - y} px"
    return "已发送到 HW-75 · 全屏刷新"
