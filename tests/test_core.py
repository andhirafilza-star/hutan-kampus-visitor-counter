"""Uji logika counting & database (tanpa GUI/model). Jalankan: python tests/test_core.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.counter import LineCounter
from database.db import Database

NAMES = {0: "Bus", 1: "Mobil Penumpang", 2: "Pejalan Kaki", 3: "Sepeda Motor", 4: "Truck", 5: "Unmotorized"}
GROUPS = {"Bus": "Kendaraan Bermotor", "Sepeda Motor": "Kendaraan Bermotor"}
W, H = 1000, 1000


def box(cx, bottom):
    return [cx - 20, bottom - 40, cx + 20, bottom]


def run(path, cls_id=3, tid=1, invert=False):
    c = LineCounter(NAMES, GROUPS)
    c.set_line(0.0, 0.5, 1.0, 0.5)   # garis horizontal di y=500, normal mengarah ke bawah
    c.invert = invert
    ev = []
    for y in path:
        ev += c.update([{"id": tid, "xyxy": box(500, y), "cls_id": cls_id, "conf": 0.9}], W, H)
    return c, ev


# 1) bergerak turun (searah normal) -> masuk
c, ev = run(range(400, 601, 10))
assert c.counts["Sepeda Motor"] == [1, 0] and ev[0]["direction"] == "masuk", c.counts

# 2) bergerak naik -> keluar
c, ev = run(range(600, 399, -10))
assert c.counts["Sepeda Motor"] == [0, 1] and ev[0]["direction"] == "keluar"

# 3) balik arah
c, ev = run(range(400, 601, 10), invert=True)
assert c.counts["Sepeda Motor"] == [0, 1]

# 4) jitter di sekitar garis tidak menghitung
c, ev = run([480, 498, 502, 497, 503, 499, 501])
assert ev == [], ev

# 5) satu kendaraan hanya dihitung sekali walau bolak-balik
c, ev = run(list(range(400, 601, 10)) + list(range(600, 399, -10)))
assert len(ev) == 1

# 6) voting kelas: 1 frame salah klasifikasi tidak mengubah hasil
c = LineCounter(NAMES, GROUPS)
c.set_line(0.0, 0.5, 1.0, 0.5)
ys = list(range(400, 601, 10))
for i, y in enumerate(ys):
    cid = 4 if i == 3 else 3   # satu frame dikira Truck
    c.update([{"id": 7, "xyxy": box(500, y), "cls_id": cid, "conf": 0.9}], W, H)
assert c.counts["Sepeda Motor"] == [1, 0] and c.counts["Truck"] == [0, 0]

# 7) di luar segmen garis tidak dihitung
c = LineCounter(NAMES, GROUPS)
c.set_line(0.0, 0.5, 0.3, 0.5)
for y in range(400, 601, 10):
    c.update([{"id": 1, "xyxy": box(900, y), "cls_id": 3, "conf": 0.9}], W, H)
assert c.counts["Sepeda Motor"] == [0, 0]

# 8) database
with tempfile.TemporaryDirectory() as d:
    db = Database(os.path.join(d, "t.db"))
    sid = db.start_session("m.pt", "File: x.mp4", "Gerbang A")
    db.log_event(sid, "2026-10-03 07:15:00", "Sepeda Motor", "Kendaraan Bermotor", "masuk", "Gerbang A", 1)
    db.log_event(sid, "2026-10-03 07:45:00", "Sepeda Motor", "Kendaraan Bermotor", "keluar", "Gerbang A", 2)
    db.log_event(sid, "2026-10-03 08:05:00", "Bus", "Kendaraan Bermotor", "masuk", "Gerbang A", 3)
    db.end_session(sid)
    assert db.counts_by_class("2026-10-03", "2026-10-03") == [("Bus", 1, 0), ("Sepeda Motor", 1, 1)]
    assert db.counts_by_hour("2026-10-03", "2026-10-03") == {7: (1, 1), 8: (1, 0)}
    assert len(db.fetch_logs("2026-10-03", "2026-10-03")) == 3
    assert db.export_df("2026-10-04", "2026-10-04").empty


# 9) pengelompokan waktu & tabel (core/binning): dasar 1 menit, interval terkecil 1 menit
from core import binning as B
assert B.FINE == 1 and B.N_FINE == 1440
assert [B.res_for_span(x) for x in (24, 17.7, 9.7, 4, 2, 0.7, 0.2)] == [60, 30, 15, 10, 5, 2, 1]
assert [B.res_label(r) for r in (60, 30, 1)] == ["1 Jam", "30 Menit", "1 Menit"]
assert B.daterange("2026-11-16", "2026-11-18") == ["2026-11-16", "2026-11-17", "2026-11-18"]
assert B.daterange("2026-11-18", "2026-11-16")[0] == "2026-11-16"
assert B.fmt_label("2026-11-16", 1380, 1440) == "16/11/2026 23:00-00:00"
rows = [("2026-11-16", 60, 3, 1), ("2026-11-16", 61, 2, 0), ("2026-11-17", 60, 5, 5)]   # bin = menit ke-n
pd_ = B.fine_arrays(rows)
tin, tout = B.aggregate_days(pd_)
assert tin[60] == 8 and tout[60] == 6 and sum(tin) == 10
assert B.coarsen(tin, 60)[1] == 10 and len(B.coarsen(tin, 60)) == 24    # menit 60,61 -> jam 01
assert len(B.coarsen(tin, 30)) == 48 and len(B.coarsen(tin, 5)) == 288 and len(B.coarsen(tin, 1)) == 1440
tbl = B.build_table(pd_, ["2026-11-16", "2026-11-17"], 60)
assert len(tbl) == 48 and tbl[1] == ("16/11/2026 01:00-02:00", 6) and tbl[25] == ("17/11/2026 01:00-02:00", 10)

# 10) database: bin 1 menit (bawaan) & 5 menit, filter kelompok, tipe video, migrasi database lama
import sqlite3
with tempfile.TemporaryDirectory() as d:
    old = os.path.join(d, "old.db")
    c = sqlite3.connect(old)
    c.executescript("""CREATE TABLE sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, start_time TEXT, end_time TEXT, model_name TEXT, source TEXT, gate TEXT);
    CREATE TABLE traffic_log(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, timestamp TEXT, vehicle_class TEXT, group_name TEXT, direction TEXT, gate TEXT, track_id INTEGER);
    INSERT INTO sessions(model_name, source, gate) VALUES('m.pt','vid.mp4','G');
    INSERT INTO traffic_log(session_id,timestamp,vehicle_class,group_name,direction,gate,track_id) VALUES(1,'2026-11-17 21:07:43','Sepeda Motor','Kendaraan Bermotor','masuk','G',5);""")
    c.commit(); c.close()
    db = Database(old)                      # harus bermigrasi tanpa error
    sid = db.start_session("m.pt", "Webcam: 0", "G", "Webcam")
    db.log_event(sid, "2026-11-17 21:09:00", "Pejalan Kaki", "Pejalan Kaki", "masuk", "G", 6)
    db.log_event(sid, "2026-11-17 21:09:30", "Bus", "Kendaraan Bermotor", "keluar", "G", 7)
    assert db.last_date() == "2026-11-17"
    assert db.counts_by_bin("2026-11-17", "2026-11-17") == [("2026-11-17", 1267, 1, 0), ("2026-11-17", 1269, 1, 1)]
    assert db.counts_by_bin("2026-11-17", "2026-11-17", 5) == [("2026-11-17", 253, 2, 1)]   # 21:05-21:10
    ex = db.counts_by_bin("2026-11-17", "2026-11-17", 5, ("Pejalan Kaki",))
    assert ex == [("2026-11-17", 253, 1, 1)], ex
    assert [r[0] for r in db.counts_by_class("2026-11-17", "2026-11-17", ("Pejalan Kaki",))] == ["Bus", "Sepeda Motor"]
    logs = db.fetch_logs("2026-11-17", "2026-11-17")
    assert len(logs) == 3 and len(logs[0]) == 7
    tipe = {r[1]: r[5] for r in logs}
    assert tipe["Sepeda Motor"] == "File Video" and tipe["Bus"] == "Webcam", tipe   # data lama & baru


# 11) deret kontinu lintas hari (grafik mengikuti rentang tanggal)
dates3 = ["2026-11-17", "2026-11-18", "2026-11-19"]
per = B.fine_arrays([("2026-11-17", 60, 3, 1), ("2026-11-19", 0, 7, 2)])   # 18/11 tanpa data
cin, cout = B.continuous(per, dates3)
assert len(cin) == 3 * 1440 and len(cout) == 3 * 1440
assert cin[60] == 3 and cin[2 * 1440] == 7 and sum(cin[1440:2 * 1440]) == 0
h1 = B.coarsen(cin, 60)                       # 72 bin per jam, tidak ada bin yang melintasi hari
assert len(h1) == 72 and h1[1] == 3 and h1[48] == 7 and sum(h1) == 10
h30 = B.coarsen(cin, 30); assert len(h30) == 144 and sum(h30) == 10
h5 = B.coarsen(cin, 5);  assert len(h5) == 864 and h5[576] == 7
h1m = B.coarsen(cin, 1); assert len(h1m) == 4320 and h1m[60] == 3 and h1m[2880] == 7
# hari ke-n dan jam dalam hari dari indeks bin (dipakai tooltip grafik)
res = 60; abs_min = 48 * res
assert (abs_min // 1440, abs_min % 1440) == (2, 0)
assert B.fmt_label(dates3[2], abs_min % 1440, abs_min % 1440 + res) == "19/11/2026 00:00-01:00"


# 12) tabel masuk/keluar/total: seluruh rentang & hanya jendela zoom yang terlihat
io = B.build_table_io(per, dates3, 60)
assert len(io) == 72 and io[1] == ("17/11/2026 01:00-02:00", 3, 1, 4) and io[48] == ("19/11/2026 00:00-01:00", 7, 2, 9)
assert [r[0] for r in B.build_table(per, dates3, 60)] == [r[0] for r in io]
w = B.build_table_io(per, dates3, 60, 1.0, 3.0)                 # jendela 01:00-03:00 hari pertama
assert [r[0] for r in w] == ["17/11/2026 01:00-02:00", "17/11/2026 02:00-03:00"] and w[0] == io[1]
w = B.build_table_io(per, dates3, 60, 23.5, 24.5)               # melintasi pergantian hari
assert [r[0] for r in w] == ["17/11/2026 23:00-00:00", "18/11/2026 00:00-01:00"]
w = B.build_table_io(per, dates3, 1, 1.0, 1.0 + 5 / 60)         # zoom maksimum: 5 menit, interval 1 menit
assert [r[0] for r in w] == ["17/11/2026 01:00-01:01", "17/11/2026 01:01-01:02", "17/11/2026 01:02-01:03",
                             "17/11/2026 01:03-01:04", "17/11/2026 01:04-01:05"] and w[0][1:] == (3, 1, 4)
assert B.build_table_io(per, dates3, 60, 5.0, 5.0) == []                                  # jendela kosong
assert len(B.build_table_io(per, dates3, 60, -3.0, 100.0)) == 72                          # di luar batas -> dipotong
assert B.build_table_io(per, dates3, 5, 48.0, 48.2)[0] == ("19/11/2026 00:00-00:05", 7, 2, 9)

with tempfile.TemporaryDirectory() as d:
    db = Database(os.path.join(d, "h.db"))
    s1 = db.start_session("m.pt", "File Video: a.mp4", "G", "File Video")
    s2 = db.start_session("m.pt", "Webcam: 0", "G", "Webcam")
    for i in range(5):
        db.log_event(s1, "2026-11-17 10:0%d:00" % i, "Bus", "Kendaraan Bermotor", "masuk", "G", i)
    for i in range(3):
        db.log_event(s2, "2026-11-18 11:0%d:00" % i, "Truck", "Kendaraan Bermotor", "keluar", "G", 50 + i)
    ls = db.list_sessions("2026-11-01", "2026-12-31")
    assert [(r[0], r[2], r[4]) for r in ls] == [(s2, "Webcam", 3), (s1, "File Video", 5)], ls
    assert db.count_session(s1) == 5 and db.count_range("2026-11-17", "2026-11-17") == 5
    assert db.delete_session(s1) == 5                    # data & catatan sesi hilang, sesi lain utuh
    assert db.count_session(s1) == 0 and db.count_session(s2) == 3
    assert [r[0] for r in db.list_sessions("2026-11-01", "2026-12-31")] == [s2]
    assert db.delete_range("2026-11-18", "2026-11-18") == 3 and db.count_range("2026-11-01", "2026-12-31") == 0


# 13) format waktu keterangan video & pemilihan model
from core import timefmt as T
from datetime import datetime as _dt
assert T.fmt_elapsed(12, 50) == "00:12 / 00:50" and T.fmt_elapsed(75) == "01:15"
assert T.fmt_elapsed(3725, 7200) == "1:02:05 / 2:00:00" and T.fmt_elapsed(-3, 0) == "00:00"
assert T.fmt_clock(_dt(2026, 11, 26, 14, 32, 8)) == "14:32:08"
assert T.fmt_clock(_dt(2026, 11, 26, 14, 32, 8), True) == "26/11/2026  14:32:08"

import core.config as C
from pathlib import Path as _P
with tempfile.TemporaryDirectory() as d:
    C.MODELS_DIR = _P(d) / "models"
    assert C.find_model() is None                          # folder belum ada
    C.MODELS_DIR.mkdir()
    assert C.find_model() is None                          # folder kosong
    (C.MODELS_DIR / "catatan.txt").write_text("x")
    assert C.find_model() is None                          # bukan file model
    a = C.MODELS_DIR / "apa_saja.pt"; a.write_bytes(b"1")
    assert C.find_model().name == "apa_saja.pt"            # nama bebas, tidak harus yolov8n
    b = C.MODELS_DIR / "versi_baru.onnx"; b.write_bytes(b"2")
    os.utime(a, (1000, 1000)); os.utime(b, (2000, 2000))
    assert C.find_model().name == "versi_baru.onnx"        # beberapa file -> yang terbaru
    os.utime(a, (3000, 3000))
    assert C.find_model().name == "apa_saja.pt"

print("SEMUA UJI LULUS")
