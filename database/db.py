"""Penyimpanan data pengunjung (SQLite).

Koneksi dibuka per operasi sehingga aman dipakai dari thread mana pun.
Tanggal memakai format 'YYYY-MM-DD', timestamp 'YYYY-MM-DD HH:MM:SS'.
"""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

# Tipe video: untuk data lama (tanpa kolom source_type) ditebak dari teks sumber
_TIPE = ("COALESCE(s.source_type, CASE WHEN s.source LIKE 'Webcam%' THEN 'Webcam' "
         "WHEN s.source LIKE 'CCTV%' THEN 'CCTV' ELSE 'File Video' END)")

_LOG_SQL = f"""
SELECT l.timestamp AS waktu, l.vehicle_class AS kelas, l.group_name AS kelompok,
       l.direction AS arah, l.track_id AS track_id, {_TIPE} AS tipe_video,
       s.source AS sumber, l.gate AS gerbang, s.model_name AS model
FROM traffic_log l LEFT JOIN sessions s ON s.id = l.session_id
WHERE date(l.timestamp) BETWEEN ? AND ?
ORDER BY l.timestamp DESC
"""

LOG_TABLE_COLUMNS = ["waktu", "kelas", "kelompok", "arah", "track_id", "tipe_video", "sumber"]


def _exclude_clause(exclude_groups):
    if not exclude_groups:
        return "", ()
    ph = ",".join("?" * len(exclude_groups))
    return f" AND COALESCE(group_name,'') NOT IN ({ph})", tuple(exclude_groups)


class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._conn()) as c, c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time TEXT, end_time TEXT,
                model_name TEXT, source TEXT, gate TEXT);
            CREATE TABLE IF NOT EXISTS traffic_log(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER, timestamp TEXT,
                vehicle_class TEXT, group_name TEXT,
                direction TEXT, gate TEXT, track_id INTEGER);
            CREATE INDEX IF NOT EXISTS idx_log_time ON traffic_log(timestamp);
            """)
            # migrasi: tambah kolom source_type pada database lama
            cols = [r[1] for r in c.execute("PRAGMA table_info(sessions)").fetchall()]
            if "source_type" not in cols:
                c.execute("ALTER TABLE sessions ADD COLUMN source_type TEXT")

    def _conn(self):
        return sqlite3.connect(self.path)

    # ---- sesi ----
    def start_session(self, model_name, source, gate, source_type=None):
        with closing(self._conn()) as c, c:
            cur = c.execute(
                "INSERT INTO sessions(start_time, model_name, source, gate, source_type) "
                "VALUES(?,?,?,?,?)",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), model_name, source, gate,
                 source_type))
            return cur.lastrowid

    def end_session(self, session_id):
        if session_id is None:
            return
        with closing(self._conn()) as c, c:
            c.execute("UPDATE sessions SET end_time=? WHERE id=?",
                      (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), session_id))

    # ---- log ----
    def log_event(self, session_id, ts, vehicle_class, group, direction, gate, track_id):
        with closing(self._conn()) as c, c:
            c.execute(
                "INSERT INTO traffic_log(session_id,timestamp,vehicle_class,group_name,"
                "direction,gate,track_id) VALUES(?,?,?,?,?,?,?)",
                (session_id, ts, vehicle_class, group, direction, gate, track_id))

    # ---- query untuk dashboard ----
    def last_date(self):
        """Tanggal terakhir yang punya data, atau None."""
        with closing(self._conn()) as c:
            return c.execute("SELECT MAX(date(timestamp)) FROM traffic_log").fetchone()[0]

    def counts_by_class(self, d_from, d_to, exclude_groups=()):
        ex, exp = _exclude_clause(exclude_groups)
        with closing(self._conn()) as c:
            return c.execute(
                "SELECT vehicle_class, SUM(direction='masuk'), SUM(direction='keluar') "
                "FROM traffic_log WHERE date(timestamp) BETWEEN ? AND ?" + ex +
                " GROUP BY vehicle_class ORDER BY vehicle_class", (d_from, d_to) + exp).fetchall()

    def counts_by_bin(self, d_from, d_to, bin_minutes=1, exclude_groups=()):
        """[(tanggal, nomor_bin, masuk, keluar)] ; nomor_bin = menit_sejak_tengah_malam // bin_minutes"""
        ex, exp = _exclude_clause(exclude_groups)
        with closing(self._conn()) as c:
            rows = c.execute(
                "SELECT date(timestamp), "
                "(CAST(strftime('%H', timestamp) AS INTEGER)*60 + "
                " CAST(strftime('%M', timestamp) AS INTEGER)) / ?, "
                "SUM(direction='masuk'), SUM(direction='keluar') "
                "FROM traffic_log WHERE date(timestamp) BETWEEN ? AND ?" + ex +
                " GROUP BY 1, 2 ORDER BY 1, 2", (int(bin_minutes), d_from, d_to) + exp).fetchall()
        return [(d, int(b), m or 0, k or 0) for d, b, m, k in rows]

    def counts_by_hour(self, d_from, d_to):
        """{jam: (masuk, keluar)}"""
        with closing(self._conn()) as c:
            rows = c.execute(
                "SELECT CAST(strftime('%H', timestamp) AS INTEGER), "
                "SUM(direction='masuk'), SUM(direction='keluar') "
                "FROM traffic_log WHERE date(timestamp) BETWEEN ? AND ? "
                "GROUP BY 1", (d_from, d_to)).fetchall()
        return {h: (m or 0, k or 0) for h, m, k in rows}

    # ---- hapus data (dari halaman Riwayat) ----
    def list_sessions(self, d_from, d_to):
        """[(id, waktu_mulai, tipe_video, sumber, jumlah_data)] sesi yang MULAI pada rentang tanggal."""
        with closing(self._conn()) as c:
            return c.execute(
                "SELECT s.id, s.start_time, " + _TIPE + ", COALESCE(s.source,''), COUNT(l.id) "
                "FROM sessions s LEFT JOIN traffic_log l ON l.session_id = s.id "
                "WHERE date(s.start_time) BETWEEN ? AND ? GROUP BY s.id ORDER BY s.id DESC",
                (d_from, d_to)).fetchall()

    def count_session(self, session_id):
        with closing(self._conn()) as c:
            return c.execute("SELECT COUNT(*) FROM traffic_log WHERE session_id=?",
                             (session_id,)).fetchone()[0]

    def delete_session(self, session_id):
        """Hapus semua data satu sesi beserta catatan sesinya. Mengembalikan jumlah data terhapus."""
        with closing(self._conn()) as c, c:
            n = c.execute("DELETE FROM traffic_log WHERE session_id=?", (session_id,)).rowcount
            c.execute("DELETE FROM sessions WHERE id=?", (session_id,))
            return n

    def count_range(self, d_from, d_to):
        with closing(self._conn()) as c:
            return c.execute("SELECT COUNT(*) FROM traffic_log WHERE date(timestamp) BETWEEN ? AND ?",
                             (d_from, d_to)).fetchone()[0]

    def delete_range(self, d_from, d_to):
        """Hapus semua data pada rentang tanggal. Catatan sesi dibiarkan. Mengembalikan jumlah terhapus."""
        with closing(self._conn()) as c, c:
            return c.execute("DELETE FROM traffic_log WHERE date(timestamp) BETWEEN ? AND ?",
                             (d_from, d_to)).rowcount

    # ---- riwayat / ekspor ----
    def fetch_logs(self, d_from, d_to, limit=500):
        """Baris untuk tabel Riwayat: waktu, kelas, kelompok, arah, track_id, tipe_video, sumber."""
        df = self.export_df(d_from, d_to).head(limit)[LOG_TABLE_COLUMNS]
        return df.values.tolist()

    def export_df(self, d_from, d_to):
        with closing(self._conn()) as c:
            return pd.read_sql_query(_LOG_SQL, c, params=(d_from, d_to))
