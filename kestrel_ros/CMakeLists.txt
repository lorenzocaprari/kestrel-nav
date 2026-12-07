cmake_minimum_required(VERSION 3.28)
project(kestrel_ros)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(kestrel_msgs REQUIRED)

add_library(kestrel_ros SHARED
  src/version.cpp
)
target_include_directories(kestrel_ros
  PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
)
target_compile_options(kestrel_ros PRIVATE -Wall -Wextra -Wpedantic -Werror)
ament_target_dependencies(kestrel_ros PUBLIC rclcpp rclcpp_lifecycle kestrel_msgs)

install(TARGETS kestrel_ros
  EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)
install(DIRECTORY include/ DESTINATION include)

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(kestrel_ros_version_test test/version_test.cpp)
  target_link_libraries(kestrel_ros_version_test kestrel_ros)
endif()

ament_export_dependencies(rclcpp rclcpp_lifecycle kestrel_msgs)
ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
ament_package()
