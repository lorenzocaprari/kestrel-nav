# 0002 — `kestrel_core` has no ROS dependency

Status: **accepted**: the core stays ROS-free, ROS 2 Jazzy is the integration layer.

## Context

Early designs put the algorithms inside ROS 2 nodes. That makes unit tests slow, ties real-time rules to the ROS executor, and blocks reuse in non-ROS stacks.

## Decision

- `kestrel_core`: plain C++23 library. API in the spirit of `process_imu(ImuSample)`, `process_frame(FrameView)`, `latest_pose() -> std::expected<PoseEstimate, KestrelError>`. Packaged with CMake config files and a Conan recipe.
- `kestrel_ros`: lifecycle composable nodes that convert messages and call `kestrel_core`. No algorithms.
- CI fails if any file under `kestrel_core/` includes `rclcpp`, `rcl`, `ros`, `sensor_msgs`, `px4_msgs`, or links a ROS target.

## Consequences

- EuRoC replay through `kestrel_core` runs in seconds in CI with no ROS, Gazebo or PX4.
- Zero-allocation rules apply to a small, auditable library.
- Two layers to maintain; the ROS layer stays thin by rule.
