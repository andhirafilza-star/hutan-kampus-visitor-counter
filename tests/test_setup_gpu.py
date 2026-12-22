"""Uji logika pemilihan GPU/CUDA (tanpa GPU & tanpa internet). Jalankan: python tests/test_setup_gpu.py"""
import os, stat, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import setup_gpu as G
from core.detector import select_class_ids

# ---- pemilihan kelas orang
assert select_class_ids({0: "person", 1: "car", 2: "truck"}, ["person"]) == [0]
assert select_class_ids({0: "Person", 5: "bus"}, ["person", "orang"]) == [0]          # tidak peka huruf besar/kecil
assert select_class_ids({0: "Pejalan Kaki"}, ["person", "pejalan kaki"]) == [0]
assert select_class_ids({0: "x"}, ["person"]) == [0]                                  # model 1 kelas -> dipakai
assert select_class_ids({0: "car", 1: "truck"}, ["person"]) == []                     # tidak ada orang

# ---- daftar kandidat CUDA menurut versi driver
assert G.candidates({"cuda": (12, 7)})[0] == "cu126"
assert G.candidates({"cuda": (12, 8)})[0] == "cu128"
assert G.candidates({"cuda": (13, 0)})[0] == "cu130"
assert G.candidates({"cuda": (11, 8)}) == ["cu118"]
assert G.candidates({"cuda": None})[0] == "cu128"

# ---- baca nvidia-smi palsu
tmp = tempfile.mkdtemp()
smi = os.path.join(tmp, "nvidia-smi")
open(smi, "w").write("""#!/bin/sh
if [ "$1" = "--query-gpu=name,driver_version" ]; then echo "NVIDIA GeForce RTX 3060, 566.36"; exit 0; fi
echo "| NVIDIA-SMI 566.36    Driver Version: 566.36    CUDA Version: 12.7 |"
""")
os.chmod(smi, os.stat(smi).st_mode | stat.S_IEXEC)
os.environ["PATH"] = tmp + os.pathsep + os.environ["PATH"]
gpu = G.read_gpu()
assert gpu == {"name": "NVIDIA GeForce RTX 3060", "driver": "566.36", "cuda": (12, 7)}, gpu


def scenario(gpu, states, pip_rc):
    """states: urutan hasil torch_state(); pip_rc: dict indeks->kode keluar. Mengembalikan (rc, panggilan)."""
    calls, st = [], list(states)
    G.read_gpu = lambda: gpu
    G.torch_state = lambda: st.pop(0) if len(st) > 1 else st[0]
    G.uninstall_torch = lambda: calls.append("uninstall")
    def fake_pip(*a):
        idx = a[a.index("--index-url") + 1].rsplit("/", 1)[-1] if "--index-url" in a else "pypi"
        calls.append(idx)
        return pip_rc.get(idx, 0)
    G.pip = fake_pip
    return G.pasang(), calls

CPU = {"version": "2.15.0+cpu", "cuda": False, "ok": False, "name": "", "error": ""}
OK = {"version": "2.15.0+cu126", "cuda": True, "ok": True, "name": "RTX 3060", "error": ""}
G126 = {"name": "RTX 3060", "driver": "566", "cuda": (12, 7)}

assert scenario(None, [CPU], {}) == (2, [])                                       # tanpa GPU: CPU, tanpa unduhan
assert scenario(G126, [OK], {}) == (0, [])                                        # sudah GPU: tidak diunduh ulang
rc, calls = scenario(G126, [CPU, OK], {})                                         # versi CPU -> ganti ke CUDA
assert rc == 0 and calls == ["uninstall", "cu126"], calls
rc, calls = scenario(G126, [CPU, OK], {"cu126": 1})                               # cu126 tidak ada -> cu124
assert rc == 0 and calls == ["uninstall", "cu126", "cu124"], calls
rc, calls = scenario(G126, [CPU, CPU, CPU, CPU, CPU, CPU, CPU], {})               # terpasang tapi GPU tak bisa dipakai
assert rc == 1 and calls[-1] == "pypi" and "cu126" in calls and "cu118" in calls, calls
print("UJI SETUP GPU LULUS")
