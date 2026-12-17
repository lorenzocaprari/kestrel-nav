# 0004 — PX4 to ROS 2 link: Zenoh end to end, or uXRCE-DDS

Status: **proposed**.

## Context

- Early designs wanted `rmw_zenoh` and also the Micro XRCE-DDS agent. The agent publishes PX4 topics into DDS; nodes using `rmw_zenoh` don't see DDS traffic, so the two don't combine directly. A user on the PX4 forum reports PX4 topics not flowing through `zenoh-bridge-ros2dds` (type hash and QoS issues) [cited, discuss.px4.io].
- PX4 supports two middleware options to ROS 2: uXRCE-DDS and Zenoh [cited, docs.px4.io]. PX4's Zenoh client (zenoh-pico) talks to `rmw_zenohd` directly, and the SITL builds include both clients; setting `ZENOH_ENABLE=1` enables Zenoh and stops the uXRCE-DDS client in simulation [cited, docs.px4.io Zenoh page]. The Zenoh client is marked **experimental** [cited, same page].

## Options

- **A. Zenoh end to end.** PX4 Zenoh client → `rmw_zenohd` → all nodes on `rmw_zenoh`. One middleware on board and to the ground. Risk: experimental, and flash limits on real flight controllers may require dropping uXRCE-DDS from the firmware.
- **B. uXRCE-DDS on board.** Agent + Fast DDS for every on-board node; Zenoh only off board through a bridge, with the bridge issues above to solve. Stable, PX4's default.

## Decision (recommended)

Try **A** in simulation first. Measure topic rates, latency and time sync for `VehicleOdometry` and `VehicleStatus`. If anything blocks it, use **B** and keep Zenoh off board only. Write the result here and mark the ADR accepted.

## Consequences

- The trial has a fixed time box; a failing A falls back to B without delaying simulation bring-up.
