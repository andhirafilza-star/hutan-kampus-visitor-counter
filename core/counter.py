"""Penghitung pengunjung dengan garis virtual (masuk / keluar).

Tanpa dependensi eksternal agar mudah diuji.
Titik acuan pengunjung = tengah-bawah bounding box (posisi kaki).
Arah 'masuk' = bergerak searah normal garis (lihat panah di video);
tombol 'Balik Arah' menukar masuk <-> keluar.
"""
from collections import Counter, deque
from datetime import datetime
import math


class LineCounter:
    def __init__(self, class_names: dict, group_map: dict, vote_len=15, dead_zone_px=4):
        self.names = dict(class_names)
        self.group_map = group_map
        self.vote_len = vote_len
        self.dead_zone = dead_zone_px
        self.counts = {n: [0, 0] for n in self.names.values()}  # [masuk, keluar]
        self.line = (0.1, 0.6, 0.9, 0.6)  # x1,y1,x2,y2 ter-normalisasi 0..1
        self.invert = False
        self._last_side, self._votes, self._seen, self._counted = {}, {}, {}, set()
        self._frame = 0

    def set_line(self, x1, y1, x2, y2):
        self.line = (x1, y1, x2, y2)

    def reset(self):
        for k in self.counts:
            self.counts[k] = [0, 0]
        self._last_side.clear()
        self._votes.clear()
        self._seen.clear()
        self._counted.clear()

    def update(self, tracks, w, h):
        """tracks: list dict {id, xyxy, cls_id, conf}. Menambah 'cls_name' ke tiap track.
        Mengembalikan list event penyeberangan."""
        self._frame += 1
        x1, y1 = self.line[0] * w, self.line[1] * h
        x2, y2 = self.line[2] * w, self.line[3] * h
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        events = []

        for t in tracks:
            tid = t["id"]
            votes = self._votes.setdefault(tid, deque(maxlen=self.vote_len))
            votes.append(t["cls_id"])
            cls_id = Counter(votes).most_common(1)[0][0]  # voting -> kelas stabil
            t["cls_id"] = cls_id
            t["cls_name"] = self.names.get(cls_id, str(cls_id))

            bx1, by1, bx2, by2 = t["xyxy"]
            px, py = (bx1 + bx2) / 2.0, by2
            dist = (dx * (py - y1) - dy * (px - x1)) / length  # jarak bertanda ke garis
            proj = ((px - x1) * dx + (py - y1) * dy) / (length * length)
            self._seen[tid] = self._frame

            if abs(dist) < self.dead_zone:
                continue  # zona mati: cegah jitter di sekitar garis
            side = 1 if dist > 0 else -1
            prev = self._last_side.get(tid)
            if (prev is not None and prev != side and -0.05 <= proj <= 1.05
                    and tid not in self._counted):
                along_normal = side > 0
                masuk = along_normal != self.invert
                name = t["cls_name"]
                if name in self.counts:
                    self.counts[name][0 if masuk else 1] += 1
                self._counted.add(tid)
                events.append({
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "cls": name,
                    "group": self.group_map.get(name, "Lainnya"),
                    "direction": "masuk" if masuk else "keluar",
                    "track_id": tid,
                })
            self._last_side[tid] = side

        if self._frame % 200 == 0:  # bersihkan track lama
            old = [i for i, f in self._seen.items() if self._frame - f > 300]
            for i in old:
                for d in (self._last_side, self._votes, self._seen):
                    d.pop(i, None)
                self._counted.discard(i)
        return events
