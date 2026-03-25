#!/usr/bin/env python3
"""Test Settings panel — Sleep Timer, Crank Sensitivity, About, WiFi.

Programmatically clicks each settings button and adjusts sliders,
verifying config values update and no crashes occur.

Usage:
    DISPLAY=:0 python3 tests/test_settings_panel.py
"""
import sys
import os
import time
import threading

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['pimslo.py', '--simulate']
os.chdir(_project_root)
sys.path.insert(0, _project_root)

from simulation import install_mocks
install_mocks()

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_settings_test'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
for f in os.listdir(SCREENSHOT_DIR):
    os.remove(os.path.join(SCREENSHOT_DIR, f))

_results = []

def screenshot(window, name):
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        window.grab().save(path)
        print(f"  Screenshot: {name}.png")
    except Exception as e:
        print(f"  Screenshot FAILED: {e}")

def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    _results.append((name, status, detail))
    icon = "✓" if condition else "✗"
    print(f"  [{icon}] {name}" + (f" — {detail}" if detail and not condition else ""))


def run_test(p, w):
    print("\n" + "=" * 60)
    print("  Settings Panel Tests")
    print("=" * 60 + "\n")

    # Open settings
    print("[1] Open Settings")
    w._show_settings_panel()
    QApplication.processEvents()
    time.sleep(0.3)
    QApplication.processEvents()

    panel = w._active_panel
    check("Settings panel created", panel is not None)
    screenshot(w, '01_settings_initial')

    # [2] Sleep Timer
    print("\n[2] Sleep Timer")
    try:
        panel._show_sleep()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '02_sleep_timer')

        # Find the slider and change it
        check("Sleep timer shown (no crash)", True)

        # Verify initial value
        initial_timeout = p.config.get('screen_timeout', 90)
        check("Initial timeout in config", initial_timeout == 90, f"got {initial_timeout}")

        # Change the slider — options are [30, 60, 90, 120, 180, 300] at indices 0-5
        # Set to index 0 = 30 seconds
        if hasattr(panel, '_sleep_label'):
            # Find the slider widget
            from PyQt5.QtWidgets import QSlider
            for child in panel._settings_content.findChildren(QSlider):
                child.setValue(0)  # 30 seconds
                QApplication.processEvents()
                break
            time.sleep(0.3)
            QApplication.processEvents()

            new_timeout = p.config.get('screen_timeout', 90)
            check("Timeout changed to 30s", new_timeout == 30, f"got {new_timeout}")
            check("Label updated", "30" in panel._sleep_label.text(), panel._sleep_label.text())
            screenshot(w, '02b_sleep_30s')

            # Change to 300 seconds
            for child in panel._settings_content.findChildren(QSlider):
                child.setValue(5)  # 300 seconds
                QApplication.processEvents()
                break
            time.sleep(0.3)
            new_timeout = p.config.get('screen_timeout', 90)
            check("Timeout changed to 300s", new_timeout == 300, f"got {new_timeout}")
            screenshot(w, '02c_sleep_300s')

            # Reset to 90
            for child in panel._settings_content.findChildren(QSlider):
                child.setValue(2)  # 90 seconds
                QApplication.processEvents()
                break
    except Exception as e:
        check("Sleep timer NO CRASH", False, str(e))
        import traceback; traceback.print_exc()

    # [3] Encoder Sensitivity
    print("\n[3] Encoder Sensitivity")
    try:
        panel._show_encoder()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '03_encoder_sensitivity')

        check("Encoder sensitivity shown (no crash)", True)

        initial_enc = p.config.get('encoder_sensitivity', 10)
        check("Initial sensitivity in config", initial_enc == 10, f"got {initial_enc}")

        # Change to 5 (most sensitive)
        from PyQt5.QtWidgets import QSlider
        for child in panel._settings_content.findChildren(QSlider):
            child.setValue(5)
            QApplication.processEvents()
            break
        time.sleep(0.3)
        QApplication.processEvents()

        new_enc = p.config.get('encoder_sensitivity', 10)
        check("Sensitivity changed to 5", new_enc == 5, f"got {new_enc}")
        check("Encoder threshold updated", p.encoder_threshold == 5, f"got {p.encoder_threshold}")
        screenshot(w, '03b_encoder_5')

        # Change to 20 (least sensitive)
        for child in panel._settings_content.findChildren(QSlider):
            child.setValue(20)
            QApplication.processEvents()
            break
        time.sleep(0.3)
        new_enc = p.config.get('encoder_sensitivity', 10)
        check("Sensitivity changed to 20", new_enc == 20, f"got {new_enc}")
        screenshot(w, '03c_encoder_20')

        # Reset to 10
        for child in panel._settings_content.findChildren(QSlider):
            child.setValue(10)
            QApplication.processEvents()
            break
    except Exception as e:
        check("Encoder sensitivity NO CRASH", False, str(e))
        import traceback; traceback.print_exc()

    # [4] About
    print("\n[4] About")
    try:
        panel._show_about()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '04_about')
        check("About shown (no crash)", True)
    except Exception as e:
        check("About NO CRASH", False, str(e))

    # [5] WiFi
    print("\n[5] WiFi")
    try:
        panel._show_wifi()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '05_wifi')
        check("WiFi shown (no crash)", True)
    except Exception as e:
        check("WiFi NO CRASH", False, str(e))

    # [6] Close
    print("\n[6] Close Settings")
    w.close_panel()
    QApplication.processEvents()
    check("Settings closed", w._active_panel is None)
    check("Main buttons restored", w.color_btn.isVisible())

    # Summary
    print("\n" + "=" * 60)
    passed = sum(1 for _, s, _ in _results if s == "PASS")
    failed = sum(1 for _, s, _ in _results if s == "FAIL")
    print(f"  Results: {passed}/{len(_results)} passed, {failed} failed")
    if failed:
        print("\n  FAILURES:")
        for name, status, detail in _results:
            if status == "FAIL":
                print(f"    ✗ {name}" + (f" — {detail}" if detail else ""))
    print("=" * 60)
    print(f"\n  Screenshots in {SCREENSHOT_DIR}\n")

    QTimer.singleShot(500, QApplication.instance().quit)


if __name__ == '__main__':
    p = pimslo.PIMSLO()
    QTimer.singleShot(3000, lambda: run_test(p, p.window))

    p.window.show()
    p.window.setup_camera_preview()
    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()

    sys.exit(p.qt_app.exec_())
