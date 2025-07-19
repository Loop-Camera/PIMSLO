"""
File synchronization for PIMSLO
Handles cloud sync via rclone and USB sync
"""

import os
import subprocess
import shutil
import glob
import psutil
import time
from pimslo_config import DRIVE_DIR, FINAL_PIC_DIR


class PimsloSync:
    """Sync class for PIMSLO file operations"""
    
    def __init__(self):
        self.drive_location = DRIVE_DIR
        self.final_pic_dir = FINAL_PIC_DIR
    
    def upload_to_google_drive(self, file_path, wifi_status, internet_status):
        """Upload file to Google Drive using rclone"""
        if wifi_status and internet_status:
            print("(upload_to_google_drive) Uploading to Google Drive")
            try:
                print("(upload_to_google_drive) Internet Connection Found")
                # Upload using rclone
                subprocess.run(["rclone", "copy", file_path, self.drive_location], check=True)
                print("(upload_to_google_drive) Upload successful")
                return True
            except Exception as e:
                print(f"(upload_to_google_drive) Error uploading: {str(e)}")
                return False
        else:
            print("(upload_to_google_drive) Wi-Fi not connected. Skipping upload.")
            return False
    
    def sync_usb(self, usb_path):
        """Sync files to USB drive"""
        if not usb_path:
            return False, "No USB drive found"
        
        try:
            # Create PIMSLO directory on USB if it doesn't exist
            usb_pimslo_dir = os.path.join(usb_path, "PIMSLO")
            os.makedirs(usb_pimslo_dir, exist_ok=True)
            
            # Get list of files to sync
            files_to_sync = []
            for ext in ['*.gif', '*.mp4']:
                files_to_sync.extend(glob.glob(os.path.join(self.final_pic_dir, ext)))
            
            # Copy files
            copied_count = 0
            for file_path in files_to_sync:
                dest_path = os.path.join(usb_pimslo_dir, os.path.basename(file_path))
                if not os.path.exists(dest_path):
                    shutil.copy2(file_path, dest_path)
                    copied_count += 1
                    print(f"(sync_usb) Copied: {os.path.basename(file_path)}")
            
            return True, f"Synced {copied_count} files to USB"
            
        except Exception as e:
            print(f"(sync_usb) Error: {str(e)}")
            return False, f"Error: {str(e)}"
    
    def sync_rclone(self):
        """Sync files to cloud using rclone"""
        try:
            # Check if rclone mount exists
            if not os.path.exists(self.drive_location):
                return False, "Rclone mount not found"
            
            # Get list of files to sync
            files_to_sync = []
            for ext in ['*.gif', '*.mp4']:
                files_to_sync.extend(glob.glob(os.path.join(self.final_pic_dir, ext)))
            
            # Upload files
            uploaded_count = 0
            for file_path in files_to_sync:
                try:
                    subprocess.run(["rclone", "copy", file_path, self.drive_location], check=True)
                    uploaded_count += 1
                    print(f"(sync_rclone) Uploaded: {os.path.basename(file_path)}")
                except:
                    print(f"(sync_rclone) Failed to upload: {os.path.basename(file_path)}")
            
            return True, f"Uploaded {uploaded_count} files to cloud"
            
        except Exception as e:
            print(f"(sync_rclone) Error: {str(e)}")
            return False, f"Error: {str(e)}"
    
    def cleanup_old_files(self, pic_dir, video_dir, keep_raws=False):
        """Clean up raw files after processing"""
        if keep_raws:
            print("(cleanup) Keeping raw files")
            return
        
        try:
            # Clean up picture directories
            if os.path.exists(pic_dir):
                subprocess.run(f"rm -rf {pic_dir}/*", shell=True)
                print(f"(cleanup) Cleaned up {pic_dir}")
            
            # Clean up video directories
            if os.path.exists(video_dir):
                subprocess.run(f"rm -rf {video_dir}/*", shell=True)
                print(f"(cleanup) Cleaned up {video_dir}")
                
        except Exception as e:
            print(f"(cleanup) Error: {str(e)}")


def check_usb_drives():
    """Check for mounted USB drives"""
    usb_paths = []
    
    for partition in psutil.disk_partitions():
        if 'removable' in partition.opts or '/media' in partition.mountpoint:
            # Check if it's a USB device
            if is_usb_drive(partition):
                usb_paths.append(partition.mountpoint)
    
    return usb_paths[0] if usb_paths else None


def is_usb_drive(partition):
    """Check if a partition is a USB drive"""
    try:
        # Check common USB mount points
        if '/media' in partition.mountpoint or '/mnt/usb' in partition.mountpoint:
            return True
        
        # Check device name patterns
        if partition.device.startswith('/dev/sd') and partition.device[-1].isalpha():
            # Likely a USB device (not the main drive)
            return partition.device != '/dev/sda'
        
        return False
    except:
        return False


def mount_usb(device_path, mount_point="/mnt/usb"):
    """Mount a USB device"""
    try:
        os.makedirs(mount_point, exist_ok=True)
        subprocess.run(['sudo', 'mount', device_path, mount_point], check=True)
        return True
    except:
        return False


def umount_usb(mount_point="/mnt/usb"):
    """Unmount a USB device"""
    try:
        subprocess.run(['sudo', 'umount', mount_point], check=True)
        return True
    except:
        return False