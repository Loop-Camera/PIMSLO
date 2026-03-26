"""Captive portal web app — scan for networks, connect, manage saved networks.

Runs on the AP IP (10.3.141.1:80) when the AP is active.
Any HTTP request redirects to the portal (captive portal behavior).
"""
import os
import sys
import json
import threading
import time

from flask import Flask, render_template, request, redirect, url_for, jsonify

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wifi.wifi_manager import (
    scan_networks, connect_to_network, disconnect,
    load_saved_networks, delete_network, get_saved_ssids,
    is_connected, get_ip_address, get_current_ssid,
    stop_ap, AP_IP
)

app = Flask(__name__,
            template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
            static_folder=os.path.join(os.path.dirname(__file__), 'static'))
app.secret_key = 'pimslo-wifi-portal'

# Connection state
_connecting = False
_connect_result = None
_connect_ssid = None


@app.route('/')
def index():
    """Main portal page — show available networks and saved networks."""
    return render_template('portal.html')


@app.route('/scan')
def api_scan():
    """Scan for available WiFi networks."""
    try:
        networks = scan_networks()
        saved = get_saved_ssids()
        for n in networks:
            n['saved'] = n['ssid'] in saved
        return jsonify({"networks": networks})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/connect', methods=['POST'])
def api_connect():
    """Connect to a network."""
    global _connecting, _connect_result, _connect_ssid
    data = request.get_json() or request.form
    ssid = data.get('ssid', '').strip()
    psk = data.get('psk', '').strip()

    if not ssid:
        return jsonify({"error": "SSID is required"}), 400

    _connecting = True
    _connect_result = None
    _connect_ssid = ssid

    def do_connect():
        global _connecting, _connect_result
        try:
            success = connect_to_network(ssid, psk if psk else None)
            _connect_result = {"success": success, "ssid": ssid}
            if success:
                _connect_result["ip"] = get_ip_address()
        except Exception as e:
            _connect_result = {"success": False, "error": str(e)}
        finally:
            _connecting = False

    threading.Thread(target=do_connect, daemon=True).start()
    return jsonify({"status": "connecting", "ssid": ssid})


@app.route('/connect/status')
def api_connect_status():
    """Check connection status."""
    if _connecting:
        return jsonify({"status": "connecting", "ssid": _connect_ssid})
    if _connect_result:
        return jsonify(_connect_result)
    return jsonify({"status": "idle"})


@app.route('/saved')
def api_saved():
    """List saved networks."""
    networks = load_saved_networks()
    return jsonify({"networks": networks})


@app.route('/saved/delete', methods=['POST'])
def api_delete_saved():
    """Delete a saved network."""
    data = request.get_json() or request.form
    ssid = data.get('ssid', '').strip()
    if ssid:
        delete_network(ssid)
        return jsonify({"deleted": ssid})
    return jsonify({"error": "SSID required"}), 400


@app.route('/status')
def api_status():
    """Get current wifi status."""
    connected = is_connected()
    return jsonify({
        "connected": connected,
        "ssid": get_current_ssid() if connected else None,
        "ip": get_ip_address(),
    })


@app.route('/disconnect', methods=['POST'])
def api_disconnect():
    """Disconnect from current network."""
    disconnect()
    return jsonify({"disconnected": True})


# Captive portal redirect — any unknown path goes to the portal
@app.route('/<path:path>')
def catch_all(path):
    return redirect(url_for('index'))


def run_portal(host=None, port=80):
    """Start the captive portal web server."""
    host = host or AP_IP
    print(f"(portal) Starting captive portal on {host}:{port}")
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == '__main__':
    run_portal(host='0.0.0.0', port=80)
