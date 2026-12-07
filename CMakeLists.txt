cmake_minimum_required(VERSION 3.28)
project(kestrel-nav VERSION 0.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(KESTREL_BUILD_TESTING "Build Catch2 tests" ON)

# Resolve every pinned Conan package at configure time. V0-3 only links what
# the smoke target needs; later milestones consume the rest from kestrel_core.
find_package(Eigen3 REQUIRED CONFIG)
find_package(Sophus REQUIRED CONFIG)
find_package(Ceres REQUIRED CONFIG)
find_package(GTSAM REQUIRED CONFIG)
find_package(OpenCV REQUIRED CONFIG)
# Optional until onnxruntime sources are fetchable on the build host.
find_package(onnxruntime CONFIG)
find_package(behaviortree_cpp REQUIRED CONFIG)
find_package(dbow3 REQUIRED CONFIG)
if(NOT onnxruntime_FOUND)
    message(STATUS "onnxruntime not found (deferred pin; see docs/build.md)")
endif()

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

if(KESTREL_BUILD_TESTING)
    enable_testing()
    find_package(Catch2 3 REQUIRED CONFIG)
    include(Catch)

    add_executable(kestrel_core_tests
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
endif()
