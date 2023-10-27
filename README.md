# README.md

## Description
This project is to emulate a Nimslo3D camera but utilizing a Raspberry pi and Arducam Quad camera setup.

## Hardware
(1) Raspberry Pi 4B
(1) Quad 16MP Arducam Module
(2) Arducam Flex Cable Kit
(1) 3D Printed Case
(1) Rotary Encoder Handle
(1) PiSugar 3 Pro
(1) 4.3" Waveshare LCD Screen
(1) Threaded Tripod Mount
(1) Fan
(1) Adafruit I2C Rotary Encoder
(1) 3D Printed Rotary Encoder Handle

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
- Fine Tuning
  - Pictures/GIFs
    - Debug Raw Pictures, Manually arrange and format
  - Videos

- Settings Screen
  - Full Screen Text, Centered And Bigger Buttons 
  - Continious Picture Mode Option

- Upload to RClone Functionality

- USB Storage Functionality
  - Mount USB
  - Detect in Settings
  - Toggle Between USB only and SD Card and USB Storage

- Continious Picture Mode
  - Take Multiple Pictures with "Flash White" Screen In Between Pictures
  - When Rotary Encoder is Pressed in, Process All the Photos

- Homescreen/GUI with 4 buttons
  -  Images for each button