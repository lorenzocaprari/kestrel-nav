"""Convert an extracted ASL sequence to one ROS 2 (CDR) MCAP file.

Timestamps are the dataset's integer nanoseconds, used as both
``header.stamp`` and the MCAP ``log_time`` / ``publish_time``. Nothing is
re-timed against the wall clock.
"""

from __future__ import annotations

import heapq
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

if __name__ == "__main__" and __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcap_ros2.writer import Writer

from datasets.asl_io import (
    AslSequence,
    ImageSample,
    ImuSample,
    PoseSample,
    decode_image,
    load_sequence,
)
from datasets.errors import DatasetError
from datasets.paths import resolve_data_dir, sequence_dir

DRONE = "d1"
TOPIC_LEFT = f"/{DRONE}/camera/left/image_raw"
TOPIC_RIGHT = f"/{DRONE}/camera/right/image_raw"
TOPIC_IMU = f"/{DRONE}/imu/data"
TOPIC_GT = f"/{DRONE}/ground_truth"
FRAME_LEFT = f"{DRONE}/cam0"
FRAME_RIGHT = f"{DRONE}/cam1"
FRAME_IMU = f"{DRONE}/imu"
FRAME_GT = "map"

# sensor_msgs/Imu: element 0 == -1 means that estimate is absent.
# All zeros means the measurement is present and its covariance is unknown.
_ABSENT_COVARIANCE = (-1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
_UNKNOWN_COVARIANCE = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

_IMAGE_SCHEMA = """\
std_msgs/Header header
uint32 height
uint32 width
string encoding
uint8 is_bigendian
uint32 step
uint8[] data
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
"""

_IMU_SCHEMA = """\
std_msgs/Header header
geometry_msgs/Quaternion orientation
float64[9] orientation_covariance
geometry_msgs/Vector3 angular_velocity
float64[9] angular_velocity_covariance
geometry_msgs/Vector3 linear_acceleration
float64[9] linear_acceleration_covariance
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
================================================================================
MSG: geometry_msgs/Quaternion
float64 x
float64 y
float64 z
float64 w
================================================================================
MSG: geometry_msgs/Vector3
float64 x
float64 y
float64 z
"""

_POSE_SCHEMA = """\
std_msgs/Header header
geometry_msgs/Pose pose
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
================================================================================
MSG: geometry_msgs/Pose
geometry_msgs/Point position
geometry_msgs/Quaternion orientation
================================================================================
MSG: geometry_msgs/Point
float64 x
float64 y
float64 z
================================================================================
MSG: geometry_msgs/Quaternion
float64 x
float64 y
float64 z
float64 w
"""


@dataclass(order=True)
class _Event:
    timestamp_ns: int
    tie: int
    topic: str = field(compare=False)
    message: dict[str, object] = field(compare=False)


def convert_sequence(
    sequence: str,
    *,
    data_dir: Path | None = None,
    source: Path | None = None,
    output: Path | None = None,
) -> Path:
    root = resolve_data_dir(data_dir)
    src = Path(source) if source is not None else sequence_dir(root, sequence)
    dest = Path(output) if output is not None else sequence_dir(root, sequence) / f"{sequence}.mcap"
    if not src.exists():
        raise DatasetError(f"no extracted sequence at {src}; run download.py {sequence}")
    return convert_asl(src, dest)


def convert_asl(source: Path, output: Path) -> Path:
    sequence = load_sequence(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + ".partial")
    try:
        _write(sequence, partial)
        partial.replace(output)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return output


def _write(sequence: AslSequence, path: Path) -> int:
    counts = {TOPIC_LEFT: 0, TOPIC_RIGHT: 0, TOPIC_IMU: 0, TOPIC_GT: 0}
    with path.open("wb") as handle, Writer(handle) as writer:
        image_schema = writer.register_msgdef("sensor_msgs/msg/Image", _IMAGE_SCHEMA)
        imu_schema = writer.register_msgdef("sensor_msgs/msg/Imu", _IMU_SCHEMA)
        pose_schema = writer.register_msgdef("geometry_msgs/msg/PoseStamped", _POSE_SCHEMA)
        schemas = {
            TOPIC_LEFT: image_schema,
            TOPIC_RIGHT: image_schema,
            TOPIC_IMU: imu_schema,
            TOPIC_GT: pose_schema,
        }
        for event in _events(sequence):
            schema = schemas[event.topic]
            writer.write_message(
                topic=event.topic,
                schema=schema,
                message=event.message,
                log_time=event.timestamp_ns,
                publish_time=event.timestamp_ns,
                sequence=counts[event.topic],
            )
            counts[event.topic] += 1
        for name, payload in sequence.calibration.items():
            writer.add_attachment(0, 0, name, "application/yaml", payload)
        writer.add_metadata(
            "kestrel_calibration",
            {name: "attachment" for name in sequence.calibration},
        )
    return sum(counts.values())


def _events(sequence: AslSequence) -> Iterator[_Event]:
    streams = (
        _image_events(sequence.images_left, TOPIC_LEFT, FRAME_LEFT, tie=0),
        _image_events(sequence.images_right, TOPIC_RIGHT, FRAME_RIGHT, tie=1),
        _imu_events(sequence.imu),
        _pose_events(sequence.ground_truth),
    )
    return heapq.merge(*streams)


def _image_events(
    samples: list[ImageSample], topic: str, frame_id: str, tie: int
) -> Iterator[_Event]:
    for sample in sorted(samples, key=lambda item: item.timestamp_ns):
        image = decode_image(sample)
        if len(image.data) != image.step * image.height:
            raise DatasetError(f"{sample.path}: decoded size does not match step*height")
        yield _Event(
            timestamp_ns=image.timestamp_ns,
            tie=tie,
            topic=topic,
            message={
                "header": _header(image.timestamp_ns, frame_id),
                "height": image.height,
                "width": image.width,
                "encoding": image.encoding,
                "is_bigendian": image.is_bigendian,
                "step": image.step,
                "data": image.data,
            },
        )


def _imu_events(samples: list[ImuSample]) -> Iterator[_Event]:
    for sample in sorted(samples, key=lambda item: item.timestamp_ns):
        yield _Event(
            timestamp_ns=sample.timestamp_ns,
            tie=2,
            topic=TOPIC_IMU,
            message={
                "header": _header(sample.timestamp_ns, FRAME_IMU),
                "orientation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 0.0},
                "orientation_covariance": _ABSENT_COVARIANCE,
                "angular_velocity": {"x": sample.wx, "y": sample.wy, "z": sample.wz},
                "angular_velocity_covariance": _UNKNOWN_COVARIANCE,
                "linear_acceleration": {"x": sample.ax, "y": sample.ay, "z": sample.az},
                "linear_acceleration_covariance": _UNKNOWN_COVARIANCE,
            },
        )


def _pose_events(samples: list[PoseSample]) -> Iterator[_Event]:
    for sample in sorted(samples, key=lambda item: item.timestamp_ns):
        yield _Event(
            timestamp_ns=sample.timestamp_ns,
            tie=3,
            topic=TOPIC_GT,
            message={
                "header": _header(sample.timestamp_ns, FRAME_GT),
                "pose": {
                    "position": {"x": sample.px, "y": sample.py, "z": sample.pz},
                    "orientation": {
                        "x": sample.qx,
                        "y": sample.qy,
                        "z": sample.qz,
                        "w": sample.qw,
                    },
                },
            },
        )


def _header(timestamp_ns: int, frame_id: str) -> dict[str, object]:
    sec, nanosec = divmod(timestamp_ns, 1_000_000_000)
    if sec > 2_147_483_647:
        raise DatasetError(f"timestamp {timestamp_ns} does not fit builtin_interfaces/Time.sec")
    return {"stamp": {"sec": sec, "nanosec": nanosec}, "frame_id": frame_id}


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Convert an ASL sequence folder to MCAP.")
    parser.add_argument("sequence", help="sequence name; also the output file stem")
    parser.add_argument("--data-dir", type=Path, default=None, help="overrides $KESTREL_DATA_DIR")
    parser.add_argument("--from-dir", type=Path, default=None, help="ASL root instead of the cache")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="MCAP path (default: <sequence>.mcap)",
    )
    args = parser.parse_args(argv)
    try:
        path = convert_sequence(
            args.sequence,
            data_dir=args.data_dir,
            source=args.from_dir,
            output=args.output,
        )
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
