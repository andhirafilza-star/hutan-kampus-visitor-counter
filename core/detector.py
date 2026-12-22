"""Pembungkus model YOLO (Ultralytics) + tracking ByteTrack untuk menghitung pengunjung (orang).

Model dibaca dari file (.pt / .onnx) sehingga mudah diganti tanpa mengubah kode.
Hanya kelas orang ("person") yang dideteksi dan dilacak; kelas lain (mobil, truk, dst.) diabaikan
langsung di model sehingga lebih cepat dan tidak ikut terhitung.
"""
import shutil
from pathlib import Path


def has_nvidia() -> bool:
    """True bila driver NVIDIA terpasang (perintah nvidia-smi ada)."""
    return shutil.which("nvidia-smi") is not None


def pick_device(pref: str, model_path: str):
    """Kembalikan (device_untuk_ultralytics, label_tampilan). GPU dipakai otomatis bila tersedia."""
    if str(model_path).lower().endswith(".onnx"):
        return "cpu", "CPU (ONNX) - pakai file .pt agar memakai GPU"
    if pref != "cpu":
        try:
            import torch
            if torch.cuda.is_available():
                return 0, f"GPU: {torch.cuda.get_device_name(0)}"
        except Exception:
            pass
        if has_nvidia():
            return "cpu", ("CPU (GPU NVIDIA terdeteksi, tetapi PyTorch belum versi GPU: "
                           "jalankan ulang setup_pertama_kali.bat)")
    return "cpu", "CPU"


def select_class_ids(names: dict, wanted) -> list:
    """ID kelas model yang dihitung sebagai pengunjung.

    Cocokkan nama kelas dengan daftar `wanted` (tanpa peduli huruf besar/kecil).
    Bila tidak ada yang cocok tetapi model hanya punya SATU kelas, kelas itu dipakai.
    """
    want = {str(w).strip().lower() for w in (wanted or [])}
    ids = [i for i, n in names.items() if str(n).strip().lower() in want]
    if not ids and len(names) == 1:
        ids = list(names)
    return sorted(int(i) for i in ids)


class Detector:
    def __init__(self, model_path, class_conf=None, base_conf=0.40,
                 imgsz=640, device_pref="auto", wanted=("person",), label="Pengunjung"):
        self.model_path = str(model_path)
        self.class_conf = dict(class_conf or {})
        self.base_conf = base_conf
        self.imgsz = imgsz
        self.device_pref = device_pref
        self.wanted = list(wanted or [])
        self.label = label
        self.model = None
        self.raw_names = {}      # nama kelas asli dari model
        self.names = {}          # {id: label} hanya untuk kelas yang dihitung
        self.class_ids = []
        self.device = "cpu"
        self.device_label = "CPU"

    def load(self):
        from ultralytics import YOLO  # import lambat -> dilakukan di thread worker
        if not Path(self.model_path).exists():
            raise FileNotFoundError(f"Model tidak ditemukan: {self.model_path}")
        self.device, self.device_label = pick_device(self.device_pref, self.model_path)
        self.model = YOLO(self.model_path)
        self.raw_names = dict(self.model.names)
        self.class_ids = select_class_ids(self.raw_names, self.wanted)
        if not self.class_ids:
            daftar = ", ".join(str(n) for n in self.raw_names.values())
            raise ValueError(
                "Model ini tidak punya kelas orang (person).\n"
                f"Kelas yang ada: {daftar}\n\n"
                "Pakai model yang punya kelas 'person' (mis. yolov8s.pt), atau tambahkan nama kelas "
                "orang di config.json pada 'count_classes'.")
        self.names = {i: self.label for i in self.class_ids}

    @property
    def min_conf(self):
        """Confidence terendah yang diberikan ke model; filter per kelas dilakukan setelahnya."""
        return min([self.base_conf] + list(self.class_conf.values()))

    def track(self, frame):
        """Deteksi + tracking satu frame. Mengembalikan list dict track."""
        res = self.model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=self.class_ids,
            conf=self.min_conf,
            imgsz=self.imgsz,
            device=self.device,
            half=(self.device != "cpu"),
            verbose=False,
        )[0]
        boxes = res.boxes
        out = []
        if boxes is None or boxes.id is None:
            return out
        xyxy = boxes.xyxy.cpu().numpy()
        cls = boxes.cls.cpu().numpy().astype(int)
        conf = boxes.conf.cpu().numpy()
        ids = boxes.id.cpu().numpy().astype(int)
        for b, c, s, i in zip(xyxy, cls, conf, ids):
            name = self.names.get(int(c), str(c))
            if s < self.class_conf.get(name, self.base_conf):
                continue
            out.append({"id": int(i), "xyxy": [float(v) for v in b],
                        "cls_id": int(c), "conf": float(s)})
        return out
