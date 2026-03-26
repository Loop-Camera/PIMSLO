#!/usr/bin/env python3
"""Test multiple sequential captures — verifies the capture loop works
more than once, each producing a GIF, with no crashes.

Takes 3 photos in sequence via the shutter button, waits for each to
complete processing, and verifies the GIF appears in the gallery.

Usage:
    pm2 stop pimslo
    DISPLAY=:0 python3 tests/test_multi_capture.py
"""
import sys
import os
import time
import threading
import glob

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(_project_root)
sys.path.insert(0, _project_root)

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_multi_capture_test'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
for f in os.listdir(SCREENSHOT_DIR):
    os.remove(os.path.join(SCREENSHOT_DIR, f))

_results = []
_log = []

def log(msg):
    _log.append(msg)
    print(msg)

def screenshot(window, name):
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        window.grab().save(path)
    except Exception:
        pass

def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    _results.append((name, status, detail))
    icon = "✓" if condition else "✗"
    log(f"  [{icon}] {name}" + (f" — {detail}" if detail and not condition else ""))


def run_test(p, w):
    log("\n" + "=" * 60)
    log("  Multi-Capture Test — 3 sequential photos")
    log("=" * 60)

    NUM_CAPTURES = 3
    captured_filenames = []
    video_dir = p.video_final_dir

    # Count existing GIFs before test
    existing_gifs = set(glob.glob(os.path.join(video_dir, "*.gif")))
    log(f"\n  Existing GIFs: {len(existing_gifs)}")

    for capture_num in range(1, NUM_CAPTURES + 1):
        log(f"\n[Capture {capture_num}/{NUM_CAPTURES}]")
        screenshot(w, f'capture_{capture_num}_00_before')

        # Press shutter and wait for capture to start
        log(f"  Pressing shutter...")
        w._on_shutter()

        # Wait for shutter flag to be consumed
        deadline = time.time() + 15
        while p.shutter and time.time() < deadline:
            QApplication.processEvents()
            time.sleep(0.1)

        shutter_consumed = not p.shutter
        check(f"Capture {capture_num}: shutter consumed", shutter_consumed)

        if not shutter_consumed:
            log(f"  ABORT: shutter not consumed after 15s")
            continue

        # Wait for placeholder to appear (process_picture creates it)
        log(f"  Waiting for placeholder...")
        time.sleep(5)
        QApplication.processEvents()

        # Find the new PNG placeholder
        current_pngs = set(glob.glob(os.path.join(video_dir, "*.png")))
        new_pngs = current_pngs - existing_gifs
        new_png_names = set(os.path.splitext(os.path.basename(f))[0] for f in new_pngs)
        new_names = new_png_names - set(captured_filenames)

        if new_names:
            newest = sorted(new_names, reverse=True)[0]
            captured_filenames.append(newest)
            log(f"  New file: {newest}")
        else:
            log(f"  WARNING: No new file detected")
            # Use p.filename as fallback (may be wrong)
            captured_filenames.append(f"UNKNOWN_{capture_num}")

        screenshot(w, f'capture_{capture_num}_01_processing')

        # Wait for the GIF to be created (up to 60 seconds)
        log(f"  Waiting for GIF creation (up to 60s)...")
        gif_found = False
        start_wait = time.time()
        while time.time() - start_wait < 60:
            QApplication.processEvents()
            time.sleep(2)

            # Check if any new GIF appeared
            current_gifs = set(glob.glob(os.path.join(video_dir, "*.gif")))
            new_gifs = current_gifs - existing_gifs
            new_gif_names = set(os.path.splitext(os.path.basename(f))[0] for f in new_gifs)

            if captured_filenames and captured_filenames[-1] in new_gif_names:
                gif_path = os.path.join(video_dir, f"{captured_filenames[-1]}.gif")
                gif_size = os.path.getsize(gif_path) if os.path.exists(gif_path) else 0
                elapsed = int(time.time() - start_wait)
                log(f"  GIF created at {elapsed}s: {gif_size // 1024}KB")
                gif_found = True
                break

        check(f"Capture {capture_num}: GIF created", gif_found,
              f"waited {int(time.time() - start_wait)}s")

        screenshot(w, f'capture_{capture_num}_02_complete')

        # Update existing set so next capture only looks for NEW files
        existing_gifs = set(glob.glob(os.path.join(video_dir, "*.gif")))

        # Brief pause before next capture
        if capture_num < NUM_CAPTURES:
            log(f"  Pausing 2s before next capture...")
            time.sleep(2)

    # Verify all GIFs exist
    log(f"\n[Verification]")
    log(f"  Captured filenames: {captured_filenames}")
    for i, fn in enumerate(captured_filenames):
        gif_path = os.path.join(video_dir, f"{fn}.gif")
        exists = os.path.exists(gif_path)
        size = os.path.getsize(gif_path) if exists else 0
        check(f"GIF {i+1} ({fn}) exists and non-empty",
              exists and size > 0, f"exists={exists}, size={size}")

    check(f"All {NUM_CAPTURES} unique filenames", len(set(captured_filenames)) == NUM_CAPTURES,
          f"got {len(set(captured_filenames))}: {captured_filenames}")

    # Open gallery and verify all appear
    log(f"\n[Gallery Check]")
    w._show_gallery_panel()
    QApplication.processEvents()
    time.sleep(1)
    QApplication.processEvents()

    panel = w._active_panel
    if panel and hasattr(panel, 'file_list') and panel.file_list:
        gallery_items = [panel.file_list.item(i).text().replace(" ⏳", "")
                        for i in range(panel.file_list.count())]
        for fn in captured_filenames:
            check(f"Gallery contains {fn}", fn in gallery_items,
                  f"gallery has {len(gallery_items)} items")
    screenshot(w, 'gallery_final')

    w.close_panel()
    QApplication.processEvents()

    # Summary
    log("\n" + "=" * 60)
    passed = sum(1 for _, s, _ in _results if s == "PASS")
    failed = sum(1 for _, s, _ in _results if s == "FAIL")
    log(f"  Results: {passed}/{len(_results)} passed, {failed} failed")
    if failed:
        log(f"\n  FAILURES:")
        for name, status, detail in _results:
            if status == "FAIL":
                log(f"    ✗ {name}" + (f" — {detail}" if detail else ""))
    log("=" * 60)
    log(f"\n  Screenshots in {SCREENSHOT_DIR}")

    # Save log
    with open(os.path.join(SCREENSHOT_DIR, 'test_log.txt'), 'w') as f:
        f.write('\n'.join(_log))

    QTimer.singleShot(1000, QApplication.instance().quit)


if __name__ == '__main__':
    p = pimslo.PIMSLO()
    QTimer.singleShot(8000, lambda: run_test(p, p.window))

    p.window.show()
    p.window.setup_camera_preview()

    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()
    if not pimslo.SIMULATE:
        p.preview_picture_thread = threading.Thread(target=p.pic_preview, daemon=True)
        p.preview_picture_thread.start()
    else:
        p._sim_preview_thread = threading.Thread(target=p._sim_capture_loop, daemon=True)
        p._sim_preview_thread.start()
    p.gpio_thread = threading.Thread(target=p.gpio_switch, daemon=True)
    p.gpio_thread.start()
    p.wifi_thread = threading.Thread(target=p.wifi_check, daemon=True)
    p.wifi_thread.start()

    sys.exit(p.qt_app.exec_())
