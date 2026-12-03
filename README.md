# 🌱 IoT Practicum & Project Repository

> Repository dokumentasi dan implementasi praktikum Internet of Things (IoT), mulai dari latihan per modul hingga proyek utama monitoring kelembapan tanah berbasis Arduino Uno.

## 👩‍💻 About This Repository

This repository contains a collection of IoT practicum assignments and projects developed as part of the **Internet of Things (IoT) course**. It includes module-based experiments, hardware interfacing, firmware development, sensor integration, and a collaborative final project.

The repository is organized into **Practicum Modules 1, 2, and 3**, along with a main project developed by Group 3.

## 📚 Practicum Modules

| Module | Project | Description |
|---|---|---|
| Module 1 | Soil Moisture Monitoring and Automatic Irrigation System (Arduino Uno) | Soil moisture sensing, pump control through a relay with hysteresis to prevent chattering, LED status indicators, and blocking vs non-blocking firmware comparison. |
| Module 2 | Smart Plant Watering System | An automated plant watering system using sensors and ESP32-based control. |
| Module 3 | IoT Practicum Module 3 | Practicum implementation, experiments, and system development. |

## 🚀 Main Project — Group 3

### Soil Moisture Monitoring and Automatic Irrigation System

**Prototipe Monitoring Kelembapan Tanah dan Penyiraman Otomatis Berbasis Arduino Uno**

A prototype that reads soil moisture with an analog sensor and automatically controls a water pump through a relay. Sensor readings and pump status are sent over the serial port and shown on a responsive web dashboard.

#### 🎯 Project Objectives

- Build an automatic soil moisture monitoring prototype using Arduino Uno.
- Read soil moisture through the analog sensor on pin A0 using the average of 10 samples.
- Control a water pump through a relay with hysteresis so the relay does not chatter.
- Show system status with a green LED (wet soil) and a red LED (dry soil).
- Compare two firmware approaches: blocking (`delay()`) and non-blocking (`millis()`).
- Display real-time data on a responsive web dashboard.

#### ⚙️ Key Technologies

- **Microcontroller:** Arduino Uno (ATmega328P)
- **Programming:** C/C++ (Arduino framework)
- **Development Environment:** PlatformIO / Visual Studio Code
- **Communication:** Serial (USB), 9600 baud
- **Dashboard:** HTML, CSS, JavaScript with Web Serial API (Chrome / Edge)
- **System Integration:** Soil moisture sensor, relay, pump, LEDs, firmware, dashboard

## 🔌 Pin Configuration

| Component | Pin |
|---|---|
| Soil moisture sensor | A0 |
| Relay (pump) | 7 |
| Red LED | 6 |
| Green LED | 5 |

## 🧠 Control Logic

- `A0 < 480`: soil is wet, green LED on, pump OFF.
- `A0 >= 520`: soil is dry, red LED on, pump ON.
- Between 480 and 520, the previous state is kept (hysteresis, `ambangKering = 500`, `histeresis = 20`).
- If the relay module is active LOW, set `relayAktifLow = true`.

## 🧪 Firmware Versions

| File | Environment | Description |
|---|---|---|
| `src/blocking.cpp` | `blocking` | Uses `delay(3000)`, the simplest version. The CPU waits during the delay. |
| `src/nonblocking.cpp` | `nonblocking` | Uses `millis()`, so other tasks can be added (default). |

```bash
pio run -e blocking -t upload
pio run -e nonblocking -t upload
pio device monitor
```

## 🖥️ Web Dashboard

The dashboard is in the `dashboard/` folder and reads the serial output directly from the Arduino.

1. Close the PlatformIO Serial Monitor.
2. Open `dashboard/index.html` with the VS Code **Live Server** extension, in Chrome or Edge.
3. Click **Hubungkan Arduino** and choose the port. Next time it connects automatically.
4. Without hardware, the dashboard runs in demo mode with simulated data.

## 📁 Repository Structure

```
soil-moisture-iot/
├─ src/
│  ├─ blocking.cpp
│  └─ nonblocking.cpp
├─ dashboard/
│  └─ index.html
└─ platformio.ini
```

## 👥 Team Members — Group 3

| No. | Name | Student ID |
|---|---|---|
| 1 | Tasya Triani | G1A024019 |
| 2 | Nayla Viona Azahra | G1A024045 |
| 3 | Angelita Rahmatun Annisa | G1A024067 |
| 4 | Tri Haiji Januarli | G1A024069 |

## 🛠️ Development Tools

| Tool | Purpose |
|---|---|
| Arduino Uno | Main microcontroller |
| Visual Studio Code | Code editor |
| PlatformIO | Firmware development and build management |
| Git & GitHub | Version control and project documentation |
| Wokwi | IoT simulation and prototyping (where applicable) |

## 📌 Project Status

- [x] Practicum Module 1
- [x] Practicum Module 2
- [x] Practicum Module 3
- [x] Practicum Module 6
- [x] Main Project Development
- [x] Hardware Integration
- [x] Testing & Evaluation
- [ ] Final Documentation

---

<p align="center">
  <b>Internet of Things Practicum</b><br>
  Informatics Engineering<br>
  Learning • Building • Connecting
</p>
