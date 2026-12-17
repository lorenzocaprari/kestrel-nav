# 0003 — OS, ROS 2, Gazebo and toolchain baseline

Status: **accepted**. Replaces an earlier draft of this ADR (26.04 host, JetPack 6).

## Context

- Laptop: AMD Ryzen AI 7 350 with a Radeon 860M iGPU. **No NVIDIA GPU**, so no CUDA, no `nvidia-smi` and no TensorRT on the laptop.
- Target: Jetson Orin Nano Super on **JetPack 7.2.1 (L4T r39.2.1), which is Ubuntu 24.04** [cited, NVIDIA JetPack release notes, checked 1 Nov 2026]. This replaces the earlier JetPack 6 / Ubuntu 22.04 assumption.
- PX4 documents ROS 2 Jazzy on Ubuntu 24.04 as its supported ROS 2 platform, and its official SITL image ships Jazzy, Gazebo Harmonic and the Micro XRCE-DDS Agent [cited, docs.px4.io ROS 2 user guide; Docker Hub `px4io/px4-sitl-gazebo-ros2`].
- ROS 2 Lyrical Luth (22 May 2026, LTS to May 2031) targets Ubuntu 26.04 and pairs with Gazebo Jetty [cited, ROS Discourse release post; `gazebosim/ros_gz` README]. PX4 v1.17.0 is the latest stable; v1.18 is at rc1 [cited, PX4 releases, checked 1 Nov 2026]. Lyrical needs a custom PX4 build.

## Decision

- **Ubuntu 24.04 everywhere**: WSL2 (`Ubuntu-24.04`) on the laptop, the Docker images, CI, and the Orin. One OS means one compiler and library set from laptop to target.
- **ROS 2 Jazzy + Gazebo Harmonic + PX4 v1.17.0** in a Docker image (start from PX4's official image, add our toolchain). `px4_msgs` on branch `release/1.17`, Micro XRCE-DDS Agent 2.4.3.
- **The laptop runs CPU only**: ONNX Runtime's CPU execution provider. CUDA and TensorRT run on the Orin or on a rented cloud GPU (model export, benchmarks, training). WSL2 NVIDIA passthrough is **not** a requirement.
- Toolchain pins: GCC 14.2 (`g++-14`, noble main; set `CC`/`CXX` explicitly because the default is GCC 13) and Clang 18.1.3, both with C++23. The pins are recorded in the dev image and lockfiles.
- `kestrel_core` has no ROS, so it also builds on the host.
- Revisit Ubuntu 26.04 + Lyrical + Jetty once PX4 v1.18 is stable and JetPack moves to 26.04. Keep launch files free of distro-specific tricks to make that move cheap.

## Consequences

- No fighting PX4 on an unsupported pairing during simulation bring-up.
- Gazebo camera rendering on the Radeon 860M through WSLg (Mesa d3d12) is untested: check it when bringing up the dev image and the first simulation (`glxinfo` must show D3D12/AMD, not llvmpipe), and run headless (`gz sim -s`) when the GUI isn't needed. Simulation frame rates on the laptop are not performance data.
- WSL2 and Docker are not PREEMPT_RT: no latency claims from the laptop. Latency numbers come from the Orin.
- The ROS workspace uses the distro's OpenCV (4.6.0 on noble, linked by `cv_bridge`), so core code must compile against OpenCV 4.6+.
