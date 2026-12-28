"""
G-260: where the buoys of the ring round the main island stand. The line of the strait (x = 6150) stays as it is and is the ring's east side;
from its north end the ring follows the coast at the same distance and comes back to its third southern buoy.

  blender --background --factory-startup --python Tools/Blender/buoy_ring_g260.py        -> Tools/UE5/buoy_ring_g260.json (cm, Unreal axes)
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OFF, SPAN, SEA, STEP = 2000.0, 1000.0, 65.0, 100.0                                 # from the shore, one net, the sea's height, the grid
START, END = (6150.0, -8850.0), (6150.0, -16950.0)
PIER = (-10700.0, -9110.0, -7250.0, -6750.0)                                       # the fishing pier stands in the sea

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "SourceArt/Art/MainIsland/Nature/SM_MainIsland_V2.fbx"), axis_forward="X", axis_up="Z")
o = next(o for o in bpy.data.objects if o.type == "MESH")
V = [o.matrix_world @ v.co for v in o.data.vertices]
V = [Vector((v.x * 100, -v.y * 100, v.z * 100)) for v in V]
tree = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in o.data.polygons])
xs, ys = np.arange(-15000, 9001, STEP), np.arange(-20500, 18501, STEP)
land = np.zeros((len(ys), len(xs)), bool)
for j, y in enumerate(ys):
    for i, x in enumerate(xs):
        h = tree.ray_cast(Vector((x, y, 9000)), Vector((0, 0, -1)))[0]
        land[j, i] = h is not None and h.z > SEA - 15
land |= (xs[None, :] > PIER[0]) & (xs[None, :] < PIER[1]) & (ys[:, None] > PIER[2]) & (ys[:, None] < PIER[3])
rim = land & ~(np.roll(land, 1, 0) & np.roll(land, -1, 0) & np.roll(land, 1, 1) & np.roll(land, -1, 1))
jj, ii = np.nonzero(rim)
R = np.stack([xs[ii], ys[jj]], 1)
dist = np.empty(land.shape)
for j, y in enumerate(ys):
    dist[j] = np.sqrt(((xs[:, None] - R[None, :, 0]) ** 2 + (y - R[None, :, 1]) ** 2).min(1))
dist[land] = 0

# the line of equal distance, cell by cell
seg = {}
for j in range(len(ys) - 1):
    for i in range(len(xs) - 1):
        c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        hit = []
        for a, b in zip(c, c[1:] + c[:1]):
            da, db = dist[a[1], a[0]] - OFF, dist[b[1], b[0]] - OFF
            if (da > 0) != (db > 0):
                hit.append((tuple(sorted((a, b))), da / (da - db), a, b))
        if len(hit) == 2:
            for p, q in (hit, hit[::-1]):
                seg.setdefault(p[0], []).append(q[0])
pos = lambda e: (lambda a, b: (lambda t: np.array([xs[a[0]] + (xs[b[0]] - xs[a[0]]) * t, ys[a[1]] + (ys[b[1]] - ys[a[1]]) * t]))((OFF - dist[a[1], a[0]]) / (dist[b[1], b[0]] - dist[a[1], a[0]])))(*e)
loops, left = [], set(seg)
while left:
    e = next(iter(left))
    chain = [e]
    left.discard(e)
    while True:
        n = [q for q in seg[chain[-1]] if q in left]
        if not n:
            break
        chain.append(n[0])
        left.discard(n[0])
    loops.append(np.array([pos(e) for e in chain]))
loop = max(loops, key=len)
for _ in range(3):
    loop = sum(np.roll(loop, k, 0) for k in range(-6, 7)) / 13
if ((loop - np.roll(loop, 1, 0)) @ np.array([[0, -1], [1, 0]]) * loop).sum() == 0:
    raise SystemExit("no loop")
# from the north end of the strait's line, away from the strait
k = int(np.argmin(((loop - START) ** 2).sum(1)))
loop = np.roll(loop, -k, 0)
if loop[40][1] < loop[0][1]:
    loop = np.roll(loop[::-1], 1, 0)
keep, on = [np.array(START)], False
for p in loop:
    if p[0] > 6150.0 and p[1] < -9000:
        break
    on = on or p[1] > START[1] + 1500
    if on:
        keep.append(p)
while keep[-1][0] > END[0] - 900:
    keep.pop()
keep.append(np.array(END))
path = np.array(keep)
d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
n = int(round(d[-1] / SPAN))
P = np.stack([np.interp(np.linspace(0, d[-1], n + 1), d, path[:, a]) for a in (0, 1)], 1)
near = [min(math.dist(q, r) for r in R[::3]) for q in np.concatenate([P[:-1] * (1 - t) + P[1:] * t for t in (0, 0.33, 0.67)])]
print("RING %d spans of %.0f .. %.0f cm, shore %.0f .. %.0f cm away, x %.0f .. %.0f, y %.0f .. %.0f" % (
    n, np.linalg.norm(np.diff(P, axis=0), axis=1).min(), np.linalg.norm(np.diff(P, axis=0), axis=1).max(), min(near), max(near), P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max()))
json.dump([[round(float(x)), round(float(y))] for x, y in P], open(os.path.join(ROOT, "Tools/UE5/buoy_ring_g260.json"), "w"))
