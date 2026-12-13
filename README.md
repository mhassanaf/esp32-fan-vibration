# ESP32 Fan Vibration

This repository contains the data-acquisition and signal-analysis tools from my fan vibration project. An ESP32 reads a three-axis MPU6050 accelerometer at 200 Hz. A Python recorder validates the sample count and timestamps before saving a session, and the analysis script generates time-domain plots, Welch power spectral density, and RMS summaries.

![Power spectral density of a synthetic three-axis signal](docs/sample-spectrum.png)

*Illustration generated from a synthetic signal. The research dataset and model artifacts are outside this repository.*

## Hardware capture

1. Connect the MPU6050 to the ESP32 via I²C. The sketch uses GPIO 21 for SDA and GPIO 22 for SCL.
2. Install the ESP32 board package and the Adafruit MPU6050 and Adafruit Unified Sensor libraries. Upload [the acquisition sketch](firmware/akuisisi_kipas/akuisisi_kipas.ino).
3. Install the Python dependencies and record a session. Replace `COM3` with your ESP32 serial port.

```bash
python -m pip install -r requirements.txt
python record_data.py --port COM3
python analisis_data.py
```

The recorder prompts for the physical fan setting. The analyzer can also take a CSV path directly. Capture files use the columns `sample_id,timestamp_us,ax,ay,az`.
