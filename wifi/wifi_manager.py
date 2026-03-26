"""WiFi manager — scan, connect, save/delete networks, start/stop AP.

Uses wpa_supplicant for client connections and hostapd + dnsmasq for AP mode.
Saved networks persist in /home/pi/.config/PIMSLO/wifi_networks.json.
"""
import os
import json
import subprocess
import time
import re

NETWORKS_FILE = "/home/pi/.config/PIMSLO/wifi_networks.json"
WPA_CONF = "/etc/wpa_supplicant/wpa_supplicant.conf"
HOSTAPD_CONF = "/etc/hostapd/hostapd.conf"
DNSMASQ_CONF = "/etc/dnsmasq.d/pimslo-ap.conf"
INTERFACE = "wlan0"

# AP settings — same as existing PIMSLO AP
AP_SSID = "Pimslo"
AP_PASSWORD = "pimslo123"
AP_IP = "10.3.141.1"
AP_SUBNET = "255.255.255.0"
AP_DHCP_START = "10.3.141.50"
AP_DHCP_END = "10.3.141.150"
AP_CHANNEL = 6


def _run(cmd, check=False, timeout=30):
    """Run a shell command and return (returncode, stdout, stderr)."""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True,
                          text=True, timeout=timeout)
        if check and r.returncode != 0:
            raise RuntimeError(f"Command failed: {cmd}\n{r.stderr}")
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"


# --- Saved Networks ---

def load_saved_networks():
    """Load saved wifi networks from JSON file."""
    try:
        os.makedirs(os.path.dirname(NETWORKS_FILE), exist_ok=True)
        if os.path.exists(NETWORKS_FILE):
            with open(NETWORKS_FILE) as f:
                return json.load(f)
    except Exception as e:
        print(f"(wifi) Error loading networks: {e}")
    return []


def save_networks(networks):
    """Save wifi networks list to JSON file."""
    try:
        os.makedirs(os.path.dirname(NETWORKS_FILE), exist_ok=True)
        with open(NETWORKS_FILE, 'w') as f:
            json.dump(networks, f, indent=2)
    except Exception as e:
        print(f"(wifi) Error saving networks: {e}")


def add_network(ssid, psk):
    """Add a network to saved networks (no duplicates)."""
    networks = load_saved_networks()
    # Remove existing entry for this SSID
    networks = [n for n in networks if n.get("ssid") != ssid]
    networks.append({"ssid": ssid, "psk": psk})
    save_networks(networks)
    print(f"(wifi) Saved network: {ssid}")


def delete_network(ssid):
    """Remove a network from saved networks."""
    networks = load_saved_networks()
    networks = [n for n in networks if n.get("ssid") != ssid]
    save_networks(networks)
    print(f"(wifi) Deleted network: {ssid}")


def get_saved_ssids():
    """Return list of saved SSIDs."""
    return [n["ssid"] for n in load_saved_networks() if "ssid" in n]


# --- WiFi Scanning ---

def scan_networks():
    """Scan for available WiFi networks. Returns list of dicts with ssid, signal, security."""
    # Make sure wlan0 is up and in managed mode
    _run(f"sudo ip link set {INTERFACE} up")
    time.sleep(0.5)

    # Use iw to scan
    rc, out, err = _run(f"sudo iw dev {INTERFACE} scan 2>/dev/null", timeout=15)
    if rc != 0:
        # Try wpa_cli scan as fallback
        _run(f"sudo wpa_cli -i {INTERFACE} scan", timeout=10)
        time.sleep(3)
        rc, out, err = _run(f"sudo wpa_cli -i {INTERFACE} scan_results", timeout=10)

    networks = []
    seen_ssids = set()

    if "SSID:" in out or "BSS " in out:
        # Parse iw scan output
        current = {}
        for line in out.split('\n'):
            line = line.strip()
            if line.startswith("BSS "):
                if current.get("ssid") and current["ssid"] not in seen_ssids:
                    networks.append(current)
                    seen_ssids.add(current["ssid"])
                current = {"signal": -100, "security": "Open"}
            elif line.startswith("SSID:"):
                ssid = line.split("SSID:", 1)[1].strip()
                if ssid:
                    current["ssid"] = ssid
            elif line.startswith("signal:"):
                try:
                    current["signal"] = float(line.split("signal:", 1)[1].split()[0])
                except (ValueError, IndexError):
                    pass
            elif "WPA" in line or "RSN" in line:
                current["security"] = "WPA2" if "RSN" in line else "WPA"
        if current.get("ssid") and current["ssid"] not in seen_ssids:
            networks.append(current)
    else:
        # Parse wpa_cli scan_results output
        for line in out.split('\n'):
            parts = line.split('\t')
            if len(parts) >= 5 and not line.startswith('bssid'):
                ssid = parts[4].strip()
                if ssid and ssid not in seen_ssids:
                    signal = -100
                    try:
                        signal = int(parts[2])
                    except (ValueError, IndexError):
                        pass
                    security = "WPA2" if "WPA2" in parts[3] else "WPA" if "WPA" in parts[3] else "Open"
                    networks.append({"ssid": ssid, "signal": signal, "security": security})
                    seen_ssids.add(ssid)

    # Sort by signal strength (strongest first)
    networks.sort(key=lambda n: n.get("signal", -100), reverse=True)
    return networks


# --- WiFi Connection ---

def _write_wpa_config(networks_to_add=None):
    """Write wpa_supplicant.conf with saved networks."""
    saved = load_saved_networks()
    if networks_to_add:
        for n in networks_to_add:
            if n["ssid"] not in [s["ssid"] for s in saved]:
                saved.append(n)

    config = 'ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\n'
    config += 'update_config=1\n'
    config += 'country=US\n\n'

    for net in saved:
        config += 'network={\n'
        config += f'    ssid="{net["ssid"]}"\n'
        if net.get("psk"):
            config += f'    psk="{net["psk"]}"\n'
            config += '    key_mgmt=WPA-PSK\n'
        else:
            config += '    key_mgmt=NONE\n'
        config += '}\n\n'

    _run(f"sudo bash -c 'cat > {WPA_CONF}' << 'WPAEOF'\n{config}WPAEOF")
    print(f"(wifi) Wrote wpa_supplicant.conf with {len(saved)} networks")


def connect_to_network(ssid, psk=None):
    """Connect wlan0 to a specific network. Returns True on success."""
    print(f"(wifi) Connecting to '{ssid}'...")

    # Stop AP if running
    stop_ap()
    time.sleep(1)

    # Save the network
    if psk:
        add_network(ssid, psk)

    # Write wpa_supplicant config with saved networks
    _write_wpa_config()

    # Remove static IP for wlan0 from dhcpcd.conf
    _remove_static_ip()

    # Kill any existing wpa_supplicant and start fresh with our config
    _run("sudo systemctl stop wpa_supplicant", timeout=5)
    _run("sudo pkill wpa_supplicant", timeout=3)
    time.sleep(1)
    _run(f"sudo wpa_supplicant -B -i {INTERFACE} -c {WPA_CONF} -D nl80211", timeout=10)
    time.sleep(3)

    # Start DHCP on the interface
    _run(f"sudo dhcpcd -n {INTERFACE}", timeout=10)
    time.sleep(3)

    # Wait for connection (up to 30 seconds)
    for attempt in range(30):
        time.sleep(1)
        if is_connected():
            ip = get_ip_address()
            print(f"(wifi) Connected to '{ssid}' with IP {ip}")
            return True

    print(f"(wifi) Failed to connect to '{ssid}' after 30 seconds")
    return False


def try_saved_networks(timeout=30):
    """Try connecting to any saved network. Returns True if connected."""
    saved = load_saved_networks()
    if not saved:
        print("(wifi) No saved networks")
        return False

    print(f"(wifi) Trying {len(saved)} saved networks...")

    # Stop AP if running
    stop_ap()
    time.sleep(1)

    # Write wpa_supplicant config with all saved networks
    _write_wpa_config()
    _remove_static_ip()

    # Start wpa_supplicant with config and DHCP
    _run("sudo systemctl stop wpa_supplicant", timeout=5)
    _run("sudo pkill wpa_supplicant", timeout=3)
    time.sleep(1)
    _run(f"sudo wpa_supplicant -B -i {INTERFACE} -c {WPA_CONF} -D nl80211", timeout=10)
    time.sleep(3)
    _run(f"sudo dhcpcd -n {INTERFACE}", timeout=10)

    # Wait for auto-connection
    start = time.time()
    while time.time() - start < timeout:
        time.sleep(2)
        if is_connected():
            ssid = get_current_ssid()
            ip = get_ip_address()
            print(f"(wifi) Auto-connected to '{ssid}' ({ip})")
            return True

    print(f"(wifi) No saved network found in {timeout}s")
    return False


def disconnect():
    """Disconnect from current wifi network."""
    _run(f"sudo wpa_cli -i {INTERFACE} disconnect", timeout=5)
    _run(f"sudo ip addr flush dev {INTERFACE}", timeout=5)
    print("(wifi) Disconnected")


# --- AP Mode ---

def _write_hostapd_config():
    """Write hostapd configuration for the AP."""
    config = f"""interface={INTERFACE}
driver=nl80211
ssid={AP_SSID}
hw_mode=g
channel={AP_CHANNEL}
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid=0
wpa=2
wpa_passphrase={AP_PASSWORD}
wpa_key_mgmt=WPA-PSK
wpa_pairwise=TKIP
rsn_pairwise=CCMP
country_code=US
ieee80211n=1
"""
    _run(f"sudo bash -c 'cat > {HOSTAPD_CONF}' << 'HAPEOF'\n{config}HAPEOF")


def _write_dnsmasq_config():
    """Write dnsmasq configuration for AP DHCP."""
    config = f"""interface={INTERFACE}
dhcp-range={AP_DHCP_START},{AP_DHCP_END},{AP_SUBNET},24h
address=/#/{AP_IP}
"""
    _run(f"sudo bash -c 'cat > {DNSMASQ_CONF}' << 'DNSEOF'\n{config}DNSEOF")


def _set_static_ip():
    """Set static IP on wlan0 for AP mode."""
    _run(f"sudo ip addr flush dev {INTERFACE}")
    _run(f"sudo ip addr add {AP_IP}/24 dev {INTERFACE}")
    _run(f"sudo ip link set {INTERFACE} up")


def _remove_static_ip():
    """Remove static IP config from dhcpcd for wlan0."""
    # Remove any static IP lines for wlan0 from dhcpcd.conf
    try:
        with open('/etc/dhcpcd.conf', 'r') as f:
            lines = f.readlines()
        new_lines = []
        skip_block = False
        for line in lines:
            if line.strip() == f'interface {INTERFACE}':
                skip_block = True
                continue
            if skip_block and (line.startswith('    ') or line.startswith('\t') or
                              line.strip().startswith('static') or
                              line.strip().startswith('nohook')):
                continue
            skip_block = False
            new_lines.append(line)
        _run(f"sudo bash -c 'cat > /etc/dhcpcd.conf' << 'DHCPEOF'\n{''.join(new_lines)}DHCPEOF")
    except Exception as e:
        print(f"(wifi) Warning: could not clean dhcpcd.conf: {e}")


def start_ap():
    """Start the WiFi access point on wlan0."""
    print(f"(wifi) Starting AP: {AP_SSID}")

    # Stop any running wifi client
    _run(f"sudo wpa_cli -i {INTERFACE} disconnect", timeout=5)
    _run("sudo systemctl stop wpa_supplicant", timeout=5)
    time.sleep(1)

    # Stop existing AP services
    _run("sudo systemctl stop hostapd", timeout=5)
    _run("sudo systemctl stop dnsmasq", timeout=5)
    _run("sudo pkill -f 'dnsmasq.*pimslo-ap'", timeout=5)
    time.sleep(1)

    # Set static IP
    _set_static_ip()

    # Write configs
    _write_hostapd_config()
    _write_dnsmasq_config()

    # Start hostapd
    _run("sudo systemctl unmask hostapd", timeout=5)
    rc, _, err = _run("sudo hostapd -B " + HOSTAPD_CONF, timeout=10)
    if rc != 0:
        print(f"(wifi) hostapd failed: {err}")
        # Try systemctl as fallback
        _run("sudo systemctl start hostapd", timeout=10)
    time.sleep(1)

    # Start dnsmasq for DHCP
    _run(f"sudo dnsmasq -C {DNSMASQ_CONF} --no-daemon &", timeout=5)
    # Use a separate dnsmasq instance for the AP
    _run(f"sudo dnsmasq -C {DNSMASQ_CONF} -x /tmp/pimslo-dnsmasq.pid", timeout=5)
    time.sleep(1)

    print(f"(wifi) AP started: {AP_SSID} on {AP_IP}")
    return True


def stop_ap():
    """Stop the WiFi access point."""
    print("(wifi) Stopping AP...")
    _run("sudo pkill -f 'hostapd.*pimslo'", timeout=5)
    _run("sudo systemctl stop hostapd", timeout=5)
    _run("sudo pkill -f 'dnsmasq.*pimslo-ap'", timeout=5)
    if os.path.exists("/tmp/pimslo-dnsmasq.pid"):
        _run("sudo kill $(cat /tmp/pimslo-dnsmasq.pid) 2>/dev/null", timeout=5)
    _run(f"sudo ip addr flush dev {INTERFACE}", timeout=5)
    # Restart wpa_supplicant for client mode
    _run("sudo systemctl start wpa_supplicant", timeout=5)
    time.sleep(1)
    print("(wifi) AP stopped")


# --- Status ---

def is_connected():
    """Check if wlan0 has an IP address on a network (not AP IP)."""
    ip = get_ip_address()
    if ip is None:
        return False
    # Ignore AP IP and link-local addresses
    if ip.startswith(AP_IP.rsplit('.', 1)[0]) or ip.startswith('169.254'):
        return False
    return True


def get_ip_address():
    """Get the current IP address of wlan0."""
    rc, out, _ = _run(f"ip -4 addr show {INTERFACE} 2>/dev/null | grep 'inet '")
    if rc == 0 and 'inet ' in out:
        match = re.search(r'inet (\d+\.\d+\.\d+\.\d+)', out)
        if match:
            return match.group(1)
    return None


def get_current_ssid():
    """Get the SSID of the currently connected network."""
    rc, out, _ = _run(f"iwgetid -r {INTERFACE} 2>/dev/null")
    return out if rc == 0 and out else None


def is_ap_running():
    """Check if the AP is currently active."""
    rc, out, _ = _run("pgrep -f hostapd")
    return rc == 0
