# Conventions

Rules every package follows so that several drones can run side by side, in one process for tests or on one network in the field.

## Namespaces

- Every drone runs under a namespace: `/d1/...`, `/d2/...`. Single-drone setups still use `/d1`.
- Namespaces match `^d[1-9][0-9]*$`. `kestrel_bringup/launch/sim.launch.py` validates this and applies it with `PushRosNamespace`.
- Launch arguments: `namespace` (default `d1`), `frame_prefix` (default empty, derived as `<namespace>/`), `use_sim_time` (default `true` for SITL). They are forwarded to nodes as the `use_sim_time` and `frame_prefix` parameters. `config/sim.yaml` carries the same values as `drone_namespace` / `frame_prefix`.
- `kestrel_core` has no global singletons; several instances must coexist in one process.

## TF frames

Frames are prefixed with the drone name: `d1/map`, `d1/odom`, `d1/base_link`, `d1/camera_optical`, `d1/imu`. A shared `world` frame appears only once maps are merged or anchored to GPS.

## Global ids

Keyframe and detection ids are global across drones: `{uint16 drone, uint48 seq}` packed in a `uint64`.

```
 63            48 47                                   0
+----------------+--------------------------------------+
|     drone      |                 seq                  |
+----------------+--------------------------------------+
packed = (drone << 48) | seq
```

- Printed as `d<drone>:kf<seq>`, e.g. `d1:kf412`.
- `kestrel_msgs/KeyframeId.msg` carries the packed `uint64`.
- C++ helper: `kestrel/keyframe_id.hpp`. `KeyframeId::pack(drone, seq)` returns an error rather than truncating when `seq >= 2^48`; `KeyframeId::from_packed` accepts any `uint64`. Drone `0` is a valid numeric value (the conventions simply never assign it). Ordering is by packed value (drone, then seq).

## Time

- One monotonic master timebase drives all estimator math. Never UTC and never `CLOCK_REALTIME` in the estimator.
- `kestrel_core` never reads a clock. Timestamps arrive together with the data.
- SITL uses sim time end to end (`use_sim_time:=true` for every node, Gazebo `/clock` as the source).
- UTC appears only in two places: the MCAP `log_time` (master time plus the UTC offset) and the `/time/offset` topic.
- `header.stamp` is the sensor time on the master timebase; `publish_time` is the arrival time.
