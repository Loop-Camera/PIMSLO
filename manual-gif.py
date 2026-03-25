import os
import subprocess
import time
import sys
from PIL import Image
import argparse


class GIFConversionError(Exception):
    """Exception raised for errors during GIF/MP4 conversion."""
    pass


def validate_input_file(file_path):
    """Validate that an input file exists and is readable.
    
    Args:
        file_path: Path to the input file
        
    Returns:
        bool: True if file is valid
        
    Raises:
        GIFConversionError: If file doesn't exist or is not readable
    """
    if not os.path.exists(file_path):
        raise GIFConversionError(f"Input file not found: {file_path}")
    if not os.path.isfile(file_path):
        raise GIFConversionError(f"Path is not a file: {file_path}")
    if not os.access(file_path, os.R_OK):
        raise GIFConversionError(f"Input file is not readable: {file_path}")
    return True


def run_ffmpeg_command(command, max_retries=3, retry_delay=1.0):
    """Execute FFmpeg command with retry logic.
    
    Args:
        command: FFmpeg command string to execute
        max_retries: Maximum number of retry attempts
        retry_delay: Delay in seconds between retries
        
    Returns:
        subprocess.CompletedProcess: The result of the command
        
    Raises:
        GIFConversionError: If command fails after all retries
    """
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            result = subprocess.run(
                command,
                shell=True,
                check=True,
                capture_output=True,
                text=True
            )
            return result
        except subprocess.CalledProcessError as e:
            last_error = e
            if attempt < max_retries:
                time.sleep(retry_delay)
    
    error_msg = f"FFmpeg command failed after {max_retries} attempts"
    if last_error and last_error.stderr:
        error_msg += f": {last_error.stderr[:200]}"
    raise GIFConversionError(error_msg)


def crop_picture(pic_path, pic_dir, parallax_strength=0.2):
    """Crop an image into 4 sections with parallax effect.
    
    Args:
        pic_path: Path to the input image
        pic_dir: Directory to save cropped images
        parallax_strength: Parallax effect strength (0.0 to 1.0)
        
    Returns:
        list: Paths to the 4 cropped images
        
    Raises:
        GIFConversionError: If cropping fails
    """
    validate_input_file(pic_path)
    os.makedirs(pic_dir, exist_ok=True)
    
    crop_commands = [
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:0" {os.path.join(pic_dir, f"{str(1).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:0" {os.path.join(pic_dir, f"{str(2).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:0:in_h/2" {os.path.join(pic_dir, f"{str(3).zfill(4)}.png")}',
        f'ffmpeg -hide_banner -loglevel error -i {pic_path} -y -vf "crop=in_w/2:in_h/2:in_w/2:in_h/2" {os.path.join(pic_dir, f"{str(4).zfill(4)}.png")}'
    ]
    
    cropped_paths = []
    for index, command in enumerate(crop_commands, start=1):
        run_ffmpeg_command(command)
        cropped_pic_path = os.path.join(pic_dir, f"{str(index).zfill(4)}.png")
        
        if os.path.exists(cropped_pic_path):
            cropped_paths.append(cropped_pic_path)
            crop_and_save_image(cropped_pic_path, index, parallax_strength=parallax_strength)
    
    if len(cropped_paths) != 4:
        raise GIFConversionError(f"Expected 4 cropped images, got {len(cropped_paths)}")
    
    return cropped_paths


def crop_and_save_image(image_path, image_index, total_images=4, parallax_strength=0.2):
    """Apply parallax effect to a cropped image section.
    
    The parallax effect varies based on the image position:
    - Image 1 (leftmost): minimal left crop, maximal right crop
    - Image 2: moderate left crop, moderate right crop
    - Image 3: moderate right crop, moderate left crop
    - Image 4 (rightmost): maximal left crop, minimal right crop
    
    Args:
        image_path: Path to the input image
        image_index: Index of the image (1-4)
        total_images: Total number of images (default 4)
        parallax_strength: Strength of parallax effect (0.0 to 1.0)
        
    Raises:
        GIFConversionError: If image processing fails
    """
    if not 0 <= parallax_strength <= 1.0:
        raise GIFConversionError(f"Parallax strength must be between 0.0 and 1.0, got {parallax_strength}")
    
    if not 1 <= image_index <= total_images:
        raise GIFConversionError(f"Image index must be between 1 and {total_images}, got {image_index}")
    
    try:
        image = Image.open(image_path)
        original_width, original_height = image.size
        
        crop_ratio = (image_index - 1) / (total_images - 1)
        left_crop = crop_ratio * (original_width * parallax_strength)
        right_crop = (1 - crop_ratio) * (original_width * parallax_strength)
        
        cropped_image = image.crop(
            (left_crop, 0, original_width - right_crop, original_height))
        
        output_path = os.path.join(os.path.dirname(image_path), os.path.basename(image_path))
        cropped_image.save(output_path)
    except Exception as e:
        raise GIFConversionError(f"Failed to process image {image_path}: {e}")


def create_gif(pic_dir, gif_path, gif_framerate=4, loop_count=8):
    """Create a GIF from cropped images using FFmpeg concat.
    
    The GIF plays images in forward order (1,2,3,4) then backward (3,2,1)
    to create a smooth wiggling 3D effect.
    
    Args:
        pic_dir: Directory containing the cropped images
        gif_path: Path to save the output GIF
        gif_framerate: Frame rate for the GIF (1-30)
        loop_count: Number of loops (-1 for infinite)
        
    Raises:
        GIFConversionError: If GIF creation fails
    """
    validate_directory(pic_dir)
    
    input_file = os.path.join(pic_dir, "input.txt")
    create_concat_list(pic_dir, input_file)
    
    gif_command = (
        f'ffmpeg -hide_banner -loglevel error '
        f'-r {gif_framerate} -f concat -safe 0 -i "{input_file}" '
        f'-vf "fps={gif_framerate}" -y -c:v gif -loop {loop_count} {gif_path}'
    )
    
    try:
        run_ffmpeg_command(gif_command)
        if not os.path.exists(gif_path):
            raise GIFConversionError(f"Failed to create GIF: output file not found")
    except GIFConversionError:
        raise
    except Exception as e:
        raise GIFConversionError(f"Failed to create GIF: {e}")


def create_concat_list(pic_dir, output_file):
    """Create FFmpeg concat list file with forward and backward image sequence.
    
    Args:
        pic_dir: Directory containing the images
        output_file: Path to write the concat list
    """
    with open(output_file, 'w') as f:
        # Forward order: 0001, 0002, 0003, 0004
        for i in range(1, 5):
            f.write(f"file '{os.path.join(pic_dir, f'{i:04d}.png')}'\n")
        # Backward order: 0003, 0002, 0001 (skip first and last to avoid duplication)
        for i in range(3, 0, -1):
            f.write(f"file '{os.path.join(pic_dir, f'{i:04d}.png')}'\n")


def create_mp4_from_gif(gif_path, mp4_path, loop_count=9):
    """Convert a GIF to MP4 video.
    
    Args:
        gif_path: Path to the input GIF
        mp4_path: Path to save the output MP4
        loop_count: Number of times to loop the GIF (-1 for infinite)
        
    Raises:
        GIFConversionError: If MP4 conversion fails
    """
    validate_input_file(gif_path)
    
    mp4_command = (
        f'ffmpeg -hide_banner -loglevel error '
        f'-stream_loop {loop_count} -i {gif_path} '
        f'-c:v libx264 -crf 18 -pix_fmt yuv420p -y {mp4_path}'
    )
    
    try:
        run_ffmpeg_command(mp4_command)
        if not os.path.exists(mp4_path):
            raise GIFConversionError(f"Failed to create MP4: output file not found")
    except GIFConversionError:
        raise
    except Exception as e:
        raise GIFConversionError(f"Failed to convert to MP4: {e}")


def validate_directory(dir_path):
    """Validate that a directory exists and is readable.
    
    Args:
        dir_path: Path to the directory
        
    Raises:
        GIFConversionError: If directory is invalid
    """
    if not os.path.exists(dir_path):
        raise GIFConversionError(f"Directory not found: {dir_path}")
    if not os.path.isdir(dir_path):
        raise GIFConversionError(f"Path is not a directory: {dir_path}")
    if not os.access(dir_path, os.R_OK | os.W_OK):
        raise GIFConversionError(f"Directory is not readable/writable: {dir_path}")


def create_stereoscopic_gif(
    input_image,
    output_gif=None,
    output_mp4=None,
    output_dir=None,
    parallax_strength=0.2,
    gif_framerate=4,
    gif_loop_count=8,
    mp4_loop_count=9,
    validate_ffmpeg=True
):
    """Create a stereoscopic GIF (and optionally MP4) from a single input image.
    
    This is the main API function for the full pipeline. It handles all steps:
    1. Crop input image into 4 sections
    2. Apply parallax effect to each section
    3. Create GIF with forward/backward sequence
    4. Optionally convert GIF to MP4
    
    Args:
        input_image: Path to the input PNG/JPEG image
        output_gif: Path for output GIF (default: input_image.gif)
        output_mp4: Path for output MP4 (default: None, not created)
        output_dir: Directory for intermediate images (default: same as input)
        parallax_strength: Parallax effect strength (0.0 to 1.0, default 0.2)
        gif_framerate: GIF frame rate (1-30, default 4)
        gif_loop_count: Number of GIF loops (-1 for infinite, default 8)
        mp4_loop_count: Number of MP4 loops (-1 for infinite, default 9)
        validate_ffmpeg: Check for FFmpeg availability (default True)
        
    Returns:
        dict: Paths to created files:
            - gif_path: Path to output GIF
            - mp4_path: Path to output MP4 (None if not created)
            - images_dir: Path to intermediate images
            
    Raises:
        GIFConversionError: If any step fails
    """
    if validate_ffmpeg:
        if not validate_ffmpeg_available():
            raise GIFConversionError("FFmpeg is required but not installed")
    
    input_image = os.path.abspath(input_image)
    output_dir = output_dir or os.path.dirname(input_image) or '.'
    output_dir = os.path.abspath(output_dir)
    
    if output_gif is None:
        base_name = os.path.splitext(os.path.basename(input_image))[0]
        output_gif = os.path.join(output_dir, f"{base_name}_stereo.gif")
    
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        # Step 1: Crop into 4 sections with parallax
        cropped_images = crop_picture(input_image, output_dir, parallax_strength)
        
        # Step 2: Create GIF
        create_gif(output_dir, output_gif, gif_framerate, gif_loop_count)
        
        # Step 3: Optionally create MP4
        mp4_path = None
        if output_mp4:
            mp4_path = os.path.abspath(output_mp4)
            create_mp4_from_gif(output_gif, mp4_path, mp4_loop_count)
        
        return {
            'gif_path': output_gif,
            'mp4_path': mp4_path,
            'images_dir': output_dir,
            'cropped_images': cropped_images
        }
        
    except GIFConversionError:
        raise
    except Exception as e:
        raise GIFConversionError(f"Failed to create stereoscopic GIF: {e}")


def validate_ffmpeg_available():
    """Check if FFmpeg is available in the system PATH.
    
    Returns:
        bool: True if FFmpeg is available, False otherwise
    """
    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            shell=False,
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return False


def get_image_dimensions(image_path):
    """Get the dimensions of an image without fully loading it.
    
    Args:
        image_path: Path to the image file
        
    Returns:
        tuple: (width, height) in pixels
        
    Raises:
        GIFConversionError: If image cannot be read
    """
    validate_input_file(image_path)
    try:
        with Image.open(image_path) as img:
            return img.size
    except Exception as e:
        raise GIFConversionError(f"Cannot read image dimensions: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert a PNG image to GIF and MP4.")
    parser.add_argument("-i", "--input", type=str, default="captured.png",
                        help="Path to the input PNG image (default: captured.png)")
    parser.add_argument("-g", "--gif", type=str, default="output.gif",
                        help="Path to the output GIF (default: output.gif)")
    parser.add_argument("-m", "--mp4", type=str, default="output.mp4",
                        help="Path to the output MP4 (default: output.mp4)")
    parser.add_argument("-o", "--output-dir", type=str, default=None,
                        help="Directory for intermediate images (default: same as input)")
    parser.add_argument("-p", "--parallax", type=float, default=0.2,
                        help="Parallax effect strength (0.0 to 1.0, default: 0.2)")
    parser.add_argument("-f", "--framerate", type=int, default=4,
                        help="GIF framerate (1-30, default: 4)")
    parser.add_argument("-l", "--loops", type=int, default=8,
                        help="Number of GIF loops (-1 for infinite, default: 8)")
    parser.add_argument("--mp4-loops", type=int, default=9,
                        help="Number of MP4 loops (-1 for infinite, default: 9)")
    parser.add_argument("--no-ffmpeg-check", action="store_true",
                        help="Skip FFmpeg availability check")
    args = parser.parse_args()

    try:
        result = create_stereoscopic_gif(
            input_image=args.input,
            output_gif=args.gif,
            output_mp4=args.mp4,
            output_dir=args.output_dir,
            parallax_strength=args.parallax,
            gif_framerate=args.framerate,
            gif_loop_count=args.loops,
            mp4_loop_count=args.mp4_loops,
            validate_ffmpeg=not args.no_ffmpeg_check
        )
        print(f"Created GIF: {result['gif_path']}")
        if result['mp4_path']:
            print(f"Created MP4: {result['mp4_path']}")
        print(f"Intermediate images: {result['images_dir']}")
        print(f"Cropped images: {len(result['cropped_images'])} files")
    except GIFConversionError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)
