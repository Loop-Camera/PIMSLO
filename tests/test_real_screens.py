#!/usr/bin/env python3
"""Comprehensive real device screen walker and interaction tester.

Exercises EVERY button, panel, and interaction on real hardware.
Takes screenshots at each step and reports pass/fail for each test.
Also performs a real camera capture and verifies the GIF is created.

Prerequisites:
    pm2 stop pimslo
    # Wait a few seconds for camera to be freed

Usage:
    DISPLAY=:0 python3 tests/test_real_screens.py

After running:
    pm2 restart pimslo.sh
"""
import sys
import os
import time
import threading
import traceback
import subprocess

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(_project_root)
sys.path.insert(0, _project_root)

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_real_screenshots'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

_results = []
_errors_before = []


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


def get_pm2_errors():
    """Get current pimslo error log lines."""
    try:
        result = subprocess.run(
            ['cat', '/home/pi/.pm2/logs/pimslo-error.log'],
            capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip().split('\n') if result.stdout.strip() else []
    except Exception:
        return []


def check_no_new_errors(step_name):
    """Check that no new Python errors appeared since last check."""
    global _errors_before
    current = get_pm2_errors()
    new_errors = [e for e in current[len(_errors_before):]
                  if 'Error' in e or 'Traceback' in e or 'AttributeError' in e or 'NameError' in e]
    _errors_before = current
    check(f"{step_name}: no new errors in logs",
          len(new_errors) == 0,
          f"Found: {new_errors[:2]}" if new_errors else "")


def run_all_tests(p, w):
    """Run every interaction test on real hardware."""
    global _errors_before
    _errors_before = []  # Fresh start — we're not using PM2 for this run

    print("\n" + "=" * 60)
    print("  PIMSLO Real Device — Comprehensive Interaction Tests")
    print("=" * 60 + "\n")

    # ===== 1. MAIN MENU =====
    print("[1] Main Menu")
    screenshot(w, '01_main_menu')

    check("Window visible", w.isVisible())
    check("Status bar visible", w.status_bar.isVisible())
    check("Shutter button visible", w.shutter_btn.isVisible())
    check("Color button visible", w.color_btn.isVisible())
    check("Gallery button visible", w.gallery_btn.isVisible())
    check("Sync button visible", w.sync_btn.isVisible())
    check("Config button visible", w.config_btn.isVisible())
    check("Settings button visible", w.settings_btn.isVisible())
    check("Preview stack on default", w.preview_stack.currentWidget() == w.default_preview)

    # Check camera preview started
    has_camera = hasattr(w, 'camera_widget')
    check("Camera preview widget exists", has_camera or w.simulate,
          "camera_widget" if has_camera else "simulation mode or fallback")

    # ===== 2. STATUS BAR SIGNALS =====
    print("\n[2] Status Bar Signals")
    w.signals.battery_updated.emit("BAT: 85%")
    QApplication.processEvents()
    check("Battery signal updates text", "85" in w.status_bar.battery_btn.text())

    w.signals.wifi_updated.emit("WiFi: ON")
    QApplication.processEvents()
    check("WiFi signal updates text", "ON" in w.status_bar.wifi_btn.text())

    w.signals.mode_changed.emit(True)
    QApplication.processEvents()
    check("Mode signal: photo mode", True)  # Just verify no crash

    w.signals.mode_changed.emit(False)
    QApplication.processEvents()
    check("Mode signal: video mode", True)

    w.signals.gain_updated.emit("AG:5")
    QApplication.processEvents()
    check("Gain signal updates", "5" in w.status_bar.gain_btn.text())

    w.signals.brightness_updated.emit("BR:0.3")
    QApplication.processEvents()
    check("Brightness signal updates", "0.3" in w.status_bar.brightness_btn.text())

    screenshot(w, '02_status_bar_updated')

    # ===== 3. COLOR PANEL =====
    print("\n[3] Color Panel")
    try:
        w._show_color_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '03_color_panel')

        panel = w._active_panel
        check("Color panel created", panel is not None)
        check("Main buttons hidden", not w.color_btn.isVisible())
        check("Status bar hidden", not w.status_bar.isVisible())

        # Toggle all three
        panel.sat_check.setChecked(True)
        QApplication.processEvents()
        check("Saturation checked", p.saturation_state)
        check("Saturation slider visible", panel.sat_slider.isVisible())

        panel.sat_slider.setValue(25)
        QApplication.processEvents()
        check("Saturation val written to pimslo", getattr(p, '_saturation_val', None) == 25)

        panel.con_check.setChecked(True)
        panel.con_slider.setValue(15)
        QApplication.processEvents()
        check("Contrast val written", getattr(p, '_contrast_val', None) == 15)

        panel.sharp_check.setChecked(True)
        panel.sharp_slider.setValue(8)
        QApplication.processEvents()
        check("Sharpness val written", getattr(p, '_sharpness_val', None) == 8)

        screenshot(w, '03b_color_all_enabled')

        # Uncheck all
        panel.sat_check.setChecked(False)
        panel.con_check.setChecked(False)
        panel.sharp_check.setChecked(False)
        QApplication.processEvents()
        check("All unchecked: sat state False", not p.saturation_state)
        check("All unchecked: con state False", not p.contrast_state)
        check("All unchecked: sharp state False", not p.sharpness_state)

        screenshot(w, '03c_color_all_disabled')

        w.close_panel()
        QApplication.processEvents()
        check("Color closed: main buttons back", w.color_btn.isVisible())
        check("Color closed: status bar back", w.status_bar.isVisible())
    except Exception as e:
        check("Color panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass
    QApplication.processEvents()

    # ===== 4. GALLERY PANEL =====
    print("\n[4] Gallery Panel")
    try:
        w._show_gallery_panel()
        QApplication.processEvents()
        time.sleep(0.5)
        screenshot(w, '04_gallery')

        panel = w._active_panel
        check("Gallery panel created", panel is not None)
        check("Preview on panel_preview", w.preview_stack.currentWidget() == w.panel_preview)

        if hasattr(panel, 'file_list') and panel.file_list:
            count = panel.file_list.count()
            check("Gallery file list exists", True, f"count={count}")

            if count > 1:
                panel.file_list.setCurrentRow(0)
                QApplication.processEvents()
                first = panel.file_list.currentItem().text()

                panel._next_file()
                QApplication.processEvents()
                second = panel.file_list.currentItem().text()
                check("Next navigates", first != second, f"{first} -> {second}")
                screenshot(w, '04b_gallery_next')

                panel._prev_file()
                QApplication.processEvents()
                back = panel.file_list.currentItem().text()
                check("Previous returns", back == first)
            elif count == 0:
                check("Gallery empty (no captures yet)", True, "Expected if no photos taken")
        else:
            check("Gallery file_list exists", False, "No file_list attribute")

        w.close_panel()
        QApplication.processEvents()
        check("Gallery closed: preview restored", w.preview_stack.currentWidget() == w.default_preview)
    except Exception as e:
        check("Gallery panel NO CRASH", False, str(e))
        traceback.print_exc()
        try:
            w.close_panel()
        except:
            pass
    QApplication.processEvents()

    # ===== 5. SYNC PANEL =====
    print("\n[5] Sync Panel")
    try:
        w._show_sync_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '05_sync')

        panel = w._active_panel
        check("Sync panel created", panel is not None)
        check("Status label exists", hasattr(panel, 'status_label'))

        # USB sync — no USB plugged in, should show error
        panel._sync_usb()
        QApplication.processEvents()
        time.sleep(1.5)
        QApplication.processEvents()
        status = panel.status_label.text()
        check("USB sync shows error (no USB)", "fail" in status.lower() or "no usb" in status.lower(),
              f"status='{status}'")
        screenshot(w, '05b_sync_usb_error')

        # Cloud sync — should show error (drive likely not mounted)
        panel._sync_rclone()
        QApplication.processEvents()
        time.sleep(1.5)
        QApplication.processEvents()
        status = panel.status_label.text()
        check("Cloud sync shows error", "fail" in status.lower() or "no" in status.lower(),
              f"status='{status}'")
        screenshot(w, '05c_sync_cloud_error')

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
    QApplication.processEvents()

    # ===== 6. IMAGE CONFIG PANEL =====
    print("\n[6] Image Config Panel")
    try:
        w._show_config_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '06_config')

        panel = w._active_panel
        check("Config panel created", panel is not None)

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
    QApplication.processEvents()

    # ===== 7. SETTINGS PANEL =====
    print("\n[7] Settings Panel")
    try:
        w._show_settings_panel()
        QApplication.processEvents()
        time.sleep(0.3)
        screenshot(w, '07_settings')

        check("Settings panel created", w._active_panel is not None)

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
    QApplication.processEvents()

    # ===== 8. SHUTTER BUTTON =====
    print("\n[8] Shutter Button")
    try:
        p.shutter = False
        w._on_shutter()
        check("Shutter sets flag", p.shutter is True)
        p.shutter = False
    except Exception as e:
        check("Shutter NO CRASH", False, str(e))

    # ===== 9. REAL CAPTURE TEST =====
    print("\n[9] Real Capture Test")
    try:
        if hasattr(p, 'picam2') and p.picam2 is not None:
            p.create_filename()
            p.setup_directories()
            check("Filename created", p.filename is not None, p.filename)
            check("Pic dir created", os.path.exists(p.pic_dir))

            # Capture in a thread since switch_mode_and_capture_image needs the Qt event loop
            print("  Capturing image (threaded)...")
            captured = [None]
            capture_error = [None]
            def do_capture():
                try:
                    captured[0] = p.capture_wrapper()
                except Exception as e:
                    capture_error[0] = e
            t = threading.Thread(target=do_capture)
            t.start()
            # Process Qt events while waiting for capture
            deadline = time.time() + 30
            while t.is_alive() and time.time() < deadline:
                QApplication.processEvents()
                time.sleep(0.1)
            t.join(timeout=5)

            if capture_error[0]:
                check("Capture succeeded", False, str(capture_error[0]))
            elif captured[0] is None:
                check("Capture returned image", False, "Timeout or None")
            else:
                img = captured[0]
                check("Capture returned image", True)
                check("Image has size", img.size[0] > 0 and img.size[1] > 0, f"{img.size}")
                check("Image is 4656x3496", img.size == (4656, 3496), f"got {img.size}")

                # Crop (CPU bound, doesn't need event loop)
                print("  Cropping...")
                p.crop_picture(img)
                cropped_files = [f for f in os.listdir(p.pic_dir) if f.endswith('.png')]
                check("4 cropped images created", len(cropped_files) >= 4,
                      f"found {len(cropped_files)}")

                # Create GIF
                print("  Creating GIF...")
                p.create_gif()
                check("GIF path set", hasattr(p, 'gif_path') and p.gif_path is not None)
                if hasattr(p, 'gif_path') and p.gif_path:
                    check("GIF file exists", os.path.exists(p.gif_path))
                    if os.path.exists(p.gif_path):
                        size = os.path.getsize(p.gif_path)
                        check("GIF not empty", size > 0, f"size={size}")
                        from PIL import Image
                        gif = Image.open(p.gif_path)
                        check("GIF format valid", gif.format == 'GIF')
                        check("GIF has multiple frames", gif.n_frames >= 6,
                              f"frames={gif.n_frames}")
        else:
            check("Camera available", False, "picam2 is None — not initialized")
    except Exception as e:
        check("Capture test NO CRASH", False, str(e))
        traceback.print_exc()

    # ===== 10. PANEL CYCLING =====
    print("\n[10] Panel Cycling — rapid open/close")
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
            check(f"Cycle {name}", w._active_panel is None)

        screenshot(w, '10_after_cycling')
        check("Main buttons restored after cycling", w.color_btn.isVisible())
        check("Status bar restored after cycling", w.status_bar.isVisible())
    except Exception as e:
        check("Panel cycling NO CRASH", False, str(e))
        traceback.print_exc()

    # ===== 11. FINAL STATE =====
    print("\n[11] Final State")
    screenshot(w, '11_final')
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

    QTimer.singleShot(1000, QApplication.instance().quit)


if __name__ == '__main__':
    # Tee output to a log file so results are captured even if process is killed
    import io
    log_path = os.path.join(SCREENSHOT_DIR, 'test_results.txt')
    class TeeWriter:
        def __init__(self, *writers):
            self.writers = writers
        def write(self, s):
            for w in self.writers:
                w.write(s)
                w.flush()
        def flush(self):
            for w in self.writers:
                w.flush()
    log_file = open(log_path, 'w')
    sys.stdout = TeeWriter(sys.__stdout__, log_file)

    p = pimslo.PIMSLO()

    # Wait for camera to init, then run tests
    QTimer.singleShot(8000, lambda: run_all_tests(p, p.window))

    p.window.show()
    p.window.setup_camera_preview()

    # Start background threads
    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()
    p.wifi_thread = threading.Thread(target=p.wifi_check, daemon=True)
    p.wifi_thread.start()
    p.gpio_thread = threading.Thread(target=p.gpio_switch, daemon=True)
    p.gpio_thread.start()

    sys.exit(p.qt_app.exec_())
