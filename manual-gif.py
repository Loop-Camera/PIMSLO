import os
import subprocess
import time
from PIL import Image
import argparse


def crop_picture(pic_path, pic_dir):
    # FFmpeg commands to crop the picture into 4 sections
    crop_commands = [
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:0" {os.path.join(pic_dir, f"{str(1).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:0" {os.path.join(pic_dir, f"{str(2).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:in_h/2" {os.path.join(pic_dir, f"{str(3).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:in_h/2" {os.path.join(pic_dir, f"{str(4).zfill(4)}.png")}'
    ]

    for index, command in enumerate(crop_commands, start=1):
        subprocess.run(command, shell=True, check=True)
        time.sleep(0.1)  # Wait a bit for the command to fully execute

        # Dynamic crop for each cropped section
        cropped_pic_path = os.path.join(pic_dir, f"{str(index).zfill(4)}.png")
        crop_and_save_image(cropped_pic_path, index)


def crop_and_save_image(image_path, image_index, total_images=4):
    parralax_effect_strength = 0.2  # Adjust this value as needed
    image = Image.open(image_path)
    original_width, original_height = image.size

    crop_ratio = (image_index - 1) / (total_images - 1)
    left_crop = crop_ratio * (original_width * parralax_effect_strength)
    right_crop = (1 - crop_ratio) * (original_width * parralax_effect_strength)

    cropped_image = image.crop(
        (left_crop, 0, original_width - right_crop, original_height))

    new_name = f'{os.path.basename(image_path)}'
    output_path = os.path.join(os.path.dirname(image_path), new_name)
    cropped_image.save(output_path)


def create_gif(pic_dir, gif_path, gif_framerate=4, loop_count=8):
    print(pic_dir)
    # Create a file with the following text inside it
    with open(os.path.join(pic_dir, "input.txt"), "w") as f:
      for i in range(1, 5):
          f.write(f"file '{os.path.join(pic_dir, f'{i:04d}.png')}'\n")
      for i in range(3, 0, -1):
          f.write(f"file '{os.path.join(pic_dir, f'{i:04d}.png')}'\n")

    # Create a GIF from the pictures
    gif_command = f'ffmpeg -hide_banner -loglevel error -r {gif_framerate} -f concat -safe 0 -i "input.txt" -vf "fps={gif_framerate}" -y -c:v gif -loop {loop_count} {gif_path}'
    subprocess.run(gif_command, shell=True, check=True)
    time.sleep(0.1)


def create_mp4_from_gif(gif_path, mp4_path):
    # Convert GIF to MP4
    mp4_command = f'ffmpeg -hide_banner -loglevel error -stream_loop 9 -i {gif_path} -c:v libx264 -crf 18 -pix_fmt yuv420p {mp4_path}'
    subprocess.run(mp4_command, shell=True, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert a PNG image to GIF and MP4.")
    parser.add_argument("-i", "--input", type=str, default="captured.png",
                        help="Path to the input PNG image (default: captured.png)")
    parser.add_argument("-g", "--gif", type=str, default="output.gif",
                        help="Path to the output GIF (default: output.gif)")
    parser.add_argument("-m", "--mp4", type=str, default="output.mp4",
                        help="Path to the output MP4 (default: output.mp4)")
    args = parser.parse_args()

    pic_path = args.input
    pic_dir = "."
    gif_path = args.gif
    mp4_path = args.mp4

    # Create the directory for cropped images if it doesn't exist
    os.makedirs(pic_dir, exist_ok=True)

    # Crop the picture into 4 separate images
    crop_picture(pic_path, pic_dir)

    # Create a GIF from the cropped images
    create_gif(pic_dir, gif_path)

    # Create an MP4 from the GIF
    create_mp4_from_gif(gif_path, mp4_path)
