# README.md

## Description
This project is to emulate a Nimslo3D camera but utilizing a Raspberry pi 4B 2GB minimum and Arducam Quad Camera setup.

## Hardware
(1) Raspberry Pi 4B
(1) Quad 16MP Arducam Module
(2) Arducam Flex Cable Kit
(1) 3D Printed Case
(1) Rotary Encoder Handle
(1) PiSugar 3 Pro
(1) 4.3" Waveshare LCD Screen
(2) Threaded Tripod Mount
(1) Fan
(1) Adafruit I2C Rotary Encoder
(1) 3D Printed Rotary Encoder Handle
(1) Adafruit ADC1115 16 bit ADC

## Setup
```bash
sudo bash .INSTALL.sh
```

## Usage
Leveraging pm2 to run the application
```bash
pm2 start pimslo.sh
```

You can always run the application manually as well
```bash
DISPLAY=:0 python3 /home/pi/PIMSLO/pimslo.py
```

## Web Interface
The web interface is available at http://pimslo.local
Username: admin
Password: pimslo

## Wireless AP
The wireless AP should be displayed as 
SSID:Pimslo
Passphrase:pimslo123

## Manually Create GIFs/MP4s

```
python manual-gif.py -i my_image.png
python manual-gif.py -g my_output.gif -m my_output.mp4
```


## Manually Create JUST an MP4 from a GIF
`ffmpeg -hide_banner -loglevel error -stream_loop 9 -i {INPUT}.gif -c:v libx264 -crf 18 -pix_fmt yuv420p {OUTPUT}.mp4`

## Various Features and To-do list
  - Videos

- Continious Picture Mode
  - Take Multiple Pictures with "Flash White" Screen In Between Pictures
  - When Rotary Encoder is Pressed in, Process All the Photos Taken

you should be able to reach the device at 10.0.1.2 on Windows or 10.0.0.2 on Linux/OSX