# IoT Kelembapan Tanah (Arduino Uno)

Membaca sensor kelembapan tanah dan mengontrol pompa lewat relay.

## Pin
| Komponen      | Pin |
|---------------|-----|
| Sensor tanah  | A0  |
| Relay (pompa) | 7   |
| LED merah     | 6   |
| LED hijau     | 5   |

## Cara pakai di VS Code
1. Install ekstensi **PlatformIO IDE**.
2. File > Open Folder > pilih folder `soil-moisture-iot`.
3. Tunggu PlatformIO selesai inisialisasi.
4. Build (ikon centang), Upload (ikon panah), Serial Monitor (ikon colokan) di bar bawah. Baud 9600.

## Versi program
| File                  | Environment   | Keterangan                                   |
|-----------------------|---------------|----------------------------------------------|
| `src/blocking.cpp`    | `blocking`    | Pakai `delay()`, paling sederhana            |
| `src/nonblocking.cpp` | `nonblocking` | Pakai `millis()`, bisa ditambah tugas lain (default) |

Pilih versi lewat pemilih environment di status bar PlatformIO, atau lewat terminal:
```
pio run -e blocking -t upload
pio run -e nonblocking -t upload
pio device monitor
```
Port COM terdeteksi otomatis; jika gagal, isi `upload_port` di `platformio.ini`.
Tutup Serial Monitor sebelum upload.

## Logika
- `A0 < 480` : tanah basah, LED hijau ON, pompa OFF
- `A0 >= 520`: tanah kering, LED merah ON, pompa ON
- Di antara keduanya status dipertahankan (histeresis) agar relay tidak bergetar.

Kalibrasi: ubah `ambangKering` dan `histeresis` di file yang dipakai.
Jika pompa menyala terbalik (modul relay aktif LOW), set `relayAktifLow = true`.
