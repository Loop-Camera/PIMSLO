#!/usr/bin/env python3
"""Automated real device screen walker.

Launches PIMSLO with real hardware, programmatically clicks through every screen,
takes screenshots, and optionally captures a test photo.

Must be run on the Raspberry Pi with the display connected and PM2 pimslo stopped.

Usage:
    pm2 stop pimslo
    DISPLAY=:0 python3 tests/test_real_screens.py
    pm2 start pimslo.sh
"""
import sys
import os
import time
import threading

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(_project_root)
sys.path.insert(0, _project_root)

import pimslo

SCREENSHOT_DIR = '/tmp/pimslo_real_screenshots'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def take_screenshot(app, name):
    """Save a screenshot of the current app state."""
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        root = app.tk
        root.update_idletasks()
        root.update()
        x = root.winfo_rootx()
        y = root.winfo_rooty()
        w = root.winfo_width()
        h = root.winfo_height()
        from PIL import ImageGrab
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        img.save(path)
        print(f"  Screenshot saved: {path}")
    except Exception as e:
        print(f"  Screenshot failed ({name}): {e}")
        try:
            import subprocess
            wid = subprocess.check_output(
                ['xdotool', 'search', '--name', 'PIMSLO'], text=True
            ).strip().split('\n')[0]
            subprocess.run(['import', '-window', wid, path], check=True)
            print(f"  Screenshot saved (fallback): {path}")
        except Exception as e2:
            print(f"  Screenshot fallback also failed: {e2}")


def walk_screens(p):
    """Walk through all screens programmatically and take screenshots."""
    time.sleep(8)  # Wait for camera preview to initialize
    app = p.app

    print("\n=== PIMSLO Real Device Screen Walker ===\n")

    # 1. Main menu
    print("1. Main Menu (with camera preview)")
    app.update()
    take_screenshot(app, '01_main_menu')
    time.sleep(1)

    # 2. Color settings
    print("2. Color Settings")
    p.color_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '02_color_settings')

    # Enable saturation
    print("   - Toggling saturation")
    if hasattr(p, 'saturation_checkbox'):
        p.saturation_checkbox.value = 1
        p.toggle_slider(p.saturation_checkbox)
        app.update()
        time.sleep(0.3)
        take_screenshot(app, '02b_color_saturation_on')

    p.close_color()
    app.update()
    time.sleep(0.5)

    # 3. Gallery
    print("3. Gallery")
    p.gallery_btn_function()
    app.update()
    time.sleep(1)
    take_screenshot(app, '03_gallery')

    p.close_gallery()
    app.update()
    time.sleep(0.5)

    # 4. Sync
    print("4. Sync")
    p.sync_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '04_sync')

    p.close_sync()
    app.update()
    time.sleep(0.5)

    # 5. Image Config
    print("5. Image Config")
    p.image_config_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '05_image_config')

    # Parallax
    print("   - Parallax")
    p.parralax_strength_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05b_parallax')

    # Resolution
    print("   - Resolution")
    p.resolution_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05c_resolution')

    # Framerate
    print("   - Framerate")
    p.framerate_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05d_framerate')

    # Loop
    print("   - Loop")
    p.loop_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05e_loop')

    p.close_image_config_window()
    app.update()
    time.sleep(0.5)

    # 6. Settings
    print("6. Settings")
    p.settings_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '06_settings')

    p.close_settings()
    app.update()
    time.sleep(0.5)

    # 7. Back to main menu
    print("7. Main Menu (restored)")
    time.sleep(1)
    take_screenshot(app, '07_main_menu_restored')

    print(f"\n=== Done! Screenshots in {SCREENSHOT_DIR} ===")
    print("Review screenshots to verify all screens render correctly.\n")

    time.sleep(3)
    app.destroy()


if __name__ == '__main__':
    p = pimslo.PIMSLO()
    walker = threading.Thread(target=walk_screens, args=(p,), daemon=True)
    walker.start()
    p.run()
