"""Software-only Nav2 demo. No real robot adapter or hardware command sink is launched."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")
    start_rviz = LaunchConfiguration("start_rviz")
    enable_mock_motion = LaunchConfiguration("enable_mock_motion")

    bringup_share = FindPackageShare("navigation_standalone_bringup")
    description_launch = PathJoinSubstitution(
        [
            FindPackageShare("navigation_standalone_description"),
            "launch",
            "description.launch.py",
        ]
    )
    nav2_launch = PathJoinSubstitution(
        [
            bringup_share,
            "launch",
            "navigation_nodes.launch.py",
        ]
    )
    safety_wrappers_launch = PathJoinSubstitution(
        [bringup_share, "launch", "safety_core_wrappers.launch.py"]
    )
    params_file = PathJoinSubstitution(
        [bringup_share, "config", "nav2", "mock_nav2_params.yaml"]
    )
    map_file = PathJoinSubstitution(
        [bringup_share, "config", "maps", "mock_site.yaml"]
    )
    rviz_file = PathJoinSubstitution(
        [bringup_share, "rviz", "mock_nav2.rviz"]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("use_sim_time", default_value="false"),
            DeclareLaunchArgument(
                "start_rviz",
                default_value="false",
                description="Start RViz2 (requires a graphical session)",
            ),
            DeclareLaunchArgument(
                "enable_mock_motion",
                default_value="true",
                description="Allow the software-only mock base to move in simulation",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(description_launch),
                launch_arguments={"use_sim_time": use_sim_time}.items(),
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="mock_base_simulator.py",
                name="mock_base_simulator",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "enable_motion": enable_mock_motion,
                        "command_topic": "/mock/cmd_vel",
                        "initial_x": -1.5,
                        "initial_y": 0.0,
                        "initial_yaw": 0.0,
                    }
                ],
            ),
            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name="mock_map_to_odom",
                arguments=[
                    "0", "0", "0",
                    "0", "0", "0",
                    "map", "odom",
                ],
                parameters=[{"use_sim_time": use_sim_time}],
                output="screen",
            ),
            Node(
                package="nav2_map_server",
                executable="map_server",
                name="map_server",
                output="screen",
                parameters=[
                    {"yaml_filename": map_file, "use_sim_time": use_sim_time}
                ],
            ),
            Node(
                package="nav2_lifecycle_manager",
                executable="lifecycle_manager",
                name="map_lifecycle_manager",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "autostart": True,
                        "node_names": ["map_server"],
                    }
                ],
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(nav2_launch),
                launch_arguments={
                    "use_sim_time": use_sim_time,
                    "params_file": params_file,
                    "autostart": "true",
                    "use_composition": "False",
                    "use_respawn": "False",
                }.items(),
            ),
            Node(
                package="navigation_standalone_diagnostics",
                executable="navigation_input_monitor.py",
                name="navigation_input_monitor",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "odom_topic": "/odom",
                        "scan_topic": "/scan",
                        "map_frame": "map",
                        "odom_frame": "odom",
                        "base_frame": "base_link",
                        "scan_frame": "base_link",
                        "diagnostics_topic": "/diagnostics/navigation_input",
                        "map_to_odom_max_age_sec": 0.0,
                    }
                ],
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="mock_motion_safety_gate.py",
                name="mock_motion_safety_gate",
                output="screen",
                parameters=[
                    {
                        "diagnostics_topic": "/diagnostics/navigation_input",
                        "gate_diagnostics_topic": "/diagnostics/mock_motion_safety_gate",
                        "command_input_topic": "/navigation/cmd_vel/authorized",
                        "command_output_topic": "/mock/cmd_vel",
                        "diagnostics_timeout_sec": 0.5,
                        "command_timeout_sec": 0.25,
                        "publish_rate_hz": 20.0,
                    }
                ],
            ),
            # Full software-only command path:
            # Nav2 -> smoother -> Collision Monitor -> Command Authority
            # -> Mock-only Motion Safety Gate -> synthetic Mock simulator.
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(safety_wrappers_launch),
                launch_arguments={
                    "nav_command_topic": "/mock/cmd_vel_collision",
                }.items(),
            ),
            Node(
                package="navigation_standalone_bringup",
                executable="navigate_to_pose_gateway_bridge.py",
                name="navigate_to_pose_gateway_bridge",
                output="screen",
                parameters=[
                    {
                        "public_action_name": "/navigate_to_pose",
                        "nav2_action_name": "/navigation/nav2/navigate_to_pose",
                        "gateway_response_timeout_sec": 2.0,
                        "protocol_timeout_sec": 5.0,
                        "nav2_server_timeout_sec": 20.0,
                    }
                ],
            ),
            Node(
                package="rviz2",
                executable="rviz2",
                name="rviz2",
                condition=IfCondition(start_rviz),
                arguments=["-d", rviz_file],
                parameters=[{"use_sim_time": use_sim_time}],
                output="screen",
            ),
        ]
    )
