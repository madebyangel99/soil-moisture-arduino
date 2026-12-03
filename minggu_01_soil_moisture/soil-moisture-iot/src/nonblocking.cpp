// Versi NON-BLOCKING: memakai millis(), loop() tetap berjalan terus sehingga
// tugas lain (tombol, display, WiFi, dll) bisa ditambahkan tanpa terhambat.
#include <Arduino.h>

// ===== Konfigurasi pin =====
const int pinSensor = A0;   // Sensor kelembapan tanah (analog)
const int relay     = 7;    // Relay pompa
const int ledRed    = 6;    // LED merah (tanah kering)
const int ledGreen  = 5;    // LED hijau (tanah lembab)
const int ledStatus = LED_BUILTIN; // LED onboard (pin 13), berkedip = program hidup

// ===== Ambang batas =====
// Nilai < ambang  -> tanah basah
// Nilai >= ambang -> tanah kering
const int ambangKering = 500;
// Pita histeresis agar relay tidak bergetar on/off saat nilai di sekitar ambang.
const int histeresis = 20;

// Kebanyakan modul relay 1-channel (biru, SRD-05VDC) aktif LOW: ubah ke true jika
// pompa justru menyala saat seharusnya mati.
const bool relayAktifLow = false;

const int jumlahSampel = 10;

// ===== Interval (ms) =====
const unsigned long intervalBaca   = 500;
const unsigned long intervalKedip  = 1000;

unsigned long waktuBacaTerakhir  = 0;
unsigned long waktuKedipTerakhir = 0;

bool pompaNyala = false;
bool statusLed  = false;

int bacaSensorRataRata() {
  long total = 0;
  for (int i = 0; i < jumlahSampel; i++) {
    total += analogRead(pinSensor);
  }
  return total / jumlahSampel;
}

void setPompa(bool nyala) {
  pompaNyala = nyala;
  digitalWrite(relay, (nyala != relayAktifLow) ? HIGH : LOW);
  digitalWrite(ledRed, nyala ? HIGH : LOW);
  digitalWrite(ledGreen, nyala ? LOW : HIGH);
}

void prosesSensor() {
  int dataAnalog = bacaSensorRataRata();

  if (!pompaNyala && dataAnalog >= ambangKering + histeresis) {
    setPompa(true);
  } else if (pompaNyala && dataAnalog < ambangKering - histeresis) {
    setPompa(false);
  }

  Serial.print(F("A0 : "));
  Serial.print(dataAnalog);
  Serial.println(pompaNyala ? F(" -> Tanah kering, pompa ON") : F(" -> Tanah basah, pompa OFF"));
}

void kedipStatus() {
  statusLed = !statusLed;
  digitalWrite(ledStatus, statusLed ? HIGH : LOW);
}

void setup() {
  // Set level relay sebelum pinMode agar pompa tidak sempat menyala saat boot.
  digitalWrite(relay, relayAktifLow ? HIGH : LOW);
  pinMode(relay, OUTPUT);
  pinMode(ledGreen, OUTPUT);
  pinMode(ledRed, OUTPUT);
  pinMode(ledStatus, OUTPUT);
  pinMode(pinSensor, INPUT);

  Serial.begin(9600);
  Serial.println(F("Soil moisture - mode NON-BLOCKING"));
  setPompa(false);
  prosesSensor();
}

void loop() {
  unsigned long sekarang = millis();

  // Pengurangan unsigned tetap benar walau millis() overflow (~49 hari).
  if (sekarang - waktuBacaTerakhir >= intervalBaca) {
    waktuBacaTerakhir = sekarang;
    prosesSensor();
  }

  if (sekarang - waktuKedipTerakhir >= intervalKedip) {
    waktuKedipTerakhir = sekarang;
    kedipStatus();
  }

  // Tambahkan tugas lain di sini; jangan gunakan delay() agar tetap non-blocking.
}
