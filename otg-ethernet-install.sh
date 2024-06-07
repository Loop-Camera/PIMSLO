sudo apt update
sudo apt install kmod
echo "dwc2" | sudo tee -a /etc/modules
echo "libcomposite" | sudo tee -a /etc/modules
echo "dtoverlay=dwc2,dr_mode=peripheral" | sudo tee -a /boot/config.txt