from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPalette
from PySide6.QtWidgets import QWidget

from .renderer import HEIGHT, WIDTH, resize


def bitmap(image):
    gray = image.convert("L")
    return QImage(gray.tobytes(), gray.width, gray.height, gray.width, QImage.Format_Grayscale8).copy()


def move_group(items, index, x, y):
    member = items[index]
    group = [i for i in items if member["group"] and i["group"] == member["group"]] or [member]
    for axis, dim, target, edge in (("x","w",x,WIDTH), ("y","h",y,HEIGHT)):
        low = -min(i[axis] for i in group)
        high = edge - max(i[axis] + i[dim] for i in group)
        delta = max(low, min(high, target - member[axis]))
        for i in group:
            i[axis] += delta


class Canvas(QWidget):
    selected = Signal(int)
    began = Signal()
    moved = Signal()
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(270, 380)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.items = []
        self.active = []
        self.index = -1
        self.image = QImage()
        self.drag = None
        self.grid = False
        self.guides = []
        self.update_tile()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange:
            self.update_tile()

    def update_tile(self):
        palette = self.palette()
        self.tile = QPixmap(16, 16)
        self.tile.fill(palette.color(QPalette.Window))
        with QPainter(self.tile) as painter:
            painter.fillRect(7, 7, 2, 2, palette.color(QPalette.AlternateBase))

    def geometry_px(self):
        scale = min((self.height()-62)/HEIGHT, (self.width()-64)/WIDTH)
        origin = QPointF(round((self.width()-scale*WIDTH)/2), round((self.height()-scale*HEIGHT)/2))
        return origin, scale

    def selection(self):
        if self.index >= 0:
            i = self.items[self.index]
            if self.active[self.index]:
                origin, s = self.geometry_px()
                return QRectF(origin.x()+i["x"]*s, origin.y()+i["y"]*s, i["w"]*s, i["h"]*s)
        return QRectF()

    def paintEvent(self, event):
        p = QPainter(self)
        p.drawTiledPixmap(self.rect(), self.tile)
        o, s = self.geometry_px()
        sheet = QRectF(o.x(), o.y(), s*WIDTH, s*HEIGHT)
        p.setPen(Qt.NoPen)
        for n in range(12, 0, -1):
            p.setBrush(QColor(28, 39, 63, 4))
            p.drawRoundedRect(sheet.adjusted(-n, -n+3, n, n+3), n, n)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.drawImage(sheet, self.image)
        if self.grid:
            p.setPen(QColor(51, 94, 200, 60))
            for x in range(8, WIDTH, 8):
                p.drawLine(o+QPointF(x*s, 0), o+QPointF(x*s, HEIGHT*s))
            for y in range(8, HEIGHT, 8):
                p.drawLine(o+QPointF(0, y*s), o+QPointF(WIDTH*s, y*s))
        rect = self.selection()
        if not rect.isEmpty():
            p.setPen(QPen(QColor("#385ce6"), 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawRect(rect)
            p.setBrush(Qt.white)
            for corner in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
                p.drawRect(QRectF(corner.x()-3, corner.y()-3, 6, 6))
            p.setPen(QPen(QColor("#e34286"), 1, Qt.DashLine))
            if "x" in self.guides:
                p.drawLine(QPointF(sheet.center().x(), sheet.top()), QPointF(sheet.center().x(), sheet.bottom()))
            if "y" in self.guides:
                p.drawLine(QPointF(sheet.left(), sheet.center().y()), QPointF(sheet.right(), sheet.center().y()))
        p.end()

    def handle(self, point):
        rect = self.selection()
        if not rect.isEmpty():
            for name, corner in (("tl", rect.topLeft()), ("tr", rect.topRight()),
                                 ("bl", rect.bottomLeft()), ("br", rect.bottomRight())):
                if (point-corner).manhattanLength() <= 9:
                    return name
        return ""

    def hit(self, point):
        origin, s = self.geometry_px()
        p = (point-origin) / s
        for index in reversed(range(len(self.items))):
            i = self.items[index]
            if self.active[index] and i["x"] <= p.x() < i["x"]+i["w"] and i["y"] <= p.y() < i["y"]+i["h"]:
                return index
        return -1

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pt = event.position()
        handle = self.handle(pt)
        if not handle and not self.selection().contains(pt):
            self.selected.emit(self.hit(pt))
        if self.index >= 0:
            self.drag = (pt, self.items[self.index].copy(), handle)
            self.began.emit()

    def mouseMoveEvent(self, event):
        pt = event.position()
        if not self.drag:
            corner = self.handle(pt)
            if corner:
                self.setCursor(Qt.SizeFDiagCursor if corner in ("br", "tl") else Qt.SizeBDiagCursor)
            else:
                self.setCursor(Qt.SizeAllCursor if self.hit(pt) >= 0 else Qt.ArrowCursor)
            return
        start, original, corner = self.drag
        delta = (pt-start) / self.geometry_px()[1]
        item = self.items[self.index]
        self.guides.clear()
        if corner:
            w = original["w"] + (-delta.x() if "l" in corner else delta.x())
            h = original["h"] + (-delta.y() if "t" in corner else delta.y())
            item.update(original)
            resize(item, w, h, corner)
            self.moved.emit()
            return
        target = {}
        for axis, dim, dist, limit in (("x", "w", delta.x(), WIDTH), ("y", "h", delta.y(), HEIGHT)):
            pos, size = original[axis], original[dim]
            target[axis] = pos+round(dist)
            center = (limit-size)//2
            if abs(target[axis]-center) <= 1 and not event.modifiers() & Qt.AltModifier and dist:
                target[axis] = center
                self.guides.append(axis)
        move_group(self.items, self.index, target["x"], target["y"])
        self.moved.emit()

    def mouseReleaseEvent(self, event):
        if self.drag:
            self.drag = None
            self.guides.clear()
            self.finished.emit()
            self.update()
