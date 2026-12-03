#!/usr/bin/env python3
"""
mqtt_device_sim.py — Simulator node sensor kebun kopi, Lab-4 Minggu 6 (UNIB)

Topik (hierarki terstruktur):
  unib/<group-id>/kebun-kopi/<node-id>/telemetry   (publish, QoS 0/1/2 sesuai --qos)
  unib/<group-id>/kebun-kopi/<node-id>/status      (LWT + online/offline, QoS 1, RETAINED)
  unib/<group-id>/kebun-kopi/<node-id>/cmd/pump    (subscribe, "ON"/"OFF")

Contoh:
  python3 mqtt_device_sim.py --qos 0 --count 5            # Eksperimen 2
  python3 mqtt_device_sim.py --qos 1 --count 5
  python3 mqtt_device_sim.py --qos 2 --count 5
  python3 mqtt_device_sim.py --qos 1 --keepalive 10 --crash-after 15   # Eksperimen 3 (LWT)
  python3 mqtt_device_sim.py --qos 1 --count 4 --interval 1            # Eksperimen 4

--crash-mode:
  silent (default) : berhenti total (tanpa DISCONNECT, tanpa PINGREQ) tetapi socket TCP
                     tetap terbuka -> broker baru sadar setelah ~1,5 x Keep-Alive.
                     Meniru kabel putus / perangkat hang / sinyal hilang.
  exit             : os._exit(1) seperti Listing 3 di modul. Tanpa DISCONNECT, TETAPI
                     sistem operasi menutup socket TCP sehingga broker langsung tahu
                     (LWT keluar hampir seketika, dt ~ 0 dtk). Cocok untuk perbandingan.
"""
import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt

CRASH_FILE = Path(__file__).with_name(".last_crash.json")


def now_str() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def log(msg: str):
    print(f"[{now_str()}] {msg}", flush=True)


def parse_args():
    p = argparse.ArgumentParser(description="Simulator node Lab-4 Minggu 6")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--group-id", default="rejang-lebong")
    p.add_argument("--node-id", default="sim01")
    p.add_argument("--client-id", default="", help="default: unib-<group-id>-<node-id>")
    p.add_argument("--qos", type=int, choices=[0, 1, 2], default=1, help="QoS publish telemetry")
    p.add_argument("--keepalive", type=int, default=10, help="Keep-Alive (detik)")
    p.add_argument("--interval", type=float, default=2.0, help="jeda antar publish (detik)")
    p.add_argument("--count", type=int, default=0, help="jumlah publish lalu keluar sopan (0 = tanpa batas)")
    p.add_argument("--crash-after", type=float, default=0.0,
                   help="detik sejak program mulai sampai 'crash' (0 = nonaktif)")
    p.add_argument("--crash-mode", choices=["silent", "exit"], default="silent")
    return p.parse_args()


class DeviceSim:
    def __init__(self, a):
        self.a = a
        base = f"unib/{a.group_id}/kebun-kopi/{a.node_id}"
        self.t_telemetry = f"{base}/telemetry"
        self.t_status = f"{base}/status"
        self.t_cmd = f"{base}/cmd/pump"
        self.client_id = a.client_id or f"unib-{a.group_id}-{a.node_id}"

        self.connected = False
        self.pending = []
        self.mid_qos = {}
        self.seq = 0
        self.pump_on = False
        self.soil = 55.0
        self.temp = 24.0
        self.hum = 72.0

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=self.client_id,
            clean_session=True,
            protocol=mqtt.MQTTv311,
        )
        lwt_payload = json.dumps({"node_id": a.node_id, "status": "offline",
                                  "reason": "lwt_unexpected_disconnect"})
        # LWT didaftarkan pada paket CONNECT: willQoS=1, willRetain=True
        self.client.will_set(self.t_status, payload=lwt_payload, qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_publish = self.on_publish
        self.client.on_message = self.on_message

    # ---------------- callbacks ----------------
    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log(f"KONEKSI DITOLAK: {reason_code}")
            return
        self.connected = True
        log(f"CONNACK rc={reason_code}  client_id={self.client_id}  keepalive={self.a.keepalive}s")
        online = json.dumps({"node_id": self.a.node_id, "status": "online"})
        info = client.publish(self.t_status, online, qos=1, retain=True)
        self.mid_qos[info.mid] = 1
        self.pending.append(info)
        client.subscribe(self.t_cmd, qos=1)
        log(f"Status ONLINE (retained) -> {self.t_status} ; subscribe {self.t_cmd}")

    def on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.connected = False
        log(f"TERPUTUS (rc={reason_code})")

    def on_publish(self, client, userdata, mid, reason_code, properties):
        q = self.mid_qos.get(mid, 0)
        ack = {0: "terkirim (QoS 0, tanpa ACK)", 1: "PUBACK diterima", 2: "PUBCOMP diterima (handshake selesai)"}[q]
        log(f"  mid={mid} {ack}")

    def on_message(self, client, userdata, msg):
        cmd = msg.payload.decode("utf-8", errors="replace").strip().upper()
        log(f"CMD diterima {msg.topic} = {cmd!r} (qos={msg.qos})")
        if cmd == "ON":
            self.pump_on = True
        elif cmd == "OFF":
            self.pump_on = False

    # ---------------- logika perangkat ----------------
    def publish_telemetry(self):
        a = self.a
        self.seq += 1
        # simulasi sederhana: tanah mengering pelan, basah lagi saat pompa ON
        self.soil += 1.5 if self.pump_on else -random.uniform(0.2, 0.8)
        self.soil = max(5.0, min(95.0, self.soil))
        self.temp += random.uniform(-0.2, 0.2)
        self.hum += random.uniform(-0.5, 0.5)
        payload = json.dumps({
            "node_id": a.node_id,
            "seq": self.seq,
            "ts": round(time.time(), 3),
            "temperature_c": round(self.temp, 1),
            "humidity_pct": round(self.hum, 1),
            "soil_moisture_pct": round(self.soil, 1),
            "pump": "ON" if self.pump_on else "OFF",
            "qos": a.qos,
        })
        info = self.client.publish(self.t_telemetry, payload, qos=a.qos, retain=False)
        self.mid_qos[info.mid] = a.qos
        self.pending.append(info)
        log(f"PUBLISH qos={a.qos} mid={info.mid} seq={self.seq} -> {self.t_telemetry}")

    def drain(self, timeout: float):
        """Jalankan loop sampai semua publish selesai (ACK diterima) atau timeout."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.pending = [i for i in self.pending if not i.is_published()]
            if not self.pending:
                return True
            self.client.loop(timeout=0.05)
        return False

    def crash(self):
        t_crash = time.time()
        a = self.a
        CRASH_FILE.write_text(json.dumps({
            "t_crash": t_crash,
            "keepalive": a.keepalive,
            "mode": a.crash_mode,
            "node_id": a.node_id,
        }), encoding="utf-8")
        log("=" * 60)
        log(f"CRASH  t_crash = {t_crash:.3f}  ({datetime.fromtimestamp(t_crash):%H:%M:%S.%f})  mode={a.crash_mode}")
        log(f"Tanpa paket DISCONNECT. Keep-Alive={a.keepalive}s -> acuan 1,5 x KA = {1.5 * a.keepalive:.1f} dtk")
        log("=" * 60)
        if a.crash_mode == "exit":
            os._exit(1)
        log("Mode silent: proses 'membeku' (socket terbuka, tanpa PINGREQ). "
            "Tunggu LWT muncul di subscriber, lalu Ctrl+C.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            os._exit(0)

    def shutdown_graceful(self):
        if self.connected:
            off = json.dumps({"node_id": self.a.node_id, "status": "offline",
                              "reason": "graceful_shutdown"})
            info = self.client.publish(self.t_status, off, qos=1, retain=True)
            self.mid_qos[info.mid] = 1
            self.pending.append(info)
            self.drain(5.0)
        self.client.disconnect()   # kirim paket DISCONNECT -> broker membuang Will
        self.client.loop(timeout=0.2)
        log("Paket DISCONNECT dikirim. Penutupan sopan: broker TIDAK menerbitkan LWT.")

    def run(self):
        a = self.a
        log(f"Menghubungi {a.host}:{a.port}  qos={a.qos}  keepalive={a.keepalive}s  "
            f"crash_after={a.crash_after or 'off'}")
        try:
            self.client.connect(a.host, a.port, keepalive=a.keepalive)
        except OSError as e:
            print(f"GAGAL konek ke broker: {e}\nPastikan 'docker compose up' sedang berjalan.")
            sys.exit(1)

        t_start = time.time()
        next_pub = 0.0
        sent = 0
        try:
            while True:
                rc = self.client.loop(timeout=0.05)
                if rc != mqtt.MQTT_ERR_SUCCESS:
                    log(f"loop rc={rc}; mencoba reconnect dalam 2 dtk")
                    time.sleep(2)
                    try:
                        self.client.reconnect()
                    except OSError:
                        pass
                    continue
                now = time.time()
                if a.crash_after > 0 and (now - t_start) >= a.crash_after:
                    self.crash()
                if self.connected and now >= next_pub:
                    self.publish_telemetry()
                    sent += 1
                    next_pub = now + a.interval
                    if a.count and sent >= a.count:
                        break
        except KeyboardInterrupt:
            log("Ctrl+C -> penutupan SOPAN")
        self.shutdown_graceful()


if __name__ == "__main__":
    DeviceSim(parse_args()).run()
