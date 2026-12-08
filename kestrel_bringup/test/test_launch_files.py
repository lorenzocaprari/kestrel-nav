"""Smoke checks for the stub sim launch and config.

Static (source-text) checks so they run without a sourced ROS environment.
"""

import ast
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_LAUNCH = _ROOT / "launch" / "sim.launch.py"


def _declared_arguments() -> dict:
    """Map argument name -> default_value for every DeclareLaunchArgument(...) call."""
    tree = ast.parse(_LAUNCH.read_text())
    found = {}
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", None) == "DeclareLaunchArgument"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ):
            default = next(
                (k.value.value for k in node.keywords if k.arg == "default_value"), None
            )
            found[node.args[0].value] = default
    return found


def test_sim_launch_and_config_exist():
    assert _LAUNCH.is_file()
    assert (_ROOT / "config" / "sim.yaml").is_file()


def test_launch_declares_multi_drone_arguments():
    args = _declared_arguments()
    assert args["namespace"] == "d1"
    assert args["frame_prefix"] == ""
    assert args["use_sim_time"] == "true"


def test_launch_applies_namespace_and_parameters():
    text = _LAUNCH.read_text()
    for needle in ("PushRosNamespace", '"use_sim_time"', '"frame_prefix"'):
        assert needle in text


def test_config_matches_launch_defaults():
    text = (_ROOT / "config" / "sim.yaml").read_text()
    ns = re.search(r"^\s*drone_namespace:\s*(\S+)", text, re.M).group(1)
    prefix = re.search(r"^\s*frame_prefix:\s*(\S+)", text, re.M).group(1)
    assert ns == _declared_arguments()["namespace"]
    assert prefix == f"{ns}/"
    assert re.fullmatch(r"d[1-9][0-9]*", ns)
