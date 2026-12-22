"""Grafik dashboard (pyqtgraph): pengunjung per waktu dengan zoom hingga interval 1 menit.

HourlyChart mengalir sepanjang rentang tanggal terpilih (mis. 17-19 = 72 jam). Garis putus-putus +
tanggal menandai pergantian hari. Scroll mouse = zoom; resolusi mengikuti zoom:
1 jam -> 30 -> 15 -> 10 -> 5 -> 2 -> 1 menit (interval terkecil).
Sinyal window_changed dipakai tabel di bawah grafik agar ikut zoom in / zoom out.
"""
import math
from datetime import date, timedelta

import pyqtgraph as pg
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QGradient, QLinearGradient
from PySide6.QtWidgets import QFrame

from core import binning as B
from ui import theme
from ui.theme import FONT_SANS, qc

MIN_SPAN_H = 5 / 60.0      # zoom maksimum: jendela 5 menit (5 titik pada interval 1 menit)


class HourAxis(pg.AxisItem):
    """Sumbu waktu: nilai = jam sejak tengah malam hari pertama. Label HH atau HH:MM mengikuti zoom;
    pada tengah malam diganti tanggal 'dd/MM'."""
    STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 180, 360, 720, 1440)  # menit

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start = None
        self.res = 1

    def set_start(self, d):
        self.start = d

    def tickValues(self, minVal, maxVal, size):
        span_min = (maxVal - minVal) * 60.0
        step = self.STEPS[-1]
        for s in self.STEPS:
            if s % self.res:          # label selalu jatuh di awal bin (kelipatan resolusi data)
                continue
            per_label = 40 if s >= 1440 else (34 if s >= 60 else 50)
            if span_min / s <= max(4.0, size / per_label):
                step = s
                break
        h = step / 60.0
        v = math.ceil(minVal / h - 1e-9) * h
        vals = []
        while v <= maxVal + 1e-9:
            vals.append(round(v, 6))
            v += h
        return [(h, vals)]

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            total = int(round(v * 60))
            day, rem = divmod(total, 1440)
            hh, mm = divmod(rem, 60)
            if rem == 0 and self.start is not None:
                d = self.start + timedelta(days=day)
                out.append(f"{d.day:02d}/{d.month:02d}")
            elif spacing >= 1:
                out.append(f"{hh:02d}")
            else:
                out.append(f"{hh:02d}:{mm:02d}")
        return out


class IntAxis(pg.AxisItem):
    """Sumbu jumlah pengunjung: hanya bilangan bulat (tanpa 0.1, 0.2, ...)."""

    def tickValues(self, minVal, maxVal, size):
        span = max(maxVal - minVal, 1e-9)
        step = 1
        for st in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000):
            if span / st <= max(3.0, size / 38.0):
                step = st
                break
            step = st
        v = math.ceil(minVal / step - 1e-9) * step
        vals = []
        while v <= maxVal + 1e-9:
            vals.append(float(v))
            v += step
        return [(step, vals)]

    def tickStrings(self, values, scale, spacing):
        return [str(int(round(v))) for v in values]


class HourlyChart(pg.PlotWidget):
    resolution_changed = Signal(int)
    window_changed = Signal(float, float)
    hover_text = Signal(str)

    def __init__(self):
        axis = HourAxis(orientation="bottom")
        super().__init__(axisItems={"bottom": axis, "left": IntAxis(orientation="left")}, background=None)
        self.axis = axis
        self.res = 60
        self.axis.res = 60
        self._dates = []
        self._in = [0] * B.N_FINE
        self._out = [0] * B.N_FINE
        self._ci, self._co = [], []
        self._day_lines = []
        self._view = (0.0, 24.0)

        self.setFrameShape(QFrame.NoFrame)
        self.viewport().setAutoFillBackground(False)
        self.setStyleSheet("background: transparent;")
        self.setMenuEnabled(False)
        pi = self.getPlotItem()
        self.vb = pi.vb
        self.vb.setMouseEnabled(x=True, y=False)
        self.vb.disableAutoRange(axis=pg.ViewBox.XAxis)
        self.vb.enableAutoRange(axis=pg.ViewBox.YAxis)
        self.vb.setAutoVisible(y=True)
        self.vb.setDefaultPadding(0.06)
        self.vb.setLimits(xMin=0, xMax=24, minXRange=MIN_SPAN_H, yMin=0)
        self.vb.setXRange(0, 24, padding=0)
        pi.showGrid(x=False, y=True, alpha=0.5)
        pi.hideButtons()
        pi.getAxis("left").enableAutoSIPrefix(False)
        self.setLabel("left", "Pengunjung")
        for name in ("left", "bottom"):
            ax = pi.getAxis(name)
            ax.setStyle(tickFont=QFont(FONT_SANS, 8), tickLength=-4)
        pi.getAxis("left").setWidth(46)

        # deret: masuk (garis mint + isi gradien) dan keluar (putus-putus perak)
        self.c_in = pi.plot([], [], pen=pg.mkPen("#6ee7a0", width=2.4), fillLevel=0, name="Masuk")
        self.c_out = pi.plot([], [], pen=pg.mkPen("#cbd5e1", width=2, style=Qt.DashLine), name="Keluar")
        self._floor = pi.plot([0, 1000], [5, 5], pen=None)      # tak terlihat: menjaga skala Y minimal 0..5
        self.hover_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(QColor(110, 231, 160, 90), width=1))
        self.hover_line.setZValue(5)
        self.hover_line.hide()
        self.addItem(self.hover_line, ignoreBounds=True)
        self.dots = pg.ScatterPlotItem(size=9, pxMode=True)
        self.dots.setZValue(6)
        self.addItem(self.dots, ignoreBounds=True)
        self.tip = pg.TextItem(anchor=(0, 1), border=pg.mkPen("#6ee7a0"), fill=pg.mkBrush(8, 24, 17, 235))
        self.tip.setZValue(10)
        self.tip.hide()
        self.addItem(self.tip, ignoreBounds=True)

        self.vb.sigXRangeChanged.connect(self._on_range)
        self.scene().sigMouseMoved.connect(self._on_mouse)
        self.apply_theme()
        self._redraw()

    def sizeHint(self):
        return QSize(640, 240)

    def minimumSizeHint(self):
        return QSize(320, 160)

    # ---------------------------------------------------------------- data
    def set_series(self, dates, ins, outs):
        """dates: tanggal 'YYYY-MM-DD' berurutan; ins/outs: deret 1 menit sepanjang semua tanggal
        (1440 nilai per hari). Zoom pengguna dipertahankan selama rentang tanggal tidak berubah."""
        changed = list(dates) != self._dates
        self._dates = list(dates)
        self._in, self._out = list(ins), list(outs)
        if changed:
            total = max(24.0, 24.0 * len(self._dates))
            start = None
            if self._dates:
                try:
                    start = date.fromisoformat(self._dates[0])
                except ValueError:
                    start = None
            self.axis.set_start(start)
            self.vb.setLimits(xMin=0, xMax=total, minXRange=MIN_SPAN_H, yMin=0)
            self._rebuild_day_lines()
            self.vb.setXRange(0, total, padding=0)
        self._redraw()

    def total_hours(self):
        return max(24.0, 24.0 * len(self._dates))

    def reset_zoom(self):
        self.vb.setXRange(0, self.total_hours(), padding=0)

    def set_view(self, x0, x1):
        """Zoom ke jendela [x0, x1] jam (mis. Pagi = 5..12 pada hari pertama)."""
        x0 = max(0.0, x0)
        x1 = min(self.total_hours(), x1)
        if x1 - x0 >= MIN_SPAN_H:
            self.vb.setXRange(x0, x1, padding=0)

    def view_window(self):
        return self._view

    # ---------------------------------------------------------------- internal
    def _on_range(self, vb, rng):
        self._view = (float(rng[0]), float(rng[1]))
        res = B.res_for_span(rng[1] - rng[0])
        if res != self.res:
            self.res = res
            self.axis.res = res
            self._redraw()
            self.resolution_changed.emit(res)
        self.window_changed.emit(*self._view)

    def _redraw(self):
        self._ci, self._co = B.coarsen(self._in, self.res), B.coarsen(self._out, self.res)
        x = [i * self.res / 60.0 for i in range(len(self._ci))]
        sym = self.res >= 15
        for curve, ys, key in ((self.c_in, self._ci, "c_in"), (self.c_out, self._co, "c_out")):
            curve.setData(x, ys)
            if sym:
                curve.setSymbol("o")
                curve.setSymbolSize(6)
                curve.setSymbolBrush(qc(key))
                curve.setSymbolPen(qc(key))
            else:
                curve.setSymbol(None)

    def _rebuild_day_lines(self):
        for ln in self._day_lines:
            self.removeItem(ln)
        self._day_lines = []
        n = len(self._dates)
        col = qc("muted")
        for i in range(1, n):
            label = None
            if n <= 14:
                y, mo, d = self._dates[i].split("-")
                label = f"{d}/{mo}"
            ln = pg.InfiniteLine(pos=24.0 * i, angle=90, movable=False, label=label,
                                 pen=pg.mkPen(col, width=1, style=Qt.DashLine),
                                 labelOpts={"position": 0.94, "color": col, "movable": False})
            self.addItem(ln, ignoreBounds=True)
            self._day_lines.append(ln)

    def _on_mouse(self, pos):
        if not self.vb.sceneBoundingRect().contains(pos):
            self.hover_line.hide()
            self.tip.hide()
            self.dots.setData([], [])
            return
        n = len(self._ci)
        if n == 0:
            return
        mp = self.vb.mapSceneToView(pos)
        i = min(n - 1, max(0, int(mp.x() * 60 // self.res)))
        abs_min = i * self.res
        day, start = divmod(abs_min, 1440)
        when = (B.fmt_label(self._dates[day], start, start + self.res) if day < len(self._dates)
                else f"{start // 60:02d}:{start % 60:02d}")
        m, k = self._ci[i], self._co[i]
        xc = i * self.res / 60.0
        self.hover_line.setPos(xc)
        self.hover_line.show()
        self.dots.setData([xc, xc], [m, k], brush=[qc("c_in"), qc("c_out")], pen=pg.mkPen(qc("bg"), width=2))
        txt = (f'<div style="color:{qc("tip_text").name()}; font-family:\'{FONT_SANS}\'; font-size:9pt;">'
               f'<b>{when}</b><br>Masuk: {m} &nbsp; Keluar: {k}<br>Total: {m + k}</div>')
        self.tip.setHtml(txt)
        x0, x1 = self._view
        self.tip.setAnchor((1, 1) if mp.x() > (x0 + x1) / 2 else (0, 1))
        self.tip.setPos(mp.x(), mp.y())
        self.tip.show()
        self.hover_text.emit(f"{when}   Masuk {m}   Keluar {k}   Total {m + k}")

    # ---------------------------------------------------------------- tema
    def apply_theme(self):
        pi = self.getPlotItem()
        muted = qc("muted")
        for name in ("left", "bottom"):
            ax = pi.getAxis(name)
            ax.setPen(pg.mkPen(qc("border"), width=1))
            ax.setTextPen(pg.mkPen(muted))
        ax_l = pi.getAxis("left")
        ax_l.setGrid(int(qc("c_grid").alpha() * 1.6))
        self.setLabel("left", "Pengunjung", color=muted.name())
        self.c_in.setPen(pg.mkPen(qc("c_in"), width=2.4))
        self.c_out.setPen(pg.mkPen(qc("c_out"), width=2, style=Qt.DashLine))
        g = QLinearGradient(0, 0, 0, 1)
        g.setCoordinateMode(QGradient.ObjectBoundingMode)
        g.setColorAt(0.0, QColor(*theme.CUR["c_fill_bot"]))
        g.setColorAt(1.0, QColor(*theme.CUR["c_fill_top"]))
        self.c_in.setBrush(QBrush(g))
        self.tip.border = pg.mkPen(qc("tip_border"))
        self.tip.fill = pg.mkBrush(qc("tip_bg"))
        self._rebuild_day_lines()
        self._redraw()
