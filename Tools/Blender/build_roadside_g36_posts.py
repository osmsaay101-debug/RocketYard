"""
Things that stand along the roads and in the strait (G-36): power pole and its wires, signpost, lantern post (T_Road_Posts),
guard tower (T_Road_Tower), sea buoy and the float line between buoys (T_Road_Sea).

  blender.exe --background --factory-startup --python build_roadside_g36_posts.py -- [posts tower sea] [q=0.5]

Metres, Z up. Where the poles stand is in roadside_g36.json (Unreal cm), the same file the import script reads.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403

PLAN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "roadside_g36.json"), encoding="utf-8"))
T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
style("pole_wood", like="pile", a="#75614C", b="#43372B", under="#A28D70", dust=0.5)
style("tar", like="wood_dark", a="#4A3E33", b="#2D2620", under="#8E7B63", dust=0.6)
style("post_log", like="pile", a="#86705A", b="#54443A", under="#B8A385", dust=0.8)
style("arrow_wood", like="wood_pale", a="#B39A74", b="#85694A", under="#D8C39C", wear=0.6, dust=0.0)
style("danger", like="paint_yellow", a="#D6A531", b="#B5882A", wear=0.45, rust=0.3, dust=0.0)
style("lantern_iron", like="steel_dark", a="#4A4744", b="#353230", under="#8A8279", rust=0.6, wear=0.6, dust=0.0)
style("stone", like="concrete", a="#8F877A", b="#665F55", wear=0.6, dust=0.6)
INSUL = (-0.85, 0.0, 0.85)
WIRE_Z = 6.80


def pole(s):
    o = s.begin("pole")
    s.density = 0.55
    s.limb((0, 0, -0.9), (0.0, 0.0, 7.2), 0.165, 0.115, "pole_wood", wob=0.008, n=8, segs=12)
    s.density = 0.9
    s.lathe([(0.115, 0), (0.135, 0.0), (0.13, 0.03), (0.0, 0.085)], (0, 0, 7.18), "lantern_iron", segs=12)
    s.box((0.12, 2.10, 0.14), (0.165, 0, 6.55), "tar", bevel=0.010)
    for sy in (1, -1):
        s.beam((0.235, sy * 0.62, 6.50), (0.13, sy * 0.02, 5.98), 0.045, 0.010, "lantern_iron", up=(1, 0, 0), bevel=0)
        s.rivet((0.2255, sy * 0.62, 6.52), (1, 0, 0), 0.016)
        s.rivet((0.2255, sy * 0.05, 6.55), (1, 0, 0), 0.020)
        s.box((0.016, 0.06, 0.16), (0.166, sy * 1.052, 6.55), "lantern_iron", rot=(0, 0, PI / 2), bevel=0)
    for y in INSUL:
        s.cyl(0.011, 0.12, (0.165, y, 6.66), "lantern_iron", segs=6)
        s.lathe([(0.0, 0.0), (0.028, 0.0), (0.030, 0.02), (0.056, 0.022), (0.052, 0.045), (0.032, 0.055), (0.050, 0.062), (0.046, 0.085), (0.026, 0.094), (0.028, 0.115), (0.036, 0.125), (0.026, 0.145), (0.0, 0.148)],
                (0.165, y, 6.68), "porcelain", segs=12)
    for k in range(9):                                                             # steps for the electrician, left and right in turn
        z, sg = 2.4 + 0.42 * k, 1 if k % 2 else -1
        s.tube([(0.0, sg * 0.12, z), (0.0, sg * 0.26, z), (0.0, sg * 0.265, z + 0.035)], 0.010, "lantern_iron", segs=6)
    for z in (1.0, 5.98, 2.05):
        r = 0.163 - (z + 0.9) / 8.1 * 0.05
        s.lathe([(r - 0.004, -0.02), (r + 0.006, -0.02), (r + 0.006, 0.02), (r - 0.004, 0.02)], (0, 0, z), "lantern_iron", segs=12)
    s.prism([(-0.15, -0.13), (0.15, -0.13), (0.0, 0.14)], 0.006, "danger", (0.158, 0, 1.78), rot=(PI / 2, 0, PI / 2))
    s.box((0.010, 0.10, 0.14), (0.158, 0.0, 2.05), "galv", bevel=0.002)
    s.tube([(-0.165, 0.03, 0.0), (-0.160, 0.03, 1.5), (-0.145, 0.03, 4.0), (-0.12, 0.03, 6.3), (-0.06, 0.12, 6.75), (0.165, 0.0, 6.84)], 0.009, "black_rubber", segs=5, smooth_path=2)
    for k in range(5):                                                             # stones packed round the foot
        a = 1.26 * k + 0.3
        s.lump(s.u(0.07, 0.11), (0.20 * math.cos(a), 0.20 * math.sin(a), 0.22), "stone", (1, 1, 0.7), sub=1, rough=0.3)
    p = Paint("danger", o)                                                         # a lightning bolt on the warning plate
    y, z = p.m("SUBTRACT", p.y, 0.0), p.m("SUBTRACT", p.z, 1.765)
    a = p.m("ADD", y, p.m("MULTIPLY", z, -0.45))
    b1 = p.mul(p.m("GREATER_THAN", z, -0.008), p.m("LESS_THAN", p.absv(p.m("SUBTRACT", a, -0.016)), 0.014), p.m("LESS_THAN", z, 0.07))
    b2 = p.mul(p.m("LESS_THAN", z, 0.008), p.m("LESS_THAN", p.absv(p.m("SUBTRACT", a, 0.016)), 0.014), p.m("GREATER_THAN", z, -0.075))
    p.put(p.m("MAXIMUM", b1, b2), lin("#1C1916"), 0.7)


def sign(s):
    o = s.begin("sign")
    s.density = 0.8
    s.limb((0, 0, -0.7), (0.02, 0.01, 2.84), 0.115, 0.085, "post_log", wob=0.012, n=6, segs=11)
    s.cyl(0.080, 0.012, (0.02, 0.01, 2.845), "endgrain", segs=11)
    for k in range(6):
        a = 1.05 * k
        s.lump(s.u(0.08, 0.13), (0.17 * math.cos(a), 0.17 * math.sin(a), 0.25), "stone", (1, 1, 0.75), sub=1, rough=0.3)
    s.density = 1.2
    for (ang, z, L, mat) in ((0, 2.45, 0.93, "arrow_wood"), (-90, 2.05, 0.90, "arrow_wood"), (135, 1.68, 0.95, "arrow_wood")):
        with s.at((0, 0, z), (0, 0, math.radians(ang))):
            a, b = -0.20, L
            for dz in (0.062, -0.062):                                             # two boards, cut to a point
                pts = [(a + s.u(-0.02, 0.02), -0.058), (b - (0.10 if dz < 0 else 0.0), -0.058), (b - (0.0 if dz < 0 else 0.10), 0.058), (a + s.u(-0.02, 0.02), 0.058)]
                s.prism(pts, 0.028, mat, (0, -0.118, dz), rot=(PI / 2, 0, 0), bevel=0.004)
            s.box((0.05, 0.022, 0.22), (0.62, -0.094, 0), "tar", bevel=0.003)
            for x in (-0.035, 0.035):
                for dz in (0.065, -0.065):
                    s.rivet((x, -0.133, dz), (0, -1, 0), 0.010)
            for dz in (0.065, -0.065):
                s.rivet((0.62, -0.133, dz), (0, -1, 0), 0.007)
    p = Paint("arrow_wood", o)                                                     # a painted arrow on each board: the same post stands in four places
    for (ang, z0, L) in ((0, 2.45, 0.93), (-90, 2.05, 0.90), (135, 1.68, 0.95)):
        a = math.radians(ang)
        x = p.m("ADD", p.mul(p.x, math.cos(a)), p.mul(p.y, math.sin(a)))
        z = p.m("SUBTRACT", p.z, z0)
        near = p.m("LESS_THAN", p.absv(z), 0.13)
        shaft = p.mul(p.m("LESS_THAN", p.absv(z), 0.020), p.m("GREATER_THAN", x, 0.13), p.m("LESS_THAN", x, 0.64))
        head = p.mul(p.m("LESS_THAN", p.m("ADD", p.absv(z), p.m("MULTIPLY", p.m("SUBTRACT", x, 0.60), 0.45)), 0.085), p.m("GREATER_THAN", x, 0.60))
        mask = p.mul(near, p.m("MAXIMUM", shaft, head), p.ramp(p.noise(16.0, 8.0), 0.34, 0.42))
        p.put(mask, lin("#E4DCC8"), 0.7)


def lantern(s):
    s.begin("lantern")
    s.density = 0.8
    s.box((0.30, 0.30, 0.16), (0, 0, 0.08), "stone", bevel=0.02)
    s.box((0.12, 0.12, 2.52), (0, 0, 1.36), "tar", bevel=0.010)
    s.lathe([(0.0, 0.065), (0.075, 0.0), (0.085, -0.02), (0.0, -0.02)], (0, 0, 2.64), "lantern_iron", segs=4, rot=(0, 0, PI / 4))
    s.box((0.145, 0.145, 0.05), (0, 0, 0.22), "lantern_iron", bevel=0.004)
    s.beam((-0.06, 0, 2.48), (0.57, 0, 2.48), 0.05, 0.06, "lantern_iron", bevel=0.004)
    s.tube([(0.06, 0, 2.08), (0.12, 0, 2.26), (0.24, 0, 2.39), (0.40, 0, 2.45)], 0.012, "lantern_iron", segs=7, smooth_path=3)
    s.box((0.02, 0.07, 0.10), (0.065, 0, 2.08), "lantern_iron", bevel=0.003)
    for z in (2.43, 2.53):
        s.box((0.145, 0.145, 0.02), (0, 0, z), "lantern_iron", bevel=0.003)
    s.tube([(0.50 + 0.016 * math.cos(a), 0, 2.425 + 0.03 * math.sin(a)) for a in (k * PI / 4 for k in range(8))], 0.005, "lantern_iron", segs=5, closed=True)
    s.density = 1.6
    c = (0.50, 0)
    s.lathe([(0.0, 0.10), (0.022, 0.092), (0.03, 0.07), (0.026, 0.055), (0.125, 0.0), (0.135, -0.012), (0.10, -0.012), (0.0, 0.0)], (c[0], c[1], 2.315), "lantern_iron", segs=12)
    s.lathe([(0.0, 0.0), (0.12, 0.0), (0.125, -0.015), (0.105, -0.035), (0.05, -0.045), (0.0, -0.045)], (c[0], c[1], 2.07), "lantern_iron", segs=12)
    for k in range(6):
        a = PI / 3 * k + 0.2
        s.tube([(c[0] + 0.098 * math.cos(a), 0.098 * math.sin(a), 2.06), (c[0] + 0.108 * math.cos(a), 0.108 * math.sin(a), 2.19), (c[0] + 0.098 * math.cos(a), 0.098 * math.sin(a), 2.31)], 0.0055, "lantern_iron", segs=5)
    for z in (2.15, 2.24):
        s.lathe([(0.102, -0.006), (0.112, 0.0), (0.102, 0.006)], (c[0], c[1], z), "lantern_iron", segs=12)


def posts(q):
    s = Parts("Road_Posts", 40)
    pole(s)
    sign(s)
    lantern(s)
    s.begin("wire")
    s.density = 2.0
    s.cyl(0.02, 0.5, (0, 0, 0), "black_rubber", segs=5)
    s.bake(int(1024 * q))
    s.solid("SM_PowerPole", (0, 0, 3.15), (0.30, 0.30, 8.1))
    s.solid("SM_PowerPole", (0.165, 0, 6.6), (0.14, 2.1, 0.3))
    s.solid("SM_RoadSignpost", (0.01, 0, 1.2), (0.22, 0.22, 3.4))
    for a, z in ((0, 2.45), (-90, 2.05), (135, 1.68)):
        a = math.radians(a)
        c, n = math.cos(a), math.sin(a)
        s.solid("SM_RoadSignpost", (0.37 * c + 0.11 * n, 0.37 * n - 0.11 * c, z), (1.12, 0.05, 0.25), a)
    s.solid("SM_NightGuide_LanternPost", (0, 0, 1.32), (0.16, 0.16, 2.64))
    s.solid("SM_NightGuide_LanternPost", (0.30, 0, 2.48), (0.56, 0.06, 0.07))
    s.solid("SM_NightGuide_LanternPost", (0.50, 0, 2.21), (0.22, 0.22, 0.38))
    s.export("SM_PowerPole", [("pole", None)], cam=(1.0, -0.5, 0.15), shots=[("top", (1, -0.6, 0.2), (0.1, 0, 6.5), 0.7), ("foot", (1, -0.3, 0.2), (0.1, 0, 1.3), 0.8)])
    s.export("SM_RoadSignpost", [("sign", None)], cam=(0.5, -1.0, 0.15), shots=[("near", (0.3, -1.0, 0.1), (0.3, 0, 2.2), 0.5)])

    def glass(bm, uv, first):
        def g(t):
            w = bmesh.ops.create_cone(t, cap_ends=True, segments=10, radius1=0.082, radius2=0.082, depth=0.225)["verts"]
            for v in w:
                v.co += Vector((0.50, 0, 2.185))
        tint(bm, uv, g, first)
        return ["M_NightGuide_Glow"]
    s.export("SM_NightGuide_LanternPost", [("lantern", None)], glass, cam=(0.8, -1.0, 0.2), shots=[("near", (0.6, -1.0, 0.2), (0.35, 0, 2.3), 0.35)])
    wires(s)


def wires(s):
    """All spans as one mesh in the frame of the map, moved by `wires_at`: three-sided, sagging by three per cent."""
    org = PLAN["wires_at"]
    a, b, _ = s.tags["wire"]
    lay = s.src.loops.layers.uv.active
    side = max(s.src.faces[a:b], key=lambda f: f.calc_area())
    spot = sum((l[lay].uv for l in side.loops), Vector((0, 0))) / len(side.loops)

    def point(p, y):                                                               # Unreal cm -> mesh metres
        x0, y0, z0, yaw = PLAN["poles"][p]
        c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        lx, ly = 16.5, y * 100
        w = (x0 + lx * c - ly * n, y0 + lx * n + ly * c, z0 + WIRE_Z * 100)
        return Vector(((w[0] - org[0]) / 100, -(w[1] - org[1]) / 100, (w[2] - org[2]) / 100))
    bm_pts = []
    for p, r in PLAN["spans"]:
        A = [point(p, y) for y in INSUL]
        B = [point(r, y) for y in INSUL] if not isinstance(r, list) else [Vector(((r[0] - org[0]) / 100 + dx, -(r[1] - org[1]) / 100 + dy, (r[2] - org[2]) / 100)) for dx, dy in ((-0.2, 0.2), (0, 0), (0.2, -0.2))]
        perm = min(((0, 1, 2), (2, 1, 0)), key=lambda k: sum((A[i] - B[j]).length for i, j in enumerate(k)))      # never crossed
        for i, j in enumerate(perm):
            bm_pts.append((A[i], B[j], 0.028 + 0.004 * (i - 1)))

    def build(bm, uv, first):
        for P, Q, sag in bm_pts:
            L, n = (Q - P).length, 12
            side_ = (Q - P).cross(Vector((0, 0, 1))).normalized()
            rings = []
            for k in range(n + 1):
                t = k / n
                c = P.lerp(Q, t) - Vector((0, 0, sag * L * 4 * t * (1 - t)))
                rings.append([bm.verts.new(c + (side_ * math.cos(a_) + Vector((0, 0, 1)) * math.sin(a_)) * 0.016) for a_ in (PI / 2, PI * 7 / 6, PI * 11 / 6)])
            for u, v in zip(rings, rings[1:]):
                for k in range(3):
                    f = bm.faces.new((u[k], v[k], v[(k + 1) % 3], u[(k + 1) % 3]))
                    f.smooth = True
                    for l in f.loops:
                        l[uv].uv = spot
        return []
    s.export("SM_PowerWires", [], build, show=False)


# ---- guard tower ---------------------------------------------------------------------------------------------------------
style("tower_leg", like="pole_wood", a="#7F6950", b="#4C3E30")
style("tower_board", like="deck_brown", a="#8E7557", b="#5C4936", under="#BBA27E", wear=0.6, dust=0.0)
style("tower_board2", like="deck_grey", wear=0.6, dust=0.0)
style("tower_tin", like="sheet_rust", a="#75533E", b="#8C5733", under="#8F8B85", rust=0.65)
style("tower_tin2", like="sheet_tin", rust=0.75)
style("sandbag", like="burlap", a="#A8946C", b="#857250", dust=0.2)
style("lamp_house", like="paint_green", a="#4E5C48", b="#3B4738", rust=0.45, dust=0.0)


def tower(q):
    s = Parts("Road_Tower", 41)
    leg = lambda z: 1.75 - 0.6 * z / 6.7                                           # half distance of the legs at height z
    s.begin("leg")                                                                 # the leg at +x, -y
    s.density = 0.5
    s.limb((leg(-0.35), -leg(-0.35), -0.35), (leg(6.5), -leg(6.5), 6.5), 0.125, 0.105, "tower_leg", wob=0.01, n=6, segs=11)
    s.lathe([(0.0, 0.0), (0.24, 0.0), (0.26, -0.05), (0.27, -0.5), (0.0, -0.5)], (leg(0), -leg(0), 0.10), "stone", segs=9)
    s.begin("face")                                                                # bracing of one side, at y = -leg
    for z0, z1 in ((0.55, 3.05), (3.25, 5.75)):
        for k, o in ((1, 0.05), (-1, -0.05)):
            s.beam((-k * leg(z0), -leg(z0) - 0.09 - o, z0), (k * leg(z1), -leg(z1) - 0.09 - o, z1), 0.045, 0.15, "tower_board", up=(0, 1, 0), bevel=0.005)
        zc = (z0 + z1) / 2
        s.rivet((0, -leg(zc) - 0.163, zc + 0.02), (0, -1, 0), 0.026, "lantern_iron")
    for z in (3.15, 5.9):
        s.box((2 * leg(z) + 0.45, 0.07, 0.17), (0, -leg(z) - 0.10, z), "tower_board2", rot=(0.0, s.u(-0.01, 0.01), 0), bevel=0.006)
        for sx in (1, -1):
            s.rivet((sx * leg(z), -leg(z) - 0.135, z), (0, -1, 0), 0.024, "lantern_iron")
    s.begin("floor")
    s.density = 0.3
    for y in (-1.25, 0.0, 1.25):
        s.box((3.6, 0.12, 0.18), (0, y, 6.42), "beam", bevel=0)
    for i in range(15):
        s.box((0.232, 3.60 + s.u(-0.05, 0.05), 0.05), (-1.68 + 0.24 * i, 0, 6.62), ("tower_board", "tower_board2")[i * 7 % 3 == 0], bevel=0.005)
    s.begin("side")                                                                # one wall of the cabin, at y = -1.75
    s.density = 0.6
    for i in range(5):
        z = 6.74 + 0.215 * i
        s.box((3.56 + s.u(-0.06, 0.04), 0.035, 0.205), (s.u(-0.02, 0.02), -1.77, z), ("tower_board", "tower_board2", "tower_board")[i % 3], rot=(0, s.u(-0.006, 0.006), 0), bevel=0.005)
        for x in (-1.66, 0.0, 1.66):
            s.rivet((x, -1.7875, z), (0, -1, 0), 0.010)
    s.box((3.64, 0.14, 0.05), (0, -1.75, 7.83), "tower_board2", bevel=0.008)
    s.box((0.10, 0.06, 1.1), (0, -1.72, 7.25), "tower_leg", bevel=0.004)
    for tag, sx, top in (("corner_hi", 1, 9.50), ("corner_lo", -1, 8.92)):           # roof posts, long ones on +x
        s.begin(tag)
        s.box((0.14, 0.14, top - 6.6), (sx * 1.66, -1.66, (top + 6.6) / 2), "tower_leg", bevel=0.012)
        s.beam((sx * 1.64, -1.64, top - 0.62), (sx * 1.64, -1.18, top - 0.10), 0.05, 0.09, "tower_board", up=(1, 0, 0), bevel=0.005)
    s.begin("roof")
    s.density = 0.4
    tilt = math.atan(0.78 / 4.28)
    with s.at((0, 0, 9.36), (0, -tilt, 0)):                                        # highest over +X, as before
        for y in (-1.66, 0, 1.66):
            s.box((4.20, 0.09, 0.13), (0, y, -0.11), "tower_leg", bevel=0.006)
        for x in (-1.75, -0.6, 0.6, 1.75):
            s.box((0.07, 4.20, 0.06), (x, 0, -0.02), "tower_board", bevel=0.004)
        s.density = 0.28
        for i in range(4):
            s.tin(1.16, 4.36, (0, -1.60 + 1.065 * i, 0.04 + 0.008 * (i % 2)), ("tower_tin", "tower_tin2", "tower_tin", "tower_tin")[i], rot=(0, 0, PI / 2), rows=2, bent=0.015, pitch=0.18, amp=0.02)
        s.density = 0.8
        for i, (x, y) in enumerate(((-1.5, -0.9), (0.3, 1.3), (1.4, -0.4))):       # stones and an old tyre hold the sheets down
            s.lump(0.13, (x, y, 0.11), "stone", (1.2, 0.9, 0.6), sub=1, rough=0.3)
        s.lathe([(0.20, -0.07), (0.32, -0.075), (0.345, 0.0), (0.32, 0.075), (0.20, 0.07), (0.20, -0.07)], (-0.4, -0.6, 0.13), "black_rubber", segs=16)
    s.begin("ladder")
    s.density = 0.9
    top, bot = Vector((-1.82, 0, 6.62)), Vector((-2.02, 0, -0.2))
    for y in (-0.30, 0.30):
        s.beam(bot + Vector((0, y, 0)), top + Vector((0.0, y, 0.55)), 0.055, 0.09, "tower_leg", up=(1, 0, 0), bevel=0.006)
    for k in range(20):
        c = bot.lerp(top, (k + 0.9) / 20.4)
        s.cyl(0.022, 0.66, (c.x, 0, c.z), "tower_board2", rot=(PI / 2, 0, 0), segs=7)
    s.begin("things")                                                              # searchlight on the +X wall, sandbags, a box
    s.density = 1.0
    s.cyl(0.05, 0.12, (1.75, 0, 7.90), "lantern_iron", segs=10)
    for y in (-0.31, 0.31):
        s.box((0.06, 0.014, 0.40), (1.82, y, 8.06), "lantern_iron", bevel=0.002)
    s.box((0.07, 0.64, 0.016), (1.79, 0, 7.955), "lantern_iron", bevel=0.002)
    with s.at((1.84, 0, 8.06), (0, PI / 2 + 0.32, 0)):
        s.lathe([(0.0, -0.24), (0.10, -0.235), (0.20, -0.17), (0.27, -0.05), (0.285, 0.08), (0.30, 0.085), (0.30, 0.16), (0.275, 0.165), (0.27, 0.12)], (0, 0, 0), "lamp_house", segs=20)
        s.cyl(0.272, 0.012, (0, 0, 0.12), "lens", segs=20)
        for x in (-0.12, 0.0, 0.12):
            s.box((0.008, 0.53, 0.008), (x, 0, 0.165), "lantern_iron", bevel=0)
    for k, (x, y, z, a) in enumerate(((-0.6, -1.62, 7.91, 0.0), (0.05, -1.66, 7.92, 0.1), (-0.25, -1.64, 8.05, -0.05), (-1.1, 1.64, 7.91, 0.05))):
        s.box((0.58, 0.26, 0.15), (x, y, z), "sandbag", rot=(0, 0, a), bevel=0.055, segs=2)
    with s.at((-1.2, 1.1, 6.645), (0, 0, 0.3)):
        s.crate(0.6, 0.42, 0.36, "tower_board", 3, 0.016)
    s.bake(int(1024 * q))
    it = []
    for k in range(4):
        it += [(t, R(PI / 2 * k)) for t in ("leg", "face", "side")]
    it += [(t, Matrix.Diagonal((1, k, 1, 1))) for t in ("corner_hi", "corner_lo") for k in (1, -1)]
    it += [(t, None) for t in ("floor", "roof", "ladder", "things")]
    m = "SM_GuardWatchtower"
    for k in range(4):
        sx, sy = ((1, -1), (1, 1), (-1, 1), (-1, -1))[k]
        for z0, z1 in ((-0.4, 2.2), (2.2, 4.4), (4.4, 6.5)):
            c = leg((z0 + z1) / 2)
            s.solid(m, (sx * c, sy * c, (z0 + z1) / 2), (0.34, 0.34, z1 - z0))
        s.solid(m, (sx * 1.66, sy * 1.66, 8.0), (0.16, 0.16, 2.6))
        s.solid(m, (0, (1 if k in (1, 2) else -1) * 1.76, 7.25) if k % 2 else ((1 if k == 0 else -1) * 1.76, 0, 7.25), (3.6, 0.1, 1.2) if k % 2 else (0.1, 3.6, 1.2))
    s.solid(m, (0, 0, 6.53), (3.6, 3.6, 0.28))
    s.solid(m, (0, 0, 9.38), (4.3, 4.3, 0.5))
    s.solid(m, (-1.92, 0, 3.3), (0.22, 0.68, 7.0))
    s.export(m, it, cam=(1.0, -0.8, 0.1), shots=[("cab", (1, -0.8, 0.3), (0, 0, 7.9), 1.9), ("foot", (-1, -0.7, 0.15), (-0.5, 0, 1.6), 1.6), ("below", (0.9, -1.0, -0.6), (0, 0, 7.6), 1.9)])


# ---- in the strait ---------------------------------------------------------------------------------------------------------
style("buoy_yellow", like="paint_yellow", a="#CF9A2B", b="#A87822", under="#7A5238", wear=0.7, rust=0.62, dust=0.0)
style("buoy_red", like="paint_red", a="#A8382A", b="#82291F", under="#7A5238", wear=0.7, rust=0.6, dust=0.0)
style("float_orange", like="plastic_orange", a="#D2652A", b="#A84C20", under="#E0A37F", wear=0.5)
style("float_yellow", like="plastic_orange", a="#D3A53A", b="#AC822B", under="#E6CB8C", wear=0.5)


def sea(q):
    s = Parts("Road_Sea", 42)
    o = s.begin("buoy")
    s.density = 0.7
    s.lathe([(0.0, -1.10), (0.30, -1.10), (0.62, -0.78), (0.86, -0.42), (0.92, -0.20), (0.92, 0.30), (0.88, 0.40), (0.70, 0.44), (0.0, 0.46)], (0, 0, 0), "buoy_yellow", segs=28)
    s.lathe([(0.915, -0.11), (0.965, -0.09), (0.97, 0.0), (0.965, 0.09), (0.915, 0.11)], (0, 0, 0.12), "black_rubber", segs=28)
    s.lathe([(0.0, 0.0), (0.80, 0.0), (0.82, 0.015), (0.82, 0.03), (0.0, 0.032)], (0, 0, 0.455), "rusty", segs=20)
    for k in range(10):                                                            # bolts round the deck, weld seams on the hull
        a = 2 * PI * k / 10
        s.rivet((0.74 * math.cos(a), 0.74 * math.sin(a), 0.487), (0, 0, 1), 0.026)
    for k in range(4):
        a = PI / 2 * k + PI / 4
        c, n = math.cos(a), math.sin(a)
        s.tube([(0.89 * c, 0.89 * n, 0.36), (1.03 * c, 1.03 * n, 0.37), (1.04 * c, 1.04 * n, 0.27), (0.91 * c, 0.91 * n, 0.22)], 0.022, "lantern_iron", segs=6, smooth_path=2)
        s.bar((0.50 * c, 0.50 * n, 0.48), (0.17 * c, 0.17 * n, 2.10), (0.055, 0.055), "buoy_red", up=(c, n, 0), bevel=0.006)
        s.box((0.17, 0.17, 0.02), (0.50 * c, 0.50 * n, 0.495), "rusty", rot=(0, 0, a), bevel=0.003)
        b = a + PI / 2
        for z0, z1 in ((0.75, 1.35), (1.35, 1.95)):
            r0, r1 = 0.50 - 0.33 * (z0 - 0.48) / 1.62, 0.50 - 0.33 * (z1 - 0.48) / 1.62
            s.beam((r0 * c, r0 * n, z0), (r1 * math.cos(b), r1 * math.sin(b), z1), 0.022, 0.022, "rusty", bevel=0)
            s.beam((r1 * c, r1 * n, z1), (r1 * math.cos(b), r1 * math.sin(b), z1), 0.026, 0.026, "rusty", bevel=0)
    s.cyl(0.27, 0.025, (0, 0, 2.11), "rusty", segs=16)
    s.lathe([(0.0, 0.0), (0.15, 0.0), (0.155, 0.06), (0.12, 0.08), (0.0, 0.08)], (0, 0, 2.12), "lantern_iron", segs=14)
    s.lathe([(0.0, 0.17), (0.03, 0.16), (0.05, 0.10), (0.16, 0.03), (0.165, 0.0), (0.12, -0.01), (0.0, 0.0)], (0, 0, 2.50), "buoy_red", segs=14)
    for k in range(6):
        a = PI / 3 * k
        s.tube([(0.145 * math.cos(a), 0.145 * math.sin(a), 2.18), (0.15 * math.cos(a), 0.15 * math.sin(a), 2.34), (0.145 * math.cos(a), 0.145 * math.sin(a), 2.51)], 0.007, "lantern_iron", segs=5)
    s.box((0.36, 0.012, 0.26), (0.0, 0.0, 1.62), "buoy_yellow", rot=(0, 0, 0.6), bevel=0.002)
    s.box((0.36, 0.012, 0.26), (0.0, 0.0, 1.62), "buoy_yellow", rot=(0, 0, 0.6 + PI / 2), bevel=0.002)
    s.begin("line")                                                                # runs along Y, 10 m
    s.density = 0.5
    sag = lambda y, z, a=0.15: z - a * (1 - (y / 5) ** 2)
    for z, r, mat in ((1.46, 0.020, "rusty"), (0.80, 0.015, "rusty"), (0.10, 0.030, "old_rope")):
        s.tube([(0, -5 + 10 * i / 12, sag(-5 + 10 * i / 12, z, 0.15 if z > 0.5 else 0.04)) for i in range(13)], r, mat, segs=5)
    s.density = 1.0
    for i, y in enumerate((-4.1, -2.5, -0.8, 0.9, 2.5, 4.1)):
        s.lathe([(0.0, -0.24), (0.06, -0.24), (0.07, -0.21), (0.13, -0.17), (0.16, -0.08), (0.16, 0.08), (0.13, 0.17), (0.07, 0.21), (0.06, 0.24), (0.0, 0.24)], (0, y, sag(y, 0.10, 0.04) - 0.03), "float_orange" if i % 2 else "float_yellow", rot=(PI / 2, 0, s.u(-0.1, 0.1)), segs=12)
    for y in (-3.3, -1.65, 0.0, 1.65, 3.3):                                        # droppers with clamps
        s.tube([(0, y, sag(y, 0.10, 0.04)), (0.0, y, sag(y, 1.46))], 0.012, "rusty", segs=4)
        s.box((0.05, 0.07, 0.06), (0, y, sag(y, 1.46)), "galv", bevel=0.004)
    for i in range(30):                                                            # barbs on the top wire
        y = -4.85 + 9.7 * i / 29
        for k in (1, -1):
            s.beam((-0.035, y - 0.02 * k, sag(y, 1.46) - 0.035 * k), (0.035, y + 0.02 * k, sag(y, 1.46) + 0.035 * k), 0.006, 0.006, "galv", bevel=0)
    for m in ("buoy_yellow", "float_orange", "float_yellow", "black_rubber"):      # wet and green at the water line
        p = Paint(m, o if m == "buoy_yellow" else (0, 0, 0))
        z = p.m("ADD", p.z, p.mul(p.m("SUBTRACT", p.noise(5.0, 8.0), 0.5), 0.22))
        if m == "buoy_yellow":
            p.put(p.mul(p.band(z, 0.05, 0.24, 0.06), p.ramp(p.noise(16.0, 8.0), 0.4, 0.6, 0.6)), lin("#D7D0BE"), 0.9)
        p.put(p.mul(p.ramp(z, 0.12, -0.02), p.ramp(p.noise(10.0, 8.0), 0.3, 0.55, 0.9)), lin("#3F4A22"), 0.45)
    s.bake(int(1024 * q))

    def bulb(bm, uv, first):
        def g(t):
            for v in bmesh.ops.create_cone(t, cap_ends=True, segments=12, radius1=0.118, radius2=0.118, depth=0.30)["verts"]:
                v.co.z += 2.35
        tint(bm, uv, g, first)
        return ["M_Dorm_LampGlow"]

    def net(bm, uv, first):
        n = 6
        for i in range(n):
            y0, y1 = -5 + 10 * i / n, -5 + 10 * (i + 1) / n
            P = [(0, y0, sag(y0, -0.35, 0.0)), (0, y1, sag(y1, -0.35, 0.0)), (0, y1, sag(y1, 1.46)), (0, y0, sag(y0, 1.46))]
            quad(bm, uv, P, [(p[1] / 0.72, p[2] / 0.72) for p in P], first)
        return ["M_Road_ChainLink"]
    s.solid("SM_SeaBuoy", (0, 0, -0.30), (1.80, 1.80, 1.55))
    s.solid("SM_SeaBuoy", (0, 0, -0.30), (1.80, 1.80, 1.55), PI / 4)
    s.solid("SM_SeaBuoy", (0, 0, 1.55), (0.60, 0.60, 2.2))
    s.solid("SM_BuoyWireSpan", (0, 0, 0.55), (0.30, 10.0, 1.92))
    s.export("SM_SeaBuoy", [("buoy", None)], bulb, cam=(1.0, -0.8, 0.25))
    s.export("SM_BuoyWireSpan", [("line", None)], net, cam=(1.0, -0.35, 0.1))


if __name__ == "__main__":
    names, q = args()
    for f in names or ("posts", "tower", "sea"):
        globals()[f](q)
