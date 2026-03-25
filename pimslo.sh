#!/bin/bash

cd /home/pi/PIMSLO

# Kill any orphan pimslo/camera processes from previous runs
pkill -f "python3.*pimslo.py" 2>/dev/null
pkill -f libcamera 2>/dev/null
sleep 2

DISPLAY=:0 python3 /home/pi/PIMSLO/pimslo.py
