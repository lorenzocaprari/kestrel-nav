from __future__ import annotations

import struct
import zlib
from pathlib import Path

from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory

from datasets.png_gray import decode_gray_png, ros_image_encoding, write_gray_png
from datasets.to_mcap import (
    FRAME_GT,
    FRAME_IMU,
    FRAME_LEFT,
    FRAME_RIGHT,
    TOPIC_GT,
    TOPIC_IMU,
    TOPIC_LEFT,
    TOPIC_RIGHT,
    convert_asl,
)
from tests.conftest import write_asl


def _stamp_ns(stamp: object) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


class _Decoded:
    def __init__(self, schema, channel, message, ros_msg) -> None:
        self.schema = schema
        self.channel = channel
        self.message = message
        self.ros_msg = ros_msg


def _decoded(path: Path) -> list[_Decoded]:
    with path.open("rb") as handle:
        reader = make_reader(handle, decoder_factories=[DecoderFactory()])
        # File order, so a writer that skips the log_time merge still fails the sort check.
        return [
            _Decoded(*item) for item in reader.iter_decoded_messages(log_time_order=False)
        ]


def test_converter_topics_types_order_and_timestamps(tmp_path: Path):
    fixture = write_asl(tmp_path / "asl")
    # CSV order is not log_time order; pin that so a file-order writer fails.
    imu_csv = (fixture.root / "mav0" / "imu0" / "data.csv").read_text(encoding="utf-8").splitlines()
    assert imu_csv[1].split(",")[0] != str(fixture.imu_ns[0])

    output = tmp_path / "out" / "seq.mcap"
    assert convert_asl(fixture.root, output) == output
    messages = _decoded(output)
    by_topic: dict[str, list] = {}
    for message in messages:
        by_topic.setdefault(message.channel.topic, []).append(message)

    assert set(by_topic) == {TOPIC_LEFT, TOPIC_RIGHT, TOPIC_IMU, TOPIC_GT}
    assert len(by_topic[TOPIC_LEFT]) == 3
    assert len(by_topic[TOPIC_RIGHT]) == 3
    assert len(by_topic[TOPIC_IMU]) == 20
    assert len(by_topic[TOPIC_GT]) == 5

    assert {message.schema.name for message in by_topic[TOPIC_LEFT]} == {"sensor_msgs/msg/Image"}
    assert {message.schema.name for message in by_topic[TOPIC_IMU]} == {"sensor_msgs/msg/Imu"}
    assert {message.schema.name for message in by_topic[TOPIC_GT]} == {
        "geometry_msgs/msg/PoseStamped"
    }
    assert {message.channel.message_encoding for message in messages} == {"cdr"}

    log_times = [message.message.log_time for message in messages]
    assert log_times == sorted(log_times)

    left_ns = [message.message.log_time for message in by_topic[TOPIC_LEFT]]
    assert left_ns == sorted(fixture.cam0_ns)
    right_ns = [message.message.log_time for message in by_topic[TOPIC_RIGHT]]
    assert right_ns == sorted(fixture.cam1_ns)
    assert [message.message.log_time for message in by_topic[TOPIC_IMU]] == list(fixture.imu_ns)
    assert [message.message.log_time for message in by_topic[TOPIC_GT]] == list(fixture.gt_ns)

    for message in messages:
        assert message.message.publish_time == message.message.log_time
        assert _stamp_ns(message.ros_msg.header.stamp) == message.message.log_time

    assert {message.ros_msg.header.frame_id for message in by_topic[TOPIC_LEFT]} == {FRAME_LEFT}
    assert {message.ros_msg.header.frame_id for message in by_topic[TOPIC_RIGHT]} == {FRAME_RIGHT}
    assert {message.ros_msg.header.frame_id for message in by_topic[TOPIC_IMU]} == {FRAME_IMU}
    assert {message.ros_msg.header.frame_id for message in by_topic[TOPIC_GT]} == {FRAME_GT}

    first_left = by_topic[TOPIC_LEFT][0].ros_msg
    assert first_left.encoding == "mono8"
    assert first_left.is_bigendian == 0
    assert first_left.width == 4 and first_left.height == 4
    assert bytes(first_left.data) == fixture.cam0_pixels[1]

    imu = by_topic[TOPIC_IMU][0].ros_msg
    assert list(imu.orientation_covariance)[0] == -1.0
    assert list(imu.orientation_covariance)[1:] == [0.0] * 8
    assert list(imu.angular_velocity_covariance) == [0.0] * 9
    assert list(imu.linear_acceleration_covariance) == [0.0] * 9
    assert imu.angular_velocity.x == 0.0
    assert by_topic[TOPIC_IMU][19].ros_msg.angular_velocity.x == 19.0

    # CSV stores q_RS_w, q_RS_x. The first pose is w=0, x=1, which ROS stores as x,y,z,w.
    pose = by_topic[TOPIC_GT][0].ros_msg.pose
    assert pose.orientation.x == 1.0
    assert pose.orientation.w == 0.0
    assert pose.position.x == 0.0
    assert by_topic[TOPIC_GT][1].ros_msg.pose.orientation.w == 1.0

    with output.open("rb") as handle:
        reader = make_reader(handle)
        attachments = {item.name: bytes(item.data) for item in reader.iter_attachments()}
    cam0_yaml = (fixture.root / "mav0" / "cam0" / "sensor.yaml").read_bytes()
    imu_yaml = (fixture.root / "mav0" / "imu0" / "sensor.yaml").read_bytes()
    gt_yaml = (fixture.root / "mav0" / fixture.ground_truth / "sensor.yaml").read_bytes()
    assert attachments["calibration/cam0/sensor.yaml"] == cam0_yaml
    assert attachments["calibration/imu0/sensor.yaml"] == imu_yaml
    assert attachments[f"calibration/{fixture.ground_truth}/sensor.yaml"] == gt_yaml
    assert b"T_BS" in attachments["calibration/cam0/sensor.yaml"]


def test_mocap_folder_and_mono16(tmp_path: Path):
    fixture = write_asl(
        tmp_path / "asl",
        bit_depth=16,
        ground_truth="mocap0",
        marker="tum",
    )
    output = convert_asl(fixture.root, tmp_path / "tum.mcap")
    messages = [message for message in _decoded(output) if message.channel.topic == TOPIC_LEFT]
    image = messages[0].ros_msg
    assert image.encoding == "mono16"
    assert image.is_bigendian == 0
    assert image.step == 8
    encoding, endian, data = ros_image_encoding(16, fixture.cam0_pixels[1])
    assert encoding == "mono16" and endian == 0
    assert bytes(image.data) == data
    assert struct.unpack("<H", bytes(image.data)[:2])[0] == 11 * 256 + 1
    with output.open("rb") as handle:
        names = {item.name for item in make_reader(handle).iter_attachments()}
    assert "calibration/mocap0/sensor.yaml" in names
    assert "calibration/state_groundtruth_estimate0/sensor.yaml" not in names


def test_tum_style_calibration_and_spaced_header(tmp_path: Path):
    fixture = write_asl(tmp_path / "asl", ground_truth="mocap0")
    for path in fixture.root.rglob("sensor.yaml"):
        path.unlink()
    dso = fixture.root / "dso"
    dso.mkdir()
    camchain = dso / "camchain.yaml"
    imu_config = dso / "imu_config.yaml"
    camchain.write_text("cam0:\n  intrinsics: [1.0]\n  T_cam_imu: []\n", encoding="utf-8")
    imu_config.write_text("update_rate: 200.0\n", encoding="utf-8")
    gt_csv = fixture.root / "mav0" / "mocap0" / "data.csv"
    lines = gt_csv.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace(",", ", ")
    gt_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = convert_asl(fixture.root, tmp_path / "tum.mcap")
    with output.open("rb") as handle:
        attachments = {item.name: bytes(item.data) for item in make_reader(handle).iter_attachments()}
    assert attachments["calibration/dso/camchain.yaml"] == camchain.read_bytes()
    assert attachments["calibration/dso/imu_config.yaml"] == imu_config.read_bytes()
    assert not any(name.endswith("sensor.yaml") for name in attachments)
    poses = [item for item in _decoded(output) if item.channel.topic == TOPIC_GT]
    assert len(poses) == 5
    assert poses[0].ros_msg.pose.orientation.x == 1.0


def test_png_sub_filter_roundtrip(tmp_path: Path):
    width, height = 2, 1
    raw = bytes([1, 10, 5])  # Sub filter: samples 10, 15
    chunk = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
    image = (
        b"\x89PNG\r\n\x1a\n"
        + chunk
        + _png_chunk(b"IDAT", zlib.compress(raw))
        + _png_chunk(b"IEND", b"")
    )
    path = tmp_path / "sub.png"
    path.write_bytes(image)
    got_w, got_h, depth, pixels = decode_gray_png(path.read_bytes())
    assert (got_w, got_h, depth, pixels) == (2, 1, 8, bytes([10, 15]))
    write_gray_png(tmp_path / "rewritten.png", 2, 1, bytes([10, 15]))
    assert decode_gray_png((tmp_path / "rewritten.png").read_bytes())[3] == bytes([10, 15])


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)
