#!/usr/bin/env python3

import sys
import os
import json
import signal
import time
import logging
import argparse
from threading import Thread

import adafruit_dht
import board

from intelliconnect_mqtt_device import IntelliConnectMQTTDevice, MQTTConfigError

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from modules.telemetry import Telemetry
from modules.simulation import FailureSimulator, Stage

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configuration", "confs.json")
SIM_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configuration", "simulation.json")

TELEMETRY_INTERVAL = 30
SENSOR_INTERVAL = 10
MAX_SENSOR_FAILURES_BEFORE_ALERT = 20


class TemperatureMonitor:

    def __init__(self, sim_enabled=False, sim_force_now=False):
        self.running = False
        self.sim_enabled = sim_enabled
        self._sim_tick_count = 0

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s"
        )
        self.log = logging.getLogger("TemperatureMonitor")

        if self.sim_enabled:
            self.log.warning(
                "Running with --simdata: synthetic failure injection is ENABLED. "
                "Sensor readings will periodically be overridden with a simulated "
                "failure trajectory and the broker connection will be deliberately "
                "dropped during the simulated outage. Do not run this in production."
            )

        self.config = self._load_config()

        try:
            self.sensor = adafruit_dht.DHT22(board.D4, use_pulseio=False)
        except Exception as e:
            self.log.error(f"Failed to initialize DHT22 sensor: {e}")
            sys.exit(1)

        self.telemetry = Telemetry(self.log)

        self.broker = IntelliConnectMQTTDevice(self.config, self.log)
        self.broker.on_command = self.handle_actuator_command

        try:
            self.broker.setup()
        except MQTTConfigError as e:
            self.log.error(f"Invalid MQTT configuration: {e}")
            sys.exit(1)

        self.broker.connect()
        self._wait_for_broker(timeout=10)

        if not self.broker.connected:
            self.log.error("Failed to connect to broker")
            sys.exit(1)

        self.temp_reading = self._find_reading("temperature")
        self.humidity_reading = self._find_reading("humidity")

        if not self.temp_reading or not self.humidity_reading:
            self.log.warning("Device config has no temperature/humidity readings — check the template this device was created from")

        self._consecutive_sensor_failures = 0
        self._battery_warned = False

        self.simulator = None
        if self.sim_enabled:
            self.simulator = FailureSimulator(
                self.log,
                config_path=SIM_CONFIG_PATH,
                force_first_episode=sim_force_now,
            )

        self.log.info("TemperatureMonitor initialized")

    def _wait_for_broker(self, timeout=10):
        while not self.broker.connected and timeout > 0:
            time.sleep(0.5)
            timeout -= 0.5

    def _load_config(self):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"Failed to load config from {CONFIG_PATH}: {e}", file=sys.stderr)
            sys.exit(1)

    def _find_reading(self, slug):
        for sensor in self.config.get("sensors", []):
            instance_key = sensor.get("instance_key")
            for reading in sensor.get("readings", []):
                if reading.get("slug") == slug:
                    return (instance_key, slug)
        return None

    def handle_actuator_command(self, instance_key, payload):
        self.log.info(f"Command received for {instance_key}: {payload}")
        self.broker.publish_actuator_response(instance_key, payload)

    def publish_telemetry(self):
        while self.running:
            try:
                data = self.telemetry.collect()
                if not data:
                    time.sleep(TELEMETRY_INTERVAL)
                    continue

                for key in ("cpu", "memory", "diskspace", "temp"):
                    if data.get(key) is not None:
                        value = data[key]
                        if key == "temp" and self.sim_enabled and self.simulator is not None:
                            value += self.simulator.get_vital_offset()
                        self.broker.publish_vital(key, round(value, 2))

                if data.get("uptime") is not None:
                    self.broker.publish_vital("uptime", int(data["uptime"]))

                if data.get("battery") is not None:
                    self.broker.publish_vital("battery", round(data["battery"], 2))
                elif not self._battery_warned:
                    self.log.info("No battery sensor detected on this hardware, skipping battery telemetry")
                    self._battery_warned = True

            except Exception as e:
                self.log.error(f"Telemetry publish loop error: {e}")

            time.sleep(TELEMETRY_INTERVAL)

    def _read_real_sensor(self):
        try:
            temperature = self.sensor.temperature
            humidity = self.sensor.humidity
            if temperature is not None and humidity is not None:
                self._consecutive_sensor_failures = 0
                return temperature, humidity
            self._consecutive_sensor_failures += 1
            return None, None
        except RuntimeError as e:
            self._consecutive_sensor_failures += 1
            if self._consecutive_sensor_failures % 10 == 0:
                self.log.warning(f"Sensor read failing repeatedly ({self._consecutive_sensor_failures}x): {e}")
            return None, None
        finally:
            if self._consecutive_sensor_failures == MAX_SENSOR_FAILURES_BEFORE_ALERT:
                self.log.error("DHT22 has failed to produce a reading for a sustained period — check wiring")

    def _publish_reading(self, temperature, humidity):
        if self.temp_reading:
            self.broker.publish_sensor_reading(self.temp_reading[0], self.temp_reading[1], round(temperature, 2))
        if self.humidity_reading:
            self.broker.publish_sensor_reading(self.humidity_reading[0], self.humidity_reading[1], round(humidity, 2))

    def publish_sensors(self):
        while self.running:
            try:
                if self.sim_enabled:
                    self._sensor_tick_simulated()
                else:
                    self._sensor_tick_real()
            except Exception as e:
                self.log.error(f"Sensor publish error: {e}")

            time.sleep(SENSOR_INTERVAL)

    def _sensor_tick_real(self):
        temperature, humidity = self._read_real_sensor()
        if temperature is not None and humidity is not None:
            self._publish_reading(temperature, humidity)

    def _sensor_tick_simulated(self):
        self.simulator.update()

        self._sim_tick_count += 1
        if self._sim_tick_count % 6 == 0:
            self.log.info(self.simulator.status_line())

        if self.simulator.disconnect_requested():
            self.log.warning(f"[SIM] Episode {self.simulator.episode_id}: simulating broker disconnect")
            self.broker.disconnect()

        if self.simulator.stage == Stage.NORMAL:
            real_temp, real_humidity = self._read_real_sensor()
        else:
            real_temp, real_humidity = None, None

        temperature, humidity, _ = self.simulator.get_reading(real_temp, real_humidity)

        if self.broker.connected and temperature is not None and humidity is not None:
            self._publish_reading(temperature, humidity)

        if self.simulator.reconnect_requested():
            self.log.info("[SIM] Reconnecting to broker after simulated outage")
            self.broker.connect()
            self._wait_for_broker(timeout=10)
            if not self.broker.connected:
                self.log.error("[SIM] Broker did not reconnect within timeout")

    def start(self):
        self.running = True

        Thread(target=self.publish_telemetry, daemon=True).start()
        Thread(target=self.publish_sensors, daemon=True).start()

        self.log.info("TemperatureMonitor running")

        while self.running:
            time.sleep(1)

    def stop(self):
        self.log.info("Shutting down")
        self.running = False
        try:
            self.sensor.exit()
        except Exception:
            pass
        self.broker.disconnect()


def main():
    parser = argparse.ArgumentParser(description="Temperature/humidity monitor")
    parser.add_argument(
        "--simdata",
        action="store_true",
        help=(
            "Enable synthetic failure injection for training-data collection. "
            "Periodically overrides real sensor readings with a simulated "
            "rising-temperature failure (warning -> danger), publishing the "
            "simulated readings through the normal MQTT path just like real "
            "data, then drops the broker connection, waits, and reconnects "
            "with real sensor data resumed."
        ),
    )
    parser.add_argument(
        "--simdata-now",
        action="store_true",
        help="With --simdata, force the first failure episode to start immediately instead of waiting on the random schedule. Useful for verifying the disconnect/reconnect path without waiting.",
    )
    args = parser.parse_args()

    monitor = TemperatureMonitor(sim_enabled=args.simdata, sim_force_now=args.simdata_now)

    def handle_signal(sig, frame):
        monitor.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    monitor.start()


if __name__ == "__main__":
    main()