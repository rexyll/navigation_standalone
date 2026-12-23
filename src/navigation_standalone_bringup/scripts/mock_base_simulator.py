#!/usr/bin/env python3
"""Software-only differential-drive mock base for Nav2 integration tests.

This node publishes synthetic Odometry, TF and LaserScan and consumes only
/mock/cmd_vel. It is not a robot driver and must never be connected to a
physical machine. Real robot motion commands are intentionally out of scope.
"""

import math
import time

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from sensor_msgs.msg import LaserScan
from tf2_ros import TransformBroadcaster


def ray_box(ox, oy, dx, dy, box):
    """Return the first non-negative ray/axis-aligned-box intersection."""
    xmin, xmax, ymin, ymax = box
    tmin = -float("inf")
    tmax = float("inf")

    for origin, direction, low, high in (
        (ox, dx, xmin, xmax),
        (oy, dy, ymin, ymax),
    ):
        if abs(direction) < 1e-12:
            if origin < low or origin > high:
                return None
            continue
        a = (low - origin) / direction
        b = (high - origin) / direction
        tmin = max(tmin, min(a, b))
        tmax = min(tmax, max(a, b))

    if tmax < max(tmin, 0.0):
        return None
    return tmin if tmin >= 0.0 else tmax


class MockBaseSimulator(Node):
    def __init__(self):
        super().__init__("mock_base_simulator")

        self.declare_parameter("update_rate", 50.0)
        self.declare_parameter("scan_rate", 10.0)
        self.declare_parameter("command_timeout_sec", 0.5)
        self.declare_parameter("initial_x", -1.5)
        self.declare_parameter("initial_y", 0.0)
        self.declare_parameter("initial_yaw", 0.0)
        self.declare_parameter("enable_motion", True)
        self.declare_parameter("max_linear_speed", 0.25)
        self.declare_parameter("max_angular_speed", 0.8)
        self.declare_parameter("command_topic", "/mock/cmd_vel")

        update_rate = float(self.get_parameter("update_rate").value)
        scan_rate = float(self.get_parameter("scan_rate").value)
        self.command_timeout = float(
            self.get_parameter("command_timeout_sec").value
        )
        self.enable_motion = bool(self.get_parameter("enable_motion").value)
        self.max_linear_speed = float(
            self.get_parameter("max_linear_speed").value
        )
        self.max_angular_speed = float(
            self.get_parameter("max_angular_speed").value
        )
        command_topic = str(self.get_parameter("command_topic").value)

        if update_rate <= 0.0 or scan_rate <= 0.0:
            raise ValueError("update_rate and scan_rate must be positive")
        if self.command_timeout <= 0.0:
            raise ValueError("command_timeout_sec must be positive")
        if self.max_linear_speed <= 0.0 or self.max_angular_speed <= 0.0:
            raise ValueError("mock speed limits must be positive")

        self.x = float(self.get_parameter("initial_x").value)
        self.y = float(self.get_parameter("initial_y").value)
        self.yaw = float(self.get_parameter("initial_yaw").value)
        self.v = 0.0
        self.w = 0.0
        self._last_update = time.monotonic()
        self._last_command = 0.0

        self._obstacles = [(-0.35, -0.10, -0.75, 0.75)]
        self._world_bounds = (-2.45, 2.45, -2.45, 2.45)

        self._odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self._scan_pub = self.create_publisher(LaserScan, "/scan", 10)
        self._tf_broadcaster = TransformBroadcaster(self)
        self._cmd_sub = self.create_subscription(
            Twist, command_topic, self._on_command, 10
        )

        self._update_timer = self.create_timer(1.0 / update_rate, self._update)
        self._scan_timer = self.create_timer(1.0 / scan_rate, self._publish_scan)

        self.get_logger().warning(
            "SOFTWARE-ONLY MOCK BASE active: synthetic /odom, /scan and "
            f"odom->base_link; consuming {command_topic}. No hardware is connected."
        )

    def _on_command(self, msg: Twist):
        values = (msg.linear.x, msg.linear.y, msg.angular.z)
        if not all(math.isfinite(value) for value in values):
            self.v = 0.0
            self.w = 0.0
            return
        self._last_command = time.monotonic()
        if not self.enable_motion:
            self.v = 0.0
            self.w = 0.0
            return
        # The demo intentionally models a differential-drive base. Lateral
        # velocity is ignored and is not a statement about quadruped capability.
        self.v = max(
            -self.max_linear_speed,
            min(self.max_linear_speed, float(msg.linear.x)),
        )
        self.w = max(
            -self.max_angular_speed,
            min(self.max_angular_speed, float(msg.angular.z)),
        )

    def _update(self):
        now = time.monotonic()
        dt = max(0.0, min(now - self._last_update, 0.1))
        self._last_update = now

        if not self.enable_motion or now - self._last_command > self.command_timeout:
            self.v = 0.0
            self.w = 0.0

        self.x += self.v * math.cos(self.yaw) * dt
        self.y += self.v * math.sin(self.yaw) * dt
        self.yaw = math.atan2(
            math.sin(self.yaw + self.w * dt),
            math.cos(self.yaw + self.w * dt),
        )

        stamp = self.get_clock().now().to_msg()
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = "odom"
        odom.child_frame_id = "base_link"
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation.z = math.sin(self.yaw / 2.0)
        odom.pose.pose.orientation.w = math.cos(self.yaw / 2.0)
        odom.twist.twist.linear.x = self.v
        odom.twist.twist.angular.z = self.w
        # Non-zero synthetic variances are for test fixtures only.
        odom.pose.covariance[0] = 0.01
        odom.pose.covariance[7] = 0.01
        odom.pose.covariance[35] = 0.02
        odom.twist.covariance[0] = 0.02
        odom.twist.covariance[35] = 0.03
        self._odom_pub.publish(odom)

        transform = TransformStamped()
        transform.header.stamp = stamp
        transform.header.frame_id = "odom"
        transform.child_frame_id = "base_link"
        transform.transform.translation.x = self.x
        transform.transform.translation.y = self.y
        transform.transform.rotation.z = math.sin(self.yaw / 2.0)
        transform.transform.rotation.w = math.cos(self.yaw / 2.0)
        self._tf_broadcaster.sendTransform(transform)

    def _publish_scan(self):
        stamp = self.get_clock().now().to_msg()
        scan = LaserScan()
        scan.header.stamp = stamp
        scan.header.frame_id = "base_link"
        scan.angle_min = -2.35619449
        scan.angle_max = 2.35619449
        scan.angle_increment = math.pi / 180.0
        scan.time_increment = 0.0
        scan.scan_time = 0.1
        scan.range_min = 0.12
        scan.range_max = 8.0

        angle = scan.angle_min
        while angle <= scan.angle_max + 1e-8:
            direction = self.yaw + angle
            dx = math.cos(direction)
            dy = math.sin(direction)
            distance = ray_box(
                self.x, self.y, dx, dy, self._world_bounds
            )
            for obstacle in self._obstacles:
                hit = ray_box(self.x, self.y, dx, dy, obstacle)
                if hit is not None and hit > 0.0:
                    distance = hit if distance is None else min(distance, hit)

            if distance is None or distance > scan.range_max:
                scan.ranges.append(float("inf"))
            else:
                scan.ranges.append(max(scan.range_min, distance))
            angle += scan.angle_increment

        scan.intensities = [0.0] * len(scan.ranges)
        self._scan_pub.publish(scan)


def main(args=None):
    rclpy.init(args=args)
    node = MockBaseSimulator()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.v = 0.0
        node.w = 0.0
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
