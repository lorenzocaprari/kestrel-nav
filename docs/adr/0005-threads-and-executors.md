# 0005 — Threads, executors and language baseline

Status: **proposed**
## Context

The specs disagree (EventsExecutor vs `component_container_mt`; `unique_ptr` vs shared pointers; C++20/23 vs C++26). Executor behaviour also differs between ROS distros, and we will change distro (ADR 0003).

## Decision

- **ROS executors only move data.** Callbacks convert or forward a message into a lock-free single-producer/single-consumer queue and return. All compute runs on threads Kestrel Nav owns (`std::jthread` + `std::stop_token`): frontend, smoother, place recognition, global graph, guard/output.
- Separate callback groups for sensors and for everything else. Executor type is then a minor choice: use the events-based executor if it is stable in the chosen distro, otherwise the standard multi-threaded one; record which.
- **Intra-process with `std::unique_ptr`** publishing for images (the zero-copy path).
- Thread priorities and CPU affinity are configuration (`SCHED_FIFO`, isolated cores on the real drone), not code.
- **C++23 baseline.** C++26 features only behind feature-test macros with a C++23 fallback. GCC or Clang version pinned in the container.
- Style: Allman braces, 4-space indent, `clang-format` and `clang-tidy` enforced (from the first AGENTS.md).

## Consequences

- Real-time behaviour no longer depends on executor internals.
- Queues need fixed capacities and a documented drop policy (oldest frame dropped, IMU never dropped).
- ThreadSanitizer covers the queues in CI.
