"""Pengelompokan waktu untuk grafik/tabel pengunjung per jam (tanpa dependensi Qt).

Data dasar dihitung per 1 menit (1440 bin per hari); resolusi lebih kasar
(2/5/10/15/30/60 menit) diturunkan dengan menjumlahkan bin 1 menit.
"""
import math
from datetime import datetime, timedelta

FINE = 1
N_FINE = 1440 // FINE  # 1440
RESOLUTIONS = (60, 30, 15, 10, 5, 2, 1)   # menit; 1 menit = interval terkecil


def res_for_span(span_hours: float) -> int:
    """Resolusi (menit) sesuai lebar rentang yang sedang dilihat (zoom)."""
    if span_hours >= 18:
        return 60
    if span_hours >= 10:
        return 30
    if span_hours >= 5:
        return 15
    if span_hours >= 2.5:
        return 10
    if span_hours >= 1:
        return 5
    if span_hours >= 0.5:
        return 2
    return 1


def res_label(res: int) -> str:
    """60 -> '1 Jam'; selain itu '30 Menit', '1 Menit', dst."""
    return "1 Jam" if res == 60 else f"{res} Menit"


def daterange(a: str, b: str):
    da = datetime.strptime(a, "%Y-%m-%d").date()
    dz = datetime.strptime(b, "%Y-%m-%d").date()
    if da > dz:
        da, dz = dz, da
    out, d = [], da
    while d <= dz:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def fine_arrays(rows):
    """rows: (tanggal, bin5, masuk, keluar) -> {tanggal: ([masuk]*288, [keluar]*288)}"""
    out = {}
    for d, b, m, k in rows:
        if d not in out:
            out[d] = ([0] * N_FINE, [0] * N_FINE)
        if 0 <= b < N_FINE:
            out[d][0][b] += m or 0
            out[d][1][b] += k or 0
    return out


def aggregate_days(per_date):
    """Jumlahkan semua tanggal -> pola per jam-dalam-sehari (untuk grafik)."""
    tin, tout = [0] * N_FINE, [0] * N_FINE
    for ins, outs in per_date.values():
        for i in range(N_FINE):
            tin[i] += ins[i]
            tout[i] += outs[i]
    return tin, tout


def coarsen(arr, res):
    f = max(1, res // FINE)
    return [sum(arr[i:i + f]) for i in range(0, len(arr), f)]


def hhmm(minutes: int) -> str:
    minutes %= 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


_hhmm = hhmm


def fmt_label(date_str: str, start_min: int, end_min: int) -> str:
    y, mo, d = date_str.split("-")
    return f"{d}/{mo}/{y} {_hhmm(start_min)}-{_hhmm(end_min)}"


def build_table(per_date, dates, res):
    """[(label 'dd/mm/yyyy HH:MM-HH:MM', total_pengunjung)] untuk semua tanggal & bin."""
    zero = ([0] * N_FINE, [0] * N_FINE)
    rows = []
    for d in dates:
        ins, outs = per_date.get(d, zero)
        ci, co = coarsen(ins, res), coarsen(outs, res)
        for i, (m, k) in enumerate(zip(ci, co)):
            rows.append((fmt_label(d, i * res, (i + 1) * res), m + k))
    return rows


def build_table_io(per_date, dates, res, x0=None, x1=None):
    """[(label, masuk, keluar, total)] pada resolusi res menit.

    x0/x1 = jendela yang sedang terlihat di grafik (jam sejak tengah malam hari pertama). Bila diisi,
    hanya bin yang beririsan dengan jendela itu yang dimasukkan, sehingga tabel mengikuti zoom grafik.
    Tanpa x0/x1 = semua tanggal dan semua bin."""
    zero = ([0] * N_FINE, [0] * N_FINE)
    per_day = 1440 // res
    total_bins = len(dates) * per_day
    lo, hi = 0, total_bins
    if x0 is not None and x1 is not None:
        lo = max(0, int(math.floor(x0 * 60.0 / res + 1e-9)))
        hi = min(total_bins, int(math.ceil(x1 * 60.0 / res - 1e-9)))
    rows = []
    if hi <= lo:
        return rows
    for day in range(lo // per_day, (hi - 1) // per_day + 1):
        d = dates[day]
        ins, outs = per_date.get(d, zero)
        ci, co = coarsen(ins, res), coarsen(outs, res)
        for i in range(per_day):
            g = day * per_day + i
            if g < lo or g >= hi:
                continue
            m, k = ci[i], co[i]
            rows.append((fmt_label(d, i * res, (i + 1) * res), m, k, m + k))
    return rows


def continuous(per_date, dates):
    """Sambung semua tanggal berurutan menjadi satu deret panjang (1440 bin 1-menit per hari),
    untuk grafik yang mengalir dari hari ke hari. Tanggal tanpa data diisi 0."""
    zero = ([0] * N_FINE, [0] * N_FINE)
    ins, outs = [], []
    for d in dates:
        i, o = per_date.get(d, zero)
        ins.extend(i)
        outs.extend(o)
    return ins, outs
