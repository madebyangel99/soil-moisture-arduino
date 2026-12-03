/*
 * Lab-4 Minggu 6 — Teknologi IoT (UNIB)
 * ESP32 + DHT22 (GPIO4) + potensiometer lengas tanah (GPIO34) + LED/pompa (GPIO26)
 *
 * Fitur:
 *   - Publish telemetry JSON berkala  -> unib/<GROUP_ID>/kebun-kopi/<NODE_ID>/telemetry
 *   - LWT (willQoS=1, willRetain=true) -> .../status  ("offline", reason "lwt")
 *   - Status ONLINE retained saat connect
 *   - Subscribe .../cmd/pump (QoS 1), payload "ON" / "OFF"; subscribe ULANG tiap reconnect
 *   - Reconnect non-blocking (tidak menahan loop utama)
 *   - [C6] Jika soil_moisture_pct < 30.0 -> pompa menyala LOKAL (tanpa perintah server)
 *          dan peringatan JSON dipublikasikan ke .../alert (retain = false)
 *
 * Catatan PubSubClient: publish() hanya QoS 0; subscribe() mendukung QoS 0/1;
 * LWT mendukung QoS 0/1. Buffer default 256 B -> dinaikkan ke 512 B.
 */
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <math.h>

// ======================= KONFIGURASI =======================
static const char *WIFI_SSID = "Wokwi-GUEST";   // Wokwi: SSID ini, tanpa password
static const char *WIFI_PASS = "";

// Wokwi (cloud) tidak bisa menjangkau Docker di laptop -> pakai broker publik.
// Perangkat fisik + broker lokal: isi IP laptop (mis. "192.168.1.10").
static const char *MQTT_HOST = "broker.hivemq.com";
static const uint16_t MQTT_PORT = 1883;

// WAJIB DIUBAH bila memakai broker publik agar tidak bentrok dengan kelompok lain,
// mis. "rejang-lebong-tim01".
static const char *GROUP_ID = "rejang-lebong";
static const char *NODE_ID = "node01";

static const uint16_t KEEPALIVE_S = 10;

static const uint8_t PIN_DHT = 4;
static const uint8_t PIN_SOIL = 34;
static const uint8_t PIN_PUMP_LED = 26;

static const float SOIL_DRY_THRESHOLD = 30.0f;     // [C6] ambang kering (%)
static const uint32_t SAMPLE_INTERVAL_MS = 2000;   // DHT22 minimal 2 detik
static const uint32_t ALERT_INTERVAL_MS = 10000;   // jeda ulang alert saat masih kering
static const uint32_t MQTT_RETRY_MS = 5000;
// ===========================================================

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);
DHT dht(PIN_DHT, DHT22);

String topicBase, topicTelemetry, topicStatus, topicCmdPump, topicAlert;

bool pumpManual = false;  // perintah dari MQTT Explorer
bool pumpAuto = false;    // proteksi kering lokal [C6]
bool pumpState = false;   // keadaan aktual LED/pompa

float soilPct = NAN;
unsigned long lastSampleMs = 0;
unsigned long lastAlertMs = 0;
unsigned long lastRetryMs = 0;

// ---------- util ----------
static String jf(float v, int digits = 1) {
  return isnan(v) ? String("null") : String(v, digits);
}

static float readSoilPct() {
  int raw = analogRead(PIN_SOIL);              // 0..4095 (12-bit)
  return raw * 100.0f / 4095.0f;
}

static void updatePump() {
  bool desired = pumpManual || pumpAuto;
  if (desired != pumpState) {
    pumpState = desired;
    digitalWrite(PIN_PUMP_LED, pumpState ? HIGH : LOW);
    Serial.printf("[PUMP] %s (manual=%d, auto=%d)\n", pumpState ? "ON" : "OFF", pumpManual, pumpAuto);
  }
}

// ---------- MQTT ----------
static void onMqttMessage(char *topic, byte *payload, unsigned int length) {
  String msg;
  for (unsigned int i = 0; i < length; i++) msg += (char)payload[i];
  msg.trim();
  msg.toUpperCase();
  Serial.printf("[MQTT] RX %s = %s\n", topic, msg.c_str());

  if (String(topic) == topicCmdPump) {
    if (msg == "ON") pumpManual = true;
    else if (msg == "OFF") pumpManual = false;
    else Serial.println("[MQTT] payload tidak dikenal (gunakan ON/OFF)");
    updatePump();
  }
}

static bool reconnectMqttNonBlocking() {
  String clientId = String("unib-") + GROUP_ID + "-" + NODE_ID;
  String lwtMsg = String("{\"node_id\":\"") + NODE_ID + "\",\"status\":\"offline\",\"reason\":\"lwt\"}";
  Serial.printf("[MQTT] connect %s:%u sebagai %s ...\n", MQTT_HOST, MQTT_PORT, clientId.c_str());

  // Daftarkan LWT pada paket CONNECT (willQoS=1, willRetain=true)
  if (mqtt.connect(clientId.c_str(), topicStatus.c_str(), 1, true, lwtMsg.c_str())) {
    String onlineMsg = String("{\"node_id\":\"") + NODE_ID + "\",\"status\":\"online\"}";
    mqtt.publish(topicStatus.c_str(), onlineMsg.c_str(), true);  // status ONLINE retained
    mqtt.subscribe(topicCmdPump.c_str(), 1);                     // subscribe ulang saat reconnect!
    Serial.println("[MQTT] terhubung, status ONLINE (retained) dikirim, subscribe cmd/pump");
    return true;
  }
  Serial.printf("[MQTT] gagal, state=%d\n", mqtt.state());
  return false;
}

static void publishTelemetry(float t, float h) {
  if (!mqtt.connected()) return;
  String p = String("{\"node_id\":\"") + NODE_ID + "\"" +
             ",\"uptime_s\":" + String(millis() / 1000) +
             ",\"temperature_c\":" + jf(t) +
             ",\"humidity_pct\":" + jf(h) +
             ",\"soil_moisture_pct\":" + jf(soilPct) +
             ",\"pump\":\"" + (pumpState ? "ON" : "OFF") + "\"}";
  mqtt.publish(topicTelemetry.c_str(), p.c_str(), false);  // PubSubClient: QoS 0
  Serial.printf("[MQTT] TX telemetry %s\n", p.c_str());
}

// [C6] Peringatan kering otomatis, retain = false
static void publishAlert() {
  String p = String("{\"node_id\":\"") + NODE_ID + "\"" +
             ",\"type\":\"soil_dry\"" +
             ",\"soil_moisture_pct\":" + jf(soilPct) +
             ",\"threshold_pct\":" + jf(SOIL_DRY_THRESHOLD) +
             ",\"pump\":\"" + (pumpState ? "ON" : "OFF") + "\"" +
             ",\"action\":\"local_pump_on\"" +
             ",\"uptime_s\":" + String(millis() / 1000) + "}";
  Serial.printf("[ALERT] %s\n", p.c_str());
  if (mqtt.connected()) {
    mqtt.publish(topicAlert.c_str(), p.c_str(), false);  // retain = false
  } else {
    Serial.println("[ALERT] MQTT putus: pompa tetap menyala lokal, alert tidak terkirim");
  }
}

// ---------- siklus sampling + logika kering [C6] ----------
static void sampleAndAct() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  soilPct = readSoilPct();

  bool dry = soilPct < SOIL_DRY_THRESHOLD;
  unsigned long now = millis();

  if (dry && !pumpAuto) {            // baru masuk kondisi kering
    pumpAuto = true;
    updatePump();                    // pompa ON lokal, TANPA menunggu server
    publishAlert();
    lastAlertMs = now;
  } else if (dry) {                  // masih kering: ulangi alert berkala
    if (now - lastAlertMs >= ALERT_INTERVAL_MS) {
      publishAlert();
      lastAlertMs = now;
    }
  } else if (pumpAuto) {             // sudah basah lagi
    pumpAuto = false;
    updatePump();                    // tetap ON jika masih ada perintah manual ON
  }

  publishTelemetry(t, h);
}

// ---------- setup / loop ----------
static void connectWifi() {
  Serial.printf("[WIFI] menghubungkan ke %s ", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS, 6);  // kanal 6 mempercepat koneksi di Wokwi
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) {
    delay(250);
    Serial.print('.');
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? " OK" : " GAGAL (lanjut, coba lagi nanti)");
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PUMP_LED, OUTPUT);
  digitalWrite(PIN_PUMP_LED, LOW);
  dht.begin();

  topicBase = String("unib/") + GROUP_ID + "/kebun-kopi/" + NODE_ID;
  topicTelemetry = topicBase + "/telemetry";
  topicStatus = topicBase + "/status";
  topicCmdPump = topicBase + "/cmd/pump";
  topicAlert = topicBase + "/alert";

  connectWifi();

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  mqtt.setBufferSize(512);
  mqtt.setKeepAlive(KEEPALIVE_S);
  mqtt.setSocketTimeout(3);

  Serial.printf("[INFO] topik dasar: %s\n", topicBase.c_str());
}

void loop() {
  unsigned long now = millis();

  if (!mqtt.connected()) {
    if (now - lastRetryMs >= MQTT_RETRY_MS) {   // percobaan reconnect berjarak, tidak memblokir terus
      lastRetryMs = now;
      if (WiFi.status() == WL_CONNECTED) reconnectMqttNonBlocking();
    }
  } else {
    mqtt.loop();
  }

  if (now - lastSampleMs >= SAMPLE_INTERVAL_MS) {
    lastSampleMs = now;
    sampleAndAct();
  }
}
