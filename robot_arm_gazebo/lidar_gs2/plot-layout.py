from pathlib import Path
import math
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon
import numpy as np

dest = Path(__file__).resolve().parent
blue = "#146485"
orange = "#ac5d2a"
green = "#00775e"
s, c = math.sin(math.radians(8)), math.cos(math.radians(8))
rot = np.array([[c, -s], [s, c]])
fig, (h, v) = plt.subplots(1, 2, figsize=(10.6, 5.1), layout="constrained")


def draw(ax, carton, sensor, face_points, nominal, title):
    ax.add_patch(Polygon(carton, facecolor="#f9ecda", edgecolor=orange, lw=1.6))
    ax.plot(*nominal.T, "--", color="#6c7478", lw=1.3)
    rays = np.vstack([face_points, [np.nan, np.nan]]).reshape(-1, 2)
    for point in rays[:-1:2]:
        ax.plot([sensor[0], point[0]], [sensor[1], point[1]], color=blue, alpha=.27, lw=1)
    ax.scatter(*face_points.T, color=blue, s=17, zorder=4)
    ax.scatter(*sensor, color=blue, marker="s", s=45, zorder=5)
    ax.annotate("GS2", sensor, xytext=(12, 7), textcoords="offset points",
                color=blue, fontsize=11, weight="bold")
    ax.set_title(title, fontsize=12, loc="left", weight="bold")
    ax.set_aspect("equal")
    ax.grid(color="#e6eaed", alpha=.75)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)


base = np.array([[-125,-75],[125,-75],[125,75],[-125,75]])
carton_h = base @ rot.T + [0,185]
face_h = np.column_stack((np.linspace(-45,120,24), np.full(24,-75))) @ rot.T + [0,185]
h.add_patch(Circle((0, 0), 51, facecolor="#e7edf0", edgecolor="#8999a1"))
h.text(-46,-25,"Основание", fontsize=9, color="#475762")
draw(h, carton_h, (75,12), face_h, np.array([[-125,95],[125,95]]), "Горизонтально · разворот основания")
n = np.array([-s,c])
h.annotate("", xy=n*102, xytext=n*46, arrowprops={"arrowstyle":"->","color":green,"lw":2.2})
h.text(-110,210,"Сдвиг 15 мм\nи разворот 8°", fontsize=10, color=orange)
h.set(xlim=(-150,159), ylim=(-57,279), xlabel="X поперёк основания, мм", ylabel="Y к коробке, мм")

base = np.array([[-75,-150],[75,-150],[75,150],[-75,150]])
carton_v = base @ rot.T + [160,320]
face_v = np.column_stack((np.full(28,-75), np.linspace(-133,101,28))) @ rot.T + [160,320]
v.plot([0,0,12],[70,230,230], color="#607282", lw=2.7)
draw(v, carton_v, (12,230), face_v, np.array([[95,170],[95,470]]), "Вертикально · наклон головки")
p = np.array([86.3,294.8])
v.annotate("", xy=p+[20*s,-20*c], xytext=p,
           arrowprops={"arrowstyle":"->","color":green,"lw":2.5})
v.annotate("Проход ролика", xy=p, xytext=(6,327), color=green, fontsize=9,
           arrowprops={"arrowstyle":"-","color":green})
v.text(120,350,"Наклон 8°", fontsize=10, color=orange)
v.set(xlim=(-28,281), ylim=(100,493), xlabel="Y к коробке, мм", ylabel="Высота Z, мм")

fig.suptitle("Как GS2 задаёт направление аппликатора", fontsize=16, fontweight="bold")
fig.supxlabel("Синие лучи — схема сканирования   ·   Серый штрих — исходная грань   ·   Зелёная стрелка — движение", fontsize=9)
fig.savefig(dest / "gs2-orientations.png", dpi=170, facecolor="white")
