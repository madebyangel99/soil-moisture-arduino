#!/usr/bin/env python3
"""
mqtt_monitor_sub.py — Subscriber / monitor Lab-4 Minggu 6 (Teknologi IoT, UNIB)

Fitur:
  * Subscribe wildcard (+ dan #) dengan QoS 0/1/2
  * Menandai pesan [RETAINED] (flag RETAIN pada paket PUBLISH yang diterima)
  * Mode --persistent (clean_session=False) + --client-id untuk uji antrean offline
  * Menampilkan SessionPresent pada CONNACK (Tabel 3.2)
  * Mendeteksi LWT dan menghitung selisih  dt = t_LWT - t_crash  (Tabel 3.1)
  * Ringkasan saat Ctrl+C (jumlah pesan, retained, burst setelah reconnect)

Contoh:
  python3 mqtt_monitor_sub.py --topic "unib/rejang-lebong/kebun-kopi/#" --qos 2
  python3 mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1
"""
import argparse
import csv
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt

CRASH_FILE = Path(__file__).with_name(".last_crash.json")
BURST_WINDOW_S = 2.0  # pesan yang tiba <= 2 dtk setelah CONNACK dianggap "antrean offline"


def now_str() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def classify(topic: str) -> str:
    if topic.endswith("/telemetry"):
        return "telemetry"
    if topic.endswith("/status"):
        return "status"
    if topic.endswith("/alert"):
        return "alert"
    if topic.endswith("/cmd/pump"):
        return "cmd"
    return "lain"


class State:
    def __init__(self, args):
        self.args = args
        self.total = 0
        self.retained = 0
        self.dup = 0
        self.by_kind = Counter()
        self.burst = Counter()
        self.t_connack = None
        self.session_present = None
        self.csv_file = None
        self.csv_writer = None
        if args.csv:
            Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
            self.csv_file = open(args.csv, "a", newline="", encoding="utf-8")
            self.csv_writer = csv.writer(self.csv_file)
            if self.csv_file.tell() == 0:
                self.csv_writer.writerow(["t_epoch", "topic", "qos", "retain", "dup", "payload"])

    def close(self):
        if self.csv_file:
            self.csv_file.close()


def parse_args():
    p = argparse.ArgumentParser(description="Monitor MQTT Lab-4 Minggu 6")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--group-id", default="rejang-lebong",
                   help="dipakai untuk topik default unib/<group-id>/kebun-kopi/#")
    p.add_argument("--topic", action="append",
                   help="filter topik (boleh diulang). Default: unib/<group-id>/kebun-kopi/#")
    p.add_argument("--qos", type=int, choices=[0, 1, 2], default=1, help="QoS langganan")
    p.add_argument("--persistent", action="store_true",
                   help="clean_session=False (wajib disertai --client-id)")
    p.add_argument("--client-id", default="")
    p.add_argument("--keepalive", type=int, default=60)
    p.add_argument("--csv", default="", help="simpan semua pesan ke berkas CSV (opsional)")
    a = p.parse_args()
    if not a.topic:
        a.topic = [f"unib/{a.group_id}/kebun-kopi/#"]
    if a.persistent and not a.client_id:
        p.error("--persistent wajib disertai --client-id (mis. --client-id tim01-sub)")
    if not a.client_id:
        a.client_id = f"unib-monitor-{int(time.time())}"
    return a


def report_lwt(st: State, msg, data: dict, t_rx: float):
    print("=" * 72)
    print(f"  LWT TERPICU  t_LWT = {t_rx:.3f}  ({datetime.fromtimestamp(t_rx):%H:%M:%S.%f})")
    print(f"  node_id={data.get('node_id')}  reason={data.get('reason')}  "
          f"flag RETAIN={'TRUE' if msg.retain else 'false'}")
    if msg.retain:
        print("  -> Diterima sebagai pesan RETAINED (subscriber baru). Bukti Tabel 3.2 baris 1.")
        print("=" * 72)
        return
    if CRASH_FILE.exists():
        try:
            info = json.loads(CRASH_FILE.read_text(encoding="utf-8"))
            dt = t_rx - float(info["t_crash"])
            ka = float(info["keepalive"])
            if 0 <= dt <= 300:
                ref = 1.5 * ka
                print(f"  t_crash = {info['t_crash']:.3f}   (mode crash: {info.get('mode')})")
                print(f"  dt = t_LWT - t_crash = {dt:.2f} detik")
                print(f"  Rumus OASIS 1,5 x Keep-Alive = 1,5 x {ka:.0f} = {ref:.1f} detik "
                      f"(selisih {dt - ref:+.2f} dtk)")
            else:
                print("  (berkas .last_crash.json tidak cocok / basi, dt tidak dihitung)")
        except (ValueError, KeyError, OSError):
            print("  (gagal membaca .last_crash.json)")
    else:
        print("  (tidak ada .last_crash.json; catat t_crash dari terminal simulator)")
    print("=" * 72)


def on_connect(client, st: State, flags, reason_code, properties):
    if reason_code.is_failure:
        print(f"[{now_str()}] KONEKSI DITOLAK: {reason_code}")
        return
    st.t_connack = time.time()
    st.session_present = bool(flags.session_present)
    print(f"[{now_str()}] CONNACK rc={reason_code}  SessionPresent={st.session_present}")
    if st.args.persistent and st.session_present:
        # Langganan sudah tersimpan di broker. Jangan subscribe ulang agar
        # pesan RETAINED tidak terkirim lagi dan menambah hitungan antrean.
        print(f"[{now_str()}] Sesi dipulihkan broker -> langganan lama dipakai (tidak subscribe ulang)")
    else:
        for t in st.args.topic:
            client.subscribe(t, qos=st.args.qos)


def on_subscribe(client, st, mid, reason_code_list, properties):
    granted = ", ".join(str(rc) for rc in reason_code_list)
    print(f"[{now_str()}] SUBACK mid={mid} granted={granted}")


def on_disconnect(client, st, disconnect_flags, reason_code, properties):
    print(f"[{now_str()}] TERPUTUS dari broker (rc={reason_code})")


def on_message(client, st: State, msg):
    t_rx = time.time()
    payload = msg.payload.decode("utf-8", errors="replace")
    kind = classify(msg.topic)
    st.total += 1
    st.by_kind[kind] += 1
    if msg.retain:
        st.retained += 1
    if msg.dup:
        st.dup += 1
    if st.t_connack is not None and (t_rx - st.t_connack) <= BURST_WINDOW_S:
        st.burst[kind] += 1

    tag = "[RETAINED] " if msg.retain else ""
    print(f"[{now_str()}] {tag}{msg.topic}  (qos={msg.qos}, dup={int(msg.dup)})  {payload}")

    if st.csv_writer:
        st.csv_writer.writerow([f"{t_rx:.3f}", msg.topic, msg.qos, int(msg.retain), int(msg.dup), payload])
        st.csv_file.flush()

    if kind == "status":
        try:
            data = json.loads(payload)
        except ValueError:
            return
        if data.get("status") == "offline" and "lwt" in str(data.get("reason", "")):
            report_lwt(st, msg, data, t_rx)


def print_summary(st: State):
    print()
    print("-" * 72)
    print("RINGKASAN")
    print(f"  Total pesan diterima      : {st.total}")
    print(f"  Pesan berflag RETAINED    : {st.retained}")
    print(f"  Pesan berflag DUP         : {st.dup}")
    print(f"  Per jenis                 : {dict(st.by_kind)}")
    print(f"  SessionPresent (terakhir) : {st.session_present}")
    print(f"  Pesan <= {BURST_WINDOW_S:.0f} dtk setelah CONNACK (indikasi antrean offline): "
          f"{dict(st.burst) if st.burst else '0'}")
    print("  Untuk Tabel 3.2, catat jumlah 'telemetry' pada baris di atas.")
    print("-" * 72)


def main():
    a = parse_args()
    st = State(a)
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=a.client_id,
        clean_session=not a.persistent,
        protocol=mqtt.MQTTv311,
        userdata=st,
    )
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    print(f"Monitor MQTT  host={a.host}:{a.port}  client_id={a.client_id}")
    print(f"  topik={a.topic}  qos={a.qos}  persistent={a.persistent} "
          f"(clean_session={not a.persistent})")
    try:
        client.connect(a.host, a.port, keepalive=a.keepalive)
    except OSError as e:
        print(f"GAGAL konek ke broker: {e}\nPastikan 'docker compose up' sedang berjalan.")
        sys.exit(1)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print(f"\n[{now_str()}] Ctrl+C -> mengirim DISCONNECT sopan (sesi persistent tetap disimpan broker)")
    finally:
        try:
            client.disconnect()
            time.sleep(0.2)
        except Exception:
            pass
        print_summary(st)
        st.close()


if __name__ == "__main__":
    main()
