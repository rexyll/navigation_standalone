#!/usr/bin/env python3
"""Force Nav2 BT recovery on an unreachable Mock map goal and verify abort.

This is a software-only failure-injection test. It does not connect to or
command a physical robot.
"""

import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node


class Nav2RecoveryFailureSmoke(Node):
    def __init__(self):
        super().__init__("mock_nav2_recovery_failure_smoke")
        self.action_client = ActionClient(
            self, NavigateToPose, "/navigate_to_pose"
        )
        self.recovery_count = 0
        self.feedback_count = 0
        self.zero_velocity_streak = 0
        self.latest_linear_x = 0.0
        self.latest_angular_z = 0.0
        self.observe_stop = False
        self.create_subscription(Odometry, "/odom", self._on_odom, 10)

    def _on_odom(self, message):
        self.latest_linear_x = float(message.twist.twist.linear.x)
        self.latest_angular_z = float(message.twist.twist.angular.z)
        if self.observe_stop:
            if (
                abs(self.latest_linear_x) < 0.02
                and abs(self.latest_angular_z) < 0.02
            ):
                self.zero_velocity_streak += 1
            else:
                self.zero_velocity_streak = 0

    def _on_feedback(self, feedback_message):
        feedback = feedback_message.feedback
        self.feedback_count += 1
        self.recovery_count = max(
            self.recovery_count,
            int(feedback.number_of_recoveries),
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

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        # The Mock map is only a few meters across; this target is deliberately
        # far outside it and must not be reported as a successful navigation.
        goal.pose.pose.position.x = 20.0
        goal.pose.pose.position.y = 20.0
        goal.pose.pose.orientation.w = 1.0

        goal_handle = self.wait_future(
            self.action_client.send_goal_async(
                goal,
                feedback_callback=self._on_feedback,
            ),
            20.0,
            "unreachable goal acceptance",
        )
        if not goal_handle.accepted:
            raise RuntimeError("Nav2 rejected the unreachable-goal test request")

        result = self.wait_future(
            goal_handle.get_result_async(),
            110.0,
            "BT recovery exhaustion and terminal NavigateToPose result",
        )

        if result.status != GoalStatus.STATUS_ABORTED:
            raise RuntimeError(
                "Expected ABORTED after the unreachable target exhausted "
                f"Nav2 recovery, received status {result.status}; "
                f"recovery_count={self.recovery_count}"
            )
        if self.recovery_count < 1:
            raise RuntimeError(
                "NavigateToPose ended ABORTED without reporting any BT recovery "
                f"attempt (feedback_count={self.feedback_count})"
            )

        self.observe_stop = True
        stop_deadline = time.monotonic() + 6.0
        while rclpy.ok() and self.zero_velocity_streak < 10:
            remaining = stop_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not remain stopped after recovery failure; "
                    f"latest vx={self.latest_linear_x:.4f}, "
                    f"wz={self.latest_angular_z:.4f}, "
                    f"zero_streak={self.zero_velocity_streak}"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        print(
            "Mock Nav2 recovery-failure test passed: unreachable goal ended "
            f"ABORTED after {self.recovery_count} reported BT recovery attempt(s), "
            "and the Mock base produced 10 consecutive zero-velocity odometry samples."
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
