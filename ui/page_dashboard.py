"""Halaman Dashboard (sederhana): hero SI-PANESA, 4 kartu KPI, filter tanggal, satu grafik
'Pengunjung per ...' dan tabel rekap di bawahnya.

Grafik dan tabel saling mengikuti zoom: tampilan awal per 1 jam; scroll mouse untuk zoom in
(30 -> 15 -> 10 -> 5 -> 2 -> 1 menit) dan zoom out kembali ke per 1 jam. Interval terkecil = 1 menit.
Tabel hanya menampilkan baris pada jendela waktu yang sedang terlihat di grafik.
"""
from pathlib import Path

from PySide6.QtCore import QDate, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDateEdit, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from core import binning as B
from core.config import app_dir
from ui import icons, theme
from ui.charts import HourlyChart
from ui.theme import FONT_MONO, qc
from ui.widgets import CompactTable, GlassCard, KpiCard, mono_caption, style_date_edit

MAX_TABLE_ROWS = 5000
HINT = "Scroll mouse untuk zoom hingga 1 menit · geser untuk menggeser · perkecil untuk kembali ke per 1 jam"


class DashboardPage(QWidget):
    go_video = Signal()

    def __init__(self, db, exclude_groups=(), cfg=None):
        super().__init__()
        self.db = db
        self.cfg = cfg or {}
        self.exclude = tuple(exclude_groups)
        self._per_date = {}
        self._dates = []
        lo_hi = self.cfg.get("kepadatan_batas", [40, 100])
        try:
            self._dens = (int(lo_hi[0]), int(lo_hi[1]))
        except (TypeError, ValueError, IndexError):
            self._dens = (40, 100)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addWidget(self._build_hero())
        outer.addLayout(self._build_kpis())
        outer.addWidget(self._build_filter())
        outer.addWidget(self._build_chart_card(), 5)
        outer.addWidget(self._build_table_card(), 4)

        self._tbl_timer = QTimer(self)
        self._tbl_timer.setSingleShot(True)
        self._tbl_timer.setInterval(120)
        self._tbl_timer.timeout.connect(self._fill_table)

        last = db.last_date()          # buka langsung di tanggal terakhir yang punya data
        if last:
            qd = QDate.fromString(last, "yyyy-MM-dd")
            self.d_from.setDate(qd)
            self.d_to.setDate(qd)
        self._on_res(self.chart.res)
        self._fill_table()

    # ================================================================== hero
    def _build_hero(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(4, 0, 4, 0)
        h.setSpacing(18)

        self.title_plate = QFrame()
        pl = QHBoxLayout(self.title_plate)
        pl.setContentsMargins(14, 6, 14, 6)
        self.title_img = QLabel()
        self.title_img.setAlignment(Qt.AlignCenter)
        self._title_src = QPixmap(str(app_dir() / "assets" / "title.png"))
        if not self._title_src.isNull():
            pm = self._title_src.scaledToHeight(int(80 * 2), Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2.0)
            self.title_img.setPixmap(pm)
            pl.addWidget(self.title_img)
        else:
            self.title_img.setText("SI-PANESA")
            self.title_img.setObjectName("h1")
            pl.addWidget(self.title_img)
        self.title_plate.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.title_plate.setFixedHeight(92)
        h.addWidget(self.title_plate, 0, Qt.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(8)
        chip = QFrame()
        chip.setObjectName("pill")
        chip.setProperty("h", "sm")
        chip.setFixedHeight(30)
        cl = QHBoxLayout(chip)
        cl.setContentsMargins(12, 4, 14, 4)
        cl.setSpacing(8)
        dot = QLabel("●")
        dot.setObjectName("monoMint")
        cl.addWidget(dot)
        cl.addWidget(mono_caption("HUTAN KAMPUS UNESA // YOLOV8 + BYTETRACK"))
        col.addWidget(chip, 0, Qt.AlignLeft)
        desc = QLabel("Sistem Penghitung Arus Pengunjung Hutan Kampus UNESA secara otomatis. Pantau jumlah "
                      "pengunjung masuk, keluar, dan tingkat kepadatan kawasan dalam satu tampilan.")
        desc.setObjectName("muted")
        desc.setWordWrap(True)
        desc.setMinimumWidth(620)
        desc.setMaximumWidth(760)
        col.addWidget(desc)
        h.addLayout(col)
        h.addStretch(1)

        # status kanan
        sp = GlassCard(radius=22)
        sp.setFixedHeight(42)
        sp.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        sl = QHBoxLayout(sp)
        sl.setContentsMargins(18, 9, 20, 9)
        sl.setSpacing(10)
        d = QLabel("●")
        d.setObjectName("monoMint")
        sl.addWidget(d)
        so = QLabel("SYS.ONLINE")
        so.setObjectName("monoMint")
        so.setStyleSheet("font-size: 9pt; font-weight: 500;")
        sl.addWidget(so)
        self.lbl_gate = QLabel("• " + str(self.cfg.get("gate", "Pintu Masuk Hutan")))
        self.lbl_gate.setObjectName("muted")
        sl.addWidget(self.lbl_gate)
        h.addWidget(sp, 0, Qt.AlignVCenter)

        self.radar = GlassCard(radius=19)
        self.radar.setFixedSize(40, 40)
        self.radar_lbl = QLabel(self.radar)
        self.radar_lbl.setGeometry(0, 0, 40, 40)
        self.radar_lbl.setAlignment(Qt.AlignCenter)
        h.addWidget(self.radar, 0, Qt.AlignVCenter)
        self._refresh_hero_theme()
        return w

    def _refresh_hero_theme(self):
        dark = theme.theme_name() == "dark"
        if dark:      # tulisan hijau tua perlu alas terang agar terbaca di tema gelap
            self.title_plate.setObjectName("plate")
            self.title_plate.setStyleSheet("")
        else:
            self.title_plate.setObjectName("")
            self.title_plate.setStyleSheet("QFrame { background: transparent; border: none; }")
        self.title_plate.style().unpolish(self.title_plate)
        self.title_plate.style().polish(self.title_plate)
        self.radar_lbl.setPixmap(icons.pixmap("radar", qc("mint").name(), 17))

    # ================================================================== KPI
    def _build_kpis(self):
        row = QHBoxLayout()
        row.setSpacing(16)
        self.c_in = KpiCard("Pengunjung Masuk", "arrow_in", tag="[IN]", sub="Total arus masuk",
                            mint_value=True, star=True)
        self.c_out = KpiCard("Pengunjung Keluar", "arrow_out", tag="[OUT]", sub="Total arus keluar",
                             tinted=False)
        self.c_total = KpiCard("Perkiraan di Dalam", "users", tag="[NET]", sub="Masuk − keluar")
        self.c_status = KpiCard("Status / Kepadatan", "activity", sub="Kapasitas nyaman",
                                status=True, tinted=False)
        self.c_status.set_value("Lengang")
        for c in (self.c_in, self.c_out, self.c_total, self.c_status):
            row.addWidget(c, 1)
        return row

    # ================================================================== filter
    def _date_pill(self, text):
        f = QFrame()
        f.setObjectName("pill")
        h = QHBoxLayout(f)
        h.setContentsMargins(16, 0, 8, 0)
        h.setSpacing(8)
        lb = QLabel(text)
        lb.setObjectName("muted")
        lb.setStyleSheet("font-size: 9pt; font-weight: 600;")
        de = QDateEdit(QDate.currentDate())
        style_date_edit(de, bare=True)
        h.addWidget(lb)
        h.addWidget(de)
        f.setFixedHeight(36)
        return f, de

    def _build_filter(self):
        card = GlassCard(radius=28, strong=True)
        h = QHBoxLayout(card)
        h.setContentsMargins(20, 9, 22, 9)
        h.setSpacing(12)
        p1, self.d_from = self._date_pill("Dari")
        p2, self.d_to = self._date_pill("Sampai")
        b = QPushButton("Tampilkan")
        b.setObjectName("mint")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self.refresh_data)
        h.addWidget(p1)
        h.addWidget(p2)
        h.addWidget(b)
        h.addStretch()
        self.lbl_interval = QLabel("INTERVAL: 1 JAM")
        self.lbl_interval.setObjectName("mono")
        star = QLabel("✦")
        star.setObjectName("monoGold")
        h.addWidget(self.lbl_interval)
        h.addWidget(star)
        return card

    # ================================================================== grafik
    def _build_chart_card(self):
        card = GlassCard(radius=22)
        v = QVBoxLayout(card)
        v.setContentsMargins(24, 16, 24, 14)
        v.setSpacing(6)

        head = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(1)
        tcol.addWidget(mono_caption("✦ GRAFIK TELEMETRI // LIVE STREAM"))
        self.lbl_title = QLabel("Pengunjung per 1 Jam")
        self.lbl_title.setObjectName("h2")
        tcol.addWidget(self.lbl_title)
        head.addLayout(tcol)
        head.addStretch()

        seg = QFrame()
        seg.setObjectName("segTrack")
        seg.setFixedHeight(38)
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(2)
        self.grp = QButtonGroup(self)
        self.grp.setExclusive(True)
        for key, text in (("all", "Semua"), ("morning", "Pagi"), ("afternoon", "Sore")):
            b = QPushButton(text)
            b.setObjectName("range")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_range(k))
            self.grp.addButton(b)
            sl.addWidget(b)
            if key == "all":
                b.setChecked(True)
        head.addWidget(seg)
        self.btn_reset = QPushButton("  Reset")
        self.btn_reset.setProperty("size", "lg")
        self.btn_reset.setCursor(Qt.PointingHandCursor)
        self.btn_reset.clicked.connect(lambda: self._set_range("all", reset_btn=True))
        head.addSpacing(8)
        head.addWidget(self.btn_reset)
        v.addLayout(head)

        self.chart = HourlyChart()
        self.chart.setMinimumHeight(200)
        v.addWidget(self.chart, 1)

        leg = QHBoxLayout()
        leg.setSpacing(26)
        leg.addStretch()
        self._leg1, self._leg2 = QLabel(), QLabel()
        for lb, txt in ((self._leg1, "Pengunjung Masuk"), (self._leg2, "Pengunjung Keluar")):
            lb.setText(txt)
            lb.setObjectName("muted")
            lb.setStyleSheet("font-weight: 600; font-size: 9pt;")
        self._sw1, self._sw2 = QLabel(), QLabel()
        for sw in (self._sw1, self._sw2):
            sw.setFixedSize(22, 6)
        leg.addWidget(self._sw1)
        leg.addWidget(self._leg1)
        leg.addSpacing(10)
        leg.addWidget(self._sw2)
        leg.addWidget(self._leg2)
        leg.addStretch()
        hint = QLabel(HINT)
        hint.setObjectName("small")
        leg.addWidget(hint)
        v.addLayout(leg)

        self.chart.resolution_changed.connect(self._on_res)
        self.chart.window_changed.connect(lambda *_: self._tbl_timer.start())
        self._refresh_legend()
        self.btn_reset.setIcon(QIcon(icons.pixmap("rotate", qc("text").name(), 14)))
        return card

    def _refresh_legend(self):
        self._sw1.setStyleSheet(f"background: {qc('c_in').name()}; border-radius: 3px;")
        self._sw2.setStyleSheet(
            f"background: transparent; border-top: 2px dashed {qc('c_out').name()};")

    def _set_range(self, key, reset_btn=False):
        if reset_btn:
            for b in self.grp.buttons():
                if b.text() == "Semua":
                    b.setChecked(True)
        if key == "all":
            self.chart.reset_zoom()
        elif key == "morning":
            self.chart.set_view(5, 12)
        else:
            self.chart.set_view(12, 21)

    def _on_res(self, res):
        lab = B.res_label(res)
        self.lbl_title.setText(f"Pengunjung per {lab}")
        self.lbl_interval.setText(f"INTERVAL: {lab.upper()}")
        self.lbl_tbl_title.setText(f"Rekap Pengunjung per {lab}") if hasattr(self, "lbl_tbl_title") else None

    # ================================================================== tabel
    def _build_table_card(self):
        card = GlassCard(radius=22)
        v = QVBoxLayout(card)
        v.setContentsMargins(24, 14, 24, 12)
        v.setSpacing(6)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        self.lbl_tbl_title = QLabel("Rekap Pengunjung per 1 Jam")
        self.lbl_tbl_title.setObjectName("h3")
        self.lbl_tbl = QLabel("")
        self.lbl_tbl.setObjectName("small")
        col.addWidget(self.lbl_tbl_title)
        col.addWidget(self.lbl_tbl)
        head.addLayout(col)
        head.addStretch()
        badge = QFrame()
        badge.setObjectName("badge")
        bl = QHBoxLayout(badge)
        bl.setContentsMargins(12, 3, 12, 3)
        bl.addWidget(mono_caption("SYNC: AKTIF"))
        head.addWidget(badge, 0, Qt.AlignTop)
        v.addLayout(head)

        self.table = CompactTable(0, 4)
        self.table.setHorizontalHeaderLabels(["Tanggal / Jam", "Masuk", "Keluar", "Total"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            hh.setSectionResizeMode(c, QHeaderView.Stretch)
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setMinimumHeight(100)
        v.addWidget(self.table, 1)
        return card

    def _fill_table(self):
        x0, x1 = self.chart.view_window()
        res = self.chart.res
        lab = B.res_label(res)
        rows = B.build_table_io(self._per_date, self._dates, res, x0, x1)
        self.lbl_tbl_title.setText(f"Rekap Pengunjung per {lab}")
        a = rows[0][0].split(" ")[-1] if rows else "-"
        z = rows[-1][0].split(" ")[-1] if rows else "-"
        note = (f"Mengikuti zoom grafik: {len(rows)} baris pada jendela terlihat. "
                "Perbesar untuk interval lebih rinci (hingga 1 menit), perkecil untuk per 1 jam.")
        if len(rows) > MAX_TABLE_ROWS:
            rows = rows[:MAX_TABLE_ROWS]
            note += f" Menampilkan {MAX_TABLE_ROWS} baris pertama."
        self.lbl_tbl.setText(note)

        mono = QFont(FONT_MONO)
        mono.setPointSizeF(9.5)
        bold = QFont(self.font())
        bold.setBold(True)
        mint, muted, text = qc("mint"), qc("muted"), qc("text")
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(rows))
        for r, (label, m, k, t) in enumerate(rows):
            vals = (label, m, k, t)
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if c == 0:
                    it.setFont(mono)
                else:
                    it.setFont(bold if (c in (1, 3) and v) else self.font())
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if c == 3 else Qt.AlignLeft | Qt.AlignVCenter)
                color = text
                if c in (1, 2, 3) and v == 0:
                    color = muted
                elif c == 1:
                    color = mint
                it.setForeground(color)
                self.table.setItem(r, c, it)
        self.table.horizontalHeaderItem(3).setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table.setUpdatesEnabled(True)

    # ================================================================== data
    def _range(self):
        return (self.d_from.date().toString("yyyy-MM-dd"), self.d_to.date().toString("yyyy-MM-dd"))

    def refresh_data(self):
        a, b = self._range()
        fine = self.db.counts_by_bin(a, b, B.FINE, self.exclude)
        self._per_date = B.fine_arrays(fine)
        self._dates = B.daterange(a, b)
        ins, outs = B.continuous(self._per_date, self._dates)    # deret kontinu lintas hari
        self.chart.set_series(self._dates, ins, outs)
        self._on_res(self.chart.res)
        self._fill_table()

    # ================================================================== lainnya
    def set_summary(self, masuk, keluar, inside, status, status_sub):
        self.c_in.set_value(f"{masuk:,}".replace(",", "."))
        self.c_out.set_value(f"{keluar:,}".replace(",", "."))
        self.c_total.set_value(f"{inside:,}".replace(",", "."))
        lo, hi = self._dens
        if inside < lo:
            word, note = "Lengang", "Kapasitas nyaman"
        elif inside < hi:
            word, note = "Sedang", "Aktivitas stabil"
        else:
            word, note = "Ramai", "Pantau jalur utama"
        if status == "Memproses":
            note += " · live"
        self.c_status.set_value(word, note)

    def refresh_theme(self):
        self._refresh_hero_theme()
        self._refresh_legend()
        self.btn_reset.setIcon(QIcon(icons.pixmap("rotate", qc("text").name(), 14)))
        self.chart.apply_theme()
        for c in (self.c_in, self.c_out, self.c_total, self.c_status):
            c.icon_box.refresh_theme()
        self._fill_table()

    def apply_theme(self, _name=None):
        self.refresh_theme()
