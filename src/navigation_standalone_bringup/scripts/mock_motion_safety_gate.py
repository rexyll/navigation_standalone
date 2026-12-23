#!/usr/bin/env python3
"""Mock-only Motion Safety Gate between Nav2 and the synthetic base.

This node can publish only to the software Mock sink topic. It is not a
hardware adapter, vendor SDK bridge, or physical robot safety controller.
"""

import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from navigation_standalone_safety_core.mock_motion_safety_gate_core import (
    MockMotionSafetyGateCore,
    ZERO_TWIST,
)


class MockMotionSafetyGate(Node):
    """Fail-closed software gate for the differential-drive Mock simulator."""

    def __init__(self):
        super().__init__("mock_motion_safety_gate")
        self.declare_parameter("diagnostics_topic", "/diagnostics/navigation_input")
        self.declare_parameter(
            "gate_diagnostics_topic", "/diagnostics/mock_motion_safety_gate"
        )
        self.declare_parameter(
            "command_input_topic", "/mock/cmd_vel_collision"
        )
        self.declare_parameter("command_output_topic", "/mock/cmd_vel")
        self.declare_parameter("diagnostics_timeout_sec", 0.5)
        self.declare_parameter("command_timeout_sec", 0.25)
        self.declare_parameter("publish_rate_hz", 20.0)

        diagnostics_topic = str(self.get_parameter("diagnostics_topic").value)
        gate_diagnostics_topic = str(
            self.get_parameter("gate_diagnostics_topic").value
        )
        command_input_topic = str(
            self.get_parameter("command_input_topic").value
        )
        command_output_topic = str(
            self.get_parameter("command_output_topic").value
        )
        diagnostics_timeout = float(
            self.get_parameter("diagnostics_timeout_sec").value
        )
        command_timeout = float(
            self.get_parameter("command_timeout_sec").value
        )
        publish_rate = float(self.get_parameter("publish_rate_hz").value)

        if publish_rate <= 0.0:
            raise ValueError("publish_rate_hz must be positive")

        self._core = MockMotionSafetyGateCore(
            diagnostics_timeout_sec=diagnostics_timeout,
            command_timeout_sec=command_timeout,
        )
        self._command_pub = self.create_publisher(
            Twist, command_output_topic, 10
        )
        self._gate_diagnostics_pub = self.create_publisher(
            DiagnosticArray, gate_diagnostics_topic, 10
        )
        self._diagnostics_sub = self.create_subscription(
            DiagnosticArray,
            diagnostics_topic,
            self._on_navigation_diagnostics,
            10,
        )
        self._command_sub = self.create_subscription(
            Twist,
            command_input_topic,
            self._on_command,
            10,
        )
        self._timer = self.create_timer(
            1.0 / publish_rate, self._publish_gate_output
        )

        self.get_logger().warning(
            "MOCK-ONLY Motion Safety Gate started: "
            f"{command_input_topic} -> {command_output_topic}; "
            f"Input Health={diagnostics_topic}; no hardware sink is present."
        )

    @staticmethod
    def _twist_values(message):
        return (
            message.linear.x,
            message.linear.y,
            message.linear.z,
            message.angular.x,
            message.angular.y,
            message.angular.z,
        )

    @staticmethod
    def _make_twist(values):
        message = Twist()
        (
            message.linear.x,
            message.linear.y,
            message.linear.z,
            message.angular.x,
            message.angular.y,
            message.angular.z,
        ) = values
        return message

    def _publish_zero(self):
        self._command_pub.publish(self._make_twist(ZERO_TWIST))

    def _on_navigation_diagnostics(self, message):
        statuses = {}
        for item in message.status:
            prefix = "robodog_navigation_input/"
            if not item.name.startswith(prefix):
                continue
            name = item.name[len(prefix):]
            values = {entry.key: entry.value for entry in item.values}
            statuses[name] = {
                "state": values.get("state", ""),
                "level": item.level,
            }

        accepted = self._core.update_diagnostics(
            statuses, time.monotonic()
        )
        if not accepted:
            # A health-loss event clears the cached command and emits zero
            # immediately; the timer keeps sending zero while blocked.
            self._publish_zero()

    def _on_command(self, message):
        accepted = self._core.update_command(
            self._twist_values(message), time.monotonic()
        )
        if not accepted:
            self._publish_zero()

    def _publish_gate_output(self):
        now = time.monotonic()
        values = self._core.output(now)
        state = self._core.status(now)
        self._command_pub.publish(self._make_twist(values))

        status = DiagnosticStatus()
        status.name = "mock_motion_safety_gate"
        status.hardware_id = "software-only Mock sink"
        status.level = (
            DiagnosticStatus.OK
            if state["health_ok"]
            else DiagnosticStatus.ERROR
        )
        status.message = state["reason"]
        status.values = [
            KeyValue(key="health_ok", value=str(state["health_ok"]).lower()),
            KeyValue(
                key="command_fresh",
                value=str(state["command_fresh"]).lower(),
            ),
            KeyValue(key="enabled", value=str(state["enabled"]).lower()),
            KeyValue(key="reason", value=state["reason"]),
        ]
        if state["diagnostics_age_sec"] is not None:
            status.values.append(
                KeyValue(
                    key="diagnostics_age_sec",
                    value=f'{state["diagnostics_age_sec"]:.6f}',
                )
            )

        diagnostic_array = DiagnosticArray()
        diagnostic_array.header.stamp = self.get_clock().now().to_msg()
        diagnostic_array.status = [status]
        self._gate_diagnostics_pub.publish(diagnostic_array)


def main(args=None):
    rclpy.init(args=args)
    node = MockMotionSafetyGate()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
