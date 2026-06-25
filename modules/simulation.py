import json
import os
import random
import time
import uuid
from enum import Enum


class Stage(str, Enum):
    NORMAL = "normal"
    RISING = "rising"
    WARNING = "warning"
    RECOVERING = "recovering"
    DANGER = "danger"
    OFFLINE = "offline"


DEFAULT_CONFIG = {
    "warning_threshold_c": 32.0,
    "danger_threshold_c": 42.0,
    "rising_duration_range": [30, 90],
    "warning_duration_range": [20, 60],
    "recovering_duration_range": [30, 90],
    "danger_hold_range": [10, 30],
    "outage_duration_range": [50, 70],
    "episode_interval_range": [300, 1200],
    "noise_stddev": 0.15,
    "failure_probability": 0.6,
    "ramp_exponent_range": [0.6, 1.8],
    "cpu_temp_correlation": 0.4,
}


class FailureSimulator:
    def __init__(self, log, config_path=None, force_first_episode=False):
        self.log = log
        self.config = dict(DEFAULT_CONFIG)
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, "r") as f:
                    self.config.update(json.load(f))
            except (OSError, json.JSONDecodeError) as e:
                self.log.warning(f"[SIM] Could not load {config_path} ({e}), using defaults")

        self.stage = Stage.NORMAL
        self.episode_id = None
        self.episode_outcome = None

        self._stage_started_at = time.time()
        self._stage_duration = None
        self._last_real_temp = 22.0
        self._last_real_humidity = 45.0
        self._ramp_exponent = 1.0
        self._near_miss_peak = None
        self._last_delta = 0.0

        self._pending_disconnect = False
        self._pending_reconnect = False

        self._schedule_next_episode()
        if force_first_episode:
            self._next_episode_at = time.time()
            self.log.info("[SIM] force_first_episode=True — first episode will start on the next tick")
        self.log.info(
            f"[SIM] Failure simulator active — first episode in "
            f"~{int(self._next_episode_at - time.time())}s"
        )

    def status_line(self):
        if self.stage == Stage.NORMAL:
            remaining = max(0, int(self._next_episode_at - time.time()))
            return f"[SIM] normal — next episode in ~{remaining}s"
        remaining = max(0, int(self._stage_duration - self._stage_elapsed())) if self._stage_duration else 0
        return f"[SIM] episode {self.episode_id} ({self.episode_outcome}) — stage '{self.stage.value}', ~{remaining}s remaining"

    def _schedule_next_episode(self):
        lo, hi = self.config["episode_interval_range"]
        self._next_episode_at = time.time() + random.uniform(lo, hi)

    def _enter_stage(self, stage, duration=None):
        self.stage = stage
        self._stage_started_at = time.time()
        self._stage_duration = duration
        self.log.warning(f"[SIM] Episode {self.episode_id}: entering stage '{stage.value}'")

    def _stage_elapsed(self):
        return time.time() - self._stage_started_at

    def _end_episode(self):
        self._enter_stage(Stage.NORMAL)
        self.episode_id = None
        self.episode_outcome = None
        self._near_miss_peak = None
        self._schedule_next_episode()
        self.log.info(f"[SIM] Next episode in ~{int(self._next_episode_at - time.time())}s")

    def update(self):
        self._pending_disconnect = False
        self._pending_reconnect = False
        now = time.time()

        if self.stage == Stage.NORMAL:
            if now >= self._next_episode_at:
                self.episode_id = uuid.uuid4().hex[:8]
                self.episode_outcome = "failure" if random.random() < self.config["failure_probability"] else "near_miss"
                self._ramp_exponent = random.uniform(*self.config["ramp_exponent_range"])
                lo, hi = self.config["rising_duration_range"]
                self._enter_stage(Stage.RISING, duration=random.uniform(lo, hi))
                self.log.warning(f"[SIM] Episode {self.episode_id}: outcome will be '{self.episode_outcome}'")

        elif self.stage == Stage.RISING:
            if self._stage_elapsed() >= self._stage_duration:
                lo, hi = self.config["warning_duration_range"]
                if self.episode_outcome == "near_miss":
                    warning_t = self.config["warning_threshold_c"]
                    danger_t = self.config["danger_threshold_c"]
                    self._near_miss_peak = random.uniform(warning_t, warning_t + (danger_t - warning_t) * 0.7)
                self._enter_stage(Stage.WARNING, duration=random.uniform(lo, hi))

        elif self.stage == Stage.WARNING:
            if self._stage_elapsed() >= self._stage_duration:
                if self.episode_outcome == "near_miss":
                    lo, hi = self.config["recovering_duration_range"]
                    self._enter_stage(Stage.RECOVERING, duration=random.uniform(lo, hi))
                else:
                    lo, hi = self.config["danger_hold_range"]
                    self._enter_stage(Stage.DANGER, duration=random.uniform(lo, hi))

        elif self.stage == Stage.RECOVERING:
            if self._stage_elapsed() >= self._stage_duration:
                self._end_episode()

        elif self.stage == Stage.DANGER:
            if self._stage_elapsed() >= self._stage_duration:
                lo, hi = self.config["outage_duration_range"]
                self._enter_stage(Stage.OFFLINE, duration=random.uniform(lo, hi))
                self._pending_disconnect = True

        elif self.stage == Stage.OFFLINE:
            if self._stage_elapsed() >= self._stage_duration:
                self._pending_reconnect = True
                self._end_episode()

    def disconnect_requested(self):
        return self._pending_disconnect

    def reconnect_requested(self):
        return self._pending_reconnect

    def get_vital_offset(self):
        return self._last_delta * self.config["cpu_temp_correlation"]

    def get_reading(self, real_temp, real_humidity):
        if real_temp is not None:
            self._last_real_temp = real_temp
        if real_humidity is not None:
            self._last_real_humidity = real_humidity

        if self.stage == Stage.NORMAL:
            self._last_delta = 0.0
            return real_temp, real_humidity, False

        if self.stage == Stage.OFFLINE:
            return None, None, True

        noise = random.gauss(0, self.config["noise_stddev"])
        warning_t = self.config["warning_threshold_c"]
        danger_t = self.config["danger_threshold_c"]
        progress = min(1.0, self._stage_elapsed() / self._stage_duration) if self._stage_duration else 1.0
        shaped_progress = progress ** self._ramp_exponent

        if self.stage == Stage.RISING:
            temp = self._last_real_temp + (warning_t - self._last_real_temp) * shaped_progress
        elif self.stage == Stage.WARNING:
            target = self._near_miss_peak if self.episode_outcome == "near_miss" else danger_t
            temp = warning_t + (target - warning_t) * shaped_progress
        elif self.stage == Stage.RECOVERING:
            start_temp = self._near_miss_peak if self._near_miss_peak is not None else warning_t
            temp = start_temp + (self._last_real_temp - start_temp) * shaped_progress
        elif self.stage == Stage.DANGER:
            temp = danger_t + progress * 2.0
        else:
            temp = self._last_real_temp

        temp += noise
        humidity = max(0.0, self._last_real_humidity - (temp - self._last_real_temp) * 0.3 + noise)

        self._last_delta = temp - self._last_real_temp

        return round(temp, 2), round(humidity, 2), True