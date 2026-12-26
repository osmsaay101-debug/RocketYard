"""
G-192: takes the net out of SM_Dorm_Goal, so that the game can move it (UGoalNetComponent).

  blender --background --factory-startup --python Tools/Blender/split_goal_net_g192.py -- [picture.png]

From SourceArt/Art/DormIsland/SM_Dorm_Goal.fbx of build_dorm_fields_g27.py ("goal"; run that first if the model ever changes) it writes
  SM_Dorm_Goal.fbx      posts, bar, stays, weights and the ties, with the hulls of these only
  SM_Dorm_GoalNet.fbx   the cords. UV 0 is still the goal's baked sheet, UV 1 says where on the moving net a vertex hangs. Its hulls stop bodies only and stand a
                        little behind the cords, so whoever leans on the net pushes it out
  Source/RocketYard/Sports/GoalNetNodes.inl   the knots at rest, for the game
The moving net is a sheet of 29 x 23 knots over the top and the back and one of 8 x 20 on each side: the same knots the model was built from.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
W, H, R, D, PI = 1.75, 2.25, 0.04, 1.0, math.pi                                  # GOAL in build_dorm_fields_g27.py
NX, NV, CS, ROWS = 28, 22, 7, 19
TEX = (48, 24)                                                                   # the texture the game writes the knots' ways into; the sides begin at column 30 and 39
SIDE_COLUMN = {-1: 30, 1: 39}
GIVE, THICK = 0.10, 0.05
THICKER = 0.0016                                                                 # the cords had half a pixel at ten metres: one could not see them move


def knots():
    """build_goal() line by line, with the same random numbers. (sheet, i, j) -> place; sheet 0 = top and back, -1 / 1 = the sides"""
    rnd = random.Random(2)
    path = [Vector((0, 0.034, H - 0.012)), Vector((0, 0.30, H - 0.024)), Vector((0, 0.575, H - 0.06)), Vector((0, 0.68, H - 0.15)), Vector((0, 0.727, H - 0.34)), Vector((0, 0.852, 1.15)), Vector((0, 0.967, 0.34)), Vector((0, D + 0.012, 0.045))]
    cum = [0.0]
    for p, q in zip(path, path[1:]):
        cum.append(cum[-1] + (q - p).length)

    def on_path(v):
        s = v * cum[-1]
        k = max(i for i in range(len(path) - 1) if cum[i] <= s + 1e-9)
        return path[k].lerp(path[k + 1], (s - cum[k]) / (cum[k + 1] - cum[k]))

    out = {}
    for i in range(NX + 1):
        for j in range(NV + 1):
            u, v = i / NX, j / NV
            p = on_path(v)
            s = math.sin(PI * u) ** 0.7 if 0 < i < NX else 0.0
            top = math.exp(-((v - 0.20) / 0.12) ** 2)
            mid = math.sin(PI * min(1, max(0, (v - 0.12) / 0.88)))
            p = Vector(((2 * u - 1) * (W - 0.004), p.y, p.z))
            p.z -= s * (0.13 * top + 0.025) + 0.03 * abs(math.sin(u * NX / 3.5 * PI)) * max(0, 1 - 7 * v)
            p.y += s * mid * (0.035 * math.sin(5 * u + 1) - 0.05 * math.sin(2.5 * PI * v)) - 0.02 * s * top
            if v > 0.8:
                loose = math.exp(-((u - 0.66) / 0.13) ** 2) * (v - 0.8) / 0.2
                p.z += 0.10 * loose
                p.y -= 0.17 * loose
            p += Vector((rnd.uniform(-0.011, 0.011), rnd.uniform(-0.006, 0.006) * (0 < j < NV), rnd.uniform(-0.011, 0.011) * (0 < j < NV)))
            p.y = min(p.y, D + 0.025)
            out[0, i, j] = p
    main = dict(out)
    holes = [((7.6, 8.2), (2.3, 2.6)), ((18.5, 13.5), (1.6, 2.2)), ((14.5, 5.0), (1.0, 1.2))]
    gone = lambda k: any(math.hypot((k[0] - c[0]) / r[0], (k[1] - c[1]) / r[1]) < 1 for c, r in holes)
    lines = [[(i, j) for j in range(NV + 1)] for i in range(NX + 1)] + [[(i, j) for i in range(NX + 1)] for j in range(NV + 1)]
    for (p, q) in [(p, q) for L in lines for p, q in zip(L, L[1:])]:             # the frayed ends: only their random numbers count here
        if gone(p) != gone(q) and rnd.random() < 0.8:
            [rnd.uniform(0, 1) for _ in range(4)]
    for s in (-1, 1):
        for j in range(ROWS + 1):
            z = 0.045 + (H - 0.10) * j / ROWS
            k = next((i for i in range(1, len(path)) if path[i].z <= z), len(path) - 1)
            p, q = path[k - 1], path[k]
            ym = p.y + (q.y - p.y) * min(1, max(0, (p.z - z) / max(p.z - q.z, 1e-6)))
            for i in range(CS + 1):
                w = i / CS
                bulge = 0.03 * math.sin(PI * w) * math.sin(PI * j / ROWS) * (1 + 0.4 * math.sin(j))
                out[s, i, j] = Vector((s * (W + bulge) + rnd.uniform(-0.004, 0.004), 0.03 + (ym - 0.03) * w + rnd.uniform(-0.007, 0.007) * (0 < i < CS), z - 0.025 * math.sin(PI * w) + rnd.uniform(-0.008, 0.008)))
    return out


def tied(k):
    s, i, j = k
    if s:
        return i in (0, CS) or j in (0, ROWS)
    return i in (0, NX) or j == 0 or (j == NV and abs(i / NX - 0.66) > 0.13)     # there it is torn off the ground bar


def cells(nodes):
    for (s, i, j) in nodes:
        q = [(s, i, j), (s, i + 1, j), (s, i + 1, j + 1), (s, i, j + 1)]
        if all(k in nodes for k in q):
            yield (s, i, j), [nodes[k] for k in q]


def on_cell(p, c):
    """Where on the bent square p lies, by Newton's steps: (a, b, how far from it)"""
    A, B, C, E = c
    a = b = 0.5
    for _ in range(8):
        f = A * (1 - a) * (1 - b) + B * a * (1 - b) + C * a * b + E * (1 - a) * b - p
        da, db = (B - A) * (1 - b) + (C - E) * b, (E - A) * (1 - a) + (C - B) * a
        m00, m01, m11, r0, r1 = da.dot(da), da.dot(db), db.dot(db), -da.dot(f), -db.dot(f)
        det = m00 * m11 - m01 * m01
        if abs(det) < 1e-12:
            break
        a, b = min(1, max(0, a + (r0 * m11 - r1 * m01) / det)), min(1, max(0, b + (r1 * m00 - r0 * m01) / det))
    return a, b, (A * (1 - a) * (1 - b) + B * a * (1 - b) + C * a * b + E * (1 - a) * b - p).length


def parts(me):
    """Loose parts as lists of vertex numbers"""
    up = list(range(len(me.vertices)))

    def find(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            up[a] = b
    out = {}
    for v in range(len(up)):
        out.setdefault(find(v), []).append(v)
    return list(out.values())


def hull(name, pts):
    b = bmesh.new()
    for p in pts:
        b.verts.new(p)
    bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context="VERTS")
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def export(ob, hulls):
    for o in bpy.data.objects:
        o.select_set(o == ob or o in hulls)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[G192] %s: %d vertices, %d faces, %d hulls" % (ob.name, len(ob.data.vertices), len(ob.data.polygons), len(hulls)))


def net_hulls():
    """The walls for bodies: along the net, GIVE outside of it"""
    roof, T0, T1 = [(R, H + 0.012), (0.56, H - 0.050), (0.72, H - 0.18), (D + 0.02, 0.0)], GIVE, GIVE + THICK
    out = [[(s * (W + t), y, z) for y, z in [(R, 0.0)] + roof for t in (T0, T1)] for s in (-1, 1)]
    for (y0, z0), (y1, z1) in zip(roof, roof[1:]):
        n = Vector((0, z0 - z1, y1 - y0)).normalized()
        out.append([(x, y + k * n.y, max(0.0, z + k * n.z)) for y, z in ((y0, z0), (y1, z1)) for x in (-W - T1, W + T1) for k in (T0, T1)])
    return out


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_Dorm_Goal.fbx"))
    goal = bpy.data.objects["SM_Dorm_Goal"]
    ucx = sorted((o for o in bpy.data.objects if o.name.startswith("UCX_")), key=lambda o: o.name)
    if len(ucx) != 10:
        raise SystemExit("G-192: the goal has %d hulls, not the 10 of build_dorm_fields_g27.py: its net is already out" % len(ucx))
    nodes = knots()
    grid = {}
    size = 0.16
    for k, c in cells(nodes):
        lo, hi = [min(p[a] for p in c) - 0.1 for a in range(3)], [max(p[a] for p in c) + 0.1 for a in range(3)]
        for x in range(math.floor(lo[0] / size), math.floor(hi[0] / size) + 1):
            for y in range(math.floor(lo[1] / size), math.floor(hi[1] / size) + 1):
                for z in range(math.floor(lo[2] / size), math.floor(hi[2] / size) + 1):
                    grid.setdefault((x, y, z), []).append((k, c))

    def place(p, sheets=(0, -1, 1)):
        best = None
        for k, c in grid.get(tuple(math.floor(a / size) for a in p), ()):
            if k[0] in sheets:
                a, b, d = on_cell(p, c)
                if best is None or d < best[0]:
                    best = (d, k, a, b)
        return best

    me = goal.data
    net, where, count = set(), {}, {}
    # knots and cords have thin cross sections and lie on the net; everything else is the frame. The ties run round a pipe: they stay with it
    pipes = [((-2, 0, H - 0.01), (2, 0, H - 0.01), 0.060), ((-2, D, 0.024), (2, D, 0.024), 0.040)]
    for s in (-1, 1):
        stay = [(s * W, 0.0, H - 0.02), (s * W, 0.30, H - 0.04), (s * W, 0.56, H - 0.075), (s * W, 0.66, H - 0.16), (s * W, 0.71, H - 0.34), (s * W, 0.835, 1.15), (s * W, 0.95, 0.34), (s * W, D, 0.03)]
        pipes += [(a, b, 0.062) for a, b in zip(stay, stay[1:])] + [((s * W, 0, 0), (s * W, 0, H), 0.05), ((s * W, 0, 0.024), (s * W, D, 0.024), 0.03), ((s * W, 0, 1.12), (s * W, 0.84, 1.15), 0.013)]

    def at_pipe(p):
        for a, b, r in pipes:
            a, b = Vector(a), Vector(b)
            t = min(1, max(0, (p - a).dot(b - a) / (b - a).length_squared))
            if (a.lerp(b, t) - p).length < r:
                return True
        return False

    for part in parts(me):
        P = [me.vertices[v].co.copy() for v in part]
        if all(at_pipe(p) for p in P):
            count["frame"] = count.get("frame", 0) + 1
            continue
        got = [place(p) for p in P]
        if any(g is None or g[0] > (0.095 if p.z > 0.35 else 0.05) for g, p in zip(got, P)):   # frayed ends hang off it; low down lie the weights
            count["frame"] = count.get("frame", 0) + 1
            continue
        # one cord hangs in one sheet
        votes = [sum(1 for g in got if g[1][0] == s) for s in (0, -1, 1)]
        sheet = (0, -1, 1)[votes.index(max(votes))]
        got = [place(p, (sheet,)) for p in P]
        if any(g is None for g in got):
            count["corner"] = count.get("corner", 0) + 1                         # a tie round the corner of two sheets: nothing moves there
            print("[G192] corner part of %d at %s" % (len(part), tuple(round(a, 2) for a in P[0])))
            continue
        count[sheet] = count.get(sheet, 0) + 1
        net.update(part)
        where.update(zip(part, got))
    print("[G192] parts", count, "furthest from its sheet %.1f mm" % (1000 * max(g[0] for g in where.values())))

    def cut(ob, away):
        b = bmesh.new()
        b.from_mesh(ob.data)
        b.verts.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[b.verts[v] for v in away], context="VERTS")
        b.to_mesh(ob.data)
        b.free()

    cords = goal.copy()
    cords.data = me.copy()
    cords.name = cords.data.name = "SM_Dorm_GoalNet"
    bpy.context.scene.collection.objects.link(cords)
    uv = cords.data.uv_layers.new(name="Knots", do_init=False)
    for loop in cords.data.loops:
        g = where.get(loop.vertex_index)
        if g:
            (s, i, j), a, b = g[1:]
            uv.data[loop.index].uv = ((SIDE_COLUMN.get(s, 0) + i + a + 0.5) / TEX[0], 1 - (j + b + 0.5) / TEX[1])
    cords.data.uv_layers.active_index = 0
    round_out = [n.vector.copy() for n in cords.data.vertex_normals]
    for v, n in zip(cords.data.vertices, round_out):
        v.co += n * THICKER
    everything = set(range(len(me.vertices)))
    cut(cords, everything - net)
    cut(goal, net)
    for o in (cords, goal):
        o.data.materials[0].name = o.data.materials[0].name                      # one slot each, as before
    walls = [hull("UCX_SM_Dorm_GoalNet_%02d" % i, p) for i, p in enumerate(net_hulls())]
    for i in (1, 3, 7, 8, 9):                                                    # the old walls of the net
        bpy.data.objects.remove(ucx[i])
    for i, o in enumerate(ucx[i] for i in (0, 2, 4, 5, 6)):
        o.name = o.data.name = "UCX_SM_Dorm_Goal_%02d" % i
    export(goal, [o for o in bpy.data.objects if o.name.startswith("UCX_SM_Dorm_Goal_")])
    export(cords, walls)

    order = [(0, i, j) for j in range(NV + 1) for i in range(NX + 1)] + [(s, i, j) for s in (-1, 1) for j in range(ROWS + 1) for i in range(CS + 1)]
    with open(os.path.join(ROOT, "Source", "RocketYard", "Sports", "GoalNetNodes.inl"), "w", newline="\n") as f:
        f.write("// Written by Tools/Blender/split_goal_net_g192.py: the knots of SM_Dorm_GoalNet at rest, {x, y, z in 0.1 mm, tied}. Row by row: top and back, left side, right side\n")
        for n in range(0, len(order), 8):
            f.write(" ".join("{%d,%d,%d,%d}," % (round(nodes[k].x * 1e4), round(-nodes[k].y * 1e4), round(nodes[k].z * 1e4), tied(k)) for k in order[n:n + 8]) + "\n")
    print("[G192] %d knots" % len(order))

    picture = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if picture:                                                                  # frame grey, net red: what went where
        for o, c in ((goal, (.3, .35, .4, 1)), (cords, (1, .15, .05, 1))):
            o.color = c
        for o in bpy.data.objects:
            o.hide_render = o.name.startswith("UCX")
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.color_type = "OBJECT"
        sc.render.resolution_x, sc.render.resolution_y = 1500, 1000
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        cam.location = (2.6, -3.0, 2.4)
        cam.rotation_euler = (Vector((0, 0.5, 1.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam
        sc.render.filepath = picture[0]
        bpy.ops.render.render(write_still=True)


main()
