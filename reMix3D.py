import os
import sys
import time
import subprocess
import threading
import shutil
from rainbowio import colorwheel
from adafruit_seesaw import seesaw, neopixel, rotaryio, digitalio
from adafruit_extended_bus import ExtendedI2C as I2C
from guizero import App, Text, Window, Picture, PushButton, Box, ListBox, ButtonGroup
from os import popen, path, remove
import socket

global BATTERY

def get_charging():
    global CHARGING
    output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    if(output):
        if 'battery_charging: true' in output:
            CHARGING = True
        else:
            CHARGING = False
    else:
        CHARGING = False
        
def get_battery():
    global BATTERY
    output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    if(output):
        BATTERY = output.capitalize().strip("\n").split(" ")
        
        # Extract and convert the battery value to an integer
        try:
            battery_value = int(float(BATTERY[1]))
        except ValueError:
            return "Invalid Battery Value"

        # Format and return
        return f"BATTERY: {battery_value}%"
    else:
        return ""
    
class ReMix3D(threading.Thread):
    def __init__(self, resolution=(1920, 1080), framerate=15):
        super().__init__()
        self.debug = True
        self.resolution = resolution
        self.framerate = framerate
        self.recording = False
        self.current_file_index = 0
        self.current_date = time.strftime("%Y%m%d_%H%M%S")
        self.video_final_dir = "/home/pi/Videos/final"
        self.usb_option = None
        
        # Initialize GPIOs and peripherals
        self.setup_gpio()
        self.led_off()
        
        # cleanup old files
        self.cleanup()
        
        self.app = App(layout="grid", title="Remix3D",
                       bg="black", width=800, height=480)

        # Make application fullscreen and remove the cursor
        self.app.tk.attributes("-fullscreen", True)
        self.app.tk.config(cursor="none")
        print("Setup Complete")

    def initialize_main_menu(self):
        print("(initialize_main_menu)Initialize Main Menu")
            
        menu_box = Box(self.app, layout="grid", grid=[0, 0])
        # Create buttons with width and height to fill their grid cells
        btn_width = 47  # half of 800, which is the app's width
        btn_height = 10  # half of 400, which is the approx app's height

        self.video_btn = PushButton(menu_box, text="Video", command=self.process_video, grid=[0, 0], width=btn_width, height=btn_height)
        self.picture_btn = PushButton(menu_box, text="Picture", command=self.process_picture, grid=[0, 1], width=btn_width, height=btn_height)
        self.gallery_btn = PushButton(menu_box, text="Gallery", command=self.gallery_btn_function, grid=[1, 0], width=btn_width, height=btn_height)
        self.settings_btn = PushButton(menu_box, text="Settings", command=self.settings_btn_function, grid=[1, 1], width=btn_width, height=btn_height)
        
        self.video_btn.text_color = "white"
        self.picture_btn.text_color = "white"
        self.gallery_btn.text_color = "white"
        self.settings_btn.text_color = "white"

        # Make each button stretch to fill its grid cell
        self.video_btn.tk.grid(sticky='nesw')
        self.picture_btn.tk.grid(sticky='nesw')
        self.gallery_btn.tk.grid(sticky='nesw')
        self.settings_btn.tk.grid(sticky='nesw')

        # Configure the grid weights to make the grid cells stretch to fill the entire Box
        menu_box.tk.grid_rowconfigure(0, weight=1)
        menu_box.tk.grid_rowconfigure(1, weight=1)
        menu_box.tk.grid_columnconfigure(0, weight=1)
        menu_box.tk.grid_columnconfigure(1, weight=1)
        self.battery = Text(self.app, color="white", grid=[
                0, 2], text="\n"+ get_battery(), size=18)

    def delete_all_files(self):
        rm_command = "rm -rf " + self.video_final_dir + "/*"
        subprocess.run(rm_command, shell=True, check=True)
        print("(delete_all_files) All files deletes")
        # List only .mp4 and .gif files in the directory
        self.files = []
        # Create a ListBox in Column 0, Row 0
        self.file_listbox = ListBox(self.gallery_window, items=self.files, grid=[0,0], width=400, height=300, command=self.show_preview)
        self.file_listbox.text_color = "white"
        self.gallery_window.update()
        self.gallery_window.show()

    def delete_file(self):
        # Delete the selected file and update the list
        if self.file_listbox.value:
            os.remove(os.path.join(self.video_final_dir, self.file_listbox.value))
            self.file_listbox.remove(self.file_listbox.value)
            if self.current_file_index > 0:
                self.current_file_index -= 1

    def next_file(self):
        # Navigate to the next file in the list
        if self.current_file_index < len(self.file_listbox.items) - 1:
            self.current_file_index += 1
            self.file_listbox.value = self.file_listbox.items[self.current_file_index]
            self.show_preview(self.file_listbox.value)

    def previous_file(self):
        # Navigate to the previous file in the list
        if self.current_file_index > 0:
            self.current_file_index -= 1
            self.file_listbox.value = self.file_listbox.items[self.current_file_index]
            self.show_preview(self.file_listbox.value)

    def play_video(self, file_name):
        # Extract the file extension from the file_name
        _, file_extension = os.path.splitext(file_name)

        # Check if the file extension is '.mp4'
        if file_extension.lower() == '.mp4':
            # Play the video using an external player (vlc for Raspberry Pi)
            video_path = os.path.join(self.video_final_dir, file_name)
            subprocess.Popen(["vlc", "--play-and-exit", "--no-video-title-show", "--fullscreen", "--qt-minimal-view", video_path])
        else:
            print(f"File {file_name} is not an MP4 video. Skipping.")
            return
                           
    def close_gallery(self):
        # Destroy the gallery window
        self.gallery_window.hide()
    
    def close_settings(self):
        # Destroy the settings window
        self.settings_window.hide()
    
    def show_preview(self, file_name):
        base_name = os.path.splitext(file_name)[0]
        png_preview = os.path.join(self.video_final_dir, base_name + ".png")
        gif_preview = os.path.join(self.video_final_dir, base_name + ".gif")

        # Destroy existing preview, if it exists
        if hasattr(self, 'preview_picture'):
            self.preview_picture.destroy()

        # Check which preview exists, preferring gif over png
        if os.path.exists(gif_preview):
            preview_path = gif_preview
        elif os.path.exists(png_preview):
            preview_path = png_preview
        else:
            preview_path = None

        if preview_path:
            # Display the new preview image
            self.preview_picture = PushButton(self.gallery_window, image=preview_path, width=400, height=300, grid=[1, 0], command=lambda: self.play_video(file_name))
            if hasattr(self, 'preview_placeholder'):
                self.preview_placeholder.hide()  # Hide placeholder text when showing image
        else:
            # If preview doesn't exist, show a default placeholder or message
            if not hasattr(self, 'preview_placeholder'):
                self.preview_placeholder = Text(self.gallery_window, text="Preview unavailable", grid=[1, 0])
            else:
                self.preview_placeholder.value = "Preview unavailable"
                self.preview_placeholder.show()

    def gallery_btn_function(self):
        # Step 1: Create the gallery window
        if hasattr(self, 'gallery_window'):
            self.gallery_window.show()
        else:
            self.gallery_window = Window(self.app, title="Gallery", layout="grid", width=800, bg="black", height=480)
            self.gallery_window.tk.attributes("-fullscreen", True)
        
        # Step 2: Display the loading message
        loading_box = Box(self.gallery_window, layout="grid", width="fill", grid=[0,0], align="left")
        loading_text = Text(loading_box, grid=[0,0], text="...Loading Gallery...", color="white", size=26)
        loading_text.text_color = "white"
        
        # List only .mp4 and .gif files in the directory
        self.files = [f for f in os.listdir(self.video_final_dir) if os.path.isfile(os.path.join(self.video_final_dir, f)) and f.lower().endswith(('.mp4', '.gif'))]

        for file in self.files:
            if file.endswith(".mp4"):
                video_path = os.path.join(self.video_final_dir, file)
                preview_path = os.path.join(self.video_final_dir, os.path.splitext(file)[0] + ".png")
                
                # Only generate if preview doesn't exist
                if not os.path.exists(preview_path):
                    cmd_duration = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path]
                    duration = float(subprocess.check_output(cmd_duration).decode('utf-8').strip())
                    
                    # Calculate midpoint
                    midpoint = duration / 2
                    print("Midpoint", midpoint)
                    subprocess.run(["ffmpeg", "-hide_banner", "-i", video_path, "-vframes", "1", preview_path], check=True)

        # Step 3: Hide the loading message after previews are generated
        loading_text.hide()
            
        # Create a ListBox in Column 0, Row 0
        self.file_listbox = ListBox(self.gallery_window, items=self.files, grid=[0,0], width=400, height=300, command=self.show_preview)
        self.file_listbox.text_color = "white"
        
        # Set the value of file_listbox to the first file
        if self.file_listbox.items:  # Check if there are any items in the list
            self.file_listbox.value = self.file_listbox.items[0]
            self.current_file_index = 0  # Set the current file index to the first file
            self.show_preview(self.file_listbox.value)  # Display the preview for the first file
        
        # Navigation buttons in a Box at Row 2
        button_box = Box(self.gallery_window, layout="grid", grid=[0,2,2,1], width="fill", height="fill")  # colspan set to 2
        prev_btn = PushButton(button_box, text="Previous", grid=[0,0], width=18, height=3, command=self.previous_file)
        next_btn = PushButton(button_box, text="Next", grid=[1,0], width=18, height=3,command=self.next_file)
        delete_btn = PushButton(button_box, text="Delete", grid=[2,0], width=18, height=3,command=self.delete_file)
        delete_all_btn = PushButton(button_box, text="Delete All", grid=[3,0], width=18, height=3, command=self.delete_all_files)
        
        # Home button in Row 3
        home_btn = PushButton(self.gallery_window, text="Home", grid=[0,3,2,1], width=8, height=4, align="bottom", command=self.close_gallery)  # colspan set to 2
        
        # Set text colors for buttons
        for btn in [prev_btn, next_btn, delete_btn, home_btn, delete_all_btn]:
            btn.text_color = "white"
        # Placeholder for Preview Window in Column 1, Row 0 (will be filled by show_preview function)
        self.preview_placeholder = Text(self.gallery_window, text="", grid=[1, 0])
        
    def settings_btn_function(self):
        if hasattr(self, 'settings_window'):
            self.settings_window.show()
        else:
            # Step 1: Create the gallery window
            self.settings_window = Window(self.app, title="Settings", layout="grid", width=800, bg="black", height=480)
            self.settings_window.tk.attributes("-fullscreen", True)

        # Create a centered wrapper box
        wrapper_box = Box(self.settings_window, layout="grid", grid=[0,0], width=800, height=480, align="top")
        # USB Settings Title
        Text(wrapper_box, text="SETTINGS", grid=[0,0], size=30, font="Arial", color="white", bg="black")
        
        # RClone Sync Button
        rclone_btn = PushButton(wrapper_box, text="Sync - RClone", grid=[0,1], command=self.sync_rclone_function)

        # USB Settings Title
        Text(wrapper_box, text="USB Settings", grid=[0,2], size=24, font="Arial", color="white", bg="black")

        # USB ButtonGroup Options
        self.usb_options = ButtonGroup(wrapper_box, options=[["Save Only to USB", "USB_ONLY"], ["Save to USB and Local", "USB_LOCAL"]], grid=[0,3], selected="USB_ONLY", horizontal=True, command=self.usb_settings)

        # Resolution Title
        self.resolution_text = Text(wrapper_box, text="Resolution", grid=[0,4], size=24, font="Arial", color="white", bg="black")

        # Resolution ButtonGroup Options
        if self.resolution[1] == 1080:
            res_option = "1080p"
        elif self.resolution[1] == 720:
            res_option = "720p"
        else:
            res_option = "1080p"
        self.resolution_options = ButtonGroup(wrapper_box, options=[["1080p", "1080p"], ["720p", "720p"]], grid=[0,5], selected=res_option, horizontal=True, command=self.resolution_settings)
        self.resolution_text.value = f"Resolution: {self.resolution_options.value_text}"
        
        # Home button in Row 3
        home_btn = PushButton(wrapper_box, text="Home", grid=[0,6], width="fill", align="bottom", command=self.close_settings)
        
        # Set text colors for buttons
        for btn in [rclone_btn, self.usb_options, self.resolution_options, home_btn]:
            btn.text_color = "white"       
        

    def usb_settings(self):
        self._usb_option = self.usb_options.value
        return

    def resolution_settings(self):
        if self.resolution_options.value == "1080p":
            self.resolution = (1920, 1080)
        elif self.resolution_options.value == "720p":
            self.resolution = (1280, 720)
        else:
            # Handle invalid option here
            pass
            
        # Update resolution settings in GUI
        self.resolution_text.value = f"Resolution: {self.resolution_options.value}"
    
    def sync_rclone_function(self):
        pass

    def update_battery_text(self):
        time.sleep(5)
        while True:
            self.battery.value = "\n" + get_battery()
            time.sleep(5)

    def check_wifi(self):
        self.interrupt = False
        global IP_ADDR
        # Pull all the Network Information
        gw = popen("ip -4 route show default").read().split()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((gw[2], 0))
            IP_ADDR = str(s.getsockname()[0])
            self.gateway = gw[2]
            self.host = socket.gethostname()
            self.ssid = popen("iwgetid -r").read()
            self.wifi_error = False
        except IndexError:
            IP_ADDR = "192.168.1.1"
            self.gateway = "192.168.1.1"
            self.ssid = "ReMix3D"
            self.host = socket.gethostname()
            self.moment_wifi_conf = popen(
                "pm2 restart sol-wifi-conf --no-autorestart").read()
            self.wifi_error = True

    def run(self):
        self.initialize_main_menu()
        self.battery_thread = threading.Thread(target=self.update_battery_text, daemon=True)
        self.battery_thread.start()
        self.app.display()
        time.sleep(5)
        self.check_wifi()
        
    def kill_recording(self):
        print("Killing Recording...")
        if self.video_process:
            print("Video Process Found...")
            self.video_process.terminate()  # Send a termination signal to the process
            self.video_process.wait()       # Wait for the process to finish
        subprocess.Popen(['pkill', 'libcamera-vid']).wait()
        self.led_off()
        return

    def kill_still(self):
        print("Killing Pictures...")
        if self.video_process:
            print("Picture Process Found...")
            self.video_process.terminate()  # Send a termination signal to the process
            self.video_process.wait()       # Wait for the process to finish
        subprocess.Popen(['pkill', 'libcamera-still']).wait()
        self.led_off()
        return
            
    def setup_gpio(self):
        try:
            self.i2c = I2C(1)
            print("(setup_gpio) Setup i2c")
        except Exception as e:
            print(f"(setup_gpio) Error initializing I2C: {e}. Trying different I2C bus.")
            sys.exit(1)

        try:
            # For Rotary Encoder
            self.seesaw = seesaw.Seesaw(self.i2c, addr=0x36)
            self.seesaw.pin_mode(24, self.seesaw.INPUT_PULLUP)
            self.rotary_encoder_button = digitalio.DigitalIO(self.seesaw, 24)
            print("(setup_gpio) Rotary Encoder Enabled")
        except Exception as e:
            print(f"(setup_gpio) Error initializing Rotary Encoder: {e}")
            sys.exit(1)

        try:
            # Neopixel
            self.pixel = neopixel.NeoPixel(self.seesaw, 6, 1)
            print("(setup_gpio) Neopixel Enabled")
        except Exception as e:
            print(f"(setup_gpio) Error initializing Neopixel: {e}")
            sys.exit(1)

        try:
            self.encoder = rotaryio.IncrementalEncoder(self.seesaw)
            print("(setup_gpio) Finish Adding Event Detects")
        except Exception as e:
            print(f"(setup_gpio) Error initializing Incremental Encoder: {e}")
            sys.exit(1)

    def red_led_on(self):
        self.pixel.fill(colorwheel(0))
        self.pixel.brightness = 0.1
        
    def green_led_on(self, brightness):
        self.pixel.fill(colorwheel(80))
        self.pixel.brightness = brightness
    
    def blue_led_on(self):
        self.pixel.fill(colorwheel(170))
        self.pixel.brightness = 0.1

    def orange_led_on(self):
        self.pixel.fill(colorwheel(25))
        self.pixel.brightness = 0.1
        
    def led_off(self):
        self.pixel.brightness = 0
        
    def setup_directories(self):
        self.current_date = time.strftime("%Y%m%d_%H%M%S")
        self.pic_dir = f"/home/pi/Pictures/raw/{self.current_date}"
        self.video_raw_dir = f"/home/pi/Videos/raw/{self.current_date}"
        self.originals_dir = f"/home/pi/Pictures/originals/{self.current_date}"
        os.makedirs(self.originals_dir, exist_ok=True)
        os.makedirs(self.pic_dir, exist_ok=True)
        os.makedirs(self.video_raw_dir, exist_ok=True)
        os.makedirs(self.video_final_dir, exist_ok=True)
        self.video_combined_path = os.path.join(self.video_raw_dir, "combined_video.h264")


    def record_video(self):
        print("(record_video) Starting Recording")

        self.video_process = subprocess.Popen(
            'libcamera-vid -t 0 --inline --intra ' + str(self.framerate) + " --framerate " + str(self.framerate) + ' --vflip --width ' + str(self.resolution[0]) +' --height ' + str(self.resolution[1]) +' -o' + self.video_combined_path + ' --qt-preview',
            shell=True)
        self.red_led_on()
        self.recording = True
        time.sleep(3)
        subprocess.Popen(['xdotool', 'key', 'alt+F11'])


    def crop_video(self):
        print("(crop_video) Cropping Video")
        video_names = ["top_left", "top_right", "bottom_left", "bottom_right"]
        crop_commands = [
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=960:540:0:0" -c:v libx264 {os.path.join(self.video_raw_dir, "top_left.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=960:540:960:0" -c:v libx264 {os.path.join(self.video_raw_dir, "top_right.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=960:540:0:540" -c:v libx264 {os.path.join(self.video_raw_dir, "bottom_left.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=960:540:960:540" -c:v libx264 {os.path.join(self.video_raw_dir, "bottom_right.mp4")}'
        ]

        print("Cropping Video")
        for command in crop_commands:
            subprocess.run(command, shell=True)
            time.sleep(0.25)

        return video_names

    def extract_frames(self, video_names):
        for video_name in video_names:
            video_path = os.path.join(self.video_raw_dir, f"{video_name}.mp4")
            frame_dir = os.path.join(self.pic_dir, f"{video_name}_frames")
            os.makedirs(frame_dir, exist_ok=True)
            print("extracting frames")
            subprocess.run(f'ffmpeg -hide_banner -loglevel error -i {video_path} -vf "fps=15" {os.path.join(frame_dir, "frame%04d.png")}', shell=True)
            time.sleep(1)

    def reorder_and_combine_frames(self, video_names):
        frames = []
        frame_dirs = [os.path.join(self.pic_dir, f"{video_name}_frames") for video_name in video_names]
        frame_count = len(os.listdir(frame_dirs[0]))

        print('(reorder_and_combine_frames)Reordering Frames')
        for i in range(1, frame_count + 1):
            for frame_dir in frame_dirs:
                frames.append(os.path.join(frame_dir, f"frame{i:04d}.png"))

        # Save the list of ordered frames to a text file
        print("(reorder_and_combine_frames)Writing Frame Order to Text File")
        frame_list_path = os.path.join(self.video_raw_dir, "frame_list.txt")
        if(frame_list_path):
            with open(frame_list_path, "w") as f:
                for frame in frames:
                    f.write(f"file '{frame}'\n")
            print("(reorder_and_combine_frames)Making Final Video")
            final_video_path = os.path.join(self.video_final_dir, f"{self.current_date}.mp4")
            subprocess.run(f'ffmpeg -hide_banner -loglevel error -safe 0 -f concat -i {frame_list_path} -c:v libx264 -vf "fps={str(self.framerate)}" -y {final_video_path}', shell=True)        
            # TODO: Create a Low Quality Preview GIF using the MP4
            # Return that, so the user can see what they did
        else:
            print("(reorder_and_combine_frames): ERROR, no Frames List Path!")

    def cleanup(self):
        subprocess.run(f"rm -rf /home/pi/Pictures/raw/*", shell=True)
        subprocess.run(f"rm -rf /home/pi/Videos/raw/*", shell=True)

    def is_button_pressed(self):
        return not self.rotary_encoder_button.value

    def process_video(self):
        self.setup_directories()
        time.sleep(0.5)
        self.recorder_thread = threading.Thread(target=self.record_video)
        self.recorder_thread.start()
        previous_value = self.encoder.position
        print(f"(process_video) previous_value: {previous_value}")
        print("(process_video) Recording Video")
        time.sleep(3)
        while True:
            time.sleep(1)
            current_value = self.encoder.position
            print(f"(process_video) current_value: {current_value}, previous_value: {previous_value}")
            if int(current_value) != int(previous_value):
                previous_value = current_value
            else:
                print("(process_video) Value hasn't changed, stopping recording")
                self.kill_recording()
                self.recorder_thread.join()
                time.sleep(3)
                self.video_process = None
                print("(process_video) Allow time for video to finish encoding")
                break
        self.processing_window = Window(self.app, bg="black", width=800, height=480, layout="grid", title="Processing")
        self.processing_window.tk.attributes("-fullscreen", True)
        self.title_text = Text(self.processing_window, color="white", text="Processing...", size=30, grid=[0,0])
        step_text = Text(self.processing_window, color="white", text="", size=18, grid=[0,1])
        self.green_led_on(0.1)
        step_text.value = "Cropping video..."
        self.processing_window.update()
        self.processing_window.show()
        video_names = self.crop_video()
        self.green_led_on(0.2)
        step_text.value = "Extracting frames..."
        self.processing_window.update()
        self.processing_window.show()
        self.extract_frames(video_names)
        self.green_led_on(0.3)
        step_text.value = "Reordering and combining frames..."
        self.processing_window.update()
        self.processing_window.show()
        self.reorder_and_combine_frames(video_names)
        self.green_led_on(0.5)
        # cleanup old files and setup new directories
        step_text.value = "Cleaning up..."
        self.processing_window.update()
        self.processing_window.show()
        self.cleanup()
        time.sleep(1)
        self.led_off()
        self.processing_window.destroy()
        print("(process_video)Cleanup and return to main menu")
        
    def process_picture(self):
        self.setup_directories()
        time.sleep(0.25)
        # Run libcamera-still command
        pic_path = os.path.join(self.pic_dir, "captured.png")
        print("(process_picture)", pic_path)
        command = [
            "libcamera-still",
            "-o", pic_path,
            "--vflip", "--width", str(self.resolution[0]) ,"--height", str(self.resolution[1]),
            "--qt-preview",
            "-t", "0",
            "--autofocus-speed", 'fast',
            '--autofocus-mode', 'continuous', 
            "-k"
        ]
        self.red_led_on()
    
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        print(f"Running command: {' '.join(command)}")
        time.sleep(3)
        subprocess.Popen(['xdotool', 'key', 'alt+F11'])
        
        print("Waiting for rotary encoder...")
        
        if self.rotary_encoder_full_revolution():
            print("Rotary encoder triggered. Sending input to subprocess...")
            try:
                stdout, stderr = process.communicate(input=b'\n', timeout=5)
                if stdout:
                    print(f"STDOUT: {stdout}")
                if stderr:
                    print(f"STDERR: {stderr}")
            except subprocess.TimeoutExpired:
                print("(process_picture)Timed out!")
            if process.poll() is None:
                print("Killing and terminating the process.")
                process.kill()
                process.terminate()
            else:
                print("Process already terminated.")
                subprocess.Popen(['pkill', 'libcamera-still']).wait()
        self.processing_window = Window(self.app, bg="black", width=800, height=480, layout="grid", title="Processing")
        self.processing_window.tk.attributes("-fullscreen", True)
        self.title_text = Text(self.processing_window, color="white", text="Processing...", size=30, grid=[0,0])
        step_text = Text(self.processing_window, color="white", text="", size=18, grid=[0,1])
        self.green_led_on(0.1)
        # copy the original picture to the self.originals_dir
        self.original_pic_path = shutil.copy2(pic_path, self.originals_dir)
        print("(crop_picture) Copied original picture to originals directory")
        # show the original picture for 3 seconds
        step_text.value = "ORIG: " + self.original_pic_path
        Picture(self.processing_window, image=self.original_pic_path, grid=[0,2], width=600, height=400)
        self.processing_window.update()
        self.processing_window.show()
        print("(process_picture)Cropping Picture And Extracting Frames")
        step_text.value = "Cropping picture and extrating frames..."
        self.processing_window.update()
        self.processing_window.show()
        # Crop the picture
        self.crop_picture(pic_path)
        self.green_led_on(0.3)
        print("(process_picture) Creating GIF")
        step_text.value = "Creating GIF..."
        self.processing_window.update()
        self.processing_window.show()
        self.create_gif()
        self.green_led_on(0.5)
        # show the newly created GIF on the screen
        step_text.value = "GIF: " + self.gif_path
        Picture(self.processing_window, image=self.gif_path, grid=[0,2], width=600, height=400)
        
        start_time = time.time()

        while time.time() - start_time < 5:
            self.processing_window.update()
            self.processing_window.show()
            time.sleep(0.25)  # sleep for a short time to prevent high CPU usage
        
        # cleanup old files and setup new directories
        self.processing_window.update()
        self.processing_window.show()
        # self.cleanup()
        self.led_off()
        self.processing_window.destroy()
        print("(process_picture)Cleanup and return to main menu")
        
    def rotary_encoder_full_revolution(self):
        time.sleep(2)
        previous_value = abs(int(self.encoder.position))
        while True:
            time.sleep(0.5)
            current_value = abs(int(self.encoder.position))
            print(f"(rotary_encoder_full_revolution) current_value: {current_value}, previous_value: {previous_value}")
            if (current_value > previous_value + 18 ) or (current_value < previous_value - 18 ):
                return True  
    
    def crop_picture(self, pic_path):
        # FFmpeg commands to crop the picture into 4 sections
        crop_commands = [
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=960:540:0:0" {os.path.join(self.pic_dir, "0001.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=960:540:960:0" {os.path.join(self.pic_dir, "0002.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=960:540:0:540" {os.path.join(self.pic_dir, "0003.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=960:540:960:540" {os.path.join(self.pic_dir, "0004.png")}'
        ]

        for command in crop_commands:
            subprocess.run(command, shell=True, check=True)
            time.sleep(0.25)

        # remove the original picture
        os.remove(pic_path)

    def create_gif(self):
        # Create a gif from the pictures
        self.gif_path = os.path.join(self.video_final_dir, f"{self.current_date}.gif")
        gif_command = f'ffmpeg -hide_banner -loglevel error -r 2 -i {self.pic_dir}/%04d.png -vf "fps=2" -y -c:v gif -loop 5 {self.gif_path}'
        print("(create_gif)", gif_command)
        subprocess.run(gif_command, shell=True, check=True)
        time.sleep(0.25)
        

if __name__ == '__main__':
    try:
        print("Running ReMix3D Application")
        # Close any lingering instance of libcamera-vid
        subprocess.Popen(['pkill', 'libcamera-vid']).wait()
        # Close any lingering instance of ffmpeg
        subprocess.Popen(['pkill', 'ffmpeg']).wait()
        remix_3D = ReMix3D()
        remix_3D.run()
    except KeyboardInterrupt:
        print("CTRL+C Pressed (Keyboard Interrupt)")
        # Close any lingering instance of libcamera-vid
        subprocess.Popen(['pkill', 'libcamera-vid']).wait()
        # Close any lingering instance of ffmpeg
        subprocess.Popen(['pkill', 'ffmpeg']).wait()
        print("Closed libcamera-vid, ffmpeg, and exiting...")
        sys.exit(0)