cmake_minimum_required(VERSION 3.8)
project(navigation_standalone_bringup)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY launch config rviz behavior_trees
  DESTINATION share/${PROJECT_NAME}
)

install(
  PROGRAMS
    scripts/mock_base_simulator.py
    scripts/mock_motion_safety_gate.py
    scripts/action_gateway_node.py
    scripts/command_coordinator_node.py
    scripts/cmd_vel_authority_node.py
    scripts/navigate_to_pose_gateway_bridge.py
  DESTINATION lib/${PROJECT_NAME}
)

install(
  FILES scripts/mock_geometry.py
  DESTINATION lib/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(
    test_mock_base_simulator
    test/test_mock_base_simulator.py
  )
endif()

ament_package()
