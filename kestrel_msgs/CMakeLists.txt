cmake_minimum_required(VERSION 3.28)
project(kestrel_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/KeyframeId.msg"
  "msg/Keyframe.msg"
  "msg/GraphUpdate.msg"
  "msg/LoopClosure.msg"
  "msg/KestrelStatus.msg"
  DEPENDENCIES builtin_interfaces geometry_msgs sensor_msgs std_msgs
)

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(kestrel_msgs_smoke test/test_msg_files.py)
endif()

ament_export_dependencies(rosidl_default_runtime)
ament_package()
