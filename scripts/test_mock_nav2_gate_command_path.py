#!/usr/bin/env python3
"""Runtime probe for the Nav2 -> Mock Safety Gate -> Mock simulator chain.

The test publishes only to the Gate input topic, never to /mock/cmd_vel.
A brief bounded command is used to prove that the Gate is healthy, is the
single publisher of the Mock sink, and that the simulator receives its output.
"""

import math
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node


COMMAND_INPUT = "/mock/cmd_vel_collision"
MOCK_OUTPUT = "/mock/cmd_vel"
GATE_STATUS = "/diagnostics/mock_motion_safety_gate"
COMMAND_TOPICS = (
    "/cmd_vel_nav",
    "/mock/cmd_vel_smoothed",
    COMMAND_INPUT,
    MOCK_OUTPUT,
)


class MockCommandPathProbe(Node):
    def __init__(self):
        super().__init__("mock_command_path_probe")
        self._command_pub = self.create_publisher(Twist, COMMAND_INPUT, 10)
        self._odom_sub = self.create_subscription(
            Odometry, "/odom", self._on_odom, 10
        )
        self._gate_sub = self.create_subscription(
            DiagnosticArray, GATE_STATUS, self._on_gate_status, 10
        )
        self._latest_odom_x = None
        self._latest_gate = {}
        self._start_x = None
        self._phase = "wait_health"
        self._phase_started = time.monotonic()
        self._pulse_duration_sec = 0.40
        self._stop_started = None
        self._finished = False
        self._failure = None
        self._graph = {}
        self._sink_publishers = []
        self._graph_wait_started = None
        self._graph_stable_samples = 0
        self._timer = self.create_timer(0.05, self._tick)

    def _on_odom(self, message):
        value = message.pose.pose.position.x
        if math.isfinite(value):
            self._latest_odom_x = value

    def _on_gate_status(self, message):
        if not message.status:
            return
        status = message.status[0]
        values = {item.key: item.value for item in status.values}
        self._latest_gate = {
            "health_ok": values.get("health_ok") == "true",
            "command_fresh": values.get("command_fresh") == "true",
            "enabled": values.get("enabled") == "true",
            "reason": values.get("reason", status.message),
            "level": status.level,
        }

    def _topic_graph(self):
        result = {}
        for topic in COMMAND_TOPICS:
            result[topic] = {
                "publishers": self.count_publishers(topic),
                "subscribers": self.count_subscribers(topic),
            }
        endpoints = self.get_publishers_info_by_topic(MOCK_OUTPUT)
        self._sink_publishers = sorted(
            f"{info.node_namespace.rstrip('/')}/{info.node_name}"
            for info in endpoints
        )
        return result

    def _publish(self, linear_x):
        message = Twist()
        message.linear.x = linear_x
        self._command_pub.publish(message)

    def _fail(self, reason):
        self._publish(0.0)
        self._failure = reason
        self._finished = True

    def _tick(self):
        if self._finished:
            return

        now = time.monotonic()
        elapsed = now - self._phase_started

        if self._phase == "wait_health":
            if self._latest_odom_x is None:
                return
            self._graph = self._topic_graph()
            if self._latest_gate.get("health_ok") is True:
                if self._graph_wait_started is None:
                    self._graph_wait_started = now
                missing = [
                    topic
                    for topic, counts in self._graph.items()
                    if counts["publishers"] < 1 or counts["subscribers"] < 1
                ]
                if missing:
                    self._graph_stable_samples = 0
                    if now - self._graph_wait_started > 6.0:
                        self._fail(
                            "command path graph did not converge within 6s; "
                            f"missing={missing}; graph={self._graph}"
                        )
                    return

                # ROS 2 discovery is asynchronous. Require the complete graph
                # to be visible on several consecutive samples before using it.
                self._graph_stable_samples += 1
                if self._graph_stable_samples < 3:
                    return

                if self._sink_publishers != ["/mock_motion_safety_gate"]:
                    self._fail(
                        "Mock sink must have exactly one publisher "
                        "'/mock_motion_safety_gate'; actual="
                        f"{self._sink_publishers}"
                    )
                    return
                self._start_x = self._latest_odom_x
                self._phase = "pulse"
                self._phase_started = now
                print(
                    "Gate health FRESH; command graph stable for "
                    f"{self._graph_stable_samples} samples="
                    f"{self._graph}; /mock/cmd_vel publishers="
                    f"{self._sink_publishers}"
                )
            elif elapsed > 8.0:
                self._fail(
                    "Gate did not report healthy Input Health within 8s; "
                    f"gate={self._latest_gate}; graph={self._graph}"
                )
            return

        if self._phase == "pulse":
            self._publish(0.12)
            if elapsed >= self._pulse_duration_sec:
                self._publish(0.0)
                self._phase = "verify_motion"
                self._phase_started = now
            return

        if self._phase == "verify_motion":
            self._publish(0.0)
            delta = self._latest_odom_x - self._start_x
            if delta >= 0.015:
                self._phase = "verify_stop"
                self._phase_started = now
                self._stop_started = now
                print(
                    f"Mock sink movement observed: odom x delta={delta:.4f}m"
                )
            elif elapsed > 2.0:
                self._fail(
                    "Gate did not move the Mock simulator after a valid "
                    f"0.12m/s pulse; odom_delta={delta:.4f}m; "
                    f"gate={self._latest_gate}; graph={self._graph}; "
                    f"sink_publishers={self._sink_publishers}"
                )
            return

        if self._phase == "verify_stop":
            self._publish(0.0)
            if elapsed >= 0.25:
                self._finished = True
                print(
                    "Mock command path probe passed: Gate health was fresh, "
                    "all expected topic endpoints existed, /mock/cmd_vel had "
                    "only the Gate as publisher, the Gate pulse moved the Mock "
                    "simulator, and zero command was restored."
                )

    def run(self):
        deadline = time.monotonic() + 20.0
        while rclpy.ok() and not self._finished and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.05)
        if not self._finished:
            self._fail(
                f"probe timed out in phase={self._phase}; "
                f"gate={self._latest_gate}; graph={self._graph}"
            )
        self._publish(0.0)
        if self._failure:
            raise RuntimeError(self._failure)


def main():
    rclpy.init()
    node = MockCommandPathProbe()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock command path probe failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node._publish(0.0)
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
