#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/lyrical/setup.bash
exec /usr/bin/python3 "$@"
