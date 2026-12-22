"""Jendela utama Hutan Kampus Visitor Counter (sidebar + 3 halaman)."""
from pathlib import Path

import cv2
from PySide6.QtCore import QSize, Qt, QTime, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

import re

from core.config import (DATA_DIR, DB_NAME, app_dir, build_group_map, find_model,
                         load_config, save_config)
from core.timefmt import fmt_clock, fmt_elapsed
from core.video_thread import VideoThread, bgr_to_qimage
from database.db import Database
from ui import icons, theme
from ui.page_dashboard import DashboardPage
from ui.page_history import HistoryPage
from ui.page_video import VideoPage
from ui.theme import qc
from ui.widgets import Backdrop, GlassCard, repolish

TITLES = ["Dashboard", "Proses Video", "Riwayat"]
KIND = {"file": "Video rekaman", "webcam": "Webcam", "cctv": "CCTV"}
TIPE = {"file": "File Video", "webcam": "Webcam", "cctv": "CCTV"}


def mask_credentials(url: str) -> str:
    """rtsp://user:pass@host -> rtsp://***@host (jangan simpan kata sandi di database)."""
    return re.sub(r"://[^@/\s]+@", "://***@", url)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1600, 900)
        self.setMinimumSize(1100, 680)

        self.cfg = load_config()
        theme.set_theme(self.cfg.get("theme", "dark"))
        self.app_name = str(self.cfg.get("app_name", "Hutan Kampus"))
        self.app_sub = str(self.cfg.get("app_subtitle", "Visitor Counter"))
        self.app_name_text = str(self.cfg.get("brand_name", "SI-PANESA"))
        self.app_sub_text = str(self.cfg.get("brand_sub", "Penghitung Pengunjung Hutan UNESA"))
        self.setWindowTitle(f"{self.app_name_text} - Sistem Penghitung Arus Pengunjung Hutan UNESA")
        save_config(self.cfg)    # memastikan kunci baru (mis. app_name) tertulis di config.json
        self._restart_pending = False
        self._user_stop = False
        self._pos = self._total = 0.0       # posisi/durasi video (file), dari thread
        self._session_mode = "file"
        self.db = Database(DATA_DIR / DB_NAME)
        self.group_map = build_group_map(self.cfg["groups"])
        self.non_vehicle = set(self.cfg.get("non_vehicle_groups", []))

        self.worker = None
        self.session_id = None
        self.model_path = ""
        self.counts = {}
        self.fps = 0.0
        self.frame_no = 0
        self.ran = False
        self.got_frame = False
        self.src_label = "-"
        self.src_kind = KIND["file"]

        self._build_ui()
        self._apply_theme()
        self._resolve_model()
        self.video_page.load_from_cfg(self.cfg)
        self._preview_file()
        self._refresh_all()
        self.go(0)
        self._sidebar_status("Siap digunakan", "idle")

        # segarkan grafik dashboard selama pemrosesan berjalan
        self.timer = QTimer(self)
        self.timer.setInterval(4000)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start()

    # ------------------------------------------------------------------- UI
    def _build_ui(self):
        root = Backdrop(app_dir() / "assets")
        self.backdrop = root
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(28, 14, 28, 8)      # mengisi penuh lebar layar (tanpa rongga kiri/kanan)
        v.setSpacing(12)
        v.addWidget(self._build_navbar())

        self.dash_page = DashboardPage(self.db, sorted(self.non_vehicle), self.cfg)
        self.video_page = VideoPage()
        self.hist_page = HistoryPage(self.db)
        self.stack = QStackedWidget()
        for page in (self.dash_page, self.video_page, self.hist_page):
            sc = QScrollArea()
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.NoFrame)
            sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            sc.viewport().setAutoFillBackground(False)
            body = QWidget()
            body.setObjectName("pageBody")
            bl = QVBoxLayout(body)
            bl.setContentsMargins(0, 2, 6, 6)
            bl.addWidget(page)
            sc.setWidget(body)
            self.stack.addWidget(sc)
        v.addWidget(self.stack, 1)
        v.addWidget(self._build_footer())

        # ---- sambungan sinyal
        self.dash_page.go_video.connect(self.open_video_page)
        self.hist_page.is_busy = lambda: self.worker is not None
        vp = self.video_page
        vp.start_clicked.connect(self.start)
        vp.pause_clicked.connect(self.toggle_pause)
        vp.restart_clicked.connect(self.restart)
        vp.stop_clicked.connect(self.stop)
        vp.mode_changed.connect(self.on_mode_changed)
        vp.reset_clicked.connect(self.reset_counts)
        vp.line_changed.connect(self.on_line_changed)
        vp.line_committed.connect(lambda: save_config(self.cfg))
        vp.invert_changed.connect(self.on_invert)
        vp.file_chosen.connect(self.on_file_chosen)

    def _build_navbar(self):
        nav = GlassCard(radius=34, strong=True)
        nav.setFixedHeight(66)
        h = QHBoxLayout(nav)
        h.setContentsMargins(14, 8, 18, 8)
        h.setSpacing(14)

        # logo lambang + nama
        self.logo_plate = QFrame()
        self.logo_plate.setObjectName("plate")
        self.logo_plate.setFixedSize(50, 50)
        pl = QHBoxLayout(self.logo_plate)
        pl.setContentsMargins(3, 3, 3, 3)
        self.logo_lbl = QLabel()
        self.logo_lbl.setAlignment(Qt.AlignCenter)
        pl.addWidget(self.logo_lbl)
        self._apply_logo(self.logo_lbl)
        h.addWidget(self.logo_plate)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        brow = QHBoxLayout()
        brow.setSpacing(6)
        t1 = QLabel(self.app_name_text)
        t1.setObjectName("brand")
        star = QLabel("✦")
        star.setObjectName("monoGold")
        brow.addWidget(t1)
        brow.addWidget(star)
        brow.addStretch()
        tcol.addLayout(brow)
        t2 = QLabel(self.app_sub_text)
        t2.setObjectName("small")
        tcol.addWidget(t2)
        h.addLayout(tcol)
        h.addStretch(1)

        # tab kapsul
        trk = QFrame()
        trk.setObjectName("pill")
        trk.setFixedHeight(42)
        tl = QHBoxLayout(trk)
        tl.setContentsMargins(5, 5, 5, 5)
        tl.setSpacing(2)
        self.nav = []
        self._nav_icons = ("dashboard", "scan", "history")
        for i, text in enumerate(TITLES):
            b = QPushButton("  " + text)
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(lambda _=False, k=i: self.go(k))
            self.nav.append(b)
            tl.addWidget(b)
        h.addWidget(trk)
        h.addStretch(1)

        # kanan: model, status, jam, tema
        self.lbl_model = QLabel("Model: -")
        self.lbl_model.setObjectName("mono")
        h.addWidget(self.lbl_model)
        sp = QFrame()
        sp.setObjectName("pill")
        sp.setProperty("h", "sm")
        sp.setFixedHeight(32)
        sl = QHBoxLayout(sp)
        sl.setContentsMargins(14, 0, 14, 0)
        self.lbl_side = QLabel("● Siap digunakan")
        self.lbl_side.setObjectName("chip")
        self.lbl_side.setProperty("state", "idle")
        sl.addWidget(self.lbl_side)
        h.addWidget(sp)
        self.lbl_clock = QLabel("--:--:-- WIB")
        self.lbl_clock.setObjectName("clock")
        h.addWidget(self.lbl_clock)
        self.btn_theme = QPushButton("Sage Mist")
        self.btn_theme.setProperty("size", "sm")
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.setIconSize(QSize(16, 16))
        self.btn_theme.clicked.connect(self.toggle_theme)
        h.addWidget(self.btn_theme)

        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._tick_clock)
        self._clock.start()
        self._tick_clock()
        return nav

    def _build_footer(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 0, 8, 0)
        a = QLabel(f"{self.app_name_text}  •  Universitas Negeri Surabaya")
        a.setObjectName("small")
        b = QLabel("© 2026")
        b.setObjectName("mono")
        h.addWidget(a)
        h.addSpacing(10)
        h.addWidget(b)
        h.addStretch()
        return w

    def _tick_clock(self):
        self.lbl_clock.setText(QTime.currentTime().toString("HH:mm:ss") + " WIB")

    def _apply_theme(self):
        name = self.cfg.get("theme", "dark")
        theme.set_theme(name)
        self.setStyleSheet(theme.build_qss())
        self.backdrop.invalidate()
        for i, b in enumerate(self.nav):
            b.setIcon(icons.icon(self._nav_icons[i], qc("muted").name(), qc("btn_text").name(), 16))
        self.btn_theme.setIcon(QIcon(icons.pixmap("sun" if name == "dark" else "moon", qc("mint").name(), 16)))
        self.btn_theme.setText("  " + theme.CUR["label_toggle"])
        for w in (self.lbl_side, self.video_page.chip):
            repolish(w)
        for page in (self.dash_page, self.video_page, self.hist_page):
            page.refresh_theme()
        for w in self.findChildren(GlassCard):
            w.update()
        self.logo_plate.style().unpolish(self.logo_plate)
        self.logo_plate.style().polish(self.logo_plate)

    def toggle_theme(self):
        self.cfg["theme"] = "light" if self.cfg.get("theme", "dark") == "dark" else "dark"
        save_config(self.cfg)
        self._apply_theme()

    def go(self, idx):
        self.stack.setCurrentIndex(idx)
        self.nav[idx].setChecked(True)
        self.lbl_model.setVisible(idx != 0)      # Dashboard: label model disembunyikan
        if idx == 0:
            self.dash_page.refresh_data()
        elif idx == 2:
            self.hist_page.refresh()

    def open_video_page(self):
        self.go(1)
        if self.video_page.mode == "file" and not self.worker:
            self.video_page.choose_file()

    def _sidebar_status(self, text, state):
        self.lbl_side.setText(f"● {text}")
        self.lbl_side.setProperty("state", state)
        repolish(self.lbl_side)

    # ---------------------------------------------------------------- model
    def _resolve_model(self):
        """Model = file .pt/.onnx di folder models/ (nama bebas; bila ada beberapa, yang terbaru)."""
        p = find_model()
        self.model_path = str(p) if p else ""
        self.cfg["model_path"] = self.model_path
        self.lbl_model.setText(f"MODEL: {p.name}" if p else "MODEL: belum ada file di folder models")

    # -------------------------------------------------------- logo
    def _apply_logo(self, logo):
        """Lambang dari assets/logo.png (ganti file untuk mengganti logo, tanpa mengubah kode);
        ikon jendela dari assets/icon.ico atau logo.png."""
        assets = app_dir() / "assets"
        png, ico = assets / "logo.png", assets / "icon.ico"
        pm = QPixmap(str(png)) if png.exists() else QPixmap()
        if not pm.isNull():
            pm2 = pm.scaled(88, 88, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm2.setDevicePixelRatio(2.0)
            logo.setPixmap(pm2)
        else:
            logo.setText("HK")
        if ico.exists():
            self.setWindowIcon(QIcon(str(ico)))
        elif not pm.isNull():
            self.setWindowIcon(QIcon(pm))

    # -------------------------------------------------------- pratinjau/garis
    def _preview_file(self):
        info = self.video_page.source_info()
        if info["mode"] != "file" or not info["file"] or not Path(info["file"]).exists():
            return
        try:
            cap = cv2.VideoCapture(info["file"])
            if info["start"] > 0:
                cap.set(cv2.CAP_PROP_POS_MSEC, info["start"] * 1000.0)
            ok, frame = cap.read()
            cap.release()
            if ok:
                self.video_page.canvas.set_frame(bgr_to_qimage(frame))
        except Exception:
            pass

    def on_file_chosen(self, path):
        self.cfg["file_path"] = path
        save_config(self.cfg)
        if self.worker:                  # sedang dijeda: pilih file lain = akhiri sesi lama
            self.worker.stop()
        self._preview_file()

    def on_mode_changed(self, key):
        if self.worker and self.video_page.state == "paused":
            self.worker.stop()           # ganti sumber saat dijeda = akhiri sesi lama

    def on_line_changed(self, x1, y1, x2, y2):
        self.cfg["line"] = [x1, y1, x2, y2]
        if self.worker:
            self.worker.set_line(x1, y1, x2, y2)

    def on_invert(self, v):
        self.cfg["invert"] = bool(v)
        self.video_page.canvas.set_invert(v)
        if self.worker:
            self.worker.set_invert(v)
        save_config(self.cfg)

    # -------------------------------------------------------------- kontrol
    def start(self):
        if self.worker:
            return
        self._resolve_model()
        if not self.model_path or not Path(self.model_path).exists():
            QMessageBox.warning(self, "Model",
                                "Tidak ada file model di folder 'models'.\nLetakkan satu file model "
                                "(.pt atau .onnx) di folder tersebut.")
            return
        info = self.video_page.source_info()
        mode = info["mode"]
        if mode == "file":
            if not info["file"] or not Path(info["file"]).exists():
                QMessageBox.warning(self, "Sumber", "Pilih file video terlebih dahulu.")
                return
            source, stype, label = info["file"], "file", Path(info["file"]).name
            detail = info["file"]
        elif mode == "webcam":
            source, stype, label = info["webcam"], "webcam", f"Webcam {info['webcam']}"
            detail = str(info["webcam"])
        else:
            if not info["rtsp"]:
                QMessageBox.warning(self, "Sumber", "Isi alamat RTSP CCTV terlebih dahulu.")
                return
            source, stype, label = info["rtsp"], "rtsp", "CCTV"
            detail = mask_credentials(info["rtsp"])

        self.cfg.update({"source_mode": mode, "file_path": info["file"],
                         "webcam_index": info["webcam"], "rtsp_url": info["rtsp"],
                         "start_sec": info["start"], "duration_sec": info["duration"]})
        save_config(self.cfg)

        self.src_label, self.src_kind = label, KIND[mode]
        self.counts, self.fps, self.frame_no = {}, 0.0, 0
        self.ran, self.got_frame = True, False
        self._pos = self._total = 0.0
        self._session_mode = mode
        self.video_page.canvas.set_overlay("")
        self.session_id = self.db.start_session(
            Path(self.model_path).name, f"{TIPE[mode]}: {detail}",
            self.cfg.get("gate", "Pintu Masuk Hutan"), TIPE[mode])

        w = VideoThread(self.cfg, self.model_path, source, stype,
                        info["start"] if mode == "file" else 0,
                        info["duration"] if mode == "file" else 0)
        w.frame_ready.connect(self.on_frame)
        w.stats.connect(self.on_stats)
        w.crossing.connect(self.on_crossing)
        w.status.connect(self.on_status)
        w.error.connect(self.on_error)
        w.finished.connect(self.on_finished)
        self.worker = w
        self.video_page.set_state("running")
        self.video_page.set_chip("MEMUAT MODEL", "run")
        self._sidebar_status("Memproses video...", "run")
        self._refresh_all()
        w.start()

    def stop(self):
        """Berhenti (file) / Matikan kamera / Putuskan CCTV: mengakhiri sesi."""
        if self.worker:
            self._user_stop = True
            self.worker.stop()
            self._sidebar_status("Menghentikan...", "idle")

    def toggle_pause(self):
        """Jeda <-> Lanjutkan (file video)."""
        if not self.worker:
            return
        if self.worker.paused:
            self.worker.resume()
            self.video_page.set_state("running")
            self.video_page.set_chip("MEMPROSES", "run")
            self._sidebar_status("Memproses video...", "run")
        else:
            self.worker.pause()
            self.video_page.set_state("paused")
            self.video_page.set_chip("DIJEDA", "warn")
            self._sidebar_status("Dijeda", "idle")
        self._update_overlay()

    def restart(self):
        """Mulai ulang dari awal. Data sesi sebelumnya TIDAK dihapus (hapus lewat halaman Riwayat)."""
        if self.worker:
            self._restart_pending = True
            self.worker.stop()
            self._sidebar_status("Memulai ulang...", "run")
        else:
            self.start()

    def reset_counts(self):
        if self.worker:
            self.worker.reset_counts()
        self.counts = {k: [0, 0] for k in self.counts}
        self._refresh_all()

    # --------------------------------------------------------------- sinyal
    def _update_overlay(self):
        """Keterangan di atas video: file = durasi berjalan; webcam = jam; CCTV = tanggal + jam.
        Jam memakai jam komputer saat frame diterima."""
        if not self.ran:
            return
        mode = self._session_mode
        if mode == "file":
            pre = {"running": "Berjalan   ", "paused": "Dijeda   "}.get(self.video_page.state, "")
            text = pre + fmt_elapsed(self._pos, self._total)
        elif mode == "webcam":
            text = "Webcam   " + fmt_clock()
        else:
            text = "CCTV   " + fmt_clock(with_date=True)
        self.video_page.canvas.set_overlay(text)

    def on_frame(self, img):
        self.video_page.canvas.set_frame(img)
        if self._session_mode != "file":
            self._update_overlay()               # jam berjalan tiap frame
        if not self.got_frame or self.video_page.chip.property("state") == "err":
            self.got_frame = True            # juga memulihkan label setelah CCTV tersambung ulang
            self.video_page.set_chip("MEMPROSES", "run")

    def on_stats(self, d):
        self.counts = d["counts"]
        self.fps = d["fps"]
        self.frame_no = d["frame"]
        self._pos = d.get("pos_sec", 0.0)
        self._total = d.get("total_sec", 0.0)
        if self._session_mode == "file":
            self._update_overlay()
        self._refresh_all()

    def on_crossing(self, ev):
        self.db.log_event(self.session_id, ev["time"], ev["cls"], ev["group"],
                          ev["direction"], self.cfg.get("gate", "Pintu Masuk Hutan"), ev["track_id"])

    def on_status(self, msg):
        if "terputus" in msg:
            self.video_page.set_chip("MENYAMBUNG ULANG", "err")
        self._sidebar_status(msg, "run" if self.worker else "idle")

    def on_error(self, msg):
        self.video_page.set_chip("ERROR", "err")
        self._sidebar_status("Terjadi error", "err")
        QMessageBox.critical(self, "Error", msg)

    def on_finished(self):
        self.db.end_session(self.session_id)
        self.worker = None
        self.video_page.set_state("idle", ended=(self.video_page.mode == "file"))
        self._update_overlay()
        if self.video_page.chip.property("state") != "err":
            self.video_page.set_chip("DIHENTIKAN" if self._user_stop else "SELESAI", "idle")
            self._sidebar_status("Siap digunakan", "idle")
        self._user_stop = False
        self._refresh_all()
        self.dash_page.refresh_data()
        if self._restart_pending:
            self._restart_pending = False
            QTimer.singleShot(0, self.start)

    # ------------------------------------------------------------ tampilan
    def _vehicle_rows(self):
        rows = []
        for n, (m, k) in self.counts.items():
            if self.group_map.get(n, "Lainnya") in self.non_vehicle:
                continue
            if m + k > 0:
                rows.append((n, m, k))
        return rows

    def _refresh_all(self):
        rows = self._vehicle_rows()
        masuk = sum(r[1] for r in rows)
        keluar = sum(r[2] for r in rows)
        total = masuk + keluar

        self.video_page.set_rows([[n, m, k] for n, m, k in rows], ["Total", masuk, keluar])
        fps = f"{self.fps:.1f}" if self.fps else "-"
        self.video_page.set_footer(
            f"Video: {self.src_label}",
            f"Frame {self.frame_no} | FPS: {fps} | pengunjung masuk: {masuk} | keluar: {keluar}")

        if self.worker:
            status = "Memproses"
        elif self.ran and total > 0:
            status = "Ada hasil"
        else:
            status = "Belum ada"
        inside = max(0, masuk - keluar)        # perkiraan jumlah orang yang masih di dalam
        self.dash_page.set_summary(masuk, keluar, inside, status,
                                   self.src_kind if self.ran else "-")

    def _on_timer(self):
        if self.worker and self.stack.currentIndex() == 0:
            self.dash_page.refresh_data()

    def closeEvent(self, e):
        if self.worker:
            self.worker.stop()
            self.worker.wait(5000)
        super().closeEvent(e)
