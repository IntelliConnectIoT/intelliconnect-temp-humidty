#!/bin/bash
set -e

if [ ! -d "intelliconnect" ]; then
    python3 -m venv intelliconnect
fi

source intelliconnect/bin/activate

sudo apt update
sudo apt install swig
sudo apt install liblgpio-dev
pip install gpiod
pip install lgpio
sudo apt install python3-libgpiod
pip install adafruit-circuitpython-dht 
pip install psutil
pip install intelliconnect-mqtt-device