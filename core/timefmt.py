"""Format teks waktu untuk keterangan di atas video."""
from datetime import datetime


def fmt_elapsed(sec, total=0):
    """Durasi pemutaran: '00:12' atau '00:12 / 00:50'; memakai J:MM:SS bila total >= 1 jam."""
    sec = max(0, int(sec))
    total = max(0, int(total))
    use_h = max(sec, total) >= 3600

    def one(x):
        h, rem = divmod(x, 3600)
        m, s = divmod(rem, 60)
        return f"{h}:{m:02d}:{s:02d}" if use_h else f"{m:02d}:{s:02d}"
    return f"{one(sec)} / {one(total)}" if total > 0 else one(sec)


def fmt_clock(dt=None, with_date=False):
    """'14:32:08' (webcam) atau '26/11/2026  14:32:08' (CCTV: tanggal, bulan, tahun, jam)."""
    dt = dt or datetime.now()
    return dt.strftime("%d/%m/%Y  %H:%M:%S") if with_date else dt.strftime("%H:%M:%S")
