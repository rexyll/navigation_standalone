#!/usr/bin/env python3
"""End-to-end Nav2 NavigateToPose -> Gateway -> Coordinator bridge test.

Runs the default Mock Nav2 bringup in an isolated ROS domain with the full
Nav2 -> Collision Monitor -> Command Authority -> Motion Safety Gate path.
No physical robot sink is connected.
"""

import os
from pathlib import Path
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from std_msgs.msg import String
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from lifecycle_msgs.srv import GetState
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener


ACTION_NAME = "/navigate_to_pose"
STATE_TOPIC = "/navigation/action_gateway/state"
PROTOCOL_TOPIC = "/navigation/coordinator/protocol"
AUTHORIZED_TOPIC = "/navigation/cmd_vel/authorized"


class Nav2GatewayBridgeIntegrationTest(Node):
    def __init__(self):
        super().__init__("nav2_gateway_bridge_integration_test")
        self._action_client = ActionClient(
            self, NavigateToPose, ACTION_NAME
        )
        self._states = []
        self._protocols = []
        self._authorized = []
        self._latest_odom = (0.0, 0.0)
        self._odom_received = False
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(
            self._tf_buffer, self, spin_thread=False
        )
        self._lifecycle_clients = {
            name: self.create_client(GetState, f"/{name}/get_state")
            for name in (
                "map_server",
                "controller_server",
                "smoother_server",
                "planner_server",
                "behavior_server",
                "bt_navigator",
                "waypoint_follower",
                "velocity_smoother",
                "collision_monitor",
            )
        }
        self._cancel_monitoring = False
        self._zero_velocity_streak = 0
        self._odom_motion_seen = False
        self._launch_process = None
        self.create_subscription(
            String,
            STATE_TOPIC,
            self._on_state,
            20,
        )
        self.create_subscription(
            String,
            PROTOCOL_TOPIC,
            self._on_protocol,
            20,
        )
        self.create_subscription(
            Twist, AUTHORIZED_TOPIC, self._on_authorized, 20
        )
        self.create_subscription(
            Odometry, "/odom", self._on_odom, 20
        )

    def _on_state(self, message):
        import json
        try:
            self._states.append(json.loads(message.data))
            self._states = self._states[-300:]
        except (TypeError, ValueError):
            pass

    def _on_protocol(self, message):
        import json
        try:
            self._protocols.append(json.loads(message.data))
            self._protocols = self._protocols[-500:]
        except (TypeError, ValueError):
            pass

    def _on_authorized(self, message):
        values = (
            message.linear.x,
            message.linear.y,
            message.linear.z,
            message.angular.x,
            message.angular.y,
            message.angular.z,
        )
        self._authorized.append(values)
        self._authorized = self._authorized[-500:]

    def _on_odom(self, message):
        vx = float(message.twist.twist.linear.x)
        wz = float(message.twist.twist.angular.z)
        self._latest_odom = (vx, wz)
        self._odom_received = True
        if abs(vx) > 0.03 or abs(wz) > 0.05:
            self._odom_motion_seen = True
        if self._cancel_monitoring:
            if abs(vx) < 0.02 and abs(wz) < 0.02:
                self._zero_velocity_streak += 1
            else:
                self._zero_velocity_streak = 0

    def _start_launch(self):
        """Attach to the already-running default Mock Nav2 bringup."""
        self.get_logger().info(
            "Attaching to the default smoke-test Nav2/Gateway bringup; "
            "this test does not launch or own a second Nav2 process."
        )

    def _spin_until(self, predicate, description, timeout_sec=10.0):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and time.monotonic() < deadline:
            if (
                self._launch_process is not None
                and self._launch_process.poll() is not None
            ):
                raise RuntimeError(
                    "The parent default Mock Nav2 launch exited with code "
                    f"{self._launch_process.returncode}"
                )
            rclpy.spin_once(self, timeout_sec=0.05)
            if predicate():
                return
        raise TimeoutError(
            f"Timed out waiting for {description}; "
            f"latest_state={self._states[-1:]}; "
            f"latest_protocol={self._protocols[-1:]}; "
            f"latest_odom={self._latest_odom}; "
            f"authorized_tail={self._authorized[-8:]}"
        )

    def _wait_future(self, future, timeout_sec, description):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and not future.done():
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(f"Timed out waiting for {description}")
            rclpy.spin_once(self, timeout_sec=min(0.1, remaining))
        if not future.done():
            raise RuntimeError(f"ROS shutdown while waiting for {description}")
        return future.result()

    def _wait_for_nav2_ready(self, timeout_sec=75.0):
        """Wait for active Nav2 nodes and available Mock base transforms."""
        deadline = time.monotonic() + timeout_sec
        last_states = {}
        while rclpy.ok() and time.monotonic() < deadline:
            if (
                self._launch_process is not None
                and self._launch_process.poll() is not None
            ):
                raise RuntimeError(
                    "Mock Nav2 launch exited before lifecycle became active; "
                    f"see {self._log_path}"
                )

            clients_ready = all(
                client.service_is_ready()
                for client in self._lifecycle_clients.values()
            )
            if clients_ready:
                last_states = {}
                all_active = True
                for name, client in self._lifecycle_clients.items():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0.0:
                        all_active = False
                        break
                    try:
                        response = self._wait_future(
                            client.call_async(GetState.Request()),
                            min(2.0, remaining),
                            f"{name} lifecycle state",
                        )
                    except Exception:
                        all_active = False
                        break
                    last_states[name] = {
                        "id": response.current_state.id,
                        "label": response.current_state.label,
                    }
                    if response.current_state.id != 3:
                        all_active = False

                transforms_ready = (
                    self._tf_buffer.can_transform("map", "odom", Time())
                    and self._tf_buffer.can_transform(
                        "odom", "base_link", Time()
                    )
                )
                if all_active and transforms_ready and self._odom_received:
                    print(
                        "PASS: all 9 Nav2 lifecycle nodes are active, Mock "
                        "Odometry is received, and map->odom plus "
                        "odom->base_link transforms are available"
                    )
                    return

            rclpy.spin_once(self, timeout_sec=0.05)

        transforms = {
            "map_to_odom": self._tf_buffer.can_transform(
                "map", "odom", Time()
            ),
            "odom_to_base_link": self._tf_buffer.can_transform(
                "odom", "base_link", Time()
            ),
        }
        raise TimeoutError(
            "Nav2/Mock prerequisites were not ready before proxy goal; "
            f"states={last_states}; odom_received={self._odom_received}; "
            f"transforms={transforms}"
        )

    @staticmethod
    def _make_goal(x, y):
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.pose.position.x = float(x)
        goal.pose.pose.position.y = float(y)
        goal.pose.pose.orientation.w = 1.0
        return goal

    @staticmethod
    def _goal_uuid(goal_handle):
        return bytes(goal_handle.goal_id.uuid).hex()

    @staticmethod
    def _is_nonzero(values):
        return abs(values[0]) > 0.03 or abs(values[5]) > 0.05

    @staticmethod
    def _is_zero(values):
        return all(abs(value) < 1e-8 for value in values)

    def _wait_authorized_for_goal(self, goal_uuid, timeout_sec=8.0):
        self._spin_until(
            lambda: any(
                state.get("goal_uuid") == goal_uuid
                and state.get("phase") == "executing"
                for state in self._states
            ),
            "Gateway executing state bound to the public Action UUID",
            timeout_sec,
        )
        self._spin_until(
            lambda: any(
                protocol.get("authorized") is True
                and protocol.get("source") == "nav"
                and protocol.get("goal_uuid") == goal_uuid
                and protocol.get("phase") == "executing"
                for protocol in self._protocols
            ),
            "Coordinator authorization for the exact public Action UUID",
            timeout_sec,
        )

    def _wait_authorized_twist(self, start_index, timeout_sec=15.0):
        self._spin_until(
            lambda: any(
                self._is_nonzero(values)
                for values in self._authorized[start_index:]
            ),
            "NAV velocity mirrored to the isolated authorized Twist topic",
            timeout_sec,
        )

    def _wait_idle(self, timeout_sec=6.0):
        self._spin_until(
            lambda: bool(self._states)
            and self._states[-1].get("phase") == "idle"
            and bool(self._protocols)
            and self._protocols[-1].get("authorized") is False
            and self._protocols[-1].get("source") == "none",
            "Gateway finish and Coordinator authority revocation",
            timeout_sec,
        )

    def run(self):
        self._start_launch()
        try:
            if not self._action_client.wait_for_server(timeout_sec=45.0):
                raise TimeoutError(
                    f"Gateway proxy action server {ACTION_NAME} did not appear"
                )
            self._spin_until(
                lambda: bool(self._states)
                and bool(self._protocols)
                and self._states[-1].get("phase") == "idle"
                and self._protocols[-1].get("authorized") is False,
                "canonical idle bootstrap",
                timeout_sec=12.0,
            )
            print("PASS: combined Nav2/Gateway stack starts fail-closed")

            # The Gateway proxy can be ready before Nav2 lifecycle activation.
            # Wait for all servers and both Mock TF links before sending a goal.
            self._wait_for_nav2_ready(timeout_sec=75.0)

            # First, complete a real Nav2 goal through the public Gateway proxy.
            authorized_start = len(self._authorized)
            success_goal = self._make_goal(1.50, 1.50)
            accepted = self._wait_future(
                self._action_client.send_goal_async(success_goal),
                15.0,
                "proxy NavigateToPose goal acceptance",
            )
            if not accepted.accepted:
                raise RuntimeError("Gateway proxy rejected the success goal")
            success_uuid = self._goal_uuid(accepted)
            self._wait_authorized_for_goal(success_uuid)
            self._wait_authorized_twist(authorized_start, timeout_sec=20.0)

            success_result = self._wait_future(
                accepted.get_result_async(),
                120.0,
                "proxied Nav2 success result",
            )
            if success_result.status != GoalStatus.STATUS_SUCCEEDED:
                raise RuntimeError(
                    "Expected proxied Nav2 success, got status "
                    f"{success_result.status}"
                )
            self._wait_idle()
            print(
                "PASS: public NavigateToPose -> Gateway reserve/bind/execute "
                "-> matching Coordinator authority -> Nav2 success -> finish"
            )

            # Second, cancel an in-flight goal and prove authority is revoked
            # before the proxy reports the terminal canceled result.
            cancel_authorized_start = len(self._authorized)
            self._odom_motion_seen = False
            self._cancel_monitoring = False
            cancel_goal = self._make_goal(-1.50, -1.50)
            cancel_handle = self._wait_future(
                self._action_client.send_goal_async(cancel_goal),
                15.0,
                "proxy cancellation-test goal acceptance",
            )
            if not cancel_handle.accepted:
                raise RuntimeError("Gateway proxy rejected cancellation goal")
            cancel_uuid = self._goal_uuid(cancel_handle)
            self._wait_authorized_for_goal(cancel_uuid)
            self._wait_authorized_twist(
                cancel_authorized_start, timeout_sec=20.0
            )
            self._spin_until(
                lambda: self._odom_motion_seen,
                "Mock base motion during the proxied goal",
                timeout_sec=15.0,
            )

            self._cancel_monitoring = True
            cancel_response = self._wait_future(
                cancel_handle.cancel_goal_async(),
                12.0,
                "Gateway-first cancel response",
            )
            if not cancel_response.goals_canceling:
                raise RuntimeError(
                    "Gateway proxy did not accept cancellation after revocation"
                )

            self._spin_until(
                lambda: any(
                    state.get("goal_uuid") == cancel_uuid
                    and state.get("phase") == "canceling"
                    and state.get("cancel_requested") is True
                    for state in self._states
                ),
                "Gateway canceling state",
                timeout_sec=4.0,
            )
            self._spin_until(
                lambda: bool(self._protocols)
                and self._protocols[-1].get("authorized") is False
                and self._protocols[-1].get("source") == "none",
                "Coordinator revocation after cancel",
                timeout_sec=4.0,
            )

            canceled_result = self._wait_future(
                cancel_handle.get_result_async(),
                20.0,
                "proxied Nav2 canceled result",
            )
            if canceled_result.status != GoalStatus.STATUS_CANCELED:
                raise RuntimeError(
                    "Expected proxied Nav2 CANCELED, got status "
                    f"{canceled_result.status}"
                )
            self._wait_idle()
            self._spin_until(
                lambda: len(self._authorized) >= 5
                and all(self._is_zero(v) for v in self._authorized[-5:]),
                "isolated authorized Twist returning to zero after revoke",
                timeout_sec=5.0,
            )
            self._spin_until(
                lambda: self._zero_velocity_streak >= 10,
                "10 consecutive zero-velocity Mock Odometry samples",
                timeout_sec=5.0,
            )
            print(
                "PASS: proxy cancel revokes Gateway/Coordinator authority, "
                "cancels Nav2, zeros authorized Twist and stops the Mock base"
            )
            print(
                "Nav2 Action Gateway bridge integration test passed: matching "
                "goal UUID, pre-forward authorization, successful result, "
                "Gateway-first cancel, coordinator revocation, and zero output."
            )
        finally:
            self._stop_launch()

    def _stop_launch(self):
        if self._launch_process is not None:
            if self._launch_process.poll() is None:
                self._launch_process.send_signal(signal.SIGINT)
                try:
                    self._launch_process.wait(timeout=8.0)
                except subprocess.TimeoutExpired:
                    self._launch_process.kill()
                    self._launch_process.wait(timeout=2.0)
    def dump_log(self):
        print(
            "The default Nav2 launch log is owned by the parent smoke-test "
            "harness and is printed by smoke_test_mock_nav2.sh on failure.",
            file=sys.stderr,
        )


def main():
    # Attach to the exact ROS graph started by the parent smoke-test harness.
    # Never reset ROS_DOMAIN_ID here; a different domain may expose stale
    # Action Servers while hiding the current run's Nav2 and Gateway nodes.
    domain_id = os.environ.get("ROS_DOMAIN_ID")
    m1_domain_id = os.environ.get("M1_ROS_DOMAIN_ID")
    if domain_id is None or not domain_id.isdecimal() or not 0 <= int(domain_id) <= 232:
        print("ROS domain preflight failed: a valid inherited ROS_DOMAIN_ID is required.", file=sys.stderr)
        return 2
    if m1_domain_id is not None and m1_domain_id != domain_id:
        print(
            f"ROS domain preflight failed: ROS_DOMAIN_ID={domain_id} "
            f"does not match M1_ROS_DOMAIN_ID={m1_domain_id}.",
            file=sys.stderr,
        )
        return 2
    print(f"Using inherited ROS_DOMAIN_ID={domain_id}", file=sys.stderr)
    rclpy.init()
    node = Nav2GatewayBridgeIntegrationTest()
    try:
        node.run()
    except Exception as exc:
        print(f"Nav2 Gateway bridge test failed: {exc}", file=sys.stderr)
        node.dump_log()
        return 1
    finally:
        node._stop_launch()
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
