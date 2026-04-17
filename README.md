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
