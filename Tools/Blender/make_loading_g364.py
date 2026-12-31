"""
G-364: the pictures of the loading screen: the plaster of a cell wall in dim light, and the marks a prisoner counts days with - four upright
scratches and the one across them, each on its own, so that the game can draw them on the wall little by little.

  blender -b --factory-startup --python Tools/Blender/make_loading_g364.py

Writes SourceArt/UI/Loading/T_Loading_{Wall,Marks}.png and Saved/loading_g364.png (all of it together, to look at);
Tools/UE5/import_loading_g364.py brings them into /Game/UI/Loading. The places in T_Loading_Marks are known to UI/RYLoadingScreen.cpp.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_scrap_ui_g154 as ui  # noqa: E402

ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(ROOT, "SourceArt", "UI", "Loading")
WALL = os.path.join(os.environ.get("RY_ART", ROOT), "SourceArt", "Art", "DormIsland", "Textures", "T_DormB_Plaster_%s.png")
W, H = 1920, 1080
AT = (330, 700)                                                             # the corner of the plaster that is seen
K = 2                                                                       # pixels of the marks per unit of a screen 1080 high
UP, ACROSS, STEP = (128, 400), (512, 256), 84                               # room of an upright mark and of the one across, and from mark to mark


def opaque(a):
    return np.concatenate([a, np.ones(a.shape[:2] + (1,))], 2)


def picture(path):
    img = bpy.data.images.load(os.path.abspath(path))
    img.colorspace_settings.name = "Non-Color"
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)[::-1, :, :3].astype(float)


def wall():
    part = lambda a: np.roll(a, (-AT[1], -AT[0]), (0, 1))[:H, :W]
    col, nrm = part(picture(WALL % "BC")), part(picture(WALL % "N")) * 2 - 1
    y, x = np.mgrid[0:H, 0:W].astype(float)
    # a lamp up on the left, near the wall: the plaster's own bumps throw its light about
    dx, dy = (560 - x) / 900, (150 - y) / 900
    dist = np.sqrt(dx * dx + dy * dy + 0.35)
    lit = np.clip((nrm[..., 0] * 1.3 * dx - nrm[..., 1] * 1.3 * dy + nrm[..., 2] * 0.59) / dist, 0, 2)
    fall = np.exp(-(((x - 900) / 900) ** 2 + ((y - 470) / 620) ** 2) * 0.95)
    warm, cold = np.array([1.0, 0.86, 0.66]), np.array([0.30, 0.38, 0.48])
    grey = col.mean(2, keepdims=True)
    col = grey + (col - grey) * 0.8
    out = col * ((lit * fall)[..., None] * warm * 0.56 + cold * 0.13)
    return np.clip(out + (ui.rng.random((H, W, 1)) - 0.5) / 255, 0, 1)      # no steps in the dark


def scratch(w, h, points, wide, seed):
    """One mark, gone over several times with something sharp: a pale furrow, dark where its edge keeps the light out, crumbs beside it"""
    r = np.random.default_rng(seed)
    img = np.zeros((h * K, w * K, 4))
    y, x = np.mgrid[0:h * K, 0:w * K] / K
    p = np.array(points, float)
    t = np.linspace(0, 1, 60)
    seg = t * (len(p) - 1)
    i = np.minimum(seg.astype(int), len(p) - 2)
    line = p[i] + (p[i + 1] - p[i]) * (seg - i)[:, None]
    way = (p[-1] - p[0]) / np.linalg.norm(p[-1] - p[0])
    side = np.array([-way[1], way[0]])
    along = ((x - p[0][0]) * way[0] + (y - p[0][1]) * way[1]) / np.linalg.norm(p[-1] - p[0])
    off = (x - p[0][0]) * side[0] + (y - p[0][1]) * side[1]
    mid = np.interp(along, t, (line - p[0]) @ side)
    rough = ui.noise(h * K, w * K, 3 * K, 3 * K, 3) - 0.5
    deep = np.zeros_like(x)
    for n in range(7):
        a, b = (0, 1) if n < 2 else (max(0, r.uniform(-0.05, 0.25)), min(1, r.uniform(0.7, 1.05)))
        bend = np.interp(along, np.linspace(0, 1, 7), r.normal(0, wide * (0.10 if n < 2 else 0.24), 7)) + (0 if n < 2 else r.uniform(-0.42, 0.42) * wide)
        half = wide * (0.30 if n < 2 else r.uniform(0.08, 0.17)) * np.interp(along, [a, a + 0.06, b - 0.22, b], [0.45, 1, 0.9, 0.15])
        d = np.abs(off - mid - bend) - half + rough * wide * 0.16
        deep = np.maximum(deep, ui.smooth(0.7, -0.7, d) * ((along > a) & (along < b)) * (1 if n < 2 else r.uniform(0.55, 0.9)))
    shift = lambda a, n: np.roll(a, (n, n), (0, 1))
    grain = ui.noise(h * K, w * K, 1.2 * K, 1.2 * K, 2)
    ui.over(img, np.array([0.05, 0.045, 0.04]), np.clip(shift(ui.blur(deep, 1.6 * K), K), 0, 1) * 0.55)    # its shadow in the wall
    ui.over(img, (np.array([0.93, 0.87, 0.74]) * (0.80 + 0.28 * grain[..., None])), deep)
    ui.over(img, np.array([0.30, 0.25, 0.20]), np.clip(deep - shift(deep, 2 * K), 0, 1) * 0.75)            # the edge towards the lamp
    for _ in range(int(26 * np.linalg.norm(p[-1] - p[0]) / 350)):
        c = p[0] + (p[-1] - p[0]) * r.uniform(0, 1) + side * r.normal(0, wide * 0.95)
        ui.over(img, np.array([0.80, 0.74, 0.62]), ui.smooth(0.4, -0.4, np.hypot(x - c[0], y - c[1]) - r.uniform(0.4, 1.5)) * r.uniform(0.35, 0.8))
    return img


def main():
    marks = np.zeros((512 * K, 1024 * K, 4))
    r = np.random.default_rng(364)
    each = []
    for n in range(4):
        j = r.uniform(-7, 7, 5)
        each.append(scratch(UP[0], UP[1], [(66 + j[0], 24 + j[3]), (64 + j[1] * 0.5, 190), (62 + j[2], 376 + j[4])], 13, 40 + n))
        marks[:UP[1] * K, n * UP[0] * K:(n + 1) * UP[0] * K] = each[n]
    each.append(scratch(ACROSS[0], ACROSS[1], [(26, 208), (250, 134), (486, 44)], 14, 50))
    marks[:ACROSS[1] * K, 512 * K:(512 + ACROSS[0]) * K] = each[4]
    known = marks[..., 3:4] > 0.02
    marks[..., :3] = np.where(known, marks[..., :3], [0.8, 0.74, 0.62])
    ui.write_png(os.path.join(OUT, "T_Loading_Marks.png"), marks)

    back = wall()
    ui.write_png(os.path.join(OUT, "T_Loading_Wall.png"), opaque(back))
    look = opaque(back)                    # as the game puts it together
    for n, m in enumerate(each):
        small = m.reshape(m.shape[0] // K, K, m.shape[1] // K, K, 4)
        a = small[..., 3:4].mean((1, 3))
        c = (small[..., :3] * small[..., 3:4]).mean((1, 3)) / np.maximum(a, 1e-6)
        cx, cy = (W / 2 + (n - 1.5) * STEP, H / 2) if n < 4 else (W / 2, H / 2)
        x0, y0 = int(cx - a.shape[1] / 2), int(cy - a.shape[0] / 2)
        box = look[y0:y0 + a.shape[0], x0:x0 + a.shape[1]]
        box[..., :3] = c * 0.80 * a + box[..., :3] * (1 - a)
    ui.write_png(os.path.join(ROOT, "Saved", "loading_g364.png"), opaque(look[..., :3]))
    print("VV loading pictures written")


main()
