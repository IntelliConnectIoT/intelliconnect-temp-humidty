# IntelliConnect Temperature & Humidity Device Tutorial

In this tutorial you will learn how to connect a temperature and humidity monitor to IntelliConnect. This guide walks you through setting up the device, streaming the data, and bringing it to life with real-time charts and a digital twin.

We will use the [IntelliConnect MQTT Device SDK](https://github.com/IntelliConnectIoT/intelliconnect-mqtt-device-sdk) to connect your device to the platform. 

## Prerequisites

### IntelliConnect Beta Pre-Registration

IntelliConnect is currently in Beta Pre-Registration, to pre-register, visit the following link: [IntelliConnect Beta Pre-Registration](https://intelliconnect.cognitech.systems/pre-register).

### Set Up Your IntelliConnect Project 

Once you have access to IntelliConnect, you can learn how to set up your first project on the following link: [IntelliConnect Project Quick Start](https://intelliconnect.cognitech.systems/docs/admin/projects/quick-start/).

## Hardware 

- Raspberry Pi 5
- DHT22 Temperature & Humidity Sensor
- Solderless breadboard
- Jumper Wires
- 10K resistor

## Installation

### Clone The Repository

Connect to your Raspberry Pi and navigate to the location on your device you would like to save the project. Once you are in the location you want to save the project to, execute the following command:

```bash 
git https://github.com/IntelliConnectIoT/intelliconnect-temp-humidty.git
```
You will now have a folder named `intelliconnect-temp-humidty` in the location you cloned the repo to. 

### Install Dependencies

`cd` into the `intelliconnect-temp-humidty` directory with the following command:

```bash 
cd intelliconnect-temp-humidty
```
Now run the following commands to install the dependencies:
```bash
 chmod +x install.sh
 bash install.sh
```

## Hardware Setup

![Hardware Setup](assets/img/fritzing/dht22-rpi-fritzing.jpg "Hardware Setup")

Now it is time to get your hardware ready. The diagram above shows you the way to wire your sensor to your Raspberry Pi. Follow the diagram above, and don't forget to connect a 10K resistor between Pin 1 and Pin 2 of the DHT22. 

The following is the required pin mapping:

| RPI    | DH22 |
| -------- | ------- |
| 3V3   | VCC (Pin 1)    |
| GPIO 4   | Signal (Pin 2)    |
| NA   | NA (Pin 3)     |
| Ground    | GND (Pin 4)    |

## Create Project InfluxDB Database 

![Create Project InfluxDB Database](assets/img/screenshots/create-database.jpg "Create Project InfluxDB Database")

Each project can have a single database, in this example we will create an InfluxDB database where our data will be piped to and retained. In [IntelliConnect CORE](https://intelliconnect.cognitech.systems/core/login) navigate to **Admin -> Databases -> Dashboard** and hit **Create Database**. 

Fill out the information and make sure to select the project you created in previous steps.

## Create A Device Template

![Create A Device Template](assets/img/screenshots/create-device-template.jpg "Create A Device Template")

Navigate to **IoT -> Devices -> Templates**. From this UI you can create a device template that will be used to create your device. Device templates allow you to create templates made up of IoT boards, sensors and actuators. These templates determine the components that make up your IoT connected device, allowing IntelliConnect to automatically generate 3D digital twins and our software to know what components it has. Templates can be reused to create multiple device of the type.

In this example we will use the **DHT22** temperature and humidity sensor.

From the **Device Templates** dashboard click on **Create**, fill out the required information and select the following:

- **Default Board**: Raspberry Pi 5 (Broadcom BCM2712, quad-core Arm Cortex-A76 @ 2.4GHz)
- **Database Type:**: InfluxDB
- **Database:**: Your Project Database
- **Connectivity**: MQTT
- **Sensors**: DHT22 Temperature & Humidity Sensor (Aosong)

Then click `Save Template`.

## Create A Device & Shaddow

![Create A Device](assets/img/screenshots/create-device.jpg "Create A Device")

Finally, you can now create your device, from your zone dashboard or the devices page, click create, select your device template and fill out the rest of your details. You can also add custom topics to your device. Once you click create, your device and device shaddow will be ready.

## Digital Twin

![Digital Twin](assets/img/screenshots/digital-twin.jpg "Digital Twin")

Head over to your device page and you will now see your digital twin. You can click **Run Simulation** to see the digital twin in action before you connect your device to IntelliConnect. When a component reaches warning stage it will turn yellow, when a component reaches the critical stage it will turn red. When this happens you can click the component to view more detailed information.

## Download Credentials

![Download Credentials](assets/img/screenshots/download-credentials.jpg "Download Credentials")

Scroll down on your device page until you see **Download Device Config**, click on that button, and save the file in the configuration folder in the [IntelliConnect Temperature and Humidty Demo](https://github.com/IntelliConnectIoT/intelliconect-temp-humidty) project root on your Raspberry Pi.

Assuming you have set everything up, you can now execute the following commands:

```bash
python device.py
```

![Real-time data](assets/img/screenshots/real-time-data.jpg "Real-time data")

Head back over to your device page and you will now see your digital twin in action. If your CPU temperature or the values from the sensors get too high or low, their digital representations will turn yellow or red. When they do you can click on them to expand a details window where you can see more information about the warning or error.

## Wrapping It Up

In this tutorial you learned how to install our open-source demos, configure a database and device template, create a device, connect it to IntelliConnect, and view the digital twin and data charts. 

If you would like to try out more devices, make sure to check out our other tutorials on our Github: [IntelliConnect Github](https://github.com/IntelliConnectIoT/)

## License

This software is licensed under two layers (see [LICENSE](LICENSE) for the full text):

1. **Free for noncommercial use** — personal, educational, research, hobby,
   charitable, and government use are all permitted, under the **PolyForm
   Noncommercial License 1.0.0**.
2. **Free for commercial use only if you hold a Team or Enterprise
   IntelliConnect subscription** — anyone with an active **Team** or
   **Enterprise** subscription to IntelliConnect is granted
   the right to use this software commercially, for as long as that
   subscription stays active. No other IntelliConnect plan or tier
   qualifies.

If neither applies to you — i.e. you want to use this commercially without a
qualifying subscription — you'd need a separate commercial license; contact
the copyright holder (see the `Required Notice:` line in [LICENSE](LICENSE)).
