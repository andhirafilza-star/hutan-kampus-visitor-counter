"""Thread pemroses video agar GUI tidak freeze.

Alur per frame: baca -> deteksi orang+tracking -> hitung penyeberangan garis -> gambar kotak -> kirim ke GUI.
Garis hitung & panah digambar oleh GUI (VideoCanvas) supaya bisa digeser pengguna.

Sumber CCTV: kolom alamat menerima SEMUA jenis link, otomatis dikenali:
  rtsp:// rtsps://            kamera IP / NVR / DVR (Hikvision, Dahua, TP-Link, dll.)
  http(s)://...m3u8           HLS (CCTV publik / dinas perhubungan / streaming server)
  http(s)://...mjpg / video   MJPEG (ESP32-CAM, IP Webcam / DroidCam di HP, kamera lama)
  http(s)://...snapshot.jpg   foto snapshot yang diambil berulang (kamera murah)
  http(s)://...flv / mp4 / ts stream video langsung
  rtmp:// udp:// rtp:// srt:// stream jaringan lain
  youtube.com / youtu.be      siaran langsung YouTube (butuh paket yt-dlp, dipasang otomatis)
  halaman web berisi player   dicoba lewat yt-dlp
  192.168.1.10:554/stream     tanpa awalan: otomatis rtsp:// (port 554) atau http://
  0 / 1 / 2                   nomor kamera USB
  C:\video\rekaman.mp4       file video di komputer
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from core.config import FIXED_CONF, FIXED_IMGSZ, build_group_map
from core.counter import LineCounter
from core.detector import Detector

PALETTE = [(255, 160, 40), (60, 200, 60), (60, 60, 230), (230, 200, 40),
           (200, 60, 200), (40, 200, 230), (150, 150, 150), (30, 120, 250)]


def bgr_to_qimage(frame, max_w=1280):
    h, w = frame.shape[:2]
    if w > max_w:
        frame = cv2.resize(frame, (max_w, int(h * max_w / w)))
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return QImage(rgb.data, rgb.shape[1], rgb.shape[0],
                  rgb.strides[0], QImage.Format_RGB888).copy()


def draw_boxes(frame, tracks):
    h, w = frame.shape[:2]
    th = max(2, w // 640)
    fs = max(0.5, w / 1600)
    for t in tracks:
        x1, y1, x2, y2 = map(int, t["xyxy"])
        name = t.get("cls_name", str(t["cls_id"]))
        color = PALETTE[t["cls_id"] % len(PALETTE)]
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, th)
        label = f"#{t['id']} {name} {t['conf']:.2f}"
        (tw, tht), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fs, 1)
        cv2.rectangle(frame, (x1, max(0, y1 - tht - 6)), (x1 + tw + 4, y1), color, -1)
        cv2.putText(frame, label, (x1 + 2, max(tht, y1 - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), 1, cv2.LINE_AA)


# ======================================================================
#  Sumber CCTV serbaguna (RTSP / HLS / MJPEG / snapshot / YouTube / dll.)
# ======================================================================
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HutanKampusVisitor"
OPEN_TIMEOUT_MS = 10000
READ_TIMEOUT_MS = 10000
FFMPEG_SCHEMES = {"rtsp", "rtsps", "rtmp", "rtmps", "rtmpt", "rtmpe", "udp", "rtp",
                  "tcp", "srt", "mms", "mmsh", "mmst"}
PAGE_HOSTS = ("youtube.com", "youtu.be", "twitch.tv", "vimeo.com", "dailymotion.com",
              "facebook.com", "fb.watch")
_ENV_KEY = "OPENCV_FFMPEG_CAPTURE_OPTIONS"
_RTSP_TCP = "rtsp_transport;tcp"


def mask_url(u):
    """rtsp://user:pass@host -> rtsp://***@host (jangan tampilkan kata sandi)."""
    return re.sub(r"://[^@/\s]+@", "://***@", str(u))


def normalize_source(raw):
    """Bersihkan spasi, tanda kutip, dan baris tambahan hasil copy-paste."""
    s = str(raw).strip()
    s = s.splitlines()[0].strip() if s else s
    return s.strip('"').strip("'").strip()


def fix_credentials(url):
    """Sandi yang mengandung @ # spasi dll. otomatis di-encode (rtsp://admin:p@ss@host/..)."""
    p = urlsplit(url)
    if "@" not in p.netloc:
        return url
    userinfo, _, hostport = p.netloc.rpartition("@")
    if "%" in userinfo:                      # sudah ter-encode
        return url
    user, sep, pw = userinfo.partition(":")
    enc = quote(user, safe="") + (sep + quote(pw, safe="") if sep else "")
    return urlunsplit((p.scheme, enc + "@" + hostport, p.path, p.query, p.fragment))


def split_credentials(url):
    """-> (url tanpa user:pass, user, pass). user None bila tidak ada."""
    p = urlsplit(url)
    if "@" not in p.netloc:
        return url, None, None
    userinfo, _, hostport = p.netloc.rpartition("@")
    user, _, pw = userinfo.partition(":")
    clean = urlunsplit((p.scheme, hostport, p.path, p.query, p.fragment))
    return clean, unquote(user), unquote(pw)


def _is_private_host(host):
    import ipaddress
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return host.endswith(".local") or host == "localhost"


def _new_session(host=""):
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Cache-Control": "no-cache"})
    s.verify = False                         # kamera sering memakai sertifikat self-signed
    if _is_private_host(host):
        s.trust_env = False                  # kamera di LAN: jangan lewat proxy sistem
    return s


def http_open(url, user=None, pw=None):
    """GET streaming dengan auth otomatis (tanpa auth -> Basic -> Digest). -> (session, response)."""
    host = urlsplit(url).hostname or ""
    s = _new_session(host)
    r = s.get(url, stream=True, timeout=(6, 10))
    if r.status_code == 401 and user is not None:
        from requests.auth import HTTPBasicAuth, HTTPDigestAuth
        r.close()
        for auth_cls in (HTTPBasicAuth, HTTPDigestAuth):
            s.auth = auth_cls(user, pw or "")
            r = s.get(url, stream=True, timeout=(6, 10))
            if r.status_code != 401:
                break
            r.close()
        else:
            s.close()
            raise PermissionError("HTTP 401: username/password CCTV salah.")
    if r.status_code in (401, 403):
        r.close()
        s.close()
        raise PermissionError(f"HTTP {r.status_code}: butuh username/password (tulis di link: "
                              f"http://user:pass@alamat/...).")
    if r.status_code >= 400:
        r.close()
        s.close()
        raise ConnectionError(f"HTTP {r.status_code}: alamat/path stream salah.")
    return s, r


def classify_response(r, url):
    ct = (r.headers.get("Content-Type") or "").lower()
    path = urlsplit(url).path.lower()
    if "multipart" in ct or "mjpeg" in ct or "motion-jpeg" in ct:
        return "mjpeg"
    if "mpegurl" in ct or path.endswith(".m3u8"):
        return "hls"
    if ct.startswith("image/"):
        return "image"
    if "text/html" in ct:
        return "html"
    return "stream"


def _ensure_ytdlp():
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        pass
    if getattr(sys, "frozen", False):
        return None
    try:
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "yt-dlp"],
                       check=True, timeout=300, **kw)
        import importlib
        importlib.invalidate_caches()
        import yt_dlp
        return yt_dlp
    except Exception:
        return None


def resolve_page_stream(url):
    """Link YouTube / halaman web player -> alamat stream langsung lewat yt-dlp. -> (url, pesan_error)."""
    yt = _ensure_ytdlp()
    if yt is None:
        return None, ("Link ini berupa halaman web/YouTube dan butuh paket yt-dlp. "
                      "Pasang dengan: pip install yt-dlp (di venv aplikasi), lalu coba lagi.")
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True,
            "format": "best[height<=720]/best", "socket_timeout": 15}
    try:
        with yt.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get("entries"):
            entries = [e for e in info["entries"] if e]
            info = entries[0] if entries else None
        direct = info.get("url") if info else None
        if not direct and info:
            fm = [f for f in info.get("formats", [])
                  if f.get("url") and f.get("vcodec") not in (None, "none")]
            if fm:
                direct = fm[-1]["url"]
        if direct:
            return direct, ""
        return None, "yt-dlp tidak menemukan stream video di link ini."
    except Exception as e:
        return None, f"yt-dlp gagal membaca link: {str(e)[:200]}"


class SnapshotCapture:
    """Meniru cv2.VideoCapture untuk URL foto (snapshot.jpg) yang diambil berulang-ulang."""

    def __init__(self, session, url, min_interval=0.1):
        self.s, self.url, self.min_interval = session, url, min_interval
        self._last = 0.0
        self._opened = True

    def isOpened(self):
        return self._opened

    def read(self):
        wait = self.min_interval - (time.perf_counter() - self._last)
        if wait > 0:
            time.sleep(wait)
        for _ in range(3):
            if not self._opened:
                break
            try:
                r = self.s.get(self.url, timeout=(5, 10))
                if r.status_code == 200:
                    img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
                    if img is not None:
                        self._last = time.perf_counter()
                        return True, img
            except Exception:
                pass
            time.sleep(0.5)
        return False, None

    def get(self, prop):
        return 0.0

    def set(self, prop, value):
        return False

    def release(self):
        self._opened = False
        try:
            self.s.close()
        except Exception:
            pass


class HttpMjpegCapture:
    """Meniru cv2.VideoCapture untuk stream MJPEG lewat HTTP (mendukung Basic & Digest auth).
    Selalu mengambil frame TERBARU supaya tidak menumpuk delay."""

    def __init__(self, session, resp):
        self.s, self.r = session, resp
        self._it = resp.iter_content(chunk_size=4096)
        self._buf = bytearray()
        self._opened = True
        self._first = None

    def isOpened(self):
        return self._opened

    def _decode_latest(self):
        buf = self._buf
        last, pos, start = None, 0, -1
        while True:
            a = buf.find(b"\xff\xd8", pos)
            if a < 0:
                break
            if start < 0:
                start = a
            b = buf.find(b"\xff\xd9", a + 2)
            if b < 0:
                break
            last, pos = (a, b + 2), b + 2
        if last is None:
            if start > 0:
                del buf[:start]
            elif start < 0 and len(buf) > 2_000_000:
                buf.clear()
            return None
        a, b = last
        jpg = bytes(buf[a:b])
        del buf[:b]
        return cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)

    def read(self):
        if self._first is not None:
            img, self._first = self._first, None
            return True, img
        while self._opened:
            img = self._decode_latest()
            if img is not None:
                return True, img
            try:
                chunk = next(self._it)
            except Exception:
                return False, None
            self._buf.extend(chunk)
        return False, None

    def prime(self):
        ok, img = self.read()
        if ok:
            self._first = img
        return ok

    def get(self, prop):
        return 0.0

    def set(self, prop, value):
        return False

    def release(self):
        self._opened = False
        for obj in (self.r, self.s):
            try:
                obj.close()
            except Exception:
                pass


class VideoThread(QThread):
    frame_ready = Signal(QImage)
    stats = Signal(dict)        # {'fps', 'frame', 'counts', 'active'}
    crossing = Signal(dict)     # event penyeberangan garis
    classes_ready = Signal(list)
    status = Signal(str)
    error = Signal(str)

    def __init__(self, cfg, model_path, source, source_type,
                 start_sec=0, duration_sec=0):
        super().__init__()
        self.cfg = cfg
        self.model_path = model_path
        self.source = source
        self.source_type = source_type  # 'file' | 'webcam' | 'rtsp' (= semua jenis link CCTV)
        self.start_sec = max(0, int(start_sec))
        self.duration_sec = max(0, int(duration_sec))
        self._running = True
        self._paused = False
        self._err = ""
        self.kind = ""
        self._reset_flag = False
        self.line = tuple(cfg.get("line", [0.1, 0.6, 0.9, 0.6]))
        self.invert = bool(cfg.get("invert", False))

    # ---- kontrol dari GUI ----
    def stop(self):
        self._running = False

    @property
    def paused(self):
        return self._paused

    def pause(self):
        self._paused = True
        self.status.emit("Dijeda.")

    def resume(self):
        self._paused = False
        self.status.emit("Memproses video...")

    def reset_counts(self):
        self._reset_flag = True

    def set_line(self, x1, y1, x2, y2):
        self.line = (x1, y1, x2, y2)

    def set_invert(self, v):
        self.invert = bool(v)

    # ---- internal ----
    def _open(self):
        self._err = ""
        if self.source_type == "webcam":
            cap = self._open_webcam(int(self.source))
        elif self.source_type == "file":
            cap = cv2.VideoCapture(str(self.source))
        else:
            try:
                cap = self._open_cctv(normalize_source(self.source))
            except Exception as e:
                self._err = f"{type(e).__name__}: {e}"
                cap = None
        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            return None
        if self.source_type != "file":
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    @staticmethod
    def _open_webcam(idx):
        return cv2.VideoCapture(idx, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(idx)

    def _cv_open(self, url):
        """Buka lewat FFmpeg dengan batas waktu agar tidak menggantung bila alamat salah."""
        if urlsplit(url).scheme.lower() in ("rtsp", "rtsps"):
            os.environ[_ENV_KEY] = _RTSP_TCP
        elif os.environ.get(_ENV_KEY) == _RTSP_TCP:
            del os.environ[_ENV_KEY]
        try:
            params = [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, OPEN_TIMEOUT_MS,
                      cv2.CAP_PROP_READ_TIMEOUT_MSEC, READ_TIMEOUT_MS]
            cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG, params)
        except (TypeError, AttributeError, cv2.error):
            cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            return None
        return cap

    def _open_cctv(self, src):
        if not src:
            self._err = "Alamat CCTV kosong."
            return None
        if os.path.exists(src):                                  # file video di komputer
            self.kind = "File"
            return cv2.VideoCapture(src)
        if re.fullmatch(r"\d{1,2}", src):                        # nomor kamera USB
            self.kind = "Webcam"
            return self._open_webcam(int(src))
        if "://" not in src:                                     # 192.168.1.10:554/stream
            src = ("rtsp://" if re.search(r":554(/|$)", src) else "http://") + src
        parts = urlsplit(src)
        scheme = parts.scheme.lower()
        host = (parts.hostname or "").lower()

        if any(host == h or host.endswith("." + h) for h in PAGE_HOSTS):
            return self._open_page(src)

        if scheme in ("http", "https"):
            return self._open_http(src)

        self.kind = scheme.upper()
        self.status.emit(f"Menyambung ke CCTV ({self.kind})...")
        cap = self._cv_open(fix_credentials(src) if scheme in ("rtsp", "rtsps") else src)
        if cap is None:
            self._err = ("Gagal tersambung. Cek IP, port, username/password, path stream, "
                         "dan pastikan laptop satu jaringan dengan kamera.")
        return cap

    def _open_page(self, url):
        self.kind = "Halaman web / YouTube"
        self.status.emit("Mencari stream dari link (yt-dlp)...")
        direct, err = resolve_page_stream(url)
        if not direct:
            self._err = err
            return None
        cap = self._cv_open(direct)
        if cap is None:
            self._err = "Stream ditemukan tetapi gagal dibuka oleh OpenCV/FFmpeg."
        return cap

    def _open_http(self, url):
        self.status.emit("Menyambung ke CCTV (HTTP)...")
        clean, user, pw = split_credentials(url)
        try:
            session, resp = http_open(clean, user, pw)
        except (PermissionError, ConnectionError) as e:
            self._err = str(e)
            return None
        except Exception as e:
            # requests tak tersedia / jaringan bermasalah: coba langsung lewat FFmpeg
            self._err = f"{type(e).__name__}: {e}"
            self.kind = "HTTP"
            cap = self._cv_open(url)
            if cap is not None:
                self._err = ""
            return cap

        kind = classify_response(resp, clean)
        if kind == "image":
            resp.close()
            self.kind = "Snapshot JPEG"
            return SnapshotCapture(session, clean)
        if kind == "mjpeg":
            self.kind = "MJPEG"
            cap = HttpMjpegCapture(session, resp)
            if cap.prime():
                return cap
            cap.release()
            self._err = "Stream MJPEG tersambung tetapi tidak mengirim gambar."
            return None

        resp.close()
        session.close()
        if kind == "html":
            return self._open_page(clean)
        self.kind = "HLS (m3u8)" if kind == "hls" else "Stream HTTP"
        cap = self._cv_open(url)
        if cap is not None:
            return cap
        # cadangan: beberapa kamera mengirim MJPEG dengan Content-Type tidak standar
        try:
            session, resp = http_open(clean, user, pw)
            alt = HttpMjpegCapture(session, resp)
            if alt.prime():
                self.kind = "MJPEG"
                return alt
            alt.release()
        except Exception:
            pass
        self._err = "Link terbuka tetapi format video tidak dikenali / tidak bisa diputar."
        return None

    def run(self):
        try:
            self._run()
        except Exception as e:  # tampilkan error ke GUI, jangan crash
            self.error.emit(f"{type(e).__name__}: {e}")

    def _emit_stats(self, counter, fps, frame_i, active, pos_sec=0.0, total_sec=0.0):
        self.stats.emit({"fps": fps, "frame": frame_i,
                         "counts": {k: list(v) for k, v in counter.counts.items()},
                         "active": active, "pos_sec": pos_sec, "total_sec": total_sec})

    def _run(self):
        self.status.emit("Memuat model... (pertama kali bisa beberapa detik)")
        label = str(self.cfg.get("visitor_label", "Pengunjung"))
        det = Detector(self.model_path, {},
                       float(self.cfg.get("conf", FIXED_CONF)), int(self.cfg.get("imgsz", FIXED_IMGSZ)),
                       wanted=self.cfg.get("count_classes", ["person"]), label=label)
        det.load()
        names = det.names          # {id_kelas_orang: 'Pengunjung'}
        self.classes_ready.emit([names[k] for k in sorted(names)])
        self.status.emit(f"Model: {Path(self.model_path).name} | Perangkat: {det.device_label}")

        counter = LineCounter(names, build_group_map({label: [label]}))
        cap = self._open()
        if cap is None:
            detail = f"\n\n{self._err}" if self._err else ""
            self.error.emit(f"Tidak dapat membuka sumber video:\n{mask_url(self.source)}{detail}")
            return

        if self.kind and self.source_type == "rtsp":
            self.status.emit(f"CCTV tersambung ({self.kind}) | Perangkat: {det.device_label}")

        if self.source_type == "file" and self.start_sec > 0:
            cap.set(cv2.CAP_PROP_POS_MSEC, self.start_sec * 1000.0)
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 0
        is_file = self.source_type == "file"
        max_frames = int(self.duration_sec * src_fps) if (is_file and self.duration_sec > 0 and src_fps > 0) else 0
        target_dt = (1.0 / src_fps) if (is_file and src_fps > 1) else 0
        skip = max(1, int(self.cfg.get("frame_skip", 1)))
        fps, frame_i, last_tracks, last_stats = 0.0, 0, [], 0.0
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) if is_file else 0
        total_sec = (n_frames / src_fps) if (is_file and src_fps > 0 and n_frames > 0) else 0.0

        def cur_pos():
            """Posisi pemutaran file (detik dari awal video). 0 untuk webcam/CCTV."""
            if not is_file:
                return 0.0
            if src_fps > 0:
                return self.start_sec + frame_i / src_fps
            return (cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0

        while self._running:
            if self._paused:            # jeda: tahan pembacaan; stop() tetap bisa memutus loop
                self.msleep(60)
                continue
            t0 = time.perf_counter()
            ok, frame = cap.read()
            if not ok:
                if is_file:
                    self.status.emit("Video selesai.")
                    break
                self.status.emit("Koneksi terputus, mencoba menyambung ulang...")
                cap.release()
                cap = None
                while self._running and cap is None:
                    self.msleep(2000)
                    cap = self._open()
                    if cap is None and self._err:
                        self.status.emit(f"Koneksi terputus, mencoba lagi... ({self._err[:80]})")
                if cap is not None and self.kind:
                    self.status.emit(f"CCTV tersambung kembali ({self.kind}).")
                continue

            if max_frames and frame_i >= max_frames:
                self.status.emit("Durasi yang ditentukan selesai.")
                break

            if self._reset_flag:
                counter.reset()
                self._reset_flag = False

            h, w = frame.shape[:2]
            counter.set_line(*self.line)
            counter.invert = self.invert

            frame_i += 1
            if (frame_i - 1) % skip == 0:
                last_tracks = det.track(frame)
                for ev in counter.update(last_tracks, w, h):
                    self.crossing.emit(ev)

            draw_boxes(frame, last_tracks)
            self.frame_ready.emit(bgr_to_qimage(frame))

            elapsed = time.perf_counter() - t0
            inst = 1.0 / elapsed if elapsed > 0 else 0.0
            fps = inst if fps == 0 else fps * 0.9 + inst * 0.1

            now = time.perf_counter()
            if now - last_stats > 0.3:
                last_stats = now
                self._emit_stats(counter, fps, frame_i, len(last_tracks), cur_pos(), total_sec)

            if target_dt and elapsed < target_dt:  # file: putar sesuai kecepatan asli
                self.msleep(int((target_dt - elapsed) * 1000))

        self._emit_stats(counter, fps, frame_i, len(last_tracks), cur_pos(), total_sec)
        if cap is not None:
            cap.release()
