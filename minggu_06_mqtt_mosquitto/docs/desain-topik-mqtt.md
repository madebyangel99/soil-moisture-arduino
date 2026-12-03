# Dokumen Desain Topik MQTT — Proyek PjBL (Kebun Kopi)

> Lab-4 Minggu 6 · Teknologi IoT · Prodi S1 Informatika FT UNIB
> Ganti `<GROUP_ID>` dengan ID kelompok Anda (wajib unik jika memakai broker publik).

## 1. Hierarki topik

```
unib/<GROUP_ID>/kebun-kopi/<NODE_ID>/telemetry     node  -> broker   data sensor berkala
unib/<GROUP_ID>/kebun-kopi/<NODE_ID>/status        node  -> broker   online/offline (LWT)
unib/<GROUP_ID>/kebun-kopi/<NODE_ID>/alert         node  -> broker   peringatan kering otomatis
unib/<GROUP_ID>/kebun-kopi/<NODE_ID>/cmd/pump      klien -> node     perintah pompa ON/OFF
```

Prinsip: umum ke spesifik (organisasi → kelompok → lokasi → perangkat → fungsi), huruf kecil,
tanpa spasi, tanpa `/` di awal, `NODE_ID` unik per perangkat.

## 2. Spesifikasi per topik

| Topik (akhiran) | Arah | QoS | Retain | Payload | Alasan |
|---|---|---|---|---|---|
| `/telemetry` | node → broker | 0 (ESP32/PubSubClient) atau 1 (simulator) | false | JSON sensor | Data berkala; kehilangan satu sampel tidak kritis, sampel berikutnya menggantikan |
| `/status` | node → broker | 1 | **true** | JSON `online` / `offline` | Subscriber baru langsung tahu kondisi terakhir node |
| `/alert` | node → broker | 0 | **false** | JSON peringatan | Peristiwa sesaat; tidak boleh "menempel" dan terkirim ulang ke subscriber baru |
| `/cmd/pump` | klien → node | 1 | false | teks `ON` / `OFF` | Perintah harus sampai; retain=false agar perintah lama tidak dieksekusi ulang saat node reconnect |

## 3. Skema payload

`/telemetry`
```json
{"node_id":"node01","uptime_s":120,"temperature_c":24.5,"humidity_pct":71.0,"soil_moisture_pct":45.3,"pump":"OFF"}
```

`/status` (online) · `/status` (LWT)
```json
{"node_id":"node01","status":"online"}
{"node_id":"node01","status":"offline","reason":"lwt"}
```

`/alert`
```json
{"node_id":"node01","type":"soil_dry","soil_moisture_pct":24.8,"threshold_pct":30.0,"pump":"ON","action":"local_pump_on","uptime_s":340}
```

## 4. Last Will and Testament

- Didaftarkan pada paket CONNECT: `willTopic = .../status`, `willQoS = 1`, `willRetain = true`.
- Keep-Alive node: 10 detik pada uji lab. Broker menganggap klien mati bila tidak ada paket selama
  ≈ 1,5 × Keep-Alive.
- Penutupan sopan (paket DISCONNECT) tidak memicu LWT; karena itu node menerbitkan status
  `offline` (reason `graceful_shutdown`) sendiri sebelum keluar.

## 5. Pola langganan (wildcard)

| Filter | Cocok dengan |
|---|---|
| `unib/<GROUP_ID>/kebun-kopi/+/telemetry` | telemetry semua node (`+` = tepat satu level) |
| `unib/<GROUP_ID>/kebun-kopi/+/status` | status semua node |
| `unib/<GROUP_ID>/kebun-kopi/#` | semua topik kebun kopi kelompok (`#` = banyak level, harus di akhir) |
| `unib/+/#` | semua kelompok di broker (hanya untuk pemantauan lab) |

## 6. Keamanan (rencana setelah Lab-4)

Lab-4 memakai `allow_anonymous true` hanya untuk laboratorium lokal. Untuk produksi: TLS (port 8883),
`password_file`, dan ACL per node, misalnya node hanya boleh *publish* ke `.../<NODE_ID>/#` dan
*subscribe* ke `.../<NODE_ID>/cmd/#` (Lab-9, Minggu 12).
