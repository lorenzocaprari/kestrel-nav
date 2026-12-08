"""Synthetic ASL trees and room archives. No network and no real datasets."""

from __future__ import annotations

import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

_PKG_ROOT = Path(__file__).resolve().parents[2]
_DATASETS = Path(__file__).resolve().parents[1]
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))
if str(_DATASETS) not in sys.path:
    sys.path.append(str(_DATASETS))

from datasets.png_gray import write_gray_png  # noqa: E402

BASE_NS = 1403636579763555584


@dataclass(frozen=True)
class AslFixture:
    root: Path
    cam0_ns: tuple[int, ...]
    cam1_ns: tuple[int, ...]
    imu_ns: tuple[int, ...]
    gt_ns: tuple[int, ...]
    cam0_pixels: tuple[bytes, ...]
    marker: str
    bit_depth: int
    ground_truth: str


def write_asl(
    root: Path,
    *,
    marker: str = "kestrel-fixture",
    bit_depth: int = 8,
    ground_truth: str = "state_groundtruth_estimate0",
) -> AslFixture:
    root.mkdir(parents=True, exist_ok=True)
    cam0_ns = (BASE_NS + 2_000_000, BASE_NS, BASE_NS + 1_000_000)
    cam1_ns = (BASE_NS + 500_000, BASE_NS + 1_500_000, BASE_NS + 2_500_000)
    imu_ns = tuple(BASE_NS + index * 10_000 for index in range(20))
    gt_ns = tuple(BASE_NS + index * 50_000 for index in range(5))
    cam0_pixels = tuple(_frame(bit_depth, 10 + index) for index in range(len(cam0_ns)))
    cam1_pixels = tuple(_frame(bit_depth, 40 + index) for index in range(len(cam1_ns)))
    _write_camera(root / "mav0" / "cam0", cam0_ns, cam0_pixels, bit_depth, f"{marker}-cam0")
    _write_camera(root / "mav0" / "cam1", cam1_ns, cam1_pixels, bit_depth, f"{marker}-cam1")
    _write_imu(root / "mav0" / "imu0", imu_ns, marker)
    _write_gt(root / "mav0" / ground_truth, gt_ns, marker)
    return AslFixture(
        root=root,
        cam0_ns=cam0_ns,
        cam1_ns=cam1_ns,
        imu_ns=imu_ns,
        gt_ns=gt_ns,
        cam0_pixels=cam0_pixels,
        marker=marker,
        bit_depth=bit_depth,
        ground_truth=ground_truth,
    )


def write_room_zip(path: Path, sequences: dict[str, Path]) -> Path:
    """Zip several ASL roots under ``<member>/mav0/...``."""
    with zipfile.ZipFile(path, "w") as archive:
        for member, root in sequences.items():
            for file in sorted(root.rglob("*")):
                if file.is_file():
                    relative = file.relative_to(root).as_posix()
                    archive.write(file, f"{member}/{relative}")
    return path


def _frame(bit_depth: int, value: int) -> bytes:
    if bit_depth == 8:
        return bytes([value]) * 16
    sample = value * 256 + 1
    return b"".join(sample.to_bytes(2, "big") for _ in range(16))


def _write_camera(
    camera: Path,
    timestamps: tuple[int, ...],
    pixels: tuple[bytes, ...],
    bit_depth: int,
    marker: str,
) -> None:
    data = camera / "data"
    data.mkdir(parents=True)
    rows = []
    for timestamp, frame in zip(timestamps, pixels, strict=True):
        name = f"{timestamp}.png"
        write_gray_png(data / name, 4, 4, frame, bit_depth=bit_depth)
        rows.append(f"{timestamp},{name}")
    header = "#timestamp [ns],filename"
    (camera / "data.csv").write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    (camera / "sensor.yaml").write_text(
        f"sensor_type: camera\ncomment: {marker}\nintrinsics: [1.0, 1.0, 2.0, 2.0]\n"
        "distortion_coefficients: [0.0, 0.0, 0.0, 0.0]\n"
        "T_BS:\n  cols: 4\n  rows: 4\n  data: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]\n",
        encoding="utf-8",
    )


def _write_imu(imu: Path, timestamps: tuple[int, ...], marker: str) -> None:
    imu.mkdir(parents=True)
    header = (
        "#timestamp [ns],w_RS_S_x [rad s^-1],w_RS_S_y [rad s^-1],w_RS_S_z [rad s^-1],"
        "a_RS_S_x [m s^-2],a_RS_S_y [m s^-2],a_RS_S_z [m s^-2]"
    )
    # Write out of order so the converter, not the file, imposes log_time order.
    ordered = list(enumerate(timestamps))
    shuffled = list(reversed(ordered))
    rows = [f"{timestamp},{index}.0,0.0,0.0,{index}.0,0.0,9.0" for index, timestamp in shuffled]
    (imu / "data.csv").write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    (imu / "sensor.yaml").write_text(
        f"sensor_type: imu\ncomment: {marker}-imu\nT_BS:\n  data: [1]\n",
        encoding="utf-8",
    )


def _write_gt(folder: Path, timestamps: tuple[int, ...], marker: str) -> None:
    folder.mkdir(parents=True)
    header = (
        "#timestamp [ns],p_RS_R_x [m],p_RS_R_y [m],p_RS_R_z [m],"
        "q_RS_w [],q_RS_x [],q_RS_y [],q_RS_z []"
    )
    rows = []
    for index, timestamp in enumerate(timestamps):
        if index == 0:
            quat = "0.0,1.0,0.0,0.0"
        else:
            quat = "1.0,0.0,0.0,0.0"
        rows.append(f"{timestamp},{index}.0,0.0,0.0,{quat}")
    (folder / "data.csv").write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    (folder / "sensor.yaml").write_text(
        f"sensor_type: ground_truth\ncomment: {marker}-gt\n",
        encoding="utf-8",
    )
