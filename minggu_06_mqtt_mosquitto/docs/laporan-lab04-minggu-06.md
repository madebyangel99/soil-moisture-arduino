# Laporan Praktikum Lab-4 — Minggu 6 (MQTT, Mosquitto, QoS, Retained, LWT)

| | |
|---|---|
| Mata kuliah | Teknologi Internet of Things |
| Kelompok / Anggota | ... |
| Tanggal praktikum | ... |
| Broker | Eclipse Mosquitto 2.0 (Docker), port 1883 |

> **Cara memakai berkas ini:** isi semua `...` dengan hasil ukur Anda sendiri. Jawaban C1–C5
> di bawah adalah **kerangka konsep**; cocokkan dengan data dan log yang Anda peroleh, dan
> tulis ulang dengan kalimat Anda sendiri.

---

## 3.1 Tabel Pengamatan

### Tabel 3.1 — Paket kontrol QoS 0/1/2 dan waktu LWT

Perintah: `python3 python_tools/mqtt_device_sim.py --qos <N> --count 5`, lalu
`docker compose logs --no-log-prefix mosquitto > logs/qosN.log` dan
`python3 python_tools/count_mqtt_packets.py logs/qosN.log --client sim01 --messages 5`.

| Skenario | Hasil terukur | Urutan paket kontrol / bukti log Mosquitto |
|---|---|---|
| Publikasi QoS 0 | ... paket/pesan | ... (cuplikan log / screenshot) |
| Publikasi QoS 1 | ... paket/pesan | ... |
| Publikasi QoS 2 | ... paket/pesan | ... |
| Crash LWT (Keep-Alive = 10 s) | Δt = ... detik | t_crash = ... ; t_LWT = ... ; mode crash = ... |

### Tabel 3.2 — Retained Message dan Persistent Session (clean_session=False)

| Pengujian | Hasil / flag | Penjelasan perilaku broker |
|---|---|---|
| Subscriber baru gabung setelah LWT | Flag RETAINED: ... | ... |
| Persistent Session (kirim 4 pesan QoS 1) | SessionPresent: ... ; pesan telemetry tertunda: ... | ... |
| Persistent Session (kirim 4 pesan QoS 0) | Pesan diterima: ... | ... |

---

## 3.2 Jawaban Analisis (C1–C6)

### C1 — Mengingat
1. Urutan paket jabat tangan QoS 2: **PUBLISH → PUBREC → PUBREL → PUBCOMP**.
2. Menghapus Retained Message: publikasikan payload **kosong** dengan flag retain ke topik yang sama,
   mis. `mosquitto_pub -h 127.0.0.1 -t "unib/<GROUP_ID>/kebun-kopi/sim01/status" -r -n`
   (atau lewat MQTT Explorer: publish pesan kosong ber-retain). Bila ingin reset total broker lab:
   `docker compose down -v`.

### C2 — Memahami
- Bandingkan log: Ctrl+C → ... ; `--crash-after 15` → ... (tempel cuplikan log Anda).
- Konsep: pada penutupan sopan klien mengirim paket **DISCONNECT**. Broker menganggapnya
  pemutusan yang disengaja dan **membuang Will** yang tersimpan, sehingga LWT tidak diterbitkan.
  LWT hanya diterbitkan bila koneksi hilang tanpa DISCONNECT (socket tertutup mendadak, Keep-Alive
  habis, error protokol, atau sesi diambil alih klien lain dengan client id sama).
- Catatan hasil: jelaskan apa yang Anda lihat pada mode `silent` (broker mencatat Keep-Alive timeout)
  dibanding mode `exit` (broker mencatat socket ditutup klien).

### C3 — Menerapkan
- Δt terukur = t_LWT − t_crash = ... detik.
- Rumus OASIS: 1,5 × Keep-Alive = 1,5 × 10 = **15 detik**. Selisih terhadap terukur: ... detik.
  Nilai riil dapat sedikit lebih kecil dari 15 detik karena hitungan broker dimulai dari paket
  terakhir yang diterima (bukan dari saat crash), dan dapat lebih besar karena broker memeriksa
  timeout secara periodik.
- QoS akhir: publisher QoS 2 dan subscriber berlangganan QoS 1 → broker mengirim dengan
  **min(2, 1) = QoS 1**.

### C4 — Menganalisis
- Persistent Session (`clean_session=False`) membuat broker menyimpan langganan klien dan
  **pesan QoS 1/2** yang belum terkirim selama klien offline.
- Pesan QoS 0 bersifat *fire-and-forget*: tanpa ACK dan tanpa status pengiriman yang dilacak.
  Pada konfigurasi baku Mosquitto, QoS 0 tidak diantrekan untuk klien offline
  (`queue_qos0_messages false`), jadi hasilnya 0 pesan.
- Pesan QoS 1 diantrekan sampai klien kembali dan mengirim PUBACK, sehingga 4 dari 4 pesan terkirim ulang
  (hubungkan dengan angka pada Tabel 3.2 Anda). Perhatikan bahwa QoS efektif = min(QoS publish, QoS langganan).

### C5 — Mengevaluasi
Keep-Alive 2 detik untuk semua sensor 18650 **kurang tepat**. Poin yang perlu dibahas dengan data Anda:
- Deteksi LWT ≈ 1,5 × 2 = 3 detik memang cepat, tetapi jitter Wi-Fi/jaringan seluler dapat melampaui 3 detik
  sehingga timbul **false positive** (node dinyatakan offline padahal hidup).
- Trafik PINGREQ/PINGRESP: 1 pasang setiap 2 detik ≈ 43.200 pasang per hari per node; radio harus sering aktif,
  memboroskan baterai dan mencegah deep sleep. Hitung ulang dengan Keep-Alive 30–60 detik untuk perbandingan.
- Kelembapan tanah berubah lambat (menit–jam), jadi deteksi 45–90 detik sudah memadai untuk kebun kopi.
- Beban broker naik seiring jumlah node.
- Rekomendasi: Keep-Alive 30–60 s (atau lebih besar bila node memakai deep sleep + pelaporan periodik), dan
  Keep-Alive pendek hanya untuk node kritis (mis. pompa utama) yang disambungkan ke daya tetap.

### C6 — Mencipta
- Kode: `esp32_wokwi/src/main.cpp` (fungsi `sampleAndAct()` dan `publishAlert()`).
- Perilaku: jika `soil_moisture_pct < 30.0` → pompa/LED GPIO26 menyala **lokal** (`pumpAuto`), peringatan JSON
  dikirim ke `.../alert` dengan `retain=false`, dan alert diulang tiap 10 detik selama masih kering. Proteksi
  lokal tetap bekerja walau MQTT putus. Prioritas: proteksi kering mengalahkan perintah `OFF`.
- Bukti MQTT Explorer: *(tempel screenshot topik `.../alert`, `.../telemetry`, `.../status`)*
- Dokumen Desain Topik: lihat [`desain-topik-mqtt.md`](desain-topik-mqtt.md).
