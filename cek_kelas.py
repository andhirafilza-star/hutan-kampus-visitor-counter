"""Menampilkan nama kelas dari semua model di folder models/."""
from pathlib import Path
from ultralytics import YOLO

found = False
for p in sorted(Path("models").glob("*")):
    if p.suffix.lower() in (".pt", ".onnx"):
        found = True
        print(f"\n{p.name}\n  kelas: {YOLO(str(p)).names}")
if not found:
    print("Belum ada file model (.pt / .onnx) di folder models/")
