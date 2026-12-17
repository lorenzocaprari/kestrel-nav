# 0001 — Two layers: Kestrel Nav (navigation) and a downstream mission layer

Status: **accepted** for the names and the split. Licensing is ADR 0014.

## Context

An early design described one SLAM system. The scope later grew to include mission functions on top of navigation. Mixing navigation and mission AI in one codebase would let slow, non-deterministic AI code reach the estimator, and would make it impossible to open-source the navigation part on its own.

## Decision

- **Kestrel Nav** (repo `kestrel-nav`, C++ namespace `kestrel::`): estimation, loop closure, the guard, telemetry. Everything the autopilot depends on. The open layer.
- **Downstream mission layer**: a separate layer with everything about the mission: detection, exploration, operator, VLM, multi-drone coordination. It is not part of this repository.
- The mission layer talks to Kestrel Nav only through `kestrel_msgs` and the running `kestrel_ros` nodes.
- Both use the family name Kestrel. A kestrel hovers motionless over one spot while it hunts, which is the headline demo: GPS-denied position hold.

## Consequences

- Kestrel Nav is testable and useful without the mission layer (EuRoC, SIL CI).
- The mission layer could run on another estimator later.
- The SIL test mission in Kestrel Nav stays minimal; real missions live in the mission layer.
