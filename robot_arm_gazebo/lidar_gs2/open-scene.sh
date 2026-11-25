#!/usr/bin/env bash
set -eo pipefail

scene_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
mode="${1:-horizontal}"
case "$mode" in
    horizontal|vertical) shift "$(($# > 0))" ;;
    *) echo "Использование: $0 horizontal|vertical [параметры Gazebo]" >&2; exit 2 ;;
esac

if [[ -f /opt/ros/lyrical/setup.bash ]]; then
    source /opt/ros/lyrical/setup.bash
fi
variant="$scene_dir/../variants/labeler_n20_15deg_straight/export"
export GZ_SIM_RESOURCE_PATH="$variant${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"
export GZ_PARTITION="${GZ_PARTITION:-gs2_${mode}_${UID}_$$}"
exec gz sim -r "$@" "$scene_dir/$mode.sdf"
