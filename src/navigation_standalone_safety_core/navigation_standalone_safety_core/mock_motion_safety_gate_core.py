"""Fail-closed Motion Safety Gate logic for the software-only Mock sink."""

import math


ZERO_TWIST = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
REQUIRED_INPUTS = (
    "odometry",
    "laser_scan",
    "tf_map_to_odom",
    "tf_odom_to_base",
    "summary",
)


class MockMotionSafetyGateCore:
    """Allow Mock commands only while every required input is fresh and valid.

    This class is intentionally ROS-independent and is not a real-robot safety
    controller. It rejects missing, malformed, stale, time-reversed, or
    non-finite data and clears cached commands whenever health is lost.
    """

    def __init__(
        self,
        diagnostics_timeout_sec: float = 0.5,
        command_timeout_sec: float = 0.25,
    ):
        for name, value in (
            ("diagnostics_timeout_sec", diagnostics_timeout_sec),
            ("command_timeout_sec", command_timeout_sec),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                or float(value) <= 0.0
            ):
                raise ValueError(f"{name} must be finite and positive")

        self.diagnostics_timeout_sec = float(diagnostics_timeout_sec)
        self.command_timeout_sec = float(command_timeout_sec)
        self._last_diagnostics_rx = None
        self._last_diagnostics_time = None
        self._health_ok = False
        self._health_reason = "diagnostics_not_received"
        self._command = None

    @staticmethod
    def _valid_time(value):
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        )

    def _clear_command(self):
        self._command = None

    def update_diagnostics(self, statuses, now):
        """Consume normalized diagnostics keyed by input name.

        Each value must contain "state" and "level". DiagnosticStatus.OK is 0.
        The timestamp is a local monotonic receive time, not a ROS header stamp.
        """
        if not self._valid_time(now):
            self._health_ok = False
            self._health_reason = "diagnostics_clock_invalid"
            self._clear_command()
            return False

        now = float(now)
        if (
            self._last_diagnostics_time is not None
            and now < self._last_diagnostics_time
        ):
            self._health_ok = False
            self._health_reason = "diagnostics_time_reversed"
            self._last_diagnostics_rx = None
            self._clear_command()
            return False

        self._last_diagnostics_time = now
        self._last_diagnostics_rx = now

        if not isinstance(statuses, dict):
            self._health_ok = False
            self._health_reason = "diagnostics_payload_invalid"
            self._clear_command()
            return False

        for name in REQUIRED_INPUTS:
            item = statuses.get(name)
            if not isinstance(item, dict):
                self._health_ok = False
                self._health_reason = f"diagnostic_missing:{name}"
                self._clear_command()
                return False

            # Prefer the explicit state to its derived severity so the
            # Gate reports the concrete stale/invalid input before the
            # accompanying ERROR level. Both checks remain fail-closed.
            if item.get("state") != "FRESH":
                self._health_ok = False
                self._health_reason = f"input_not_fresh:{name}"
                self._clear_command()
                return False

            # diagnostic_msgs/DiagnosticStatus.level is declared as
            # ROS "byte". In rclpy this scalar may deserialize as a
            # one-byte bytes object (for example b"\\x00"), not int(0).
            level = item.get("level")
            if isinstance(level, (bytes, bytearray)):
                level = level[0] if len(level) == 1 else None
            if (
                not isinstance(level, int)
                or isinstance(level, bool)
                or level != 0
            ):
                self._health_ok = False
                self._health_reason = f"diagnostic_level_not_ok:{name}"
                self._clear_command()
                return False

        self._health_ok = True
        self._health_reason = "all_navigation_inputs_fresh"
        return True

    def health_status(self, now):
        """Return diagnostic health without considering command availability."""
        if not self._valid_time(now):
            return {
                "health_ok": False,
                "reason": "gate_clock_invalid",
                "diagnostics_age_sec": None,
            }

        if self._last_diagnostics_rx is None:
            return {
                "health_ok": False,
                "reason": self._health_reason,
                "diagnostics_age_sec": None,
            }

        age = float(now) - self._last_diagnostics_rx
        if age < 0.0:
            return {
                "health_ok": False,
                "reason": "gate_time_reversed",
                "diagnostics_age_sec": age,
            }
        if age > self.diagnostics_timeout_sec:
            return {
                "health_ok": False,
                "reason": "diagnostics_stale",
                "diagnostics_age_sec": age,
            }
        if not self._health_ok:
            return {
                "health_ok": False,
                "reason": self._health_reason,
                "diagnostics_age_sec": age,
            }

        return {
            "health_ok": True,
            "reason": "all_navigation_inputs_fresh",
            "diagnostics_age_sec": age,
        }

    def update_command(self, values, now):
        """Cache a command only while the input-health gate is open."""
        health = self.health_status(now)
        if not health["health_ok"]:
            self._clear_command()
            return False

        if not self._valid_time(now):
            self._clear_command()
            return False

        try:
            vector = tuple(float(value) for value in values)
        except (TypeError, ValueError, OverflowError):
            self._clear_command()
            return False

        if len(vector) != 6 or not all(math.isfinite(value) for value in vector):
            self._clear_command()
            return False

        self._command = (vector, float(now))
        return True

    def status(self, now):
        """Return gate health, command freshness, and the fail-closed reason."""
        health = self.health_status(now)
        if not health["health_ok"]:
            self._clear_command()
            return {
                **health,
                "command_fresh": False,
                "enabled": False,
            }

        if self._command is None:
            return {
                **health,
                "reason": "command_not_received",
                "command_fresh": False,
                "enabled": False,
            }

        _, received_at = self._command
        age = float(now) - received_at if self._valid_time(now) else -1.0
        if age < 0.0:
            self._clear_command()
            return {
                **health,
                "reason": "command_time_invalid",
                "command_fresh": False,
                "enabled": False,
                "command_age_sec": age,
            }
        if age > self.command_timeout_sec:
            self._clear_command()
            return {
                **health,
                "reason": "command_stale",
                "command_fresh": False,
                "enabled": False,
                "command_age_sec": age,
            }

        return {
            **health,
            "reason": "enabled",
            "command_fresh": True,
            "enabled": True,
            "command_age_sec": age,
        }

    def output(self, now):
        """Return a six-axis command or a zero vector."""
        state = self.status(now)
        if not state["enabled"]:
            return ZERO_TWIST
        return self._command[0]
