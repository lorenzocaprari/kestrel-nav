"""Read an EuRoC / TUM-VI ASL folder (mav0/cam*, imu0, ground truth)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from datasets.errors import DatasetError
from datasets.png_gray import PngError, read_gray_png, ros_image_encoding

_GT_FOLDERS = ("state_groundtruth_estimate0", "mocap0")
_CAM_COLUMNS = ("timestamp", "filename")
_IMU_COLUMNS = (
    "timestamp",
    "w_RS_S_x",
    "w_RS_S_y",
    "w_RS_S_z",
    "a_RS_S_x",
    "a_RS_S_y",
    "a_RS_S_z",
)
_POSE_COLUMNS = (
    "timestamp",
    "p_RS_R_x",
    "p_RS_R_y",
    "p_RS_R_z",
    "q_RS_w",
    "q_RS_x",
    "q_RS_y",
    "q_RS_z",
)


@dataclass(frozen=True)
class ImageSample:
    timestamp_ns: int
    path: Path


@dataclass(frozen=True)
class ImuSample:
    timestamp_ns: int
    wx: float
    wy: float
    wz: float
    ax: float
    ay: float
    az: float


@dataclass(frozen=True)
class PoseSample:
    timestamp_ns: int
    px: float
    py: float
    pz: float
    qw: float
    qx: float
    qy: float
    qz: float


@dataclass(frozen=True)
class DecodedImage:
    timestamp_ns: int
    width: int
    height: int
    encoding: str
    is_bigendian: int
    step: int
    data: bytes


@dataclass(frozen=True)
class AslSequence:
    root: Path
    images_left: list[ImageSample]
    images_right: list[ImageSample]
    imu: list[ImuSample]
    ground_truth: list[PoseSample]
    ground_truth_folder: str
    calibration: dict[str, bytes]


def find_asl_root(path: Path) -> Path:
    candidate = Path(path).expanduser().resolve()
    if (candidate / "mav0" / "cam0" / "data.csv").is_file():
        return candidate
    if candidate.name == "mav0" and (candidate / "cam0" / "data.csv").is_file():
        return candidate.parent
    raise DatasetError(f"{path} is not an ASL sequence (no mav0/cam0/data.csv)")


def load_sequence(path: Path) -> AslSequence:
    root = find_asl_root(path)
    mav = root / "mav0"
    gt_folder = _ground_truth_folder(mav)
    calibration = _calibration_files(root, mav, gt_folder)
    return AslSequence(
        root=root,
        images_left=_read_images(mav / "cam0"),
        images_right=_read_images(mav / "cam1"),
        imu=_read_imu(mav / "imu0" / "data.csv"),
        ground_truth=_read_poses(mav / gt_folder / "data.csv"),
        ground_truth_folder=gt_folder,
        calibration=calibration,
    )


def decode_image(sample: ImageSample) -> DecodedImage:
    try:
        width, height, bit_depth, pixels = read_gray_png(sample.path)
        encoding, is_bigendian, data = ros_image_encoding(bit_depth, pixels)
    except PngError as exc:
        raise DatasetError(f"{sample.path}: {exc}") from exc
    channels = 2 if encoding == "mono16" else 1
    return DecodedImage(
        timestamp_ns=sample.timestamp_ns,
        width=width,
        height=height,
        encoding=encoding,
        is_bigendian=is_bigendian,
        step=width * channels,
        data=data,
    )


def _ground_truth_folder(mav: Path) -> str:
    for name in _GT_FOLDERS:
        if (mav / name / "data.csv").is_file():
            return name
    raise DatasetError(
        f"{mav} has no ground truth; looked for {' and '.join(_GT_FOLDERS)}"
    )


def _calibration_files(root: Path, mav: Path, gt_folder: str) -> dict[str, bytes]:
    """Bytes of the dataset calibration files, unchanged.

    EuRoC ships ``mav0/*/sensor.yaml``. The TUM-VI euroc sequence tarball does
    not; it ships Kalibr ``dso/camchain.yaml`` and ``dso/imu_config.yaml``.
    """
    found: dict[str, bytes] = {}
    for relative in ("cam0/sensor.yaml", "cam1/sensor.yaml", "imu0/sensor.yaml"):
        path = mav / relative
        if path.is_file():
            found[f"calibration/{relative}"] = path.read_bytes()
    gt_yaml = mav / gt_folder / "sensor.yaml"
    if gt_yaml.is_file():
        found[f"calibration/{gt_folder}/sensor.yaml"] = gt_yaml.read_bytes()
    for relative in ("dso/camchain.yaml", "dso/imu_config.yaml"):
        path = root / relative
        if path.is_file():
            found[f"calibration/{relative}"] = path.read_bytes()
    has_sensor_yaml = "calibration/cam0/sensor.yaml" in found
    has_tum_calib = (
        "calibration/dso/camchain.yaml" in found and "calibration/dso/imu_config.yaml" in found
    )
    if not has_sensor_yaml and not has_tum_calib:
        raise DatasetError(
            f"{root} has no calibration (mav0/cam0/sensor.yaml, "
            "or dso/camchain.yaml and dso/imu_config.yaml)"
        )
    return found


def _read_images(camera: Path) -> list[ImageSample]:
    header, rows = _read_csv(camera / "data.csv")
    timestamp_at, name_at = _indexes(header, _CAM_COLUMNS, camera / "data.csv")
    samples: list[ImageSample] = []
    for row in rows:
        filename = row[name_at]
        if not filename or "/" in filename or "\\" in filename or filename in (".", ".."):
            raise DatasetError(f"{camera / 'data.csv'}: bad image name {filename!r}")
        samples.append(
            ImageSample(
                timestamp_ns=_timestamp(row[timestamp_at], camera / "data.csv"),
                path=camera / "data" / filename,
            )
        )
    return samples


def _read_imu(path: Path) -> list[ImuSample]:
    header, rows = _read_csv(path)
    index = _indexes(header, _IMU_COLUMNS, path)
    samples: list[ImuSample] = []
    for row in rows:
        values = [_float(row[at], path) for at in index[1:]]
        samples.append(
            ImuSample(
                timestamp_ns=_timestamp(row[index[0]], path),
                wx=values[0],
                wy=values[1],
                wz=values[2],
                ax=values[3],
                ay=values[4],
                az=values[5],
            )
        )
    return samples


def _read_poses(path: Path) -> list[PoseSample]:
    header, rows = _read_csv(path)
    index = _indexes(header, _POSE_COLUMNS, path)
    samples: list[PoseSample] = []
    for row in rows:
        values = [_float(row[at], path) for at in index[1:]]
        samples.append(
            PoseSample(
                timestamp_ns=_timestamp(row[index[0]], path),
                px=values[0],
                py=values[1],
                pz=values[2],
                qw=values[3],
                qx=values[4],
                qy=values[5],
                qz=values[6],
            )
        )
    return samples


def _read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    if not path.is_file():
        raise DatasetError(f"missing {path}")
    header: list[str] | None = None
    rows: list[list[str]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if header is None:
                header = _header_names(line)
            continue
        cells = [cell.strip() for cell in line.split(",")]
        if header is not None and len(cells) < len(header):
            raise DatasetError(f"{path}:{line_number}: expected at least {len(header)} columns")
        rows.append(cells)
    if header is None:
        raise DatasetError(f"{path} is missing a # header row")
    if not rows:
        raise DatasetError(f"{path} has no data rows")
    return header, rows


def _header_names(line: str) -> list[str]:
    body = line[1:].strip()
    names: list[str] = []
    for part in body.split(","):
        names.append(part.strip().split("[", 1)[0].strip())
    return names


def _indexes(header: list[str], names: tuple[str, ...], path: Path) -> list[int]:
    missing = [name for name in names if name not in header]
    if missing:
        raise DatasetError(f"{path}: header missing {missing}; got {header}")
    return [header.index(name) for name in names]


def _timestamp(token: str, path: Path) -> int:
    if not token.isdigit():
        raise DatasetError(f"{path}: timestamp {token!r} is not an integer nanosecond value")
    return int(token)


def _float(token: str, path: Path) -> float:
    try:
        return float(token)
    except ValueError as exc:
        raise DatasetError(f"{path}: expected a number, got {token!r}") from exc
