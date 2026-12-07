"""Smoke: bringup ships the stub sim launch and config."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def test_sim_launch_and_config_exist():
    assert (_ROOT / "launch" / "sim.launch.py").is_file()
    assert (_ROOT / "config" / "sim.yaml").is_file()
