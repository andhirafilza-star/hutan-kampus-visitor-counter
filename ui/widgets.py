"""Komponen UI SI-PANESA: latar HUD, kartu kaca (glass), kartu KPI, tabel ringan, saklar, kanvas video."""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QSizePolicy, QTableWidget,
                               QVBoxLayout, QWidget)

from ui import icons, theme
from ui.theme import FONT_MONO, qc


class CompactTable(QTableWidget):
    """QTableWidget dengan ukuran awal kecil: kartu bisa menyusut dan isinya di-scroll sendiri."""

    def sizeHint(self):
        return QSize(400, 150)

    def minimumSizeHint(self):
        return QSize(200, 96)


def repolish(w):
    """Terapkan ulang QSS setelah properti dinamis (mis. state) berubah."""
    w.style().unpolish(w)
    w.style().polish(w)


def style_date_edit(d, bare=False):
    d.setCalendarPopup(True)
    d.setDisplayFormat("yyyy-MM-dd")
    d.setMinimumWidth(130 if bare else 150)
    if bare:
        d.setObjectName("bare")


def mono_caption(text, mint=True):
    lb = QLabel(text)
    lb.setObjectName("monoMint" if mint else "mono")
    return lb


# ====================================================================== latar belakang HUD
class Backdrop(QWidget):
    """Latar penuh: warna dasar, kilau radial hijau, grid biru-cetak (36/144 px) yang memudar ke tepi,
    siku sudut HUD, penggaris kiri, dan teks koordinat kanan. Bila assets/forest_bg.jpg ada, dipakai
    sebagai foto hutan di belakang (seperti desain HTML)."""

    def __init__(self, assets_dir: Path):
        super().__init__()
        self.setObjectName("root")
        self._cache = None
        self._photo = QPixmap()
        for n in ("forest_bg.jpg", "forest_bg.jpeg", "forest_bg.png"):
            p = Path(assets_dir) / n
            if p.exists():
                self._photo = QPixmap(str(p))
                break

    def invalidate(self):
        self._cache = None
        self.update()

    def _build(self, w, h):
        pm = QPixmap(w, h)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(0, 0, w, h, qc("bg"))
        dark = theme.theme_name() == "dark"
        if not self._photo.isNull():
            p.setOpacity(0.50 if dark else 0.22)
            sc = self._photo.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap((w - sc.width()) // 2, (h - sc.height()) // 2, sc)
            p.setOpacity(1.0)
        for color, alpha, cx, cy in theme.CUR["glow"]:
            g = QRadialGradient(cx * w, cy * h, max(w, h) * 0.58)
            c0 = QColor(color)
            c0.setAlphaF(alpha)
            c1 = QColor(color)
            c1.setAlpha(0)
            g.setColorAt(0.0, c0)
            g.setColorAt(1.0, c1)
            p.fillRect(0, 0, w, h, QBrush(g))
        veil = QLinearGradient(0, 0, 0, h)
        v = theme.CUR["veil"]
        top, bot = QColor(*v), QColor(*v)
        top.setAlpha(v[3] // 2)
        veil.setColorAt(0, top)
        veil.setColorAt(1, bot)
        p.fillRect(0, 0, w, h, QBrush(veil))

        # grid dua lapis, memudar ke tepi (mask radial)
        grid = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        grid.fill(Qt.transparent)
        gp = QPainter(grid)
        for step, key in ((36, "grid_minor"), (144, "grid_major")):
            gp.setPen(QPen(qc(key), 1))
            for x in range(0, w, step):
                gp.drawLine(x, 0, x, h)
            for y in range(0, h, step):
                gp.drawLine(0, y, w, y)
        gp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        mask = QRadialGradient(w * 0.5, h * 0.42, math.hypot(w * 0.5, h * 0.58))
        mask.setColorAt(0.24, QColor(0, 0, 0, 242))
        mask.setColorAt(0.74, QColor(0, 0, 0, 102))
        mask.setColorAt(1.0, QColor(0, 0, 0, 30))
        gp.fillRect(0, 0, w, h, QBrush(mask))
        gp.end()
        p.drawImage(0, 0, grid)

        # siku sudut HUD
        p.setPen(QPen(qc("tick"), 2))
        L, m = 24, 12
        for (x, y, dx, dy) in ((m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)):
            p.drawLine(x, y, x + dx * L, y)
            p.drawLine(x, y, x, y + dy * L)
        # penggaris kiri
        p.setPen(QPen(qc("tick"), 1))
        lens = (16, 8, 8, 12, 8, 20, 8, 12, 8, 8, 16)
        y0 = h // 2 - len(lens) * 6
        for i, ln in enumerate(lens):
            p.drawLine(12, y0 + i * 12, 12 + ln, y0 + i * 12)
        # teks koordinat kanan
        f = QFont(FONT_MONO)
        f.setPointSizeF(6.8)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 1.7)
        p.setFont(f)
        p.setPen(qc("coord"))
        p.save()
        p.translate(w - 8, h / 2)
        p.rotate(90)
        txt = "SI-PANESA // HUTAN KAMPUS UNESA // ECO-MONITORING NODE"
        tw = p.fontMetrics().horizontalAdvance(txt)
        p.drawText(QPointF(-tw / 2, 0), txt)
        p.restore()
        p.end()
        return pm

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        if w < 2 or h < 2:
            return
        if self._cache is None or self._cache.width() != w or self._cache.height() != h:
            self._cache = self._build(w, h)
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)


# ====================================================================== kartu kaca
class GlassCard(QFrame):
    """Kartu kaca: isi translusen, tepi gradien kromatik tipis, dan garis cahaya di sisi atas."""

    def __init__(self, radius=22, strong=False, parent=None):
        super().__init__(parent)
        self._radius = radius
        self._strong = strong
        self.setAttribute(Qt.WA_StyledBackground, False)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = min(self._radius, r.height() / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("glass_strong" if self._strong else "glass"))
        p.drawRoundedRect(r, rad, rad)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        for pos, rgba in theme.CUR["chrome"]:
            g.setColorAt(pos, QColor(*rgba))
        p.setPen(QPen(QBrush(g), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, rad, rad)
        if r.width() > 80:
            hl = QLinearGradient(r.left() + 24, 0, r.right() - 24, 0)
            hl.setColorAt(0.0, QColor(248, 250, 252, 0))
            hl.setColorAt(0.4, QColor(248, 250, 252, 95))
            hl.setColorAt(0.6, QColor(110, 231, 160, 95))
            hl.setColorAt(1.0, QColor(110, 231, 160, 0))
            p.setPen(QPen(QBrush(hl), 1))
            p.drawLine(QPointF(r.left() + 24, r.top() + 1), QPointF(r.right() - 24, r.top() + 1))


class IconBox(QFrame):
    """Kotak ikon 44x44 bersudut membulat (seperti kartu KPI desain)."""

    def __init__(self, name, tinted=True, size=44, isize=20):
        super().__init__()
        self.setObjectName("iconBox" if tinted else "iconBoxSoft")
        self.setFixedSize(size, size)
        self._name, self._isize, self._tinted = name, isize, tinted
        self._lbl = QLabel(self)
        self._lbl.setAlignment(Qt.AlignCenter)
        self._lbl.setGeometry(0, 0, size, size)
        self.refresh_theme()

    def set_icon(self, name):
        self._name = name
        self.refresh_theme()

    def refresh_theme(self):
        color = qc("mint") if self._tinted else qc("gold" if self._name == "activity" else "mint")
        self._lbl.setPixmap(icons.pixmap(self._name, color.name(), self._isize))


class KpiCard(GlassCard):
    """Kartu KPI: judul, angka besar, keterangan kecil bertag mono ([IN], [OUT], ...) dan kotak ikon."""

    def __init__(self, title, icon_name, tag="", sub="", mint_value=False, star=False, tinted=True,
                 status=False):
        super().__init__(radius=22)
        h = QHBoxLayout(self)
        h.setContentsMargins(22, 10, 20, 10)
        h.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(2)
        trow = QHBoxLayout()
        trow.setSpacing(6)
        self._t = QLabel(title)
        self._t.setObjectName("muted")
        self._t.setStyleSheet("font-weight: 600; font-size: 9.5pt;")
        trow.addWidget(self._t)
        if star:
            s = QLabel("✦")
            s.setObjectName("monoMint")
            trow.addWidget(s)
        trow.addStretch()
        col.addLayout(trow)
        self._v = QLabel("0")
        self._v.setObjectName("kpiStatus" if status else ("kpiMint" if mint_value else "kpi"))
        col.addWidget(self._v)
        srow = QHBoxLayout()
        srow.setSpacing(6)
        if tag:
            tg = QLabel(tag)
            tg.setObjectName("monoMint")
            tg.setStyleSheet("font-size: 7.5pt;")
            srow.addWidget(tg)
        self._s = QLabel(sub)
        self._s.setObjectName("small")
        srow.addWidget(self._s)
        srow.addStretch()
        col.addLayout(srow)
        h.addLayout(col, 1)
        self.icon_box = IconBox(icon_name, tinted)
        h.addWidget(self.icon_box, 0, Qt.AlignVCenter)

    def set_value(self, value, sub=None):
        self._v.setText(str(value))
        if sub is not None:
            self._s.setText(sub)

    def refresh_theme(self):
        pass


# ====================================================================== saklar
class Switch(QCheckBox):
    """Saklar geser 44x24 seperti desain (lintasan gelap, bulatan terang)."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(48, 26)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = 44, 24
        r = QRectF(2, (self.height() - h) / 2, w, h)
        on = self.isChecked()
        p.setPen(QPen(qc("border"), 1))
        p.setBrush(qc("track_on") if on else qc("track_off"))
        p.drawRoundedRect(r, h / 2, h / 2)
        d = h - 6
        x = r.right() - d - 3 if on else r.left() + 3
        p.setPen(Qt.NoPen)
        p.setBrush(qc("thumb"))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


# ====================================================================== tabel ringan
class ClassTable(QWidget):
    """Tabel ringan bergaya desain: judul kolom redup, baris dipisah garis tipis. Kolom terakhir rata kanan."""

    def __init__(self, headers, empty_text="Belum ada pengunjung yang melewati garis."):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self._ncols = len(headers)
        v.addWidget(self._make_row(headers, head=True))
        self._body = QVBoxLayout()
        self._body.setSpacing(0)
        v.addLayout(self._body)
        self._empty = QLabel(empty_text)
        self._empty.setObjectName("muted")
        self._empty.setAlignment(Qt.AlignCenter)
        self._empty.setContentsMargins(0, 16, 0, 16)
        v.addWidget(self._empty)

    def _make_row(self, cells, head=False, bold=False, mint_col=None):
        f = QFrame()
        f.setStyleSheet("background: transparent;")
        v = QVBoxLayout(f)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(14, 9 if head else 10, 14, 9 if head else 10)
        for i, c in enumerate(cells):
            lbl = QLabel(str(c))
            style = ""
            if head:
                lbl.setObjectName("muted")
                style = "font-weight: 600; font-size: 9pt;"
            else:
                if bold or i == self._ncols - 1:
                    style = "font-weight: 700;"
                if mint_col == i:
                    style += f" color: {qc('mint').name()};"
            if style:
                lbl.setStyleSheet(style)
            if i == self._ncols - 1 and self._ncols > 1:
                lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(lbl, 3 if i == 0 else 1)
        v.addLayout(row)
        line = QFrame()
        line.setObjectName("rowLine")
        v.addWidget(line)
        return f

    def set_rows(self, rows, total=None):
        while self._body.count():
            item = self._body.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for r in rows:
            self._body.addWidget(self._make_row(r, mint_col=1))
        if rows and total is not None:
            self._body.addWidget(self._make_row(total, bold=True, mint_col=1))
        self._empty.setVisible(not rows)

    def refresh_theme(self):
        pass


# ====================================================================== kanvas video
class VideoCanvas(QWidget):
    """Area video. Menggambar frame, garis hitung (kuning), panah MASUK/KELUAR, dan dua pegangan
    emas-hijau yang bisa digeser dengan mouse."""
    line_changed = Signal(float, float, float, float)
    line_committed = Signal()
    HANDLE_R = 10
    MAX_H = 520

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(320)
        self.setMouseTracking(True)
        self._pix = None
        self._ratio = 16 / 9
        self._overlay = ""
        self._text = "Pratinjau video akan tampil di sini"
        self._line = [0.1, 0.6, 0.9, 0.6]
        self._invert = False
        self._drag = None

    def sizeHint(self):
        return QSize(640, int(640 / self._ratio))

    def _target_height(self):
        return max(180, min(int(self.width() / self._ratio), self.MAX_H))

    def resizeEvent(self, e):
        h = self._target_height()
        if self.height() != h:
            self.setFixedHeight(h)
        super().resizeEvent(e)

    def set_frame(self, qimage):
        self._pix = QPixmap.fromImage(qimage)
        if qimage.height() > 0:
            r = min(3.0, max(0.4, qimage.width() / qimage.height()))
            if abs(r - self._ratio) > 0.01:
                self._ratio = r
                self.setFixedHeight(self._target_height())
        self.update()

    def set_overlay(self, text):
        if text != self._overlay:
            self._overlay = text
            self.update()

    def set_placeholder(self, text):
        self._text = text
        self.update()

    def set_line(self, x1, y1, x2, y2):
        self._line = [x1, y1, x2, y2]
        self.update()

    def set_invert(self, v):
        self._invert = bool(v)
        self.update()

    def refresh_theme(self):
        self.update()

    def _image_rect(self):
        W, H = self.width(), self.height()
        if self._pix is None or self._pix.isNull():
            return QRectF(0, 0, W, H)
        pw, ph = self._pix.width(), self._pix.height()
        s = min(W / pw, H / ph)
        w, h = pw * s, ph * s
        return QRectF((W - w) / 2, (H - h) / 2, w, h)

    def _pts(self):
        r = self._image_rect()
        x1, y1, x2, y2 = self._line
        return (QPointF(r.x() + x1 * r.width(), r.y() + y1 * r.height()),
                QPointF(r.x() + x2 * r.width(), r.y() + y2 * r.height()), r)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16, 16)
        p.setClipPath(clip)
        p.fillRect(self.rect(), qc("video_bg"))
        p1, p2, r = self._pts()
        if self._pix is not None and not self._pix.isNull():
            p.drawPixmap(r, self._pix, QRectF(self._pix.rect()))
            p.fillRect(r, QColor(6, 21, 16, 36))
        else:
            p.setPen(QColor(154, 185, 168))
            p.drawText(self.rect(), Qt.AlignCenter, self._text)

        # garis hitung dengan cahaya lembut
        p.setPen(QPen(QColor(250, 204, 21, 60), 9, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(p1, p2)
        p.setPen(QPen(QColor("#facc15"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(p1, p2)

        # panah arah MASUK (mint) dan KELUAR (perak) tegak lurus garis
        dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        if self._invert:
            nx, ny = -nx, -ny
        mid = QPointF((p1.x() + p2.x()) / 2, (p1.y() + p2.y()) / 2)
        f = QFont(self.font())
        f.setBold(True)
        f.setPointSize(9)
        p.setFont(f)
        for sign, color, text in ((1, QColor("#6ee7a0"), "MASUK"), (-1, QColor("#cbd5e1"), "KELUAR")):
            tip = QPointF(mid.x() + sign * nx * 40, mid.y() + sign * ny * 40)
            p.setPen(QPen(color, 3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(mid, tip)
            ang = math.atan2(sign * ny, sign * nx)
            for a in (2.6, -2.6):
                p.drawLine(tip, QPointF(tip.x() + 12 * math.cos(ang + a), tip.y() + 12 * math.sin(ang + a)))
            p.drawText(QPointF(tip.x() + 10, tip.y() + 5), text)

        if self._overlay:
            f2 = QFont(self.font())
            f2.setBold(True)
            f2.setPointSize(10)
            p.setFont(f2)
            fm = p.fontMetrics()
            box = QRectF(r.x() + 12, r.y() + 12, fm.horizontalAdvance(self._overlay) + 26, fm.height() + 12)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(6, 21, 16, 190))
            p.drawRoundedRect(box, 10.0, 10.0)
            p.setPen(QColor("#edf7f1"))
            p.drawText(box, Qt.AlignCenter, self._overlay)

        # pegangan: cincin emas, isi gelap, titik mint
        for pt in (p1, p2):
            p.setPen(QPen(QColor("#d4a73d"), 2.5))
            p.setBrush(QColor(10, 29, 21, 220))
            p.drawEllipse(pt, float(self.HANDLE_R), float(self.HANDLE_R))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#6ee7a0"))
            p.drawEllipse(pt, 3.5, 3.5)

        p.setClipping(False)
        p.setPen(QPen(QColor(110, 231, 160, 90), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16, 16)

    def _hit(self, pos):
        p1, p2, _ = self._pts()
        for i, pt in enumerate((p1, p2)):
            if math.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= self.HANDLE_R + 8:
                return i
        return None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = self._hit(e.position())

    def mouseMoveEvent(self, e):
        if self._drag is None:
            self.setCursor(Qt.PointingHandCursor if self._hit(e.position()) is not None else Qt.CrossCursor)
            return
        r = self._image_rect()
        nx = min(1.0, max(0.0, (e.position().x() - r.x()) / r.width()))
        ny = min(1.0, max(0.0, (e.position().y() - r.y()) / r.height()))
        if self._drag == 0:
            self._line[0], self._line[1] = nx, ny
        else:
            self._line[2], self._line[3] = nx, ny
        self.update()
        self.line_changed.emit(*self._line)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.line_committed.emit()
