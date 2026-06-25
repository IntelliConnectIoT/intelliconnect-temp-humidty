import time
import psutil
from datetime import datetime, timezone


class Telemetry:

    CPU_TEMP_KEYS = ("coretemp", "cpu_thermal", "cpu-thermal", "soc_thermal")

    def __init__(self, logger):
        self.log = logger
        self._start_time = time.time()
        psutil.cpu_percent(interval=None)

    def _read_cpu_temp(self):
        try:
            temps = psutil.sensors_temperatures()
        except Exception as e:
            self.log.warning(f"Could not read temperature sensors: {e}")
            return None

        for key in self.CPU_TEMP_KEYS:
            if key in temps and temps[key]:
                return temps[key][0].current
        return None

    def _read_battery(self):
        try:
            battery = psutil.sensors_battery()
            return battery.percent if battery else None
        except Exception:
            return None

    def collect(self):
        try:
            return {
                "cpu": psutil.cpu_percent(interval=None),
                "memory": psutil.virtual_memory().percent,
                "diskspace": psutil.disk_usage("/").percent,
                "temp": self._read_cpu_temp(),
                "battery": self._read_battery(),
                "uptime": time.time() - self._start_time,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            self.log.error(f"Telemetry collection error: {e}")
            return None