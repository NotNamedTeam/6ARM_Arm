"""Run a private Gazebo session and keep the control code in the debugger."""
import argparse
import os
from pathlib import Path
import runpy
import signal
import subprocess


def stop_debugging(signum, frame):
    raise SystemExit(128 + signum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["horizontal", "vertical"])
    parser.add_argument("--calculate-only", action="store_true")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    os.environ["GZ_PARTITION"] = f"gs2_vscode_{args.mode}_{os.getpid()}"
    os.environ["GZ_IP"] = "127.0.0.1"
    script = runpy.run_path(str(folder / "follow-wall.py"))
    gui_config = folder.parent / "variants/labeler_n20_15deg_straight/export/gui.config"
    options = (["-s", "--headless-rendering"] if args.calculate_only
               else ["--gui-config", str(gui_config)])
    signal.signal(signal.SIGTERM, stop_debugging)
    scene = subprocess.Popen(
        [str(folder / "open-scene.sh"), args.mode, *options], start_new_session=True)
    try:
        script["run"](args.mode, calculate_only=args.calculate_only)
        if not args.calculate_only:
            scene.wait()
    finally:
        if scene.poll() is None:
            os.killpg(scene.pid, signal.SIGTERM)
            try:
                scene.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(scene.pid, signal.SIGKILL)
                scene.wait()


if __name__ == "__main__":
    main()
