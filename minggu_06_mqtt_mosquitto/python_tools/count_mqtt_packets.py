#!/usr/bin/env python3
"""
count_mqtt_packets.py — Hitung paket kontrol MQTT dari log Mosquitto (Tabel 3.1)

Cara pakai:
  docker compose logs --no-log-prefix mosquitto > logs/qos1.log
  python3 python_tools/count_mqtt_packets.py logs/qos1.log --client sim01 --messages 5

  # atau lewat pipe:
  docker compose logs --no-log-prefix mosquitto | python3 python_tools/count_mqtt_packets.py --client sim01

Tips: sebelum tiap eksperimen QoS, tandai awal log (mis. catat jam) atau restart broker
(docker compose restart mosquitto) supaya log tiap QoS terpisah dan bersih.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict

PATTERN = re.compile(
    r"(Received|Sending)\s+(PUBLISH|PUBACK|PUBREC|PUBREL|PUBCOMP|PINGREQ|PINGRESP)\s+(?:from|to)\s+(\S+)"
)
ORDER = ["PUBLISH", "PUBACK", "PUBREC", "PUBREL", "PUBCOMP", "PINGREQ", "PINGRESP"]


def read_text(path):
    raw = sys.stdin.buffer.read() if path in (None, "-") else open(path, "rb").read()
    # PowerShell 5 ('>') menyimpan UTF-16; tangani juga
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


def main():
    p = argparse.ArgumentParser(description="Hitung paket kontrol MQTT dari log Mosquitto")
    p.add_argument("logfile", nargs="?", default="-", help="berkas log (default: stdin)")
    p.add_argument("--client", default="", help="filter: substring client id (mis. sim01)")
    p.add_argument("--messages", type=int, default=0,
                   help="jumlah pesan telemetry yang dikirim (untuk hitung paket per pesan)")
    a = p.parse_args()

    counts = defaultdict(Counter)  # client -> {(arah, tipe): n}
    for line in read_text(a.logfile).splitlines():
        m = PATTERN.search(line)
        if not m:
            continue
        direction, ptype, client = m.groups()
        if a.client and a.client not in client:
            continue
        counts[client][(direction, ptype)] += 1

    if not counts:
        print("Tidak ada paket yang cocok. Pastikan broker memakai log_type all dan filter --client benar.")
        sys.exit(1)

    for client, c in sorted(counts.items()):
        print(f"\nClient: {client}")
        print(f"  {'Paket':<10}{'Diterima broker':>18}{'Dikirim broker':>18}")
        for t in ORDER:
            rx, tx = c.get(("Received", t), 0), c.get(("Sending", t), 0)
            if rx or tx:
                print(f"  {t:<10}{rx:>18}{tx:>18}")
        # paket kontrol = semua selain PUBLISH, PINGREQ, PINGRESP
        ctrl = sum(n for (d, t), n in c.items() if t in ("PUBACK", "PUBREC", "PUBREL", "PUBCOMP"))
        print(f"  Total paket kontrol handshake (PUBACK+PUBREC+PUBREL+PUBCOMP): {ctrl}")
        if a.messages:
            print(f"  Paket kontrol per pesan: {ctrl / a.messages:.2f} (dari {a.messages} pesan)")


if __name__ == "__main__":
    main()
