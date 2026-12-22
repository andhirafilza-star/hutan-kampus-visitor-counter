"""Konfigurasi & path aplikasi (kompatibel dengan PyInstaller)."""
import json
import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Folder tempat aplikasi berada (di samping .exe jika sudah dipaketkan)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _writable_dir() -> Path:
    base = app_dir()
    try:
        (base / "data").mkdir(exist_ok=True)
        test = base / "data" / ".w"
        test.write_text("1")
        test.unlink()
        return base
    except Exception:
        alt = Path(os.getenv("APPDATA", str(Path.home()))) / "HutanKampusVisitor"
        (alt / "data").mkdir(parents=True, exist_ok=True)
        return alt


USER_DIR = _writable_dir()
MODELS_DIR = app_dir() / "models"
DATA_DIR = USER_DIR / "data"
CONFIG_PATH = USER_DIR / "config.json"

# Parameter deteksi dikunci (tidak ada di UI). Ubah di sini bila perlu.
# 0.40 cocok untuk deteksi orang (pengunjung sering tertutup pohon). Bisa ditimpa lewat config.json:
# "conf" dan "imgsz". Naikkan conf bila banyak salah deteksi, turunkan bila banyak orang terlewat.
FIXED_CONF = 0.40
FIXED_IMGSZ = 640
DB_NAME = "visitors.db"

DEFAULT_CONFIG = {
    # Nama yang tampil di aplikasi (sidebar, tulisan kecil di header, judul jendela)
    "app_name": "Hutan Kampus",
    "app_subtitle": "Visitor Counter",
    "model_path": "",
    "theme": "dark",
    "source_mode": "file",      # file | webcam | cctv
    "file_path": "",
    "webcam_index": 0,
    "rtsp_url": "",
    "start_sec": 0,
    "duration_sec": 0,
    "frame_skip": 1,
    "gate": "Pintu Masuk Hutan",
    "kepadatan_batas": [40, 100],   # perkiraan di dalam: < 40 Lengang, < 100 Sedang, selebihnya Ramai
    "line": [0.1, 0.6, 0.9, 0.6],
    "invert": False,
    # Nama kelas model yang dihitung sebagai pengunjung (tidak peka huruf besar/kecil).
    # Model COCO (yolov8n/s/m.pt) memakai "person". Bila model punya satu kelas saja, kelas itu dipakai.
    "count_classes": ["person", "pejalan kaki", "pedestrian", "pengunjung", "orang"],
    "visitor_label": "Pengunjung",     # nama yang tampil di tabel, grafik, dan database
    "conf": FIXED_CONF,
    "imgsz": FIXED_IMGSZ,
    "groups": {"Pengunjung": ["Pengunjung"]},
    # kelompok yang TIDAK dihitung di tampilan ringkasan (kosong = semua dihitung)
    "non_vehicle_groups": [],
}


def load_config() -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    src = CONFIG_PATH if CONFIG_PATH.exists() else (app_dir() / "config.json")
    if src.exists():
        try:
            with open(src, encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def find_model():
    """File model (.pt / .onnx) di folder models/, atau None bila tidak ada.
    Nama file bebas. Bila ada lebih dari satu, dipakai yang paling baru diubah."""
    if not MODELS_DIR.exists():
        return None
    files = [p for p in MODELS_DIR.glob("*") if p.is_file() and p.suffix.lower() in (".pt", ".onnx")]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def build_group_map(groups: dict) -> dict:
    """{'Pengunjung': 'Pengunjung', ...}"""
    m = {}
    for g, classes in groups.items():
        for c in classes:
            m[c] = g
    return m
