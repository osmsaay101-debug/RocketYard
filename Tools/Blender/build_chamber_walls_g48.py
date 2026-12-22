"""
G-48: plain rock walls for the crystal chamber, where the diggable walls (ACaveCarvableWall) stood; the chamber's shell is open there.

One wall along both long sides and the back, with a passage (about 5 m wide) to the gate of the rocket silo, and fallen rocks at its foot.
Same surface as the shells of build_mine_g37_rock.py, in the chamber's own space (metres, Blender y = minus Unreal y): it stands on the
chamber's transform. Then: Tools/UE5/import_mine_g37.py import SM_Cave_ChamberWalls, Tools/UE5/remove_dig_walls_g48.py

  blender --background --factory-startup --python Tools/Blender/build_chamber_walls_g48.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_g37_rock as rock  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, noise  # noqa: E402

NAME = "SM_Cave_ChamberWalls"
FLOOR, TOP, STEP = -0.7, 4.9, 1.0                                                   # the ceiling beside the room is at 3.8-4.1, its beam comes down in front of it
# plan of the wall, walked with the room on the left; the passage runs along +y at x 1.7
# (the back wall closes the old gallery behind the timber gate: its crates start at x 10.85)
LEFT = [(-1.0, 12.3), (-0.95, 9.0), (-1.7, 8.25), (-5.0, 8.3), (-9.0, 8.2), (-12.3, 8.2)]
RIGHT = [(-12.3, -8.2), (-8.0, -8.2), (-3.0, -8.35), (3.0, -8.25), (8.0, -8.3), (10.2, -7.9), (10.8, -6.6), (10.35, -3.2), (10.35, 3.2), (10.8, 6.6), (10.2, 7.9), (8.0, 8.3), (5.1, 8.25), (4.35, 9.0), (4.4, 12.3)]
STONES = [((-6.6, -7.7), 0.75), ((-1.2, -7.75), 0.55), ((5.4, -7.6), 0.9), ((9.7, -4.6), 0.7), ((9.9, 1.2), 0.5), ((9.6, 7.2), 0.95), ((6.3, 7.8), 0.6), ((-3.3, 7.8), 0.65), ((-8.6, 7.6), 0.85)]


def walk(path):
    """Points every STEP metres with the direction into the room"""
    pts = [Vector((*p, 0)) for p in path]
    out = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, round((b - a).length / STEP))
        out += [a.lerp(b, i / n) for i in range(n)]
    out.append(pts[-1])
    res = []
    for i, p in enumerate(out):
        d = (out[min(i + 1, len(out) - 1)] - out[max(i - 1, 0)]).normalized()
        res.append((p, Vector((-d.y, d.x, 0))))
    return res


def wall(path):
    """-> (vertices, faces) facing the room: a foot that runs out, bays and spurs, a shoulder under the ceiling"""
    line = walk(path)
    rows = [FLOOR, 0.0, 0.8, 1.7, 2.6, 3.4, 4.1, TOP]
    V, F = [], []
    for k, (p, n) in enumerate(line):
        end = min(1.0, min(k, len(line) - 1 - k) / 2)
        for z in rows:
            t = min(1.0, max(0.0, z / 3.8))
            out = 0.36 * max(0.0, 1 - t * 3.2) ** 1.5 + 0.20 * math.sin(math.pi * max(0.0, t - 0.55) / 0.45)
            bay = 0.42 * noise.noise(Vector((p.x * 0.33, p.y * 0.33, z * 0.18 + 4))) + 0.18 * noise.noise(Vector((p.x * 0.8, p.y * 0.8, z * 0.5)))
            V.append(p + Vector((0, 0, z)) + n * (out + bay) * end)
    m = len(rows)
    for k in range(len(line) - 1):
        for r in range(m - 1):
            a = k * m + r
            F.append([a, a + 1, a + m + 1, a + m])
    return V, F


def stone(at, r, seed):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    vs = []
    for v in bm.verts:
        k = 1 + 0.35 * noise.noise(v.co * 1.4 + Vector((seed * 5, 0, 0)))
        vs.append(Vector((at[0] + v.co.x * r * 1.15 * k, at[1] + v.co.y * r * 0.95 * k, r * 0.35 + v.co.z * r * 0.85 * k)))
    fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return vs, fs


bpy.ops.wm.read_factory_settings(use_empty=True)
parts = [(rock.shell([wall(p)], 0.75, None), "Rock") for p in (LEFT, RIGHT)]
for bm, _ in parts:
    bm.normal_update()
    inside = sum(f.calc_area() * (1 if f.normal.dot(Vector((1.7, 0, 1.5)) - f.calc_center_median()) > 0 else -1) for f in bm.faces)
    print("[WALL] area facing the room minus the rest: %.0f m2" % inside)
parts += [(rock.boulder(*stone(at, r, i + 1), 200, i + 1), "Rock") for i, (at, r) in enumerate(STONES)]
full = bmesh.new()                                                                 # the light at the seams counts the room too
for bm, _ in parts:
    t = bpy.data.meshes.new("t")
    bm.to_mesh(t)
    full.from_mesh(t)
bpy.ops.import_scene.fbx(filepath=os.path.join(rock.OUT, "SM_Cave_CrystalChamber.fbx"))
room = next(o for o in bpy.context.scene.objects if o.type == "MESH")
t = room.data.copy()
t.transform(room.matrix_world)
full.from_mesh(t)
for bm, _ in parts:
    rock.colours(bm, full)
bpy.data.objects.remove(room)
rock.write(rock.to_object(NAME, parts), NAME)
