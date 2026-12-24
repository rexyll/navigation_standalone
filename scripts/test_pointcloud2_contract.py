#!/usr/bin/env python3
"""Runtime fault-injection test for the optional PointCloud2 input contract.

Starts a separate read-only monitor on unique /m1_011 topics. It uses only
synthetic PointCloud2 messages and does not publish TF or motion commands.
"""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from rclpy.node import Node
from sensor_msgs.msg import PointCloud2, PointField


TOPIC = "/m1_011/points"
DIAGNOSTICS = "/m1_011/diagnostics"
STATUS_NAME = "robodog_navigation_input/point_cloud"


def _field(name, offset, datatype=PointField.FLOAT32, count=1):
    field = PointField()
    field.name = name
    field.offset = offset
    field.datatype = datatype
    field.count = count
    return field


def _valid_cloud(stamp):
    cloud = PointCloud2()
    cloud.header.stamp = stamp
    cloud.header.frame_id = "lidar_link"
    cloud.height = 1
    cloud.width = 2
    cloud.fields = [
        _field("x", 0),
        _field("y", 4),
        _field("z", 8),
    ]
    cloud.is_bigendian = False
    cloud.point_step = 12
    cloud.row_step = 24
    cloud.data = [0] * 24
    cloud.is_dense = True
    return cloud


class PointCloud2ContractRuntimeTest(Node):
    def __init__(self):
        super().__init__("m1_011_pointcloud2_runtime_test")
        self._publisher = self.create_publisher(PointCloud2, TOPIC, 10)
        self._diagnostics = None
        self._process = None
        self._log_path = (
            Path(os.environ.get("RUNNER_TEMP", "/tmp"))
            / "m1-011-pointcloud2-monitor.log"
        )
        self._log_handle = None
        self.create_subscription(
            DiagnosticArray, DIAGNOSTICS, self._on_diagnostics, 20
        )

    def _on_diagnostics(self, message):
        for status in message.status:
            if status.name != STATUS_NAME:
                continue
            values = {item.key: item.value for item in status.values}
            self._diagnostics = {
                "state": values.get("state"),
                "reason": values.get("reason", status.message),
                "level": status.level,
            }

    def _start_monitor(self):
        command = [
            "ros2", "run",
            "navigation_standalone_diagnostics",
            "navigation_input_monitor.py",
            "--ros-args",
            "-r", "__node:=m1_011_pointcloud_monitor",
            "-p", "odom_topic:=/odom",
            "-p", "scan_topic:=/scan",
            "-p", f"diagnostics_topic:={DIAGNOSTICS}",
            "-p", f"pointcloud_topic:={TOPIC}",
            "-p", "pointcloud_frame:=lidar_link",
            "-p", "pointcloud_timeout_sec:=0.5",
            "-p", "pointcloud_stamp_max_age_sec:=1.0",
        ]
        self._log_handle = self._log_path.open("w")
        self._process = subprocess.Popen(
            command,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env=os.environ.copy(),
        )

    def _spin_until(self, predicate, description, timeout_sec=6.0):
        deadline = time.monotonic() + timeout_sec
        while rclpy.ok() and time.monotonic() < deadline:
            if self._process is not None and self._process.poll() is not None:
                raise RuntimeError(
                    "PointCloud2 monitor exited with code "
                    f"{self._process.returncode}; log={self._log_path}"
                )
            rclpy.spin_once(self, timeout_sec=0.05)
            if predicate():
                return
        raise TimeoutError(
            f"Timed out waiting for {description}; "
            f"last_pointcloud_status={self._diagnostics}"
        )

    def _wait_for_subscriber(self):
        self._spin_until(
            lambda: self._publisher.get_subscription_count() > 0,
            "optional PointCloud2 monitor subscription",
            timeout_sec=10.0,
        )

    def _expect(self, cloud, state, reason, label):
        self._diagnostics = None
        deadline = time.monotonic() + 6.0
        next_publish = 0.0
        while rclpy.ok() and time.monotonic() < deadline:
            now = time.monotonic()
            if now >= next_publish:
                # Keep the valid sample fresh while DDS discovery/data delivery
                # settles on loaded runners. Invalid/stale fixtures stay fixed.
                if state == "FRESH":
                    cloud.header.stamp = self.get_clock().now().to_msg()
                self._publisher.publish(cloud)
                next_publish = now + 0.1
            rclpy.spin_once(self, timeout_sec=0.05)
            if (
                self._diagnostics is not None
                and self._diagnostics["state"] == state
                and self._diagnostics["reason"] == reason
            ):
                print(f"PASS: PointCloud2 {label} -> {state}/{reason}")
                return
        raise TimeoutError(
            f"Timed out waiting for {label} -> {state}/{reason}; "
            f"last_pointcloud_status={self._diagnostics}"
        )

    def _now_stamp(self):
        return self.get_clock().now().to_msg()

    def run(self):
        self._start_monitor()
        try:
            self._wait_for_subscriber()
            valid = _valid_cloud(self._now_stamp())
            self._expect(valid, "FRESH", "pointcloud2_layout_valid", "valid layout")

            empty = _valid_cloud(self._now_stamp())
            empty.width = 0
            empty.height = 0
            empty.point_step = 0
            empty.row_step = 0
            empty.fields = []
            empty.data = []
            self._expect(empty, "INVALID", "pointcloud_empty", "empty cloud")

            wrong_frame = _valid_cloud(self._now_stamp())
            wrong_frame.header.frame_id = "camera_link"
            self._expect(
                wrong_frame, "INVALID", "unexpected_pointcloud_frame",
                "wrong frame",
            )

            zero_stamp = _valid_cloud(self._now_stamp())
            zero_stamp.header.stamp.sec = 0
            zero_stamp.header.stamp.nanosec = 0
            self._expect(
                zero_stamp, "INVALID", "header_stamp_zero", "zero stamp"
            )

            stale_stamp = _valid_cloud(self._now_stamp())
            now_ns = self.get_clock().now().nanoseconds - 2_000_000_000
            stale_stamp.header.stamp.sec = now_ns // 1_000_000_000
            stale_stamp.header.stamp.nanosec = now_ns % 1_000_000_000
            self._expect(
                stale_stamp, "STALE", "header_stamp_stale", "stale stamp"
            )

            short_row = _valid_cloud(self._now_stamp())
            short_row.row_step = 23
            short_row.data = [0] * 23
            self._expect(
                short_row, "INVALID", "pointcloud_row_step_too_small",
                "row_step too small",
            )

            truncated = _valid_cloud(self._now_stamp())
            truncated.data = [0] * 23
            self._expect(
                truncated, "INVALID", "pointcloud_data_length_mismatch",
                "truncated data",
            )

            missing_xyz = _valid_cloud(self._now_stamp())
            missing_xyz.fields = missing_xyz.fields[:2]
            self._expect(
                missing_xyz, "INVALID", "pointcloud_missing_xyz_field:z",
                "missing z field",
            )

            bad_datatype = _valid_cloud(self._now_stamp())
            bad_datatype.fields[1].datatype = 99
            self._expect(
                bad_datatype, "INVALID",
                "pointcloud_field_datatype_invalid:y",
                "unsupported field datatype",
            )

            out_of_bounds = _valid_cloud(self._now_stamp())
            out_of_bounds.fields[2].offset = 10
            self._expect(
                out_of_bounds, "INVALID",
                "pointcloud_field_out_of_bounds:z",
                "field outside point_step",
            )

            self._diagnostics = None
            self._spin_until(
                lambda: self._diagnostics is not None
                and self._diagnostics["state"] == "STALE"
                and self._diagnostics["reason"] == "receive_timeout",
                "PointCloud2 receive timeout after publisher goes silent",
                timeout_sec=4.0,
            )
            print(
                "PASS: PointCloud2 stream silence -> STALE/receive_timeout"
            )
            print(
                "PointCloud2 runtime contract test passed: valid, empty, "
                "frame/stamp, row/data layout, required fields, datatype, "
                "field bounds and receive timeout were classified."
            )
        finally:
            self._stop_monitor()

    def _stop_monitor(self):
        if self._process is not None:
            if self._process.poll() is None:
                os.killpg(self._process.pid, signal.SIGINT)
                try:
                    self._process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=2.0)
            self._process = None
        if self._log_handle is not None:
            self._log_handle.close()
            self._log_handle = None

    def dump_log(self):
        if self._log_path.exists():
            print(
                "===== PointCloud2 monitor log =====",
                file=sys.stderr,
            )
            print(
                self._log_path.read_text(errors="replace")[-12000:],
                file=sys.stderr,
            )


def main():
    # This test attaches to the parent's active Mock Nav2 graph. It must use
    # the same ROS domain; a fallback can silently select a stale graph.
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
    node = PointCloud2ContractRuntimeTest()
    try:
        node.run()
    except Exception as exc:
        print(f"PointCloud2 runtime contract test failed: {exc}", file=sys.stderr)
        node.dump_log()
        return 1
    finally:
        node._stop_monitor()
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
