import subprocess
import re

# Connection details
JUMP_HOST = "192.168.68.30"
TARGET_PI = "10.45.0.4"
USER = "pi"

def get_remote_metrics():
    # Command to run on the Pi via Jump Host to get current flow line
    # We look for lines like: "generating flow f1: sent 1000 packets (total: 5000) in ..."
    # or similar status lines.
    
    ssh_cmd = f"ssh -J {USER}@{JUMP_HOST} {USER}@{TARGET_PI} 'sudo journalctl -u magna -n 100 --no-pager'"
    
    print(f"Connecting to Pi via Jump Host to read Magna logs...")
    try:
        result = subprocess.check_output(ssh_cmd, shell=True).decode('utf-8')
        
        # Look for the last mention of traffic generation
        # Magna logs look like: "... generated flow f1: 1000 sent, 0 received ..."
        # Or let's just look for any line with "flow" and digits
        
        # Filter for lines that actually have numbers in them
        flow_lines = [l for l in result.split('\n') if ('sent' in l.lower() or 'total:' in l.lower()) and 'f1' in l]
        
        if not flow_lines:
            print("Traffic is starting up. Please wait 5 seconds and try again!")
            return

        # Pick the last most informative line
        last_line = flow_lines[-1]
        print(f"Latest Stats Log: {last_line}")

        # Regex for different possible Magna log formats
        # Handles: "sent 1000 packets (total: 5000)" or "1000 sent, 1000 received"
        sent_match = re.search(r'(?:total:\s*|sent\s*)(\d+)', last_line, re.IGNORECASE)
        recv_match = re.search(r'received\s*(\d+)', last_line, re.IGNORECASE)
        
        s_val = sent_match.group(1) if sent_match else "0"
        r_val = recv_match.group(1) if recv_match else "0"

        print("\n" + "="*40)
        print(f"{'METRIC':<20} {'VALUE':<15}")
        print("-" * 40)
        print(f"{'Frames Sent':<20} {s_val:<15}")
        print(f"{'Frames Received':<20} {r_val:<15}")
        print("="*40)
        print("\nTip: This data is pulled directly from the Pi's real-time logs.")

    except Exception as e:
        print(f"Error reading logs via SSH: {e}")

if __name__ == "__main__":
    get_remote_metrics()
