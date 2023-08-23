import os
import sys
import time
import subprocess
import threading
from rainbowio import colorwheel
from adafruit_seesaw import seesaw, neopixel, rotaryio, digitalio
from adafruit_extended_bus import ExtendedI2C as I2C
from guizero import App, Text, Window, Picture, PushButton, Box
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
        BATTERY = output.capitalize().strip("\n")
        if BATTERY == "Battery: 100":
            return BATTERY + "%"
        else:
            return BATTERY[0:13]+"%"
    else:
        return ""
    
class ReMix3D(threading.Thread):
    def __init__(self, resolution=(1920, 1080), framerate=15):
        super().__init__()
        self.resolution = resolution
        self.framerate = framerate
        self.recording = False
        self.current_date = time.strftime("%Y%m%d_%H%M%S")
        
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
        self.picture_btn = PushButton(menu_box, text="Picture", grid=[0, 1], width=btn_width, height=btn_height)
        self.gallery_btn = PushButton(menu_box, text="Gallery", grid=[1, 0], width=btn_width, height=btn_height)
        self.settings_btn = PushButton(menu_box, text="Settings", grid=[1, 1], width=btn_width, height=btn_height)
        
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
        self.pic_dir = f"/home/pi/Pictures/raw/{self.current_date}"
        self.video_raw_dir = f"/home/pi/Videos/raw/{self.current_date}"
        self.video_final_dir = "/home/pi/Videos/final"
        os.makedirs(self.pic_dir, exist_ok=True)
        os.makedirs(self.video_raw_dir, exist_ok=True)
        os.makedirs(self.video_final_dir, exist_ok=True)
        self.video_combined_path = os.path.join(self.video_raw_dir, "combined_video.h264")


    def record_video(self):
        print("(record_video) Starting Recording")

        self.video_process = subprocess.Popen(
            'libcamera-vid -t 0 --inline --intra ' + str(self.framerate) + " --framerate " + str(self.framerate) + ' --vflip --width 1920 --height 1080 -o' + self.video_combined_path + ' --qt-preview',
            shell=True)
        self.red_led_on()
        self.recording = True
        time.sleep(2)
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
            time.sleep(1)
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
        with open(frame_list_path, "w") as f:
            for frame in frames:
                f.write(f"file '{frame}'\n")
        print("(reorder_and_combine_frames)Making Final Video")
        final_video_path = os.path.join(self.video_final_dir, f"{self.current_date}_spliced_video.mp4")
        subprocess.run(f'ffmpeg -hide_banner -loglevel error -safe 0 -f concat -i {frame_list_path} -c:v libx264 -vf "fps=30" -y {final_video_path}', shell=True)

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
        self.title_text = Text(self.processing_window, color="white", text="Processing...\n\n\n", size=34, grid=[0,0])
        step_text = Text(self.processing_window, color="white", text="", size=26, grid=[0,1])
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