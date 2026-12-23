#!/usr/bin/env python3
"""ROS end-to-end fault injection for the read-only navigation input monitor.

A separate monitor is started with isolated topic and TF names. The test
publishes synthetic Odometry, LaserScan and TF only; it never connects to
Nav2 command topics, vendor SDKs or physical robot hardware.
"""

import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import TransformBroadcaster


NAMESPACE = "/m1_007_fault_injection"
ODOM_TOPIC = f"{NAMESPACE}/odom"
SCAN_TOPIC = f"{NAMESPACE}/scan"
DIAGNOSTICS_TOPIC = f"{NAMESPACE}/diagnostics"
TF_TOPIC = f"{NAMESPACE}/tf"


class NavigationInputFaultInjection(Node):
    def __init__(self):
        super().__init__("navigation_input_fault_injection")
        self.odom_mode = "valid"
        self.scan_mode = "valid"
        self.odom_enabled = True
        self.scan_enabled = True
        self.tf_enabled = False
        self.latest_status = {}
        self.monitor_process = None
        self.monitor_log_handle = None
        self.monitor_log_path = (
            Path(os.environ.get("RUNNER_TEMP", "/tmp"))
            / "navigation-input-monitor-fault-injection.log"
        )

        self.odom_pub = self.create_publisher(
            Odometry, ODOM_TOPIC, qos_profile_sensor_data
        )
        self.scan_pub = self.create_publisher(
            LaserScan, SCAN_TOPIC, qos_profile_sensor_data
        )
        self.tf_broadcaster = TransformBroadcaster(self)
        self.create_subscription(
            DiagnosticArray, DIAGNOSTICS_TOPIC, self._on_diagnostics, 20
        )
        self.timer = self.create_timer(0.05, self._publish_inputs)

    def _on_diagnostics(self, message):
        for status in message.status:
            values = {entry.key: entry.value for entry in status.values}
            self.latest_status[status.name] = {
                "state": values.get("state", ""),
                "reason": values.get("reason", status.message),
                "message": status.message,
                "level": status.level,
            }

    def _make_stamp(self, age_sec=0.0):
        return (self.get_clock().now() - Duration(seconds=age_sec)).to_msg()

    def _publish_inputs(self):
        if self.odom_enabled:
            message = Odometry()
            message.header.stamp = self._make_stamp(
                2.0 if self.odom_mode == "stale_stamp" else 0.0
            )
            message.header.frame_id = (
                "invalid_odom"
                if self.odom_mode == "wrong_frame"
                else "odom"
            )
            message.child_frame_id = "base_link"
            message.pose.pose.orientation.w = 1.0
            if self.odom_mode == "nan":
                message.pose.pose.position.x = math.nan
            elif self.odom_mode == "inf":
                message.twist.twist.linear.x = math.inf
            self.odom_pub.publish(message)

        if self.scan_enabled:
            message = LaserScan()
            message.header.stamp = self._make_stamp(
                2.0 if self.scan_mode == "stale_stamp" else 0.0
            )
            message.header.frame_id = (
                "invalid_laser"
                if self.scan_mode == "wrong_frame"
                else "base_link"
            )
            message.angle_min = -1.0
            message.angle_max = 1.0
            message.angle_increment = 1.0
            message.time_increment = 0.0
            message.scan_time = 0.1
            message.range_min = 0.1
            message.range_max = 10.0
            message.ranges = [1.0, 2.0, 3.0]
            if self.scan_mode == "nan":
                message.ranges[1] = math.nan
            elif self.scan_mode == "negative_inf":
                message.ranges[1] = -math.inf
            self.scan_pub.publish(message)

        if self.tf_enabled:
            stamp = self.get_clock().now().to_msg()
            map_to_odom = TransformStamped()
            map_to_odom.header.stamp = stamp
            map_to_odom.header.frame_id = "map"
            map_to_odom.child_frame_id = "odom"
            map_to_odom.transform.rotation.w = 1.0

            odom_to_base = TransformStamped()
            odom_to_base.header.stamp = stamp
            odom_to_base.header.frame_id = "odom"
            odom_to_base.child_frame_id = "base_link"
            odom_to_base.transform.rotation.w = 1.0
            self.tf_broadcaster.sendTransform([map_to_odom, odom_to_base])

    def _start_monitor(self):
        command = [
            "ros2",
            "run",
            "navigation_standalone_diagnostics",
            "navigation_input_monitor.py",
            "--ros-args",
            "-p",
            f"odom_topic:={ODOM_TOPIC}",
            "-p",
            f"scan_topic:={SCAN_TOPIC}",
            "-p",
            f"diagnostics_topic:={DIAGNOSTICS_TOPIC}",
            "-p",
            "odom_timeout_sec:=0.35",
            "-p",
            "scan_timeout_sec:=0.35",
            "-p",
            "odom_stamp_max_age_sec:=0.25",
            "-p",
            "scan_stamp_max_age_sec:=0.25",
            "-p",
            "tf_timeout_sec:=0.30",
            "-p",
            "publish_rate_hz:=20.0",
            "--remap",
            f"/tf:={TF_TOPIC}",
            "--remap",
            f"/tf_static:={NAMESPACE}/tf_static",
        ]
        self.monitor_log_handle = self.monitor_log_path.open("w")
        self.monitor_process = subprocess.Popen(
            command,
            stdout=self.monitor_log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def _status(self, key):
        return self.latest_status.get(
            f"robodog_navigation_input/{key}", {}
        )

    def _wait_status(self, key, state, reason=None, timeout_sec=5.0):
        deadline = time.monotonic() + timeout_sec
        last = {}
        while rclpy.ok() and time.monotonic() < deadline:
            if (
                self.monitor_process is not None
                and self.monitor_process.poll() is not None
            ):
                raise RuntimeError(
                    "navigation_input_monitor exited unexpectedly with code "
                    f"{self.monitor_process.returncode}; see "
                    f"{self.monitor_log_path}"
                )
            rclpy.spin_once(self, timeout_sec=0.05)
            last = self._status(key)
            state_ok = last.get("state") == state
            reason_ok = reason is None or last.get("reason") == reason
            if state_ok and reason_ok:
                return last
        raise TimeoutError(
            f"Expected {key} state={state} reason={reason}; last status={last}"
        )

    def run(self):
        self._start_monitor()
        try:
            # Verify missing TF is distinct from stale sensor streams.
            self._wait_status(
                "odometry", "FRESH", "odometry_contract_valid"
            )
            self._wait_status(
                "laser_scan", "FRESH", "laser_scan_contract_valid"
            )
            self._wait_status(
                "tf_odom_to_base", "INVALID", "transform_unavailable"
            )
            print(
                "PASS: missing odom->base_link TF -> "
                "INVALID/transform_unavailable"
            )

            # Establish a complete healthy baseline.
            self.tf_enabled = True
            self._wait_status(
                "tf_odom_to_base", "FRESH", "transform_available"
            )
            self._wait_status(
                "tf_map_to_odom", "FRESH", "transform_available"
            )
            self._wait_status("summary", "FRESH")
            print("PASS: valid Odometry + LaserScan + TF -> all inputs FRESH")

            # Odometry freshness and structural contract failures.
            self.odom_mode = "stale_stamp"
            self._wait_status("odometry", "STALE", "header_stamp_stale")
            print("PASS: stale Odometry stamp -> STALE/header_stamp_stale")

            self.odom_mode = "wrong_frame"
            self._wait_status(
                "odometry", "INVALID", "unexpected_odom_frame"
            )
            print(
                "PASS: wrong Odometry frame -> "
                "INVALID/unexpected_odom_frame"
            )

            self.odom_mode = "nan"
            self._wait_status(
                "odometry", "INVALID", "pose[0]_not_finite"
            )
            print("PASS: Odometry NaN -> INVALID/pose[0]_not_finite")

            self.odom_mode = "inf"
            self._wait_status(
                "odometry", "INVALID", "twist[0]_not_finite"
            )
            print("PASS: Odometry Inf -> INVALID/twist[0]_not_finite")
            self.odom_mode = "valid"

            # LaserScan freshness and invalid-measurement contracts.
            self.scan_mode = "stale_stamp"
            self._wait_status("laser_scan", "STALE", "header_stamp_stale")
            print("PASS: stale LaserScan stamp -> STALE/header_stamp_stale")

            self.scan_mode = "wrong_frame"
            self._wait_status(
                "laser_scan", "INVALID", "unexpected_scan_frame"
            )
            print(
                "PASS: wrong LaserScan frame -> "
                "INVALID/unexpected_scan_frame"
            )

            self.scan_mode = "nan"
            self._wait_status(
                "laser_scan", "INVALID", "ranges[1]_invalid"
            )
            print("PASS: LaserScan NaN -> INVALID/ranges[1]_invalid")

            self.scan_mode = "negative_inf"
            self._wait_status(
                "laser_scan", "INVALID", "ranges[1]_invalid"
            )
            print("PASS: LaserScan -Inf -> INVALID/ranges[1]_invalid")
            self.scan_mode = "valid"

            # Stop TF updates while both sensor streams remain fresh.
            self.tf_enabled = False
            self._wait_status(
                "tf_odom_to_base", "STALE", "transform_stale"
            )
            print("PASS: stopped TF updates -> STALE/transform_stale")

            # Recover to a healthy input summary after TF resumes.
            self.tf_enabled = True
            self._wait_status(
                "tf_odom_to_base", "FRESH", "transform_available"
            )
            self._wait_status("summary", "FRESH")
            print("PASS: restored TF -> navigation input summary FRESH")

            # Receive timeout differs from an old message header stamp.
            self.odom_enabled = False
            self._wait_status("odometry", "STALE", "receive_timeout")
            print("PASS: Odometry stream stopped -> STALE/receive_timeout")
            self.odom_enabled = True
            self._wait_status(
                "odometry", "FRESH", "odometry_contract_valid"
            )

            self.scan_enabled = False
            self._wait_status("laser_scan", "STALE", "receive_timeout")
            print("PASS: LaserScan stream stopped -> STALE/receive_timeout")
            self.scan_enabled = True
            self._wait_status(
                "laser_scan", "FRESH", "laser_scan_contract_valid"
            )
            self._wait_status("summary", "FRESH")
            print(
                "Navigation input fault-injection test passed: missing/stale TF, "
                "stale streams, receive timeouts, invalid frames, and NaN/Inf "
                "values were classified with the expected diagnostic states."
            )
        finally:
            self._stop_monitor()

    def _stop_monitor(self):
        if self.monitor_process is not None:
            if self.monitor_process.poll() is None:
                self.monitor_process.send_signal(signal.SIGINT)
                try:
                    self.monitor_process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    self.monitor_process.kill()
                    self.monitor_process.wait(timeout=2.0)
            if self.monitor_log_handle is not None:
                self.monitor_log_handle.close()
                self.monitor_log_handle = None

    def dump_monitor_log(self):
        try:
            if self.monitor_log_path.exists():
                print(
                    "===== navigation_input_monitor log =====",
                    file=sys.stderr,
                )
                print(
                    self.monitor_log_path.read_text(errors="replace")[-12000:],
                    file=sys.stderr,
                )
        except OSError as exc:
            print(f"Could not read monitor log: {exc}", file=sys.stderr)


def main():
    rclpy.init(
        args=["--ros-args", "--remap", f"/tf:={TF_TOPIC}"]
    )
    node = NavigationInputFaultInjection()
    try:
        node.run()
    except Exception as exc:
        print(
            f"Navigation input fault-injection test failed: {exc}",
            file=sys.stderr,
        )
        node.dump_monitor_log()
        return 1
    finally:
        node._stop_monitor()
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
