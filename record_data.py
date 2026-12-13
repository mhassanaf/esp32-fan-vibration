"""Perekaman kontinu satu sesi ESP32 melalui USB serial."""
import argparse
from datetime import datetime
import json
import time

from pengukuran import (
    DATA_DIRECTORIES, HEADER, MAX_LONG_SECONDS, MIN_LONG_SECONDS, ROOT,
    SAMPLE_RATE, SHORT_SECONDS, check, long_duration, parse_row,
)

END = "# PEREKAMAN SELESAI"
READY = "# Ketik START untuk mengulang."
BAUD = 115200


def capture(port, csv_file, log, seconds=SHORT_SECONDS):
    phase = "menunggu header"
    rows = []
    errors = 0
    pending = b""
    confirmed = seconds == SHORT_SECONDS
    command = "START" if confirmed else f"START {seconds}"
    print(f"> {command}", file=log)
    port.write((command + "\n").encode("ascii"))
    port.flush()
    timeout = seconds + 45
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        block = port.read_until(b"\n", size=4096)
        pending += block
        if len(pending) > 4096:
            raise ValueError("Baris serial terlalu panjang.")
        if not pending.endswith(b"\n"):
            continue
        line = pending.decode("utf-8", errors="replace").strip()
        pending = b""
        print(line, file=log)
        if not line:
            continue
        if line == f"# DURASI PEREKAMAN: {seconds} detik" and phase == "menunggu header":
            confirmed = True
        elif line == HEADER and phase == "menunggu header":
            if not confirmed:
                raise ValueError("Firmware belum mengonfirmasi durasi yang diminta.")
            phase = "membaca sampel"
            print(HEADER, file=csv_file)
            print(f"Merekam data {seconds} detik...", flush=True)
        elif line == END and phase == "membaca sampel":
            phase = "menunggu penanda ulang"
        elif line == READY and phase == "menunggu penanda ulang":
            if errors:
                raise ValueError(f"Ada {errors} baris sampel yang rusak. Lihat log.")
            return check(rows, target=seconds * SAMPLE_RATE)[-1]
        elif line in (HEADER, END, READY):
            raise ValueError(f"Urutan pesan firmware keliru saat {phase}: {line}")
        elif "TIDAK TERDETEKSI" in line:
            raise ValueError(line)
        elif line == "Perintah tidak dikenali." or line.startswith("# PERINTAH DITOLAK"):
            raise ValueError(f"Firmware menolak {command}. Periksa sketch di README.")
        elif phase == "membaca sampel" and not line.startswith("#"):
            try:
                row = parse_row(line.split(","))
            except ValueError:
                errors += 1
                continue
            print(line, file=csv_file)
            rows.append(row)
            if seconds != SHORT_SECONDS and len(rows) % (30 * SAMPLE_RATE) == 0:
                print(f"{len(rows)} / {seconds * SAMPLE_RATE} sampel", flush=True)
        elif line.startswith("# Sisa pemanasan"):
            print(line, flush=True)
    if pending:
        print("Fragmen terakhir:", repr(pending), file=log)
    raise ValueError(f"Batas {timeout} detik tercapai saat {phase}. Sampel terbaca: {len(rows)}.")


def number(prompt, minimum, maximum=None):
    while True:
        try:
            n = int(input(prompt))
            if n >= minimum and (maximum is None or n <= maximum):
                return n
        except ValueError:
            pass
        print("Masukkan bilangan bulat dalam rentang yang diminta.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="Port ESP32, misalnya COM3")
    parser.add_argument("--durasi", type=int, default=SHORT_SECONDS, metavar="DETIK",
                        help="Durasi 15 atau 180–300 detik")
    parser.add_argument("--tahap", choices=DATA_DIRECTORIES, default="pilot")
    args = parser.parse_args()
    is_long = long_duration(args.durasi)
    if not is_long and (args.durasi != SHORT_SECONDS or args.tahap == "utama"):
        parser.error(f"Gunakan {SHORT_SECONDS} detik untuk pilot lama, atau "
                     f"{MIN_LONG_SECONDS}–{MAX_LONG_SECONDS} detik untuk pilot lanjutan/utama.")

    import serial
    from serial.tools import list_ports

    name = args.port
    if name is None:
        ports = list(list_ports.comports())
        for i, p in enumerate(ports, 1):
            print(f"{i}. {p.device}  {p.description}")
        if ports:
            name = ports[number("Nomor port ESP32: ", 1, len(ports)) - 1].device
        else:
            name = input("Port tidak terdaftar. Masukkan nama port (contoh COM4): ").strip()
    min_speed = 1 if args.tahap == "utama" else 0
    speed_prompt = "Speed kipas (1–3): " if min_speed else "Speed kipas (0=mati, 1–3=menyala): "
    speed = number(speed_prompt, min_speed, 3)
    session = number("Nomor sesi (mulai 1): ", 1)
    condition = "normal" if speed else "mati"
    severity = None
    notes = ""
    if is_long:
        if speed and number("Kondisi (1=normal, 2=anomali): ", 1, 2) == 2:
            condition = "anomali"
            severity = number("Tingkat anomali sesuai protokol (1–3): ", 1, 3)
        notes = input("Catatan kondisi, pemasangan sensor, dan perubahan (opsional): ").strip()
    input(f"Atur kipas ke speed {speed}, tutup Serial Monitor, lalu tekan Enter.")
    start = datetime.now().astimezone()
    stamp = start.strftime("%Y%m%d_%H%M%S_%f")
    suffix = f"_tingkat{severity}" if severity else ""
    prefix = f"{condition}{suffix}_" if is_long else ""
    directory = DATA_DIRECTORIES[args.tahap] if is_long else "data"
    folder = ROOT / directory / f"{prefix}speed{speed}_sesi{session:02d}_{stamp}"
    folder.mkdir(parents=True, exist_ok=False)
    if is_long:
        metadata = {
            "tahap": args.tahap, "sesi": session, "kondisi": condition,
            "tingkat_anomali": severity, "speed": speed, "mulai": start.isoformat(),
            "port": name, "baud": BAUD, "durasi_detik": args.durasi,
            "sampling_target_hz": SAMPLE_RATE, "catatan": notes,
        }
        (folder / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    partial = folder / "rekaman.parsial.csv"
    print("Folder hasil:", folder)
    with (folder / "serial.log").open("x", encoding="utf-8") as log:
        print(f"Port {name}, {BAUD} baud, speed {speed}, sesi {session}, mulai {stamp}", file=log)
        try:
            with serial.Serial(name, BAUD, timeout=0.4, write_timeout=3) as port:
                time.sleep(3)  # Membuka COM dapat me-reset ESP32.
                port.reset_input_buffer()
                with partial.open("x", encoding="utf-8", newline="") as csv_file:
                    report = capture(port, csv_file, log, args.durasi)
            partial.rename(folder / "rekaman.csv")
        except (OSError, ValueError, OverflowError, KeyboardInterrupt) as exc:
            msg = f"GAGAL: {exc or 'dibatalkan'}. Periksa serial.log dan ulangi sesi."
            print(msg, file=log)
            raise SystemExit(msg) from exc
        print("VALID\n" + report, file=log)
        print("VALID\n" + report)


if __name__ == "__main__":
    main()

