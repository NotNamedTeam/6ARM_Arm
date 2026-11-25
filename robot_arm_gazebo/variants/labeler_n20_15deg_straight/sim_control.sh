#!/usr/bin/env bash
set -euo pipefail
variant_root="$(cd -- "$(dirname -- "$0")" && pwd)"
unset PYTHONHOME PYTHONPATH LD_LIBRARY_PATH ROS_DISTRO
set +u
source /opt/ros/lyrical/setup.bash
set -u
export GZ_PARTITION="${GZ_PARTITION:-robot_arm_labeler_n20_15deg}"
export GZ_IP=127.0.0.1
export ROBOT_ARM_ROOT="$variant_root"
exec python3 "$variant_root/../../labeler_sim_control.py" "$@"
