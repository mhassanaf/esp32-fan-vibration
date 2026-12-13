"""Grafik waktu dan spektrum Welch untuk satu rekaman."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import welch

from pengukuran import DATA_DIRECTORIES, ROOT, SAMPLE_RATE, TARGET, check, long_duration, read_csv


def choose():
    files = [path for directory in ("data", *DATA_DIRECTORIES.values())
             for path in sorted((ROOT / directory).glob("*/rekaman.csv"))]
    if not files:
        raise ValueError("Belum ada rekaman valid. Jalankan record_data.py dahulu.")
    for i, path in enumerate(files, 1):
        print(f"{i}. {path.parent.parent.name}/{path.parent.name}")
    while True:
        choice = input("Nomor rekaman: ").strip()
        if choice.isdecimal() and 1 <= int(choice) <= len(files):
            return files[int(choice) - 1]
        print("Pilih nomor yang tercantum.")


def analyze(path):
    if path.name.endswith(".parsial.csv"):
        raise ValueError("Sesi parsial. Periksa serial.log lalu ulangi perekaman.")
    target = TARGET
    meta_path = path.with_name("metadata.json")
    if meta_path.is_file():
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        seconds = metadata.get("durasi_detik") if isinstance(metadata, dict) else None
        if not long_duration(seconds) or metadata.get("sampling_target_hz") != SAMPLE_RATE:
            raise ValueError("Durasi atau laju sampling di metadata.json tidak sesuai.")
        target = seconds * SAMPLE_RATE
    t, raw, centered, fs, report = check(read_csv(path), target=target)
    f, power = welch(centered, fs=fs, window="hann", nperseg=512, noverlap=256,
                     detrend="constant", scaling="density", axis=0)
    dest = path.parent / ("analisis_" + path.stem)
    dest.mkdir(exist_ok=True)
    for name, x, y, xlabel, ylabel, title in [
        ("waktu", t, raw, "Waktu sejak sampel pertama (s)", "m/s²", "Percepatan"),
        ("welch_psd", f, power, "Frekuensi (Hz)", "(m/s²)²/Hz", "PSD Welch"),
    ]:
        fig, axes = plt.subplots(3, sharex=True, figsize=(10, 7), layout="constrained")
        fig.suptitle(f"{title} | {path.parent.name}")
        for i, (ax, axis, color) in enumerate(zip(axes, "XYZ", ["#175b91", "#ae5317", "#187052"])):
            ax.plot(x, y[:, i], color=color, linewidth=0.85)
            ax.set_ylabel(f"{axis} ({ylabel})")
            ax.grid(alpha=0.25)
        axes[-1].set_xlabel(xlabel)
        fig.savefig(dest / f"{name}.png", dpi=150)
        plt.close(fig)
    (dest / "ringkasan.txt").write_text(report + "\n", encoding="utf-8")
    print(report)
    print("Grafik dan ringkasan:", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="Lokasi CSV (opsional)")
    args = parser.parse_args()
    try:
        analyze(args.csv or choose())
    except (OSError, ValueError, OverflowError) as exc:
        raise SystemExit(f"Analisis gagal: {exc}") from exc

