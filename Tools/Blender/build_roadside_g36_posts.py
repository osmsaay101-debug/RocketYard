"""
Things that stand along the roads and in the strait (G-36): power pole and its wires, lantern post (T_Road_Posts),
guard tower with its searchlight (T_Road_Tower), wind turbine (T_Road_Turbine), sea buoy and the float line between buoys (T_Road_Sea).

  blender.exe --background --factory-startup --python build_roadside_g36_posts.py -- [posts tower turbine sea] [q=0.5]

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
    lantern(s)
    s.begin("wire")
    s.density = 2.0
    s.cyl(0.02, 0.5, (0, 0, 0), "black_rubber", segs=5)
    s.bake(int(1024 * q))
    s.solid("SM_PowerPole", (0, 0, 3.15), (0.30, 0.30, 8.1))
    s.solid("SM_PowerPole", (0.165, 0, 6.6), (0.14, 2.1, 0.3))
    s.solid("SM_NightGuide_LanternPost", (0, 0, 1.32), (0.16, 0.16, 2.64))
    s.solid("SM_NightGuide_LanternPost", (0.30, 0, 2.48), (0.56, 0.06, 0.07))
    s.solid("SM_NightGuide_LanternPost", (0.50, 0, 2.21), (0.22, 0.22, 0.38))
    s.export("SM_PowerPole", [("pole", None)], cam=(1.0, -0.5, 0.15), shots=[("top", (1, -0.6, 0.2), (0.1, 0, 6.5), 0.7), ("foot", (1, -0.3, 0.2), (0.1, 0, 1.3), 0.8)])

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
        ly = y * 100
        if p in PLAN["ends"]:                                                      # G-347: round the mast, three bushings in a fan: how far out, middle and step in degrees
            x0, y0, z0, yaw, lx, high, far, mid, step = PLAN["ends"][p]
            a_ = math.radians(mid + step * ((y > 0) - (y < 0)))
            lx, ly = lx + far * math.cos(a_), far * math.sin(a_)
        else:
            x0, y0, z0, yaw, lx, high = PLAN["poles"][p] + [16.5, WIRE_Z * 100]
        c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        w = (x0 + lx * c - ly * n, y0 + lx * n + ly * c, z0 + high)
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


DOWN = math.radians(24.0)                                                         # how far the searchlight looks down; the spotlight's pitch on the map


def lamp(s):
    """What turns: origin in the middle of the housing, +X is where it looks (seen from above)"""
    s.begin("lamp")
    s.density = 1.6
    s.lathe([(0.0, 0.03), (0.10, 0.03), (0.13, 0.0), (0.0, 0.0)], (0, 0, -0.39), "lantern_iron", segs=16)
    s.box((0.10, 0.72, 0.022), (0, 0, -0.355), "lantern_iron", bevel=0.003)
    for y in (-0.35, 0.35):
        s.box((0.09, 0.016, 0.42), (0, y, -0.155), "lantern_iron", bevel=0.003)
        s.lathe([(0.0, 0.05), (0.03, 0.05), (0.055, 0.03), (0.055, 0.0), (0.0, 0.0)], (0, y, 0), "bolt", rot=(-PI / 2 if y > 0 else PI / 2, 0, 0), segs=10)
    with s.at((0, 0, 0), (0, PI / 2 + DOWN, 0)):
        s.lathe([(0.0, -0.30), (0.10, -0.295), (0.20, -0.23), (0.27, -0.10), (0.285, 0.10), (0.31, 0.105), (0.31, 0.19), (0.285, 0.195), (0.27, 0.13), (0.10, -0.12), (0.0, -0.14)], (0, 0, 0), "lamp_house", segs=26)
        for z in (-0.20, -0.14, -0.08, -0.02):                                     # cooling ribs
            rr = 0.225 + 0.06 * min(1.0, (z + 0.20) / 0.12)
            s.lathe([(rr - 0.02, -0.008), (rr + 0.022, -0.006), (rr + 0.022, 0.006), (rr - 0.02, 0.008)], (0, 0, z), "lantern_iron", segs=26)
        for x in (-0.14, 0.0, 0.14):
            s.box((0.009, 0.56 if x == 0 else 0.48, 0.009), (x, 0, 0.195), "lantern_iron", bevel=0)
        s.tube([(0.0, -0.12, -0.27), (0.0, -0.12, -0.38), (0.0, 0.12, -0.38), (0.0, 0.12, -0.27)], 0.014, "black_rubber", segs=7)
        s.lathe([(0.0, 0.10), (0.05, 0.09), (0.07, 0.03), (0.06, 0.0), (0.0, 0.0)], (-0.29, 0, 0.0), "lantern_iron", rot=(0, -PI / 2, 0), segs=10)                    # chimney
    s.tube([(-0.26, 0.05, -0.02), (-0.34, 0.14, -0.20), (-0.20, 0.16, -0.36), (0.0, 0.06, -0.38)], 0.011, "black_rubber", segs=6, smooth_path=2)


def pane(bm, uv, first):
    """The glass, picture 0..1 over it: the night lamps' material lights it up"""
    M = Matrix.Rotation(PI / 2 + DOWN, 4, "Y") @ Matrix.Translation((0, 0, 0.13))
    f = bm.faces.new([bm.verts.new(M @ Vector((0.27 * math.cos(2 * PI * k / 24), 0.27 * math.sin(2 * PI * k / 24), 0))) for k in range(24)])
    f.material_index = first
    for k, l in enumerate(f.loops):
        l[uv].uv = (0.5 + 0.5 * math.cos(2 * PI * k / 24), 0.5 + 0.5 * math.sin(2 * PI * k / 24))
    return ["M_Glass"]


def beam():
    """The light in the air: along +X from the glass; u round it, v from the glass to the end"""
    LEN, SEG, RINGS, OPEN = 26.0, 40, 8, math.tan(math.radians(9.0))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    ring = []
    for j in range(RINGS + 1):
        t = (j / RINGS) ** 1.5
        x, rr = 0.15 + LEN * t, 0.26 + LEN * t * OPEN
        ring.append([(bm.verts.new((x, rr * math.cos(2 * PI * i / SEG), rr * math.sin(2 * PI * i / SEG))), (i / SEG, t)) for i in range(SEG)] )
    for A, B in zip(ring, ring[1:]):
        for i in range(SEG):
            q = [A[i], A[(i + 1) % SEG], B[(i + 1) % SEG], B[i]]
            f = bm.faces.new([v for v, _ in q])
            f.smooth = True
            for n, (l, (_, c)) in enumerate(zip(f.loops, q)):
                l[uv].uv = (1.0 if i == SEG - 1 and n in (1, 2) else c[0], c[1])
    me = bpy.data.meshes.new("SM_GuardTower_SearchlightBeam")
    bm.normal_update()
    bm.to_mesh(me)
    me.materials.append(bpy.data.materials.new("M_Beam"))
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, me.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[ROAD] beam %d faces" % len(me.polygons))
    ob.hide_render = True


# ---- wind turbine (G-325) ----------------------------------------------------------------------------------------------------
style("mast_white", like="paint_blue", a="#C9C6B8", b="#A9A698", under="#7E6A58", wear=0.55, rough=0.55, rust=0.45, dust=0.3)
style("blade_white", like="paint_blue", a="#D8D5C8", b="#BDB9AB", under="#8F8778", wear=0.35, rough=0.5, rust=0.12, dust=0.3)
style("tip_red", like="paint_red", a="#A8382A", b="#8A2C22", under="#C9C6B8", wear=0.5, rust=0.15, dust=0.0)
style("cabinet", like="paint_green", a="#5B6A54", b="#465340", rust=0.5, dust=0.2)
HUB = (1.55, 14.0)                                                                # metres before the mast's middle and above the ground


def turbine(q):
    """Mast with its door, ladder and cabinet; the rotor is a mesh of its own (origin in the hub, turns round +X)"""
    s = Parts("Road_Turbine", 43)
    s.begin("mast")
    s.density = 0.30
    rad = lambda z: 0.62 - 0.30 * z / 13.4
    s.lathe([(0.0, 0.32), (1.18, 0.32), (1.30, 0.22), (1.36, -1.6), (0.0, -1.6)], (0, 0, 0), "stone", segs=14)
    prof = []
    for a, b in ((0.32, 4.7), (4.7, 9.1), (9.1, 13.4)):                            # three lengths, bolted at flanges
        prof += [(rad(a) + 0.07, a), (rad(a) + 0.07, a + 0.06), (rad(a), a + 0.07), (rad(b), b - 0.07), (rad(b) + 0.07, b - 0.06), (rad(b) + 0.07, b)]
    s.lathe(prof, (0, 0, 0), "mast_white", segs=22)
    s.density = 0.9
    for z, n in ((0.39, 14), (4.77, 14), (9.17, 12)):
        for k in range(n):
            a = 2 * PI * k / n
            s.rivet(((rad(z) + 0.04) * math.cos(a), (rad(z) + 0.04) * math.sin(a), z), (0, 0, 1), 0.022, "bolt")
    with s.at((-0.60, 0, 0.42), (0, 0, 0)):                                        # the door, behind
        s.box((0.09, 0.72, 1.72), (0.0, 0, 0.90), "mast_white", bevel=0.02)
        s.box((0.03, 0.60, 1.58), (-0.05, 0, 0.90), "cabinet", bevel=0.012)
        for z in (0.35, 1.45):
            s.box((0.02, 0.10, 0.06), (-0.07, 0.27, z), "lantern_iron", bevel=0.003)
        s.tube([(-0.065, -0.22, 0.86), (-0.12, -0.22, 0.88), (-0.12, -0.22, 1.02), (-0.065, -0.22, 1.04)], 0.012, "lantern_iron", segs=6)
        s.prism([(-0.13, -0.11), (0.13, -0.11), (0.0, 0.12)], 0.006, "danger", (-0.068, 0, 1.30), rot=(PI / 2, 0, -PI / 2))
    for y in (-0.20, 0.20):                                                        # rungs on the side
        s.beam((0.0 + y, rad(0.5) + 0.20, 0.45), (y, rad(13) + 0.20, 13.1), 0.04, 0.04, "galv", up=(0, 1, 0), bevel=0)
    for k in range(40):
        z = 0.75 + 0.31 * k
        s.cyl(0.014, 0.42, (0, rad(z) + 0.20, z), "galv", rot=(0, PI / 2, 0), segs=5)
        if k % 5 == 0:
            for y in (-0.20, 0.20):
                s.box((0.03, 0.22, 0.03), (y, rad(z) + 0.09, z), "galv", bevel=0)
    s.begin("nacelle")
    s.density = 0.55
    x0, z0 = HUB
    s.lathe([(0.0, 0.0), (0.42, 0.0), (0.44, 0.08), (0.36, 0.14), (0.36, 0.30), (0.0, 0.30)], (0, 0, 13.38), "steel_paint_dark", segs=18)
    s.lathe([(0.0, -1.95), (0.30, -1.93), (0.46, -1.75), (0.54, -1.2), (0.56, 0.2), (0.52, 0.85), (0.40, 1.12), (0.24, 1.18), (0.22, 1.36), (0.0, 1.36)], (0, 0, z0), "mast_white", rot=(0, PI / 2, 0), segs=20)
    s.density = 0.9
    for x in (-1.0, 0.45):
        s.lathe([(0.548, -0.02), (0.575, -0.015), (0.575, 0.015), (0.548, 0.02)], (x, 0, z0), "steel_paint_dark", rot=(0, PI / 2, 0), segs=20)
    for k in range(5):                                                             # cooling slits
        for sy in (1, -1):
            s.box((0.05, 0.03, 0.34), (-1.05 + 0.13 * k + 0.35, sy * 0.545, z0 + 0.05), "black_rubber", bevel=0)
    s.box((0.50, 0.40, 0.05), (-0.3, 0, z0 + 0.56), "steel_paint_dark", bevel=0.01)
    s.tube([(-1.35, 0, z0 + 0.45), (-1.35, 0, z0 + 1.15)], 0.016, "galv", segs=6)    # wind gauge
    for k in range(3):
        a = 2 * PI * k / 3
        s.tube([(-1.35, 0, z0 + 1.13), (-1.35 + 0.17 * math.cos(a), 0.17 * math.sin(a), z0 + 1.13)], 0.007, "galv", segs=5)
        s.lathe([(0.0, 0.045), (0.035, 0.025), (0.045, 0.0), (0.0, 0.0)], (-1.35 + 0.18 * math.cos(a), 0.18 * math.sin(a), z0 + 1.13), "tip_red", rot=(PI / 2, 0, a), segs=8)
    s.begin("works")                                                               # what makes it a power line: cabinet, cable pipe, the bushings the wires leave from (towards +X)
    s.density = 0.7
    s.box((0.80, 1.30, 0.20), (0.25, -1.95, 0.02), "stone", bevel=0.03)
    s.box((0.80, 1.30, 0.9), (0.25, -1.95, -0.50), "stone", bevel=0.0)
    s.box((0.56, 1.04, 1.30), (0.25, -1.95, 0.77), "cabinet", bevel=0.02)
    s.box((0.68, 1.16, 0.05), (0.25, -1.95, 1.445), "steel_paint_dark", rot=(0, 0.05, 0), bevel=0.01)
    for sy in (-0.26, 0.26):
        s.box((0.02, 0.48, 1.16), (0.54, -1.95 + sy, 0.77), "cabinet", bevel=0.008)
        for k in range(4):
            s.box((0.02, 0.30, 0.022), (0.556, -1.95 + sy, 1.05 + 0.05 * k), "black_rubber", bevel=0)
        s.box((0.03, 0.03, 0.16), (0.56, -1.95 + sy * 0.25, 0.75), "lantern_iron", bevel=0.004)
    s.prism([(-0.13, -0.11), (0.13, -0.11), (0.0, 0.12)], 0.006, "danger", (0.557, -1.69, 0.88), rot=(PI / 2, 0, PI / 2))
    s.tube([(0.25, -1.45, 0.42), (0.25, -1.10, 0.42), (0.10, -0.30, 0.55)], 0.06, "galv", segs=10, smooth_path=2)      # the cable runs up inside the mast
    s.lathe([(0.061, 0.0), (0.115, 0.0), (0.115, 0.03), (0.061, 0.04)], (0.25, -1.43, 0.42), "lantern_iron", rot=(PI / 2, 0, 0), segs=12)
    _, _, _, _, _, high, far, mid, step = PLAN["ends"]["T"]                        # G-347: three bushings in the mast's own wall, towards the last pole; the wires begin there
    zc = high / 100
    s.lathe([(rad(zc) - 0.01, -0.24), (rad(zc) + 0.035, -0.24), (rad(zc) + 0.035, 0.24), (rad(zc) - 0.01, 0.24)], (0, 0, zc), "steel_paint_dark", segs=26)
    for z in (-0.19, 0.19):
        for k in range(16):
            a = 2 * PI * k / 16
            s.rivet(((rad(zc) + 0.035) * math.cos(a), (rad(zc) + 0.035) * math.sin(a), zc + z), (math.cos(a), math.sin(a), 0), 0.018, "bolt")
    for k in (-1, 0, 1):
        with s.at((0, 0, zc), (0, 0, -math.radians(mid + step * k))):
            x = rad(zc)
            s.lathe([(0.0, x), (0.135, x + 0.0), (0.135, x + 0.06), (0.075, x + 0.075), (0.0, x + 0.075)], (0, 0, 0), "lantern_iron", rot=(0, PI / 2, 0), segs=16)
            s.lathe([(0.0, x + 0.07), (0.060, x + 0.07), (0.105, x + 0.095), (0.062, x + 0.115), (0.060, x + 0.14), (0.098, x + 0.165), (0.056, x + 0.185), (0.054, x + 0.21), (0.088, x + 0.235), (0.048, x + 0.255), (0.040, x + 0.29), (0.0, x + 0.295)],
                    (0, 0, 0), "porcelain", rot=(0, PI / 2, 0), segs=16)
            s.lathe([(0.0, x + 0.28), (0.026, x + 0.28), (0.026, far / 100 + 0.02), (0.0, far / 100 + 0.03)], (0, 0, 0), "lantern_iron", rot=(0, PI / 2, 0), segs=8)
    for k in range(9):
        a = 0.7 * k
        s.lump(s.u(0.14, 0.26), (1.42 * math.cos(a), 1.42 * math.sin(a), -0.05), "stone", (1, 1, 0.7), sub=1, rough=0.3)
    s.begin("spinner")
    s.density = 0.7
    s.lathe([(0.0, -0.20), (0.30, -0.20), (0.40, -0.10), (0.42, 0.18), (0.36, 0.46), (0.22, 0.68), (0.08, 0.77), (0.0, 0.78)], (0, 0, 0), "tip_red", rot=(0, PI / 2, 0), segs=20)
    s.lathe([(0.0, 0.0), (0.22, 0.0), (0.22, 0.24), (0.0, 0.24)], (-0.42, 0, 0), "steel_paint_dark", rot=(0, PI / 2, 0), segs=16)
    s.begin("blade")                                                               # along +Z; a wing's section, twisted, thick at the root
    s.density = 0.5
    L, R0, SEC, RING = 5.3, 0.36, 16, 15
    for part, (ta, tb) in (("blade_white", (0.0, 0.80)), ("tip_red", (0.80, 0.89)), ("blade_white", (0.89, 1.0))):
        t_ = bmesh.new()
        rows = []
        n = max(2, round(RING * (tb - ta)))
        for j in range(n + 1):
            t = ta + (tb - ta) * j / n
            root = max(0.0, 1 - t / 0.16)
            root = root * root * (3 - 2 * root)
            chord = (0.62 - 0.44 * t) * min(1.0, math.sqrt(max(0.0, (1.0 - t) / 0.05)) + 0.25 if t > 0.95 else 1.0)
            thick, twist = 0.20 - 0.11 * t, math.radians(26 * (1 - t) ** 2 + 4)
            row = []
            for i in range(SEC):
                a = 2 * PI * i / SEC
                u = 0.5 * (1 - math.cos(a))                                        # 0 nose, 1 tail
                y = chord * (u - 0.30)
                x = chord * thick * 2.4 * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4) * 2.0 * (1 if a < PI else -1)
                y, x = y * math.cos(twist) - x * math.sin(twist), y * math.sin(twist) + x * math.cos(twist)
                cx, cy = 0.155 * math.sin(a), -0.155 * math.cos(a)
                row.append(t_.verts.new((x * (1 - root) + cx * root, y * (1 - root) + cy * root, R0 + L * t)))
            rows.append(row)
        for A, B in zip(rows, rows[1:]):
            for i in range(SEC):
                t_.faces.new((A[i], A[(i + 1) % SEC], B[(i + 1) % SEC], B[i]))
        if tb == 1.0:
            t_.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(t_, faces=t_.faces)
        c = sum((v.co for v in t_.verts), Vector()) / len(t_.verts)
        if sum((f.calc_center_median() - Vector((c.x, c.y, f.calc_center_median().z))).dot(f.normal) for f in t_.faces) < 0:
            bmesh.ops.reverse_faces(t_, faces=t_.faces)
        s.add(t_, part, smooth=True)
    s.lathe([(0.16, -0.04), (0.20, -0.035), (0.20, 0.035), (0.16, 0.04)], (0, 0, R0 + 0.05), "steel_paint_dark", segs=16)
    s.bake(int(2048 * q))
    m = "SM_WindTurbine"
    s.solid(m, (0, 0, 7.0), (0.95, 0.95, 13.4))
    s.solid(m, (0, 0, -0.6), (2.2, 2.2, 1.84))
    s.solid(m, (0, 0, -0.6), (2.2, 2.2, 1.84), PI / 4)
    s.solid(m, (0.25, -1.95, 0.25), (0.75, 1.25, 2.4))
    s.export("SM_WindTurbine", [("mast", None), ("nacelle", None), ("works", None)], cam=(1.0, -0.9, 0.15), shots=[("foot", (1, -0.9, 0.3), (0.2, -0.9, 1.1), 1.8), ("top", (1, -0.9, 0.1), (0, 0, 13.7), 1.8), ("arm", (1, 0.6, 0.25), (0.45, 0.1, 6.3), 0.9)])
    s.export("SM_WindTurbine_Rotor", [("spinner", None)] + [("blade", R(2 * PI * k / 3, "X")) for k in range(3)], cam=(1.0, -0.6, 0.1))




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
    s.begin("side_door")                                                           # G-326: the wall at -X with its doorway; its own x runs against the tower's y
    s.density = 0.6
    for i in range(5):
        z = 6.74 + 0.215 * i
        for a, b in ((-1.78, 0.55), (1.50, 1.78)):
            s.box((b - a, 0.035, 0.205), ((a + b) / 2, -1.77, z), ("tower_board", "tower_board2", "tower_board")[i % 3], bevel=0.005)
        for x in (-1.66, 0.0, 0.50):
            s.rivet((x, -1.7875, z), (0, -1, 0), 0.010)
    s.box((2.36, 0.14, 0.05), (-0.63, -1.75, 7.83), "tower_board2", bevel=0.008)
    for x in (0.52, 1.53):                                                         # the frame of the doorway, up to the roof
        s.box((0.09, 0.11, 2.12), (x, -1.75, 7.70), "tower_leg", bevel=0.008)
    s.box((1.16, 0.11, 0.10), (1.02, -1.75, 8.80), "tower_leg", bevel=0.008)
    with s.at((0.50, -1.68, 6.70), (0, 0, PI - 0.10)):                             # the door stands open against the wall inside
        for i in range(5):
            s.box((0.178, 0.028, 1.95), (0.10 + 0.183 * i, -0.02, 0.99), ("tower_board", "tower_board2")[i % 2], bevel=0.004)
        for z in (0.30, 1.66):
            s.box((0.88, 0.024, 0.12), (0.46, -0.048, z), "tower_board2", bevel=0.004)
            s.box((0.46, 0.008, 0.045), (0.23, -0.064, z), "lantern_iron", bevel=0.001)
        s.beam((0.08, -0.048, 0.38), (0.86, -0.048, 1.58), 0.024, 0.11, "tower_board2", up=(0, 0, 1), bevel=0.004)
        s.tube([(0.84, -0.05, 0.98), (0.84, -0.10, 1.00), (0.84, -0.10, 1.14), (0.84, -0.05, 1.16)], 0.010, "lantern_iron", segs=6)
    # two flights on the -X side: up along +y on the outer lane, back on the inner one
    LOW, RISE, N, Y0, Y1 = 0.0, 6.645, 14, -0.40, 3.60
    s.begin("stairs")
    s.density = 0.42
    for lane, (xa, xb), ya, yb, za in ((0, (-3.95, -3.10), Y0, Y1, LOW), (1, (-2.95, -2.10), Y1, Y0, RISE / 2)):
        d = 1 if yb > ya else -1
        for x in (xa + 0.03, xb - 0.03):
            s.beam((x, ya - d * 0.42, za - 0.33 - 0.10), (x, yb + d * 0.02, za + RISE / 2 - 0.10), 0.055, 0.24, "tower_leg", up=(0, 0, 1), bevel=0.006) if lane == 0 else s.beam(
                (x, ya + 0.0, za - 0.10), (x, yb + d * 0.02, za + RISE / 2 - 0.10), 0.055, 0.24, "tower_leg", up=(0, 0, 1), bevel=0.006)
        for k in range(N):
            y, z = ya + d * (k + 0.5) * 4.0 / N, za + (k + 1) * RISE / 2 / N
            if k < N - 1 or lane == 0:
                s.box((xb - xa + 0.06, 0.29, 0.042), ((xa + xb) / 2 + s.u(-0.01, 0.01), y, z - 0.021), ("tower_board", "tower_board2", "tower_board")[(k + lane) % 3], rot=(0, s.u(-0.008, 0.008), s.u(-0.012, 0.012)), bevel=0.006)
        for x in ((xa, xb) if lane == 0 else (xa,)):                                # rails
            pts = [(x, ya + d * 4.0 * t, za + RISE / 2 * t) for t in (0.03, 0.34, 0.66, 0.985)]
            for pt in pts:
                s.box((0.07, 0.07, 1.14), (pt[0], pt[1], pt[2] + 0.46), "tower_leg", bevel=0.006)
            for h, t in ((1.02, 0.075), (0.55, 0.045)):
                s.beam((x, pts[0][1] - d * 0.10, pts[0][2] + h - 0.08), (x, pts[-1][1] + d * 0.06, pts[-1][2] + h + 0.05), 0.045, t, "tower_board", up=(0, 0, 1), bevel=0.006)
    s.begin("landings")
    s.density = 0.42
    zm = RISE / 2
    for k in range(4):
        s.box((1.92, 0.243, 0.045), (-3.025, 3.725 + 0.25 * k, zm - 0.0225), ("tower_board", "tower_board2")[k % 2], rot=(0, 0, s.u(-0.006, 0.006)), bevel=0.006)
    for k in range(5):
        s.box((0.243, 1.28, 0.045), (-2.83 + 0.245 * k, -1.03, RISE - 0.0225), ("tower_board", "tower_board2")[k * 2 % 3 == 0], bevel=0.006)
    for y in (3.66, 4.54):
        s.box((1.90, 0.10, 0.16), (-3.025, y, zm - 0.13), "tower_leg", bevel=0.006)
    for y in (-1.60, -0.46):
        s.box((1.42, 0.10, 0.16), (-2.27, y, RISE - 0.13), "tower_leg", bevel=0.006)
    feet = [(-3.90, 4.54, zm + 1.05), (-2.15, 4.54, zm + 1.05), (-3.90, 3.66, zm - 0.05), (-2.15, 3.66, zm - 0.05), (-2.90, -1.60, RISE + 1.05), (-2.90, -0.46, RISE - 0.05)]
    for x, y, top in feet:
        s.box((0.13, 0.13, top + 0.7), (x, y, (top - 0.7) / 2), "tower_leg", bevel=0.010)
        s.lathe([(0.0, 0.0), (0.19, 0.0), (0.21, -0.05), (0.22, -0.4), (0.0, -0.4)], (x, y, 0.40), "stone", segs=9)
    for (x0, y0, z0), (x1, y1, z1) in (((-3.90, 3.66, 0.7), (-3.90, 4.54, 3.0)), ((-2.15, 4.54, 0.7), (-2.15, 3.66, 3.0)), ((-3.90, 4.61, 0.7), (-2.15, 4.61, 3.0)),
                                       ((-2.97, -1.60, 0.8), (-2.97, -0.46, 3.3)), ((-2.97, -0.46, 3.3), (-2.97, -1.60, 5.9)), ((-2.84, -1.60, 0.8), (-1.75, -1.62, 2.6))):
        s.beam((x0, y0, z0), (x1, y1, z1), 0.045, 0.12, "tower_board2", up=(1, 0, 0) if x0 == x1 else (0, 1, 0), bevel=0.005)
    for h, t in ((1.02, 0.075), (0.55, 0.045)):                                    # rails of the landings
        s.box((1.86, 0.045, t), (-3.025, 4.61, zm + h), "tower_board", bevel=0.006)
        s.box((0.045, 0.96, t), (-3.97, 4.10, zm + h), "tower_board", bevel=0.006)
        s.box((0.045, 0.96, t), (-2.08, 4.10, zm + h), "tower_board", bevel=0.006)
        s.box((0.045, 1.24, t), (-2.97, -1.03, RISE + h), "tower_board", bevel=0.006)
        s.box((1.20, 0.045, t), (-2.36, -1.67, RISE + h), "tower_board", bevel=0.006)
    s.begin("inside")                                                              # what a guard has up there
    s.density = 0.9
    s.box((1.30, 0.42, 0.035), (0.35, 1.50, 7.52), "tower_board", bevel=0.005)
    for x in (-0.20, 0.90):
        s.beam((x, 1.70, 7.14), (x, 1.36, 7.49), 0.04, 0.05, "tower_leg", up=(1, 0, 0), bevel=0.003)
    s.box((0.34, 0.20, 0.22), (0.72, 1.55, 7.65), "lamp_house", bevel=0.012)      # field telephone and its receiver
    s.cyl(0.045, 0.03, (0.72, 1.445, 7.66), "lantern_iron", rot=(PI / 2, 0, 0), segs=12)
    s.tube([(0.60, 1.50, 7.80), (0.62, 1.50, 7.835), (0.82, 1.50, 7.835), (0.84, 1.50, 7.80)], 0.022, "black_rubber", segs=8)
    s.tube([(0.89, 1.55, 7.60), (1.05, 1.60, 7.56), (1.20, 1.70, 7.80), (1.60, 1.70, 8.10), (1.62, 1.68, 9.2)], 0.008, "black_rubber", segs=5, smooth_path=2)
    for x in (0.18, 0.26):                                                         # field glasses
        s.lathe([(0.0, 0.0), (0.026, 0.0), (0.034, 0.05), (0.030, 0.10), (0.020, 0.13), (0.0, 0.13)], (x, 1.46, 7.54), "black_rubber", segs=9)
    s.lathe([(0.0, 0.10), (0.05, 0.10), (0.052, 0.0), (0.0, 0.0)], (-0.12, 1.50, 7.538), "galv", segs=12)       # a mug
    s.lathe([(0.0, 0.03), (0.17, 0.03), (0.175, 0.0), (0.0, -0.01)], (0.35, 0.95, 7.12), "tower_board", segs=14)
    for k in range(4):
        a = PI / 2 * k + 0.5
        s.beam((0.35 + 0.10 * math.cos(a), 0.95 + 0.10 * math.sin(a), 7.12), (0.35 + 0.19 * math.cos(a), 0.95 + 0.19 * math.sin(a), 6.645), 0.032, 0.032, "tower_leg", bevel=0.003)
    s.lathe([(0.0, 0.16), (0.03, 0.155), (0.075, 0.12), (0.10, 0.04), (0.125, 0.0), (0.11, 0.0), (0.0, 0.05)], (1.45, -1.30, 9.08), "danger", segs=16)      # alarm bell under the roof
    s.cyl(0.012, 0.22, (1.45, -1.30, 9.30), "lantern_iron", segs=6)
    s.tube([(1.45, -1.30, 9.12), (1.45, -1.30, 8.70), (1.47, -1.30, 8.35)], 0.007, "old_rope", segs=5)
    with s.at((-1.45, 1.95, 8.72), (0, 0, PI * 0.75)):                             # a horn that shouts over the field
        s.lathe([(0.0, -0.20), (0.06, -0.20), (0.07, -0.08), (0.05, -0.02), (0.07, 0.10), (0.15, 0.24), (0.19, 0.28), (0.18, 0.28), (0.13, 0.22), (0.04, 0.05), (0.0, 0.05)], (0, 0, 0), "lamp_house", rot=(0, PI / 2 - 0.15, 0), segs=16)
    for y in (-1.93, 1.93):                                                        # rolled up canvas along the open sides
        s.tube([(-1.40, y, 8.86), (-0.5, y + 0.01, 8.98), (0.5, y - 0.01, 9.16), (1.45, y, 9.30)], 0.075, "sandbag", segs=9, smooth_path=2)
        for x, z in ((-0.9, 8.93), (0.0, 9.07), (0.95, 9.22)):
            s.lathe([(0.074, -0.02), (0.086, 0.0), (0.074, 0.02)], (x, y, z), "old_rope", rot=(0, PI / 2 - 0.15, 0), segs=9)
    s.tube([(1.7, 1.7, 9.7), (1.7, 1.7, 10.9)], 0.012, "galv", segs=6)            # lightning rod and its wire
    s.tube([(1.7, 1.72, 9.75), (1.73, 1.73, 8.5), (1.72, 1.74, 6.6), (1.62, 1.62, 3.0), (1.90, 1.90, 0.3), (1.95, 1.95, -0.3)], 0.008, "galv", segs=5)
    s.begin("things")                                                              # searchlight on the +X wall, sandbags, a box
    s.density = 1.0
    s.lathe([(0.0, 0.10), (0.07, 0.10), (0.075, 0.05), (0.16, 0.02), (0.17, 0.0), (0.0, 0.0)], (1.75, 0, 7.855), "lantern_iron", segs=16)
    s.tube([(1.62, 0.10, 7.88), (1.55, 0.16, 7.70), (1.66, 0.14, 7.2), (1.66, 0.14, 6.66)], 0.012, "black_rubber", segs=6, smooth_path=2)
    for k, (x, y, z, a) in enumerate(((-0.6, -1.62, 7.91, 0.0), (0.05, -1.66, 7.92, 0.1), (-0.25, -1.64, 8.05, -0.05), (-1.1, 1.64, 7.91, 0.05))):
        s.box((0.58, 0.26, 0.15), (x, y, z), "sandbag", rot=(0, 0, a), bevel=0.055, segs=2)
    with s.at((-1.2, 1.1, 6.645), (0, 0, 0.3)):
        s.crate(0.6, 0.42, 0.36, "tower_board", 3, 0.016)
    lamp(s)
    s.bake(int(2048 * q))
    it = []
    for k in range(4):
        it += [(t, R(PI / 2 * k)) for t in ("leg", "face", "side" if k != 3 else "side_door")]
    it += [(t, Matrix.Diagonal((1, k, 1, 1))) for t in ("corner_hi", "corner_lo") for k in (1, -1)]
    it += [(t, None) for t in ("floor", "roof", "stairs", "landings", "inside", "things")]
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
    s.export(m, it, cam=(1.0, -0.8, 0.1), shots=[("cab", (1, -0.8, 0.3), (0, 0, 7.9), 1.9), ("foot", (-1, -0.7, 0.15), (-0.5, 0, 1.6), 1.6), ("below", (0.9, -1.0, -0.6), (0, 0, 7.6), 1.9),
                                                         ("stairs", (-1, -0.75, 0.2), (-2.4, 1.2, 4.0), 4.6), ("door", (-1, -0.5, 0.35), (-2.0, -0.9, 7.7), 1.7)])
    s.export("SM_GuardTower_Searchlight", [("lamp", None)], pane, cam=(1.0, -0.8, 0.2))
    beam()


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
    for f in names or ("posts", "tower", "turbine", "sea"):
        globals()[f](q)
