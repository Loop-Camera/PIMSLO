#!/bin/bash

# Change the splash screen
sudo cp assets/background.png /usr/share/plymouth/themes/pix/splash.png

# Change the background image
cp assets/background.jpg ~
DISPLAY=:0 pcmanfm --set-wallpaper /home/pi/background.jpg

# Configure Pimslo
sudo mkdir -p /home/pi/.config/PIMSLO/
sudo cp -rf config/pimslo.conf /home/pi/.config/PIMSLO/pimslo.conf
sudo cp /home/pi/.config/PIMSLO/pimslo.conf /home/pi/.config/PIMSLO/default-pimslo.conf
sudo chown pi:pi /home/pi/.config/PIMSLO/*
sudo chmod 777 /home/pi/.config/PIMSLO/*

# Install Pisugar
echo "[DEBUG]:Install Pisugar:"
curl http://cdn.pisugar.com/release/pisugar-power-manager.sh | sudo bash

# Install Rclone
echo "[DEBUG]:Install Rclone:"
mkdir -p /home/pi/drive/Garage_Videos
curl https://rclone.org/install.sh | sudo bash

# Configure Rclone (which could be done via the web-interface?)
echo "[DEBUG]:Install Rclone Config:"
sudo mkdir -p /home/pi/.config/rclone/
sudo cp -rf config/rclone.conf /home/pi/.config/rclone/

# Remember to name it "PIMSLO" also remember to not change the root directory of the mount point
sudo install -m 644 *.service /etc/systemd/system/ 
sudo systemctl start rclone-automount
sudo systemctl enable rclone-automount
sudo systemctl start rclone-webui
sudo systemctl enable rclone-webui
sudo systemctl status rclone-automount
sudo systemctl status rclone-webui

# Install packages related to the ReMix3D python executable
echo  "[DEBUG]:Installing Pip Requirements"
python3 -m pip install --upgrade pip
python3 -m pip install --upgrade Pillow

# Set up GPIO
echo  "[DEBUG]:Installing GPIO Requirements"
sudo pip3 install --upgrade setuptools
python3 -m pip install -r requirements.txt
sudo apt-get install -y i2c-tools libgpiod-dev
python3 -m pip install --upgrade --force-reinstall adafruit-blinka
sudo python3 -m pip install --upgrade --force-reinstall adafruit-blinka --ignore-installed RPi.GPIO

# Set up Unclutter
echo  "[DEBUG]:Unclutter for Mouse"
sudo apt install unclutter -y

#mDNS
echo  "[DEBUG]:Avahi Daemon Install"
sudo apt-get install avahi-daemon -y
sudo systemctl status avahi-daemon
sudo systemctl enable avahi-daemon

# RaspAP
curl -sL https://install.raspap.com | bash

# netcat
sudo apt-get install -y netcat

# mDNS
sudo apt install avahi-daemon
sudo systemctl enable avahi-daemon

# Install HTTPS Certificates
mkdir -p ~/certs
openssl genrsa -out ~/certs/server.key 2048
openssl req -new -key ~/certs/server.key -out ~/certs/server.csr -subj "/C=US/ST=California/L=San Francisco/O=My Company/CN=$(hostname).local"
openssl req -text -noout -in ~/certs/server.csr 
openssl x509 -req -days 365 -in ~/certs/server.csr -signkey ~/certs/server.key -out ~/certs/server.crt

# Install pimslo.sh via pm2
echo  "[DEBUG]:Install Pimslo"
sudo apt-get install -y pm2
pm2 start pimslo.sh
pm2 startup
pm2 save
