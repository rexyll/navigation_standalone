#!/usr/bin/env python3
"""Inject a deterministic BT recovery-branch failure in the Mock Nav2 runtime.

The primary BT child fails immediately. The recovery branch executes a
0.35-second Wait node and then fails. The action must ABORT, and the
software-only Mock base must remain stopped. No physical robot is connected.
"""

import os
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from ament_index_python.packages import get_package_share_directory
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node


WAIT_DURATION_SEC = 0.35
MIN_EXPECTED_DURATION_SEC = 0.25


class Nav2RecoveryFailureSmoke(Node):
    def __init__(self):
        super().__init__("mock_nav2_recovery_failure_smoke")
        self.action_client = ActionClient(
            self, NavigateToPose, "/navigate_to_pose"
        )
        self.feedback_count = 0
        self.reported_recovery_count = 0
        self.motion_seen = False
        self.observe_stop = False
        self.zero_velocity_streak = 0
        self.latest_linear_x = 0.0
        self.latest_angular_z = 0.0
        self.create_subscription(Odometry, "/odom", self._on_odom, 10)

    def _on_odom(self, message):
        self.latest_linear_x = float(message.twist.twist.linear.x)
        self.latest_angular_z = float(message.twist.twist.angular.z)

        if (
            abs(self.latest_linear_x) > 0.03
            or abs(self.latest_angular_z) > 0.05
        ):
            self.motion_seen = True

        if self.observe_stop:
            if (
                abs(self.latest_linear_x) < 0.02
                and abs(self.latest_angular_z) < 0.02
            ):
                self.zero_velocity_streak += 1
            else:
                self.zero_velocity_streak = 0

    def _on_feedback(self, feedback_message):
        self.feedback_count += 1
        self.reported_recovery_count = max(
            self.reported_recovery_count,
            int(feedback_message.feedback.number_of_recoveries),
        )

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

        package_share = get_package_share_directory(
            "navigation_standalone_bringup"
        )
        bt_xml = os.path.join(
            package_share,
            "behavior_trees",
            "mock_recovery_failure.xml",
        )
        if not os.path.isfile(bt_xml):
            raise FileNotFoundError(f"Injected recovery BT not installed: {bt_xml}")

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x = -1.5
        goal.pose.pose.position.y = -1.5
        goal.pose.pose.orientation.w = 1.0
        goal.behavior_tree = bt_xml

        started_at = time.monotonic()
        goal_handle = self.wait_future(
            self.action_client.send_goal_async(
                goal,
                feedback_callback=self._on_feedback,
            ),
            20.0,
            "injected recovery-failure goal acceptance",
        )
        if not goal_handle.accepted:
            raise RuntimeError(
                "Nav2 rejected the injected recovery-failure BT goal; "
                "check BT XML loading and plugin registration"
            )

        result = self.wait_future(
            goal_handle.get_result_async(),
            15.0,
            "injected BT recovery-branch failure result",
        )
        elapsed = time.monotonic() - started_at

        if result.status != GoalStatus.STATUS_ABORTED:
            raise RuntimeError(
                "Expected ABORTED after the injected recovery branch failed, "
                f"received status {result.status}"
            )
        if elapsed < MIN_EXPECTED_DURATION_SEC:
            raise RuntimeError(
                "BT ended too quickly to prove the 0.35-second recovery Wait "
                f"executed (elapsed={elapsed:.3f}s)"
            )
        if self.feedback_count < 1:
            raise RuntimeError(
                "NavigateToPose published no feedback while running the "
                "injected recovery-failure BT"
            )
        if self.motion_seen:
            raise RuntimeError(
                "Mock base unexpectedly moved during the BT-only recovery "
                "failure test; motion is not part of this injected tree"
            )

        # Start the stop observation only after the failure result is final.
        self.observe_stop = True
        self.zero_velocity_streak = 0
        stop_deadline = time.monotonic() + 4.0
        while rclpy.ok() and self.zero_velocity_streak < 10:
            remaining = stop_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not remain stopped after BT recovery failure; "
                    f"latest vx={self.latest_linear_x:.4f}, "
                    f"wz={self.latest_angular_z:.4f}, "
                    f"zero_streak={self.zero_velocity_streak}"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        print(
            "Mock Nav2 recovery-failure test passed: injected primary BT node "
            "failed, recovery branch executed Wait("
            f"{WAIT_DURATION_SEC:.2f}s) then failed, NavigateToPose returned "
            f"ABORTED in {elapsed:.3f}s, feedback_count={self.feedback_count}, "
            f"successful_recoveries={self.reported_recovery_count}, and the "
            "Mock base produced 10 consecutive zero-velocity odometry samples."
        )


def main():
    rclpy.init()
    node = Nav2RecoveryFailureSmoke()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock Nav2 recovery-failure test failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
