# Kestrel Nav

GPS-denied navigation for PX4 quadrotors: stereo + IMU visual-inertial odometry, place recognition, pose-graph loop closure, and a separate Rust safety guard on the path to the autopilot.

**Civilian use only. No weapons, targeting or military use.**

This repository is the Kestrel Nav monorepo (kestrel_core, kestrel_ros, kestrel_msgs, kestrel_guard, kestrel_bringup, kestrel_eval).

## Status

V0 foundations. Development targets Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic + PX4 v1.17.0 in Docker (CPU only on the laptop). The image is [`docker/dev.Dockerfile`](docker/dev.Dockerfile); build and run notes are in [`docker/README.md`](docker/README.md). Package layout, build, and CI: [`docs/build.md`](docs/build.md). SBOMs and the CVE gate: [`docs/supply-chain.md`](docs/supply-chain.md).

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).
