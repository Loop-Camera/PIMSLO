echo "dwc2" | sudo tee -a /etc/modules
echo "libcomposite" | sudo tee -a /etc/modules
echo "dtoverlay=dwc2,dr_mode=peripheral" | sudo tee -a /boot/config.txt
echo "modules-load=dwc2" | sudo tee -a /boot/cmdline.txt
sudo cp usb1 /etc/network/interfaces.d/usb1
sudo cp usb0 /etc/network/interfaces.d/usb0
sudo cp ethernet_gadget.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable ethernet_gadget.service
sudo systemctl start ethernet_gadget.service
sudo systemctl status ethernet_gadget.service