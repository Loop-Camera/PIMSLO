"""
Image and video processing for PIMSLO
Handles FFmpeg operations, GIF creation, and media processing
"""

import os
import time
import subprocess
import shutil
from PIL import Image
from pimslo_config import PARALLAX_VALUES


class PimsloProcessing:
    """Processing class for PIMSLO media operations"""
    
    def __init__(self, config):
        self.config = config
        self.quit_retrying = False
        
    def crop_picture(self, pic_path, pic_dir, keep_raws=False):
        """Crop picture into 4 quadrants using FFmpeg"""
        # FFmpeg commands to crop the picture into 4 sections
        crop_commands = [
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:0" {os.path.join(pic_dir, "0001.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:0" {os.path.join(pic_dir, "0002.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:in_h/2" {os.path.join(pic_dir, "0003.png")}',
            f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:in_h/2" {os.path.join(pic_dir, "0004.png")}'
        ]

        retry_count = 0
        max_retries = 3
        self.quit_retrying = False

        while retry_count < max_retries and not self.quit_retrying:
            try:
                for index, command in enumerate(crop_commands, start=1):
                    subprocess.run(command, shell=True, check=True)
                    time.sleep(0.1)  # Wait a bit for the command to fully execute

                    # Dynamic crop for each cropped section
                    cropped_pic_path = os.path.join(pic_dir, f"{str(index).zfill(4)}.png")

                    # Check if the cropped image file exists and is not empty
                    if not os.path.exists(cropped_pic_path) or os.path.getsize(cropped_pic_path) == 0:
                        raise Exception(f"Cropped image {cropped_pic_path} was not created or is empty")

                    self.crop_and_save_image(cropped_pic_path, index)

                # remove the original picture
                if keep_raws:
                    print(f"Keeping {pic_path}")
                else:
                    print(f"Removing {pic_path}")
                    os.remove(pic_path)

                break  # Exit the loop if all cropped images are created successfully

            except Exception as e:
                retry_count += 1
                print(f"(crop_picture) Error: {str(e)}")
                # Note: Error UI handling should be done by the main module
                if hasattr(self, 'on_crop_error') and self.on_crop_error:
                    self.on_crop_error(str(e), retry_count, max_retries)
                time.sleep(3)

        return self.quit_retrying

    def crop_and_save_image(self, image_path, image_index, total_images=4):
        """Apply parallax effect to cropped images"""
        try:
            image = Image.open(image_path)
            width, height = image.size
            
            # Get parallax strength from config
            parallax_strength = PARALLAX_VALUES.get(self.config.get("parralax_strength", "Normal"), 0.2)
            print(f"(crop_and_save_image) Parallax Strength: {parallax_strength}")

            # Calculate crop based on parallax strength and image index
            if parallax_strength == 0:
                # No parallax, use the entire image
                cropped_image = image
            else:
                # Calculate crop values based on image index and parallax strength
                crop_percentage = parallax_strength * ((image_index - 1) / (total_images - 1) - 0.5)
                crop_pixels = int(width * crop_percentage)
                
                left = max(0, crop_pixels)
                right = min(width, width + crop_pixels)
                top = 0
                bottom = height
                
                cropped_image = image.crop((left, top, right, bottom))

            cropped_image.save(image_path)
            print(f"(crop_and_save_image) Cropped and saved: {image_path}")
            
        except Exception as e:
            print(f"(crop_and_save_image) Error processing {image_path}: {str(e)}")

    def create_gif(self, pic_dir, gif_path, mp4_path=None, framerate=None, loop_count=None):
        """Create GIF and optionally MP4 from image sequence"""
        try:
            os.chdir(pic_dir)
            
            # Default values if not provided
            if framerate is None:
                framerate = self.config.get("gif_framerate", 10)
            if loop_count is None:
                loop_count = self.config.get("loop_count", 0)
            
            format_option = self.config.get("format", "gif")
            
            # Generate palette for GIF
            palette_gen_command = f'ffmpeg -i %04d.png -vf "fps={framerate},scale=960:-1:flags=lanczos,palettegen" palette.png'
            subprocess.run(palette_gen_command, shell=True, check=True)
            
            # Create GIF
            gif_command = f'ffmpeg -stream_loop {loop_count} -framerate {framerate} -i %04d.png -i palette.png -lavfi "fps={framerate},scale=960:-1:flags=lanczos[x];[x][1:v]paletteuse" -y {gif_path}'
            subprocess.run(gif_command, shell=True, check=True)
            
            print(f"(create_gif) GIF created: {gif_path}")
            
            # Create MP4 if requested
            if format_option == "mp4" and mp4_path:
                mp4_command = f'ffmpeg -stream_loop {loop_count} -framerate {framerate} -i %04d.png -c:v libx264 -pix_fmt yuv420p -vf "scale=960:-1" -y {mp4_path}'
                subprocess.run(mp4_command, shell=True, check=True)
                print(f"(create_gif) MP4 created: {mp4_path}")
            
            # Clean up palette
            if os.path.exists("palette.png"):
                os.remove("palette.png")
                
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"(create_gif) FFmpeg error: {str(e)}")
            return False
        except Exception as e:
            print(f"(create_gif) Error: {str(e)}")
            return False

    def process_video_frames(self, video_path, output_dir, framerate=15):
        """Process video into frames for GIF creation"""
        try:
            # Extract frames from video
            frame_command = f'ffmpeg -i {video_path} -vf "fps={framerate}" {output_dir}/frame_%04d.png'
            subprocess.run(frame_command, shell=True, check=True)
            
            # Process each frame for quadrant extraction
            frame_files = sorted([f for f in os.listdir(output_dir) if f.startswith('frame_')])
            
            for i, frame in enumerate(frame_files):
                frame_path = os.path.join(output_dir, frame)
                # Determine which quadrant to extract based on frame number
                quadrant = (i % 4) + 1
                
                # Crop to specific quadrant
                if quadrant == 1:
                    crop_filter = "crop=in_w/2:in_h/2:0:0"
                elif quadrant == 2:
                    crop_filter = "crop=in_w/2:in_h/2:in_w/2:0"
                elif quadrant == 3:
                    crop_filter = "crop=in_w/2:in_h/2:0:in_h/2"
                else:
                    crop_filter = "crop=in_w/2:in_h/2:in_w/2:in_h/2"
                
                output_frame = os.path.join(output_dir, f'{i+1:04d}.png')
                crop_command = f'ffmpeg -i {frame_path} -vf "{crop_filter}" -y {output_frame}'
                subprocess.run(crop_command, shell=True, check=True)
                
                # Remove original frame
                os.remove(frame_path)
            
            return True
            
        except Exception as e:
            print(f"(process_video_frames) Error: {str(e)}")
            return False

    def create_video_command(self, duration, resolution, framerate, output_path, vflip=True):
        """Create libcamera-vid command for video recording"""
        width, height = resolution
        duration_ms = int(duration * 1000)
        
        command = [
            'libcamera-vid',
            '-t', str(duration_ms),
            '--width', str(width),
            '--height', str(height),
            '--framerate', str(framerate),
            '-o', output_path,
            '--codec', 'h264'
        ]
        
        if vflip:
            command.append('--vflip')
        
        return command

    def combine_video_segments(self, segments, output_path):
        """Combine multiple video segments into one"""
        try:
            # Create a list file for FFmpeg concat
            list_path = os.path.join(os.path.dirname(output_path), 'segments.txt')
            with open(list_path, 'w') as f:
                for segment in segments:
                    f.write(f"file '{segment}'\n")
            
            # Combine videos
            combine_command = f'ffmpeg -f concat -safe 0 -i {list_path} -c copy {output_path}'
            subprocess.run(combine_command, shell=True, check=True)
            
            # Clean up
            os.remove(list_path)
            
            return True
            
        except Exception as e:
            print(f"(combine_video_segments) Error: {str(e)}")
            return False

    def bulk_process_directory(self, originals_folder, pic_dir, video_dir, final_dir):
        """Process all pending images in the originals folder"""
        processed_count = 0
        
        for folder_name in os.listdir(originals_folder):
            folder_path = os.path.join(originals_folder, folder_name)

            # Check if it's a directory
            if os.path.isdir(folder_path):
                pic_path = os.path.join(folder_path, "captured.png")

                # Check if the captured.png file exists in this folder
                if os.path.exists(pic_path):
                    # Check if the file is empty
                    if os.path.getsize(pic_path) == 0:
                        print(f"Empty file found and deleted: {pic_path}")
                        os.remove(pic_path)
                    else:
                        print(f"(bulk_process): captured.png found in {folder_path}")
                        
                        # Set up directories for this file
                        file_pic_dir = os.path.join(pic_dir, folder_name)
                        os.makedirs(file_pic_dir, exist_ok=True)
                        
                        # Process the image
                        if not self.crop_picture(pic_path, file_pic_dir, self.config.get("raws", False)):
                            
                            # Create GIF
                            gif_path = os.path.join(final_dir, f"{folder_name}.gif")
                            mp4_path = os.path.join(final_dir, f"{folder_name}.mp4") if self.config.get("format") == "mp4" else None
                            
                            if self.create_gif(file_pic_dir, gif_path, mp4_path):
                                processed_count += 1

                    shutil.rmtree(folder_path)
                    print(f"(bulk_process) Deleted folder: {folder_path}")

                else:
                    print(f"(bulk_process) No captured.png found in {folder_path}")
                    shutil.rmtree(folder_path)
        
        return processed_count


# Utility functions for video processing
def kill_ffmpeg_processes():
    """Kill any running FFmpeg processes"""
    subprocess.run(['pkill', '-f', 'ffmpeg'], stderr=subprocess.DEVNULL)


def get_video_duration(video_path):
    """Get duration of a video file"""
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', 
             '-of', 'default=noprint_wrappers=1:nokey=1', video_path],
            capture_output=True, text=True
        )
        return float(result.stdout.strip())
    except:
        return 0.0