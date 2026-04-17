#!/usr/bin/env python3
"""
Raw IP Echo Server for 5G Loopback Testing.
Uses AF_PACKET to capture frames at Ethernet level (works with any IP protocol).
Reflects packets from the Pi back to it through the 5G core Docker network.
Must be run as root: sudo python3 echo_server.py
"""
import socket
import struct
import sys

PI_IP = "10.45.0.4"
ETH_P_IP = 0x0800  # IPv4 EtherType


def parse_ip_header(ip_data):
    """Parse IP header, return (src_ip_str, dst_ip_str)."""
    src = socket.inet_ntoa(ip_data[12:16])
    dst = socket.inet_ntoa(ip_data[16:20])
    return src, dst


def reflect_packet(ip_data, send_sock):
    """Swap src/dst IPs and send the packet back."""
    pkt = bytearray(ip_data)
    # Swap source and destination IP
    pkt[12:16], pkt[16:20] = ip_data[16:20], ip_data[12:16]
    # Zero IP checksum — kernel will recompute it
    pkt[10:12] = b'\x00\x00'
    send_sock.sendto(bytes(pkt), (PI_IP, 0))


def run_echo_server():
    print("Starting Raw IP Echo Server (AF_PACKET)...")
    print(f"Reflecting all IPv4 packets from {PI_IP} back to sender.")
    print("Press Ctrl+C to stop.\n")

    try:
        # AF_PACKET captures at Ethernet level — works with ANY IP protocol (0, UDP, TCP, etc.)
        recv_sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETH_P_IP))
        # Raw send socket — we provide the IP header (IP_HDRINCL)
        send_sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_RAW)
        send_sock.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
    except PermissionError:
        print("ERROR: This script requires root privileges.")
        print("Please run with: sudo python3 echo_server.py")
        sys.exit(1)

    packets_reflected = 0
    try:
        while True:
            # Receive full Ethernet frame
            frame, _ = recv_sock.recvfrom(65535)

            # Ethernet header is 14 bytes — skip it to get the IP packet
            if len(frame) < 34:
                continue

            ip_data = frame[14:]
            src_ip, _ = parse_ip_header(ip_data)
            protocol = ip_data[9]  # IP protocol field (byte 9 of IP header)

            # ONLY reflect Magna's raw packets (ip-proto-0)
            # This explicitly skips TCP (6), UDP (17), ICMP (1) etc.
            # so we never accidentally reflect SSH traffic and kill the tunnel.
            if src_ip == PI_IP and protocol == 0:
                reflect_packet(ip_data, send_sock)
                packets_reflected += 1
                if packets_reflected % 100 == 0:
                    print(f"Reflected {packets_reflected} packets to {PI_IP}...")

    except KeyboardInterrupt:
        print(f"\nStopped. Total packets reflected: {packets_reflected}")
    finally:
        recv_sock.close()
        send_sock.close()


if __name__ == "__main__":
    run_echo_server()
