# 0020 — Hard real-time on an MCU: sensor sync and the guard

Status: **proposed**
## Context

The companion runs Linux with PREEMPT_RT: firm real-time, with measured but not proven worst-case latency. The open question is hard real-time, including with Yocto. Yocto only assembles the image; the real-time level comes from what is in it. On a Jetson Orin, dual-kernel (Xenomai/EVL) and hypervisor partitioning (Jailhouse, Xen) are impractical because of the vendor kernel and GPU drivers [estimated]. The Orin SoC also has Cortex-R5 cores (NVIDIA "SPE", FreeRTOS) [verify how open they are for the JetPack in use].

## Decision (recommended)

- **No hard real-time on Linux.** Keep PREEMPT_RT for Kestrel Nav's hot path, with bounded algorithms (fixed feature counts, fixed RANSAC and optimizer iteration caps, static memory).
- **PX4 on NuttX stays the hard real-time flight controller.**
- **After hardware bring-up, if measurements justify it:** an external MCU board (STM32 or RP2350 class, Zephyr or bare metal):
  1. **Sensor sync:** hardware camera trigger, IMU sampling, one master clock for both timestamps (ADR 0022).
  2. **Safety island:** `kestrel_guard` compiled `no_std` (Embassy or RTIC) runs on the MCU with a fixed deadline and is the only path to PX4 (UART or CAN). The same checks keep running in the `kestrel_guard` process on the companion (ADR 0021) and in tests.
- External MCU rather than the Orin's R5: portable across companion boards and better documented. Revisit the R5 only if size or weight forces it.
- **The Yocto image** builds the MCU firmware too (e.g. meta-zephyr or a firmware recipe) and ships it with the Linux image; RAUC updates both together.
- **The mission layer (detection, exploration, VLM, operator) stays best effort.**

## Consequences

- Hard deadlines live only where hardware can guarantee them; Linux crashes can't send a bad pose to PX4.
- ADR 0011 must keep the guard `no_std`-compatible: no heap, no std I/O in the checks.
- Adds a small PCB or dev-board integration and a second firmware to maintain.

See also: [ADR 0025](0025-determinism-clocks-and-replay.md) (real-time measurement, replay) and [ADR 0026](0026-certifiability-and-supply-chain.md) (what the MCU is for, RTOS choice, certification).
