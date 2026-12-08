"""TUM trajectory files: timestamp tx ty tz qx qy qz qw."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

N_MIN_MATCHED = 2
QUAT_NORM_TOL = 1e-6


class TrajectoryError(Exception):
    """Input trajectory is unusable. The CLI exits 2."""


@dataclass(frozen=True)
class TumPose:
    timestamp: float
    tx: float
    ty: float
    tz: float
    qx: float
    qy: float
    qz: float
    qw: float


def load_tum(path: Path) -> list[TumPose]:
    if not path.is_file():
        raise TrajectoryError(f"{path}: file not found")

    poses: list[TumPose] = []
    text = path.read_text(encoding="utf-8")
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 8:
            raise TrajectoryError(f"{path}: expected 8 columns at line {line_no}")
        try:
            timestamp, tx, ty, tz, qx, qy, qz, qw = (float(part) for part in parts)
        except ValueError as exc:
            raise TrajectoryError(f"{path}: invalid number at line {line_no}") from exc
        if not all(math.isfinite(value) for value in (tx, ty, tz)):
            raise TrajectoryError(f"{path}: non-finite translation at line {line_no}")
        norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        # NaN comparisons are false, so a non-finite norm must be rejected on its own.
        if not math.isfinite(norm) or abs(norm - 1.0) > QUAT_NORM_TOL:
            raise TrajectoryError(
                f"{path}: quaternion norm {norm:.6g} is not within {QUAT_NORM_TOL:g} of 1 "
                f"at line {line_no}"
            )
        if not math.isfinite(timestamp) or (poses and timestamp <= poses[-1].timestamp):
            raise TrajectoryError(
                f"{path}: timestamps are not strictly increasing at line {line_no}"
            )
        poses.append(TumPose(timestamp, tx, ty, tz, qx, qy, qz, qw))

    if not poses:
        raise TrajectoryError(f"{path}: no poses")
    return poses


def matched_count(ref: list[TumPose], est: list[TumPose]) -> int:
    ref_stamps = {pose.timestamp for pose in ref}
    est_stamps = {pose.timestamp for pose in est}
    return len(ref_stamps & est_stamps)


def validate_pair(ref_path: Path, est_path: Path) -> tuple[list[TumPose], list[TumPose]]:
    ref = load_tum(ref_path)
    est = load_tum(est_path)
    matched = matched_count(ref, est)
    if matched < N_MIN_MATCHED:
        raise TrajectoryError(
            f"matched poses: {matched} < {N_MIN_MATCHED} "
            f"(exact timestamp intersection of {ref_path} and {est_path})"
        )
    return ref, est
