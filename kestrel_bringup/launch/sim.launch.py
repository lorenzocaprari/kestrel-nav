"""SITL stub launch. Real nodes land in later milestones."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo
from launch.substitutions import LaunchConfiguration


def generate_launch_description() -> LaunchDescription:
    world = LaunchConfiguration("world")
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "world",
                default_value="warehouse",
                description="Gazebo world name (stub until V1).",
            ),
            LogInfo(msg=["kestrel_bringup sim stub; world=", world]),
        ]
    )
