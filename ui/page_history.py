"""Halaman Riwayat: rekap & log dari database + ekspor CSV/Excel/SQL.

Ekspor DIPISAH PER VIDEO (per sesi): data video 1 dan video 2 tidak bercampur.
  - CSV   : satu file per video (+ rekap_per_video.csv) di dalam satu folder
  - Excel : satu file, satu sheet per video (+ sheet Rekap)
  - SQL   : satu file .sql per video, siap diimpor ke database SQLite lain
"""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
from PySide6.QtCore import QDate, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (QDateEdit, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from database.db import _TIPE
from ui import icons
from ui.dialogs import DeleteDataDialog
from ui.theme import FONT_MONO, qc
from ui.widgets import ClassTable, CompactTable, GlassCard, mono_caption, style_date_edit


class HistoryPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.is_busy = lambda: False      # diisi jendela utama: True saat video sedang diproses/dijeda
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        # ---- kartu judul + filter + ekspor
        head = GlassCard(radius=22)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(24, 14, 24, 14)
        hl.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(mono_caption("✦ ARSIP & EKSPOR"))
        t = QLabel("Riwayat Pengunjung")
        t.setObjectName("h2")
        col.addWidget(t)
        hl.addLayout(col)
        hl.addStretch()
        self.d_from = QDateEdit(QDate.currentDate())
        self.d_to = QDateEdit(QDate.currentDate())
        for d in (self.d_from, self.d_to):
            style_date_edit(d)
            hl.addWidget(d)
        self.b_show = QPushButton("Filter")
        self.b_csv = QPushButton("  Ekspor CSV")
        self.b_csv.setObjectName("mint")
        self.b_xls = QPushButton("  Ekspor Excel")
        self.b_sql = QPushButton("  Ekspor SQL")
        self.b_del = QPushButton("  Hapus Data")
        self.b_del.setObjectName("moss")
        for b in (self.b_show, self.b_csv, self.b_xls, self.b_sql, self.b_del):
            b.setCursor(Qt.PointingHandCursor)
            hl.addWidget(b)
        self.b_show.clicked.connect(self.refresh)
        self.b_del.clicked.connect(self._delete)
        self.b_csv.clicked.connect(lambda: self._export("csv"))
        self.b_xls.clicked.connect(lambda: self._export("xlsx"))
        self.b_sql.clicked.connect(lambda: self._export("sql"))
        outer.addWidget(head)

        # ---- rekap
        rc = GlassCard(radius=22)
        rl = QVBoxLayout(rc)
        rl.setContentsMargins(24, 14, 24, 12)
        rl.setSpacing(4)
        t = QLabel("Rekap Pengunjung")
        t.setObjectName("h3")
        rl.addWidget(t)
        self.recap = ClassTable(["Kategori", "Masuk", "Keluar", "Total"],
                                "Belum ada data pada rentang tanggal ini.")
        rl.addWidget(self.recap)
        outer.addWidget(rc)

        # ---- log
        lc = GlassCard(radius=22)
        ll = QVBoxLayout(lc)
        ll.setContentsMargins(24, 14, 24, 14)
        ll.setSpacing(6)
        lh = QHBoxLayout()
        col2 = QVBoxLayout()
        col2.setSpacing(1)
        t2 = QLabel("Log Penyeberangan Terbaru")
        t2.setObjectName("h3")
        s2 = QLabel("Maksimal 500 baris terbaru")
        s2.setObjectName("small")
        col2.addWidget(t2)
        col2.addWidget(s2)
        lh.addLayout(col2)
        lh.addStretch()
        badge = QFrame()
        badge.setObjectName("badge")
        bl = QHBoxLayout(badge)
        bl.setContentsMargins(12, 3, 12, 3)
        self.lbl_count = mono_caption("0 BARIS")
        bl.addWidget(self.lbl_count)
        lh.addWidget(badge, 0, Qt.AlignTop)
        ll.addLayout(lh)
        cols = ["Waktu", "Kelas", "Kelompok", "Arah", "Track ID", "Tipe Video", "Sumber"]
        self.table = CompactTable(0, len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setMinimumHeight(160)
        ll.addWidget(self.table, 1)
        outer.addWidget(lc, 1)
        self.refresh_theme()

    def refresh_theme(self):
        self.b_csv.setIcon(QIcon(icons.pixmap("download", qc("btn_text").name(), 16)))
        self.b_xls.setIcon(QIcon(icons.pixmap("sheet", qc("text").name(), 16)))
        self.b_sql.setIcon(QIcon(icons.pixmap("download", qc("text").name(), 16)))
        self.b_del.setIcon(QIcon(icons.pixmap("trash", qc("moss_text").name(), 16)))

    def _range(self):
        return (self.d_from.date().toString("yyyy-MM-dd"),
                self.d_to.date().toString("yyyy-MM-dd"))

    def refresh(self):
        a, b = self._range()
        rows = self.db.counts_by_class(a, b)
        self.recap.set_rows([[n, m or 0, k or 0, (m or 0) + (k or 0)] for n, m, k in rows])
        data = self.db.fetch_logs(a, b, 500)
        self.lbl_count.setText(f"{len(data)} BARIS")
        mono = QFont(FONT_MONO)
        mono.setPointSizeF(9.5)
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(data))
        for r, row in enumerate(data):
            for c, v in enumerate(row):
                it = QTableWidgetItem("" if v is None else str(v))
                if c in (0, 4):
                    it.setFont(mono)
                if c == 3:
                    it.setForeground(qc("mint") if str(v).lower() == "masuk" else qc("text"))
                if c == 6:
                    it.setToolTip(it.text())      # sumber panjang: lihat penuh lewat tooltip
                self.table.setItem(r, c, it)
        self.table.setUpdatesEnabled(True)

    def _delete(self):
        if self.is_busy():
            QMessageBox.information(self, "Hapus Data",
                                    "Hentikan atau selesaikan pemrosesan video dulu sebelum menghapus data.")
            return
        a, b = self._range()
        dlg = DeleteDataDialog(self.db, a, b, self)
        if not dlg.exec():
            return
        mode, arg = dlg.choice()
        if mode == "session":
            n = self.db.count_session(arg)
            ask = f"Hapus sesi #{arg} beserta {n} data pengunjungnya?"
        else:
            n = self.db.count_range(*arg)
            ask = f"Hapus {n} data pengunjung pada {arg[0]} s/d {arg[1]}?"
        if QMessageBox.question(self, "Konfirmasi hapus", ask + "\nTindakan ini tidak bisa dibatalkan.",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        deleted = self.db.delete_session(arg) if mode == "session" else self.db.delete_range(*arg)
        QMessageBox.information(self, "Hapus Data", f"{deleted} data berhasil dihapus.")
        self.refresh()

    # ------------------------------------------------------------------
    #  Ekspor per video (per sesi)
    # ------------------------------------------------------------------
    @staticmethod
    def _mask(text):
        """Sembunyikan user:password pada link CCTV agar tidak ikut tertulis di file ekspor."""
        return re.sub(r"://[^@/\s]+@", "://", str(text or ""))

    @classmethod
    def _label(cls, source):
        """'File Video: rekaman1.mp4' -> 'rekaman1' (aman untuk nama file/sheet)."""
        t = cls._mask(source)
        t = re.sub(r"^(File Video|CCTV|Webcam)\s*:\s*", "", t, flags=re.I).strip()
        if "://" in t:
            t = re.sub(r"^[a-z]+://", "", t, flags=re.I).split("/")[0]
        else:
            t = Path(t.replace("\\", "/")).stem or t
        t = re.sub(r"[^\w\-. ]+", "_", t).strip(" ._")
        return (t or "video")[:40]

    def _fetch_sessions(self, a, b):
        """Semua baris log pada rentang tanggal + info sesinya (satu query)."""
        sql = f"""
        SELECT l.session_id AS session_id, l.timestamp AS waktu, l.vehicle_class AS kelas,
               l.group_name AS kelompok, l.direction AS arah, l.track_id AS track_id,
               {_TIPE} AS tipe_video, s.source AS sumber, l.gate AS gerbang,
               s.model_name AS model, s.start_time AS mulai, s.end_time AS selesai,
               s.gate AS gate_sesi, s.source_type AS source_type_raw
        FROM traffic_log l LEFT JOIN sessions s ON s.id = l.session_id
        WHERE date(l.timestamp) BETWEEN ? AND ?
        ORDER BY l.session_id, l.timestamp"""
        with closing(sqlite3.connect(self.db.path)) as c:
            return pd.read_sql_query(sql, c, params=(a, b))

    def _split_videos(self, df):
        """-> list dict per video (urut sesi): n, sid, label, tipe, sumber, mulai, selesai, data."""
        videos = []
        df = df.copy()
        df["sumber"] = df["sumber"].map(self._mask)
        for n, (sid, g) in enumerate(df.groupby("session_id", dropna=False, sort=True), 1):
            g = g.sort_values("waktu")
            first = g.iloc[0]
            arah = g["arah"].astype(str).str.lower()
            videos.append({
                "n": n, "sid": None if pd.isna(sid) else int(sid),
                "label": self._label(first["sumber"]), "tipe": first["tipe_video"],
                "sumber": first["sumber"], "mulai": first["mulai"], "selesai": first["selesai"],
                "masuk": int((arah == "masuk").sum()), "keluar": int((arah == "keluar").sum()),
                "data": g,
            })
        return videos

    @staticmethod
    def _view(v):
        """Kolom yang tampil di CSV/Excel (tanpa kolom teknis)."""
        return v["data"][["waktu", "kelas", "kelompok", "arah", "track_id",
                          "tipe_video", "sumber", "gerbang", "model"]]

    @staticmethod
    def _rekap(videos):
        return pd.DataFrame([{
            "Video": f"Video {v['n']}", "Sesi": v["sid"] if v["sid"] is not None else "-",
            "Tipe": v["tipe"], "Sumber": v["sumber"], "Mulai": v["mulai"], "Selesai": v["selesai"],
            "Masuk": v["masuk"], "Keluar": v["keluar"], "Total": v["masuk"] + v["keluar"],
        } for v in videos])

    @staticmethod
    def _q(x):
        """Nilai -> literal SQL."""
        if x is None or (isinstance(x, float) and pd.isna(x)) or (not isinstance(x, str) and pd.isna(x)):
            return "NULL"
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            return str(int(x)) if float(x).is_integer() else repr(float(x))
        return "'" + str(x).replace("'", "''") + "'"

    def _sql_text(self, v, a, b):
        q = self._q
        g = v["data"]
        first = g.iloc[0]
        lines = [
            f"-- Ekspor Hutan Kampus Visitor Counter | Video {v['n']}: {v['sumber']}",
            f"-- Sesi asal: {v['sid']} | Rentang tanggal: {a} s/d {b} | {len(g)} baris data",
            "-- Impor: sqlite3 database.db < file_ini.sql",
            "BEGIN TRANSACTION;",
            "CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "start_time TEXT, end_time TEXT, model_name TEXT, source TEXT, gate TEXT, source_type TEXT);",
            "CREATE TABLE IF NOT EXISTS traffic_log(id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "session_id INTEGER, timestamp TEXT, vehicle_class TEXT, group_name TEXT, "
            "direction TEXT, gate TEXT, track_id INTEGER);",
        ]
        sid = v["sid"]
        if sid is not None:
            lines.append(
                "INSERT OR IGNORE INTO sessions(id,start_time,end_time,model_name,source,gate,source_type) "
                f"VALUES({sid},{q(first['mulai'])},{q(first['selesai'])},{q(first['model'])},"
                f"{q(first['sumber'])},{q(first['gate_sesi'])},{q(first['source_type_raw'])});")
        sid_sql = "NULL" if sid is None else str(sid)
        for r in g.itertuples(index=False):
            lines.append(
                "INSERT INTO traffic_log(session_id,timestamp,vehicle_class,group_name,direction,gate,track_id) "
                f"VALUES({sid_sql},{q(r.waktu)},{q(r.kelas)},{q(r.kelompok)},{q(r.arah)},"
                f"{q(r.gerbang)},{q(r.track_id)});")
        lines.append("COMMIT;")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sheet_name(v):
        t = re.sub(r"[\[\]:*?/\\]", "", f"V{v['n']} {v['label']}")
        return t[:31]

    def _export(self, kind):
        a, b = self._range()
        df = self._fetch_sessions(a, b)
        if df.empty:
            QMessageBox.information(self, "Ekspor", "Tidak ada data pada rentang tanggal ini.")
            return
        videos = self._split_videos(df)
        try:
            if kind == "xlsx":
                path, _ = QFileDialog.getSaveFileName(
                    self, "Simpan laporan", f"laporan_pengunjung_{a}_{b}.xlsx", "Excel (*.xlsx)")
                if not path:
                    return
                with pd.ExcelWriter(path) as xw:
                    self._rekap(videos).to_excel(xw, sheet_name="Rekap", index=False)
                    for v in videos:
                        self._view(v).to_excel(xw, sheet_name=self._sheet_name(v), index=False)
                QMessageBox.information(
                    self, "Ekspor", f"Berhasil disimpan ({len(videos)} video, masing-masing 1 sheet):\n{path}")
                return

            base = QFileDialog.getExistingDirectory(self, "Pilih folder penyimpanan")
            if not base:
                return
            out = Path(base) / f"laporan_pengunjung_{a}_{b}_{kind}"
            out.mkdir(parents=True, exist_ok=True)
            for v in videos:
                stem = f"video{v['n']}_sesi{v['sid'] if v['sid'] is not None else 'x'}_{v['label']}"
                if kind == "csv":
                    self._view(v).to_csv(out / f"{stem}.csv", index=False, encoding="utf-8-sig")
                else:
                    (out / f"{stem}.sql").write_text(self._sql_text(v, a, b), encoding="utf-8")
            if kind == "csv":
                self._rekap(videos).to_csv(out / "rekap_per_video.csv", index=False, encoding="utf-8-sig")
            QMessageBox.information(
                self, "Ekspor", f"Berhasil: {len(videos)} file {kind.upper()} (satu per video) disimpan di:\n{out}")
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        except Exception as e:
            QMessageBox.critical(self, "Ekspor gagal", str(e))
