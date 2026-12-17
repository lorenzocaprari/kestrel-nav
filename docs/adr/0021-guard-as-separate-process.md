# 0021 — Rust safety guard runs as a separate process

Status: **accepted**. Supersedes ADR 0011 as first written (in-process guard via `cxx` + Corrosion); ADR 0011 now points here.

Project: Kestrel Nav.

## Context
The estimator (C++23: front end, VIO, loop closure, GTSAM) is the complex, fast-changing part. The guard's job is
failure detection: decide whether the estimate can be trusted and trigger a PX4 failsafe if not. A monitor that shares
an address space with the thing it monitors fails together with it (crash, memory corruption, deadlock, priority starvation).

## Decision
- `kestrel_guard` is an independent Rust process (stable Rust, `#![forbid(unsafe_code)]` outside a small IPC module).
- No FFI between estimator and guard. The interface is a small, versioned, fixed-size message over IPC:
  shared-memory SPSC ring (seqlock or lock-free) on target; Zenoh or a ROS 2 topic acceptable in SITL.
- Estimator publishes a health record per update: monotonic timestamp, sequence number, pose + covariance,
  tracked feature count, inlier ratio, optimizer iterations / residual, processing latency, clock-sync status.
- The guard is the only publisher of `VehicleOdometry` ([ADR 0010](0010-corrections-and-px4-output.md)): the estimator hands its candidate pose over the IPC channel; the guard passes, smooths or rejects it and forwards it to PX4.
- Guard checks: heartbeat/sequence gaps (deadline miss), covariance growth and NaN/Inf, feature starvation,
  latency budget, jumps in pose beyond kinematic limits, time-sync health (ADR 0022).
- Guard owns its own PX4 link for failsafe actions (stop sending `VehicleVisualOdometry` validity / request hold
  or land via the configured PX4 failsafe), so an estimator crash cannot block it.
- Separate systemd units (later Yocto), guard at higher priority, own watchdog; estimator restart does not restart the guard.

## Consequences
- Plus: real fault isolation, single build system per component (CMake for C++, Cargo for Rust), clean message
  contract that is easy to fuzz and property-test (proptest), and a clear safety-monitor story (doer/checker pattern).
- Minus: one IPC copy per update (small, fixed-size; latency to be measured, not assumed), schema versioning to maintain.
- Later the same guard logic can move to the MCU (`no_std`, Embassy/RTIC) as an even more independent checker (gated on the MCU stage).

## Rejected
- `cxx` + Corrosion in-process guard: shared fate with the estimator, mixed build, FFI in the hot path.
- Guard in C++: loses the independent-implementation argument.
