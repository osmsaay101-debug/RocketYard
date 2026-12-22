"""
G-49 (G-48): the rock round the way from the crystal chamber to the rocket.

  SM_Cave_ChamberWalls   the chamber's long walls and its back, where the diggable walls stood; a doorway in the back wall
  SM_Cave_SecretDoor     the piece of the back wall that fills the doorway: closed, only a crack shows (ACaveSecretDoor moves it)
  SM_Cave_SecretPassage  the pocket the door slides into, the winding tunnel and the rock front in the crater (whose floor belongs to the island)
  SM_Cave_MouthCollar    the rock behind the cave's mouth
The last three take the place of SM_Volcano_SecretPassage (plain boxes). Same surface as the shells of build_mine_g37_rock.py.

Everything is drawn in the chamber's space (metres; x = Unreal world y - 7000, y = world x + 1800, z = world z - 120). The walls stand on the
chamber's transform; door and passage are turned by 180 degrees round the doorway: they stand at DOOR with yaw -90.
Then: Tools/UE5/import_mine_g37.py import <names>, Tools/UE5/tidy_mountain_cave_g49.py

  blender --background --factory-startup --python Tools/Blender/build_secret_passage_g49.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_g37_rock as rock  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402

DOOR = 10.35                                                                       # the doorway: world (-1800, 8035, 120)
JAMB, BACK, SLIDE = 0.55, 1.55, 3.30                                               # end of the doorway, back of the pocket (from DOOR), way of the slab to +y
THICK = 0.60
FLOOR, TOP, STEP = -0.7, 4.9, 1.0                                                   # the ceiling beside the room is at 3.8-4.1, its beam comes down in front of it
# plan of the wall, walked with the room on the left
PLAN = [(-12.3, -8.2), (-8.0, -8.2), (-3.0, -8.35), (3.0, -8.25), (8.0, -8.3), (10.2, -7.9), (10.8, -6.6), (DOOR, -2.6), (DOOR, 2.6), (10.8, 6.6), (10.2, 7.9), (8.0, 8.3),
        (3.0, 8.2), (-1.5, 8.4), (-5.0, 8.3), (-9.0, 8.2), (-12.3, 8.2)]
STONES = [((-6.6, -7.7), 0.75), ((-1.2, -7.75), 0.55), ((5.4, -7.6), 0.9), ((9.7, -5.2), 0.7), ((9.6, 7.2), 0.95), ((9.8, 4.9), 0.5), ((5.6, 7.7), 0.7), ((1.9, 7.8), 0.95), ((0.4, 7.9), 0.5),
          ((-3.3, 7.8), 0.65), ((-8.6, 7.6), 0.85)]
# outlines in the wall's plane (y, z), convex, against the clock seen from +x
GATE = [(-1.42, -0.7), (1.46, -0.7), (1.60, 1.75), (0.95, 3.02), (-0.75, 3.16), (-1.58, 2.05)]
ARCH = [(-1.30, 0.03), (1.30, 0.03), (1.44, 1.3), (1.20, 2.40), (0.55, 2.98), (-0.50, 3.05), (-1.15, 2.45), (-1.42, 1.3)]
END = DOOR + BACK
WAY = [(END, 0.0), (END + 1.5, 0.15), (15.2, 1.25), (17.2, 1.05), (18.8, -0.55), (20.4, -1.05), (22.35, -0.60)]    # middle of the tunnel (x, y); nobody sees through it
CRATER = (30.0, 0.0)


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
    """-> (vertices, faces) facing the room: a foot that runs out, bays and spurs, a shoulder under the ceiling; flat round the door"""
    line = walk(path)
    rows = [FLOOR, 0.0, 0.8, 1.7, 2.6, 3.4, 4.1, TOP]
    V, F = [], []
    for k, (p, n) in enumerate(line):
        end = min(1.0, min(k, len(line) - 1 - k) / 2)
        if p.x > 9.5:
            end *= min(1.0, max(0.0, (abs(p.y) - 2.0) / 1.8))
        for z in rows:
            t = min(1.0, max(0.0, z / 3.8))
            out = 0.36 * max(0.0, 1 - t * 3.2) ** 1.5 + 0.20 * math.sin(math.pi * max(0.0, t - 0.55) / 0.45)
            bay = 0.42 * noise.noise(Vector((p.x * 0.33, p.y * 0.33, z * 0.18 + 4))) + 0.18 * noise.noise(Vector((p.x * 0.8, p.y * 0.8, z * 0.5)))
            V.append(p + Vector((0, 0, z)) + n * (out + bay) * end)
    return V, grid(len(line), len(rows), flip=True)


def grid(a, b, flip=False):
    """faces of a x b points numbered row by row"""
    F = []
    for i in range(a - 1):
        for j in range(b - 1):
            q = [i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1]
            F.append(q[::-1] if flip else q)
    return F


def panel(x, y0, y1, z0, z1, front):
    """An upright sheet at x; front = -1 looks to -x, 1 to +x"""
    ny, nz = max(2, round((y1 - y0) / 0.9) + 1), max(2, round((z1 - z0) / 0.9) + 1)
    V = [Vector((x, y0 + (y1 - y0) * i / (ny - 1), z0 + (z1 - z0) * j / (nz - 1))) for i in range(ny) for j in range(nz)]
    return V, grid(ny, nz, flip=front < 0)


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


def cut(bm, outline, y0=0.0, near=9.5):
    """Cuts the sheet along the outline -> the faces inside it"""
    for (ya, za), (yb, zb) in zip(outline, outline[1:] + outline[:1]):
        n = Vector((0, zb - za, -(yb - ya))).normalized()
        ys, zs = [p[0] + y0 for p in outline], [p[1] for p in outline]
        geom = [f for f in bm.faces if any(v.co.x > near and min(ys) - 1.2 < v.co.y < max(ys) + 1.2 and min(zs) - 1.2 < v.co.z < max(zs) + 1.2 for v in f.verts)]
        geom += list({e for f in geom for e in f.edges}) + list({v for f in geom for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=Vector((0, ya + y0, za)), plane_no=n)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

    def inside(f):
        c = f.calc_center_median()
        return c.x > near and all((zb - za) * (c.y - y0 - ya) - (yb - ya) * (c.z - za) < 0 for (ya, za), (yb, zb) in zip(outline, outline[1:] + outline[:1]))
    return [f for f in bm.faces if inside(f)]


def rim_quads(bm, edges, to, centre, inward):
    """A band from the edges to their moved copies; looks at the centre line (inward) or away from it"""
    new = {}
    floor = bm.verts.layers.float.get("floor")
    for v in {v for e in edges for v in e.verts}:
        w = bm.verts.new(to(v.co))
        if floor:
            w[floor] = 0.0
        new[v] = w
    out = []
    for e in edges:
        a, b = e.verts
        f = bm.faces.new((a, b, new[b], new[a]))
        f.normal_update()
        c = f.calc_center_median()
        if (f.normal.dot(Vector((0, centre[0] - c.y, centre[1] - c.z))) > 0) != inward:
            f.normal_flip()
        out.append(f)
    return new, out


def ring(outline, step=0.42):
    pts = []
    for (ya, za), (yb, zb) in zip(outline, outline[1:] + outline[:1]):
        n = max(1, round(math.hypot(yb - ya, zb - za) / step))
        pts += [(ya + (yb - ya) * i / n, za + (zb - za) * i / n) for i in range(n)]
    return pts


def tunnel():
    pts = [Vector((*p, 0)) for p in [(WAY[0][0] - 0.07, WAY[0][1])] + WAY[1:-1] + [(WAY[-1][0] + 0.07, WAY[-1][1])]]
    fine = []
    for i in range(len(pts) - 1):                                                  # a smooth line through the points
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        for k in range(5):
            t = k / 5
            fine.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    fine.append(pts[-1])
    shape = ring(ARCH)
    V = []
    for i, p in enumerate(fine):
        d = Vector((1, 0, 0)) if i in (0, len(fine) - 1) else (fine[i + 1] - fine[i - 1]).normalized()
        side = Vector((-d.y, d.x, 0))
        k = min(1.0, min(i, len(fine) - 1 - i) / 3)
        for y, z in shape:
            grow = 1 + k * 0.10 * noise.noise(Vector((p.x * 0.5, y * 0.6, z * 0.6)))
            V.append(p + side * (y * grow) + Vector((0, 0, z if z < 0.1 else z * grow)))
    n = len(shape)
    F = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j][::-1] for i in range(len(fine) - 1) for j in range(n)]
    return V, F


def seat(bm, x, outline, y0=0.0, soft=1.0):
    """Presses a sheet flat to x round the hole, so that the tunnel's end meets its edge"""
    pts = [Vector((0, y + y0, z)) for y, z in ring(outline, 0.1)]
    for v in bm.verts:
        d = min((Vector((0, v.co.y, v.co.z)) - q).length for q in pts)
        k = min(1.0, max(0.0, (d - 0.12) / soft))
        v.co.x = x + (v.co.x - x) * k * k * (3 - 2 * k)


def facing(bm, look, name):
    """share of the area that looks where it should"""
    bm.normal_update()
    good = tot = 0.0
    for f in bm.faces:
        a = f.calc_area()
        tot += a
        good += a if f.normal.dot(look(f.calc_center_median()) - f.calc_center_median()) > 0 else 0
    print("[WAY] %s: %d faces, %.0f%% of the area looks the right way" % (name, len(bm.faces), 100 * good / tot))


def turned(bm):
    """from the chamber's space to the door's"""
    bm.transform(Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-DOOR, 0, 0)))
    return bm


bpy.ops.wm.read_factory_settings(use_empty=True)
room = Vector((0, 0, 1.5))
walls = rock.shell([wall(PLAN)], 0.75, None)
gate = cut(walls, GATE)
facing(walls, lambda c: room, "walls")
print("[WAY] door: %d faces, x %.2f..%.2f" % (len(gate), min(v.co.x for f in gate for v in f.verts), max(v.co.x for f in gate for v in f.verts)))

# the slab: the cut piece, 1.2 cm smaller all round, with sides and a back
mid = (0.0, 1.25)
slab = bmesh.new()
lay = slab.verts.layers.float.new("floor")
copy = {v: slab.verts.new(v.co) for v in {v for f in gate for v in f.verts}}
for f in gate:
    slab.faces.new([copy[v] for v in f.verts])
for v in slab.verts:
    v.co.y, v.co.z = mid[0] + (v.co.y - mid[0]) * 0.992, mid[1] + (v.co.z - mid[1]) * 0.994
front, edges = slab.faces[:], [e for e in slab.edges if e.is_boundary]


def behind(c):
    return Vector((DOOR + THICK + 0.06 * noise.noise(Vector((c.y * 1.7, c.z * 1.7, 3))), c.y, c.z))


new, _ = rim_quads(slab, edges, behind, mid, False)
for v in {v for f in front for v in f.verts} - set(new):
    new[v] = slab.verts.new(behind(v.co))
for f in front:
    slab.faces.new([new[v] for v in reversed(f.verts)])
long = [e for e in slab.edges if e.calc_length() > 0.5 and not all(v.co.x < DOOR + 0.4 for v in e.verts)]
bmesh.ops.subdivide_edges(slab, edges=long, cuts=1)
bmesh.ops.triangulate(slab, faces=slab.faces[:])
slab.normal_update()
print("[WAY] slab open edges: %d, volume %.1f m3" % (sum(e.is_boundary for e in slab.edges), slab.calc_volume(signed=True)))

# the doorway through the wall
rim = [e for f in gate for e in f.edges if any(g not in set(gate) for g in e.link_faces) or e.is_boundary]
bmesh.ops.delete(walls, geom=gate, context="FACES_KEEP_BOUNDARY")
rim = [e for e in rim if e.is_valid]
rim_quads(walls, rim, lambda c: Vector((DOOR + JAMB, c.y, c.z)), mid, True)

# pocket, tunnel, front in the crater
a, b, y0, y1, top = DOOR + JAMB, END, -2.1, 1.62 + SLIDE + 0.25, 3.55
near = rock.shell([panel(a, y0, y1, FLOOR, top, 1)], 0.9, None)
bmesh.ops.delete(near, geom=cut(near, GATE), context="FACES")
for v in near.verts:
    v.co.x = a
far = rock.shell([panel(b, y0, y1, FLOOR, top, -1)], 0.7, None)
bmesh.ops.delete(far, geom=cut(far, ARCH), context="FACES")
for v in far.verts:                                                                # never into the slab's way
    v.co.x = max(v.co.x, b)
seat(far, b, ARCH)
box = bmesh.new()
for q in (((a, y0, top), (b, y0, top), (b, y1, top), (a, y1, top)), ((a, y0, FLOOR), (b, y0, FLOOR), (b, y0, top), (a, y0, top)), ((a, y1, FLOOR), (a, y1, top), (b, y1, top), (b, y1, FLOOR)),
          ((a, y0, 0.02), (a, y1, 0.02), (b, y1, 0.02), (b, y0, 0.02))):
    f = box.faces.new([box.verts.new(p) for p in q])
    f.normal_update()
    if f.normal.dot(Vector(((a + b) / 2, (y0 + y1) / 2, 1.4)) - f.calc_center_median()) < 0:
        f.normal_flip()
way = rock.shell([tunnel()], 0.45, None)                                              # its ends reach 7 cm through the sheets
line = [Vector((*p, 1.5)) for p in WAY]
facing(way, lambda c: min((p.lerp(q, k / 6) for p, q in zip(line, line[1:]) for k in range(7)), key=lambda s: (s - c).length), "tunnel")
last = WAY[-1]
face = rock.shell([panel(last[0], -4.3, 4.3, FLOOR, 7.6, 1)], 0.7, None)
bmesh.ops.delete(face, geom=cut(face, ARCH, y0=last[1]), context="FACES")
seat(face, last[0], ARCH, y0=last[1])
for v in face.verts:                                                               # stands clear of the crater's own rock (up to x 22.1), its rim runs back into it
    rim = min(1.0, max(0.0, (abs(v.co.y) - 3.5) / 0.8, (v.co.z - FLOOR - 6.5) / 1.1))
    v.co.x = max(v.co.x, last[0] - 0.05) - 1.1 * rim * rim
facing(face, lambda c: Vector((*CRATER, 3)), "front in the crater")

# the mouth of the cave, in its own space: x = world y - 480, y = world x + 1800, z = world z - 540
collar = []
for x0, x1, ya, yb, za, zb in ((-2.1, 2.1, -5.4, -3.2, -0.4, 5.8), (-2.1, 2.1, 3.2, 5.4, -0.4, 5.8), (-2.4, 2.4, -4.9, 4.9, 3.8, 7.8)):
    P = [Vector((x, y, z)) for x in (x0, x1) for y in (ya, yb) for z in (za, zb)]
    Q = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    collar.append((P, Q))
mouth = [rock.shell([c], 0.8, None) for c in collar]
for m, (P, _) in zip(mouth, collar):
    c0 = sum(P, Vector()) / 8
    facing(m, lambda c, c0=c0: c + (c - c0), "collar")

stones = [rock.boulder(*stone(at, r, i + 1), 200, i + 1) for i, (at, r) in enumerate(STONES)]
full = bmesh.new()                                                                 # the light at the seams counts everything that stands there
bpy.ops.import_scene.fbx(filepath=os.path.join(rock.OUT, "SM_Cave_CrystalChamber.fbx"))
old = next(o for o in bpy.context.scene.objects if o.type == "MESH")
t = old.data.copy()
t.transform(old.matrix_world)
full.from_mesh(t)
bpy.data.objects.remove(old)
for bm in [walls, near, far, box, way, face] + stones:
    t = bpy.data.meshes.new("t")
    bm.to_mesh(t)
    full.from_mesh(t)
for bm in [walls, near, far, box, way, face] + stones:
    rock.colours(bm, full)
rock.colours(slab, full)
for m in mouth:
    rock.colours(m, m)


def out(name, parts):
    ob = rock.to_object(name, [(p, "Rock") for p in parts])
    rock.write(ob, name)
    bpy.data.objects.remove(ob)


out("SM_Cave_ChamberWalls", [walls] + stones)
out("SM_Cave_SecretDoor", [turned(slab)])
out("SM_Cave_SecretPassage", [turned(p) for p in (near, far, box, way, face)])
out("SM_Cave_MouthCollar", mouth)
