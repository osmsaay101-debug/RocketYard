"""
Dorm island (G-151): the scoreboard of the football pitch.

  blender --background --factory-startup --python Tools/Blender/build_scoreboard_g151.py -- [board] [parts] [digits] [look] [--tex=512]

SM_Dorm_Scoreboard            timber posts in steel shoes, planks in an iron frame, a red and a blue window; origin: the ground between the posts
SM_Dorm_ScoreCard_Red/_Blue   one hanging steel card; origin: the middle of the rod it swings on. UV 1 = 0..1 over its front, where the number is painted
SM_Dorm_GoalMark_Red/_Blue    painted bands for the crossbar and the posts of SM_Dorm_Goal; the goal's origin
T_Dorm_ScoreDigitMask            0..9 in a grid of 4 x 4 from the top left, soft edges (the material makes them sharp)
The cards and the marks share one baked set (T_Dorm_ScoreParts). Everything looks along -Y (Unreal: +Y), the red side is at -X, on the left of who reads it.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_fields_g27 as fields
import build_dorm_gym_g27 as gym
import dorm_detail_kit as kit
from build_dorm_gym_g27 import PI, X, Y, Z, beam, block, dens, gusset, plate, weld_line
from dorm_detail_kit import Asset, shoot, style

PX, POST = 1.36, 0.13                                         # posts: middle, thickness
Z0, Z1, BX = 1.50, 2.62, 1.265                                # the board
WX, WZ, WW, WH = 0.62, 2.055, 0.435, 0.345                    # a window: middle, half size
ROD_Y, ROD_Z = -0.066, WZ + WH - 0.030                        # the axis the cards swing on. The same in Props/FootballScoreboard.cpp
CARD_X, CARD_W, CARD_H, CARD_TOP = 0.212, 0.402, 0.585, 0.030 # a card: middle beside the window's middle, size, from the axis down to its edge
TEAMS = ("Red", "Blue")
FONT = "C:/Windows/Fonts/impact.ttf"


def styles():
    style("frame_green", like="paint_green", a="#52685A", b="#3E5146", under="#7C776F", wear=0.62, rust=0.44, rough=0.6, streaks=0.7)      # the notice board's
    style("frame_edge", like="paint_green", a="#52685A", b="#42564A", wear=0.80, rust=0.50, rough=0.6)
    style("team_red", like="paint_red", a="#C0392B", b="#9C2C22", wear=0.45, rust=0.28, rough=0.55, streaks=0.5)
    style("team_blue", like="paint_blue", a="#2F69A6", b="#245287", wear=0.45, rust=0.28, rough=0.55, streaks=0.5)
    style("card_red", like="team_red", a="#AE3126", b="#93291F", wear=0.30, rust=0.18, streaks=0.35)
    style("card_blue", like="team_blue", a="#2A5E96", b="#224E7E", wear=0.30, rust=0.18, streaks=0.35)
    style("back_dark", kind="metal", a="#2E302F", b="#232524", under="#6F6B64", wear=0.35, rough=0.75, rust=0.3)
    style("cream", like="paint_white", a="#DDD5BE", b="#C2B99F", wear=0.45, rust=0.25)
    style("post_tar", like="wood_dark", a="#5E4A36", b="#3B2D21", under="#8F7453")
    style("plank_new", like="wood_pale", a="#A68A60", b="#7C6240")


def board():
    a = Asset("SM_Dorm_Scoreboard", seed=151)
    styles()
    fields.painted_wood("plank_old", "wood_weathered", "#9AA08E", "#7D8573", keep=0.42)
    for s in (1, -1):
        x = s * PX
        block(a, (0.36, 0.36, 0.14), (x, 0, -0.005), chips=4, chip=0.03, bevel=0.012, rot=(0, 0, 0.04 * s))
        a.box((POST, POST, 2.60), (x, 0, 0.075 + 1.30), "post_tar", bevel=0.010, segs=2, warp=0.004, cuts=8)
        # a tin cap on the end grain
        a.box((POST + 0.018, POST + 0.018, 0.004), (x, 0, 2.680), "tin", bevel=0.001)
        for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a.box((0.003 if u else POST + 0.016, 0.003 if v else POST + 0.016, 0.034), (x + u * (POST / 2 + 0.0085), v * (POST / 2 + 0.0085), 2.664), "tin", bevel=0.0008)
        # the steel shoe: two cheeks on a foot plate, bolted through the post
        a.box((0.24, 0.24, 0.012), (x, 0, 0.069), "steel_rusty", bevel=0.002)
        for u in (1, -1):
            a.box((0.008, POST + 0.01, 0.34), (x + u * (POST / 2 + 0.004), 0, 0.245), "frame_edge", bevel=0.002)
            weld_line(a, (x + u * (POST / 2 + 0.010), -POST / 2, 0.077), (x + u * (POST / 2 + 0.010), POST / 2, 0.077), 0.004)
            for z, y in ((0.16, -0.028), (0.32, 0.028)):
                a.cyl(0.021, 0.003, (x + u * (POST / 2 + 0.0095), y, z), "steel", rot=(0, PI / 2, 0), segs=16)
                a.bolt((x + u * (POST / 2 + 0.011), y, z), normal=(u, 0, 0), r=0.013)
            for v in (1, -1):
                a.cyl(0.0125, 0.003, (x + u * 0.098, v * 0.098, 0.0765), "steel", segs=14)
                a.bolt((x + u * 0.098, v * 0.098, 0.078), r=0.011)
                a.cyl(0.006, 0.022, (x + u * 0.098, v * 0.098, 0.096), "steel_rusty", segs=8)
        # a strut to the back against the wind
        foot, head = Vector((x, 0.62, 0.040)), Vector((x, POST / 2 + 0.012, 1.46))
        beam(a, foot, head, 0.045, 0.006, "frame_green", bevel=0.0015)
        beam(a, foot + Vector((s * 0.0195, 0.012, 0.006)), head + Vector((s * 0.0195, 0.012, 0.006)), 0.006, 0.040, "frame_green", bevel=0.0015)
        a.box((0.095, 0.006, 0.15), (x, POST / 2 + 0.004, 1.47), "frame_edge", bevel=0.002)
        for z in (1.425, 1.52):
            a.bolt((x + (0.032 if z > 1.5 else -0.032), POST / 2 + 0.007, z), normal=(0, 1, 0), r=0.010)
        block(a, (0.24, 0.26, 0.12), (x, 0.65, -0.015), chips=3, chip=0.025, bevel=0.010)
        a.box((0.10, 0.11, 0.008), (x, 0.645, 0.049), "steel_rusty", bevel=0.002)
        for u in (1, -1):
            a.bolt((x + u * 0.034, 0.675, 0.053), r=0.010)

    # six planks with gaps, one of them newer, on three battens
    n, gap = 6, 0.007
    h = (Z1 - Z0 - 0.05) / n
    for i in range(n):
        z = Z0 + 0.025 + h * (i + 0.5)
        a.box((2 * BX - 0.03 - a.rng.uniform(0, 0.012), 0.030, h - gap), (a.rng.uniform(-0.004, 0.004), 0.0, z), "plank_new" if i == 1 else "plank_old", bevel=0.004, warp=0.003, cuts=10)
        for x in (-1.10, 0.0, 1.10):
            for u in (0.028, -0.028):
                if abs(z - WZ) > WH + 0.05 or x == 0.0 or abs(x) > 1.09:
                    a.cyl(0.0055, 0.003, (x + a.rng.uniform(-0.01, 0.01), -0.0160, z + u + a.rng.uniform(-0.006, 0.006)), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
    for x in (-1.10, 0.0, 1.10):
        a.box((0.075, 0.036, Z1 - Z0 - 0.07), (x, 0.034, (Z0 + Z1) / 2), "wood_dark", bevel=0.005)
    # angle iron all round, corner plates, lugs to the posts
    for z in (Z0, Z1):
        a.box((2 * BX, 0.105, 0.006), (0, -0.004, z + (0.017 if z == Z1 else -0.017)), "frame_green", bevel=0.0015)
        a.box((2 * BX, 0.006, 0.040), (0, -0.0205, z), "frame_green", bevel=0.0015)
    for s in (1, -1):
        a.box((0.006, 0.105, Z1 - Z0 + 0.034), (s * (BX - 0.003), -0.004, (Z0 + Z1) / 2), "frame_green", bevel=0.0015)
        a.box((0.040, 0.006, Z1 - Z0), (s * (BX - 0.020), -0.0205, (Z0 + Z1) / 2), "frame_green", bevel=0.0015)
        for z, e in ((Z0, 1), (Z1, -1)):
            y = -0.0255
            plate(a, [(s * BX, y, z - e * 0.018), (s * (BX - 0.130), y, z - e * 0.018), (s * (BX - 0.130), y, z + e * 0.018), (s * (BX - 0.040), y, z + e * 0.108), (s * BX, y, z + e * 0.108)], 0.005, "frame_edge")
            for px, pz in ((0.020, 0.084), (0.020, 0.0), (0.104, 0.0)):
                a.bolt((s * (BX - px), y - 0.0025, z + e * pz), normal=(0, -1, 0), r=0.0085)
        for z in (Z0 + 0.16, Z1 - 0.16):
            a.box((0.050, 0.070, 0.090), (s * (BX + 0.020), 0, z), "frame_edge", bevel=0.003)
            a.bolt((s * (PX + POST / 2), 0, z), normal=(s, 0, 0), r=0.015)
            a.cyl(0.024, 0.003, (s * (PX + POST / 2 + 0.0005), 0, z), "steel", rot=(0, PI / 2, 0), segs=16)
            weld_line(a, (s * (BX + 0.001), -0.040, z - 0.043), (s * (BX + 0.001), -0.040, z + 0.043), 0.0035)
    # a folded sheet over the top lets the rain run off to the back
    lid = Matrix.Translation((0, 0.004, Z1 + 0.034)) @ Matrix.Rotation(math.radians(-7), 4, "X")
    with gym.at(a, lid):
        a.box((2 * BX + 0.02, 0.185, 0.003), (0, 0, 0), "tin", bevel=0.001, warp=0.002, cuts=12)
        a.box((2 * BX + 0.02, 0.003, 0.030), (0, -0.092, -0.014), "tin", bevel=0.001, warp=0.0015, cuts=12)
        for i in range(7):
            a.bolt((-1.14 + 0.38 * i, 0.0, 0.002), r=0.008)

    # the two windows: a dark plate, the team's frame, the rod with its brackets
    for s, team in ((-1, "team_red"), (1, "team_blue")):
        cx, t, d = s * WX, 0.070, 0.046                                         # width and depth of the frame
        y = -0.015 - d / 2
        a.box((2 * WW + 0.02, 0.003, 2 * WH + 0.02), (cx, -0.0175, WZ), "back_dark", bevel=0.0)
        for u in (1, -1):
            beam(a, (cx - WW - t, y, WZ + u * (WH + t / 2)), (cx + WW + t, y, WZ + u * (WH + t / 2)), d, t, team, bevel=0.004)
            beam(a, (cx + u * (WW + t / 2), y, WZ - WH), (cx + u * (WW + t / 2), y, WZ + WH), d, t, team, up=X, bevel=0.004)
            for v in (1, -1):
                a.bolt((cx + u * (WW + t / 2), y - d / 2, WZ + v * (WH + t / 2)), normal=(0, -1, 0), r=0.011)
            a.bolt((cx, y - d / 2, WZ + u * (WH + t / 2)), normal=(0, -1, 0), r=0.011)
            a.bolt((cx + u * (WW + t / 2), y - d / 2, WZ), normal=(0, -1, 0), r=0.011)
            # the rod sits in an eye on each side
            a.box((0.030, 0.006, 0.060), (cx + u * (WW + 0.020), y - d / 2 - 0.003, ROD_Z), "steel_rusty", bevel=0.0015)
            a.box((0.008, 0.024, 0.034), (cx + u * (WW + 0.012), ROD_Y, ROD_Z), "steel_dark", bevel=0.002)
            a.sphere(0.0125, (cx + u * (WW + 0.026), ROD_Y, ROD_Z), "steel_dark", u=12, v=8)
        a.tube([(cx - WW - 0.026, ROD_Y, ROD_Z), (cx, ROD_Y, ROD_Z - 0.0015), (cx + WW + 0.026, ROD_Y, ROD_Z)], 0.0075, "steel", segs=10)
    # the dash between the numbers
    a.box((0.115, 0.012, 0.046), (0, -0.022, WZ), "cream", bevel=0.003)
    for u in (1, -1):
        a.bolt((u * 0.040, -0.028, WZ), normal=(0, -1, 0), r=0.007)

    ob = a.finish(tex=TEXS or 2048, preview=False)
    b = POST / 2 + 0.008
    box = lambda x0, x1, y0, y1, z0, z1: [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    hulls = [box(-BX - 0.02, BX + 0.02, -0.085, 0.10, Z0 - 0.022, Z1 + 0.05)]
    for s in (1, -1):
        hulls.append(box(s * PX - b, s * PX + b, -b, b, 0.0, 2.69))
        hulls.append([(s * PX + x, y + dy, z) for x in (-0.025, 0.025) for y, z in ((0.64, 0.0), (POST / 2, 1.50)) for dy in (-0.025, 0.02)])
    fields.export_with_hulls(ob, hulls)
    look = lambda tag, c, r, cam, size=(1100, 800): shoot("%s_%s" % (ob.name, tag), [Vector(c) + e * Vector((r, r, r)) / math.sqrt(3) for e in (-1, 1)], cam, size=size)
    look("front", (0, 0, 1.40), 1.75, (0.25, -1, 0.02))
    look("back", (0, 0.2, 1.35), 1.75, (0.5, 1, 0.15))
    look("window", (-0.62, 0, 2.10), 0.62, (0.25, -1, 0.0))
    look("foot", (1.36, 0.25, 0.25), 0.55, (0.7, -0.9, 0.4))


# ---------------------------------------------------------------------------------------------------------------------
def card(a, at, mat, rust):
    """One steel card with a rolled edge, a stiffening bead round the number and two rings over the rod"""
    M = Matrix.Translation(at)
    z0, z1, hw = -CARD_TOP - CARD_H, -CARD_TOP, CARD_W / 2
    with gym.at(a, M):
        a.box((CARD_W, 0.005, CARD_H), (0, 0, (z0 + z1) / 2), mat, bevel=0.0012)
        for z in (z0 + 0.006, z1 - 0.006):
            a.tube([(-hw + 0.005, 0, z), (hw - 0.005, 0, z)], 0.0062, mat, segs=8)
        for s in (1, -1):
            a.tube([(s * (hw - 0.006), 0, z0 + 0.005), (s * (hw - 0.006), 0, z1 - 0.005)], 0.0062, mat, segs=8)
            a.box((0.034, 0.0075, 0.038), (s * (hw - 0.055), 0, z1 - 0.004), rust, bevel=0.0015)
            for y in (1, -1):
                a.cyl(0.0052, 0.0025, (s * (hw - 0.055), y * 0.0045, z1 - 0.014), "steel", rot=(PI / 2, 0, 0), segs=8)
            r = 0.0145
            a.tube([(s * (hw - 0.055), r * 1.05 * math.sin(2 * PI * k / 14), -0.008 + (r + 0.004) * math.cos(2 * PI * k / 14)) for k in range(14)], 0.0034, "steel_dark", segs=6, closed=True)


def marks(a, off, mat):
    """Bands of paint on the crossbar and near the top of the posts: the same colour as the number of the team that defends this goal"""
    R = fields.GOAL[2] + 0.004
    catmull = lambda P, u, k: 0.5 * ((2 * P[k]) + (P[k + 1] - P[k - 1]) * u + (2 * P[k - 1] - 5 * P[k] + 4 * P[k + 1] - P[min(k + 2, 3)]) * u * u + (3 * P[k] - P[k - 1] - 3 * P[k + 1] + P[min(k + 2, 3)]) * u ** 3)
    runs = [[fields.goal_bar(c + 0.42 * (i / 8 - 0.5)) for i in range(9)] for c in (-1.52, -0.76, 0.0, 0.76, 1.52)]
    for s in (-1, 1):
        P = [Vector(p) for p in fields.goal_post(s)]
        runs.append([catmull(P, 0.18 + 0.40 * i / 5, 2) for i in range(6)])
    for r in runs:
        d = (r[-1] - r[0]).normalized()
        with gym.hard(a, 0.9):
            a.tube([p + off for p in r], R, mat, segs=14)
        for p, q in ((r[0], -d), (r[-1], d)):                                   # the edge of the paint, not a cut pipe
            a.cyl(R, 0.003, p + off + q * 0.0010, mat, rot=gym.around(q), segs=14, r2=R - 0.0025)


def parts():
    a = Asset("SM_Dorm_ScoreParts", seed=52)
    styles()
    where = []
    for i, t in enumerate(("red", "blue")):
        c = Vector((3.0 * i, 0, 3.0))
        a.density = 1.0
        card(a, c, "card_" + t, "steel_rusty")
        where.append(("SM_Dorm_ScoreCard_" + TEAMS[i], c, lambda p, i=i: p.y < 2 and (p.x > 1.5) == bool(i)))
        off = Vector((0, 4.0 + 4.0 * i, 0))
        a.density = 0.8
        marks(a, off, "team_" + t)
        where.append(("SM_Dorm_GoalMark_" + TEAMS[i], off, lambda p, i=i: p.y > 2 and (p.y > 6) == bool(i)))
    ob = a.finish(tex=TEXS or 1024, preview=False)
    os.remove(os.path.join(kit.OUT, ob.name + ".fbx"))                           # it is only the sheet the four are cut from
    for name, org, mine in where:
        me = bpy.data.meshes.new(name)
        b = bmesh.new()
        b.from_mesh(ob.data)
        bmesh.ops.delete(b, geom=[f for f in b.faces if not mine(f.calc_center_median())], context="FACES")
        bmesh.ops.translate(b, vec=-org, verts=b.verts)
        if "Card" in name:
            lay = b.loops.layers.uv.new("Digit")
            z0 = -CARD_TOP - CARD_H
            for f in b.faces:
                front = f.normal.y < -0.99 and f.calc_area() > 0.1
                for lp in f.loops:
                    q = lp.vert.co
                    lp[lay].uv = ((q.x + CARD_W / 2) / CARD_W, (q.z - z0) / CARD_H) if front else (0.004, 0.004)       # a corner without paint
        b.to_mesh(me)
        b.free()
        me.materials.append(ob.data.materials[0])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        co = [v.co for v in me.vertices]
        print("[G151] %s: %d tris, %s..%s, uv %s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), [round(min(c[i] for c in co), 3) for i in range(3)],
                                                     [round(max(c[i] for c in co), 3) for i in range(3)], [u.name for u in me.uv_layers]))
        bpy.data.objects.remove(o)
    shoot("SM_Dorm_ScoreCards", ((-0.3, -0.1, 2.3), (0.3, 0.1, 3.0)), (0.3, -1, 0.1))


# ---------------------------------------------------------------------------------------------------------------------
def digits():
    """Impact's numbers with the bridges of a stencil, drawn four times as big, then softened a little"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cell, k = 256, 4
    n, out = cell * k, np.zeros((cell * 4, cell * 4), np.float32)
    gx, gy = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n)                                # row 0 = bottom
    font = bpy.data.fonts.load(FONT)
    for d in range(10):
        cu = bpy.data.curves.new("d", "FONT")
        cu.body, cu.font, cu.resolution_u = str(d), font, 12
        o = bpy.data.objects.new("d", cu)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.calc_loop_triangles()
        P = np.array([v.co[:2] for v in me.vertices], np.float64)
        lo, hi = P.min(0), P.max(0)
        w = 0.40 if d == 1 else 0.72                                             # of the card's width; every number as high as the others
        x0 = 0.5 - w / 2
        P = (P - lo) / (hi - lo) * np.array([w, 0.84]) + np.array([x0, 0.075])
        im = np.zeros((n, n), bool)
        for t in me.loop_triangles:
            A, B, C = P[list(t.vertices)]
            side = lambda p, q: (q[0] - p[0]) * (gy - p[1]) - (q[1] - p[1]) * (gx - p[0])
            e = [side(A, B), side(B, C), side(C, A)]
            im |= np.all([v >= 0 for v in e], 0) | np.all([v <= 0 for v in e], 0)
        if d in (0, 6, 8, 9):
            im &= np.abs(gx - 0.5) > 0.020
        q = im.reshape(cell, k, cell, k).mean((1, 3)).astype(np.float32)
        r, c = 3 - d // 4, d % 4                                                 # the first row of the grid is the top one
        out[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] = q
    out = np.clip(fields.blur(out, 2.2), 0, 1)
    fields.save_png("T_Dorm_ScoreDigitMask", np.repeat(out[..., None], 3, -1))
    print("[G151] digits", out.shape, float(out.max()))


TEXS = next((int(x[6:]) for x in sys.argv if x.startswith("--tex=")), 0)

if __name__ == "__main__":
    want = [x for x in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if not x.startswith("--")]
    for name, fn in (("board", board), ("parts", parts), ("digits", digits)):
        if not want or name in want:
            fn()
