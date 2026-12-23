cmake_minimum_required(VERSION 3.8)
project(navigation_standalone_diagnostics)

find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)

ament_python_install_package(${PROJECT_NAME})

install(
  PROGRAMS scripts/navigation_input_monitor.py
  DESTINATION lib/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(
    test_navigation_input_contract_core
    test/test_navigation_input_contract_core.py
  )
  ament_add_pytest_test(
    test_pointcloud2_contract_core
    test/test_pointcloud2_contract_core.py
  )
  ament_add_pytest_test(
    test_livox_custommsg_contract_core
    test/test_livox_custommsg_contract_core.py
  )
endif()

ament_package()
