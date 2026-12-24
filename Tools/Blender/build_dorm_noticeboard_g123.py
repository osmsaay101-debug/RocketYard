"""
Dorm island (G-123): the notice board before the house, new. It takes the place of SM_Dorm_Yard_NoticeBoard (G-27).

  blender --background --factory-startup --python Tools/Blender/build_dorm_noticeboard_g123.py -- [--tex=512]

SM_Dorm_NoticeBoard         painted steel posts on concrete, a steel case with cork, a tin roof like the porch's; one baked set
SM_Dorm_NoticeBoard_Sheets  the papers (draw_noticeboard_sheets_g123.py), on their own sharp picture
Both share the origin: the ground between the posts. The papers look along -Y (Unreal: +Y).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_gym_g27 as gym
import dorm_detail_kit as kit
from build_dorm_gym_g27 import PI, X, Y, Z, at, beam, block, dens, frame, gusset, plate, rotm, shell, smooth_pts, strap, turn, weld_line, zone
from dorm_detail_kit import Asset, shoot, style
from draw_noticeboard_sheets_g123 import SHEETS, SIZE

PX = 0.862                                                    # posts
Z0, Z1, BX = 0.98, 1.94, 0.80                                 # the case
FACE = -0.010                                                 # front of the cork
# name, middle x and z, width, turned (degrees), how far each corner comes off (bottom left, bottom right, top left, top right), pins, colour of the heads
HUNG = [
    ("plan", -0.362, 1.500, 0.735, 0.4, (0.012, 0.030, 0, 0), ((0.03, 0.965), (0.97, 0.965), (0.03, 0.035)), "steel"),
    ("rota", 0.200, 1.578, 0.335, -0.8, (0.0, 0.022, 0, 0), ((0.06, 0.965), (0.94, 0.965)), "paint_red"),
    ("mug1", 0.560, 1.702, 0.296, 1.8, (0, 0.012, 0, 0), ((0.5, 0.965),), "brass"),
    ("mug2", 0.551, 1.462, 0.296, -2.4, (0.014, 0, 0, 0), ((0.5, 0.965),), "brass"),
    ("hours", 0.196, 1.240, 0.350, 0.9, (0, 0.010, 0, 0), ((0.03, 0.90), (0.97, 0.90)), "steel"),
]


def styles():
    style("case_green", like="paint_green", a="#52685A", b="#3E5146", under="#7C776F", wear=0.62, rust=0.44, rough=0.6, streaks=0.7)
    style("case_edge", like="paint_green", a="#52685A", b="#42564A", wear=0.80, rust=0.50, rough=0.6)
    style("roof_red", like="paint_red", a="#9C3027", b="#7A2720", wear=0.65, rust=0.5)
    ghost = dict(col="#A58860", rough=0.95, metal=0.0, k=0.62, n=5.0)     # paler cork where papers hung for years
    style("cork_old", like="cork", a="#80603F", b="#5C442D", under="#A17F57", bump=0.8, pits=0.6, streaks=0.25, grime=0.55, dust=0.0, zones=[
        zone((-0.50, FACE, 1.115), (0.165, 0.03, 0.055), ghost), zone((0.545, FACE, 1.175), (0.115, 0.03, 0.085), ghost), zone((-0.17, FACE, 1.105), (0.075, 0.03, 0.052), ghost)])
    style("scrap", like="cloth_tape", a="#D8CCA8", b="#C0B189", grime=0.4)


def place(nm, x, z, w, rot, lift=0.0):
    h = w * SHEETS[nm][3] / SHEETS[nm][2]
    return h, frame(-Y, Z, (x, FACE - 0.0022 - lift, z)) @ rotm("Z", rot)


def sheets():
    """One thin layer per paper; the material shows both sides."""
    me, bm = bpy.data.meshes.new("SM_Dorm_NoticeBoard_Sheets"), bmesh.new()
    lay = bm.loops.layers.uv.new("UVMap")
    for i, (nm, x, z, w, rot, curl, _, _) in enumerate(HUNG):
        h, M = place(nm, x, z, w, rot)
        px, py, pw, ph = SHEETS[nm]
        nu, nv, o = max(8, round(w / 0.030)), max(6, round(h / 0.030)), Vector((i * 7.3, 2.0, 1.0))

        def point(u, v):
            d = 0.0014 * (1 + noise.noise(Vector((u * w * 7, v * h * 7, 0)) + o)) + 0.0035 * max(0, noise.noise(Vector((u * w * 3.2, v * h * 3.2, 4)) + o))
            for c, (cu, cv) in zip(curl, ((0, 0), (1, 0), (0, 1), (1, 1))):
                d += c * max(0, 1 - math.hypot((u - cu) * w, (v - cv) * h) / (0.40 * min(w, h))) ** 1.9
            return M @ Vector(((u - 0.5) * w, (v - 0.5) * h, d))
        g = [[bm.verts.new(point(a / nu, b / nv)) for a in range(nu + 1)] for b in range(nv + 1)]
        for b in range(nv):
            for a in range(nu):
                f = bm.faces.new((g[b][a], g[b][a + 1], g[b + 1][a + 1], g[b + 1][a]))
                f.smooth = True
                for lp, (u, v) in zip(f.loops, ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1))):
                    lp[lay].uv = ((px + 1 + (pw - 2) * u / nu) / SIZE, 1 - (py + ph - 1 - (ph - 2) * v / nv) / SIZE)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("M_Sheets")
    m.use_nodes = True
    bs = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(kit.TEX, "T_Dorm_NoticeBoard_Sheets_BC.png"))
    m.node_tree.links.new(t.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    return ob


def board():
    a = Asset("SM_Dorm_NoticeBoard", seed=23)
    styles()
    for s in (1, -1):
        x = s * PX
        block(a, (0.34, 0.34, 0.13), (x, 0, -0.005), chips=4, chip=0.028, bevel=0.012, rot=(0, 0, 0.03 * s))
        a.box((0.19, 0.19, 0.012), (x, 0, 0.066), "steel_rusty", bevel=0.002)
        for u in (1, -1):
            for v in (1, -1):
                a.cyl(0.013, 0.003, (x + u * 0.070, v * 0.070, 0.0735), "steel", segs=14)
                a.bolt((x + u * 0.070, v * 0.070, 0.075), r=0.010)
                a.cyl(0.0052, 0.020, (x + u * 0.070, v * 0.070, 0.092), "steel_rusty", segs=8)
        a.box((0.070, 0.070, 1.995), (x, 0, 1.070), "case_green", bevel=0.007, segs=2)
        a.box((0.076, 0.076, 0.006), (x, 0, 2.070), "case_edge", bevel=0.002)
        for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1)):       # foot gussets and weld
            gusset(a, (x + u * 0.035, v * 0.035, 0.072), Vector((u, v, 0)), Z, 0.050, 0.075, "case_edge", 0.006)
            weld_line(a, (x + u * 0.036 - v * 0.030, v * 0.036 - u * 0.030, 0.0735), (x + u * 0.036 + v * 0.030, v * 0.036 + u * 0.030, 0.0735), 0.0035)
    # tie between the posts
    beam(a, (-PX + 0.034, 0, 0.56), (PX - 0.034, 0, 0.56), 0.045, 0.045, "case_green", bevel=0.005)
    for s in (1, -1):
        for v in (1, -1):
            weld_line(a, (s * (PX - 0.036), v * 0.0235, 0.540), (s * (PX - 0.036), v * 0.0235, 0.580), 0.0035)
        a.box((0.006, 0.10, 0.10), (s * (PX - 0.038), 0, 0.56), "case_edge", bevel=0.002)
    # case: folded tin back with ribs, angle iron round it, corner plates
    zc, hh = (Z0 + Z1) / 2, Z1 - Z0
    with dens(a, 0.55):
        a.box((2 * BX - 0.02, 0.004, hh - 0.02), (0, 0.032, zc), "tin", bevel=0.001)
        for x in (-0.42, 0.0, 0.42):
            a.box((0.060, 0.020, hh - 0.10), (x, 0.044, zc), "tin", bevel=0.007)
            for z in (Z0 + 0.10, zc, Z1 - 0.10):
                a.bolt((x, 0.0545, z), normal=(0, 1, 0), r=0.006)
    for z in (Z0, Z1):
        a.box((2 * BX, 0.086, 0.034), (0, -0.006, z), "case_green", bevel=0.004, segs=2)
    for s in (1, -1):
        a.box((0.034, 0.084, hh - 0.036), (s * (BX - 0.017), -0.006, zc), "case_green", bevel=0.004, segs=2)
        for z, e in ((Z0, 1), (Z1, -1)):
            plate(a, [(s * BX, -0.0502, z - e * 0.016), (s * (BX - 0.105), -0.0502, z - e * 0.016), (s * (BX - 0.105), -0.0502, z + e * 0.016), (s * (BX - 0.034), -0.0502, z + e * 0.088), (s * BX, -0.0502, z + e * 0.088)], 0.004, "case_edge")
            for px, pz in ((0.018, 0.066), (0.018, 0.0), (0.082, 0.0)):
                a.bolt((s * (BX - px), -0.0525, z + e * pz), normal=(0, -1, 0), r=0.0062)
        for z in (Z0 + 0.17, Z1 - 0.17):                      # lugs that hold the case between the posts
            a.box((0.036, 0.046, 0.070), (s * (BX + 0.013), 0, z), "case_edge", bevel=0.003)
            a.bolt((s * (PX + 0.036), 0, z), normal=(s, 0, 0), r=0.011)
            weld_line(a, (s * (BX + 0.001), -0.024, z - 0.033), (s * (BX + 0.001), -0.024, z + 0.033), 0.003)
    # wood strip round the cork
    y, t = -0.0165, 0.019
    ix, i0, i1 = BX - 0.034, Z0 + 0.017, Z1 - 0.017
    for z in (i0 + t / 2, i1 - t / 2):
        beam(a, (-ix, y, z), (ix, y, z), t, 0.017, "wood_dark", bevel=0.003)
    for s in (1, -1):
        beam(a, (s * (ix - t / 2), y, i0 + t), (s * (ix - t / 2), y, i1 - t), 0.017, t, "wood_dark", up=X, bevel=0.003)
        for z in (i0 + 0.08, zc, i1 - 0.08):
            a.cyl(0.0035, 0.002, (s * (ix - t / 2), y - 0.0090, z), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
    off = Vector((1, 5, 2))

    def cork(u, v, w):
        x, z = (u - 0.5) * (2 * ix - 0.004), i0 + v * (i1 - i0)
        k = max(0, 1 - math.hypot(x - 0.70, z - 1.03) / 0.13)     # the lower right corner crumbles
        return Vector((x, FACE + (0.018 if w == 0 else 0) + w * (0.0016 * noise.noise(Vector((x * 14, z * 14, 0)) + off) + 0.012 * k * (0.6 + 0.6 * noise.noise(Vector((x * 40, z * 40, 3))))), z))
    with dens(a, 1.15):
        shell(a, cork, 30, 18, "cork_old")

    def pin(x, y, z, mat, tilt=0.0):
        with at(a, frame(-Y, Z, (x, y, z)) @ rotm("X", 90 * tilt)):
            turn(a, [(0.0060, 0.0), (0.0068, 0.0012), (0.0050, 0.0036), (0.0034, 0.0056), (0.0040, 0.0082), (0.0058, 0.0100), (0.0052, 0.0116), (0, 0.0122)], (0, 0, 0), mat, segs=12)
    for nm, x, z, w, rot, _, pins, head in HUNG:
        h, M = place(nm, x, z, w, rot)
        for u, v in pins:
            q = M @ Vector(((u - 0.5) * w, (v - 0.5) * h, 0.0024))
            pin(q.x, q.y, q.z, head)
    for x, z, m in ((-0.63, 1.165, "steel"), (-0.37, 1.165, "steel_rusty"), (0.46, 1.25, "paint_red"), (0.635, 1.10, "steel"), (-0.17, 1.150, "brass"), (0.02, 1.075, "paint_blue"), (0.09, 1.080, "steel_rusty")):
        pin(x, FACE - 0.001, z, m)                                # pins of papers long gone
    for x, z, g in ((-0.63, 1.152, 0.5), (0.635, 1.088, -0.4)):   # with a scrap still under them
        def scrap(u, v, k, x=x, z=z, g=g):
            p, q = (u - 0.5) * 0.050, (v - 0.30) * 0.038 * (1 + 0.8 * noise.noise(Vector((u * 8, x * 9, 1))))
            return Vector((x + p * math.cos(g) - q * math.sin(g), FACE - 0.0022 - 0.006 * (1 - v) ** 2 - 0.0005 * k, z + p * math.sin(g) + q * math.cos(g)))
        shell(a, scrap, 8, 4, "scrap")
    # tray with the two pencils
    tx, tz, tw = 0.40, Z0 - 0.040, 0.34
    a.box((tw, 0.062, 0.003), (tx, -0.076, tz), "case_edge", bevel=0.001)
    a.box((tw, 0.003, 0.022), (tx, -0.1055, tz + 0.010), "case_edge", bevel=0.001)
    a.box((tw, 0.003, 0.050), (tx, -0.0465, tz + 0.024), "case_edge", bevel=0.001)
    for s in (1, -1):
        a.box((0.003, 0.060, 0.022), (tx + s * tw / 2, -0.076, tz + 0.010), "case_edge", bevel=0.001)
        a.bolt((tx + s * 0.11, -0.0482, tz + 0.036), normal=(0, -1, 0), r=0.0055)
    for x, y, g, m, l in ((tx - 0.045, -0.083, 3, "paint_red", 0.128), (tx + 0.055, -0.068, -5, "paint_blue", 0.105)):
        with at(a, Matrix.Translation((x, y, tz + 0.0062)) @ rotm("Z", g) @ rotm("Y", 90)):
            a.cyl(0.0044, l, (0, 0, 0), m, segs=6)
            turn(a, [(0.0044, l / 2), (0.0012, l / 2 + 0.015)], (0, 0, 0), "wood_pale", segs=6)
            turn(a, [(0.0012, l / 2 + 0.015), (0, l / 2 + 0.019)], (0, 0, 0), m, segs=6)
            a.cyl(0.0040, 0.001, (0, 0, -l / 2), "wood_pale", segs=6)
    # roof: two bars on the posts, two purlins, the porch's tin in two pieces, a red edge
    fy, by, sl = -0.115, 0.235, math.radians(11)
    rz = lambda y: 2.128 - (y - fy) * math.tan(sl)
    for s in (1, -1):
        beam(a, (s * PX, fy + 0.012, rz(fy) - 0.052), (s * PX, by - 0.012, rz(by) - 0.052), 0.030, 0.030, "case_green", bevel=0.003)
        a.box((0.050, 0.050, 0.030), (s * PX, 0, 2.076), "case_edge", bevel=0.003)
        beam(a, (s * (PX + 0.038), 0.034, 1.86), (s * (PX + 0.018), by - 0.05, rz(by - 0.05) - 0.056), 0.006, 0.028, "case_edge", bevel=0.001)
        a.bolt((s * (PX + 0.042), 0.022, 1.862), normal=(s, 0, 0), r=0.008)
    for y in (fy + 0.045, by - 0.055):
        beam(a, (-0.965, y, rz(y) - 0.024), (0.965, y, rz(y) - 0.024), 0.028, 0.026, "case_green", bevel=0.003)
    nn, l = Vector((0, math.sin(sl), math.cos(sl))), (by - fy) / math.cos(sl)
    for k, (x, m, w) in enumerate(((-0.460, "steel_rusty", 1.065), (0.528, "tin", 0.912))):
        c = Vector((x, (fy + by) / 2, rz((fy + by) / 2) - 0.002 + 0.0035 * k))
        with dens(a, 0.75):
            a.sheet((w, l), c, m, rot=(-sl, 0.0, 0.004 * (1 if k else -1)), amp=0.0085, bent=0.016 if k else 0.0, per=8, rows=5)
    for y in (fy + 0.045, by - 0.055):
        for i in range(8):
            p = Vector((-0.912 + 0.2606 * i, y, rz(y))) + nn * 0.0105
            a.cyl(0.011, 0.003, p, "rubber", rot=frame(nn), segs=12)
            a.sphere(0.0065, p + nn * 0.002, "steel_rusty", scale=(1, 1, 0.7), u=10, v=6)
    a.box((1.985, 0.007, 0.062), (0, fy - 0.006, rz(fy) - 0.018), "roof_red", bevel=0.002, warp=0.002, cuts=8)
    for i in range(7):
        a.bolt((-0.93 + 0.31 * i, fy - 0.010, rz(fy) - 0.022), normal=(0, -1, 0), r=0.0055)
    return a


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = board()
    papers = sheets()                                         # they hang there while the board is baked: their shade falls on the cork
    papers.select_set(False)
    ob = a.finish(tex=next((int(x[6:]) for x in argv if x.startswith("--tex=")), 2048), preview=False)
    lo, hi = [Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max)]
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = papers
    papers.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, papers.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[KIT] %s: %d tris" % (papers.name, sum(len(p.vertices) - 2 for p in papers.data.polygons)))
    shoot(ob.name, (lo, hi), cam=(0.35, -1.0, 0.05), size=(1200, 1000))
    for tag, c, r, cam in (("sheets", (0, 0, 1.47), 0.66, (0.02, -1, 0.03)), ("corner", (0.55, 0, 1.16), 0.34, (0.35, -1, 0.10)), ("foot", (0.86, 0, 0.20), 0.36, (0.6, -1, 0.5)),
                           ("roof", (0.45, 0.05, 2.02), 0.55, (0.6, -1, 0.35)), ("back", (0, 0, 1.4), 1.05, (0.6, 1, 0.15))):
        v = Vector((r, r, r)) / math.sqrt(3)
        shoot("%s_%s" % (ob.name, tag), (Vector(c) - v, Vector(c) + v), cam, size=(1100, 800))


if __name__ == "__main__":
    main()
