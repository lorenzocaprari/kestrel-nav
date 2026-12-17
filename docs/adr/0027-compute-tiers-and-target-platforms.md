# 0027 — Compute tiers and target platforms

Status: **accepted**. Claims marked [verify] are from memory.

## Context

Where will the code run, which hardware is for development and which for flights, and what about QNX? The flight tier matters more than the biggest board.

## Decision: targets are ARM

| Target | Architecture | Used for |
|---|---|---|
| Jetson Orin (Nano Super, later NX) | 64-bit ARM Linux (`aarch64`, Cortex-A78AE [verify]); NEON; no SVE, no AVX-512 | companion computer: `kestrel_core`, `kestrel_guard`, detection |
| STM32 class MCU (later stage) | ARM Cortex-M, RTOS or bare metal | master clock, sensor sync, guard checks |
| Laptop | x86-64 | development, SITL, CI only |

- **`kestrel_core` builds and passes tests on x86-64 and aarch64 from day one.** CI cross-builds for aarch64 and runs the unit tests under `qemu-user`. QEMU checks correctness (alignment, NEON paths, `char` signedness), not speed.
- **SIMD** goes through Eigen or a portable layer such as Google Highway [verify fit]. No hand-written AVX-512 in the core. Hot loops are measured on the Orin, not the laptop.
- QEMU system mode (Yocto `qemuarm64` boot smoke test) and Renode (STM32) come later, next to their repos.

## Decision: compute tiers (same software)

| Tier | Board | Role |
|---|---|---|
| Development and proof | Jetson Orin Nano Super | If Kestrel runs well here, it runs on anything above it. |
| More compute | Jetson Orin NX 16 GB | Same JetPack and form factor [verify carrier compatibility]; headroom for VIO and mapping, thermal and RGB person detection with TensorRT, H.265 encoding and loop closure at once. |
| Heavy-lift airframes only | Jetson AGX Orin | Heavier and hungrier; flight time usually matters more than compute for search-and-rescue flights. |
| Not planned | Jetson Thor | Built for humanoids and robots; too power-hungry for most drones today [verify]. |

- **Compute buys optional features, never correctness.** The core keeps a compute budget per tier.
- **Learned SLAM (for example DPVO) is a measured experiment on the Orin NX**, not a core dependency.
- **Move to the Orin NX only after the stack works in simulation and on the Orin Nano**, and only once that is measured.

## Decision: QNX deferred

Not planned. Reasons: JetPack, CUDA, TensorRT and the camera drivers are Linux-only on the Orin; QNX needs a paid commercial license for a product [verify terms]; PX4 tooling, Yocto, Foxglove and Zenoh are Linux-first.

Hard deadlines go to the MCU (ADR 0020, 0026) and the Orin runs Linux with PREEMPT_RT (ADR 0025). **Keeping the door open:** `kestrel_core` is plain C++23 plus POSIX, and Linux-only calls (`SCHED_FIFO` setup, shared-memory ring, `mlockall`) live in a thin platform layer, so a QNX port stays realistic if certification asks for it.

## Consequences

- The platform layer is one more directory in `kestrel_core` to keep honest; the no-ROS check can be extended to flag Linux-only headers outside it.
