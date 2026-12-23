#!/usr/bin/env python3
"""ROS 2 adapter for CommandCoordinatorCore.

Consumes Action Gateway JSON snapshots, periodically publishes the versioned
coordinator protocol, and emits read-only diagnostics. It does not publish
Twist and does not connect to a motion sink.
"""

import json
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from navigation_standalone_safety_core.command_coordinator_core import (
    CommandCoordinatorCore,
)


class CommandCoordinatorNode(Node):
    """Fail-closed Gateway snapshot -> versioned authority protocol adapter."""

    def __init__(self):
        super().__init__("command_coordinator")
        self.declare_parameter(
            "gateway_state_topic", "/navigation/action_gateway/state"
        )
        self.declare_parameter(
            "protocol_topic", "/navigation/coordinator/protocol"
        )
        self.declare_parameter(
            "diagnostics_topic", "/diagnostics/command_coordinator"
        )
        self.declare_parameter("gateway_timeout_sec", 0.35)
        self.declare_parameter("publish_rate_hz", 20.0)
        self.declare_parameter("coordinator_epoch", "")

        gateway_topic = str(self.get_parameter("gateway_state_topic").value)
        protocol_topic = str(self.get_parameter("protocol_topic").value)
        diagnostics_topic = str(
            self.get_parameter("diagnostics_topic").value
        )
        timeout = float(self.get_parameter("gateway_timeout_sec").value)
        publish_rate = float(self.get_parameter("publish_rate_hz").value)
        epoch = str(self.get_parameter("coordinator_epoch").value)
        if publish_rate <= 0.0:
            raise ValueError("publish_rate_hz must be positive")

        self._core = CommandCoordinatorCore(
            coordinator_epoch=epoch or None,
            gateway_timeout_sec=timeout,
        )
        self._protocol_pub = self.create_publisher(
            String, protocol_topic, 10
        )
        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray, diagnostics_topic, 10
        )
        self._gateway_sub = self.create_subscription(
            String, gateway_topic, self._on_gateway_snapshot, 10
        )
        self._timer = self.create_timer(
            1.0 / publish_rate, self._publish_protocol
        )
        self.get_logger().info(
            "Command Coordinator adapter ready; protocol output is "
            "versioned JSON and is not wired directly to a motion sink."
        )

    def _on_gateway_snapshot(self, message):
        accepted = self._core.update_gateway_snapshot(
            message.data, time.monotonic()
        )
        if not accepted:
            self.get_logger().warning(
                f"Gateway snapshot rejected; coordinator revoked: "
                f"{self._core.last_error}"
            )

    def _publish_protocol(self):
        now = time.monotonic()
        payload = self._core.protocol_message(now)
        message = String()
        message.data = payload
        self._protocol_pub.publish(message)
        self._publish_diagnostics(payload)

    def _publish_diagnostics(self, payload):
        try:
            protocol = json.loads(payload)
        except (TypeError, ValueError):
            protocol = {}
        status = DiagnosticStatus()
        status.name = "navigation_standalone/command_coordinator"
        status.hardware_id = "ROS-independent CommandCoordinatorCore"
        if self._core.gateway_fresh:
            status.level = DiagnosticStatus.OK
        else:
            status.level = DiagnosticStatus.WARN
        status.message = self._core.last_error
        status.values = [
            KeyValue(key="gateway_fresh", value=str(self._core.gateway_fresh).lower()),
            KeyValue(key="desired_source", value=self._core.desired_source),
            KeyValue(key="authorized", value=str(protocol.get("authorized", False)).lower()),
            KeyValue(key="action_type", value=str(protocol.get("action_type", "none"))),
            KeyValue(key="goal_uuid", value=str(protocol.get("goal_uuid", ""))),
            KeyValue(key="coordinator_epoch", value=self._core.coordinator_epoch),
            KeyValue(key="sequence", value=str(protocol.get("sequence", ""))),
            KeyValue(key="reason", value=self._core.last_error),
        ]
        message = DiagnosticArray()
        message.header.stamp = self.get_clock().now().to_msg()
        message.status = [status]
        self._diagnostics_pub.publish(message)


def main(args=None):
    rclpy.init(args=args)
    node = CommandCoordinatorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
