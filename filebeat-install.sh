wget -qO - https://artifacts.elastic.co/GPG-KEY-elasticsearch | sudo apt-key add -
sudo apt-get install apt-transport-https
echo "deb https://artifacts.elastic.co/packages/8.x/apt stable main" | sudo tee -a /etc/apt/sources.list.d/elastic-8.x.list
echo "deb https://artifacts.elastic.co/packages/oss-8.x/apt stable main" | sudo tee -a /etc/apt/sources.list.d/elastic-8.x.list
sudo apt-get update -y 
sudo apt-get install filebeat -y
sudo mkdir -p /etc/filebeat
# copy the filebeat.yml file to /etc/filebeat/filebeat.yml
sudo cp filebeat.yml /etc/filebeat/filebeat.yml
sudo chown root:root /etc/filebeat/filebeat.yml
chown pi:pi /home/pi/.pm2/logs
sudo cp filebeat.service /etc/systemd/system/filebeat.service
# copy the filebeat.service file to /etc/systemd/system/filebeat.service
sudo systemctl daemon-reload
sudo systemctl start filebeat
sudo systemctl enable filebeat
sudo systemctl status filebeat