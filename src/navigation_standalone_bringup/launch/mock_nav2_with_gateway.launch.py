"""Mock Nav2 plus Action Gateway/Coordinator/Authority and proxy Action bridge.

The Command Authority mirrors Nav2's /cmd_vel_nav stream to an isolated
authorized topic, but that output is not connected to the Mock base. The
existing Collision Monitor -> Mock Motion Safety Gate -> Mock base path remains
the only active simulator motion path.
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    share = FindPackageShare("navigation_standalone_bringup")
    mock_nav = PathJoinSubstitution(
        [share, "launch", "mock_nav2.launch.py"]
    )
    wrappers = PathJoinSubstitution(
        [share, "launch", "safety_core_wrappers.launch.py"]
    )
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(mock_nav),
                launch_arguments={
                    "use_sim_time": "false",
                    "start_rviz": "false",
                    "enable_mock_motion": "true",
                }.items(),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(wrappers),
                launch_arguments={
                    "nav_command_topic": "/cmd_vel_nav",
                }.items(),
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="navigate_to_pose_gateway_bridge.py",
                name="navigate_to_pose_gateway_bridge",
                output="screen",
                parameters=[
                    {
                        "public_action_name": "/navigation/gated_navigate_to_pose",
                        "nav2_action_name": "/navigate_to_pose",
                        "gateway_response_timeout_sec": 2.0,
                        "protocol_timeout_sec": 5.0,
                        "nav2_server_timeout_sec": 20.0,
                    }
                ],
            ),
        ]
    )
