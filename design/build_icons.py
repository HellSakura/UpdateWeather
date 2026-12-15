"""Render the full-bleed SVG master for desktop and menu bar use."""
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'img'
ART = ROOT / 'design' / 'weather-desk.svg'
SIZE = 2048


def render(svg):
    renderer = QSvgRenderer(QByteArray(svg))
    assert renderer.isValid()
    frame = QImage(SIZE, SIZE, QImage.Format_RGBA8888)
    frame.fill(Qt.transparent)
    with QPainter(frame) as painter:
        renderer.render(painter)
    return Image.frombytes('RGBA', (SIZE, SIZE), bytes(frame.bits()))


def tile(master):
    # Continuous corners for desktop surfaces that don't mask the artwork.
    outline = """M324 0H700C804 0 851 9 896 33C937 55 969 87 991 128C1015 173 1024 220 1024 324V700
      C1024 804 1015 851 991 896C969 937 937 969 896 991C851 1015 804 1024 700 1024H324
      C220 1024 173 1015 128 991C87 969 55 937 33 896C9 851 0 804 0 700V324
      C0 220 9 173 33 128C55 87 87 55 128 33C173 9 220 0 324 0Z"""
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
    mask = render(f'{svg}<path d="{outline}"/></svg>'.encode())
    rim = render(f'''{svg}
      <defs><linearGradient id="light" x1="0" y1="0" x2=".65" y2="1">
        <stop stop-color="#FFFFFF" stop-opacity=".68"/>
        <stop offset=".62" stop-color="#FFFFFF" stop-opacity=".06"/>
        <stop offset="1" stop-color="#94DFFF" stop-opacity=".36"/>
      </linearGradient></defs>
      <path d="{outline}" fill="none" stroke="url(#light)" stroke-width="22"/>
    </svg>'''.encode())
    icon = master.copy()
    icon.alpha_composite(rim)
    icon.putalpha(mask.getchannel('A'))
    return icon


def scale(image, side):
    return image.resize((side, side), Image.Resampling.LANCZOS)


def preview(icon, menu):
    board = Image.new("RGB", (720, 356), "#f3f5fc")
    ImageDraw.Draw(board).rectangle((360, 0, 719, 355), fill="#131932")
    for x in (0, 360):
        for cx, cy, n in [(180, 148, 240), (80, 304, 48), (147, 304, 32),
                          (202, 304, 24), (249, 304, 16)]:
            sample = scale(icon, n)
            board.paste(sample, (x+cx-n//2, cy-n//2), sample)
        board.paste("white" if x else "black", (x+275, 286, x+311, 322), menu.getchannel("A"))
    board.save(ROOT / "docs" / "logo.png")


def main():
    icon = scale(tile(render(ART.read_bytes())), 1024)
    icon.save(ASSETS / 'desk.png')
    icon.save(ASSETS / 'desk.ico', sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    # Reserve the outer margin for the macOS Dock.
    dock = Image.new("RGBA", icon.size)
    dock.alpha_composite(scale(icon, 824), (100, 100))
    dock.save(ASSETS / 'desk.icns')
    dock.save(ASSETS / 'desk-dock.png')
    menu = scale(render(ART.with_name('menu.svg').read_bytes()), 36)
    menu.save(ASSETS / 'desk-menu.png')
    scale(icon, 16).save(ASSETS / 'desk-small.png')
    preview(icon, menu)


if __name__ == '__main__':
    main()
