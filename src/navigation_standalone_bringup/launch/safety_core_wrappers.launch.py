"""Launch isolated ROS wrappers for Gateway, Coordinator and velocity authority.

The authorized Twist output is intentionally not wired to Nav2, the Mock sink,
or a physical robot interface.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    gateway_rate = LaunchConfiguration("gateway_publish_rate_hz")
    coordinator_rate = LaunchConfiguration("coordinator_publish_rate_hz")
    command_rate = LaunchConfiguration("command_publish_rate_hz")
    gateway_timeout = LaunchConfiguration("gateway_timeout_sec")
    input_timeout = LaunchConfiguration("input_timeout_sec")
    lease_timeout = LaunchConfiguration("lease_timeout_sec")
    nav_command_topic = LaunchConfiguration("nav_command_topic")

    return LaunchDescription(
        [
            DeclareLaunchArgument("gateway_publish_rate_hz", default_value="10.0"),
            DeclareLaunchArgument("coordinator_publish_rate_hz", default_value="20.0"),
            DeclareLaunchArgument("command_publish_rate_hz", default_value="20.0"),
            DeclareLaunchArgument("gateway_timeout_sec", default_value="0.35"),
            DeclareLaunchArgument("input_timeout_sec", default_value="0.25"),
            DeclareLaunchArgument("lease_timeout_sec", default_value="0.5"),
            DeclareLaunchArgument(
                "nav_command_topic", default_value="/navigation/cmd_vel/nav"
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="action_gateway_node.py",
                name="action_gateway",
                output="screen",
                parameters=[{"publish_rate_hz": gateway_rate}],
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="command_coordinator_node.py",
                name="command_coordinator",
                output="screen",
                parameters=[
                    {
                        "gateway_timeout_sec": gateway_timeout,
                        "publish_rate_hz": coordinator_rate,
                    }
                ],
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="cmd_vel_authority_node.py",
                name="cmd_vel_authority",
                output="screen",
                parameters=[
                    {
                        "input_timeout_sec": input_timeout,
                        "lease_timeout_sec": lease_timeout,
                        "publish_rate_hz": command_rate,
                        "nav_command_topic": nav_command_topic,
                        "output_topic": "/navigation/cmd_vel/authorized",
                    }
                ],
            ),
        ]
    )
