#!/usr/bin/env python3
"""Automated simulation screen walker for PyQt5 UI.

Launches PIMSLO in simulation mode, programmatically navigates every screen,
and takes screenshots for visual inspection.

Usage:
    DISPLAY=:0 python3 tests/test_sim_screens.py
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

SCREENSHOT_DIR = '/tmp/pimslo_sim_screenshots'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def take_screenshot(window, name):
    """Save a screenshot of the window."""
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        pixmap = window.grab()
        pixmap.save(path)
        print(f"  Screenshot saved: {path}")
    except Exception as e:
        print(f"  Screenshot failed ({name}): {e}")


def walk_screens(p, window):
    """Walk through all screens and take screenshots."""
    print("\n=== PIMSLO Simulation Screen Walker (PyQt5) ===\n")

    # 1. Main menu
    print("1. Main Menu")
    take_screenshot(window, '01_main_menu')

    # 2. Color settings
    print("2. Color Settings")
    window._show_color_panel()
    QApplication.processEvents()
    time.sleep(0.3)
    take_screenshot(window, '02_color_settings')

    # Close color
    window.close_panel()
    QApplication.processEvents()
    time.sleep(0.3)

    # 3. Gallery
    print("3. Gallery")
    window._show_gallery_panel()
    QApplication.processEvents()
    time.sleep(0.5)
    take_screenshot(window, '03_gallery')

    # Close gallery
    window.close_panel()
    QApplication.processEvents()
    time.sleep(0.3)

    # 4. Sync
    print("4. Sync")
    window._show_sync_panel()
    QApplication.processEvents()
    time.sleep(0.3)
    take_screenshot(window, '04_sync')

    # Close sync
    window.close_panel()
    QApplication.processEvents()
    time.sleep(0.3)

    # 5. Image Config
    print("5. Image Config")
    window._show_config_panel()
    QApplication.processEvents()
    time.sleep(0.3)
    take_screenshot(window, '05_image_config')

    # Show parallax sub-panel
    if hasattr(window, '_active_panel') and window._active_panel:
        panel = window._active_panel
        if hasattr(panel, '_show_parallax'):
            print("   - Parallax")
            panel._show_parallax()
            QApplication.processEvents()
            time.sleep(0.3)
            take_screenshot(window, '05b_parallax')

        if hasattr(panel, '_show_resolution'):
            print("   - Resolution")
            panel._show_resolution()
            QApplication.processEvents()
            time.sleep(0.3)
            take_screenshot(window, '05c_resolution')

        if hasattr(panel, '_show_framerate'):
            print("   - Framerate")
            panel._show_framerate()
            QApplication.processEvents()
            time.sleep(0.3)
            take_screenshot(window, '05d_framerate')

        if hasattr(panel, '_show_loop'):
            print("   - Loop")
            panel._show_loop()
            QApplication.processEvents()
            time.sleep(0.3)
            take_screenshot(window, '05e_loop')

    # Close config
    window.close_panel()
    QApplication.processEvents()
    time.sleep(0.3)

    # 6. Settings
    print("6. Settings")
    window._show_settings_panel()
    QApplication.processEvents()
    time.sleep(0.3)
    take_screenshot(window, '06_settings')

    # Close settings
    window.close_panel()
    QApplication.processEvents()
    time.sleep(0.3)

    # 7. Back to main
    print("7. Main Menu (restored)")
    take_screenshot(window, '07_main_menu_final')

    print(f"\n=== Done! Screenshots in {SCREENSHOT_DIR} ===\n")

    # Quit after screenshots
    QTimer.singleShot(1000, QApplication.instance().quit)


if __name__ == '__main__':
    p = pimslo.PIMSLO()

    # Schedule the screen walker after the window shows
    QTimer.singleShot(3000, lambda: walk_screens(p, p.window))

    # Show window and start event loop
    p.window.show()
    p.window.setup_camera_preview()

    # Start background threads (battery, wifi, etc.)
    p.battery_thread = threading.Thread(target=p.update_battery_text, daemon=True)
    p.battery_thread.start()
    p.wifi_thread = threading.Thread(target=p.wifi_check, daemon=True)
    p.wifi_thread.start()

    sys.exit(p.qt_app.exec_())
