"""
G-152: the bench of the upgrade page, seen from where a player stands at it (AItemUpgradePreviewStage). The bench under the tin roof
(SM_PickBench) is made to be seen from two metres; this one has the same worn timber, iron straps, red vise, whetstone and nails for the eye right above it.

  blender -b --python-exit-code 1 --python Tools/Blender/build_upgrade_bench_g152.py -- [top] [kit] [hammer]     bake and export (nothing named: all)
      -- shade              only the shadows of the things on the bench again (they are part of the colours)
      -- draft [Pick_L1]    a quick picture from the page's own camera, with that tool on the mat -> Saved/UpgradeBench

  SourceArt/Art/Tools/UpgradeBench/
    SM_UpgradeBench_Top.fbx      planks, apron, wall boards. Wide enough for a 32:9 screen
    SM_UpgradeBench_Kit.fbx      work mat and everything that stands around it
    SM_UpgradeBench_Hammer.fbx   lies on the mat's edge and strikes when a level is bought. Origin: middle of the head, handle along +Y in Unreal
    Textures/T_UpgradeBench_<Top|Kit|Hammer>_{BC,N,ORM}.png

Built in metres as the player sees it: x to the right, y away from him, z up, 0 = the top of the planks. Unreal gets (away, right, up).
Import: Tools/UE5/import_upgrade_bench_g152.py
"""
import math
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit                                                                      # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from dorm_detail_kit import lin, style                                                             # noqa: E402

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "UpgradeBench")
LOOK = os.path.join(kit.ROOT, "Saved", "UpgradeBench")
TOOLS = tk.OUT
kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
# as in AItemUpgradePreviewStage: where the camera looks, how far it is, how steep, how wide a 16:9 picture sees
CAM_PITCH, CAM_DIST, CAM_FOV = 50.0, 2.54, 40.0
LAMP = (-1.00, 0.45, 1.55)
FRONT, BACK, MAT = -0.500, 0.600, (-0.065, 0.0)
MAT_W, MAT_D = 0.88, 0.76

_near = dict(edge=0.004, dust=0.0, streaks=0.0)
style("ub_top", kind="wood", a="#94673D", b="#5F3F25", under="#C39A66", wear=0.65, rough=0.78, bump=0.75, grime=0.75, **_near)
style("ub_apron", kind="wood", a="#6E4A2C", b="#452D1B", under="#A67C4F", wear=0.6, rough=0.82, bump=0.7, grime=0.7, **_near)
style("ub_wall", kind="wood", a="#4C3726", b="#2E2118", under="#7C5D40", wear=0.45, rough=0.88, bump=0.7, grime=0.8, **_near)
style("ub_mat", kind="plain", a="#57645C", b="#444F49", under="#7E8A7E", wear=0.35, rough=0.93, bump=0.55, grime=0.7, **_near)
style("ub_cut", kind="plain", a="#33241A", b="#241911", under="#4A3524", wear=0.1, rough=0.95, **_near)
style("ub_stone", kind="plain", a="#7F868A", b="#656C70", under="#A9AFB2", wear=0.4, rough=0.85, bump=0.35, **_near)
style("ub_shaving", kind="wood", a="#D7AC73", b="#B98A52", under="#EBCB9A", wear=0.2, rough=0.8, bump=0.3, grime=0.2, **_near)
style("ub_tin", like="tin", a="#8F9698", b="#757D80", under="#C3C7C8", wear=0.4, rough=0.46, metal=0.8, rust=0.3, **_near)
style("ub_yellow", like="paint_yellow", a="#C9962F", b="#A17522", under="#7C776F", wear=0.5, rough=0.5, **_near)

FACE = Matrix.Rotation(-PI / 2, 4, "Z")                                                            # x right, y away -> the kit's axes


class Part(tk.Tool):
    def __init__(self, name, seed):
        kit.Asset.__init__(self, "SM_UpgradeBench_" + name, seed)
        self.glow = self.bm.faces.layers.int.new("glow")
        self.spin, self.lit = FACE, False

    def at(self, x, y, z=0.0, turn=0.0):
        return self.moved(Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z"))


def stained(name, rings=()):
    """Oil, soot and the rings that cans leave, over a material of the kit. rings: (x, y, radius) on the planks"""
    m = kit._material(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = next(n for n in N if n.type == "BSDF_PRINCIPLED")

    def n(t, ins, **props):
        x = N.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in ins.items():
            if hasattr(v, "is_output"):
                L.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x

    def op(kind, a, b=0.0):
        return n("ShaderNodeMath", {0: a, 1: b}, operation=kind, use_clamp=True).outputs[0]

    def ramp(v, lo, hi):
        return n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi}).outputs[0]

    pos = N.new("ShaderNodeNewGeometry").outputs["Position"]
    big = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 4.2, "Detail": 5.0, "Roughness": 0.62}).outputs[0]
    fine = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 46.0, "Detail": 4.0}).outputs[0]
    dark = op("MULTIPLY", ramp(big, 0.56, 0.72), 0.62)
    for x, y, r in rings:
        c = FACE @ Vector((x, y, 0))
        far = n("ShaderNodeVectorMath", {0: pos, 1: (c.x, c.y, 0.0)}, operation="DISTANCE").outputs["Value"]
        off = n("ShaderNodeMath", {0: far, 1: r}, operation="SUBTRACT").outputs[0]
        band = ramp(n("ShaderNodeMath", {0: off}, operation="ABSOLUTE").outputs[0], 0.0045, 0.0015)
        dark = op("MAXIMUM", dark, op("MULTIPLY", band, ramp(fine, 0.36, 0.56)))
    mix = n("ShaderNodeMix", {}, data_type="RGBA", blend_type="MULTIPLY")
    cols = [i for i in mix.inputs if i.type == "RGBA"]
    L.new(op("MULTIPLY", dark, 0.85), mix.inputs[0])
    L.new(bs.inputs["Base Color"].links[0].from_socket, cols[0])
    cols[1].default_value = lin("#4B3A2C")
    L.new(next(o for o in mix.outputs if o.type == "RGBA"), bs.inputs["Base Color"])
    rough = bs.inputs["Roughness"].links[0].from_socket
    L.new(op("SUBTRACT", rough, op("MULTIPLY", dark, 0.22)), bs.inputs["Roughness"])                # oil shines a little


# -- the bench itself ----------------------------------------------------------------------------------------------------------
def top():
    a = Part("Top", 1521)
    stained("ub_top", ((-0.555, -0.36, 0.044), (-0.50, 0.30, 0.052), (0.42, -0.43, 0.038)))
    # planks along the bench, joints apart
    joints = ((-2.05, -1.06, -0.545, 1.12, 2.05), (-2.05, -1.02, 0.60, 1.15, 2.05), (-2.05, -1.10, -0.545, 1.04, 2.05), (-2.05, -1.14, 0.60, 1.10, 2.05), (-2.05, -1.08, -0.72, 1.06, 2.05))
    wide = (BACK - FRONT) / len(joints)
    for row, xs in enumerate(joints):
        y = FRONT + wide * (row + 0.5)
        for x0, x1 in zip(xs, xs[1:]):
            with a.fine(1.0 if max(abs(x0), abs(x1)) < 1.2 else 0.3):                              # the outer ones are for wide screens
                a.box((x1 - x0 - 0.003, wide - 0.005, 0.055), ((x0 + x1) / 2, y, -0.0275 + a.rng.uniform(-0.0015, 0.0010)), "ub_top", bevel=0.0045, segs=2, warp=0.0012, cuts=6)
            for x in (x0 + 0.035, x1 - 0.035):                                                      # two nails at each end
                for s in (-1, 1):
                    if abs(x) < 1.95 and not (row in (0, 2) and abs(x + 0.545) < 0.06):
                        a.cyl(0.0062, 0.003, (x + a.rng.uniform(-0.004, 0.004), y + s * wide * 0.28, 0.0002), "tk_iron_rust", segs=10, bevel=0.0009)
    # the strap over the joints at the left, bent down over the front edge
    for x in (-0.545, 1.06):
        a.box((0.052, BACK - FRONT + 0.012, 0.005), (x, (FRONT + BACK) / 2 - 0.004, 0.0022), "tk_iron_rust", bevel=0.0016)
        a.box((0.052, 0.005, 0.125), (x, FRONT - 0.0075, -0.058), "tk_iron_rust", bevel=0.0016)
        for y in (-0.43, -0.20, 0.03, 0.26, 0.49):
            a.nut((x, y, 0.0045), (0, 0, 1), "tk_iron", r=0.0098, washer="tk_iron_rust")
        a.nut((x, FRONT - 0.0098, -0.085), (0, -1, 0), "tk_iron", r=0.0098, washer="tk_iron_rust")
    # what the front edge rests on
    with a.fine(0.6):
        a.box((4.1, 0.055, 0.115), (0, FRONT + 0.034, -0.115), "ub_apron", bevel=0.005, segs=2, warp=0.0012, cuts=8)
    # saw cuts, chisel marks and a drilled hole or two beside the mat
    r = a.rng
    for x, y, long, turn in ((-0.585, 0.04, 0.10, 83), (-0.60, 0.07, 0.07, 78), (0.415, -0.16, 0.11, -62), (0.435, -0.12, 0.08, -57), (0.40, -0.21, 0.06, -70), (-0.36, -0.462, 0.09, 9), (0.47, -0.30, 0.09, 32),
                             (-0.40, -0.425, 0.12, 5), (-0.36, 0.44, 0.09, 20), (0.05, 0.42, 0.07, -8)):
        a.box((long, 0.0013, 0.0012), (x, y, 0.0004), "ub_cut", rot=(0, 0, math.radians(turn)), bevel=0.0)
    for x, y in ((-0.45, -0.445), (-0.415, -0.452), (0.47, 0.02), (0.44, 0.23)):
        a.cyl(0.0048, 0.0012, (x, y, 0.0008), "ub_cut", segs=12)
    # the wall behind it: boards and two iron-bound posts
    with a.fine(0.5):
        for i in range(3):
            z = -0.030 + 0.148 * (i + 0.5)
            a.box((4.1, 0.024, 0.143), (r.uniform(-0.01, 0.01), BACK + 0.018, z), "ub_wall", bevel=0.004, warp=0.002, cuts=8)
        for x in (-0.93, 0.93):
            a.box((0.085, 0.05, 0.46), (x, BACK - 0.012, 0.23), "ub_wall", bevel=0.006, segs=2)
            a.box((0.093, 0.058, 0.03), (x, BACK - 0.012, 0.06), "tk_iron_rust", bevel=0.002)
    # the camera never moves: what turns its back on it needs no room on the texture
    eye_at = FACE @ (Vector((0, -math.cos(math.radians(CAM_PITCH)), math.sin(math.radians(CAM_PITCH)))) * CAM_DIST)
    a.bm.normal_update()
    bmesh.ops.delete(a.bm, geom=[f for f in a.bm.faces if f.normal.dot(eye_at - f.calc_center_median()) < -0.02], context="FACES")
    return a


# -- what stands on it ---------------------------------------------------------------------------------------------------------
def mat_height(x, y):
    """Its soft folds: 0 in the middle where the tool lies"""
    w, d = MAT_W / 2, MAT_D / 2
    edge = max(abs(x) / w, abs(y) / d)
    k = min(1.0, max(0.0, (edge - 0.62) / 0.38))
    f = 0.0026 * k * (noise.noise(Vector((x * 7.0, y * 7.0, 3.1))) + 0.35 * noise.noise(Vector((x * 19.0, y * 19.0, 1.7)))) + 0.0012 * k
    corner = max(0.0, abs(x) / w + abs(y) / d - 1.72) / 0.28                                         # the corners have lifted a little
    return 0.0030 + min(0.0026, max(-0.0016, f) + 0.0016 * corner * corner)                            # below AItemUpgradePreviewStage's sheet with the tool's shadow (6.2 mm)


def mat(a):
    w, d, nx, ny, e = MAT_W / 2, MAT_D / 2, 56, 48, 0.0045
    t, rows = bmesh.new(), []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx * 2 - 1, j / ny * 2 - 1
            x = u * w + e * noise.noise(Vector((u * 3, v * 5, 0.4))) * abs(u) ** 6
            y = v * d + e * noise.noise(Vector((u * 5, v * 3, 7.4))) * abs(v) ** 6
            row.append(t.verts.new((x, y, mat_height(x, y))))
        rows.append(row)
    for j in range(ny):
        for i in range(nx):
            t.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i])).smooth = True
    rim = rows[0] + [r[-1] for r in rows[1:]] + rows[-1][-2::-1] + [r[0] for r in rows[-2:0:-1]]     # its thickness
    low = [t.verts.new((v.co.x * 1.001, v.co.y * 1.001, max(0.0, v.co.z - 0.0032))) for v in rim]
    for k in range(len(rim)):
        j = (k + 1) % len(rim)
        t.faces.new((rim[k], low[k], low[j], rim[j])).smooth = True
    a.add(t, "ub_mat", (*MAT, 0.0))
    # the hem's stitches
    for s in (-1, 1):
        for along, half, other in ((0, w, d), (1, d, w)):
            pts = []
            for i in range(61):
                u, o = (i / 60 * 2 - 1) * (half - 0.016), s * (other - 0.016)
                x, y = (u, o) if along == 0 else (o, u)
                pts.append(Vector((x + MAT[0], y + MAT[1], mat_height(x, y) + 0.0004)))
            a.seam(pts, [Vector((0, 0, 1))] * 60, "tk_cord", long=0.0095, gap=0.0065, r=0.0010)


def vise(a):
    red, steel, dark = "tk_red", "tk_steel", "tk_iron"
    a.lathe([(0.0, 0.0), (0.078, 0.0), (0.080, 0.004), (0.080, 0.016), (0.074, 0.021), (0.046, 0.024), (0.040, 0.030), (0.040, 0.052), (0.0, 0.052)], (0, 0, 0), red, segs=28)
    for g in (35, 145, 215, 325):
        a.nut((0.062 * math.cos(math.radians(g)), 0.062 * math.sin(math.radians(g)), 0.020), (0, 0, 1), dark, r=0.0082)
    # body behind, slide and jaw in front (towards the player)
    a.plate([(-0.046, 0.046), (0.046, 0.046), (0.046, 0.100), (0.058, 0.112), (0.058, 0.142), (-0.058, 0.142), (-0.058, 0.112), (-0.046, 0.100)], -0.022, 0.050, red, bevel=0.005)
    a.box((0.062, 0.085, 0.016), (0, 0.070, 0.128), dark, bevel=0.004, segs=2)                       # its little anvil
    a.box((0.050, 0.190, 0.040), (0, -0.085, 0.074), red, bevel=0.006, segs=2)
    a.plate([(-0.040, 0.052), (0.040, 0.052), (0.044, 0.104), (0.060, 0.114), (0.060, 0.142), (-0.060, 0.142), (-0.060, 0.114), (-0.044, 0.104)], -0.112, -0.072, red, bevel=0.005)
    for y in (-0.0245, -0.0695):                                                                    # the hard steel plates of the jaws
        a.box((0.112, 0.007, 0.026), (0, y, 0.130), steel, bevel=0.0012)
        for x in (-0.036, 0.036):
            a.screw((x, y + (0.0036 if y < -0.05 else -0.0036), 0.130), (0, 1 if y < -0.05 else -1, 0), dark, r=0.0048)
    a.cyl(0.0125, 0.120, (0, -0.235, 0.074), steel, rot=(PI / 2, 0, 0), segs=18)
    for i in range(11):                                                                             # its thread
        a.cyl(0.0142, 0.0045, (0, -0.186 - i * 0.0085, 0.074), steel, rot=(PI / 2, 0, 0), segs=18, bevel=0.0012)
    a.cyl(0.0205, 0.034, (0, -0.300, 0.074), dark, rot=(PI / 2, 0, 0), segs=20, bevel=0.003)
    tilt = Matrix.Translation((0.018, -0.300, 0.074)) @ Matrix.Rotation(math.radians(64), 4, "Y")
    with a.moved(tilt):
        a.cyl(0.0060, 0.176, (0, 0, 0), steel, segs=14)
        for s in (-1, 1):
            a.sphere(0.0115, (0, 0, s * 0.090), dark, u=14, v=9)


def oiler(a):
    a.lathe([(0.0, 0.0), (0.050, 0.0), (0.052, 0.003), (0.052, 0.040), (0.050, 0.044), (0.034, 0.064), (0.014, 0.082), (0.011, 0.090), (0.0, 0.090)], (0, 0, 0), "tk_copper", segs=30)
    a.lathe([(0.0525, 0.0), (0.0540, 0.002), (0.0540, 0.006), (0.0525, 0.008)], (0, 0, 0), "tk_brass_old", segs=30)
    a.lathe([(0.0125, 0.082), (0.0155, 0.084), (0.0155, 0.096), (0.0110, 0.099)], (0, 0, 0), "tk_brass", segs=16)
    a.tube([(0, 0, 0.094), (0.004, 0, 0.115), (0.022, 0, 0.140), (0.052, 0, 0.158), (0.088, 0, 0.166)], 0.0042, "tk_brass_old", segs=10, smooth_path=5)
    a.tube([(-0.050, 0, 0.020), (-0.074, 0, 0.030), (-0.074, 0, 0.056), (-0.040, 0, 0.060)], 0.0036, "tk_copper", segs=8, smooth_path=5)


def nail(a, p, d, long=0.052, r=0.0014, mat_="tk_steel"):
    d = Vector(d).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    p = Vector(p)
    a.cyl(r, long, p + d * long / 2, mat_, rot=q, segs=7)
    a.cyl(r * 2.5, 0.0013, p + d * long, mat_, rot=q, segs=9)
    a.cyl(0.0002, 0.005, p - d * 0.0025, mat_, rot=q, segs=7, r2=r)                                 # its point


def can_of_nails(a):
    a.lathe([(0.0, 0.004), (0.0365, 0.004), (0.0365, 0.084), (0.0385, 0.086), (0.0398, 0.084), (0.0385, 0.081), (0.0380, 0.056), (0.0390, 0.053), (0.0380, 0.050), (0.0380, 0.030), (0.0390, 0.027), (0.0380, 0.024),
             (0.0380, 0.003), (0.0395, 0.0), (0.0, 0.0)], (0, 0, 0), "ub_tin", segs=30)
    r = a.rng
    for i in range(17):
        g, far = r.uniform(0, 2 * PI), 0.028 * math.sqrt(r.random())
        lean = Vector((math.cos(g), math.sin(g), 0)) * r.uniform(0.05, 0.42)
        nail(a, Vector((math.cos(g) * far * 0.55, math.sin(g) * far * 0.55, 0.012 + r.uniform(0, 0.02))), lean + Vector((0, 0, 1)), long=0.072 + r.uniform(0, 0.014), r=0.0017, mat_=r.choice(("tk_steel", "tk_iron_rust", "tk_steel")))


def whetstone(a):
    a.box((0.205, 0.074, 0.016), (0, 0, 0.0105), "ub_apron", bevel=0.003, segs=2)
    for x in (-0.09, 0.09):
        a.box((0.018, 0.074, 0.006), (x, 0, 0.0025), "ub_apron", bevel=0.001)
    t, n = [], 14                                                                                    # hollowed out by years of use
    for i in range(n + 1):
        u = i / n * 2 - 1
        h = 0.0315 - 0.0052 * (1 - u * u) + (0.0004 if i % 2 else 0)
        t.append([(u * 0.088, -0.026, 0.0175), (u * 0.088, 0.026, 0.0175), (u * 0.088, 0.0275, h - 0.002), (u * 0.088, 0.0255, h), (u * 0.088, -0.0255, h), (u * 0.088, -0.0275, h - 0.002)])
    a.loft(t, "ub_stone", angle=0.7)


def shaving(a, p, turn, r0=0.0085, turns=1.7, wide=0.011):
    """A curl of wood off the plane"""
    t, n = bmesh.new(), int(turns * 14)
    for side, o in ((1, 0.0), (-1, 0.00045)):
        rows = []
        for i in range(n + 1):
            g = 2 * PI * turns * i / n
            r = r0 * (0.55 + 0.75 * i / n) - o
            rows.append([t.verts.new((r * math.cos(g), s * wide / 2 + 0.010 * i / n, r0 * 1.3 + r * math.sin(g))) for s in (-1, 1)])
        for p0, p1 in zip(rows, rows[1:]):
            f = (p0[0], p0[1], p1[1], p1[0])
            t.faces.new(f if side > 0 else f[::-1]).smooth = True
    a.add(t, "ub_shaving", p, (0, 0, turn))


def rack(a):
    """A rail with holes on the wall, handles up"""
    a.box((0.70, 0.052, 0.024), (0, 0.0, 0.074), "ub_apron", bevel=0.004, segs=2, warp=0.0008, cuts=4)
    for x in (-0.30, 0.30):
        a.plate([(0.026, 0.062), (0.026, 0.010), (-0.020, 0.062)], x - 0.007, x + 0.007, "tk_iron_rust", bevel=0.0015, axis="X")
    ash = lambda x, z0, k=1.0: a.lathe([(0.0, z0), (0.0085 * k, z0), (0.0105 * k, z0 + 0.012), (0.0095 * k, z0 + 0.035), (0.0125 * k, z0 + 0.070), (0.0110 * k, z0 + 0.088), (0.0060 * k, z0 + 0.096), (0.0, z0 + 0.097)],
                                       (x, 0, 0), "tk_wood_ash", segs=18)
    for x, k, wide in ((-0.285, 1.0, 0.010), (-0.225, 1.12, 0.015), (-0.160, 1.2, 0.022)):            # chisels, narrow to wide
        ash(x, 0.092, k)
        a.lathe([(0.0092 * k, 0.086), (0.0098 * k, 0.088), (0.0098 * k, 0.097), (0.0090 * k, 0.099)], (x, 0, 0), "tk_brass_old", segs=16)
        a.box((wide, 0.0055, 0.092), (x, 0, 0.040), "tk_steel", bevel=0.0012)
    for x, col in ((-0.085, "tk_red"), (-0.030, "ub_yellow"), (0.022, "tk_red")):                    # screwdrivers
        n = 12
        rows = []
        for z, r0 in ((0.088, 0.0060), (0.092, 0.0088), (0.108, 0.0080), (0.116, 0.0104), (0.158, 0.0110), (0.170, 0.0098), (0.175, 0.0060)):
            rows.append([(math.cos(2 * PI * k / n) * r0 * (1.0 if k % 2 else 0.88), math.sin(2 * PI * k / n) * r0 * (1.0 if k % 2 else 0.88), z) for k in range(n)])
        with a.at(x, 0):
            a.loft(rows, col, angle=0.9)
            a.cyl(0.0032, 0.080, (0, 0, 0.050), "tk_steel", segs=10)
    with a.at(0.105, 0):                                                                             # a rasp
        a.lathe([(0.0, 0.092), (0.0105, 0.092), (0.0118, 0.104), (0.0098, 0.140), (0.0120, 0.166), (0.0080, 0.178), (0.0, 0.179)], (0, 0, 0), "tk_wood_old", segs=16)
        a.box((0.024, 0.006, 0.090), (0, 0, 0.041), "tk_iron", bevel=0.0012)
    with a.at(0.20, 0):                                                                              # pliers, their two arms over the rail
        for s in (-1, 1):
            a.tube([(s * 0.004, -0.004 * s, 0.040), (s * 0.010, -0.004 * s, 0.064), (s * 0.017, -0.004 * s, 0.100), (s * 0.021, -0.004 * s, 0.140), (s * 0.016, -0.004 * s, 0.172)], 0.0062, "tk_rubber", segs=10, smooth_path=4)
            a.box((0.011, 0.010, 0.040), (s * 0.0062, 0, 0.026), "tk_steel", bevel=0.002)


def toolbox(a):
    """Only a wide screen sees it, left of everything"""
    a.box((0.42, 0.20, 0.15), (0, 0, 0.078), "tk_green", bevel=0.007, segs=2)
    a.box((0.43, 0.21, 0.030), (0, 0, 0.165), "tk_green", bevel=0.009, segs=2)
    for x in (-0.12, 0.12):
        a.box((0.036, 0.010, 0.040), (x, -0.104, 0.146), "tk_steel", bevel=0.003)
    a.tube([(-0.10, 0, 0.178), (-0.10, 0, 0.214), (0.10, 0, 0.214), (0.10, 0, 0.178)], 0.0075, "tk_iron", segs=10, smooth_path=4)


def crate(a):
    """And this on the right: round stock for handles"""
    for i, (x, y, z) in enumerate(((0, -0.075, 0.019), (0.02, -0.030, 0.019), (-0.03, 0.016, 0.019), (0.01, -0.052, 0.053), (-0.01, -0.006, 0.053))):
        a.cyl(0.0185, 0.66 + 0.04 * (i % 3), (x, y, z), "tk_wood_ash", rot=(0, PI / 2, 0.03 * (i - 2)), segs=16, bevel=0.002)


def kit_():
    a = Part("Kit", 1522)
    stained("ub_mat")
    mat(a)
    r = a.rng
    with a.at(0.375, 0.500, 0.0, 24):
        vise(a)
    with a.at(-0.475, 0.455, 0.0, 28):
        oiler(a)
    with a.at(-0.345, 0.475):
        can_of_nails(a)
    with a.at(-0.165, 0.462, 0.0, -7):
        whetstone(a)
    with a.at(-0.02, BACK - 0.034):
        rack(a)
    for x, y, g in ((0.085, 0.435, 25), (0.120, 0.470, 100), (0.150, 0.425, 160), (0.055, 0.468, 200), (-0.330, 0.402, 70), (0.415, -0.300, 20), (0.440, -0.270, 140), (0.175, 0.405, 60)):
        shaving(a, (x, y, 0.0), math.radians(g), r0=r.uniform(0.006, 0.0095), turns=r.uniform(1.2, 2.0), wide=r.uniform(0.008, 0.013))
    for x, y, g in ((-0.285, 0.418, 40), (-0.262, 0.408, 110), (0.225, 0.440, -20), (-0.545, 0.150, 75), (0.405, 0.080, 130), (0.425, 0.115, 60), (0.340, -0.440, 8), (0.372, -0.452, 150)):
        d = Vector((math.cos(math.radians(g)), math.sin(math.radians(g)), 0.03))
        nail(a, (x, y, 0.0019), d, long=r.uniform(0.040, 0.056), r=0.0016, mat_=r.choice(("tk_steel", "tk_iron_rust")))
    for x, y in ((-0.585, -0.17), (-0.572, -0.145), (0.455, 0.205)):                                  # nuts that rolled away
        a.nut((x, y, 0.0), (0, 0, 1), "tk_brass", r=0.0085)
    with a.fine(0.5):
        with a.at(-1.32, 0.36, 0.0, 8):
            toolbox(a)
        with a.at(1.35, 0.40, 0.0, -6):
            crate(a)
    return a


def hammer():
    """The smith's hammer. Its own middle is that of the head, so that it can strike"""
    a = Part("Hammer", 1523)
    rows = lambda half, chamfer, x: [(x, -half + chamfer, -half), (x, half - chamfer, -half), (x, half, -half + chamfer), (x, half, half - chamfer), (x, half - chamfer, half), (x, -half + chamfer, half), (x, -half, half - chamfer), (x, -half, -half + chamfer)]
    a.loft([rows(0.0165, 0.005, -0.054), rows(0.0188, 0.005, -0.051), rows(0.0188, 0.0055, -0.034), rows(0.0140, 0.005, -0.024), rows(0.0170, 0.004, -0.012), rows(0.0170, 0.004, 0.014), rows(0.0140, 0.004, 0.024)], "tk_iron", bevel=0.0012, angle=0.5)
    # the peen: a wedge across the handle
    wedge = lambda x, ty, tz: [(x, -ty, -tz * 0.7), (x, -ty * 0.7, -tz), (x, ty * 0.7, -tz), (x, ty, -tz * 0.7), (x, ty, tz * 0.7), (x, ty * 0.7, tz), (x, -ty * 0.7, tz), (x, -ty, tz * 0.7)]
    a.loft([wedge(0.022, 0.0145, 0.0140), wedge(0.040, 0.0150, 0.0090), wedge(0.052, 0.0150, 0.0035), wedge(0.0545, 0.0140, 0.0020)], "tk_iron", bevel=0.0008, angle=0.5)
    a.box((0.0016, 0.030, 0.030), (-0.0548, 0, 0), "tk_edge", bevel=0.0006)
    sections = []
    for y, wx, wz in ((0.022, 0.0068, 0.0100), (0.012, 0.0072, 0.0105), (-0.030, 0.0076, 0.0112), (-0.100, 0.0078, 0.0118), (-0.180, 0.0096, 0.0138), (-0.250, 0.0106, 0.0146), (-0.290, 0.0104, 0.0142), (-0.306, 0.0092, 0.0124), (-0.310, 0.0070, 0.0100)):
        sections.append([(wx * math.cos(2 * PI * k / 14), y, wz * math.sin(2 * PI * k / 14)) for k in range(14)])
    a.loft(sections, "tk_wood_ash", angle=0.9)
    for y in (-0.198, -0.216, -0.234):                                                               # leather round the grip
        a.lathe([(0.0112, -0.007), (0.0128, -0.0055), (0.0128, 0.0055), (0.0112, 0.007)], (0, y, 0), "tk_leather", rot=Matrix.Rotation(PI / 2, 4, "X") @ Matrix.Diagonal((1, 1.28, 1, 1)), segs=16)
    return a


PARTS = {"top": (top, 2048), "kit": (kit_, 2048), "hammer": (hammer, 512)}


def eye(size=(1920, 1080), samples=64):
    """The page's own camera and light -> Saved/UpgradeBench"""
    sc = bpy.context.scene
    c = bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
    c.data.angle = math.radians(CAM_FOV)
    sc.collection.objects.link(c)
    p = math.radians(CAM_PITCH)
    at = Vector((0, -math.cos(p), math.sin(p))) * CAM_DIST
    c.matrix_world = FACE @ (Matrix.Translation(at) @ at.to_track_quat("Z", "Y").to_matrix().to_4x4())
    sc.camera = c
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
    if bg is None:
        bg, o = sc.world.node_tree.nodes.new("ShaderNodeBackground"), sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
        sc.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.42, 0.50, 0.62, 1), 0.35
    for e, power, wide, col in (((-0.9, 0.55, 1.5), 48, 0.22, (1, 0.80, 0.55)), ((1.4, -1.2, 1.4), 9, 0.8, (0.75, 0.86, 1))):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.data.color = power, wide, col
        sc.collection.objects.link(l)
        l.matrix_world = FACE @ (Matrix.Translation(e) @ (Vector(e)).to_track_quat("Z", "Y").to_matrix().to_4x4())
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size


def draft(tool):
    me = []
    for name, (make, _) in PARTS.items():                                                            # each part wipes the scene: keep the meshes in a file
        ob = make().done(bake=False)
        if name == "hammer":
            ob.matrix_world = FACE @ Matrix.Translation((-0.06, -0.438, 0.019)) @ Matrix.Rotation(math.radians(84), 4, "Z") @ FACE.inverted()
        path = os.path.join(LOOK, "draft_%s.blend" % name)
        bpy.data.libraries.write(path, {ob}, fake_user=True)
        me.append(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for path in me:
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = src.objects
        for ob in dst.objects:
            bpy.context.scene.collection.objects.link(ob)
        os.remove(path)
    if tool:
        tk.OUT = TOOLS
        for o in tk.baked("SM_Tool_" + tool):
            o.matrix_world = FACE @ Matrix.Translation((-0.25, -0.30, 0.085)) @ Matrix.Rotation(math.radians(-38), 4, "Z") @ Matrix.Rotation(-PI / 2, 4, "X") @ o.matrix_world
    eye()
    bpy.context.scene.render.filepath = os.path.join(LOOK, "draft.png")
    bpy.ops.render.render(write_still=True)


def shade():
    """The shadows of what stands on the bench go into the colours of the planks and of the things themselves: the lamp of the page
    casts none (a player with low shadow quality has none either). Colours without them: Saved/UpgradeBench/plain_*.png"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tk.OUT = OUT
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 128, False
    obs = {n: tk.baked("SM_UpgradeBench_" + n)[0] for n in ("Top", "Kit")}
    lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "AREA"))                         # AItemUpgradePreviewStage::KeyLight
    lamp.data.shape, lamp.data.size, lamp.data.energy = "DISK", 0.26, 60
    sc.collection.objects.link(lamp)
    at = Vector(LAMP)
    lamp.matrix_world = FACE @ (Matrix.Translation(at) @ at.to_track_quat("Z", "Y").to_matrix().to_4x4())
    white = bpy.data.materials.new("white")
    white.use_nodes = True
    nt = white.node_tree
    nt.nodes.clear()
    end, plain, glow, ao, tx = (nt.nodes.new("ShaderNode" + k) for k in ("OutputMaterial", "BsdfDiffuse", "Emission", "AmbientOcclusion", "TexImage"))
    plain.inputs["Color"].default_value = (1, 1, 1, 1)
    ao.samples, ao.inputs["Distance"].default_value = 32, 0.16
    nt.links.new(ao.outputs["AO"], glow.inputs["Color"])
    nt.nodes.active = tx
    size = PARTS["top"][1]
    sc.render.bake.margin = 6
    sc.render.bake.use_pass_direct, sc.render.bake.use_pass_indirect, sc.render.bake.use_pass_color = True, False, False
    for o in obs.values():
        o.data.materials[0] = white

    def look(ob, kind, shader):
        im = bpy.data.images.new("b", size, size, float_buffer=True, is_data=True)
        tx.image = im
        nt.links.new(shader.outputs[0], end.inputs["Surface"])
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type=kind)
        px = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        return px.reshape(-1, 4)[:, 0]

    for name, ob in obs.items():
        near = look(ob, "EMIT", glow)
        lamp.data.use_shadow = True
        lit = look(ob, "DIFFUSE", plain)
        lamp.data.use_shadow = False
        free = look(ob, "DIFFUSE", plain)
        cast = np.where(free > free.max() * 0.03, np.clip(lit / np.maximum(free, 1e-6), 0, 1), 1.0)
        k = (0.34 + 0.66 * cast) * (0.45 + 0.55 * near)
        im = bpy.data.images.load(os.path.join(LOOK, "plain_%s.png" % name))
        px = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        px[:, :3] *= np.power(k, 1 / 2.2)[:, None]                                                  # the file holds sRGB values
        im.pixels.foreach_set(px.ravel())
        im.filepath_raw, im.file_format = os.path.join(kit.TEX, "T_UpgradeBench_%s_BC.png" % name), "PNG"
        im.save()
        print("[G152] shadows in %s: %.2f of its light on average" % (name, k.mean()))


if __name__ == "__main__":
    os.makedirs(LOOK, exist_ok=True)
    os.makedirs(kit.TEX, exist_ok=True)
    ask = tk.words()
    if ask[:1] == ["draft"]:
        draft(ask[1] if len(ask) > 1 else "")
    else:
        for name, (make, size) in PARTS.items():
            if not ask or name in ask:
                make().done(tex=size, samples=16)
                if name != "hammer":
                    shutil.copyfile(os.path.join(kit.TEX, "T_UpgradeBench_%s_BC.png" % name.title()), os.path.join(LOOK, "plain_%s.png" % name.title()))
        if ask != ["hammer"]:
            shade()
