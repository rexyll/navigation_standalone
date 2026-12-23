"""Compatibility alias for the default Mock Nav2 + Gateway stack."""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    mock_nav = PathJoinSubstitution(
        [
            FindPackageShare("navigation_standalone_bringup"),
            "launch",
            "mock_nav2.launch.py",
        ]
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
            )
        ]
    )
