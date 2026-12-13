"""Format data dan pemeriksaan mutu bersama untuk satu sesi kipas."""
import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
HEADER = "sample_id,timestamp_us,ax,ay,az"
SAMPLE_RATE = 200
SHORT_SECONDS = 15
MIN_LONG_SECONDS = 180
MAX_LONG_SECONDS = 300
TARGET = SHORT_SECONDS * SAMPLE_RATE
DATA_DIRECTORIES = {"pilot": "data_pilot_lanjutan", "utama": "data_utama"}


def long_duration(seconds):
    return type(seconds) is int and MIN_LONG_SECONDS <= seconds <= MAX_LONG_SECONDS


def parse_row(fields):
    if len(fields) != 5:
        raise ValueError("Diperlukan lima kolom.")
    idx, timestamp = map(int, fields[:2])
    axes = tuple(map(float, fields[2:]))
    if idx < 0 or timestamp < 0 or not all(np.isfinite(axes)):
        raise ValueError("ID, timestamp, atau percepatan tidak valid.")
    return (idx, timestamp, *axes)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, None) != HEADER.split(","):
            raise ValueError("Header CSV tidak sesuai dengan firmware.")
        rows = []
        for line, fields in enumerate(reader, 2):
            try:
                rows.append(parse_row(fields))
            except ValueError as exc:
                raise ValueError(f"Baris CSV {line}: {exc}") from exc
        return rows


def check(rows, target=TARGET):
    if len(rows) != target:
        raise ValueError(f"Jumlah sampel {len(rows)} dari target {target}.")
    if any(row[0] != i for i, row in enumerate(rows)):
        raise ValueError(f"ID harus berurutan dari 0 sampai {target - 1}.")
    t = np.array([r[1] for r in rows], dtype=np.int64)
    dt = np.diff(t)
    if np.any(dt <= 0):
        raise ValueError("Timestamp berulang atau mundur.")
    fs = (len(rows) - 1) * 1e6 / (t[-1] - t[0])
    if abs(fs - SAMPLE_RATE) > 2 or dt.min() < 2500 or dt.max() > 7500:
        raise ValueError(f"Sampling di luar toleransi: {fs:.3f} Hz, "
                         f"interval {dt.min()} sampai {dt.max()} us.")
    a = np.array([r[2:] for r in rows])
    centered = a - a.mean(axis=0)
    rms = np.sqrt(np.mean(centered ** 2, axis=0))
    report = (f"Sampel {len(rows)}, ID 0..{target - 1}, rentang waktu {(t[-1]-t[0])/1e6:.6f} s\n"
              f"Sampling {fs:.4f} Hz, interval min/median/maks "
              f"{dt.min()}/{np.median(dt):g}/{dt.max()} us\n"
              f"RMS getaran X/Y/Z: {rms[0]:.6f} / {rms[1]:.6f} / {rms[2]:.6f} m/s²\n"
              f"RMS total: {np.linalg.norm(rms):.6f} m/s²")
    return (t - t[0]) / 1e6, a, centered, fs, report

