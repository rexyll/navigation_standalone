#!/usr/bin/env python3
"""Read-only graph audit for the complete software-only Mock velocity chain.

No velocity is published by this probe. Actual motion is verified by the
Gateway-proxied NavigateToPose goals that run immediately afterwards.
"""

import math
import os
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from nav_msgs.msg import Odometry
from rclpy.node import Node


GATE_STATUS = "/diagnostics/mock_motion_safety_gate"
AUTHORIZED_TOPIC = "/navigation/cmd_vel/authorized"
MOCK_OUTPUT = "/mock/cmd_vel"
COMMAND_TOPICS = (
    "/cmd_vel_nav",
    "/mock/cmd_vel_smoothed",
    "/mock/cmd_vel_collision",
    AUTHORIZED_TOPIC,
    MOCK_OUTPUT,
)


class MockCommandPathProbe(Node):
    def __init__(self):
        super().__init__("mock_command_path_probe")
        self.create_subscription(Odometry, "/odom", self._on_odom, 10)
        self.create_subscription(
            DiagnosticArray, GATE_STATUS, self._on_gate_status, 10
        )
        self._latest_odom_x = None
        self._latest_gate = {}
        self._graph = {}
        self._authorized_publishers = []
        self._mock_publishers = []
        self._authorized_endpoint_details = []
        self._mock_endpoint_details = []
        self._wait_started = None
        self._stable_samples = 0
        self._finished = False
        self._failure = None
        self.create_timer(0.05, self._tick)

    def _on_odom(self, message):
        value = message.pose.pose.position.x
        if math.isfinite(value):
            self._latest_odom_x = value

    def _on_gate_status(self, message):
        for status in message.status:
            if status.name != "mock_motion_safety_gate":
                continue
            values = {item.key: item.value for item in status.values}
            self._latest_gate = {
                "health_ok": values.get("health_ok") == "true",
                "reason": values.get("reason", status.message),
                "level": status.level,
            }

    @staticmethod
    def _endpoint_names(endpoints):
        return sorted(
            f"{info.node_namespace.rstrip('/')}/{info.node_name}"
            for info in endpoints
        )

    @staticmethod
    def _endpoint_details(endpoints):
        return sorted(
            f"${info.node_namespace.rstrip('/')}/${info.node_name} "
            f"gid=${info.endpoint_gid!r} type=${info.topic_type}"
            for info in endpoints
        )

    def _read_graph(self):
        graph = {}
        for topic in COMMAND_TOPICS:
            graph[topic] = {
                "publishers": self.count_publishers(topic),
                "subscribers": self.count_subscribers(topic),
            }
        authorized_endpoints = self.get_publishers_info_by_topic(AUTHORIZED_TOPIC)
        mock_endpoints = self.get_publishers_info_by_topic(MOCK_OUTPUT)
        self._authorized_publishers = self._endpoint_names(authorized_endpoints)
        self._mock_publishers = self._endpoint_names(mock_endpoints)
        self._authorized_endpoint_details = self._endpoint_details(authorized_endpoints)
        self._mock_endpoint_details = self._endpoint_details(mock_endpoints)
        return graph

    def _fail(self, reason):
        self._failure = reason
        self._finished = True

    def _tick(self):
        if self._finished or self._latest_odom_x is None:
            return
        now = time.monotonic()
        if self._wait_started is None:
            self._wait_started = now
        self._graph = self._read_graph()

        if self._latest_gate.get("health_ok") is not True:
            if now - self._wait_started > 8.0:
                self._fail(
                    "Motion Safety Gate did not report healthy Input Health; "
                    f"gate={self._latest_gate}; graph={self._graph}"
                )
            return

        missing = [
            topic for topic, counts in self._graph.items()
            if counts["publishers"] < 1 or counts["subscribers"] < 1
        ]
        if missing:
            self._stable_samples = 0
            if now - self._wait_started > 8.0:
                self._fail(
                    "command graph did not converge within 8s; "
                    f"missing={missing}; graph={self._graph}"
                )
            return

        self._stable_samples += 1
        if self._stable_samples < 3:
            return

        if self._authorized_publishers != ["/cmd_vel_authority"]:
            self._fail(
                "authorized Twist must have one publisher /cmd_vel_authority; "
                f"actual={self._authorized_publishers}; "
                f"endpoint_details={self._authorized_endpoint_details}; "
                f"ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', 'unset')}"
            )
            return
        if self._mock_publishers != ["/mock_motion_safety_gate"]:
            self._fail(
                "Mock sink must have one publisher /mock_motion_safety_gate; "
                f"actual={self._mock_publishers}; "
                f"endpoint_details={self._mock_endpoint_details}; "
                f"ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', 'unset')}"
            )
            return

        self._finished = True
        print(
            "Mock command path graph audit passed: five velocity topics had "
            f"publisher/subscriber endpoints stable for {self._stable_samples} "
            f"samples; authorized publisher={self._authorized_publishers}; "
            f"Mock sink publisher={self._mock_publishers}. No command injected."
        )

    def run(self):
        deadline = time.monotonic() + 20.0
        while rclpy.ok() and not self._finished and time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.05)
        if not self._finished:
            self._fail(
                f"command graph audit timed out; gate={self._latest_gate}; "
                f"graph={self._graph}"
            )
        if self._failure:
            raise RuntimeError(self._failure)


def main():
    rclpy.init()
    node = MockCommandPathProbe()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock command path graph audit failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
