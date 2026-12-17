# 0010 — How corrections reach PX4

Status: **proposed**
## Decision

- VIO odometry (`d1/odom` → `d1/base_link`) stays continuous and never jumps.
- The global graph publishes a `d1/map` → `d1/odom` correction after each optimization that moves keyframes (`GraphUpdate`).
- The pose sent to PX4 is `map → base_link`, passed through `kestrel_guard`:
  - small changes pass;
  - medium jumps are blended over a configured time;
  - large but trusted jumps (a verified loop closure) are accepted with `reset_counter` incremented, so EKF2 resets instead of fighting;
  - untrusted or out-of-bounds poses are rejected and status goes DEGRADED.
- Loop factors use a robust kernel (Cauchy by default, Huber as an option) so a wrong loop can't drag the graph far.
- No node except the guard's output publishes `VehicleOdometry` (also in AGENTS.md). The guard is a separate process ([ADR 0021](0021-guard-as-separate-process.md)): the estimator sends its candidate pose and health record over IPC, and the guard forwards the result to PX4.

## Consequences

- Controllers see smooth motion; PX4 still benefits from loop closure.
- Guard limits become flight-critical configuration: versioned per platform and logged.
