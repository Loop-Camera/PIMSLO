#!/usr/bin/env python3
"""Comprehensive simulation screen walker and interaction tester.

Exercises EVERY button, panel, and interaction in the PIMSLO UI.
Takes screenshots at each step and reports pass/fail for each test.

Usage:
    DISPLAY=:0 python3 tests/test_sim_screens.py
"""
import sys
import os
import time
import threading
import traceback

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['pimslo.py', '--simulate']
os.chdir(_project_root)
sys.path.insert(0, _project_root)

from simulation import install_mocks
install_mocks()

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_sim_screenshots'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

_results = []


def screenshot(window, name):
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        pixmap = window.grab()
        pixmap.save(path)
        return path
    except Exception as e:
        print(f"  [WARN] Screenshot failed ({name}): {e}")
        return None


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    _results.append((name, status, detail))
    icon = "✓" if condition else "✗"
    print(f"  [{icon}] {name}" + (f" — {detail}" if detail and not condition else ""))


def run_all_tests(p, w):
    """Run every interaction test."""
    print("\n" + "=" * 60)
    print("  PIMSLO Simulation — Comprehensive Interaction Tests")
    print("=" * 60 + "\n")

    # ===== 1. MAIN MENU =====
    print("[1] Main Menu")
    screenshot(w, '01_main_menu')

    check("Window visible", w.isVisible())
    check("Status bar visible", w.status_bar.isVisible())
    check("Shutter button exists", hasattr(w, 'shutter_btn'))
    check("Shutter button visible", w.shutter_btn.isVisible())
    check("Color button visible", w.color_btn.isVisible())
    check("Gallery button visible", w.gallery_btn.isVisible())
    check("Sync button visible", w.sync_btn.isVisible())
    check("Config button visible", w.config_btn.isVisible())
    check("Settings button visible", w.settings_btn.isVisible())
    check("Preview stack on default", w.preview_stack.currentWidget() == w.default_preview)

    # ===== 2. STATUS BAR =====
    print("\n[2] Status Bar")
    check("Photo button exists", hasattr(w.status_bar, 'photo_btn'))
    check("Video button exists", hasattr(w.status_bar, 'video_btn'))
    check("Gain button exists", hasattr(w.status_bar, 'gain_btn'))
    check("Brightness button exists", hasattr(w.status_bar, 'brightness_btn'))
    check("WiFi button exists", hasattr(w.status_bar, 'wifi_btn'))
    check("Battery button exists", hasattr(w.status_bar, 'battery_btn'))

    # Test signal updates
    w.signals.battery_updated.emit("BAT: 75%")
    QApplication.processEvents()
    check("Battery signal updates text", "75" in w.status_bar.battery_btn.text())

    w.signals.wifi_updated.emit("WiFi: ON")
    QApplication.processEvents()
    check("WiFi signal updates text", "ON" in w.status_bar.wifi_btn.text())

    w.signals.gain_updated.emit("AG:5")
    QApplication.processEvents()
    check("Gain signal updates text", "5" in w.status_bar.gain_btn.text())

    w.signals.brightness_updated.emit("BR:0.5")
    QApplication.processEvents()
    check("Brightness signal updates text", "0.5" in w.status_bar.brightness_btn.text())

    # ===== 3. COLOR PANEL =====
    print("\n[3] Color Panel")
    try:
        w._show_color_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '03_color_panel')

        panel = w._active_panel
        check("Color panel created", panel is not None)
        check("Color panel is ColorPanel", panel.__class__.__name__ == "ColorPanel")
        check("Main buttons hidden", not w.color_btn.isVisible())
        check("Status bar hidden", not w.status_bar.isVisible())

        # Toggle saturation
        panel.sat_check.setChecked(True)
        QApplication.processEvents()
        check("Saturation checkbox checked", panel.sat_check.isChecked())
        check("Saturation slider visible", panel.sat_slider.isVisible())
        check("Pimslo saturation_state True", p.saturation_state)

        # Move slider
        panel.sat_slider.setValue(20)
        QApplication.processEvents()
        check("Saturation slider value=20", panel.sat_slider.value() == 20)
        check("Pimslo _saturation_val=20", getattr(p, '_saturation_val', None) == 20)

        # Toggle contrast
        panel.con_check.setChecked(True)
        QApplication.processEvents()
        check("Contrast checkbox checked", panel.con_check.isChecked())
        check("Contrast slider visible", panel.con_slider.isVisible())

        # Toggle sharpness
        panel.sharp_check.setChecked(True)
        QApplication.processEvents()
        check("Sharpness checkbox checked", panel.sharp_check.isChecked())
        check("Sharpness slider visible", panel.sharp_slider.isVisible())

        screenshot(w, '03b_color_all_enabled')

        # Uncheck all — should reset to defaults
        panel.sat_check.setChecked(False)
        panel.con_check.setChecked(False)
        panel.sharp_check.setChecked(False)
        QApplication.processEvents()
        check("Saturation unchecked", not p.saturation_state)
        check("Contrast unchecked", not p.contrast_state)
        check("Sharpness unchecked", not p.sharpness_state)
        check("Sat slider disabled after uncheck", not panel.sat_slider.isEnabled())

        # Color panel should NOT take over preview (camera stays visible)
        check("Preview stays on default (camera)", w.preview_stack.currentWidget() == w.default_preview)

        screenshot(w, '03c_color_all_disabled')

        # Close
        w.close_panel()
        QApplication.processEvents()
        check("Color panel closed", w._active_panel is None)
        check("Main buttons restored", w.color_btn.isVisible())
        check("Status bar restored", w.status_bar.isVisible())
    except Exception as e:
        check("Color panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass

    # ===== 4. GALLERY PANEL =====
    print("\n[4] Gallery Panel")
    try:
        w._show_gallery_panel()
        QApplication.processEvents()
        time.sleep(0.5)
        screenshot(w, '04_gallery')

        panel = w._active_panel
        check("Gallery panel created", panel is not None)
        check("Gallery panel is GalleryPanel", panel.__class__.__name__ == "GalleryPanel")
        check("Preview stack on panel_preview", w.preview_stack.currentWidget() == w.panel_preview)

        if hasattr(panel, 'file_list') and panel.file_list:
            count = panel.file_list.count()
            check("Gallery has files", count > 0, f"count={count}")

            if count > 1:
                # Test navigation
                panel.file_list.setCurrentRow(0)
                QApplication.processEvents()
                first = panel.file_list.currentItem().text()

                panel._next_file()
                QApplication.processEvents()
                second = panel.file_list.currentItem().text()
                check("Next navigates to different file", first != second)
                screenshot(w, '04b_gallery_next')

                panel._prev_file()
                QApplication.processEvents()
                back = panel.file_list.currentItem().text()
                check("Previous returns to first", back == first)
        else:
            check("Gallery file list exists", False, "No file_list")

        w.close_panel()
        QApplication.processEvents()
        check("Gallery closed cleanly", w._active_panel is None)
        check("Preview restored to default", w.preview_stack.currentWidget() == w.default_preview)
    except Exception as e:
        check("Gallery panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass

    # ===== 5. SYNC PANEL =====
    print("\n[5] Sync Panel")
    try:
        w._show_sync_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '05_sync')

        panel = w._active_panel
        check("Sync panel created", panel is not None)
        check("Sync panel is SyncPanel", panel.__class__.__name__ == "SyncPanel")
        check("USB button exists", hasattr(panel, 'usb_btn'))
        check("Rclone button exists", hasattr(panel, 'rclone_btn'))
        check("Format button exists", hasattr(panel, 'format_btn'))
        check("Status label exists", hasattr(panel, 'status_label'))

        # Test USB sync (no USB in sim — should show error)
        panel._sync_usb()
        QApplication.processEvents()
        time.sleep(1.5)
        QApplication.processEvents()
        status_text = panel.status_label.text()
        check("USB sync shows error for no USB", "fail" in status_text.lower() or "no usb" in status_text.lower() or "error" in status_text.lower(),
              f"status='{status_text}'")
        screenshot(w, '05b_sync_usb_error')

        # Test rclone sync (no internet in sim — should show error)
        panel._sync_rclone()
        QApplication.processEvents()
        time.sleep(1.5)
        QApplication.processEvents()
        status_text = panel.status_label.text()
        check("Cloud sync shows error", "fail" in status_text.lower() or "no" in status_text.lower() or "error" in status_text.lower(),
              f"status='{status_text}'")
        screenshot(w, '05c_sync_rclone_error')

        # Test format exports (should work — converts sim GIFs)
        panel._format_exports()
        QApplication.processEvents()
        time.sleep(3)
        QApplication.processEvents()
        status_text = panel.status_label.text()
        check("Format exports shows completion", "complete" in status_text.lower() or "convert" in status_text.lower(),
              f"status='{status_text}'")
        screenshot(w, '05d_sync_format_result')

        w.close_panel()
        QApplication.processEvents()
        check("Sync closed cleanly", w._active_panel is None)
    except Exception as e:
        check("Sync panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass

    # ===== 6. IMAGE CONFIG PANEL =====
    print("\n[6] Image Config Panel")
    try:
        w._show_config_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '06_config')

        panel = w._active_panel
        check("Config panel created", panel is not None)

        # Test each sub-panel
        for sub_name, method in [
            ("Parallax", "_show_parallax"),
            ("Resolution", "_show_resolution"),
            ("Framerate", "_show_framerate"),
            ("Loop", "_show_loop"),
            ("Upload", "_show_upload"),
        ]:
            if hasattr(panel, method):
                getattr(panel, method)()
                QApplication.processEvents()
                time.sleep(0.2)
                screenshot(w, f'06_{sub_name.lower()}')
                check(f"Config {sub_name} no crash", True)
            else:
                check(f"Config {sub_name} method exists", False)

        w.close_panel()
        QApplication.processEvents()
        check("Config closed cleanly", w._active_panel is None)
    except Exception as e:
        check("Config panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass

    # ===== 7. SETTINGS PANEL =====
    print("\n[7] Settings Panel")
    try:
        w._show_settings_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '07_settings')

        panel = w._active_panel
        check("Settings panel created", panel is not None)
        check("Settings panel is SettingsPanel", panel.__class__.__name__ == "SettingsPanel")

        w.close_panel()
        QApplication.processEvents()
        check("Settings closed cleanly", w._active_panel is None)
    except Exception as e:
        check("Settings panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass

    # ===== 8. SHUTTER BUTTON =====
    print("\n[8] Shutter Button")
    try:
        p.shutter = False
        w._on_shutter()
        check("Shutter sets flag", p.shutter is True)
        p.shutter = False  # Reset
    except Exception as e:
        check("Shutter NO CRASH", False, str(e))

    # ===== 8b. SIMULATED ENCODER =====
    print("\n[8b] Simulated Rotary Encoder")
    try:
        # Test that rotary_encoder_full_revolution handles overflow values
        p.has_rotary_encoder = True
        from unittest.mock import MagicMock
        mock_encoder = MagicMock()
        mock_encoder.position = -2147483648  # Overflow value from real hardware
        p.encoder = mock_encoder
        p.previous_value = 0
        p.current_value = 0
        p.allow_capture = True
        result = p.rotary_encoder_full_revolution()
        check("Encoder overflow handled (no crash)", True)
        check("Overflow returns False", result is False)

        # Test normal small movement (no capture)
        mock_encoder.position = 5
        p.previous_value = 0
        p.allow_capture = True
        result = p.rotary_encoder_full_revolution()
        check("Small movement: no capture", result is False)

        # Test full revolution (10+ change)
        mock_encoder.position = 15
        p.previous_value = 0
        p.allow_capture = True
        p.interrupt = False
        result = p.rotary_encoder_full_revolution()
        check("Full revolution triggers capture", result is True)

        # Test that interrupt blocks capture
        mock_encoder.position = 40
        p.previous_value = 20
        p.allow_capture = True
        p.interrupt = True
        result = p.rotary_encoder_full_revolution()
        check("Interrupt blocks capture", result is False)
        p.interrupt = False

        # Test encoder button press
        mock_button = MagicMock()
        mock_button.value = False  # Pressed = not value
        p.rotary_encoder_button = mock_button
        p.allow_capture = True
        mock_encoder.position = 40
        p.previous_value = 40
        result = p.rotary_encoder_full_revolution()
        check("Button press triggers capture", result is True)

    except Exception as e:
        check("Encoder simulation NO CRASH", False, str(e))
        import traceback; traceback.print_exc()

    # ===== 9. PANEL CYCLING (open/close all rapidly) =====
    print("\n[9] Panel Cycling — open/close all panels rapidly")
    try:
        for name, method in [
            ("Color", "_show_color_panel"),
            ("Gallery", "_show_gallery_panel"),
            ("Sync", "_show_sync_panel"),
            ("Config", "_show_config_panel"),
            ("Settings", "_show_settings_panel"),
        ]:
            getattr(w, method)()
            QApplication.processEvents()
            w.close_panel()
            QApplication.processEvents()
            check(f"Cycle {name} open/close", w._active_panel is None)

        screenshot(w, '09_after_cycling')
        check("Main menu restored after cycling", w.color_btn.isVisible())
        check("Status bar restored after cycling", w.status_bar.isVisible())
    except Exception as e:
        check("Panel cycling NO CRASH", False, str(e))
        traceback.print_exc()

    # ===== 10. FINAL STATE =====
    print("\n[10] Final State")
    screenshot(w, '10_final')
    check("Window still visible", w.isVisible())
    check("No active panel", w._active_panel is None)
    check("Preview on default", w.preview_stack.currentWidget() == w.default_preview)

    # ===== SUMMARY =====
    print("\n" + "=" * 60)
    passed = sum(1 for _, s, _ in _results if s == "PASS")
    failed = sum(1 for _, s, _ in _results if s == "FAIL")
    total = len(_results)
    print(f"  Results: {passed}/{total} passed, {failed} failed")
    if failed > 0:
        print(f"\n  FAILURES:")
        for name, status, detail in _results:
            if status == "FAIL":
                print(f"    ✗ {name}" + (f" — {detail}" if detail else ""))
    print("=" * 60)
    print(f"\n  Screenshots in {SCREENSHOT_DIR}\n")

    QTimer.singleShot(500, QApplication.instance().quit)


if __name__ == '__main__':
    p = pimslo.PIMSLO()
    QTimer.singleShot(3000, lambda: run_all_tests(p, p.window))

    p.window.show()
    p.window.setup_camera_preview()

    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()
    p.wifi_thread = threading.Thread(target=p.wifi_check, daemon=True)
    p.wifi_thread.start()

    sys.exit(p.qt_app.exec_())
