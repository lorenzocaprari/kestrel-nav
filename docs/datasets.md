# Datasets

Local download and conversion for EuRoC MAV and TUM-VI. The tools live in `kestrel_eval/datasets/` and need no ROS install. They write one MCAP per sequence so later replay (V1-8) and evaluation (V0-9) share an input format.

The files themselves are not in git. We do not redistribute them.

## Setup

One locked environment for the dataset tools and evaluation (`docs/eval.md`). Install [uv](https://docs.astral.sh/uv/), then from the repo root:

```sh
uv sync --locked --project kestrel_eval
```

Downloads and extracts go to `$KESTREL_DATA_DIR` (default `~/kestrel-data`):

```text
$KESTREL_DATA_DIR/archives/<filename>    # one zip or tar per room / sequence archive
$KESTREL_DATA_DIR/sequences/<sequence>/  # extracted ASL tree (mav0/...) and <sequence>.mcap
```

## Commands

From the repo root:

```sh
uv run --project kestrel_eval python kestrel_eval/datasets/download.py dataset-room1_512_16
uv run --project kestrel_eval python kestrel_eval/datasets/to_mcap.py dataset-room1_512_16
uv run --project kestrel_eval python kestrel_eval/datasets/download.py MH_01_easy --from-archive /path/to/machine_hall.zip
uv run --project kestrel_eval python kestrel_eval/datasets/download.py V1_01_easy --from-dir /path/to/V1_01_easy
```

`download.py <sequence>` is idempotent. A partial file `*.partial` is resumed with HTTP Range. The archive is hashed once and reused for every sequence that names it, so a second sequence in the same room does not download the zip again.

`--from-archive` skips the download and still checks SHA-256 when the manifest has one. `--from-dir` symlinks an already extracted ASL folder (the directory that contains `mav0/`, or `mav0` itself).

`to_mcap.py` reads that folder and writes `<sequence>.mcap`. `--from-dir` and `--output` override the cache paths.

## Manifest

`kestrel_eval/datasets/manifest.yaml` splits archives from sequences.

| Archive | Sequences | File | Size (bytes) |
|---|---|---|---|
| `machine_hall` | `MH_01_easy` (and the other MH sequences, not listed yet) | `machine_hall.zip` | 12683729426 |
| `vicon_room1` | `V1_01_easy` | `vicon_room1.zip` | 6042263426 |
| `tumvi_room1_512_16` | `dataset-room1_512_16` | `dataset-room1_512_16.tar` | 1707110400 |

EuRoC no longer publishes per-sequence zips. The official files are the ETH Research Collection room archives ([landing page](https://projects.asl.ethz.ch/datasets/euroc-mav/), [record](https://www.research-collection.ethz.ch/entities/researchdata/bcaf173e-5dac-484b-bc37-faf97a594f1f)). A sequence's `member` is the path component inside that archive (`MH_01_easy`, `V1_01_easy`). Those paths are not confirmed until the first real extract; if the name differs, `download.py` errors and lists the top-level entries. A per-sequence tar whose only top-level entry is `mav0` (the TUM-VI euroc export) is extracted whole.

Checksums are SHA-256 of the archive, not of a sequence folder. `sha256: null` means we have not hashed that file. The tool prints `unverified archive checksum` and does not invent a value. `md5_published` is the publisher's checksum (ETH bitstream metadata, or the TUM-VI `.tar.md5` sidecar). It is not what we verify.

`dataset-room1_512_16.tar` SHA-256 `20354392eab5cc82c9770ed29cf0130c5acce0db54a257571499008fb34c398f` was computed from the file downloaded for this change (1 707 110 400 bytes). **EuRoC `sha256` is still null.** Fill it on the first real download of each room zip. Do not copy a hash from anywhere else.

## Topics

Drone namespace `d1`. Stamps are the dataset's integer nanoseconds: `header.stamp` and the MCAP `log_time` / `publish_time` are that same value. There is no wall clock and no re-timing. For these files, `publish_time` equals `log_time` because a dataset has no separate arrival time (live recording is V1-11).

| Topic | Type | `frame_id` | Source |
|---|---|---|---|
| `/d1/camera/left/image_raw` | `sensor_msgs/msg/Image` | `d1/cam0` | `mav0/cam0` |
| `/d1/camera/right/image_raw` | `sensor_msgs/msg/Image` | `d1/cam1` | `mav0/cam1` |
| `/d1/imu/data` | `sensor_msgs/msg/Imu` | `d1/imu` | `mav0/imu0` |
| `/d1/ground_truth` | `geometry_msgs/msg/PoseStamped` | `map` | `state_groundtruth_estimate0`, or else `mocap0` |

Images are `mono8` or `mono16` as in the PNG. 16-bit PNG samples are big-endian; `mono16` is written little-endian with `is_bigendian` 0 so the sample values do not change. IMU orientation is left zero and `orientation_covariance[0] == -1` (no orientation estimate). Angular velocity and linear acceleration are the CSV values; their covariances are all zeros (measurement present, covariance unknown), per the `sensor_msgs/Imu` convention. Pose quaternions are converted from the ASL order `w, x, y, z` to ROS `x, y, z, w`.

Messages are written in `log_time` order. Encoding is ROS 2 CDR (`ros2msg` schemas embedded), so Foxglove and `ros2 bag` can open the file without this dataset.

EuRoC calibration is each `mav0/*/sensor.yaml`, stored unchanged as an MCAP attachment (`calibration/<folder>/sensor.yaml`, `application/yaml`): intrinsics, distortion, and `T_BS`. The TUM-VI euroc sequence tarball has no `sensor.yaml`; the same archive's `dso/camchain.yaml` (intrinsics, equidistant distortion, `T_cam_imu`) and `dso/imu_config.yaml` are attached instead, also unchanged. A `kestrel_calibration` metadata record lists the attachment names. Nothing in those files is rewritten. Directory symlinks that stay inside the extract (TUM-VI `dso/cam*/images` → `mav0`) are kept. After the tree is written, every symlink is resolved again; one that points outside the extract is an error and the directory is not published.

## Timing

EuRoC and TUM-VI do not stamp ground truth the same way. Both CSVs are copied as integer nanoseconds. We do not add an offset on top of what the authors already wrote.

**EuRoC.** Cameras and IMU are shutter-aligned on the sensor unit. Machine Hall ground truth is a Leica MS50 laser-tracker position (3D), published in `state_groundtruth_estimate0` together with an orientation. Vicon Room ground truth is a 6D Vicon pose in the same folder. The [dataset page](https://projects.asl.ethz.ch/datasets/euroc-mav/) says sync between the sensor data and the motion ground truth is limited: they were recorded separately, and Vicon has no device timestamps. The CSV times are the authors' aligned stamps, not a clock we re-derived.

**TUM-VI room sequences.** `dataset-room1_512_16` is the 512×512, 16-bit euroc export. Ground truth is motion capture and, in that export, lives in `mav0/mocap0` rather than `state_groundtruth_estimate0`. Those timestamps are already on the sequence clock in the CSV (the same nanosecond timeline as the images and IMU). The mocap system is a different clock that the authors aligned before publishing; we do not align it again.

## Licenses

We do not redistribute either dataset. The cache stays outside git (`kestrel-data/` is ignored; do not commit images, archives, or MCAP files).

- **EuRoC MAV.** ETH Research Collection rights statement: In Copyright - Non-Commercial Use Permitted. Non-commercial use does not need extra permission; other uses do.
- **TUM-VI.** The [Visual-Inertial Dataset page](https://vision.in.tum.de/data/datasets/visual-inertial-dataset) releases the data under Creative Commons Attribution 4.0 (CC BY 4.0).

## Tests

```sh
uv sync --locked --project kestrel_eval
uv run --project kestrel_eval pytest -q kestrel_eval/datasets/tests kestrel_eval/eval/tests
```

The tests build a tiny ASL fixture and a synthetic room zip. They do not download EuRoC or TUM-VI. CI runs the same pytest job and does not cache a real subset (that is V1-9).
