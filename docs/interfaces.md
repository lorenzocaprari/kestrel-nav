# Interfaces

Field names are proposals until the interfaces are frozen.

## Ids, namespaces, frames ([ADR 0016](adr/0016-multi-drone-conventions.md))

- Every drone runs under a namespace: `/d1/...`, `/d2/...`. Single-drone setups still use `/d1`.
- TF frames are prefixed: `d1/map`, `d1/odom`, `d1/base_link`, `d1/camera_optical`, `d1/imu`. A shared `world` frame exists once maps are merged or GPS anchors them.
- Keyframe and detection ids are global: `{uint16 drone, uint48 seq}` packed in a `uint64`, printed as `d1:kf412`.
- Time: the estimator uses one monotonic master timebase and never UTC; companions run chrony against one source (PTP on the real drone if the hardware allows it); UTC appears only as the MCAP `log_time` and on `/time/offset` ([ADR 0022](adr/0022-time-synchronisation.md)). MCAP field conventions ([ADR 0025](adr/0025-determinism-clocks-and-replay.md)): `header.stamp` = sensor (master) time, `publish_time` = arrival time, `log_time` = UTC. `kestrel_core` never reads a clock; `kestrel_ros` and the guard get time through an injected `Clock`.

## kestrel_msgs (proposed)

```text
# KeyframeId.msg
uint64 value            # (drone << 48) | seq

# Keyframe.msg
std_msgs/Header header            # stamp = image time, frame_id = d1/map
KeyframeId id
geometry_msgs/PoseWithCovariance pose      # body pose in d1/map after the latest graph update
sensor_msgs/Image image           # on board: intra-process; off board: use the compressed topic (viewing only, never an estimator input)
sensor_msgs/Image depth           # optional, empty if no depth sensor
float32[] descriptor              # PCA-reduced global descriptor; empty on topics that don't need it

# GraphUpdate.msg
std_msgs/Header header
uint64 revision                   # increases on every optimization that moved keyframes
KeyframeId[] ids                  # keyframes whose pose changed
geometry_msgs/Pose[] poses        # same order as ids, in d1/map
geometry_msgs/TransformStamped map_to_odom

# LoopClosure.msg
std_msgs/Header header
KeyframeId from_id
KeyframeId to
geometry_msgs/Pose relative       # to in from_id (from is a Python keyword; avoid it in .msg)
uint32 inliers
float32 retrieval_score
bool accepted                     # false = rejected by verification or the robust kernel

# KestrelStatus.msg
std_msgs/Header header
uint8 INITIALIZING=0
uint8 TRACKING=1
uint8 DEGRADED=2                  # tracking but covariance above the guard's soft limit
uint8 LOST=3
uint8 RELOCALIZED=4
uint8 state
uint32 tracked_features
uint64 last_loop_revision
uint8 guard_decision              # PASS=0 SMOOTH=1 REJECT=2
string reason
```

## Topics and QoS

| Topic (under `/d1`) | Type | QoS | Rate |
|---|---|---|---|
| `camera/left/image_raw`, `camera/right/image_raw` (primary, stereo) | `sensor_msgs/Image` | SensorData (best effort, volatile, depth 5) | 30 Hz |
| `camera/depth` (secondary, RGB-D) | `sensor_msgs/Image` | SensorData | 30 Hz |
| `imu/data` | `sensor_msgs/Imu` | SensorData, depth 50 | 200–400 Hz |
| `rangefinder` | `sensor_msgs/Range` | SensorData | 20–50 Hz |
| `kestrel/odom` | `nav_msgs/Odometry` | reliable, volatile, depth 10 | camera rate |
| `kestrel/keyframes` | `kestrel_msgs/Keyframe` | reliable, transient local, depth 20 | ~1–2 Hz |
| `kestrel/keyframes/compressed` | same, compressed image | reliable, volatile | ~1–2 Hz, off board |
| `kestrel/graph_updated` | `kestrel_msgs/GraphUpdate` | reliable, transient local, depth 1 | on change |
| `kestrel/loop_closures` | `kestrel_msgs/LoopClosure` | reliable, transient local, depth 50 | on event |
| `kestrel/status` | `kestrel_msgs/KestrelStatus` | reliable, transient local, depth 1 | 5 Hz + on change |
| `fmu/in/vehicle_visual_odometry` | `px4_msgs/VehicleOdometry` | match PX4's documented QoS for `/fmu/in` | ≥ 30 Hz |
| `fmu/out/vehicle_odometry`, `fmu/out/vehicle_status` | `px4_msgs/...` | best effort (PX4 publishes best effort) | PX4 rates |

## Estimator to guard (ADR 0021)

The estimator hands the guard a small, versioned, fixed-size health record per update over IPC (shared-memory ring on target; Zenoh or a ROS 2 topic acceptable in SITL): monotonic timestamp, sequence number, candidate pose + covariance, tracked feature count, inlier ratio, optimizer iterations or residual, processing latency, clock-sync status. The guard, not the estimator, publishes `VehicleOdometry` to PX4.

## PX4 boundary

- `VehicleOdometry` uses NED for position and FRD for the body. ROS uses ENU and FLU. Convert in exactly one place (`kestrel_ros/px4_bridge`), with unit tests for every axis and a round-trip test.
- Fill `pose_frame`, `velocity_frame`, `position_variance`, `orientation_variance`, `velocity_variance` and `reset_counter` (increment it when the guard accepts a large correction, so EKF2 resets cleanly instead of fighting it).
- Timestamps: PX4 expects its own timebase. Check how the chosen link (ADR 0004) synchronizes time, and log the offset in MCAP.
- `px4_msgs` must match the PX4 firmware's message definitions exactly (PX4 has versioned messages since v1.16) [cited, docs.px4.io ROS 2 user guide]. Pin both together.
