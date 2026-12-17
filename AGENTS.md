# AGENTS.md — Kestrel Nav

Instructions for coding agents working in this repository. The ADRs in `docs/adr/` explain every rule. When a rule here conflicts with an ADR, stop and ask.

## 1. What Kestrel Nav is

Kestrel Nav is the open GPS-denied navigation layer for a PX4 quadrotor: stereo + IMU visual-inertial odometry, place recognition (DBoW3 baseline, learned MegaLoc as a measured upgrade), geometric verification and pose-graph optimization. It outputs a pose to PX4 EKF2 only through a separate Rust safety-guard process. Scope is civilian only: no weapons, targeting or military use. It runs the same way in Gazebo SITL and on a Jetson Orin Nano. A downstream mission layer may consume Kestrel Nav through `kestrel_msgs`; never add mission, detection or operator logic here.

## 2. Layout

| Package | Language | Rules |
|---|---|---|
| `kestrel_core/` | C++23 | **No ROS or PX4 includes or targets** (CI-enforced). All algorithms live here. |
| `kestrel_ros/` | C++23 | Thin lifecycle composable nodes and the PX4 frame bridge. No algorithms. |
| `kestrel_msgs/` | ROS IDL | Interfaces used by downstream consumers. Changing a field needs an ADR once the interfaces are frozen. |
| `kestrel_guard/` | Rust | Separate guard **process** (ADR 0021): safety checks, own PX4 link, MCAP writer. Built with Cargo. No `cxx`, no FFI. |
| `kestrel_bringup/` | launch, YAML | Platform differences live only in `config/<platform>.yaml` and driver launch files. |
| `kestrel_eval/` | C++/Python | `kestrel_replay`, evo CLI wrapper (separate process), ATE/RPE, MCAP retime tool, dataset converters. |

## 3. Platform

- Development in the repo's Docker image: Ubuntu 24.04 everywhere (WSL2, CI, Orin), ROS 2 Jazzy, Gazebo Harmonic, PX4 v1.17.0 SITL (`x500_stereo` primary, `x500_depth` secondary, plus a rangefinder). The laptop has no NVIDIA GPU: CPU only (ONNX CPU provider); CUDA and TensorRT run on the Orin or a rented cloud GPU. Don't target Lyrical/Jetty until ADR 0003 changes.
- PX4 link per ADR 0004 (Zenoh end to end, or uXRCE-DDS with Fast DDS on board). Check which one the current launch files use before touching transport code.
- `px4_msgs` must match the PX4 firmware version exactly.
- Target hardware: Jetson Orin Nano Super, JetPack 7.2.1 (Ubuntu 24.04) + container (later Yocto), PX4 on a Pixhawk.
- Packaging: Docker for the environment, Conan 2 + lockfile for C++ dependencies, pixi or uv only for Python evaluation tooling.
- Time: one monotonic master timebase, never UTC, in the estimator; UTC is only the MCAP `log_time` (ADR 0022).
- Video: the estimator never consumes compressed video. Record raw or lossless images; H.265 is for viewing only.

## 4. Hard rules

1. **Only the guard talks to EKF2.** No code publishes `px4_msgs::msg::VehicleOdometry` except the guard output path. Corrected poses go map→odom→base_link, then over IPC to the `kestrel_guard` process, which forwards them (ADR 0010, ADR 0021).
2. **No heap allocation in hot paths.** Inside `process_imu()`, `process_frame()`, queue handoffs and the guard call: no `new`, `malloc`, `make_shared`, growing containers, `std::string` building, or exceptions. Preallocate at `configure`; use `std::pmr` arenas reset per frame, fixed-capacity ring buffers and `std::span` views. Document every buffer's capacity and owner next to its declaration. The test allocator must report zero after warm-up.
3. **Executors only move data.** ROS callbacks enqueue into SPSC queues and return. Compute runs on owned `std::jthread`s with `std::stop_token` (ADR 0005). IMU is never dropped; frames may be (oldest first).
4. **Explicit QoS** on every publisher and subscriber, matching `docs/interfaces.md`: SensorData for camera/IMU/rangefinder, reliable + transient local for keyframes, graph updates, loop closures and status.
5. **Errors:** `std::expected<T, KestrelError>` across module boundaries; hot paths are `noexcept`.
6. **Frames:** ENU/FLU in ROS, NED/FRD for PX4, converted only in `kestrel_ros/px4_bridge` with tests.
7. **Multi-drone conventions:** every topic under a namespace (`/d1/...`), every TF frame prefixed (`d1/base_link`), keyframe ids global (`{drone, seq}`), no singletons in `kestrel_core`.
8. **Licenses:** shipped code and weights must be MIT, BSD, Apache-2.0, BSL-1.0, MPL-2.0 or Zlib. Never copy code from GPL projects (OpenVINS, VINS-Fusion, ORB-SLAM3, evo). Never use original SuperPoint weights or Ultralytics code. evo may be run as a separate tool only.
9. **No nesso dependency for now.** DBoW3 is the baseline place recognizer; reuse of nesso's vector search for float descriptors is decided later (ADR 0008).
10. **Civilian use only.** No weapons, targeting or military features.

## 5. Pipeline (where things go)

- Frontend: corners + pyramidal KLT, bucketing, forward-backward check; stereo is the primary depth source, RGB-D secondary.
- Odometry in two steps: stereo VO first, then VIO with GTSAM `CombinedImuFactor` preintegration, fixed-lag smoother and static ground initialization (ADR 0006).
- Place recognition: DBoW3 on ORB at keyframes (CPU baseline); MegaLoc ONNX on keyframes only, PCA to 1024-d, FP16, EigenPlaces fallback, adopted only on a measured win (ADR 0007). ONNX Runtime providers TensorRT → CUDA → CPU through the single wrapper in `kestrel_core/inference`.
- Float-descriptor index (for MegaLoc): brute-force SIMD cosine, fixed capacity, temporal exclusion, top-k (ADR 0008).
- Verification: ALIKED + LightGlue ONNX, PnP + RANSAC (USAC), two-hit confirmation (ADR 0009).
- Global graph: iSAM2, loop factors with a Cauchy robust kernel, `GraphUpdate` + map→odom (ADR 0010).
- Guard (separate process, ADR 0021): staleness and sequence gaps, covariance, jump (pass/smooth/reject with `reset_counter`), velocity, geofence, time health (ADR 0011, ADR 0022).

## 6. Style and tooling

- C++23 (C++26 only behind feature-test macros). Allman braces, 4-space indent. `clang-format` and `clang-tidy` clean; `-Wall -Wextra -Wpedantic -Werror`.
- Build: CMake + Ninja + Conan 2 (lockfile committed) + colcon; Cargo for the guard; presets `debug`, `release`, `asan-ubsan`, `tsan`, `coverage`.
- Tests: Catch2 v3 for C++, `cargo test` + proptest for Rust. Dataset tests tagged `[dataset]`.
- Every feature PR includes a unit test and logs its latency or accuracy to MCAP.

## 7. Before you say a feature is done

Give the exact launch commands, the expected topic diagnostics and the Foxglove check, for example:

```sh
ros2 launch kestrel_bringup sim.launch.py world:=warehouse
ros2 lifecycle list /d1/kestrel/vio            # active
ros2 topic hz /d1/fmu/in/vehicle_visual_odometry   # >= 30 Hz
ros2 topic echo /d1/kestrel/status --once      # TRACKING
```

Plus: CI green on all presets, ATE/RPE from `kestrel_eval` on the evaluation datasets, and the allocation audit at zero.

## 8. Commits

Conventional commit subjects (`feat(core): ...`, `fix(guard): ...`).