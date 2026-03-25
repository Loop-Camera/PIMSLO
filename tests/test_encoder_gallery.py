#!/usr/bin/env python3
"""Test rotary encoder gallery navigation.

Simulates encoder rotation while the gallery is open and verifies
the selected item changes accordingly.

Usage:
    pm2 stop pimslo
    DISPLAY=:0 python3 tests/test_encoder_gallery.py
"""
import sys
import os
import time
import threading
from unittest.mock import MagicMock

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['pimslo.py', '--simulate']
os.chdir(_project_root)
sys.path.insert(0, _project_root)

from simulation import install_mocks
install_mocks()

import pimslo
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer

SCREENSHOT_DIR = '/tmp/pimslo_encoder_gallery_test'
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
    print("  Rotary Encoder Gallery Navigation Test")
    print("=" * 60 + "\n")

    # Setup mock encoder
    mock_encoder = MagicMock()
    mock_encoder.position = 0
    p.encoder = mock_encoder
    p.has_rotary_encoder = True
    p.previous_value = 0
    p.current_value = 0

    mock_button = MagicMock()
    mock_button.value = True  # Not pressed
    p.rotary_encoder_button = mock_button

    # Open gallery
    print("[1] Opening gallery")
    w._show_gallery_panel()
    QApplication.processEvents()
    time.sleep(0.5)
    QApplication.processEvents()

    panel = w._active_panel
    check("Gallery panel opened", panel is not None)

    if not panel or not hasattr(panel, 'file_list') or not panel.file_list:
        print("  No gallery panel or file list — aborting")
        QTimer.singleShot(500, QApplication.instance().quit)
        return

    file_count = panel.file_list.count()
    check("Gallery has files", file_count > 1, f"count={file_count}")
    screenshot(w, '01_gallery_initial')

    # Record initial selection
    initial_row = panel.file_list.currentRow()
    initial_item = panel.file_list.currentItem().text() if panel.file_list.currentItem() else None
    print(f"\n  Initial: row={initial_row}, item='{initial_item}'")

    # [2] Simulate encoder rotation clockwise (positive delta) — should go to Next
    print("\n[2] Simulating encoder rotation CW (next)")
    mock_encoder.position = 3  # Small rotation
    p.previous_value = 0

    # The encoder check happens in pic_preview thread which isn't running in sim.
    # So we call the encoder navigation method directly via the signal.
    # First, let's add the encoder movement and check if the gallery responds.
    if hasattr(w, '_on_encoder_moved'):
        w._on_encoder_moved(3)  # positive = next
        QApplication.processEvents()
    else:
        # The signal doesn't exist yet — this is what we need to build
        check("Encoder signal exists", False, "w._on_encoder_moved not found — needs implementation")

    after_cw_row = panel.file_list.currentRow()
    after_cw_item = panel.file_list.currentItem().text() if panel.file_list.currentItem() else None
    print(f"  After CW: row={after_cw_row}, item='{after_cw_item}'")
    check("CW rotation moved to next item", after_cw_row == initial_row + 1,
          f"expected row {initial_row + 1}, got {after_cw_row}")
    screenshot(w, '02_after_cw')

    # [3] Simulate encoder rotation CCW (negative delta) — should go to Previous
    print("\n[3] Simulating encoder rotation CCW (previous)")
    if hasattr(w, '_on_encoder_moved'):
        w._on_encoder_moved(-3)
        QApplication.processEvents()

    after_ccw_row = panel.file_list.currentRow()
    check("CCW rotation moved back", after_ccw_row == initial_row,
          f"expected row {initial_row}, got {after_ccw_row}")
    screenshot(w, '03_after_ccw')

    # [4] Multiple rotations — skip through several items
    print("\n[4] Multiple CW rotations")
    if hasattr(w, '_on_encoder_moved'):
        for i in range(3):
            w._on_encoder_moved(3)
            QApplication.processEvents()
            time.sleep(0.1)

    after_multi_row = panel.file_list.currentRow()
    check("Multiple CW moved 3 items", after_multi_row == initial_row + 3,
          f"expected row {initial_row + 3}, got {after_multi_row}")
    screenshot(w, '04_after_multi_cw')

    # [5] Rotation at boundary — shouldn't go past the end
    print("\n[5] Boundary check — rotate past end")
    if hasattr(w, '_on_encoder_moved'):
        # Go to last item
        panel.file_list.setCurrentRow(file_count - 1)
        QApplication.processEvents()
        w._on_encoder_moved(3)  # Try to go past end
        QApplication.processEvents()

    boundary_row = panel.file_list.currentRow()
    check("Can't go past last item", boundary_row == file_count - 1,
          f"expected {file_count - 1}, got {boundary_row}")

    # [6] Close gallery and verify encoder goes back to capture mode
    print("\n[6] Close gallery — encoder should be for capture again")
    w.close_panel()
    QApplication.processEvents()
    check("Gallery closed", w._active_panel is None)
    check("Interrupt cleared", not p.interrupt)
    screenshot(w, '06_gallery_closed')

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
