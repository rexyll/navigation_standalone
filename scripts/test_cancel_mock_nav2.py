#!/usr/bin/env python3
"""Cancel an in-flight Mock Nav2 goal and verify the synthetic base stops."""

import math
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node


class CancelNavigationSmoke(Node):
    def __init__(self):
        super().__init__("mock_nav2_cancel_smoke")
        self.action_client = ActionClient(
            self, NavigateToPose, "/navigate_to_pose"
        )
        self.cancel_requested = False
        self.movement_seen = False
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
        if not self.action_client.wait_for_server(timeout_sec=30.0):
            raise TimeoutError("NavigateToPose action server did not appear")

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x = 1.50
        goal.pose.pose.position.y = -1.50
        goal.pose.pose.orientation.w = 1.0

        goal_future = self.action_client.send_goal_async(goal)
        goal_handle = self.wait_future(
            goal_future, 20.0, "NavigateToPose goal acceptance"
        )
        if not goal_handle.accepted:
            raise RuntimeError("Mock Nav2 rejected the cancellation-test goal")

        # Cancel only after observing real motion in the software-only base.
        movement_deadline = time.monotonic() + 10.0
        while rclpy.ok() and not self.movement_seen:
            remaining = movement_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base never reported motion before cancellation"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        self.cancel_requested = True
        cancel_future = goal_handle.cancel_goal_async()
        cancel_response = self.wait_future(
            cancel_future, 10.0, "NavigateToPose cancellation acknowledgement"
        )
        if not cancel_response.goals_canceling:
            raise RuntimeError("Nav2 did not acknowledge cancellation")

        result_future = goal_handle.get_result_async()
        wrapped_result = self.wait_future(
            result_future, 15.0, "canceled NavigateToPose result"
        )
        if wrapped_result.status != GoalStatus.STATUS_CANCELED:
            raise RuntimeError(
                "Expected CANCELED result, received status "
                f"{wrapped_result.status}"
            )

        # The Mock base publishes odometry at 50 Hz; require 10 consecutive
        # zero-velocity samples after cancellation, not a single transient.
        stop_deadline = time.monotonic() + 4.0
        while rclpy.ok() and self.zero_velocity_streak < 10:
            remaining = stop_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not remain stopped after cancellation; "
                    f"latest vx={self.latest_linear_x:.4f}, "
                    f"wz={self.latest_angular_z:.4f}, "
                    f"zero_streak={self.zero_velocity_streak}"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        print(
            "Mock Nav2 cancel test passed: motion observed, cancel acknowledged, "
            "result CANCELED, and 10 consecutive zero-velocity odometry samples."
        )


def main():
    rclpy.init()
    node = CancelNavigationSmoke()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock Nav2 cancel test failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
