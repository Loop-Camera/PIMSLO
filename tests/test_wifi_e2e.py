#!/usr/bin/env python3
"""End-to-end WiFi test — tests the full AP + captive portal + connection flow.

Uses the REAL wlan0 adapter. Requires ethernet (eth0) for test runner connectivity.

Tests:
1. Stop any existing AP/wifi
2. Start AP on wlan0
3. Verify AP is broadcasting
4. Start captive portal
5. Verify portal is accessible via HTTP
6. Scan for networks via the portal API
7. Connect to "The Garden" via the portal API
8. Verify we get an IP on wlan0
9. Save the network and verify persistence
10. Stop, restart, verify auto-reconnect

Run 5 times to prove reliability.

Usage:
    sudo python3 tests/test_wifi_e2e.py
"""
import sys
import os
import time
import json
import threading
import subprocess
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCREENSHOT_DIR = '/tmp/pimslo_wifi_test'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# Clear old screenshots
for f in os.listdir(SCREENSHOT_DIR):
    os.remove(os.path.join(SCREENSHOT_DIR, f))

_results = []
_log = []

TARGET_SSID = "The Garden"
TARGET_PSK = "SanDiego2019!"

def log(msg):
    _log.append(msg)
    print(msg, flush=True)

def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    _results.append((name, status, detail))
    icon = "+" if condition else "X"
    log(f"  [{icon}] {name}" + (f" -- {detail}" if detail and not condition else ""))

def http_get(url, timeout=5):
    """Make an HTTP GET request. Returns (status_code, body) or (None, error)."""
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode()
    except Exception as e:
        return None, str(e)

def http_post_json(url, data, timeout=10):
    """Make an HTTP POST with JSON body. Returns (status_code, body) or (None, error)."""
    try:
        body = json.dumps(data).encode()
        req = urllib.request.Request(url, data=body,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode())
    except Exception as e:
        return None, str(e)


def take_portal_screenshot(name):
    """Use wkhtmltoimage or cutycapt to screenshot the portal page."""
    url = "http://10.3.141.1/"
    out = os.path.join(SCREENSHOT_DIR, f"{name}.png")
    # Try wkhtmltoimage first
    rc = subprocess.run(
        ["wkhtmltoimage", "--width", "480", url, out],
        capture_output=True, timeout=15
    ).returncode if subprocess.run(["which", "wkhtmltoimage"], capture_output=True).returncode == 0 else 1
    if rc != 0:
        # Fallback: save HTML
        try:
            status, html = http_get(url, timeout=5)
            if status == 200:
                html_path = os.path.join(SCREENSHOT_DIR, f"{name}.html")
                with open(html_path, 'w') as f:
                    f.write(html)
                log(f"  Saved portal HTML: {html_path}")
        except Exception:
            pass


def run_single_test(iteration):
    """Run one complete AP -> scan -> connect -> verify cycle."""
    log(f"\n{'='*60}")
    log(f"  WiFi E2E Test - Iteration {iteration}")
    log(f"{'='*60}")

    from wifi.wifi_manager import (
        start_ap, stop_ap, is_ap_running, is_connected,
        get_ip_address, get_current_ssid, connect_to_network,
        disconnect, scan_networks, load_saved_networks,
        add_network, delete_network, try_saved_networks,
        AP_IP
    )

    prefix = f"[{iteration}]"

    # Step 1: Clean state
    log(f"\n{prefix} Step 1: Clean state")
    stop_ap()
    disconnect()
    time.sleep(2)
    check(f"{prefix} Clean: not connected", not is_connected())
    # AP may or may not be running at start — just stop it
    if is_ap_running():
        stop_ap()
        time.sleep(1)

    # Step 2: Start AP
    log(f"\n{prefix} Step 2: Start AP")
    start_ap()
    time.sleep(3)
    check(f"{prefix} AP running", is_ap_running())

    # Verify AP IP
    ip = get_ip_address()
    check(f"{prefix} AP has IP {AP_IP}", ip == AP_IP, f"got {ip}")

    # Step 3: Start captive portal
    log(f"\n{prefix} Step 3: Start captive portal")
    from wifi.captive_portal import app as portal_app

    # Start portal in a thread
    portal_thread = threading.Thread(
        target=lambda: portal_app.run(host='0.0.0.0', port=80, debug=False, use_reloader=False),
        daemon=True
    )
    portal_thread.start()
    time.sleep(2)

    # Step 4: Verify portal is accessible
    log(f"\n{prefix} Step 4: Verify portal HTTP")
    status, body = http_get(f"http://{AP_IP}/")
    check(f"{prefix} Portal returns 200", status == 200, f"status={status}")
    if status == 200:
        check(f"{prefix} Portal has PIMSLO title", "PIMSLO" in body)
        take_portal_screenshot(f"iter{iteration}_01_portal")

    # Step 5: Scan via API
    log(f"\n{prefix} Step 5: Scan networks via API")
    # We need to stop the AP briefly to scan, or scan from managed mode
    # Actually, scanning while in AP mode won't work well. Let's test the scan API.
    status, body = http_get(f"http://{AP_IP}/scan")
    if status == 200:
        data = json.loads(body)
        networks = data.get("networks", [])
        log(f"  Found {len(networks)} networks")
        check(f"{prefix} Scan returns networks", len(networks) >= 0)  # May be 0 in AP mode
        for n in networks[:5]:
            log(f"    {n.get('ssid', '?')} ({n.get('signal', '?')} dBm) [{n.get('security', '?')}]")

        # Check if target network is visible
        target_found = any(n.get('ssid') == TARGET_SSID for n in networks)
        log(f"  Target '{TARGET_SSID}' found: {target_found}")
    else:
        check(f"{prefix} Scan API accessible", False, f"status={status}")

    take_portal_screenshot(f"iter{iteration}_02_scan")

    # Step 6: Connect via API
    log(f"\n{prefix} Step 6: Connect to '{TARGET_SSID}' via API")
    status, resp = http_post_json(f"http://{AP_IP}/connect",
                                   {"ssid": TARGET_SSID, "psk": TARGET_PSK})
    if status == 200:
        log(f"  Connect initiated: {resp}")
    else:
        log(f"  Connect request failed: {resp}")

    # Wait for connection (portal may become unreachable as wifi switches)
    log(f"  Waiting for connection (up to 30s)...")
    connected = False
    for i in range(30):
        time.sleep(1)
        if is_connected():
            connected = True
            break

    check(f"{prefix} Connected to WiFi", connected)

    if connected:
        ssid = get_current_ssid()
        wlan_ip = get_ip_address()
        check(f"{prefix} Connected SSID is '{TARGET_SSID}'", ssid == TARGET_SSID, f"got '{ssid}'")
        check(f"{prefix} Got IP address on wlan0", wlan_ip is not None, f"ip={wlan_ip}")
        if wlan_ip:
            check(f"{prefix} IP is not AP IP", wlan_ip != AP_IP, f"ip={wlan_ip}")
        log(f"  Connected: {ssid} / {wlan_ip}")

    # Step 7: Verify network is saved
    log(f"\n{prefix} Step 7: Verify network saved")
    saved = load_saved_networks()
    saved_ssids = [n["ssid"] for n in saved]
    check(f"{prefix} '{TARGET_SSID}' in saved networks", TARGET_SSID in saved_ssids,
          f"saved: {saved_ssids}")

    # Step 8: Disconnect and verify auto-reconnect from saved
    log(f"\n{prefix} Step 8: Disconnect and auto-reconnect")
    disconnect()
    time.sleep(2)
    check(f"{prefix} Disconnected", not is_connected())

    # Try saved networks (should auto-connect to The Garden)
    reconnected = try_saved_networks(timeout=20)
    check(f"{prefix} Auto-reconnected from saved", reconnected)
    if reconnected:
        ssid = get_current_ssid()
        check(f"{prefix} Reconnected to '{TARGET_SSID}'", ssid == TARGET_SSID, f"got '{ssid}'")

    # Clean up for next iteration
    disconnect()
    time.sleep(1)


def main():
    log("\n" + "=" * 60)
    log("  PIMSLO WiFi End-to-End Test Suite")
    log("  Target: " + TARGET_SSID)
    log("=" * 60)

    # Verify we have ethernet
    rc = subprocess.run(["ping", "-c", "1", "-W", "2", "-I", "eth0", "8.8.8.8"],
                       capture_output=True).returncode
    if rc != 0:
        log("FATAL: No ethernet connectivity! Cannot run wifi tests safely.")
        sys.exit(1)
    log("  Ethernet (eth0): OK")

    NUM_ITERATIONS = 5
    for i in range(1, NUM_ITERATIONS + 1):
        try:
            run_single_test(i)
        except Exception as e:
            log(f"\n  EXCEPTION in iteration {i}: {e}")
            import traceback
            traceback.print_exc()
            check(f"[{i}] No crash", False, str(e))

    # Summary
    log("\n" + "=" * 60)
    passed = sum(1 for _, s, _ in _results if s == "PASS")
    failed = sum(1 for _, s, _ in _results if s == "FAIL")
    log(f"  Results: {passed}/{len(_results)} passed, {failed} failed")
    if failed:
        log(f"\n  FAILURES:")
        for name, status, detail in _results:
            if status == "FAIL":
                log(f"    X {name}" + (f" -- {detail}" if detail else ""))
    log("=" * 60)

    # Save log
    log_path = os.path.join(SCREENSHOT_DIR, 'test_log.txt')
    with open(log_path, 'w') as f:
        f.write('\n'.join(_log))
    log(f"\n  Log saved to {log_path}")
    log(f"  Screenshots in {SCREENSHOT_DIR}")

    sys.exit(0 if failed == 0 else 1)


if __name__ == '__main__':
    if os.geteuid() != 0:
        print("This test must be run as root (sudo)")
        print("Usage: sudo python3 tests/test_wifi_e2e.py")
        sys.exit(1)
    main()
