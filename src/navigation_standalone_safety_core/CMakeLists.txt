cmake_minimum_required(VERSION 3.8)
project(navigation_standalone_safety_core)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

ament_python_install_package(${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_action_gateway_core test/test_action_gateway_core.py)
  ament_add_pytest_test(test_command_coordinator_core test/test_command_coordinator_core.py)
  ament_add_pytest_test(test_cmd_vel_arbiter_core test/test_cmd_vel_arbiter_core.py)
  ament_add_pytest_test(test_cmd_vel_authority_core test/test_cmd_vel_authority_core.py)
  ament_add_pytest_test(test_cmd_vel_lease_core test/test_cmd_vel_lease_core.py)
  ament_add_pytest_test(test_cmd_vel_protocol_authority_core test/test_cmd_vel_protocol_authority_core.py)
  ament_add_pytest_test(test_mock_motion_safety_gate_core test/test_mock_motion_safety_gate_core.py)
endif()

ament_package()
