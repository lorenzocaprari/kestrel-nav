"""SITL stub launch: applies the multi-drone conventions. Real nodes land in later milestones.

Arguments:
  namespace     Drone namespace, ^d[1-9][0-9]*$ (default d1). Single-drone setups use d1.
  frame_prefix  TF frame prefix. Empty means "<namespace>/" (e.g. d1/ -> d1/map, d1/base_link).
  use_sim_time  Sim time end to end in SITL (default true).
  world         Gazebo world name (stub until V1).

See docs/conventions.md.
"""

import re

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import PushRosNamespace, SetParameter

NAMESPACE_PATTERN = re.compile(r"^d[1-9][0-9]*$")


def resolve_frame_prefix(namespace: str, frame_prefix: str) -> str:
    """Return the effective frame prefix, always ending in '/'."""
    prefix = frame_prefix if frame_prefix else f"{namespace}/"
    if prefix.startswith("/"):
        raise RuntimeError(f"frame_prefix must not start with '/': {prefix!r}")
    return prefix if prefix.endswith("/") else prefix + "/"


def _setup(context, *_args, **_kwargs):
    namespace = LaunchConfiguration("namespace").perform(context)
    if not NAMESPACE_PATTERN.match(namespace):
        raise RuntimeError(
            f"Invalid namespace {namespace!r}: expected d1, d2, ... (regex "
            f"{NAMESPACE_PATTERN.pattern})"
        )
    frame_prefix = resolve_frame_prefix(
        namespace, LaunchConfiguration("frame_prefix").perform(context)
    )
    use_sim_time = LaunchConfiguration("use_sim_time").perform(context).lower()
    if use_sim_time not in ("true", "false"):
        raise RuntimeError(f"use_sim_time must be 'true' or 'false', got {use_sim_time!r}")

    return [
        PushRosNamespace(namespace),
        SetParameter(name="use_sim_time", value=use_sim_time == "true"),
        SetParameter(name="frame_prefix", value=frame_prefix),
        LogInfo(
            msg=[
                f"kestrel_bringup sim stub; namespace=/{namespace} frame_prefix={frame_prefix} "
                f"use_sim_time={use_sim_time} world=",
                LaunchConfiguration("world"),
            ]
        ),
    ]


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "namespace",
                default_value="d1",
                description="Drone namespace (d1, d2, ...). Single-drone setups use d1.",
            ),
            DeclareLaunchArgument(
                "frame_prefix",
                default_value="",
                description="TF frame prefix; empty derives '<namespace>/'.",
            ),
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description="Use the simulation clock (SITL: sim time end to end).",
            ),
            DeclareLaunchArgument(
                "world",
                default_value="warehouse",
                description="Gazebo world name (stub until V1).",
            ),
            OpaqueFunction(function=_setup),
        ]
    )
