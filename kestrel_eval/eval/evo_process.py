"""Run evo_ape / evo_rpe as separate processes and read their result zips."""

from __future__ import annotations

import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from eval.tum import TumPose, validate_pair

STAT_KEYS = ("rmse", "mean", "median", "std", "min", "max")
ALIGNMENTS = ("se3", "sim3", "none")


class EvoError(Exception):
    """The evo binaries are missing or a run failed."""


def evo_executable(name: str) -> Path:
    # uv's python is a symlink to the system interpreter. Scripts live next to that link.
    path = Path(sys.executable).parent / name
    if not path.is_file() or not os.access(path, os.X_OK):
        raise EvoError(
            f"{name} not found next to {sys.executable}. "
            "Install the eval environment with `uv sync --locked --project kestrel_eval` "
            "and run this script with that environment's Python."
        )
    return path


def _evo_env(home: Path) -> dict[str, str]:
    # evo creates ~/.evo on import and reads settings from it. A private HOME
    # keeps the score independent of the user's settings file.
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["MPLBACKEND"] = "Agg"
    return env


def evo_version(env: dict[str, str]) -> str:
    binary = evo_executable("evo")
    completed = subprocess.run(
        [str(binary), "pkg", "--version"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise EvoError(f"{binary} pkg --version failed ({completed.returncode}): {detail}")
    # First launch prints an "Initialized new settings" line before the version.
    match = re.search(r"v?(\d+\.\d+\.\d+)", completed.stdout)
    if match is None:
        raise EvoError(f"{binary} pkg --version returned no version: {completed.stdout!r}")
    return match.group(1)


def alignment_args(alignment: str) -> list[str]:
    if alignment == "se3":
        return ["-a"]
    if alignment == "sim3":
        return ["-a", "-s"]
    if alignment == "none":
        return []
    raise EvoError(f"unknown alignment {alignment!r} (expected se3, sim3, or none)")


def _stats_from_zip(zip_path: Path) -> dict[str, float]:
    try:
        with zipfile.ZipFile(zip_path) as archive:
            payload = json.loads(archive.read("stats.json"))
    except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        raise EvoError(f"could not read stats.json from {zip_path}: {exc}") from exc
    missing = [key for key in STAT_KEYS if key not in payload]
    if missing:
        raise EvoError(f"{zip_path} stats.json missing {', '.join(missing)}")
    stats = {key: float(payload[key]) for key in STAT_KEYS}
    if not all(math.isfinite(value) for value in stats.values()):
        raise EvoError(f"{zip_path} stats.json has a non-finite statistic")
    return stats


def _n_matched_from_zip(zip_path: Path) -> int:
    try:
        with zipfile.ZipFile(zip_path) as archive:
            raw = archive.read("error_array.npy")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        raise EvoError(f"could not read error_array.npy from {zip_path}: {exc}") from exc
    array = np.load(io.BytesIO(raw))
    if array.ndim == 0:
        raise EvoError(f"{zip_path} error_array.npy is not a pose-error vector")
    return int(array.shape[0])


def _write_tum(path: Path, poses: list[TumPose]) -> None:
    # evo splits on a single space and rejects blank rows, tabs, and repeated spaces.
    lines: list[str] = []
    for pose in poses:
        values = (pose.timestamp, pose.tx, pose.ty, pose.tz, pose.qx, pose.qy, pose.qz, pose.qw)
        lines.append(" ".join(repr(value) for value in values))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_evo(
    binary: Path,
    ref: Path,
    est: Path,
    alignment: str,
    extra: list[str],
    zip_path: Path,
    env: dict[str, str],
) -> None:
    command = [
        str(binary),
        "tum",
        str(ref),
        str(est),
        *alignment_args(alignment),
        *extra,
        "--save_results",
        str(zip_path),
        "--silent",
        "--no_warnings",
    ]
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise EvoError(f"{binary.name} failed ({completed.returncode}): {detail}")
    if not zip_path.is_file():
        raise EvoError(f"{binary.name} did not write {zip_path}")


def evaluate(
    ref: Path,
    est: Path,
    *,
    alignment: str,
    rpe_delta: float,
    rpe_unit: str,
    ref_label: str,
    est_label: str,
) -> dict:
    ref_poses, est_poses = validate_pair(ref, est)
    with tempfile.TemporaryDirectory(prefix="kestrel-evo-") as tmp:
        tmp_path = Path(tmp)
        home = tmp_path / "home"
        home.mkdir()
        env = _evo_env(home)
        version = evo_version(env)
        ref_tum = tmp_path / "ref.tum"
        est_tum = tmp_path / "est.tum"
        _write_tum(ref_tum, ref_poses)
        _write_tum(est_tum, est_poses)
        ape_zip = tmp_path / "ape.zip"
        rpe_zip = tmp_path / "rpe.zip"
        _run_evo(evo_executable("evo_ape"), ref_tum, est_tum, alignment, [], ape_zip, env)
        _run_evo(
            evo_executable("evo_rpe"),
            ref_tum,
            est_tum,
            alignment,
            ["-d", str(rpe_delta), "-u", rpe_unit],
            rpe_zip,
            env,
        )
        ate = _stats_from_zip(ape_zip)
        rpe = _stats_from_zip(rpe_zip)
        matched = _n_matched_from_zip(ape_zip)
    rpe["delta"] = rpe_delta
    rpe["unit"] = rpe_unit
    return {
        "evo_version": version,
        "alignment": alignment,
        "ate": ate,
        "rpe": rpe,
        "n_matched": matched,
        "ref": ref_label,
        "est": est_label,
    }
