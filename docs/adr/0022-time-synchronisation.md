# 0022 — Time synchronisation (MCU clock, companion clock, PX4 clock, world time)

Status: **accepted**. Includes the same-day amendment on the master clock and world time in MCAP.

Project: Kestrel Nav.

## Problem
Several clocks coexist: sensor/MCU hardware timers, the companion's (Orin) `CLOCK_MONOTONIC` and `CLOCK_REALTIME`,
PX4's boot-relative `hrt_absolute_time()` (microseconds), and world time (GNSS time / UTC). VIO is very sensitive to
camera-IMU time offset (milliseconds already hurt at speed), and wall-clock steps (NTP/GNSS corrections) break estimators.

## Decision
1. **One estimator timebase:** all estimator math uses a single monotonic, non-stepping timebase on the companion
   (`CLOCK_MONOTONIC`, or the PTP/PPS-disciplined clock slewed, never stepped). `CLOCK_REALTIME`/UTC is never used for
   estimation; it is only a label for logs and MCAP files.
2. **Timestamp at the source, in hardware:**
   - IMU: the MCU (or the IMU's own FIFO timestamps) stamps each sample with a free-running hardware timer at data-ready.
   - Camera: hardware trigger or exposure strobe; the MCU captures the edge with a timer input-capture (mid-exposure
     correction for exposure time). Ideally the MCU triggers both camera and IMU from the same timer.
   - Never use "time the driver read the data" as the sample time.
3. **Map MCU time to companion time with a two-way sync:** periodic NTP-style request/response (t1..t4) over the
   MCU link; estimate offset and drift (skew) with a robust linear fit or small Kalman filter; reject samples with
   high round-trip time; publish sync quality. Over Ethernet, prefer IEEE 1588 PTP with hardware timestamping
   where the NIC supports it (to verify on Orin).
4. **PX4 clock:** use the uXRCE-DDS bridge's built-in time synchronisation and fill `timestamp_sample` in PX4's
   timebase; do not invent an own PX4 offset estimator unless measurements show the built-in one is insufficient.
5. **World time (GNSS):** when GNSS is available, feed its PPS to the MCU input-capture and to the companion
   (chrony PPS refclock) to discipline clocks and tag logs with GNSS time/UTC. Indoors / GPS-denied, keep running on
   the free-running disciplined monotonic clock; world time is optional metadata, never a dependency.
   Internally log GNSS/TAI-style continuous time to avoid leap-second steps; convert to UTC only for display.
6. **Safety net in the estimator:** estimate the residual camera-IMU time offset online as a state (as OpenVINS and
   Kalibr do), seeded from calibration.
7. **Guard checks time health (ADR 0021):** non-monotonic stamps, sample gaps, sync offset/skew out of bounds,
   stale sync -> degrade or failsafe.
8. **Simulation:** in SITL use sim time (`use_sim_time`) end to end; the same code paths must accept sim time.

## Consequences
- Requires an MCU or trigger-capable sensor path for best results (fits the gated MCU stage); before that, use the sensor's
  own hardware timestamps (e.g. IMU FIFO, camera driver frame timestamps) and the online offset estimate.
- Accuracy targets (sync error, drift) are to be measured on hardware, not assumed.

## Amendment (6 Dec 2026): single master clock and world time in MCAP
- Once the real-time MCU exists (gated MCU stage), its hardware timer is the **single master clock**: it triggers camera and IMU,
  stamps all samples; companion and PX4 sync to it. Before that, the companion's disciplined `CLOCK_MONOTONIC` is master.
- GNSS PPS goes into the MCU timer input-capture and only *disciplines* (slews) the master; no GPS fix means free-run.
- World time is derived, never a second clock: the recorder writes MCAP `log_time = master_time + utc_offset`
  (GPS time corrected for the GPS-UTC leap-second difference) so Foxglove shows real date/time; header stamps keep master time
  (Foxglove can switch playback to header stamp). The offset is logged on `/time/offset` with source and quality so logs can be re-timed.
- Fallback without GNSS: chrony/NTP UTC on the companion; if none, offset flagged `unknown`.

See also: [ADR 0025](0025-determinism-clocks-and-replay.md) (injected `Clock`, replay, MCAP field conventions).
