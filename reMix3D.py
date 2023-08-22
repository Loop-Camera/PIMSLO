import os
import time
import subprocess
#import picamera

# Settings
resolution = (3840, 2160)
framerate = 21
recording_duration = 2  # in seconds
current_date = time.strftime("%Y%m%d_%H%M%S")

print(current_date)
# Directories
pic_dir = f"/home/pi/Pictures/raw/{current_date}"
video_raw_dir = f"/home/pi/Videos/raw/{current_date}"
video_final_dir = "/home/pi/Videos/final"

# Create directories if they don't exist
os.makedirs(pic_dir, exist_ok=True)
os.makedirs(video_raw_dir, exist_ok=True)
os.makedirs(video_final_dir, exist_ok=True)

# Record the video
video_combined_path = os.path.join(video_raw_dir, "combined_video.h264")
#with picamera.PiCamera(resolution=resolution, framerate=framerate) as camera:
#    camera.start_preview()
#    time.sleep(2)  # 2 seconds of preview
#    camera.start_recording(video_combined_path)
#    time.sleep(recording_duration)
#    camera.stop_recording()
#    camera.stop_preview()
subprocess.call(['libcamera-vid', '-t', '4000','--width', '1920', '--height', '1080', '-o', video_combined_path])
# Split the combined video into four parts
video_names = ["top_left", "top_right", "bottom_left", "bottom_right"]
crop_commands = [
    f'ffmpeg -hide_banner -loglevel error -i {video_combined_path} -vf "crop=960:540:0:0" -c:v libx264 {os.path.join(video_raw_dir, "top_left.mp4")}',
    f'ffmpeg -hide_banner -loglevel error -i {video_combined_path} -vf "crop=960:540:960:0" -c:v libx264 {os.path.join(video_raw_dir, "top_right.mp4")}',
    f'ffmpeg -hide_banner -loglevel error -i {video_combined_path} -vf "crop=960:540:0:540" -c:v libx264 {os.path.join(video_raw_dir, "bottom_left.mp4")}',
    f'ffmpeg -hide_banner -loglevel error -i {video_combined_path} -vf "crop=960:540:960:540" -c:v libx264 {os.path.join(video_raw_dir, "bottom_right.mp4")}'
]

print("Cropping Video")
for command in crop_commands:
    subprocess.run(command, shell=True)

# Extract frames from each video
for video_name in video_names:
    video_path = os.path.join(video_raw_dir, f"{video_name}.mp4")
    frame_dir = os.path.join(pic_dir, f"{video_name}_frames")
    os.makedirs(frame_dir, exist_ok=True)
    print("extracting frames")
    subprocess.run(f'ffmpeg -hide_banner -loglevel error -i {video_path} -vf "fps=15" {os.path.join(frame_dir, "frame%04d.png")}', shell=True)

# Reorder frames in the desired sequence
frames = []
frame_dirs = [os.path.join(pic_dir, f"{video_name}_frames") for video_name in video_names]
frame_count = len(os.listdir(frame_dirs[0]))

print('Reording Frames')
for i in range(1, frame_count + 1):
    for frame_dir in frame_dirs:
        frames.append(os.path.join(frame_dir, f"frame{i:04d}.png"))

# Save the list of ordered frames to a text file
print("Writing Frame Order to Text File")
frame_list_path = os.path.join(video_raw_dir, "frame_list.txt")
with open(frame_list_path, "w") as f:
    for frame in frames:
        f.write(f"file '{frame}'\n")
print("Making Final Video")
# Combine the frames into the final video
final_video_path = os.path.join(video_final_dir, f"{current_date}_spliced_video.mp4")
subprocess.run(f'ffmpeg -hide_banner -loglevel error -safe 0 -f concat -i {frame_list_path} -c:v libx264 -vf "fps=30" {final_video_path}', shell=True)

# Cleanup: delete raw pictures and videos
subprocess.run(f"rm -r {pic_dir}", shell=True)
subprocess.run(f"rm -r {video_raw_dir}", shell=True)

