#!/usr/bin/env python3
"""ROS integration test for Action Gateway -> Coordinator -> Arbiter wrappers.

This test uses only isolated /navigation/* topics. The authorized velocity
output is not connected to the Mock base or any physical robot sink.
"""

import json
import os
import secrets
from pathlib import Path
import signal
import subprocess
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import String


REQUEST_TOPIC = "/navigation/action_gateway/request"
RESPONSE_TOPIC = "/navigation/action_gateway/response"
STATE_TOPIC = "/navigation/action_gateway/state"
PROTOCOL_TOPIC = "/navigation/coordinator/protocol"
NAV_COMMAND_TOPIC = "/navigation/cmd_vel/nav"
AUTHORIZED_TOPIC = "/navigation/cmd_vel/authorized"
COORDINATOR_DIAGNOSTICS_TOPIC = "/diagnostics/command_coordinator"
AUTHORITY_DIAGNOSTICS_TOPIC = "/diagnostics/cmd_vel_authority"
COORDINATOR_DIAGNOSTIC_STATUS = "navigation_standalone/command_coordinator"
AUTHORITY_DIAGNOSTIC_STATUS = "navigation_standalone/cmd_vel_authority"


class SafetyCoreWrapperIntegrationTest(Node):
    def __init__(self):
        super().__init__("safety_core_wrapper_integration_test")
        self._request_pub = self.create_publisher(String, REQUEST_TOPIC, 10)
        self._nav_command_pub = self.create_publisher(
            Twist, NAV_COMMAND_TOPIC, 10
        )
        self._responses = []
        self._states = []
        self._protocols = []
        self._outputs = []
        self._diagnostics = {}
        self._process = None
        self._log_handle = None
        self._log_path = (
            Path(os.environ.get("RUNNER_TEMP", "/tmp"))
            / "safety-core-wrappers-runtime.log"
        )
        self.create_subscription(
            String, RESPONSE_TOPIC, self._on_response, 10
        )
        self.create_subscription(
            String, STATE_TOPIC, self._on_state, 10
        )
        self.create_subscription(
            String, PROTOCOL_TOPIC, self._on_protocol, 10
        )
        self.create_subscription(
            Twist, AUTHORIZED_TOPIC, self._on_output, 20
        )
        self.create_subscription(
            DiagnosticArray, COORDINATOR_DIAGNOSTICS_TOPIC,
            self._on_diagnostics, 10
        )
        self.create_subscription(
            DiagnosticArray, AUTHORITY_DIAGNOSTICS_TOPIC,
            self._on_diagnostics, 10
        )

    def _on_response(self, message):
        try:
            self._responses.append(json.loads(message.data))
        except (TypeError, ValueError):
            pass

    def _on_state(self, message):
        try:
            self._states.append(json.loads(message.data))
            self._states = self._states[-100:]
        except (TypeError, ValueError):
            pass

    def _on_protocol(self, message):
        try:
            self._protocols.append(json.loads(message.data))
            self._protocols = self._protocols[-200:]
        except (TypeError, ValueError):
            pass

    def _on_output(self, message):
        self._outputs.append(
            (
                message.linear.x,
                message.linear.y,
                message.linear.z,
                message.angular.x,
                message.angular.y,
                message.angular.z,
            )
        )
        self._outputs = self._outputs[-200:]

    def _on_diagnostics(self, message):
        for status in message.status:
            self._diagnostics[status.name] = {
                entry.key: entry.value for entry in status.values
            }

    def _start_launch(self):
        command = [
            "ros2", "launch",
            "navigation_standalone_bringup",
            "safety_core_wrappers.launch.py",
        ]
        self._log_handle = self._log_path.open("w")
        self._process = subprocess.Popen(
            command,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def _spin_until(self, predicate, description, timeout_sec=6.0):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and time.monotonic() < deadline:
            if self._process is not None and self._process.poll() is not None:
                raise RuntimeError(
                    "safety_core_wrappers.launch.py exited with code "
                    f"{self._process.returncode}; see {self._log_path}"
                )
            rclpy.spin_once(self, timeout_sec=0.05)
            if predicate():
                return
        raise TimeoutError(
            f"Timed out waiting for {description}; "
            f"states={self._states[-4:]}; protocols={self._protocols[-4:]}; "
            f"outputs={self._outputs[-8:]}"
        )

    def _send_event(self, event, request_id, **fields):
        payload = {"event": event, "request_id": request_id, **fields}
        message = String()
        message.data = json.dumps(
            payload, separators=(",", ":"), sort_keys=True
        )
        self._request_pub.publish(message)
        self._spin_until(
            lambda: any(
                response.get("request_id") == request_id
                for response in self._responses
            ),
            f"Action Gateway response {request_id}",
        )
        return next(
            response for response in reversed(self._responses)
            if response.get("request_id") == request_id
        )

    @staticmethod
    def _is_zero(values):
        return all(abs(value) < 1e-8 for value in values)

    def _publish_nav_command_until_authorized(self, timeout_sec=3.0):
        deadline = time.monotonic() + timeout_sec
        next_publish = 0.0
        while rclpy.ok() and time.monotonic() < deadline:
            now = time.monotonic()
            if now >= next_publish:
                message = Twist()
                message.linear.x = 0.12
                message.angular.z = 0.08
                self._nav_command_pub.publish(message)
                next_publish = now + 0.05
            rclpy.spin_once(self, timeout_sec=0.02)
            if any(
                abs(values[0]) > 0.05 or abs(values[5]) > 0.03
                for values in self._outputs[-6:]
            ):
                return
        raise TimeoutError(
            "authorized NAV command was not forwarded; "
            f"protocols={self._protocols[-6:]}; outputs={self._outputs[-10:]}"
        )

    def run(self):
        self._start_launch()
        try:
            # Wait for a canonical idle protocol and all three wrapper nodes.
            self._spin_until(
                lambda: bool(self._protocols)
                and bool(self._states)
                and COORDINATOR_DIAGNOSTIC_STATUS in self._diagnostics
                and AUTHORITY_DIAGNOSTIC_STATUS in self._diagnostics
                and bool(
                    self._diagnostics.get(
                        AUTHORITY_DIAGNOSTIC_STATUS, {}
                    ).get("coordinator_epoch")
                )
                and self._diagnostics.get(
                    COORDINATOR_DIAGNOSTIC_STATUS, {}
                ).get("authority_bootstrapped") == "true"
                and self.count_subscribers(REQUEST_TOPIC) >= 1
                and self.count_subscribers(NAV_COMMAND_TOPIC) >= 1
                and self.count_publishers(AUTHORIZED_TOPIC) >= 1,
                "wrapper startup, Arbiter bootstrap ACK, and ROS interface discovery",
                timeout_sec=15.0,
            )
            initial = self._protocols[-1]
            if (
                initial.get("authorized") is not False
                or initial.get("source") != "none"
                or initial.get("phase") != "idle"
            ):
                raise AssertionError(
                    f"initial protocol must be canonical idle: {initial}"
                )
            print("PASS: wrappers start fail-closed with canonical idle protocol")

            # A command without coordinator authority must remain zero.
            for _ in range(4):
                message = Twist()
                message.linear.x = 0.1
                self._nav_command_pub.publish(message)
                rclpy.spin_once(self, timeout_sec=0.05)
            if any(not self._is_zero(values) for values in self._outputs[-4:]):
                raise AssertionError(
                    "NAV command was forwarded before coordinator authority"
                )
            print("PASS: NAV command without authority is blocked")

            reserve = self._send_event(
                "reserve", "reserve-001",
                action_type="navigate_to_pose",
                reservation_id="m1-009-reservation",
            )
            if reserve.get("accepted") is not True:
                raise AssertionError(f"reserve rejected: {reserve}")
            self._spin_until(
                lambda: any(
                    state.get("phase") == "reserved"
                    and state.get("goal_uuid") == ""
                    for state in self._states
                ),
                "reserved gateway state",
            )
            print("PASS: Action Gateway reserves one navigation operation")

            bind = self._send_event(
                "bind_goal", "bind-001",
                reservation_id="m1-009-reservation",
                goal_uuid="m1-009-test-goal",
            )
            if bind.get("accepted") is not True:
                raise AssertionError(f"goal binding rejected: {bind}")
            self._spin_until(
                lambda: any(
                    state.get("goal_uuid") == "m1-009-test-goal"
                    and state.get("phase") == "reserved"
                    for state in self._states
                ),
                "bound gateway goal state",
            )

            executing = self._send_event(
                "mark_executing", "execute-001",
                goal_uuid="m1-009-test-goal",
            )
            if executing.get("accepted") is not True:
                raise AssertionError(f"mark_executing rejected: {executing}")
            self._spin_until(
                lambda: any(
                    protocol.get("authorized") is True
                    and protocol.get("source") == "nav"
                    and protocol.get("goal_uuid") == "m1-009-test-goal"
                    for protocol in self._protocols
                ),
                "coordinator navigation authority protocol",
            )
            self._publish_nav_command_until_authorized()
            print("PASS: executing Gateway operation authorizes NAV protocol and forwards fresh Twist")

            cancel = self._send_event(
                "request_cancel", "cancel-001",
                goal_uuid="m1-009-test-goal",
            )
            if cancel.get("accepted") is not True:
                raise AssertionError(f"cancel request rejected: {cancel}")
            self._spin_until(
                lambda: any(
                    protocol.get("authorized") is False
                    and protocol.get("source") == "none"
                    for protocol in self._protocols[-10:]
                ),
                "coordinator revocation after cancel",
            )
            self._outputs.clear()
            self._spin_until(
                lambda: len(self._outputs) >= 5
                and all(self._is_zero(values) for values in self._outputs[-5:]),
                "zero authorized output after cancel",
            )
            print("PASS: cancel revokes NAV authority and output returns to zero")

            finish = self._send_event(
                "finish", "finish-001",
                goal_uuid="m1-009-test-goal",
            )
            if finish.get("accepted") is not True:
                raise AssertionError(f"finish rejected: {finish}")
            self._spin_until(
                lambda: any(
                    state.get("phase") == "idle"
                    and state.get("action_type") == "none"
                    for state in self._states
                ),
                "idle gateway after finish",
            )
            print(
                "ROS safety-core wrapper integration test passed: "
                "fail-closed startup, reservation/bind/execute, protocol "
                "authorization, fresh NAV command forwarding, cancel revocation "
                "to zero, and operation finish."
            )
        finally:
            self._stop_launch()

    def _stop_launch(self):
        if self._process is not None:
            if self._process.poll() is None:
                self._process.send_signal(signal.SIGINT)
                try:
                    self._process.wait(timeout=6.0)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=2.0)
            if self._log_handle is not None:
                self._log_handle.close()
                self._log_handle = None

    def dump_log(self):
        if self._log_path.exists():
            print(
                "===== safety core wrapper launch log =====",
                file=sys.stderr,
            )
            print(
                self._log_path.read_text(errors="replace")[-14000:],
                file=sys.stderr,
            )


def main():
    # Run independently of the default Mock Nav2 stack without reusing a
    # fixed DDS domain that may already contain stale ROS processes.
    parent_domain = os.environ.get("ROS_DOMAIN_ID")
    m1_domain = os.environ.get("M1_ROS_DOMAIN_ID")
    if (
        parent_domain is None
        or not parent_domain.isdecimal()
        or not 0 <= int(parent_domain) <= 232
        or (m1_domain is not None and m1_domain != parent_domain)
    ):
        print(
            "ROS domain preflight failed: a valid, matching parent "
            "ROS_DOMAIN_ID/M1_ROS_DOMAIN_ID is required.",
            file=sys.stderr,
        )
        return 2

    override = os.environ.get("M1_WRAPPER_TEST_ROS_DOMAIN_ID")
    if override is not None:
        if not override.isdecimal() or not 0 <= int(override) <= 232:
            print(
                "ROS domain preflight failed: M1_WRAPPER_TEST_ROS_DOMAIN_ID "
                "must be between 0 and 232.",
                file=sys.stderr,
            )
            return 2
        if override == parent_domain:
            print(
                "ROS domain preflight failed: wrapper test domain must "
                "differ from the parent domain.",
                file=sys.stderr,
            )
            return 2
        isolated_domain = override
    else:
        # The main M1 selector uses 20..219; reserve 220..232 for this
        # isolated, short-lived wrapper integration test.
        candidates = [
            str(domain)
            for domain in range(220, 233)
            if str(domain) != parent_domain
        ]
        isolated_domain = secrets.choice(candidates)

    os.environ["ROS_DOMAIN_ID"] = isolated_domain
    os.environ["M1_ROS_DOMAIN_ID"] = isolated_domain
    print(
        f"Using isolated wrapper-test ROS_DOMAIN_ID={isolated_domain} "
        f"(parent={parent_domain})",
        file=sys.stderr,
    )
    rclpy.init()
    node = SafetyCoreWrapperIntegrationTest()
    try:
        node.run()
    except Exception as exc:
        print(f"Safety-core wrapper test failed: {exc}", file=sys.stderr)
        node.dump_log()
        return 1
    finally:
        node._stop_launch()
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
