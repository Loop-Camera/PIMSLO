#!/bin/bash
modprobe libcomposite
mkdir -p /sys/kernel/config/usb_gadget/pi4
cd /sys/kernel/config/usb_gadget/pi4

echo 0x1d6b > idVendor
echo 0x0104 > idProduct
echo 0x0100 > bcdDevice
echo 0x0200 > bcdUSB
mkdir strings/0x409
echo "fedcba9876543211" > strings/0x409/serialnumber
echo "GARAGE AGENCY LLC" > strings/0x409/manufacturer
echo "PIMSLO" > strings/0x409/product
mkdir configs/c.1
mkdir configs/c.1/strings/0x409
echo "Config 1: ECM network" > configs/c.1/strings/0x409/configuration
echo 250 > configs/c.1/MaxPower

mkdir functions/ecm.usb0
ln -s functions/ecm.usb0 configs/c.1/

ls /sys/class/udc > UDC

# Assign IP address to the new USB network interface
ip link set usb0 up
ip addr add 10.0.0.1/24 dev usb0