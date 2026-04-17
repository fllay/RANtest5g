import snappi

# 1. Initialize with gRPC transport
api = snappi.api(location='localhost:40051', transport='grpc')
config = api.config()

# 2. Configure a port
port1 = config.ports.add(name='p1', location='wwan0')

# 3. Create a device (MANDATORY for Magna port resolution)
dev1 = config.devices.add(name='d1')
eth1 = dev1.ethernets.add(name='eth1')
eth1.connection.port_name = port1.name
eth1.mac = '00:00:00:00:00:01'
ipv4_1 = eth1.ipv4_addresses.add(name='ip1', address='10.0.0.10', gateway='10.0.0.1', prefix=24)

# 4. Configure the traffic flow
flow1 = config.flows.add(name='f1') # Using a simple flow name
flow1.tx_rx.port.tx_name = port1.name
flow1.tx_rx.port.rx_name = port1.name 

# 5. Define Packet Headers (DEDICATED ADD CALLS)
# This ensures no hidden default headers are added by Snappi
eth = flow1.packet.add().ethernet
eth.src.value = '00:00:00:00:00:01'
eth.dst.value = '00:00:00:00:00:02'

ipv4 = flow1.packet.add().ipv4
ipv4.src.value = '10.45.0.4'
ipv4.dst.value = '192.168.68.30'
ipv4.version.value = 4

# 6. Set rate and duration
flow1.metrics.enable = True
flow1.size.fixed = 128
flow1.rate.pps = 1000  
flow1.duration.fixed_packets.packets = 10000 

# 7. Debug: Print the JSON before sending
print("Serialized Config:\n", config.serialize(encoding='json'))

# 8. Push and Start
print("Pushing config...")
api.set_config(config)

print("Starting traffic...")
cs = api.control_state()
cs.traffic.flow_transmit.state = cs.traffic.flow_transmit.START
api.set_control_state(cs)

print("Traffic started successfully! Polling metrics...")

import time

# Poll metrics on the SAME API connection while traffic runs
for _ in range(12):  # poll for up to 12 seconds
    time.sleep(1)
    try:
        req = api.metrics_request()
        req.flow.flow_names = ['f1']
        metrics = api.get_metrics(req)
        for m in metrics.flow_metrics:
            loss = 0
            if m.frames_tx > 0:
                loss = ((m.frames_tx - m.frames_rx) / m.frames_tx) * 100
            print(f"  Sent: {m.frames_tx:<8} Received: {m.frames_rx:<8} Loss: {loss:.1f}%")
            if m.transmit == 'stopped':
                print("Flow completed.")
                break
    except Exception as e:
        print(f"  Metrics error: {e}")
        break
