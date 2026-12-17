# 0025 — Determinism, clocks and replay

Status: **accepted**. Builds on [ADR 0022](0022-time-synchronisation.md) (clocks), [ADR 0020](0020-hard-real-time-mcu.md) (MCU) and [ADR 0021](0021-guard-as-separate-process.md) (guard).

## Context

The same code must run live, in SITL and in replay, and a replayed log must give the same result every time. That is what makes accuracy gates in CI meaningful and what makes failures reproducible. ADR 0022 fixed which clock is master. This ADR fixes how the code reads time and what "deterministic" means for the estimator.

## Decision: clocks

1. **`kestrel_core` never reads a clock.** Every timestamp comes from the data: the sensor sample's stamp. That stamp comes from the master clock: the companion's disciplined monotonic clock now, the MCU timer once the MCU stage exists, disciplined by GNSS PPS (ADR 0022).
2. **`kestrel_ros` and `kestrel_guard` get time through an injected `Clock` interface:**
   - live: steady (monotonic) clock;
   - SITL: `/clock`, with `use_sim_time` on and PX4 + Gazebo running in lockstep, so the simulation cannot drift from its own time;
   - replay: the log's time.
3. **MCAP fields:** `header.stamp` = sensor (master) time, `publish_time` = arrival time, `log_time` = UTC (master time + UTC offset), so Foxglove shows world time while the core uses master time (ADR 0022 amendment).

## Decision: deterministic execution

- One **ordered estimator pipeline**: samples are processed in timestamp order, not arrival order.
- Parallel work (for example the stereo front end) **joins at fixed points**; no reduction whose result depends on thread timing.
- **Seeded** RANSAC and any other random choice; the seed is part of the config and is logged.
- No result depends on `unordered_map` or `unordered_set` iteration order.
- Same compiler, same flags everywhere; **no `-ffast-math`**.
- A **GTSAM build without TBB** is available for replay tests, because TBB makes results non-reproducible bit for bit. The TBB build stays the option for speed in flight.

## Decision: replay

- `kestrel_replay` reads **MCAP directly, without ROS**, and feeds the core in timestamp order, either as fast as possible or at real-time pace.
- **rosbag2 with MCAP storage is for recording and inspection only.** ROS executors are not deterministic, so they are not the ground-truth replay path.
- **CI golden test:** replay the same log twice and require a **bit-identical output hash**, then check ATE and RPE against the accuracy gates in CI. Bit-identity is checked on one platform and build; x86-64 and aarch64 are compared on accuracy, not on hashes [estimated: floating-point results can differ between ISAs].

## Decision: real time on the Orin

PREEMPT_RT is **soft to firm real time**: mainline since Linux 6.12 [verify against the JetPack kernel], low and usually bounded latency, but **not provable**. Latency is **measured with `cyclictest` under load on the board**, never claimed from the laptop.

- `SCHED_FIFO` for the IMU and front-end threads; `mlockall`; isolated cores.
- Preallocated memory and no allocation in the hot path.
- Lock-free single-producer, single-consumer rings between stages.
- A latency budget that the guard monitors (ADR 0021).

Hard deadlines stay on the MCU and in PX4 (ADR 0020, ADR 0026).

## Consequences

- Work items: the golden-hash test, the MCAP field conventions, the `Clock` interface with a determinism audit, and the `cyclictest` measurement on the board (later).
- The non-TBB build costs speed, so it is a test configuration, not the flight default.
- Time health checks in the guard use the same `Clock` interface, so they can be tested in replay.
