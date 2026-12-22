"""Halaman Proses Video: panggung video + panel pengaturan + hitungan pengunjung sesi ini."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ui import icons
from ui.theme import qc
from ui.widgets import (ClassTable, GlassCard, Switch, VideoCanvas, mono_caption, repolish)

MODES = ("file", "webcam", "cctv")
# Teks tombol per sumber. Ubah di sini bila ingin nama tombol yang berbeda.
BUTTON_TEXT = {
    "file": {"start": "Mulai", "stop": "Berhenti", "pause": "Jeda", "resume": "Lanjutkan",
             "restart": "Ulang"},
    "webcam": {"start": "Nyalakan kamera", "stop": "Matikan kamera"},
    "cctv": {"start": "Hubungkan CCTV", "stop": "Putuskan koneksi"},
}
MODE_LABELS = {"file": "File", "webcam": "Webcam", "cctv": "CCTV"}


class VideoPage(QWidget):
    start_clicked = Signal()
    pause_clicked = Signal()      # Jeda <-> Lanjutkan (khusus file)
    restart_clicked = Signal()    # Mulai ulang (khusus file)
    stop_clicked = Signal()       # Matikan kamera / Putuskan CCTV
    mode_changed = Signal(str)
    reset_clicked = Signal()
    line_changed = Signal(float, float, float, float)
    line_committed = Signal()
    invert_changed = Signal(bool)
    file_chosen = Signal(str)

    def __init__(self):
        super().__init__()
        self.mode = "file"
        self.state = "idle"       # idle | running | paused
        self.ended = False        # sesi sebelumnya sudah selesai (untuk mengaktifkan Ulang)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self._build_stage_card(), 3)
        sc = self._build_settings_card()
        row.addWidget(sc, 2)
        row.setAlignment(sc, Qt.AlignTop)
        outer.addLayout(row)
        outer.addWidget(self._build_counts_card())
        outer.addStretch(1)
        self._set_mode("file")
        self.refresh_theme()

    # ------------------------------------------------------------ panggung video
    def _build_stage_card(self):
        card = GlassCard(radius=22)
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 14)
        v.setSpacing(10)

        top = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(mono_caption("✦ YOLOV8 + BYTETRACK // VISION MATRIX"))
        t = QLabel("Pemrosesan Video")
        t.setObjectName("h2")
        col.addWidget(t)
        top.addLayout(col)
        top.addStretch()
        pill = QFrame()
        pill.setObjectName("pill")
        pill.setFixedHeight(36)
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(14, 0, 16, 0)
        self.chip = QLabel("● SIAP")
        self.chip.setObjectName("chip")
        self.chip.setProperty("state", "idle")
        pl.addWidget(self.chip)
        top.addWidget(pill, 0, Qt.AlignTop)
        v.addLayout(top)

        self.canvas = VideoCanvas()
        self.canvas.MAX_H = 540
        self.canvas.line_changed.connect(self.line_changed)
        self.canvas.line_committed.connect(self.line_committed)
        v.addWidget(self.canvas)

        foot = QHBoxLayout()
        self.lbl_src = QLabel("Video: -")
        self.lbl_src.setObjectName("mono")
        self.lbl_stat = QLabel("Frame 0 | FPS: - | pengunjung masuk: 0 | keluar: 0")
        self.lbl_stat.setObjectName("monoMint")
        foot.addWidget(self.lbl_src)
        foot.addStretch()
        foot.addWidget(self.lbl_stat)
        v.addLayout(foot)
        hint = QLabel("Geser dua titik lingkaran emas-hijau di atas video untuk mengatur posisi garis "
                      "hitung virtual (di pintu masuk atau jalur setapak).")
        hint.setObjectName("small")
        hint.setWordWrap(True)
        v.addWidget(hint)
        return card

    # -------------------------------------------------------- panel pengaturan
    def _lbl(self, text):
        lb = QLabel(text)
        lb.setObjectName("muted")
        lb.setStyleSheet("font-weight: 600; font-size: 9pt;")
        lb.setWordWrap(True)
        return lb

    def _build_settings_card(self):
        card = GlassCard(radius=22)
        card.setMinimumWidth(420)
        v = QVBoxLayout(card)
        v.setContentsMargins(24, 18, 24, 18)
        v.setSpacing(8)

        hr = QHBoxLayout()
        self.ic_head = QLabel()
        hr.addWidget(self.ic_head)
        t = QLabel("Pengaturan Video")
        t.setObjectName("h3")
        hr.addWidget(t)
        hr.addStretch()
        v.addLayout(hr)

        v.addWidget(self._lbl("Sumber Video"))
        seg = QHBoxLayout()
        seg.setSpacing(8)
        self.grp = QButtonGroup(self)
        self.grp.setExclusive(True)
        self.btns = {}
        for key in MODES:
            b = QPushButton(MODE_LABELS[key])
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.grp.addButton(b)
            b.clicked.connect(lambda _=False, k=key: self._set_mode(k))
            self.btns[key] = b
            seg.addWidget(b, 1)
        v.addLayout(seg)
        v.addSpacing(2)

        # -- input: file
        self.pg_file = QWidget()
        fl = QVBoxLayout(self.pg_file)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        fl.addWidget(self._lbl("File / Stream Path"))
        self.ed_file = QLineEdit()
        self.ed_file.setReadOnly(True)
        self.ed_file.setPlaceholderText("Belum ada file dipilih")
        self.btn_file = QPushButton("  Pilih file video lokal...")
        self.btn_file.setCursor(Qt.PointingHandCursor)
        self.btn_file.clicked.connect(self.choose_file)
        fl.addWidget(self.ed_file)
        fl.addWidget(self.btn_file)
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(4)
        self.sp_start = QSpinBox()
        self.sp_start.setRange(0, 86400)
        self.sp_dur = QSpinBox()
        self.sp_dur.setRange(0, 86400)
        g.addWidget(self._lbl("Mulai (detik)"), 0, 0)
        g.addWidget(self._lbl("Durasi (0 = penuh)"), 0, 1)
        g.addWidget(self.sp_start, 1, 0)
        g.addWidget(self.sp_dur, 1, 1)
        fl.addLayout(g)
        v.addWidget(self.pg_file)

        # -- input: webcam
        self.pg_cam = QWidget()
        cl = QVBoxLayout(self.pg_cam)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.sp_cam = QSpinBox()
        self.sp_cam.setRange(0, 9)
        cl.addWidget(self._lbl("Nomor kamera"))
        cl.addWidget(self.sp_cam)
        small = QLabel("0 = kamera bawaan laptop. Coba 1 atau 2 untuk kamera USB.")
        small.setObjectName("small")
        small.setWordWrap(True)
        cl.addWidget(small)
        v.addWidget(self.pg_cam)

        # -- input: CCTV
        self.pg_cctv = QWidget()
        tl = QVBoxLayout(self.pg_cctv)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        self.ed_rtsp = QLineEdit()
        self.ed_rtsp.setPlaceholderText("rtsp://user:pass@192.168.1.10:554/stream")
        tl.addWidget(self._lbl("Alamat stream CCTV (RTSP)"))
        tl.addWidget(self.ed_rtsp)
        v.addWidget(self.pg_cctv)

        # -- balik arah (saklar)
        sw = QFrame()
        sw.setObjectName("pill")
        sw.setFixedHeight(46)
        swl = QHBoxLayout(sw)
        swl.setContentsMargins(18, 0, 14, 0)
        lb = QLabel("Balik Arah Masuk/Keluar")
        lb.setStyleSheet("font-weight: 600;")
        self.chk_invert = Switch()
        self.chk_invert.toggled.connect(self.invert_changed)
        swl.addWidget(lb)
        swl.addStretch()
        swl.addWidget(self.chk_invert)
        v.addSpacing(2)
        v.addWidget(sw)

        br = QHBoxLayout()
        br.setSpacing(8)
        self.btn_start = QPushButton("Mulai")
        self.btn_start.setObjectName("mint")
        self.btn_pause = QPushButton("Jeda")
        self.btn_pause.setObjectName("moss")
        self.btn_restart = QPushButton("Ulang")
        self.btn_stop = QPushButton("Berhenti")
        self.btn_stop.setObjectName("moss")
        for b in (self.btn_start, self.btn_pause, self.btn_restart, self.btn_stop):
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("size", "xl")
            br.addWidget(b, 1)
        self.btn_start.clicked.connect(self._on_main_clicked)
        self.btn_pause.clicked.connect(lambda: self.pause_clicked.emit())
        self.btn_restart.clicked.connect(lambda: self.restart_clicked.emit())
        self.btn_stop.clicked.connect(lambda: self.stop_clicked.emit())
        v.addSpacing(4)
        v.addLayout(br)

        self._lockables = [self.btn_file, self.sp_start, self.sp_dur, self.sp_cam,
                           self.ed_rtsp, *self.btns.values()]
        return card

    # ------------------------------------------------------------ kartu hitungan
    def _build_counts_card(self):
        card = GlassCard(radius=22)
        v = QVBoxLayout(card)
        v.setContentsMargins(24, 14, 24, 12)
        v.setSpacing(4)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel("Hitungan Pengunjung Sesi Ini")
        t.setObjectName("h3")
        s = QLabel("Tercatat otomatis setiap orang melewati garis hitung virtual.")
        s.setObjectName("small")
        col.addWidget(t)
        col.addWidget(s)
        head.addLayout(col)
        head.addStretch()
        self.btn_reset = QPushButton("  Reset Hitungan")
        self.btn_reset.setProperty("size", "sm")
        self.btn_reset.setCursor(Qt.PointingHandCursor)
        self.btn_reset.clicked.connect(lambda: self.reset_clicked.emit())
        head.addWidget(self.btn_reset, 0, Qt.AlignTop)
        v.addLayout(head)
        self.table = ClassTable(["Kategori", "Masuk", "Keluar", "Total"])
        v.addWidget(self.table)
        return card

    # -------------------------------------------------------------------- logika
    def _set_mode(self, key):
        self.mode = key
        self.btns[key].setChecked(True)
        self.pg_file.setVisible(key == "file")
        self.pg_cam.setVisible(key == "webcam")
        self.pg_cctv.setVisible(key == "cctv")
        self._apply_buttons()
        self.mode_changed.emit(key)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih video", self.ed_file.text() or "",
            "Video (*.mp4 *.avi *.mov *.mkv);;Semua file (*)")
        if path:
            self.ed_file.setText(path)
            self.lbl_src.setText(f"Video: {Path(path).name}")
            self.file_chosen.emit(path)

    def source_info(self):
        return {"mode": self.mode, "file": self.ed_file.text().strip(),
                "webcam": self.sp_cam.value(), "rtsp": self.ed_rtsp.text().strip(),
                "start": self.sp_start.value(), "duration": self.sp_dur.value()}

    def load_from_cfg(self, cfg):
        self._set_mode(cfg.get("source_mode", "file") if cfg.get("source_mode") in MODES else "file")
        fp = cfg.get("file_path", "")
        self.ed_file.setText(fp)
        if fp:
            self.lbl_src.setText(f"Video: {Path(fp).name}")
        self.sp_cam.setValue(int(cfg.get("webcam_index", 0)))
        self.ed_rtsp.setText(cfg.get("rtsp_url", ""))
        self.sp_start.setValue(int(cfg.get("start_sec", 0)))
        self.sp_dur.setValue(int(cfg.get("duration_sec", 0)))
        self.chk_invert.blockSignals(True)
        self.chk_invert.setChecked(bool(cfg.get("invert", False)))
        self.chk_invert.blockSignals(False)
        self.chk_invert.update()
        self.canvas.set_invert(bool(cfg.get("invert", False)))
        self.canvas.set_line(*cfg.get("line", [0.1, 0.6, 0.9, 0.6]))

    def set_state(self, state, ended=False):
        """state: 'idle' | 'running' | 'paused'. Sumber hanya terkunci saat berjalan
        (saat dijeda, mengganti sumber/file mengakhiri sesi tersebut)."""
        self.state, self.ended = state, ended
        for w in self._lockables:
            w.setEnabled(state != "running")
        self._apply_buttons()

    def _apply_buttons(self):
        mode, st = self.mode, self.state
        t = BUTTON_TEXT[mode]
        live = mode != "file"                       # webcam / CCTV: hanya mulai & stop
        self.btn_pause.setVisible(not live)
        self.btn_restart.setVisible(not live)
        self.btn_stop.setVisible(live)
        active = st in ("running", "paused")
        if live:
            self.btn_start.setText(" " + t["start"])
            self.btn_stop.setText(" " + t["stop"])
            self.btn_start.setEnabled(st == "idle")
            self.btn_stop.setEnabled(st == "running")
            stop_style = False
        else:                                       # file: tombol pertama Mulai <-> Berhenti
            self.btn_start.setText(" " + (t["stop"] if active else t["start"]))
            self.btn_start.setEnabled(True)
            self.btn_restart.setText(" " + t["restart"])
            self.btn_pause.setText(" " + (t["resume"] if st == "paused" else t["pause"]))
            self.btn_pause.setEnabled(active)
            self.btn_restart.setEnabled(active or self.ended)
            stop_style = active
        self.btn_start.setProperty("stop", stop_style)   # merah saat berfungsi sebagai Berhenti
        repolish(self.btn_start)
        self._refresh_btn_icons(active, live)

    def _refresh_btn_icons(self, active=None, live=None):
        if active is None:
            active = self.state in ("running", "paused")
        if live is None:
            live = self.mode != "file"
        bt, mt = qc("btn_text").name(), qc("moss_text").name()
        start_icon = "stop" if (active and not live and self.btn_start.property("stop")) else "play"
        self.btn_start.setIcon(QIcon(icons.pixmap(start_icon, bt, 16)))
        self.btn_pause.setIcon(QIcon(icons.pixmap("play" if self.state == "paused" else "pause", mt, 16)))
        self.btn_restart.setIcon(QIcon(icons.pixmap("rotate", qc("text").name(), 16)))
        self.btn_stop.setIcon(QIcon(icons.pixmap("stop", mt, 16)))
        self.btn_file.setIcon(QIcon(icons.pixmap("folder", qc("text").name(), 16)))
        self.btn_reset.setIcon(QIcon(icons.pixmap("refresh", qc("text").name(), 14)))

    def _on_main_clicked(self):
        """Tombol pertama: Mulai (idle) atau Berhenti (file sedang berjalan/dijeda)."""
        if self.mode == "file" and self.state in ("running", "paused"):
            self.stop_clicked.emit()
        else:
            self.start_clicked.emit()

    def set_chip(self, text, state):
        self.chip.setText(f"● {text}")
        self.chip.setProperty("state", state)
        repolish(self.chip)

    def set_footer(self, left, right):
        self.lbl_src.setText(left)
        self.lbl_stat.setText(right)

    def set_rows(self, rows, total=None):
        rows4 = [[r[0], r[1], r[2], r[1] + r[2]] for r in rows]
        tot4 = [total[0], total[1], total[2], total[1] + total[2]] if total else None
        self.table.set_rows(rows4, tot4)

    def refresh_theme(self):
        self.ic_head.setPixmap(icons.pixmap("sliders", qc("mint").name(), 18))
        self._refresh_btn_icons()
        self.canvas.refresh_theme()
