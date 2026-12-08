cmake_minimum_required(VERSION 3.28)
project(kestrel-nav VERSION 0.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
# No C++ modules in this tree; GCC 14+ would inject -fmodules-ts otherwise.
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)

option(KESTREL_BUILD_TESTING "Build Catch2 tests" ON)

# Resolve every pinned Conan package at configure time. Standalone CMake builds
# kestrel_core + kestrel_eval; ament packages (msgs/ros/bringup) use colcon.
find_package(Eigen3 REQUIRED CONFIG)
find_package(Sophus REQUIRED CONFIG)
find_package(Ceres REQUIRED CONFIG)
find_package(GTSAM REQUIRED CONFIG)
find_package(OpenCV REQUIRED CONFIG)
find_package(onnxruntime REQUIRED CONFIG)
find_package(behaviortree_cpp REQUIRED CONFIG)
find_package(dbow3 REQUIRED CONFIG)

add_library(kestrel_core
    kestrel_core/src/version.cpp
)
add_library(kestrel::core ALIAS kestrel_core)
target_include_directories(kestrel_core
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kestrel_core/include>
        $<INSTALL_INTERFACE:include>
)
target_compile_options(kestrel_core PRIVATE
    -Wall -Wextra -Wpedantic -Werror
)
target_link_libraries(kestrel_core
    PUBLIC
        Eigen3::Eigen
)

add_library(kestrel_eval
    kestrel_eval/src/version.cpp
)
add_library(kestrel::eval ALIAS kestrel_eval)
target_include_directories(kestrel_eval
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kestrel_eval/include>
        $<INSTALL_INTERFACE:include>
)
target_compile_options(kestrel_eval PRIVATE
    -Wall -Wextra -Wpedantic -Werror
)

if(KESTREL_BUILD_TESTING)
    enable_testing()
    find_package(Catch2 3 REQUIRED CONFIG)
    include(Catch)

    add_executable(kestrel_core_tests
        kestrel_core/test/keyframe_id_test.cpp
        kestrel_core/test/version_test.cpp
    )
    target_link_libraries(kestrel_core_tests
        PRIVATE
            kestrel::core
            Catch2::Catch2WithMain
    )
    target_compile_options(kestrel_core_tests PRIVATE
        -Wall -Wextra -Wpedantic -Werror
    )
    catch_discover_tests(kestrel_core_tests)

    add_executable(kestrel_eval_tests
        kestrel_eval/test/version_test.cpp
    )
    target_link_libraries(kestrel_eval_tests
        PRIVATE
            kestrel::eval
            Catch2::Catch2WithMain
    )
    target_compile_options(kestrel_eval_tests PRIVATE
        -Wall -Wextra -Wpedantic -Werror
    )
    catch_discover_tests(kestrel_eval_tests)
endif()
