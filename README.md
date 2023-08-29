# README.md

## Description
This project is to emulate a Nimslo3D camera but utilizing a Raspberry pi and Arducam Quad camera setup

## Setup
```bash
sudo bash .INSTALL.sh
```

## Usage
Leveraging pm2 to run the application
```bash
pm2 start reMix3D
```

You can always run the application manually as well
```bash
DISPLAY=:0 python3 /home/pi/reMix3D/reMix3D.py
```

## Various Features and ToDO list

- Fix Wi-Fi bugs
  - Wi-Fi not connecting on boot
  - Wi-Fi not not starting with an IP address

- Upload to RClone Functionality

- Design Enclosure

- USB Storage Functionality
  - Mount USB
  - Detect in Settings
  - Toggle Between USB only and SD Card and USB Storage

- Homescreen/GUI with 4 buttons
  -  Images for each button

- Fine Tuning
  - Video
  - Pictures/GIFs