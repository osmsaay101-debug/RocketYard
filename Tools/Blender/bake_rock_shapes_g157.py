"""
G-157: how far the drawn surface of the four stones with a vein (medium and large, G-43) lies from a point in their middle, in every direction.
The game lays the cracks on it and finds the place a blow has met; the engine only has the hulls, and those stand up to 15 cm before the stone.

Reads  SourceArt/Art/DailyCave/SM_BreakRock_M1/_M2/_L1/_L2.fbx
Writes Source/RocketYard/WorkStations/RockVein.inl (one string per row of directions, two characters a number); run it again when a stone changes

  blender --background --factory-startup --python Tools/Blender/bake_rock_shapes_g157.py
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "SourceArt", "Art", "DailyCave")
OUT = os.path.join(ROOT, "Source", "RocketYard", "WorkStations", "RockVein.inl")
COLS, ROWS = 96, 48                                                                # turns round the stone; rows from LOW degrees up to straight up
LOW, MOST = -45.0, 200.0                                                           # MOST = the longest distance a number can say (cm)
CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+-"
STONES = {"M1": 45.0, "M2": 45.0, "L1": 85.0, "L2": 85.0}                          # height of the middle over the stone's foot (cm)


def way(yaw, up):
    return Vector((math.cos(up) * math.cos(yaw), math.cos(up) * math.sin(yaw), math.sin(up)))


def load(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SM_BreakRock_%s.fbx" % name))
    ob = next(o for o in bpy.data.objects if o.name.startswith("SM_"))
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return BVHTree.FromPolygons([Vector((p.x * 100, -p.y * 100, p.z * 100)) for p in pts], [tuple(f.vertices) for f in ob.data.polygons])   # Unreal gets (x, -y, z)


def table(tree, mid):
    """The outermost surface in every direction"""
    r = np.zeros((ROWS, COLS))
    for i in range(ROWS):
        for k in range(COLS):
            d = way(2 * math.pi * k / COLS, math.radians(LOW + (90 - LOW) * i / (ROWS - 1)))
            hit = tree.ray_cast(mid + d * 400, -d)
            r[i, k] = 400 - hit[3] if hit[0] and hit[3] < 400 else 0
    for i in range(ROWS - 1, -1, -1):                                              # the open underside: as far as the row above
        r[i] = np.where(r[i] > 1, r[i], r[min(i + 1, ROWS - 1)])
    return r


def error(tree, mid, r, rng):
    """Between the numbers: how far is the point the game works out from the drawn stone"""
    far = []
    for _ in range(4000):
        k, i = rng.uniform(0, COLS), rng.uniform(0, ROWS - 1)
        d = way(2 * math.pi * k / COLS, math.radians(LOW + (90 - LOW) * i / (ROWS - 1)))
        k0, i0 = int(k) % COLS, min(int(i), ROWS - 2)
        fk, fi = k - int(k), i - i0
        a = r[i0, k0] * (1 - fk) + r[i0, (k0 + 1) % COLS] * fk
        b = r[i0 + 1, k0] * (1 - fk) + r[i0 + 1, (k0 + 1) % COLS] * fk
        p = mid + d * (a * (1 - fi) + b * fi)
        if p.z > 15:
            far.append(tree.find_nearest(p)[3])
    return np.percentile(far, (50, 90, 98))


def main():
    rng = np.random.default_rng(157)
    text = ["// G-157: written by Tools/Blender/bake_rock_shapes_g157.py, not by hand. The drawn stones M1, M2, L1, L2 as seen from their middle.",
            "static constexpr int32 RockShapeCols = %d;" % COLS, "static constexpr int32 RockShapeRows = %d;" % ROWS,
            "static constexpr float RockShapeLow = %.1ff; // degrees of the first row; the last one looks straight up" % LOW,
            "static constexpr float RockShapeMost = %.1ff; // cm" % MOST,
            "static constexpr float RockShapeMiddle[4] = { %s };" % ", ".join("%.1ff" % z for z in STONES.values()),
            "static const ANSICHAR* const RockShapeRow[4][RockShapeRows] = {"]
    for name, z in STONES.items():
        mid = Vector((0, 0, z))
        tree = load(name)
        r = table(tree, mid)
        n = np.clip(np.round(r / MOST * 4095), 0, 4095).astype(int)
        text.append("\t{ // " + name)
        text += ["\t\t\"%s\"," % "".join(CHARS[v >> 6] + CHARS[v & 63] for v in row) for row in n]
        text.append("\t},")
        print("[VEIN] %s: %.1f..%.1f cm, off the drawn stone by %.2f / %.2f / %.2f cm (half, 90 %%, 98 %% of the places)" % ((name, r.min(), r.max()) + tuple(error(tree, mid, n / 4095 * MOST, rng))))
    text.append("};")
    with open(OUT, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(text) + "\n")
    print("[VEIN] wrote", OUT, os.path.getsize(OUT))


main()
