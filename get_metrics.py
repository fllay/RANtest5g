from pygnmi.client import gNMIclient
import json

# Magna gNMI connection details (via SSH tunnel)
host = 'localhost'
port = 50051
# Magna uses self-signed certs. For pygnmi, we'll try to connect securely
# but without strict validation if possible, or using insecure mode.
# Note: Magna requires TLS if certfile/keyfile are provided.

def get_magna_metrics(flow_name='f1'):
    target = (host, port)
    
    # Paths for flow statistics in OTG YANG model
    paths = [
        f'/flows/flow[name={flow_name}]/state/counters/out-pkts',
        f'/flows/flow[name={flow_name}]/state/counters/in-pkts'
    ]

    print(f"Connecting to Magna gNMI at {host}:{port}...")
    
    # We use ssl=True because Magna is configured with certificates.
    try:
        # Note: If this still fails, it may be due to the self-signed cert.
        # pygnmi usually allows connecting to self-signed certs with ssl=True.
        with gNMIclient(target=target, ssl=True) as gc:
            print(f"Fetching metrics for flow: {flow_name}...")
            result = gc.get(path=paths)
            
            # (Parse results...)
            sent = 0
            received = 0
            
            for notification in result.get('notification', []):
                for update in notification.get('update', []):
                    path_str = str(update.get('path', ''))
                    val = update.get('val')
                    if 'out-pkts' in path_str: sent = val
                    elif 'in-pkts' in path_str: received = val

            print("\n" + "="*40)
            print(f"{'METRIC':<20} {'VALUE':<15}")
            print("-" * 40)
            print(f"{'Frames Sent':<20} {sent:<15}")
            print(f"{'Frames Received':<20} {received:<15}")
            
            loss = 0
            if sent and int(sent) > 0:
                loss = ((int(sent) - int(received)) / int(sent)) * 100
            print(f"{'Loss Percentage':<20} {loss:<15.2f}%")
            print("="*40)

    except Exception as e:
        import traceback
        print("\n--- Detailed Error Info ---")
        traceback.print_exc()
        print("----------------------------\n")
        print(f"Error connecting to gNMI: {e}")
        print("\nTip: Ensure your SSH tunnel includes -L 50051:localhost:50051")

if __name__ == "__main__":
    # Matches the flow name 'f1' used in the updated test.py
    get_magna_metrics('f1')
