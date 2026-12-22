"""Ekspor model .pt ke ONNX (lebih cepat di CPU).
Pemakaian:  python export_onnx.py models/best.pt 640
"""
import sys
from ultralytics import YOLO

path = sys.argv[1]
imgsz = int(sys.argv[2]) if len(sys.argv) > 2 else 640
print("Hasil:", YOLO(path).export(format="onnx", imgsz=imgsz, simplify=True))
