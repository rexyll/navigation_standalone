#!/usr/bin/env python3
"""Enforce an application-level navigation deadline and verify safe cancellation."""

import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node


class NavigationDeadlineSmoke(Node):
    def __init__(self):
        super().__init__("mock_nav2_deadline_smoke")
        self.action_client = ActionClient(
            self, NavigateToPose, "/navigate_to_pose"
        )
        self.movement_seen = False
        self.cancel_requested = False
        self.zero_velocity_streak = 0
        self.latest_linear_x = 0.0
        self.latest_angular_z = 0.0
        self.create_subscription(Odometry, "/odom", self._on_odom, 10)

    def _on_odom(self, message):
        linear_x = float(message.twist.twist.linear.x)
        angular_z = float(message.twist.twist.angular.z)
        self.latest_linear_x = linear_x
        self.latest_angular_z = angular_z

        if abs(linear_x) > 0.03 or abs(angular_z) > 0.05:
            self.movement_seen = True

        if self.cancel_requested:
            if abs(linear_x) < 0.02 and abs(angular_z) < 0.02:
                self.zero_velocity_streak += 1
            else:
                self.zero_velocity_streak = 0

    def wait_future(self, future, timeout_sec, description):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and not future.done():
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(f"Timed out waiting for {description}")
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))
        if not future.done():
            raise RuntimeError(f"ROS shutdown while waiting for {description}")
        return future.result()

    def run(self):
        if not self.action_client.wait_for_server(timeout_sec=15.0):
            raise TimeoutError("NavigateToPose action server did not appear")

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x = 1.50
        goal.pose.pose.position.y = -1.50
        goal.pose.pose.orientation.w = 1.0

        goal_handle = self.wait_future(
            self.action_client.send_goal_async(goal),
            15.0,
            "deadline-test goal acceptance",
        )
        if not goal_handle.accepted:
            raise RuntimeError("Mock Nav2 rejected the deadline-test goal")

        movement_deadline = time.monotonic() + 10.0
        while rclpy.ok() and not self.movement_seen:
            remaining = movement_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base never reported motion before deadline test"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        # This models an application/action-gateway deadline, not a Nav2
        # internal planner timeout. Expiry must revoke the active goal.
        deadline_sec = 1.5
        deadline = time.monotonic() + deadline_sec
        while rclpy.ok():
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                break
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        self.cancel_requested = True
        cancel_response = self.wait_future(
            goal_handle.cancel_goal_async(),
            10.0,
            "deadline-triggered cancellation acknowledgement",
        )
        if not cancel_response.goals_canceling:
            raise RuntimeError("Deadline expiry was not acknowledged by Nav2")

        wrapped_result = self.wait_future(
            goal_handle.get_result_async(),
            15.0,
            "deadline-triggered canceled result",
        )
        if wrapped_result.status != GoalStatus.STATUS_CANCELED:
            raise RuntimeError(
                "Expected CANCELED after application deadline, received "
                f"status {wrapped_result.status}"
            )

        stop_deadline = time.monotonic() + 4.0
        while rclpy.ok() and self.zero_velocity_streak < 10:
            remaining = stop_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not stop after deadline expiry; "
                    f"latest vx={self.latest_linear_x:.4f}, "
                    f"wz={self.latest_angular_z:.4f}, "
                    f"zero_streak={self.zero_velocity_streak}"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        print(
            "Mock Nav2 deadline test passed: 1.5s application deadline expired, "
            "goal canceled, result CANCELED, and 10 consecutive zero-velocity "
            "odometry samples."
        )


def main():
    rclpy.init()
    node = NavigationDeadlineSmoke()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock Nav2 deadline test failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
