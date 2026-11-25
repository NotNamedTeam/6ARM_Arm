"""Estimate a carton face from a Gazebo scan and demonstrate surface following."""
import argparse
import math
import os
from pathlib import Path
import sys
from threading import Event
import time
import xml.etree.ElementTree as ET

import numpy as np
from gz.msgs.entity_factory_pb2 import EntityFactory
from gz.msgs.laserscan_pb2 import LaserScan

project = Path(__file__).resolve().parents[1]
variant = project / "variants/labeler_n20_15deg_straight"
os.environ["ROBOT_ARM_ROOT"] = str(variant)
sys.path.insert(0, str(project))
import sim_control
from labeler_sim_control import (
    FOREARM_MM, ROLLER_FRONT_Y_MM, SHOULDER_Z_MM, UPPER_ARM_MM, WRIST_TO_ROLLER_Z_MM,
)

AXES = ("base_yaw_joint", "shoulder_joint", "elbow_joint", "wrist_pitch_joint", "wrist_roll_joint")
STROKE = 20.0
NEAR = 1.5
FAR = 8.0


def detect_wall(node, mode):
    event, messages = Event(), []

    def receive(message):
        if not event.is_set():
            messages.append(message)
            event.set()

    if not node.subscribe(LaserScan, "/gs2/scan", receive):
        raise RuntimeError("Не удалось подписаться на /gs2/scan")
    try:
        if not event.wait(15):
            raise RuntimeError("Не получен скан GS2")
        scan = messages[0]
    finally:
        node.unsubscribe("/gs2/scan")
    r = np.asarray(scan.ranges)
    a = scan.angle_min + scan.angle_step * np.arange(len(r))
    good = np.isfinite(r) & (r >= scan.range_min) & (r < scan.range_max)
    local = r[good, None] * np.column_stack(
        (np.cos(a[good]), np.sin(a[good]), np.zeros(good.sum())))
    p, q = scan.world_pose.position, scan.world_pose.orientation
    vec = np.array([q.x, q.y, q.z])
    cross = np.cross(vec, local)
    x, y, z = (1000 * (local + 2*np.cross(vec, cross) + 2*q.w*cross + [p.x, p.y, p.z])).T
    if mode == "horizontal":
        axis, gate = x, abs(x) < 100
    else:
        axis, gate = z, (z > 192) & (z < 428)
    gate &= (y > 55) & (y < 168)
    axis, y = axis[gate], y[gate]
    # Fit the dominant line, ignoring points reflected from edges or the stand.
    best = np.array([], dtype=int)
    for i in range(0, len(y), 4):
        for j in range(i+1, len(y), 4):
            width = axis[j]-axis[i]
            if abs(width) < 22:
                continue
            slope = (y[j]-y[i])/width
            inliers = np.flatnonzero(abs(y-y[i]-slope*(axis-axis[i])) < 1)
            if len(inliers) > len(best):
                best = inliers
    if len(best) < 20 or np.ptp(axis[best]) < 35:
        raise RuntimeError("На грани коробки недостаточно точек")
    slope, intercept = np.polyfit(axis[best], y[best], 1)
    return float(slope), float(intercept), len(best)


def rotation(angle, axis):
    c, s = math.cos(angle), math.sin(angle)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def forward(angles):
    q1, q2, q3, q4, q5 = (angles[name] for name in AXES)
    base = rotation(q1, "z")
    shoulder = base @ rotation(q2, "x")
    elbow = shoulder @ rotation(q3, "x")
    wrist = elbow @ rotation(q4, "x")
    head = wrist @ rotation(q5, "z")
    wrist_to_roll = 68.65
    point = (np.array([0, 0, SHOULDER_Z_MM]) + shoulder[:, 2]*UPPER_ARM_MM
             + elbow[:, 2]*FOREARM_MM + wrist[:, 2]*wrist_to_roll
             + head @ [0, ROLLER_FRONT_Y_MM, WRIST_TO_ROLLER_Z_MM-wrist_to_roll])
    transform = np.eye(4)
    transform[:3, :3], transform[:3, 3] = head, point
    return base, rotation(q2+q3+q4, "x"), transform


def select_motion(mode, slope, intercept, model):
    yaw, pitch = (math.atan(slope), 0.0) if mode == "horizontal" else (0.0, -math.atan(slope))
    c, s = math.cos(pitch), math.sin(pitch)
    normal = rotation(yaw, "z") @ [0, c, s]
    distance = intercept * math.cos(yaw) * c
    limits = {
        name: [float(model.findtext(f".//joint[@name='{name}']/axis/limit/{key}"))
               for key in ("lower", "upper")]
        for name in AXES
    }

    def point(height, stroke, gap):
        return (distance-height*s)/c + stroke*s-gap*c, height-stroke*c-gap*s

    def solve(height, stroke, gap):
        y, z = point(height, stroke, gap)
        u = y - ROLLER_FRONT_Y_MM*c + WRIST_TO_ROLLER_Z_MM*s
        v = z - SHOULDER_Z_MM - ROLLER_FRONT_Y_MM*s - WRIST_TO_ROLLER_Z_MM*c
        cos_elbow = (u*u + v*v - UPPER_ARM_MM**2 - FOREARM_MM**2)/(2*UPPER_ARM_MM*FOREARM_MM)
        if not -1 < cos_elbow < 1:
            raise ValueError("Вне досягаемости")
        elbow = math.acos(cos_elbow)
        shoulder = -math.atan2(u, v) - math.atan2(FOREARM_MM*math.sin(elbow),
                                                  UPPER_ARM_MM+FOREARM_MM*math.cos(elbow))
        positions = (yaw, shoulder, elbow, pitch-shoulder-elbow, 0.0)
        if any(not low-1e-8 <= pos <= high for pos, (low, high) in zip(positions, limits.values())):
            raise ValueError("Ограничение сустава")
        return dict(zip(AXES, positions))

    for height in range(295, 254, -1):
        try:
            for step in range(21):
                solve(height, step, NEAR)
            solve(height, 0, FAR)
            solve(height, STROKE, FAR)
        except ValueError:
            continue
        return (yaw, pitch, normal, distance, lambda step, gap: solve(height, step, gap),
                lambda step, gap: point(height, step, gap))
    raise RuntimeError("Проход на 20 мм недостижим при измеренной ориентации")


def show_matrices(title, angles, *, parts=False):
    rz, rx, transform = forward(angles)
    print(f"\n{title}. Углы суставов, °: " +
          ", ".join(f"{math.degrees(angles[name]):.2f}" for name in AXES), flush=True)
    with np.printoptions(precision=4, suppress=True, floatmode="fixed"):
        if parts:
            print("Rz — поворот основания:\n", rz)
            print("Rx — суммарный наклон головки:\n", rx)
        print("T — ориентация и XYZ ролика (мм):\n", transform, flush=True)


def actual(arm):
    with arm.lock:
        return {axis: arm.states[axis]["position"] for axis in AXES}


def run(mode, *, calculate_only=False):
    sim_control.WORLD = f"/world/gs2_{mode}"
    arm = sim_control.Arm()
    try:
        arm.wait_ready(timeout=25)
        slope, intercept, n = detect_wall(arm.node, mode)
        model = ET.parse(variant / "export/robot_arm_freecad/model.sdf")
        yaw, pitch, normal, distance, target, point = select_motion(mode, slope, intercept, model)
        print(f"GS2: {n} точек; разворот {math.degrees(yaw):.2f}°, наклон "
              f"{math.degrees(pitch):.2f}°, расстояние до плоскости {distance:.2f} мм.", flush=True)
        show_matrices("Расчёт для верха этикетки", target(0, NEAR), parts=True)
        show_matrices("Расчёт для низа этикетки", target(STROKE, NEAR))
        if calculate_only:
            return
        arm.move("Подвод с ориентацией по скану", target(0, FAR))
        arm.move("Подход ролика к грани", target(0, NEAR))
        show_matrices("По обратной связи после подвода", actual(arm))
        errors = []
        start = time.monotonic()
        while True:
            fraction = min((time.monotonic()-start)/7, 1)
            step = STROKE*fraction*fraction*(3-2*fraction)
            for name, angle in target(step, NEAR).items():
                arm.publish(name, angle)
            tip = forward(actual(arm))[2][:3, 3]
            errors.append(abs(distance - normal @ tip - NEAR))
            if fraction >= 1:
                break
            time.sleep(.04)
        arm.settle(target(STROKE, NEAR))
        show_matrices("По обратной связи в конце прохода", actual(arm))
        max_error = max(errors)
        if max_error > 3.0:
            raise RuntimeError(f"Отклонение от заданного зазора: {max_error:.2f} мм")
        label = ET.parse(variant / "export/applied_label.sdf").getroot()
        y, z = point(STROKE/2, .4)
        x, y = -y*math.sin(yaw), y*math.cos(yaw)
        label.find("model/link/pose").text = f"{x/1000} {y/1000} {z/1000} {pitch} 0 {yaw}"
        arm.service("/create/blocking", EntityFactory(sdf=ET.tostring(label, encoding="unicode")))
        print(f"Проход 20 мм. Максимальная ошибка по нормали {max_error:.2f} мм.", flush=True)
        arm.move("Отвод от грани", target(STROKE, FAR))
        home = dict.fromkeys(AXES, 0.0)
        arm.move("Возврат в исходную позу", home,
                 wait_for_pose=lambda: arm.settle(home, timeout=45, angle_tolerance_deg=1.5))
    finally:
        arm.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["horizontal", "vertical"])
    parser.add_argument("--calculate-only", action="store_true")
    args = parser.parse_args()
    run(args.mode, calculate_only=args.calculate_only)
