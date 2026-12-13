
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <esp_timer.h>

Adafruit_MPU6050 mpu;

// ========================================
// KONFIGURASI PENELITIAN
// ========================================

const int SAMPLING_RATE = 200;
const int WARMUP_SECONDS = 10;
const int RECORD_SECONDS = 15;
const int MIN_LONG_RECORD_SECONDS = 180;
const int MAX_LONG_RECORD_SECONDS = 300;

const int64_t INTERVAL_US = 1000000 / SAMPLING_RATE;

// ========================================
// SETUP
// ========================================

void setup() {
  Serial.begin(115200);
  delay(1000);

  Wire.begin(21, 22);
  Wire.setClock(100000);

  if (!mpu.begin(0x68, &Wire)) {
    if (!mpu.begin(0x69, &Wire)) {
      Serial.println("MPU6050 TIDAK TERDETEKSI!");

      while (true) {
        delay(1000);
      }
    }
  }

  Wire.setClock(100000);

  // Konfigurasi sensor
  mpu.setAccelerometerRange(MPU6050_RANGE_2_G);
  mpu.setFilterBandwidth(MPU6050_BAND_44_HZ);
  mpu.setSampleRateDivisor(4);

  delay(1000);

  Serial.println();
  Serial.println("================================");
  Serial.println("SISTEM AKUISISI GETARAN KIPAS");
  Serial.println("================================");
  Serial.println("MPU6050 BERHASIL TERDETEKSI");

  Serial.print("Sampling rate : ");
  Serial.print(SAMPLING_RATE);
  Serial.println(" Hz");

  Serial.print("Waktu pemanasan : ");
  Serial.print(WARMUP_SECONDS);
  Serial.println(" detik");

  Serial.print("Durasi perekaman : ");
  Serial.print(RECORD_SECONDS);
  Serial.println(" detik");

  Serial.println("================================");
  Serial.println("Ketik START untuk memulai.");
}

// ========================================
// FUNGSI PENGAMBILAN DATA
// ========================================

void recordData(int recordSeconds) {

  // TAHAP 1: PEMANASAN

  Serial.println();
  Serial.println("# PEMANASAN DIMULAI");

  for (int i = WARMUP_SECONDS; i > 0; i--) {

    Serial.print("# Sisa pemanasan: ");
    Serial.print(i);
    Serial.println(" detik");

    delay(1000);
  }

  // TAHAP 2: PERSIAPAN PEREKAMAN

  Serial.println("# PEREKAMAN DIMULAI");
  Serial.println("sample_id,timestamp_us,ax,ay,az");
  Serial.flush();

  uint32_t sampleID = 0;
  uint32_t totalSamples = 0;
  uint32_t totalMissed = 0;

  const uint32_t targetSamples =
    SAMPLING_RATE * recordSeconds;

  int64_t startTime = esp_timer_get_time();

  int64_t endTime = startTime +
    (int64_t)recordSeconds * 1000000;

  int64_t nextSample = startTime;

  int64_t firstTimestamp = 0;
  int64_t lastTimestamp = 0;

  // TAHAP 3: PENGAMBILAN DATA

  while (true) {

    int64_t now = esp_timer_get_time();

    if (now >= endTime) {
      break;
    }

    if (now < nextSample) {
      delay(1);
      continue;
    }

    uint32_t missed =
      (now - nextSample) / INTERVAL_US;

    sampleID += missed;
    totalMissed += missed;

    nextSample +=
      (int64_t)(missed + 1) * INTERVAL_US;

    if (sampleID >= targetSamples) {
      break;
    }

    sensors_event_t a, g, temp;

    int64_t timestamp =
      esp_timer_get_time() - startTime;

    mpu.getEvent(&a, &g, &temp);

    if (totalSamples == 0) {
      firstTimestamp = timestamp;
    }

    lastTimestamp = timestamp;

    Serial.printf(
      "%lu,%lld,%.4f,%.4f,%.4f\n",
      (unsigned long)sampleID,
      (long long)timestamp,
      a.acceleration.x,
      a.acceleration.y,
      a.acceleration.z
    );

    sampleID++;
    totalSamples++;
  }

  int64_t finishTime = esp_timer_get_time();

  // TAHAP 4: MENGHITUNG HASIL

  double actualDuration =
    (finishTime - startTime) / 1000000.0;

  double actualSamplingRate = 0;

  if (totalSamples > 1 &&
      lastTimestamp > firstTimestamp) {

    actualSamplingRate =
      (totalSamples - 1) * 1000000.0 /
      (lastTimestamp - firstTimestamp);
  }

  uint32_t missingFromTarget =
    targetSamples > totalSamples
    ? targetSamples - totalSamples
    : 0;

  // TAHAP 5: MENAMPILKAN RINGKASAN

  Serial.println();
  Serial.println("# ==============================");
  Serial.println("# PEREKAMAN SELESAI");
  Serial.println("# ==============================");

  Serial.print("# Target sampel       : ");
  Serial.println(targetSamples);

  Serial.print("# Total sampel        : ");
  Serial.println(totalSamples);

  Serial.print("# Slot terlewat       : ");
  Serial.println(totalMissed);

  Serial.print("# Kekurangan sampel   : ");
  Serial.println(missingFromTarget);

  Serial.print("# Durasi aktual       : ");
  Serial.print(actualDuration, 3);
  Serial.println(" detik");

  Serial.print("# Sampling aktual     : ");
  Serial.print(actualSamplingRate, 3);
  Serial.println(" Hz");

  Serial.println("# ==============================");
  Serial.println("# Data selesai diambil.");
  Serial.println("# Ketik START untuk mengulang.");
}

// ========================================
// LOOP UTAMA
// ========================================

void loop() {

  if (Serial.available() > 0) {

    String command = Serial.readStringUntil('\n');

    command.trim();
    command.toUpperCase();

    if (command == "START") {

      recordData(RECORD_SECONDS);
    } else if (command.startsWith("START ")) {
      const char *value = command.c_str() + 6;
      char *end = nullptr;
      const long seconds = strtol(value, &end, 10);
      if (*end == '\0' && seconds >= MIN_LONG_RECORD_SECONDS &&
          seconds <= MAX_LONG_RECORD_SECONDS) {
        Serial.printf("# DURASI PEREKAMAN: %ld detik\n", seconds);
        recordData((int)seconds);
      } else {
        Serial.println("# PERINTAH DITOLAK: gunakan START 180 sampai START 300.");
      }
    } else if (command == "STATUS") {
      Serial.println("# SIAP: MPU6050, 200 Hz, START 15 detik atau START 180-300 detik");

    } else if (command.length() > 0) {

      Serial.println("Perintah tidak dikenali.");
      Serial.println("Ketik START untuk memulai.");
    }
  }

  delay(10);
}
