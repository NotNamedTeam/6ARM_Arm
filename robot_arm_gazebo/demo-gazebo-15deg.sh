#!/usr/bin/env bash
set -euo pipefail

root="$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")"
variant="$root/variants/labeler_n20_15deg_straight"
run_dir="$variant/export"
args=(-r)
case "${1:-}" in
  '') ;;
  --headless) args+=(-s) ;;
  *) printf 'Использование: %s [--headless]\n' "$0" >&2; exit 2 ;;
esac

exec 9>"$run_dir/demo.lock"
if ! flock -n 9; then
  echo 'Демонстрация +15° уже открыта.' >&2
  exit 1
fi
export GZ_PARTITION="robot_arm_straight_demo_${UID}_$$"
setsid "$variant/open_gazebo.sh" "${args[@]}" >"$run_dir/gazebo.log" 2>&1 9>&- &
pid=$!
cleanup() {
  if kill -TERM -- "-$pid" 2>/dev/null; then
    for ((attempt=0; attempt<30; attempt++)); do
      kill -0 -- "-$pid" 2>/dev/null || break
      sleep .1
    done
    kill -KILL -- "-$pid" 2>/dev/null || true
  fi
  wait "$pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo 'Жду загрузки Gazebo. Затем начнётся демонстрация +15°.'
if ! "$variant/sim_control.sh" apply-demo; then
  printf 'Демонстрация прервана. Журнал Gazebo: %s\n' "$run_dir/gazebo.log" >&2
  if [[ "${1:-}" != --headless ]]; then
    echo 'Окно Gazebo останется открытым для проверки.'
    wait "$pid" || true
  fi
  exit 1
fi
if [[ "${1:-}" != --headless ]]; then
  echo 'Цикл завершён. Закрой окно Gazebo, когда закончишь просмотр.'
  wait "$pid"
fi
