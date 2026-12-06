#!/bin/bash
set -e

# ROS setup scripts are not nounset-safe.
set +u
source /opt/ros/jazzy/setup.bash
if [[ -f /opt/px4_ros2/install/setup.bash ]]; then
    source /opt/px4_ros2/install/setup.bash
fi
if [[ -f /opt/PX4-Autopilot/build/px4_sitl_default/rootfs/gz_env.sh ]]; then
    # shellcheck disable=SC1091
    source /opt/PX4-Autopilot/build/px4_sitl_default/rootfs/gz_env.sh
fi
set -u

exec "$@"
