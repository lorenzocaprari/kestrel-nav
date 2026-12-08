from __future__ import annotations

from pathlib import Path

import pytest

from eval.run_evo import main
from eval.tum import N_MIN_MATCHED, TrajectoryError, load_tum, validate_pair

IDENTITY = (0.0, 0.0, 0.0, 1.0)


def _write(path: Path, rows: list[tuple[float, ...]], *, header: str | None = None) -> None:
    lines: list[str] = []
    if header is not None:
        lines.append(header)
    for row in rows:
        lines.append(" ".join(f"{value:.9f}" for value in row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _pose(timestamp: float, xyz: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> tuple[float, ...]:
    return (timestamp, *xyz, *IDENTITY)


def test_load_skips_comments_and_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "ref.tum"
    _write(path, [_pose(0.0), _pose(1.0)], header="# timestamp tx ty tz qx qy qz qw\n")
    poses = load_tum(path)
    assert len(poses) == 2
    assert poses[1].timestamp == pytest.approx(1.0)


def test_non_monotonic_timestamps_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    _write(ref, [_pose(1.0), _pose(0.5)])
    _write(est, [_pose(1.0), _pose(0.5)])
    out = tmp_path / "out.json"
    with pytest.raises(TrajectoryError, match="not strictly increasing"):
        load_tum(ref)
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(out)]) == 2
    assert "not strictly increasing" in capsys.readouterr().err
    assert not out.exists()


def test_quaternion_norm_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    bad = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5)
    later = (1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5)
    _write(ref, [bad, later])
    _write(est, [_pose(0.0), _pose(1.0)])
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(tmp_path / "out.json")]) == 2
    assert "quaternion norm" in capsys.readouterr().err


def test_too_few_matched_poses_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    _write(ref, [_pose(0.0), _pose(1.0)])
    _write(est, [_pose(0.0), _pose(2.0)])
    with pytest.raises(TrajectoryError, match=str(N_MIN_MATCHED)):
        validate_pair(ref, est)
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(tmp_path / "out.json")]) == 2
    assert "matched poses" in capsys.readouterr().err


def test_nan_quaternion_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    out = tmp_path / "out.json"
    _write(ref, [_pose(0.0), _pose(1.0), _pose(2.0)])
    nan_row = (1.0, 0.0, 0.0, 0.0, float("nan"), 0.0, 0.0, 1.0)
    _write(est, [_pose(0.0), nan_row, _pose(2.0)])
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(out), "--align", "none"]) == 2
    assert "quaternion norm" in capsys.readouterr().err
    assert not out.exists()


def test_nan_translation_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    out = tmp_path / "out.json"
    _write(ref, [_pose(0.0), _pose(1.0)])
    _write(est, [_pose(0.0, (float("nan"), 0.0, 0.0)), _pose(1.0)])
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(out), "--align", "none"]) == 2
    assert "non-finite translation" in capsys.readouterr().err
    assert not out.exists()


def test_nan_timestamp_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    out = tmp_path / "out.json"
    _write(ref, [_pose(0.0), _pose(1.0), _pose(2.0)])
    _write(est, [_pose(0.0), _pose(float("nan")), _pose(2.0)])
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(out), "--align", "none"]) == 2
    assert "not strictly increasing" in capsys.readouterr().err
    assert not out.exists()


def test_missing_file_exit_2(tmp_path: Path) -> None:
    est = tmp_path / "est.tum"
    _write(est, [_pose(0.0), _pose(1.0)])
    assert main(["--ref", str(tmp_path / "missing.tum"), "--est", str(est), "--out", str(tmp_path / "o.json")]) == 2
