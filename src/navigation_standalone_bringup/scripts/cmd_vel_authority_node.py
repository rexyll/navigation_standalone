#!/usr/bin/env python3
"""ROS 2 adapter for the replay-aware command authority and velocity arbiter.

The default output is a separate observation/control-contract topic:
  /navigation/cmd_vel/authorized

It is intentionally not remapped to /mock/cmd_vel, /cmd_vel, a vendor SDK,
or any physical robot interface.
"""

import json
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from navigation_standalone_safety_core.cmd_vel_protocol_authority_core import (
    CmdVelProtocolAuthorityCore,
)


class CmdVelAuthorityNode(Node):
    """Validate protocol and publish a fail-closed, source-arbitrated Twist."""

    def __init__(self):
        super().__init__("cmd_vel_authority")
        self.declare_parameter(
            "protocol_topic", "/navigation/coordinator/protocol"
        )
        self.declare_parameter(
            "protocol_ack_topic", "/navigation/coordinator/protocol_ack"
        )
        self.declare_parameter(
            "nav_command_topic", "/navigation/cmd_vel/nav"
        )
        self.declare_parameter(
            "docking_command_topic", "/navigation/cmd_vel/docking"
        )
        self.declare_parameter(
            "output_topic", "/navigation/cmd_vel/authorized"
        )
        self.declare_parameter(
            "diagnostics_topic", "/diagnostics/cmd_vel_authority"
        )
        self.declare_parameter("input_timeout_sec", 0.25)
        self.declare_parameter("lease_timeout_sec", 0.5)
        self.declare_parameter("publish_rate_hz", 20.0)

        protocol_topic = str(self.get_parameter("protocol_topic").value)
        protocol_ack_topic = str(
            self.get_parameter("protocol_ack_topic").value
        )
        nav_topic = str(self.get_parameter("nav_command_topic").value)
        docking_topic = str(self.get_parameter("docking_command_topic").value)
        output_topic = str(self.get_parameter("output_topic").value)
        diagnostics_topic = str(self.get_parameter("diagnostics_topic").value)
        input_timeout = float(self.get_parameter("input_timeout_sec").value)
        lease_timeout = float(self.get_parameter("lease_timeout_sec").value)
        publish_rate = float(self.get_parameter("publish_rate_hz").value)
        if publish_rate <= 0.0:
            raise ValueError("publish_rate_hz must be positive")

        self._core = CmdVelProtocolAuthorityCore(
            input_timeout_sec=input_timeout,
            lease_timeout_sec=lease_timeout,
        )
        self._output_pub = self.create_publisher(Twist, output_topic, 10)
        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray, diagnostics_topic, 10
        )
        self._protocol_ack_pub = self.create_publisher(
            String, protocol_ack_topic, 10
        )
        self._protocol_sub = self.create_subscription(
            String, protocol_topic, self._on_protocol, 10
        )
        self._nav_sub = self.create_subscription(
            Twist, nav_topic, self._on_nav_command, 10
        )
        self._docking_sub = self.create_subscription(
            Twist, docking_topic, self._on_docking_command, 10
        )
        self._timer = self.create_timer(
            1.0 / publish_rate, self._publish_output
        )
        self.get_logger().warning(
            "Command velocity authority adapter ready. Output is isolated at "
            f"{output_topic}; no Mock or physical motion sink is connected."
        )

    @staticmethod
    def _values(message):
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
        self._output_pub.publish(self._make_twist((0.0, 0.0, 0.0, 0.0, 0.0, 0.0)))

    def _on_protocol(self, message):
        accepted, source, reason = self._core.accept_protocol(
            message.data, time.monotonic()
        )
        try:
            protocol = json.loads(message.data)
        except (TypeError, ValueError):
            protocol = {}
        epoch = protocol.get("coordinator_epoch", "")
        sequence = protocol.get("sequence", -1)
        if (
            not isinstance(epoch, str)
            or isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 0
        ):
            epoch = ""
            sequence = -1

        # ACK every observed protocol frame. A canonical idle frame is
        # accepted even when DDS discovery is late; the Coordinator waits for
        # this ACK before exposing any authorized operation.
        acknowledgement = {
            "version": 1,
            "coordinator_epoch": epoch,
            "sequence": sequence,
            "accepted": bool(accepted),
            "bootstrapped": bool(
                accepted
                and epoch
                and self._core.coordinator_epoch == epoch
            ),
            "reason": reason,
        }
        ack = String()
        ack.data = json.dumps(
            acknowledgement, separators=(",", ":"), sort_keys=True
        )
        self._protocol_ack_pub.publish(ack)

        if not accepted:
            self._publish_zero()
            self.get_logger().warning(
                f"Coordinator protocol rejected; authority revoked: {reason}"
            )

    def _on_nav_command(self, message):
        accepted = self._core.update_command(
            "nav", self._values(message), time.monotonic()
        )
        if not accepted:
            self._publish_zero()

    def _on_docking_command(self, message):
        accepted = self._core.update_command(
            "docking", self._values(message), time.monotonic()
        )
        if not accepted:
            self._publish_zero()

    def _publish_output(self):
        now = time.monotonic()
        values = self._core.output(now)
        state = self._core.status(now)
        self._output_pub.publish(self._make_twist(values))

        status = DiagnosticStatus()
        status.name = "navigation_standalone/cmd_vel_authority"
        status.hardware_id = "ROS-independent protocol authority/arbiter"
        status.level = (
            DiagnosticStatus.OK
            if state["output_enabled"]
            else DiagnosticStatus.WARN
        )
        status.message = (
            "authorized_command_fresh"
            if state["output_enabled"]
            else "command_output_blocked"
        )
        status.values = [
            KeyValue(key="active_source", value=state["active_source"]),
            KeyValue(key="lease_fresh", value=str(state["lease_fresh"]).lower()),
            KeyValue(key="input_fresh", value=str(state["input_fresh"]).lower()),
            KeyValue(key="output_enabled", value=str(state["output_enabled"]).lower()),
            KeyValue(key="coordinator_epoch", value=str(self._core.coordinator_epoch or "")),
            KeyValue(key="protocol_bootstrapped", value=str(self._core.coordinator_epoch is not None).lower()),
            KeyValue(key="last_sequence", value=str(self._core.last_sequence)),
            KeyValue(key="active_operation", value=str(self._core.active_operation_identity)),
        ]
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [status]
        self._diagnostics_pub.publish(array)


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelAuthorityNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
