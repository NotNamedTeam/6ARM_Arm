#!/usr/bin/env bash
set -eo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
mode="${1:-horizontal}"
case "$mode" in
    horizontal|vertical) ;;
    *) echo "Использование: $0 horizontal|vertical [--headless|--calculate-only]" >&2; exit 2 ;;
esac
source /opt/ros/lyrical/setup.bash
export GZ_PARTITION="gs2_demo_${mode}_${UID}_$$"
export GZ_IP=127.0.0.1
gazebo_options=()
script_options=()
case "${2:-}" in
    --headless) gazebo_options=(-s --headless-rendering) ;;
    --calculate-only)
        gazebo_options=(-s --headless-rendering)
        script_options=(--calculate-only)
        ;;
    "") gazebo_options=(--gui-config "$here/../variants/labeler_n20_15deg_straight/export/gui.config") ;;
    *) echo "Неизвестный параметр: $2" >&2; exit 2 ;;
esac
setsid "$here/open-scene.sh" "$mode" "${gazebo_options[@]}" &
server=$!
trap 'kill -TERM -- "-$server" 2>/dev/null || true' EXIT
python3 "$here/follow-wall.py" "$mode" "${script_options[@]}"
if [[ -z "${2:-}" ]]; then
    wait "$server"
fi
