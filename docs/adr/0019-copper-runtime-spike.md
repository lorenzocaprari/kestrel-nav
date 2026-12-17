# 0019 — Copper (copper-rs) as a gated runtime spike

Status: **accepted** as a gated spike: Copper stays a spike after v1.0, ROS 2 Jazzy is the integration layer, the core is ROS-free.

## Context

Copper is a Rust runtime for building, running, recording and deterministically replaying static robot task graphs, with a zero-alloc runtime and bit-for-bit deterministic replay [cited, copper-rs docs]. First stable release 3 July 2026 [cited, Codethink article]; Apache-2.0 [cited, FOSDEM 2026]. It offers a migration path from ROS via Zenoh, porting critical tasks one by one [cited, FOSDEM slides]. Its goals match Kestrel Nav's (determinism, zero allocation, replay), but Kestrel Nav's heavy libraries (GTSAM, OpenCV, ONNX Runtime) are C++.

## Decision (recommended)

- No change before v1.0: ROS 2 stays the integration layer. ADR 0002 (`kestrel_core` without ROS) keeps Copper possible at no cost.
- After v1.0, a time-boxed spike (gated): `kestrel_copper`, an alternative runtime next to `kestrel_ros`, with a copy of the guard checks as a native Copper task (for comparison; the real guard stays a separate process, ADR 0021) and `kestrel_core` called through `cxx` (the guard is a separate process per ADR 0021, so this FFI exists only inside the spike). Compare latency, determinism and replay against the ROS build on the CI datasets.
- If Copper wins clearly, move the guard and the hot path there over time; keep ROS 2 for PX4, simulation and the mission layer.

## Consequences

- One more runtime to maintain only if the spike justifies it.
- The FFI boundary in the spike must stay plain structs.
