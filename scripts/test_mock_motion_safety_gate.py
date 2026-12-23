#!/usr/bin/env python3
"""ROS runtime test for the fail-closed Mock Motion Safety Gate."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from rclpy.node import Node


NAMESPACE = "/m1_008_gate_test"
DIAGNOSTICS_TOPIC = f"{NAMESPACE}/input_diagnostics"
COMMAND_IN_TOPIC = f"{NAMESPACE}/cmd_vel_in"
COMMAND_OUT_TOPIC = f"{NAMESPACE}/cmd_vel_out"
GATE_STATUS_TOPIC = f"{NAMESPACE}/gate_status"
REQUIRED = (
    "odometry",
    "laser_scan",
    "tf_map_to_odom",
    "tf_odom_to_base",
    "summary",
)
COMMAND = (0.1, 0.0, 0.0, 0.0, 0.0, 0.15)


class GateRuntimeTest(Node):
    def __init__(self):
        super().__init__("mock_motion_safety_gate_runtime_test")
        self._diag_pub = self.create_publisher(
            DiagnosticArray, DIAGNOSTICS_TOPIC, 10
        )
        self._command_pub = self.create_publisher(
            Twist, COMMAND_IN_TOPIC, 10
        )
        self._outputs = []
        self._gate_state = {}
        self._health_enabled = False
        self._health_mode = "fresh"
        self._command_enabled = True
        self._last_health_tx = 0.0
        self._gate_process = None
        self._log_handle = None
        self._log_path = (
            Path(os.environ.get("RUNNER_TEMP", "/tmp"))
            / "mock-motion-safety-gate-runtime.log"
        )
        self.create_subscription(
            Twist, COMMAND_OUT_TOPIC, self._on_output, 20
        )
        self.create_subscription(
            DiagnosticArray, GATE_STATUS_TOPIC, self._on_gate_status, 20
        )
        self.create_timer(0.05, self._publish_inputs)

    def _publish_inputs(self):
        now = time.monotonic()
        if (
            self._health_enabled
            and now - self._last_health_tx >= 0.1
        ):
            self._diag_pub.publish(self._make_diagnostics())
            self._last_health_tx = now

        if self._command_enabled:
            message = Twist()
            message.linear.x = COMMAND[0]
            message.angular.z = COMMAND[5]
            self._command_pub.publish(message)

    def _make_diagnostics(self):
        message = DiagnosticArray()
        message.header.stamp = self.get_clock().now().to_msg()
        for name in REQUIRED:
            status = DiagnosticStatus()
            status.name = f"robodog_navigation_input/{name}"
            status.hardware_id = "synthetic runtime test"
            state = "FRESH"
            level = DiagnosticStatus.OK
            if self._health_mode == "stale" and name == "laser_scan":
                state = "STALE"
                level = DiagnosticStatus.ERROR
            status.level = level
            status.message = state
            status.values = [KeyValue(key="state", value=state)]
            message.status.append(status)
        return message

    def _on_output(self, message):
        self._outputs.append(
            (
                message.linear.x,
                message.linear.y,
                message.linear.z,
                message.angular.x,
                message.angular.y,
                message.angular.z,
            )
        )
        if len(self._outputs) > 200:
            self._outputs = self._outputs[-200:]

    def _on_gate_status(self, message):
        if not message.status:
            return
        status = message.status[0]
        values = {entry.key: entry.value for entry in status.values}
        self._gate_state = {
            "health_ok": values.get("health_ok") == "true",
            "command_fresh": values.get("command_fresh") == "true",
            "enabled": values.get("enabled") == "true",
            "reason": values.get("reason", status.message),
        }

    def _start_gate(self):
        command = [
            "ros2",
            "run",
            "navigation_standalone_bringup",
            "mock_motion_safety_gate.py",
            "--ros-args",
            "-p", f"diagnostics_topic:={DIAGNOSTICS_TOPIC}",
            "-p", f"gate_diagnostics_topic:={GATE_STATUS_TOPIC}",
            "-p", f"command_input_topic:={COMMAND_IN_TOPIC}",
            "-p", f"command_output_topic:={COMMAND_OUT_TOPIC}",
            "-p", "diagnostics_timeout_sec:=0.35",
            "-p", "command_timeout_sec:=0.25",
            "-p", "publish_rate_hz:=20.0",
        ]
        self._log_handle = self._log_path.open("w")
        self._gate_process = subprocess.Popen(
            command,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def _spin_until(self, predicate, description, timeout_sec=5.0):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and time.monotonic() < deadline:
            if (
                self._gate_process is not None
                and self._gate_process.poll() is not None
            ):
                raise RuntimeError(
                    "Mock Motion Safety Gate exited unexpectedly with code "
                    f"{self._gate_process.returncode}; see {self._log_path}"
                )
            rclpy.spin_once(self, timeout_sec=0.05)
            if predicate():
                return
        raise TimeoutError(
            f"Timed out waiting for {description}; "
            f"gate_state={self._gate_state}, output_tail={self._outputs[-8:]}"
        )

    @staticmethod
    def _is_zero(values):
        return all(abs(value) < 1e-9 for value in values)

    def _start_health(self, mode="fresh"):
        self._health_mode = mode
        self._health_enabled = True
        self._last_health_tx = 0.0

    def run(self):
        self._start_gate()
        try:
            # No health message: commands must not reach the output topic.
            self._spin_until(
                lambda: bool(self._outputs),
                "initial fail-closed zero output",
            )
            self._spin_until(
                lambda: self._gate_state.get("reason")
                == "diagnostics_not_received",
                "missing diagnostics rejection",
            )
            if any(not self._is_zero(item) for item in self._outputs[-5:]):
                raise AssertionError(
                    "Gate forwarded a command before receiving healthy diagnostics"
                )
            print("PASS: missing Input Health -> Mock output remains zero")

            # A complete healthy diagnostic snapshot opens the gate.
            self._start_health("fresh")
            self._spin_until(
                lambda: self._gate_state.get("health_ok") is True,
                "healthy input diagnostics",
            )
            self._spin_until(
                lambda: any(
                    abs(item[0]) > 1e-4 or abs(item[5]) > 1e-4
                    for item in self._outputs
                ),
                "valid command forwarding",
            )
            print("PASS: all required FRESH/OK statuses -> valid Mock command forwarded")

            # Stop command input and inject one stale input. Cached command
            # must be discarded and must not return after health recovery.
            self._command_enabled = False
            self._health_mode = "stale"
            self._spin_until(
                lambda: (
                    self._gate_state.get("health_ok") is False
                    and self._gate_state.get("reason")
                    == "input_not_fresh:laser_scan"
                ),
                "stale LaserScan rejection",
            )
            self._outputs.clear()
            self._spin_until(
                lambda: len(self._outputs) >= 5
                and all(self._is_zero(item) for item in self._outputs[-5:]),
                "zero output after health loss",
            )
            print("PASS: stale LaserScan -> cached command cleared and Mock output zero")

            # Restore health without a new command. Old motion must not resume.
            self._start_health("fresh")
            self._spin_until(
                lambda: (
                    self._gate_state.get("health_ok") is True
                    and self._gate_state.get("reason")
                    == "command_not_received"
                ),
                "health recovery without command reuse",
            )
            self._outputs.clear()
            self._spin_until(
                lambda: len(self._outputs) >= 5
                and all(self._is_zero(item) for item in self._outputs[-5:]),
                "zero output after health recovery",
            )
            print("PASS: health recovery requires a new command; old command not reused")

            # A new command is accepted, then loss of diagnostics must stop it.
            self._command_enabled = True
            self._spin_until(
                lambda: self._gate_state.get("enabled") is True,
                "new command accepted after recovery",
            )
            self._spin_until(
                lambda: any(
                    abs(item[0]) > 1e-4 or abs(item[5]) > 1e-4
                    for item in self._outputs
                ),
                "new command forwarding after recovery",
            )
            self._health_enabled = False
            self._spin_until(
                lambda: self._gate_state.get("reason") == "diagnostics_stale",
                "diagnostics receive timeout",
            )
            self._outputs.clear()
            self._spin_until(
                lambda: len(self._outputs) >= 5
                and all(self._is_zero(item) for item in self._outputs[-5:]),
                "zero output after diagnostics timeout",
            )
            print("PASS: diagnostics timeout -> continuous zero Mock output")
            print(
                "Mock Motion Safety Gate runtime test passed: fail-closed startup, "
                "healthy forwarding, stale-input stop, no command reuse after "
                "recovery, and diagnostics-timeout stop."
            )
        finally:
            self._stop_gate()

    def _stop_gate(self):
        if self._gate_process is not None:
            if self._gate_process.poll() is None:
                self._gate_process.send_signal(signal.SIGINT)
                try:
                    self._gate_process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    self._gate_process.kill()
                    self._gate_process.wait(timeout=2.0)
            if self._log_handle is not None:
                self._log_handle.close()
                self._log_handle = None

    def dump_log(self):
        if self._log_path.exists():
            print(
                "===== Mock Motion Safety Gate log =====",
                file=sys.stderr,
            )
            print(
                self._log_path.read_text(errors="replace")[-10000:],
                file=sys.stderr,
            )


def main():
    rclpy.init()
    node = GateRuntimeTest()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock Motion Safety Gate runtime test failed: {exc}", file=sys.stderr)
        node.dump_log()
        return 1
    finally:
        node._stop_gate()
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
