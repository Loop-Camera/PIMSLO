#!/usr/bin/env python3
"""Test gallery auto-refresh after capture.

Takes a real photo, opens gallery, takes screenshots every 5 seconds
to verify the gallery item transitions from ⏳ PNG preview to animated GIF.

Usage:
    pm2 stop pimslo
    DISPLAY=:0 python3 tests/test_gallery_refresh.py
"""
import sys
import os
import time
import threading

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(_project_root)
sys.path.insert(0, _project_root)

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_gallery_refresh_test'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# Clean old screenshots
for f in os.listdir(SCREENSHOT_DIR):
    os.remove(os.path.join(SCREENSHOT_DIR, f))

_log_lines = []

def log(msg):
    _log_lines.append(msg)
    print(msg)

def screenshot(window, name):
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        pixmap = window.grab()
        pixmap.save(path)
        log(f"  Screenshot: {name}.png")
        return path
    except Exception as e:
        log(f"  Screenshot FAILED ({name}): {e}")
        return None


def run_test(p, w):
    log("\n=== Gallery Auto-Refresh Test ===\n")

    # Step 1: Capture a photo in a background thread
    log("[1] Capturing photo...")
    p.create_filename()
    p.setup_directories()
    capture_name = p.filename
    log(f"  Filename: {capture_name}")

    captured = [None]
    def do_capture():
        try:
            captured[0] = p.capture_wrapper()
        except Exception as e:
            log(f"  Capture error: {e}")

    t = threading.Thread(target=do_capture)
    t.start()
    deadline = time.time() + 30
    while t.is_alive() and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.1)
    t.join(timeout=5)

    if not captured[0]:
        log("  FAIL: No image captured")
        QTimer.singleShot(500, QApplication.instance().quit)
        return

    log(f"  Captured: {captured[0].size}")

    # Step 2: Start processing in background thread (crop + GIF)
    log("\n[2] Starting background processing...")
    def do_process():
        try:
            p.process_picture(captured[0])
        except Exception as e:
            log(f"  Process error: {e}")

    proc_thread = threading.Thread(target=do_process, daemon=True)
    proc_thread.start()

    # Step 3: Immediately open gallery
    log("\n[3] Opening gallery...")
    time.sleep(1)  # Brief pause for crop to start
    w._show_gallery_panel()
    QApplication.processEvents()
    time.sleep(0.5)
    QApplication.processEvents()

    panel = w._active_panel
    if not panel:
        log("  FAIL: Gallery panel not created")
        QTimer.singleShot(500, QApplication.instance().quit)
        return

    # Check if our file appears
    found_item = False
    if hasattr(panel, 'file_list') and panel.file_list:
        for i in range(panel.file_list.count()):
            item_text = panel.file_list.item(i).text()
            if capture_name in item_text:
                found_item = True
                log(f"  Found in gallery: '{item_text}'")
                panel.file_list.setCurrentRow(i)
                break

    screenshot(w, 'gallery_00_initial')
    log(f"  Item found: {found_item}")

    # Step 4: Take screenshots every 5 seconds for 60 seconds
    log("\n[4] Monitoring gallery for updates (60 seconds)...")
    start = time.time()
    shot_num = 1
    last_item_text = None
    last_preview_text = None
    gif_appeared = False

    while time.time() - start < 60:
        elapsed = int(time.time() - start)

        # Process events to let auto-refresh timer fire
        for _ in range(50):  # 50 * 100ms = 5 seconds
            QApplication.processEvents()
            time.sleep(0.1)

        elapsed = int(time.time() - start)

        # Check current state
        current_item = None
        if panel.file_list and panel.file_list.currentItem():
            current_item = panel.file_list.currentItem().text()

        # Check if GIF exists on disk
        gif_path = os.path.join(p.video_final_dir, f"{capture_name}.gif")
        gif_exists = os.path.exists(gif_path)
        gif_size = os.path.getsize(gif_path) if gif_exists else 0

        png_path = os.path.join(p.video_final_dir, f"{capture_name}.png")
        png_exists = os.path.exists(png_path)

        # Check what the preview label shows
        preview_info = "unknown"
        if hasattr(panel, 'preview_label'):
            if panel.preview_label.movie():
                preview_info = "QMovie (animated GIF)"
                gif_appeared = True
            elif panel.preview_label.pixmap() and not panel.preview_label.pixmap().isNull():
                preview_info = "QPixmap (static image)"
            else:
                preview_info = panel.preview_label.text() or "empty"

        screenshot(w, f'gallery_{shot_num:02d}_{elapsed}s')
        log(f"  [{elapsed}s] item='{current_item}' | gif_on_disk={gif_exists}({gif_size//1024}KB) | png={png_exists} | preview={preview_info}")

        if current_item != last_item_text:
            log(f"  >>> Item text changed: '{last_item_text}' -> '{current_item}'")
            last_item_text = current_item

        if gif_appeared:
            log(f"  >>> GIF appeared in preview at {elapsed}s!")
            break

        shot_num += 1

    # Step 5: Results
    log(f"\n[5] Results:")
    log(f"  GIF on disk: {os.path.exists(gif_path)}")
    log(f"  GIF appeared in preview: {gif_appeared}")
    log(f"  Processing thread alive: {proc_thread.is_alive()}")

    if not gif_appeared:
        log("  FAIL: Gallery did not auto-update to show the GIF")
        # Debug: check timer state
        if hasattr(panel, '_refresh_timer'):
            log(f"  Timer active: {panel._refresh_timer.isActive()}")
            log(f"  Timer interval: {panel._refresh_timer.interval()}ms")
    else:
        log("  PASS: Gallery auto-updated to show animated GIF")

    screenshot(w, 'gallery_final')

    # Save log
    with open(os.path.join(SCREENSHOT_DIR, 'test_log.txt'), 'w') as f:
        f.write('\n'.join(_log_lines))

    log(f"\n  Screenshots and log in {SCREENSHOT_DIR}")

    # Close
    w.close_panel()
    QTimer.singleShot(1000, QApplication.instance().quit)


if __name__ == '__main__':
    p = pimslo.PIMSLO()
    QTimer.singleShot(8000, lambda: run_test(p, p.window))

    p.window.show()
    p.window.setup_camera_preview()

    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()
    p.wifi_thread = threading.Thread(target=p.wifi_check, daemon=True)
    p.wifi_thread.start()

    sys.exit(p.qt_app.exec_())
