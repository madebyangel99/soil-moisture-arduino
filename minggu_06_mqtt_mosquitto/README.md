# Lab-4 Minggu 6 — Mosquitto, MQTT Pub/Sub, QoS, Retained & LWT

Starter kit untuk Praktikum Teknologi IoT Minggu 6 (Prodi S1 Informatika FT UNIB).

```
lab_minggu_06_mqtt_mosquitto/
├── docker-compose.yml               # eclipse-mosquitto:2.0 (1883 TCP, 9001 WebSocket)
├── mosquitto/config/mosquitto.conf  # Listing 1 + log debug paket kontrol
├── python_tools/
│   ├── requirements.txt             # paho-mqtt>=2.1.0
│   ├── mqtt_monitor_sub.py          # subscriber: wildcard, QoS, RETAINED, persistent, deteksi LWT
│   ├── mqtt_device_sim.py           # simulator: QoS 0/1/2, LWT, --crash-after, --count
│   └── count_mqtt_packets.py        # hitung PUBACK/PUBREC/PUBREL/PUBCOMP dari log (Tabel 3.1)
├── esp32_wokwi/                     # PlatformIO + Wokwi (src/main.cpp, diagram.json, wokwi.toml)
├── docs/
│   ├── laporan-lab04-minggu-06.md   # template laporan: Tabel 3.1–3.2 + C1–C6
│   └── desain-topik-mqtt.md         # Dokumen Desain Topik MQTT (C6)
└── logs/                            # simpan log eksperimen di sini
```

## 0. Persiapan (VS Code)

1. Buka folder ini di VS Code (`File > Open Folder`). Pasang ekstensi **PlatformIO IDE**, **Wokwi Simulator**, dan **Docker**.
2. Terminal VS Code:
   ```bash
   python -m venv .venv
   # Windows PowerShell:  .venv\Scripts\Activate.ps1      Linux/macOS: source .venv/bin/activate
   pip install -r python_tools/requirements.txt
   ```
   (Di Windows gunakan `python`, bukan `python3`.)
3. Unduh **MQTT Explorer** dan sambungkan ke `127.0.0.1:1883`.

## Eksperimen 1 — Broker & wildcard  (Ceklis 3.3 no. 1)

Terminal 1: `docker compose up`

Terminal 2:
```bash
python python_tools/mqtt_monitor_sub.py --topic "unib/rejang-lebong/kebun-kopi/#" --qos 2
```
Terminal 3 (supaya ada data): `python python_tools/mqtt_device_sim.py --qos 1`

Bukti wildcard (jalankan monitor bergantian, atau tambahkan beberapa `--topic`):
- `+` satu level: `--topic "unib/+/kebun-kopi/+/telemetry"` → hanya telemetry.
- `#` banyak level: `--topic "unib/rejang-lebong/#"` → telemetry + status.
- Di MQTT Explorer: subscribe `unib/+/#`. Screenshot sebagai bukti.

## Eksperimen 2 — QoS 0/1/2  (Ceklis no. 2, Tabel 3.1)

Matikan monitor dari Eksperimen 1 agar log lebih bersih. Untuk setiap N = 0, 1, 2:
```bash
docker compose restart mosquitto
python python_tools/mqtt_device_sim.py --qos N --count 5
docker compose logs --no-log-prefix mosquitto > logs/qosN.log
python python_tools/count_mqtt_packets.py logs/qosN.log --client sim01 --messages 5
```
Hasil yang diharapkan di sisi publisher (`sim01`): QoS 0 = PUBLISH saja; QoS 1 = PUBLISH + PUBACK;
QoS 2 = PUBLISH, PUBREC, PUBREL, PUBCOMP. (Gunakan berkas log terpisah per QoS; di PowerShell 5 `>`
menyimpan UTF-16, skrip sudah menanganinya.) Alternatif: Wireshark filter `mqtt`.

## Eksperimen 3 — Retained & crash LWT  (Ceklis no. 3)

Terminal A: `python python_tools/mqtt_monitor_sub.py --qos 1`
Terminal B:
```bash
python python_tools/mqtt_device_sim.py --qos 1 --keepalive 10 --crash-after 15
```
Simulator mencatat `t_crash`; monitor mencetak banner **LWT TERPICU** dengan `t_LWT`, **Δt**, dan
perbandingan dengan **1,5 × Keep-Alive = 15 s**. Lalu tutup monitor dan jalankan ulang untuk melihat
pesan status `offline` bertanda **[RETAINED]** diterima klien baru (Tabel 3.2 baris 1).

Pembanding sopan (C2): jalankan simulator tanpa `--crash-after`, tekan Ctrl+C → broker menerima DISCONNECT, LWT tidak terbit.

> **Penting — kenapa ada `--crash-mode`:** `os._exit(1)` (Listing 3 modul) memang tidak mengirim DISCONNECT, tetapi
> sistem operasi tetap menutup socket TCP, sehingga broker lokal biasanya langsung memicu LWT (Δt ≈ 0 detik),
> bukan ≈ 15 detik. Mode bawaan `--crash-mode silent` membekukan klien dengan socket tetap terbuka (tanpa PINGREQ),
> sehingga broker baru memicu LWT setelah ≈ 1,5 × Keep-Alive. Jalankan juga `--crash-mode exit` dan bandingkan
> baris log broker (`exceeded timeout` vs `closed its connection`) — ini bahan analisis C2/C3 yang bagus.

## Eksperimen 4 — Persistent Session & ESP32 Wokwi  (Ceklis no. 2 & 4)

Persistent session (Tabel 3.2):
```bash
# 1) subscriber persistent (jalankan, tunggu SUBACK, lalu Ctrl+C)
python python_tools/mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1
# 2) kirim 4 pesan QoS 1 saat subscriber offline
python python_tools/mqtt_device_sim.py --qos 1 --count 4 --interval 1
# 3) nyalakan lagi subscriber YANG SAMA, catat SessionPresent dan jumlah pesan tertunda
python python_tools/mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1
```
Ulangi dengan `--client-id tim02-sub` dan `--qos 0` pada simulator (baris QoS 0). Gunakan client id baru
untuk tiap ulangan, atau `docker compose down -v` untuk mereset. Hitung yang bertanda `telemetry` pada
ringkasan (Ctrl+C): simulator juga mengirim status online/offline, yang ikut diantrekan.

ESP32 di Wokwi:
1. `pio run` (atau tombol Build PlatformIO) agar `firmware.bin/.elf` terbentuk, lalu `F1 → Wokwi: Start Simulator`.
2. **Wokwi (cloud) tidak dapat menjangkau Docker di laptop**, jadi `main.cpp` memakai `broker.hivemq.com`.
   **Ubah `GROUP_ID`** di `main.cpp` menjadi unik (mis. `rejang-lebong-tim01`), lalu di MQTT Explorer
   buat koneksi ke `broker.hivemq.com:1883` dan subscribe `unib/<GROUP_ID>/#`.
   (Perangkat fisik + broker lokal: isi `MQTT_HOST` dengan IP laptop dan buka firewall port 1883.)
3. Kirim `ON` / `OFF` (QoS 1, retain off) ke `unib/<GROUP_ID>/kebun-kopi/node01/cmd/pump` → LED GPIO26 berubah.
4. Uji C6: putar potensiometer sampai < 30% → LED menyala otomatis, JSON muncul di `.../alert`
   (retain false). Untuk menguji perintah ON/OFF, naikkan potensiometer ≥ 30% dulu (proteksi kering
   sengaja mengalahkan `OFF`). Screenshot MQTT Explorer sebagai bukti.

## Eksperimen 5 — Verifikasi & Git (Ceklis no. 4)

```bash
git init   # jika belum ada repo kelompok
git add .
git commit -m "Lab-4 Minggu 6: Mosquitto, MQTT QoS/LWT, ESP32 C6, laporan"
git push origin main
```
Isi `docs/laporan-lab04-minggu-06.md` (Tabel 3.1–3.2 dan C1–C6) dengan data ukur Anda, lalu tunjukkan
LWT dan kendali Wokwi kepada asisten.

## Pemetaan ke Ceklis Verifikasi 3.3

| No | Unjuk kerja | Bagian kit ini |
|---|---|---|
| 1 | Broker Docker aktif + wildcard `+` dan `#` | `docker-compose.yml`, `mosquitto.conf`, `mqtt_monitor_sub.py`, Eksperimen 1 |
| 2 | Log QoS 0/1/2 + Persistent Session (Tabel 3.1–3.2) | `mqtt_device_sim.py`, `count_mqtt_packets.py`, Eksperimen 2 & 4, `docs/laporan-…md` |
| 3 | `--crash-after` memicu LWT offline RETAINED ≈ 1,5 × T_KA | `mqtt_device_sim.py` (`--crash-mode silent`), banner Δt di monitor |
| 4 | Kendali LED Wokwi dari MQTT Explorer + C6 + push Git | `esp32_wokwi/`, `docs/desain-topik-mqtt.md`, Eksperimen 4–5 |

## Pemecahan masalah singkat

- **Simulator/monitor gagal konek:** pastikan `docker compose up` aktif dan port 1883 tidak dipakai program lain.
- **Paket PUBACK/PUBREC tidak muncul di log:** pastikan `log_type all` di `mosquitto.conf`, lalu `docker compose restart mosquitto`.
- **Retained lama mengganggu:** `docker compose down -v` (menghapus volume data broker).
- **`diagram.json` ditolak Wokwi:** bangun ulang rangkaian di editor Wokwi dengan pin yang sama
  (DHT22→GPIO4, potensiometer SIG→GPIO34, LED+resistor→GPIO26) dan simpan berkas yang dihasilkan.
