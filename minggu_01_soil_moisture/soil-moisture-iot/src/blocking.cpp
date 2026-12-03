// Versi BLOCKING: memakai delay(), sederhana, tapi CPU "diam" selama jeda.
#include <Arduino.h>

// ===== Konfigurasi pin =====
const int pinSensor = A0;   // Sensor kelembapan tanah (analog)
const int relay     = 7;    // Relay pompa
const int ledRed    = 6;    // LED merah (tanah lembab)
const int ledGreen  = 5;    // LED hijau (tanah kering)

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
const unsigned long jedaBaca = 3000; // ms

bool pompaNyala = false;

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

void setup() {
  // Set level relay sebelum pinMode agar pompa tidak sempat menyala saat boot.
  digitalWrite(relay, relayAktifLow ? HIGH : LOW);
  pinMode(relay, OUTPUT);
  pinMode(ledGreen, OUTPUT);
  pinMode(ledRed, OUTPUT);
  pinMode(pinSensor, INPUT);

  Serial.begin(9600);
  Serial.println(F("Soil moisture - mode BLOCKING"));
  setPompa(false);
}

void loop() {
  int dataAnalog = bacaSensorRataRata();

  if (!pompaNyala && dataAnalog >= ambangKering + histeresis) {
    setPompa(true);
  } else if (pompaNyala && dataAnalog < ambangKering - histeresis) {
    setPompa(false);
  }

  Serial.print(F("A0 : "));
  Serial.print(dataAnalog);
  Serial.println(pompaNyala ? F(" -> Tanah kering, pompa ON") : F(" -> Tanah basah, pompa OFF"));

  delay(jedaBaca);
}
