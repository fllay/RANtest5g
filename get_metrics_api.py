import subprocess
import json
import re

import argparse

# Global Jump Host and Core PC settings
JUMP_HOST    = "192.168.68.30"
JUMP_USER    = "pi"
IPERF_SERVER = "192.168.68.30"
DURATION     = 10
PING_COUNT   = 20

# UE Registry
UES = {
    "pi1": {"ip": "10.45.0.4", "user": "pi", "port": 22},
    "s55_ue": {"ip": "10.45.0.2", "user": "android", "port": 8022}
}

TARGET_IP = ""
TARGET_USER = ""
TARGET_PORT = 22

def ssh(cmd):
    """Run a command on the selected UE via SSH Jump Host."""
    port_arg = f"-p {TARGET_PORT} " if TARGET_PORT != 22 else ""
    full = f'ssh {port_arg}-J {JUMP_USER}@{JUMP_HOST} {TARGET_USER}@{TARGET_IP} "{cmd}"'
    return subprocess.check_output(full, shell=True, stderr=subprocess.DEVNULL).decode()

def run_latency_test():
    print(f"Running ping latency test ({PING_COUNT} packets)...")
    try:
        out = ssh(f"ping -c {PING_COUNT} -i 0.2 {IPERF_SERVER}")
        # Parse: min/avg/max/mdev = 10.1/12.5/20.3/2.1 ms
        match = re.search(r'(\d+\.?\d+)/(\d+\.?\d+)/(\d+\.?\d+)/(\d+\.?\d+)', out)
        loss_match = re.search(r'(\d+)% packet loss', out)
        if match:
            rtt_min, rtt_avg, rtt_max, rtt_mdev = match.groups()
            loss = loss_match.group(1) if loss_match else "?"
            return {
                "rtt_min_ms":  float(rtt_min),
                "rtt_avg_ms":  float(rtt_avg),
                "rtt_max_ms":  float(rtt_max),
                "rtt_mdev_ms": float(rtt_mdev),
                "packet_loss": loss + "%"
            }
    except Exception as e:
        print(f"  Ping error: {e}")
    return None

def run_throughput_test():
    def iperf_run(label, extra_flags=""):
        print(f"Running iperf3 {label} ({DURATION}s)...")
        cmd = f"iperf3 -c {IPERF_SERVER} -t {DURATION} {extra_flags} -J"
        try:
            raw = ssh(cmd)
            result = json.loads(raw)
            end = result.get("end", {})
            sent = end.get("sum_sent", {})
            recv = end.get("sum_received", {})
            def mbps(bps): return round(bps / 1_000_000, 2)
            # Throughput is on the sender side
            return {
                "mbps":        mbps(sent.get("bits_per_second", 0)),
                "retransmits": sent.get("retransmits", 0),
            }
        except Exception as e:
            print(f"  iperf3 error: {e}")
            return None

    ul = iperf_run("uplink   (Pi → Core)")
    dl = iperf_run("downlink (Core → Pi)", "-R")
    return ul, dl

def run_jitter_test():
    print(f"Running iperf3 UDP jitter test ({DURATION}s)...")
    cmd = f"iperf3 -c {IPERF_SERVER} -u -b 10M -t {DURATION} -J"
    try:
        port_arg = f"-p {TARGET_PORT} " if TARGET_PORT != 22 else ""
        full_cmd = f'ssh {port_arg}-J {JUMP_USER}@{JUMP_HOST} {TARGET_USER}@{TARGET_IP} "{cmd}"'
        raw = subprocess.check_output(full_cmd, shell=True, stderr=subprocess.PIPE).decode()
        result = json.loads(raw)
        end = result.get("end", {})
        streams = end.get("streams", [])
        # Search through all streams for UDP statistics
        for s in streams:
            udp = s.get("udp", s.get("sender", s.get("receiver", {})))
            if "jitter_ms" in udp:
                return {
                    "jitter_ms":    round(udp.get("jitter_ms", 0), 3),
                    "lost_packets": udp.get("lost_packets", 0),
                    "lost_percent": round(udp.get("lost_percent", 0), 2),
                }
        # Fallback: try sum in end directly
        for key in ["sum", "sum_sent", "sum_received"]:
            s = end.get(key, {})
            if "jitter_ms" in s:
                return {
                    "jitter_ms":    round(s.get("jitter_ms", 0), 3),
                    "lost_packets": s.get("lost_packets", 0),
                    "lost_percent": round(s.get("lost_percent", 0), 2),
                }
        print(f"  UDP jitter: JSON keys found: {list(end.keys())}")
    except subprocess.CalledProcessError as e:
        print(f"  UDP jitter error: {e.stderr.decode().strip()}")
    except Exception as e:
        print(f"  UDP jitter error: {e}")
    return None

def print_report(lat, ul, dl, jitter):
    print("\n" + "=" * 52)
    print(f"  5G TESTBED REPORT — UE ({TARGET_IP}) → Core ({IPERF_SERVER})")
    print("=" * 52)

    print("\n📡 LATENCY (ping ICMP RTT)")
    print("-" * 40)
    if lat:
        print(f"  Min:          {lat['rtt_min_ms']} ms")
        print(f"  Avg:          {lat['rtt_avg_ms']} ms")
        print(f"  Max:          {lat['rtt_max_ms']} ms")
        print(f"  Jitter(mdev): {lat['rtt_mdev_ms']} ms")
        print(f"  Packet Loss:  {lat['packet_loss']}")
    else:
        print("  Not available")

    print("\n🚀 THROUGHPUT (iperf3 TCP)")
    print("-" * 40)
    if ul:
        print(f"  Uplink   (Pi → Core): {ul['mbps']} Mbps  (retransmits: {ul['retransmits']})")
    else:
        print("  Uplink: Not available (is iperf3 -s running on Core PC?)")
    if dl:
        print(f"  Downlink (Core → Pi): {dl['mbps']} Mbps  (retransmits: {dl['retransmits']})")
    else:
        print("  Downlink: Not available")

    print("\n📶 JITTER")
    print("-" * 40)
    if jitter:
        print(f"  UDP Jitter:   {jitter['jitter_ms']} ms  (iperf3)")
        print(f"  Lost Packets: {jitter['lost_packets']}  ({jitter['lost_percent']}%)")
    elif lat:
        print(f"  Ping mdev:    {lat['rtt_mdev_ms']} ms  (ICMP, ≈ jitter)")
        print(f"  (UDP iperf3 test unavailable — using ping mdev as jitter proxy)")
    else:
        print("  Not available")

    print("\n" + "=" * 52)

if __name__ == "__main__":
    import time
    
    parser = argparse.ArgumentParser(description="5G Testbed Metrics Gatherer")
    parser.add_argument("--ue", choices=list(UES.keys()), help="Specify the UE to test")
    args = parser.parse_args()

    selected_ue = args.ue
    if not selected_ue:
        print("Available UEs:")
        ue_names = list(UES.keys())
        for idx, name in enumerate(ue_names):
            print(f"{idx+1}. {name} ({UES[name]['ip']})")
        
        choice = input(f"Select UE [1-{len(ue_names)}]: ").strip()
        try:
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(ue_names):
                selected_ue = ue_names[choice_idx]
            else:
                print("Invalid selection.")
                exit(1)
        except ValueError:
            print("Invalid input.")
            exit(1)

    print(f"\n--- Selected UE: {selected_ue} ---")
    TARGET_IP = UES[selected_ue]["ip"]
    TARGET_USER = UES[selected_ue]["user"]
    TARGET_PORT = UES[selected_ue]["port"]

    lat    = run_latency_test()
    time.sleep(2)
    ul, dl = run_throughput_test()
    # Note: iperf3 UDP is blocked by 5G carrier — jitter comes from ping mdev above
    print_report(lat, ul, dl, jitter=None)
