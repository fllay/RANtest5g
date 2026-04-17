# 5G Testbed Automation Context

This document is intended for AI agents (Claude, ChatGPT, etc.) working on this repository to quickly understand the project architecture, historical design decisions, and current testing methodology.

## 1. Physical Architecture
The testbed evaluates 5G network performance using the following hardware:

- **Core PC (Jump Host & Server):** IP `192.168.68.30`
  - Acts as the SSH Jump Host for reaching the Raspberry Pi.
  - Hosts the `iperf3` server daemon (`iperf3 -s`) for throughput measurements.
  - Hosts `nginx` to serve dummy payloads (`1mb.dat`, `10mb.dat`) for HTTP application load testing.
- **Raspberry Pi 5 (5G Node / UE):** IP `10.45.0.4`
  - Acts as the User Equipment (UE). Uses a Waveshare 5G hat (or similar) over the `wwan0` interface.
  - Reached via SSH ProxyJump through the Core PC.
  - Runs the client tools (`iperf3`, `ping`, `ab`/apache2-utils) to generate traffic towards the Core PC through the 5G carrier network.

## 2. Design Decisions & Pivot from OTG

Originally, the project attempted to use the **Magna Open Traffic Generator (OTG)** and the `snappi` traffic API. 
**Why it was abandoned:**
- Magna strictly generates Layer 3 raw IP packets (`ip-proto-0`).
- Commercial 5G carriers block or drop raw IP packets without standard Layer 4 headers (TCP/UDP) due to NAT and firewall policies.
- Attempting to force Magna to use UDP headers required brittle source-code patches.
- **Conclusion:** We pivoted to standard Layer 4/7 tools (`iperf3`, `ping`, `ab`) which naturally traverse 5G NAT/firewalls and provide richer protocol-level metrics (e.g., TCP retransmissions, Application HTTP latency).

## 3. Key Components & Scripts

### `get_metrics_api.py`
The primary diagnostic Python script executed on the user's local machine (e.g., macOS workspace).
- Orchestrates a series of network tests over SSH.
- **Latency & Jitter:** Uses `ping -c 20 -i 0.2` to grab `avg` (latency) and `mdev` (jitter).
- **Throughput:** Uses `iperf3 -c 192.168.68.30 -t 10` for Uplink, and adds `-R` for Downlink.
- Outputs a clean console report. 
- *Note:* The `iperf3` UDP jitter test is currently disabled because the specific 5G carrier aggressively drops continuous UDP data blasts. `ping mdev` is used as the jitter proxy.

### `playbook.yaml` (Ansible)
Deploys the necessary testing infrastructure.
- **`core_pc` group:** Installs `nginx` and generates dummy `.dat` payload files in `/var/www/html/` using `dd`.
- **`pis` group:** Installs `apache2-utils` (provides `ab` for HTTP load generation). Deploys Docker and previously deployed the OTG engine.

### `echo_server.py` and `test.py` 
- **DEPRECATED**. These were part of the Magna/OTG testing suite. They remain in the repo for reference but are heavily superseded by `get_metrics_api.py` and native `iperf3`.

## 4. How to run tests
1. Ensure the Core PC is running `iperf3 -s` in the background.
2. Run standard network test:
   `python3 get_metrics_api.py`
3. Run Application Layer (Web Surfing) test manually:
   SSH into the Pi: `ssh -J pi@192.168.68.30 pi@10.45.0.4`
   Run Apache Bench: `ab -n 1000 -c 50 http://192.168.68.30/1mb.dat`

## 5. Next Steps / Potential Future Work
- Parsing the `ab` output into `get_metrics_api.py` to give application-layer latency statistics (Time to First Byte, Request duration).
- Converting the console-based metrics report into a CSV or timeseries database (InfluxDB) for long-duration network stability monitoring.
