# 5G Automated Testing Framework

This repository automates real-world 5G network performance testing using typical user equipment (UE). The framework evaluates throughput, latency, and simulated application loads securely across Carrier NATs and firewalls.

## 🔗 Architecture Graph

The architecture orchestrates traffic generation natively on standard User Equipment (UEs) rather than relying on raw packet generation (like Magna/OTG) which is often blocked by 5G carriers.

```mermaid
graph TD
    subgraph "Local Station (Mac)"
        A[get_metrics_api.py]
        B[SSH Client]
    end

    subgraph "Jump Host / Core Server (192.168.68.30)"
        C[SSH Daemon]
        D[iperf3 server]
        E[Docker Nginx :80]
    end

    subgraph "Traffic Node / 5G UE (Raspberry Pi or Android)"
        F[SSH Daemon]
        G1[ping]
        G2[iperf3 client]
        G3[apache bench - ab]
        H[Interface: 5G Cellular]
    end

    subgraph "Carrier"
        I((5G Mobile Network))
    end

    %% Logical Connections
    A -- "Orchestrates tests" --> B
    B -- "ProxyJump" --> C
    C -- "SSH Tunnel" --> F
    
    %% Tool execution
    F --> G1
    F --> G2
    F --> G3
    
    %% Traffic flows
    G1 -- "ICMP" --> H
    G2 -- "TCP Stream" --> H
    G3 -- "HTTP Requests" --> H
    
    %% Network transit
    H <--> I
    I <--> D
    I <--> E
```

---

## 🚀 Automated Deployment (Ansible)

This repository includes a fully functional Ansible playbook (`playbook.yaml`) to automate the deployment of the test infrastructure across all nodes.

### 1. Configure the Inventory
The `inventory.yaml` file defines the IP addresses and SSH proxies for your nodes:
- `core_pc`: The primary server acting as the traffic sink and jump host.
- `pis`: A group of 5G UEs (Raspberry Pis, or Android devices running Termux).

If you swap the Raspberry Pi for an Android phone, simply update the `ansible_host` under the `pi1` node to point to the phone's IP address. Note that for Termux, you may need to specify `ansible_port: 8022`.

### 2. Run the Playbook
Run the playbook from your Mac to automatically install Docker, set up the Nginx test webserver, and distribute `iperf3` and HTTP testing tools (`ab`) to their respective targets:
```bash
ansible-playbook playbook.yaml -k -K
```
*(You will be prompted for your SSH password `-k`, and sudo password `-K`).*

---

## 🛠️ Performing Tests

### 1. Prerequisite: The Core PC
The Core PC acts as the traffic sink and jump host. Ensure the backend services are running:
1. **TCP Throughput Server**: Start `iperf3 -s` in a background screen or tmux session.
2. **HTTP Application Server**: Deploy the Nginx static server using Ansible (from this repo) which serves dummy payloads at `http://192.168.68.30/1mb.dat`.

### 2. Testing with Raspberry Pi 5
The Pi natively supports all required packages. Ansible (`playbook.yaml`) handles the setup automatically.

**Automated Python Testing:**
Run the orchestration script from your local Mac to capture Latency and Bidirectional Throughput:
```bash
python3 get_metrics_api.py
```

**Manual Concurrent Web Surfing:**
SSH into the Pi to simulate 50 users rapidly surfing standard 1MB static web assets:
```bash
ssh -J pi@192.168.68.30 pi@10.45.0.4
ab -n 1000 -c 50 http://192.168.68.30/1mb.dat
```

---

### 3. Testing with Commercial Android Smartphones
Android is an ideal UE node because it evaluates real commercial modem behaviors. We achieve execution parity with the Pi by utilizing **Termux**.

**Android Termux Setup:**
1. Install **Termux** on the Android device.
2. Open Termux and install the necessary networking stack:
   ```bash
   pkg update
   pkg install openssh iperf3 apache2
   ```
3. Set your SSH password and start the daemon:
   ```bash
   passwd
   sshd
   ```

**Executing Tests Against Android:**
Note that Termux `sshd` runs on port **8022** and dynamically assigns users (e.g., `u0_a123`). However, Termux accepts **any** login name as long as the password is correct!

To use `get_metrics_api.py` with your phone, simply update the variables at the top of the script:
```python
# Updated for Termux
TARGET_PI    = "10.45.0.5" # Your Android Phone's IP
USER         = "android"   # Can be literally any word
PORT         = 8022

# Update the SSH shell command in the script to include the custom port:
f'ssh -p {PORT} -J {USER}@{JUMP_HOST} {USER}@{TARGET_PI} "{cmd}"'
```

For manual web surfing over Android 5G:
```bash
ssh -J pi@192.168.68.30 android@10.45.0.5 -p 8022
ab -n 1000 -c 50 http://192.168.68.30/1mb.dat
```

---

## 📊 Example Test Outputs

### 1. Automated Python Script (`get_metrics_api.py`)
This script orchestrates `iperf3` and `ping` to generate a comprehensive 5G network performance report.

```text
====================================================
  5G TESTBED REPORT — Pi (10.45.0.4) → Core (192.168.68.30)
====================================================

📡 LATENCY (ping ICMP RTT)
----------------------------------------
  Min:          15.111 ms
  Avg:          30.28 ms
  Max:          40.902 ms
  Jitter(mdev): 6.655 ms
  Packet Loss:  0%

🚀 THROUGHPUT (iperf3 TCP)
----------------------------------------
  Uplink   (Pi → Core): 22.23 Mbps  (retransmits: 1)
  Downlink (Core → Pi): 108.31 Mbps  (retransmits: 938)

📶 JITTER
----------------------------------------
  Ping mdev:    6.655 ms  (ICMP, ≈ jitter)
  (UDP iperf3 test unavailable — using ping mdev as jitter proxy)
====================================================
```

### 2. Application Layer Load Testing (`ab`)
This example simulates 50 concurrent users aggressively requesting a static 1MB generic payload over the 5G network.

```text
Server Software:        nginx/1.24.0
Server Hostname:        192.168.68.30
Server Port:            80

Document Path:          /1mb.dat
Document Length:        1048576 bytes

Concurrency Level:      50
Time taken for tests:   83.799 seconds
Complete requests:      1000
Failed requests:        0
Total transferred:      1048840000 bytes
Requests per second:    11.93 [#/sec] (mean)
Time per request:       4189.937 [ms] (mean)
Transfer rate:          12222.83 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:       15  341 134.7    350    1355
Processing:  1450 3762 1457.2   3310    9516
Waiting:       29  329 122.1    330    1233
Total:       1761 4103 1440.8   3710    9898
```
