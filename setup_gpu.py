"""Deteksi GPU NVIDIA dan pasang PyTorch yang sesuai, supaya semua proses langsung memakai GPU.

Dipanggil otomatis oleh setup_pertama_kali.bat (sebelum library lain dipasang).
Bisa juga dijalankan sendiri:
    python setup_gpu.py          pasang / perbaiki PyTorch (aman dijalankan berulang kali)
    python setup_gpu.py --cek    hanya periksa status, tanpa memasang apa pun

Cara kerja:
  1. Cari GPU NVIDIA lewat nvidia-smi dan baca versi CUDA maksimum yang didukung driver.
  2. Bila PyTorch sudah bisa memakai GPU -> selesai (tidak mengunduh ulang).
  3. Bila belum (mis. terpasang versi CPU) -> copot, lalu coba pasang build CUDA dari yang terbaru
     yang masih didukung driver; tiap percobaan DIUJI dengan operasi nyata di GPU. Bila gagal, lanjut
     ke versi CUDA di bawahnya.
  4. Tidak ada GPU NVIDIA -> pasang PyTorch CPU (aplikasi tetap jalan, hanya lebih lambat).

Kode keluar: 0 = GPU siap | 2 = berjalan di CPU (tidak ada GPU NVIDIA) | 1 = gagal.
"""
import json
import os
import re
import shutil
import subprocess
import sys

BASE_URL = "https://download.pytorch.org/whl/"
# (CUDA mayor, minor, nama indeks) dari yang terbaru ke yang lama.
CUDA_BUILDS = [
    (13, 2, "cu132"), (13, 0, "cu130"), (12, 9, "cu129"), (12, 8, "cu128"),
    (12, 6, "cu126"), (12, 4, "cu124"), (12, 1, "cu121"), (11, 8, "cu118"),
]

CHECK_CODE = r"""
import json
out = {"version": None, "cuda": False, "ok": False, "name": "", "error": ""}
try:
    import torch
    out["version"] = torch.__version__
    out["cuda"] = bool(torch.cuda.is_available())
    if out["cuda"]:
        out["name"] = torch.cuda.get_device_name(0)
        x = (torch.ones(256, 256, device="cuda") @ torch.ones(256, 256, device="cuda")).sum()
        torch.cuda.synchronize()
        out["ok"] = bool(x.item() > 0)
except Exception as e:
    out["error"] = f"{type(e).__name__}: {e}"
print("@@" + json.dumps(out))
"""


def say(msg=""):
    print(msg, flush=True)


def find_nvidia_smi():
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    for base in (os.environ.get("SystemRoot", r"C:\Windows"),
                 os.environ.get("ProgramFiles", r"C:\Program Files")):
        for rel in (r"System32\nvidia-smi.exe", r"NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
            cand = os.path.join(base, rel)
            if os.path.isfile(cand):
                return cand
    return None


def read_gpu():
    """Info GPU NVIDIA: {'name', 'driver', 'cuda': (mayor, minor) atau None} atau None bila tidak ada."""
    smi = find_nvidia_smi()
    if not smi:
        return None
    try:
        q = subprocess.run([smi, "--query-gpu=name,driver_version", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=30)
        if q.returncode != 0 or not q.stdout.strip():
            return None
        name, _, driver = q.stdout.strip().splitlines()[0].partition(",")
        full = subprocess.run([smi], capture_output=True, text=True, timeout=30).stdout
        m = re.search(r"CUDA Version:\s*(\d+)\.(\d+)", full)
        cuda = (int(m.group(1)), int(m.group(2))) if m else None
        return {"name": name.strip(), "driver": driver.strip(), "cuda": cuda}
    except Exception:
        return None


def torch_state():
    """Periksa PyTorch di proses terpisah (agar bersih). None bila gagal dijalankan."""
    try:
        r = subprocess.run([sys.executable, "-c", CHECK_CODE], capture_output=True, text=True, timeout=300)
        for line in reversed(r.stdout.splitlines()):
            if line.startswith("@@"):
                return json.loads(line[2:])
    except Exception:
        pass
    return None


def pip(*args):
    return subprocess.call([sys.executable, "-m", "pip", *args])


def uninstall_torch():
    pip("uninstall", "-y", "torch", "torchvision", "torchaudio")


def candidates(gpu):
    """Daftar indeks CUDA yang dicoba, dari yang terbaru yang didukung driver."""
    cuda = gpu.get("cuda")
    if not cuda:
        return [c[2] for c in CUDA_BUILDS if c[:2] <= (12, 8)]
    return [c[2] for c in CUDA_BUILDS if c[:2] <= cuda]


def describe(st):
    if not st or not st.get("version"):
        return "PyTorch belum terpasang"
    if st.get("ok"):
        return f"PyTorch {st['version']} - GPU siap: {st['name']}"
    if st.get("cuda"):
        return f"PyTorch {st['version']} - GPU terdeteksi tetapi gagal dipakai ({st.get('error') or 'kernel tidak cocok'})"
    return f"PyTorch {st['version']} - hanya CPU"


def cek_saja():
    gpu = read_gpu()
    say("=== Status GPU ===")
    if gpu:
        cu = f"{gpu['cuda'][0]}.{gpu['cuda'][1]}" if gpu["cuda"] else "?"
        say(f"GPU NVIDIA : {gpu['name']} (driver {gpu['driver']}, CUDA maks {cu})")
    else:
        say("GPU NVIDIA : tidak terdeteksi (nvidia-smi tidak ada / driver belum terpasang)")
    st = torch_state()
    say("PyTorch    : " + describe(st))
    if st and st.get("ok"):
        say("\nHASIL: SIAP. Aplikasi akan memakai GPU.")
        return 0
    if gpu:
        say("\nHASIL: GPU ada tetapi PyTorch belum memakainya. Jalankan setup_pertama_kali.bat lagi.")
        return 1
    say("\nHASIL: berjalan di CPU. Pasang driver NVIDIA bila laptop/PC punya GPU NVIDIA.")
    return 2


def pasang():
    say(f"Python {sys.version.split()[0]} di {sys.executable}")
    if not (3, 10) <= sys.version_info[:2] <= (3, 14):
        say("PERINGATAN: PyTorch resmi mendukung Python 3.10-3.14. Disarankan Python 3.11 atau 3.12.")

    gpu = read_gpu()
    st = torch_state()

    # ---- tidak ada GPU NVIDIA -> CPU
    if not gpu:
        say("GPU NVIDIA tidak terdeteksi -> aplikasi akan berjalan di CPU (lebih lambat).")
        say("Bila laptop/PC kamu punya GPU NVIDIA, pasang driver terbaru dari nvidia.com/drivers "
            "lalu jalankan setup_pertama_kali.bat lagi.")
        if not st or not st.get("version"):
            say("Memasang PyTorch (CPU)...")
            if pip("install", "torch", "torchvision") != 0:
                say("GAGAL memasang PyTorch.")
                return 1
        return 2

    cu = f"{gpu['cuda'][0]}.{gpu['cuda'][1]}" if gpu["cuda"] else "tidak diketahui"
    say(f"GPU NVIDIA terdeteksi: {gpu['name']} (driver {gpu['driver']}, CUDA maksimum driver: {cu})")

    # ---- sudah beres
    if st and st.get("ok"):
        say("PyTorch sudah memakai GPU: " + describe(st))
        say("Tidak perlu mengunduh ulang.")
        return 0

    say("Status sekarang: " + describe(st))
    if st and st.get("version"):
        say("Mencopot PyTorch lama (versi CPU / tidak cocok)...")
        uninstall_torch()

    tried = []
    for idx in candidates(gpu):
        say(f"\n--- Mencoba PyTorch CUDA '{idx}' (unduhan besar, mohon tunggu) ---")
        rc = pip("install", "torch", "torchvision", "--index-url", BASE_URL + idx)
        if rc != 0:
            say(f"Pemasangan {idx} gagal / tidak tersedia, mencoba versi CUDA di bawahnya...")
            tried.append(idx)
            continue
        st = torch_state()
        say("Uji GPU: " + describe(st))
        if st and st.get("ok"):
            say(f"\nBERHASIL: PyTorch memakai GPU ({idx}).")
            return 0
        say("Uji GPU gagal, mencoba versi CUDA di bawahnya...")
        tried.append(idx)
        uninstall_torch()

    say("\nGAGAL: tidak ada build CUDA yang bisa dipakai (dicoba: " + ", ".join(tried) + ").")
    say("Kemungkinan penyebab: driver NVIDIA terlalu lama (perbarui di nvidia.com/drivers), "
        "versi Python belum didukung (pakai Python 3.11/3.12), atau koneksi internet terputus.")
    say("Memasang PyTorch CPU agar aplikasi tetap bisa dipakai...")
    pip("install", "torch", "torchvision")
    return 1


if __name__ == "__main__":
    sys.exit(cek_saja() if "--cek" in sys.argv else pasang())
