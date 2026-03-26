#!/usr/bin/env python3
"""PIMSLO WiFi service — runs on boot.

1. Wait 10 seconds for system to stabilize
2. Try connecting to saved networks for 30 seconds
3. If no connection: start AP + captive portal
4. When user connects via portal, stop AP and stay connected
"""
import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wifi.wifi_manager import (
    try_saved_networks, start_ap, stop_ap, is_connected,
    get_current_ssid, get_ip_address, is_ap_running
)
from wifi.captive_portal import run_portal


def main():
    print("(wifi_service) Starting PIMSLO WiFi service")
    time.sleep(10)  # Wait for system to stabilize

    # Step 1: Try saved networks
    print("(wifi_service) Trying saved networks...")
    if try_saved_networks(timeout=30):
        ssid = get_current_ssid()
        ip = get_ip_address()
        print(f"(wifi_service) Connected to '{ssid}' ({ip})")
        # Monitor connection — if it drops, restart AP
        while True:
            time.sleep(30)
            if not is_connected():
                print("(wifi_service) Connection lost, restarting AP...")
                break
        # Fall through to AP mode

    # Step 2: Start AP + captive portal
    print("(wifi_service) No saved network found, starting AP...")
    start_ap()

    # Start captive portal in a thread
    portal_thread = threading.Thread(target=run_portal, daemon=True)
    portal_thread.start()
    print("(wifi_service) Captive portal running on http://10.3.141.1/")

    # Step 3: Monitor — if user connects via portal, the portal handles it
    # The portal calls connect_to_network() which stops the AP
    while True:
        time.sleep(10)
        if is_connected() and not is_ap_running():
            ssid = get_current_ssid()
            ip = get_ip_address()
            print(f"(wifi_service) Now connected to '{ssid}' ({ip})")
            # Keep monitoring
            while is_connected():
                time.sleep(30)
            print("(wifi_service) Connection lost, restarting AP...")
            start_ap()
            if not portal_thread.is_alive():
                portal_thread = threading.Thread(target=run_portal, daemon=True)
                portal_thread.start()


if __name__ == '__main__':
    main()
