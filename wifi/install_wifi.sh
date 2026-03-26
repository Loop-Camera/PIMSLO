#!/bin/bash
# PIMSLO WiFi Setup — removes RaspAP and installs the new single-adapter wifi system
#
# Run: sudo bash wifi/install_wifi.sh
#
set -e

echo "=== PIMSLO WiFi Setup ==="
echo ""

# Step 1: Stop and disable RaspAP services
echo "[1/6] Stopping RaspAP services..."
systemctl stop raspapd 2>/dev/null || true
systemctl disable raspapd 2>/dev/null || true
systemctl stop lighttpd 2>/dev/null || true
systemctl disable lighttpd 2>/dev/null || true
systemctl stop hostapd 2>/dev/null || true
systemctl disable hostapd 2>/dev/null || true
# Don't disable system dnsmasq — just our custom config
pkill -f "dnsmasq.*pimslo" 2>/dev/null || true

echo "  RaspAP services stopped and disabled."

# Step 2: Remove RaspAP web files (optional — keeps the package but removes the web UI)
echo "[2/6] Removing RaspAP web UI..."
if [ -d /var/www/html/app ]; then
    rm -rf /var/www/html/app /var/www/html/dist /var/www/html/templates 2>/dev/null || true
    echo "  Removed RaspAP web files."
else
    echo "  No RaspAP web files found."
fi

# Step 3: Clean up dhcpcd.conf — remove static wlan0 config
echo "[3/6] Cleaning dhcpcd.conf..."
if grep -q "interface wlan0" /etc/dhcpcd.conf; then
    # Remove the wlan0 static block
    python3 -c "
import re
with open('/etc/dhcpcd.conf') as f:
    content = f.read()
# Remove interface wlan0 block
content = re.sub(r'interface wlan0\n([ \t]+.*\n)*', '', content)
with open('/etc/dhcpcd.conf', 'w') as f:
    f.write(content)
print('  Removed wlan0 static config from dhcpcd.conf')
"
else
    echo "  No wlan0 static config found."
fi

# Step 4: Ensure required packages are installed
echo "[4/6] Checking packages..."
apt-get install -y hostapd dnsmasq python3-flask > /dev/null 2>&1
echo "  hostapd, dnsmasq, flask installed."

# Step 5: Create the pimslo-wifi systemd service
echo "[5/6] Installing pimslo-wifi service..."
cat > /etc/systemd/system/pimslo-wifi.service << 'EOF'
[Unit]
Description=PIMSLO WiFi Manager
After=network.target wpa_supplicant.service
Wants=wpa_supplicant.service

[Service]
Type=simple
User=root
WorkingDirectory=/home/pi/PIMSLO
ExecStart=/usr/bin/python3 /home/pi/PIMSLO/wifi/wifi_service.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable pimslo-wifi
echo "  pimslo-wifi service installed and enabled."

# Step 6: Create saved networks directory
echo "[6/6] Setting up network storage..."
mkdir -p /home/pi/.config/PIMSLO
chown pi:pi /home/pi/.config/PIMSLO

# Migrate existing wpa_supplicant networks to our JSON format
python3 << 'PYEOF'
import re
import json
import os

networks = []
wpa_conf = "/etc/wpa_supplicant/wpa_supplicant.conf"
out_file = "/home/pi/.config/PIMSLO/wifi_networks.json"

if os.path.exists(wpa_conf):
    with open(wpa_conf) as f:
        content = f.read()
    for match in re.finditer(r'network=\{([^}]+)\}', content, re.DOTALL):
        block = match.group(1)
        ssid_match = re.search(r'ssid="([^"]+)"', block)
        psk_match = re.search(r'psk="([^"]+)"', block)
        if ssid_match:
            entry = {"ssid": ssid_match.group(1)}
            if psk_match:
                entry["psk"] = psk_match.group(1)
            networks.append(entry)

if networks:
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, 'w') as f:
        json.dump(networks, f, indent=2)
    print(f"  Migrated {len(networks)} saved networks: {[n['ssid'] for n in networks]}")
else:
    print("  No existing networks to migrate.")
PYEOF

echo ""
echo "=== Setup complete! ==="
echo ""
echo "To start now:  sudo systemctl start pimslo-wifi"
echo "To check logs:  journalctl -u pimslo-wifi -f"
echo ""
echo "On boot, PIMSLO will:"
echo "  1. Try connecting to saved networks (30s)"
echo "  2. If none found: start AP 'Pimslo' (password: pimslo123)"
echo "  3. Connect to http://10.3.141.1/ to select a network"
echo ""
