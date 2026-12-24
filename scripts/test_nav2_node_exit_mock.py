#!/usr/bin/env python3
"""Terminate Nav2 controller_server during motion and verify fail-safe behavior.

This fault-injection test is restricted to the software-only Mock bringup.
It never loads a vendor SDK or connects to a physical robot.
"""

import os
from pathlib import Path
import signal
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node


class Nav2NodeExitSmoke(Node):
    def __init__(self):
        super().__init__("mock_nav2_node_exit_smoke")
        self.action_client = ActionClient(
            self, NavigateToPose, "/navigate_to_pose"
        )
        self.movement_seen = False
        self.observe_stop = False
        self.zero_velocity_streak = 0
        self.latest_linear_x = 0.0
        self.latest_angular_z = 0.0
        self.latest_x = None
        self.latest_y = None
        self.create_subscription(Odometry, "/odom", self._on_odom, 10)

    def _on_odom(self, message):
        linear_x = float(message.twist.twist.linear.x)
        angular_z = float(message.twist.twist.angular.z)
        self.latest_linear_x = linear_x
        self.latest_angular_z = angular_z
        self.latest_x = float(message.pose.pose.position.x)
        self.latest_y = float(message.pose.pose.position.y)

        if abs(linear_x) > 0.03 or abs(angular_z) > 0.05:
            self.movement_seen = True

        if self.observe_stop:
            if abs(linear_x) < 0.02 and abs(angular_z) < 0.02:
                self.zero_velocity_streak += 1
            else:
                self.zero_velocity_streak = 0

    @staticmethod
    def _process_parent_pid(pid):
        try:
            stat = (Path("/proc") / str(pid) / "stat").read_text()
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            return None
        # The comm field is parenthesized and may contain spaces or ')'.
        closing_paren = stat.rfind(")")
        if closing_paren < 0:
            return None
        fields = stat[closing_paren + 2 :].split()
        if len(fields) < 2:
            return None
        try:
            return int(fields[1])
        except ValueError:
            return None

    @classmethod
    def _descendant_pids(cls, root_pid):
        children_by_parent = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            pid = int(entry.name)
            parent_pid = cls._process_parent_pid(pid)
            if parent_pid is not None:
                children_by_parent.setdefault(parent_pid, []).append(pid)

        descendants = set()
        pending = [root_pid]
        while pending:
            parent_pid = pending.pop()
            for child_pid in children_by_parent.get(parent_pid, []):
                if child_pid in descendants:
                    continue
                descendants.add(child_pid)
                pending.append(child_pid)
        return descendants

    @classmethod
    def _controller_server_pids(cls, launch_pid):
        # Only inspect processes owned by this smoke-test launch. Other
        # controller_server processes on the host may belong to another
        # ROS graph or a developer's unrelated session and must never be
        # counted or signalled by this test.
        pids = []
        for pid in cls._descendant_pids(launch_pid):
            try:
                raw = (Path("/proc") / str(pid) / "cmdline").read_bytes()
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            if not raw:
                continue
            argv = [
                value.decode(errors="replace")
                for value in raw.split(b"\0")
                if value
            ]
            if argv and Path(argv[0]).name == "controller_server":
                pids.append(pid)
        return sorted(pids)

    @classmethod
    def _wait_for_controller_exit(cls, pid, timeout_sec, launch_pid):
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if pid not in cls._controller_server_pids(launch_pid):
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"controller_server process {pid} did not exit after SIGTERM"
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
        launch_pid_text = os.environ.get("M1_NAV2_LAUNCH_PID", "")
        if not launch_pid_text.isdigit():
            raise RuntimeError(
                "M1_NAV2_LAUNCH_PID must identify the smoke-test ros2 launch process"
            )
        launch_pid = int(launch_pid_text)
        if not (Path("/proc") / str(launch_pid)).exists():
            raise RuntimeError(
                f"smoke-test ros2 launch process {launch_pid} is not running"
            )
        print(
            "Scoping controller_server discovery to smoke-test launch "
            f"process tree rooted at PID {launch_pid}."
        )

        if not self.action_client.wait_for_server(timeout_sec=30.0):
            raise TimeoutError("NavigateToPose action server did not appear")

        # The Gateway bridge success/cancel test runs immediately before
        # this fault injection and leaves the Mock base near its cancel goal.
        # Pick the farthest navigable map corner from the current Mock pose so
        # this test always observes real motion before killing controller_server.
        odom_deadline = time.monotonic() + 5.0
        while rclpy.ok() and self.latest_x is None and time.monotonic() < odom_deadline:
            rclpy.spin_once(self, timeout_sec=0.05)
        if self.latest_x is None or self.latest_y is None:
            raise RuntimeError("Mock Odometry was not received before node-exit test")

        start_x = self.latest_x
        start_y = self.latest_y
        candidates = (
            (1.50, 1.50),
            (1.50, -1.50),
            (-1.50, 1.50),
            (-1.50, -1.50),
        )
        target_x, target_y = max(
            candidates,
            key=lambda point: (point[0] - start_x) ** 2
            + (point[1] - start_y) ** 2,
        )
        print(
            "Node-exit fault injection starting from Mock pose "
            f"({start_x:.3f}, {start_y:.3f}) toward farthest map corner "
            f"({target_x:.2f}, {target_y:.2f})."
        )

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x = target_x
        goal.pose.pose.position.y = target_y
        goal.pose.pose.orientation.w = 1.0

        goal_handle = self.wait_future(
            self.action_client.send_goal_async(goal),
            20.0,
            "node-exit goal acceptance",
        )
        if not goal_handle.accepted:
            raise RuntimeError("Mock Nav2 rejected the node-exit test goal")

        result_future = goal_handle.get_result_async()

        movement_deadline = time.monotonic() + 12.0
        while rclpy.ok() and not self.movement_seen:
            remaining = movement_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not begin moving before controller_server exit"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        pids = self._controller_server_pids(launch_pid)
        if len(pids) != 1:
            raise RuntimeError(
                "Expected exactly one controller_server process before "
                f"fault injection, found {pids}"
            )

        controller_pid = pids[0]
        self.observe_stop = True
        os.kill(controller_pid, signal.SIGTERM)
        self._wait_for_controller_exit(controller_pid, 6.0, launch_pid)

        remaining_pids = self._controller_server_pids(launch_pid)
        if remaining_pids:
            raise RuntimeError(
                "controller_server unexpectedly respawned after process exit: "
                f"{remaining_pids}"
            )

        wrapped_result = self.wait_future(
            result_future,
            45.0,
            "NavigateToPose terminal result after controller_server exit",
        )
        status = wrapped_result.status
        if status not in (
            GoalStatus.STATUS_ABORTED,
            GoalStatus.STATUS_CANCELED,
        ):
            raise RuntimeError(
                "Expected a failed or canceled navigation result after "
                f"controller_server exit, received status {status}"
            )

        stop_deadline = time.monotonic() + 6.0
        while rclpy.ok() and self.zero_velocity_streak < 10:
            remaining = stop_deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    "Mock base did not stop after controller_server exit; "
                    f"latest vx={self.latest_linear_x:.4f}, "
                    f"wz={self.latest_angular_z:.4f}, "
                    f"zero_streak={self.zero_velocity_streak}"
                )
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))

        status_name = (
            "ABORTED"
            if status == GoalStatus.STATUS_ABORTED
            else "CANCELED"
        )
        print(
            "Mock Nav2 node-exit test passed: controller_server process exited "
            f"(pid {controller_pid}), goal ended with {status_name}, and the "
            "Mock base produced 10 consecutive zero-velocity odometry samples."
        )


def main():
    rclpy.init()
    node = Nav2NodeExitSmoke()
    try:
        node.run()
    except Exception as exc:
        print(f"Mock Nav2 node-exit test failed: {exc}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
