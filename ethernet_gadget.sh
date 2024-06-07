#!/bin/bash
modprobe libcomposite
mkdir -p /sys/kernel/config/usb_gadget/pi4
cd /sys/kernel/config/usb_gadget/pi4

echo 0x1d6a > idVendor
echo 0x0103 > idProduct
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

mkdir functions/rndis.usb0
echo RNDIS > functions/rndis.usb0/os_desc/interface.rndis/compatible_id
echo 5162001 > functions/rndis.usb0/os_desc/interface.rndis/sub_compatible_id
echo 00 > functions/rndis.usb0/class
echo 00 > functions/rndis.usb0/subclass
echo 00 > functions/rndis.usb0/protocol
ln -s functions/rndis.usb0 configs/c.1/
# Enable the gadget
echo "$(ls /sys/class/udc)" > UDC

# Assign IP address to the new USB network interface
ip link set usb0 up
ip addr add 10.0.0.2/24 dev usb0

ip link set rndis0 up
ip addr add 10.0.1.2/24 dev rndis0