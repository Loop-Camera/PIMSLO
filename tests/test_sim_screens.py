#!/usr/bin/env python3
"""Automated simulation screen walker.

Launches PIMSLO in simulation mode, programmatically clicks through every screen,
and takes screenshots for visual inspection.

Usage:
    DISPLAY=:0 python3 tests/test_sim_screens.py
"""
import sys
import os
import time
import threading

# Set up simulation before importing pimslo
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['pimslo.py', '--simulate']
os.chdir(_project_root)
sys.path.insert(0, _project_root)

from simulation import install_mocks
install_mocks()

# Now import pimslo
import pimslo

SCREENSHOT_DIR = '/tmp/pimslo_sim_screenshots'
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def take_screenshot(app, name):
    """Save a screenshot of the current app state."""
    path = os.path.join(SCREENSHOT_DIR, f'{name}.png')
    try:
        # Get the tkinter root window
        root = app.tk
        root.update_idletasks()
        root.update()
        # Use tkinter to grab the window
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
        # Fallback: try xdotool + import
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
    """Walk through all screens programmatically."""
    time.sleep(3)  # Wait for GUI to initialize
    app = p.app

    print("\n=== PIMSLO Simulation Screen Walker ===\n")

    # 1. Main menu
    print("1. Main Menu")
    app.update()
    take_screenshot(app, '01_main_menu')
    time.sleep(1)

    # 2. Color settings
    print("2. Color Settings")
    p.color_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '02_color_settings')
    time.sleep(0.5)

    # Enable saturation slider
    print("   - Toggling saturation")
    if hasattr(p, 'saturation_checkbox'):
        p.saturation_checkbox.value = 1
        p.toggle_slider(p.saturation_checkbox)
        app.update()
        time.sleep(0.3)
        take_screenshot(app, '02b_color_saturation_on')

    # Close color
    p.close_color()
    app.update()
    time.sleep(0.5)

    # 3. Gallery (with sample files)
    print("3. Gallery")
    p.gallery_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '03_gallery_list')

    # Navigate gallery
    if hasattr(p, 'file_listbox') and p.file_listbox and p.file_listbox.items:
        print("   - Gallery has files, navigating...")
        take_screenshot(app, '03b_gallery_first_item')

        # Next file
        print("   - Next file")
        p.next_file()
        app.update()
        time.sleep(0.3)
        take_screenshot(app, '03c_gallery_next')

        # Next again
        p.next_file()
        app.update()
        time.sleep(0.3)
        take_screenshot(app, '03d_gallery_next2')

        # Previous
        print("   - Previous file")
        p.previous_file()
        app.update()
        time.sleep(0.3)
        take_screenshot(app, '03e_gallery_prev')
    else:
        print("   - Gallery empty (no sample files)")
        take_screenshot(app, '03b_gallery_empty')

    # Close gallery
    p.close_gallery()
    app.update()
    time.sleep(0.5)

    # 4. Sync (should show file count from sample gallery)
    print("4. Sync")
    p.sync_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '04_sync')
    time.sleep(0.5)

    # Close sync
    p.close_sync()
    app.update()
    time.sleep(0.5)

    # 5. Image Config
    print("5. Image Config")
    p.image_config_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '05_image_config')
    time.sleep(0.5)

    # Click parallax
    print("   - Parallax settings")
    p.parralax_strength_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05b_parallax')

    # Click resolution
    print("   - Resolution settings")
    p.resolution_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05c_resolution')

    # Click framerate
    print("   - Framerate settings")
    p.framerate_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05d_framerate')

    # Click loop
    print("   - Loop settings")
    p.loop_fnc()
    app.update()
    time.sleep(0.3)
    take_screenshot(app, '05e_loop')

    # Close image config
    p.close_image_config_window()
    app.update()
    time.sleep(0.5)

    # 6. Settings
    print("6. Settings")
    p.settings_btn_function()
    app.update()
    time.sleep(0.5)
    take_screenshot(app, '06_settings')
    time.sleep(0.5)

    # Close settings
    p.close_settings()
    app.update()
    time.sleep(0.5)

    # Final main menu
    print("7. Back to Main Menu")
    take_screenshot(app, '07_main_menu_final')

    print(f"\n=== Done! Screenshots in {SCREENSHOT_DIR} ===\n")

    # Keep app open for 3 more seconds then quit
    time.sleep(3)
    app.destroy()


if __name__ == '__main__':
    p = pimslo.PIMSLO()

    # Run the screen walker in a thread
    walker = threading.Thread(target=walk_screens, args=(p,), daemon=True)
    walker.start()

    p.run()
