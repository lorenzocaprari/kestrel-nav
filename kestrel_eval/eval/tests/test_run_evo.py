from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pytest

from eval.run_evo import main

N = 500
STAT_KEYS = ("rmse", "mean", "median", "std", "min", "max")


def _helix(n: int = N) -> list[tuple[float, ...]]:
    poses: list[tuple[float, ...]] = []
    for i in range(n):
        angle = 0.02 * i
        poses.append(
            (
                0.05 * i,
                math.cos(angle),
                math.sin(angle),
                0.01 * i,
                0.0,
                0.0,
                0.0,
                1.0,
            )
        )
    return poses


def _write(path: Path, poses: list[tuple[float, ...]]) -> None:
    lines = ["# tum trajectory"]
    for pose in poses:
        lines.append(" ".join(f"{value:.12g}" for value in pose))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _translate(poses: list[tuple[float, ...]], delta: tuple[float, float, float]) -> list[tuple[float, ...]]:
    dx, dy, dz = delta
    return [
        (timestamp, x + dx, y + dy, z + dz, qx, qy, qz, qw)
        for timestamp, x, y, z, qx, qy, qz, qw in poses
    ]


def _rotate_z_90_and_translate(poses: list[tuple[float, ...]]) -> list[tuple[float, ...]]:
    """Rigid SE(3): Rz(+90 deg) then translation (1, -0.5, 0.25)."""
    half = math.pi / 4.0
    qz = math.sin(half)
    qw = math.cos(half)
    transformed: list[tuple[float, ...]] = []
    for timestamp, x, y, z, _qx, _qy, _qz, _qw in poses:
        transformed.append((timestamp, -y + 1.0, x - 0.5, z + 0.25, 0.0, 0.0, qz, qw))
    return transformed


def _translation_rmse(ref: list[tuple[float, ...]], est: list[tuple[float, ...]]) -> float:
    total = 0.0
    for left, right in zip(ref, est, strict=True):
        dx = right[1] - left[1]
        dy = right[2] - left[2]
        dz = right[3] - left[3]
        total += dx * dx + dy * dy + dz * dz
    return math.sqrt(total / len(ref))


def _run(tmp_path: Path, ref_poses: list[tuple[float, ...]], est_poses: list[tuple[float, ...]], align: str) -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    out = tmp_path / "result.json"
    _write(ref, ref_poses)
    _write(est, est_poses)
    code = main(
        [
            "--ref",
            str(ref),
            "--est",
            str(est),
            "--out",
            str(out),
            "--align",
            align,
            "--rpe-delta",
            "1.0",
            "--rpe-unit",
            "m",
        ]
    )
    assert code == 0, out
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["evo_version"] == "1.38.1"
    assert payload["alignment"] == align
    assert payload["n_matched"] == len(ref_poses)
    assert payload["ref"] == str(ref)
    assert payload["est"] == str(est)
    assert payload["rpe"]["delta"] == pytest.approx(1.0)
    assert payload["rpe"]["unit"] == "m"
    for block in (payload["ate"], payload["rpe"]):
        for key in STAT_KEYS:
            assert isinstance(block[key], float)
    return payload


def test_blank_lines_still_score(tmp_path: Path) -> None:
    poses = [
        (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0),
        (1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0),
    ]
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    spaced = " ".join(f"{value:.12g}" for value in poses[0])
    tabbed = "\t".join(f"{value:.12g}" for value in poses[1])
    body = f"# comment\n\n{spaced}\n{tabbed}\n"
    ref.write_text(body, encoding="utf-8")
    est.write_text(body, encoding="utf-8")
    out = tmp_path / "result.json"
    code = main(
        ["--ref", str(ref), "--est", str(est), "--out", str(out), "--align", "none", "--rpe-delta", "1.0", "--rpe-unit", "m"]
    )
    assert code == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["ate"]["rmse"] == pytest.approx(0.0, abs=1e-6)
    assert payload["n_matched"] == 2


def _pair(tmp_path: Path) -> tuple[Path, Path]:
    ref = tmp_path / "ref.tum"
    est = tmp_path / "est.tum"
    _write(ref, _helix())
    _write(est, _helix())
    return ref, est


@pytest.mark.parametrize("which", ["ref", "est"])
def test_out_same_path_as_input_refused(tmp_path: Path, which: str, capsys: pytest.CaptureFixture[str]) -> None:
    ref, est = _pair(tmp_path)
    target = ref if which == "ref" else est
    before = target.read_bytes()
    code = main(["--ref", str(ref), "--est", str(est), "--out", str(target)])
    assert code == 2
    assert "same file" in capsys.readouterr().err
    assert target.read_bytes() == before


@pytest.mark.parametrize("which", ["ref", "est"])
def test_out_symlink_to_input_refused(tmp_path: Path, which: str) -> None:
    ref, est = _pair(tmp_path)
    target = ref if which == "ref" else est
    before = target.read_bytes()
    link = tmp_path / "alias.json"
    link.symlink_to(target)
    code = main(["--ref", str(ref), "--est", str(est), "--out", str(link)])
    assert code == 2
    assert target.read_bytes() == before


def test_out_hardlink_to_input_refused(tmp_path: Path) -> None:
    ref, est = _pair(tmp_path)
    before = ref.read_bytes()
    link = tmp_path / "hard.json"
    os.link(ref, link)
    code = main(["--ref", str(ref), "--est", str(est), "--out", str(link)])
    assert code == 2
    assert ref.read_bytes() == before


def test_distinct_out_succeeds(tmp_path: Path) -> None:
    ref, est = _pair(tmp_path)
    out = tmp_path / "result.json"
    assert main(["--ref", str(ref), "--est", str(est), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["n_matched"] == N


def test_zero_offset_ate_is_zero(tmp_path: Path) -> None:
    poses = _helix()
    payload = _run(tmp_path, poses, poses, "none")
    assert payload["ate"]["rmse"] == pytest.approx(0.0, abs=1e-6)
    assert payload["rpe"]["rmse"] == pytest.approx(0.0, abs=1e-6)


def test_known_se3_ate(tmp_path: Path) -> None:
    ref = _helix()
    est = _rotate_z_90_and_translate(ref)
    expected = _translation_rmse(ref, est)
    assert expected > 0.5

    aligned = _run(tmp_path / "aligned", ref, est, "se3")
    assert aligned["ate"]["rmse"] == pytest.approx(0.0, abs=1e-4)

    raw = _run(tmp_path / "raw", ref, est, "none")
    assert raw["ate"]["rmse"] == pytest.approx(expected, abs=1e-6)


def test_constant_translation_noise_ate(tmp_path: Path) -> None:
    ref = _helix()
    est = _translate(ref, (0.1, 0.0, 0.0))
    payload = _run(tmp_path, ref, est, "none")
    assert payload["ate"]["rmse"] == pytest.approx(0.1, abs=1e-6)
    assert payload["ate"]["mean"] == pytest.approx(0.1, abs=1e-6)
    assert payload["ate"]["min"] == pytest.approx(0.1, abs=1e-6)
    assert payload["ate"]["max"] == pytest.approx(0.1, abs=1e-6)
