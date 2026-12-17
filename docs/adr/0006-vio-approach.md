# 0006 — VIO approach

Status: **proposed**.

## Context

VIO is the largest single technical risk. Most well-known open-source VIO systems (OpenVINS, VINS-Fusion, ORB-SLAM3) are GPL-3 and can't be copied into an Apache-2.0 Kestrel Nav. Basalt and Kimera-VIO are permissively licensed [verify both].

## Options

- **Own VIO on GTSAM.** Frontend (corners + pyramidal KLT, grid bucketing, forward-backward check, stereo depth first, RGB-D as a secondary source), `CombinedImuFactor` preintegration, fixed-lag smoother, static ground initialization. Split in two steps: stereo VO on EuRoC first, then VIO with the IMU.
- **Fast path:** wrap Basalt behind the same odometry interface first, build loop closure on top, then write the own VIO later.

## Decision (recommended)

Own VIO, built in two steps: stereo VO first (a shippable demo with no IMU risk), then IMU preintegration and the fixed-lag smoother. Stereo + IMU is the primary sensor setup (EuRoC-like, works outdoors); RGB-D is secondary. Basalt as the measured baseline on EuRoC. Choose the fast path instead if an earlier drift-correction demo matters more.

## Consequences

- Either way, VIO sits behind an `OdometrySource` interface so the choice can change and a LiDAR odometry source can plug in.
- Static initialization on the ground simplifies the VIO step; dynamic initialization follows.

## Addendum (7 Dec 2026): where this sits against the state of the art

- Classical geometric VIO (OpenVINS, VINS-Fusion, Basalt, ORB-SLAM3) is what flies on embedded hardware today. Learned end-to-end SLAM (DROID-SLAM, DPVO, MASt3R-SLAM) leads accuracy benchmarks but needs large GPUs and is hard to put guarantees on. The direction for embedded systems is hybrid: learned pieces inside a geometric estimator. Kestrel is in that family (GTSAM back end, MegaLoc for loop closure, ADR 0007).
- **Benchmark against OpenVINS as well as Basalt**, with the same evo setup, so accuracy claims are measured, not asserted.
- **Optional learned front end:** XFeat behind the ORB/FAST interface, compared on EuRoC (later phase), adopted only on a measured win.
- Kestrel's aim is not beating learned SLAM on accuracy: it is a VIO stack that integrates cleanly with PX4, runs on cheap hardware, replays deterministically (ADR 0025) and knows when it is failing (ADR 0021).

## Addendum (8 Dec 2026): cuVSLAM

NVIDIA cuVSLAM may be used as a **benchmark baseline** next to OpenVINS and Basalt, with the same evo setup. It is not a core dependency: the core library is believed closed source [verify], and the Kestrel core must stay auditable and deterministic (ADR 0025).
