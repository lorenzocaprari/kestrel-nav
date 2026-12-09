# Packages

V0-4 skeleton. Rules live in the private roadmap AGENTS file until V0-8 copies them here.

| Package | Build | Role |
|---|---|---|
| `kestrel_core` | CMake (Conan) | C++23 algorithms. No ROS/PX4 includes. Must stay buildable with `KESTREL_CORE_ONLY` (Eigen 3.4.0 and Catch2 3.16.1 only; see [build.md](build.md)). |
| `kestrel_eval` | CMake (Conan) | Replay and evo CLI wrapper (V0-9, [`eval.md`](eval.md)); dataset tools (V0-7, [`datasets.md`](datasets.md)). |
| `kestrel_msgs` | colcon / ament | Keyframe, graph, loop, status interfaces. |
| `kestrel_ros` | colcon / ament | Lifecycle wrappers and PX4 frame bridge. No algorithms. |
| `kestrel_bringup` | colcon / ament | Launch files and `config/<platform>.yaml`. |
| `kestrel_guard` | Cargo | Separate safety-guard **process**; only path to PX4 EKF2. |

Namespaces, frame prefixes, global ids, and time rules: [`conventions.md`](conventions.md).

Message field names follow the draft in the private `architecture/interfaces.md`; freeze before V3.
