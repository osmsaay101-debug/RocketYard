"""
G-120: what the hands work on, seen from close by. Two texture sets:

  T_Tactile_Lock   SM_Lock_Case (the closed lock on the cell's door) and the same lock cut open along its side: SM_Lock_Housing, _Plug,
                   _KeyPin, _DriverPin, _Spring, _Wrench, _Pick, _PickTip
  T_Tactile_Rig    SM_Rig_Frame (the bench in front of the rocket with its three boards), _BoltSeat, _Bolt, _Spanner, _WeldPlates, _Bead,
                   _Torch, _GaugeMark, _Needle, _PumpHandle

  blender.exe --background --factory-startup --python build_tactile_props_g120.py -- [lock] [rig] [q=0.5]

Everything here is written in cm. Unreal gets (x, -y, z). The numbers are those of the code: ASolitaryLockView (Activities/SolitaryLockView)
and namespace RocketRig (Escape/RocketAssemblyRig.cpp); seam_z is RYRocket::SeamY.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_roadside_g36_common as road  # noqa: E402
from build_roadside_g36_common import PI, Matrix, Paint, Parts, Vector, args, bmesh, bpy, kit, np, style  # noqa: E402

road.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Tactile")
road.TEX = kit.TEX = os.path.join(road.OUT, "Textures")
road.WORK = kit.OUT = kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "TactileG120")
for d in (road.OUT, road.TEX, road.WORK):
    os.makedirs(d, exist_ok=True)

_near = dict(edge=0.004, dust=0.0, streaks=0.0)                                    # seen from near: thin worn edges, no dirt from the ground
_lock = dict(edge=0.010, dust=0.0, streaks=0.0)                                    # the lock is modelled ten times as big
# only half metal: in the dark cell there is little that a mirror could show
style("tl_iron", like="iron_cast", a="#41474A", b="#2E3336", under="#8A9194", wear=0.6, rough=0.55, metal=0.4, rust=0.22, bump=0.5, **_lock)
style("tl_plate", like="steel_dark", a="#565D5F", b="#3F4547", under="#9AA1A3", wear=0.65, rough=0.5, metal=0.4, rust=0.34, bump=0.3, **_lock)
style("tl_cut", like="steel", a="#8E979B", b="#757E82", under="#C6CDD0", wear=0.4, rough=0.36, metal=0.35, rust=0.0, bump=0.10, grime=0.5, **_lock)
style("tl_bore", like="steel_dark", a="#2E3133", b="#212425", under="#6B7072", wear=0.4, rough=0.5, metal=0.3, rust=0.05, bump=0.1, **_lock)
style("tl_brass", like="steel", a="#B98A3A", b="#8F6526", under="#F0D28A", wear=0.6, rough=0.34, metal=0.5, rust=0.0, bump=0.12, grime=0.9, **_lock)
style("tl_brass_cut", like="steel", a="#D9AE57", b="#BE9140", under="#F7E2A6", wear=0.4, rough=0.28, metal=0.35, rust=0.0, bump=0.06, grime=0.7, **_lock)
style("tl_keyway", like="steel", a="#6E4F20", b="#4B3513", under="#B48C46", wear=0.3, rough=0.55, metal=0.3, rust=0.0, bump=0.1, **_lock)
style("tl_pin", like="steel", a="#E2B14C", b="#C48F35", under="#FBE7B0", wear=0.55, rough=0.24, metal=0.55, rust=0.0, bump=0.05, grime=0.5, **_lock)
style("tl_driver", like="steel", a="#B9C2C7", b="#98A2A8", under="#F0F4F6", wear=0.5, rough=0.24, metal=0.6, rust=0.0, bump=0.05, grime=0.6, **_lock)
style("tl_spring", like="steel", a="#A9B1B5", b="#868F94", under="#E8ECEE", wear=0.4, rough=0.3, metal=0.6, rust=0.0, bump=0.04, grime=0.5, **_lock)
style("tl_pick", like="steel_dark", a="#5F6B75", b="#46515A", under="#C5CDD3", wear=0.6, rough=0.3, metal=0.5, rust=0.02, bump=0.05, **_lock)
style("tl_grip", kind="wood", a="#8A4527", b="#592613", under="#C98A57", wear=0.45, rough=0.5, bump=0.6, grime=0.5, **_lock)
style("tl_rubber", kind="plain", a="#2B2B2D", b="#1D1D1F", under="#5B5956", wear=0.45, rough=0.62, bump=0.2, **_lock)

style("tr_post", like="wood_weathered", a="#8B7253", b="#5B4631", under="#B79C74", wear=0.6, dust=0.7, streaks=0.0)
style("tr_board", like="wood_pale", a="#A17F52", b="#765A37", under="#CBAA79", wear=0.6, rough=0.8, bump=0.6, grime=0.7, **_near)
style("tr_iron", like="steel_rusty", a="#5D4A40", b="#6E452D", rust=0.6, dust=0.35)
style("tr_teal", like="paint_blue", a="#3E7F79", b="#2F625E", under="#8F8B84", wear=0.62, rough=0.5, rust=0.42, bump=0.12, **_near)
style("tr_red", like="paint_red", a="#A5402B", b="#7F2E20", under="#8F8A84", wear=0.6, rough=0.5, rust=0.4, bump=0.12, **_near)
style("tr_yellow", like="paint_yellow", a="#C99A35", b="#A47A28", under="#8B867E", wear=0.6, rough=0.5, rust=0.35, bump=0.12, **_near)
style("tr_steel", like="steel", a="#8C979D", b="#6E787E", under="#C9D1D5", wear=0.6, rough=0.36, metal=0.88, rust=0.12, bump=0.10, **_near)
style("tr_plate_a", like="steel", a="#7F8D97", b="#66737C", under="#BCC7CE", wear=0.5, rough=0.42, metal=0.8, rust=0.16, bump=0.16, **_near)
style("tr_plate_b", like="steel", a="#94866F", b="#756853", under="#C9BFA9", wear=0.5, rough=0.5, metal=0.7, rust=0.34, bump=0.2, **_near)
style("tr_groove", like="steel_dark", a="#2B2624", b="#1D1A19", under="#5A4C42", wear=0.3, rough=0.7, metal=0.5, rust=0.2, bump=0.3, **_near)
style("tr_bolt", like="steel", a="#A7AEB2", b="#858D92", under="#E6EBED", wear=0.65, rough=0.3, metal=0.92, rust=0.10, bump=0.08, **_near)
style("tr_seat", like="steel_dark", a="#5B6469", b="#434B50", under="#AEB6BA", wear=0.6, rough=0.42, metal=0.88, rust=0.10, bump=0.12, **_near)
style("tr_tool", like="steel", a="#C3CACE", b="#A0A8AD", under="#F2F5F6", wear=0.5, rough=0.24, metal=0.95, rust=0.03, bump=0.05, **_near)
style("tr_bead", like="steel", a="#8B8781", b="#5F5A55", under="#D2CEC8", wear=0.65, rough=0.4, metal=0.8, rust=0.10, bump=0.3, grime=0.9, **_near)
style("tr_copper", like="steel", a="#B56A43", b="#84482B", under="#EBAE84", wear=0.6, rough=0.36, metal=0.9, rust=0.0, bump=0.1, **_near)
style("tr_brass", like="steel", a="#C2943F", b="#946A2A", under="#F2D88F", wear=0.6, rough=0.32, metal=0.92, rust=0.0, bump=0.08, **_near)
style("tr_black", kind="plain", a="#2B2B2D", b="#1D1D1F", under="#5B5956", wear=0.45, rough=0.62, bump=0.2, **_near)
style("tr_hose", kind="plain", a="#32302D", b="#232120", under="#5F5A52", wear=0.35, rough=0.8, bump=0.3, dust=0.3, streaks=0.0)
style("tr_dial", like="enamel_white", a="#EAE4D2", b="#D8D0BB", under="#B8AD94", wear=0.05, rough=0.4, rust=0.0, bump=0.02, grime=0.7, **_near)
style("tr_needle", like="paint_red", a="#C2261A", b="#9C1D14", under="#E08B7E", wear=0.2, rough=0.35, rust=0.0, bump=0.04, **_near)
style("tr_mark", kind="plain", a="#3FA64B", b="#35903F", under="#8FD095", wear=0.1, rough=0.5, bump=0.02, **_near)
style("tr_drum", like="paint_red", a="#8C3626", b="#6B281C", under="#7F7770", wear=0.7, rough=0.6, rust=0.62, dust=0.4)

ALONG_X = Matrix.Rotation(PI / 2, 4, "Y")                                          # local z becomes x
UPRIGHT = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))         # an outline (y, z) with its thickness along x
SIDEWAYS = Matrix.Rotation(PI / 2, 4, "X")                                         # an outline (x, z) with its thickness along y
PINS = [2.6 + 2.106 * i for i in range(5)]                                         # ASolitaryLockView::FirstPinX, 78 steps of UnitCm
SEAM_HALF = 26.0


def seam_z(y):
    """RYRocket::SeamY of an even stage"""
    u = max(0.0, min(1.0, (y / SEAM_HALF + 1) / 2))
    return (4.7 * math.sin(u * 8.4 + 0.3) + math.sin(u * 17 + 1.3)) * max(0.0, math.sin(PI * u)) ** 0.6


class Cm(Parts):
    """Parts written in cm; big: how many times bigger than real the piece is while it is baked"""

    def __init__(self, name, big, seed):
        super().__init__("Tactile_" + name, seed)
        self.unit = 0.01 * big

    def begin(self, tag, density=1.0):
        super().begin(tag)
        self.frame = self.frame @ Matrix.Scale(self.unit, 4)
        self.density = density

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None, tone=None):
        n0 = len(self.bm.verts)
        super().add(tmp, mat, loc, rot, smooth, pc, tone)
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts[n0:]:                                               # the grain of the wood is measured in metres
            v[self.pc] = v[self.pc] * self.unit

    def rod(self, r, x0, x1, mat, y=0.0, z=0.0, segs=24, **kw):
        """A round piece along x"""
        self.cyl(r, abs(x1 - x0), ((x0 + x1) / 2, y, z), mat, rot=ALONG_X, segs=segs, **kw)

    def spin(self, rows, mat, y=0.0, z=0.0, x=0.0, segs=32):
        """Turned round the x axis: rows of (radius, x)"""
        self.lathe(rows, (x, y, z), mat, rot=ALONG_X, segs=segs)

    def hexa(self, r, x0, x1, mat, y=0.0, z=0.0, turn=0.0, bevel=0.15):
        self.cyl(r, x1 - x0, ((x0 + x1) / 2, y, z), mat, rot=Matrix.Rotation(turn, 4, "X") @ ALONG_X, segs=6, bevel=bevel)

    def split(self, tmp, pick):
        """Adds a solid, each face with the style pick(face). The normals stay: add() would turn the walls of a hole inside out"""
        tmp.normal_update()
        new, off, tone = {}, Vector([self.u(0, 0.5) for _ in range(3)]), self.rng.random()
        for f in tmp.faces:
            mat = pick(f)
            if mat not in self.mats:
                self.mats.append(mat)
            vs = []
            for v in f.verts:
                if (v, mat) not in new:
                    w = new[(v, mat)] = self.bm.verts.new(self.frame @ v.co)
                    w[self.pc], w[self.pr] = v.co * self.unit + off, tone
                vs.append(new[(v, mat)])
            try:
                g = self.bm.faces.new(vs)
            except ValueError:                                                     # twice the same face: a leftover of the cut
                continue
            g.material_index, g.smooth, g[self.td] = self.mats.index(mat), f.smooth, self.density
        tmp.free()


# -- solids that are cut with one another ------------------------------------------------------------------------------------
def solid_box(lo, hi, bevel=0.0):
    t = bmesh.new()
    bmesh.ops.create_cube(t, size=1.0)
    bmesh.ops.scale(t, vec=[b - a for a, b in zip(lo, hi)], verts=t.verts)
    bmesh.ops.translate(t, vec=[(a + b) / 2 for a, b in zip(lo, hi)], verts=t.verts)
    if bevel:
        bmesh.ops.bevel(t, geom=list(t.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5)
    return t


def solid_rod(r, a, b, axis="X", at=(0.0, 0.0), segs=48):
    """Round bar along x (at = y, z) or z (at = x, y)"""
    t = bmesh.new()
    bmesh.ops.create_cone(t, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=b - a)
    for f in t.faces:
        f.smooth = len(f.verts) == 4
    m = Matrix.Translation((0, 0, (a + b) / 2))
    m = Matrix.Translation((0, at[0], at[1])) @ ALONG_X @ m if axis == "X" else Matrix.Translation((at[0], at[1], 0)) @ m
    bmesh.ops.transform(t, matrix=m, verts=t.verts)
    return t


def carve(base, join=(), cut=()):
    """base + join - cut -> bmesh"""
    def ob(t):
        me = bpy.data.meshes.new("t")
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        t.to_mesh(me)
        t.free()
        o = bpy.data.objects.new("t", me)
        bpy.context.scene.collection.objects.link(o)
        return o
    b, others = ob(base), []
    for op, its in (("UNION", join), ("DIFFERENCE", cut)):
        for t in its:
            o = ob(t)
            m = b.modifiers.new("b", "BOOLEAN")
            m.operation, m.object, m.solver = op, o, "EXACT"
            others.append(o)
    bpy.context.view_layer.update()
    done = b.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = bmesh.new()
    out.from_mesh(done.to_mesh())
    done.to_mesh_clear()
    for o in others + [b]:
        bpy.data.objects.remove(o)
    bmesh.ops.remove_doubles(out, verts=out.verts, dist=0.002)
    bmesh.ops.dissolve_degenerate(out, edges=out.edges, dist=0.002)
    return out


# -- the lock ----------------------------------------------------------------------------------------------------------------
def housing_solids():
    base = solid_rod(3.95, 0.0, 12.7)
    join = [solid_box((0.05, -2.75, 0.0), (12.7, 2.75, 7.4), 0.35), solid_rod(4.5, -0.1, 0.95), solid_box((12.6, -6.6, -7.4), (13.9, 6.6, 11.0), 0.3)]
    return base, join


def plate_screws(s):
    for y in (-5.2, 5.2):
        for z in (-6.0, 9.6):
            s.spin([(0, -0.55), (0.55, -0.5), (0.95, -0.2), (1.0, 0.0)], "tl_plate", y, z, x=12.6, segs=18)
            s.box((0.18, 1.5, 0.2), (12.08, y, z), "tl_bore", rot=(s.u(0, 3), 0, 0), bevel=0.0)


def lock_parts(s):
    on_cut = lambda f: abs(f.calc_center_median().y) < 0.01 and abs(f.normal.y) > 0.99

    # the closed lock on the door, for everybody
    s.begin("case", 0.42)
    base, join = housing_solids()
    s.split(carve(base, join, [solid_rod(2.98, -1.0, 12.3)]), lambda f: "tl_plate" if f.calc_center_median().x > 12.55 else "tl_iron")
    plug = carve(solid_rod(2.9, -0.2, 12.2), [solid_rod(3.4, -0.55, -0.1)],
                 [solid_box((-1.0, -0.45, -2.1), (6.0, 0.45, 1.25)), solid_box((-1.0, 0.3, -0.7), (6.0, 0.9, -0.1)), solid_box((-1.0, -0.9, -1.5), (6.0, -0.3, -0.9))])
    s.split(plug, lambda f: "tl_keyway" if f.calc_center_median().x > -0.5 and max(abs(c) for c in f.calc_center_median().yz) < 2.2 else "tl_brass")
    for x in PINS:
        s.cyl(0.72, 0.3, (x, 0, 7.42), "tl_brass", segs=16, bevel=0.06)
    plate_screws(s)

    # the same, its near side taken off at the plane of the pins
    s.begin("housing", 1.0)
    base, join = housing_solids()
    holes = [solid_rod(r, a, b, "Z", (x, 0.0), 24) for x in PINS for r, a, b in ((0.60, 1.0, 6.5), (0.76, 6.42, 8.0))]
    body = carve(base, join, [solid_rod(2.98, -1.0, 12.3), solid_box((-2.0, -20.0, -20.0), (12.6, 0.0, 20.0))] + holes)

    def of(f):
        c = f.calc_center_median()
        if on_cut(f) and c.x < 12.6:
            return "tl_cut"
        if c.x > 12.55:
            return "tl_plate"
        return "tl_bore" if math.hypot(c.y, c.z) < 2.99 or (abs(c.y) < 0.61 and 2.5 < c.z < 6.6) else "tl_iron"
    s.split(body, of)
    for x in PINS:                                                                 # the screws that hold the springs in, cut too
        s.split(carve(solid_rod(0.74, 6.42, 7.55, "Z", (x, 0.0), 24), (), [solid_box((x - 2, -5, 0), (x + 2, 0.0, 20)), solid_box((x - 0.9, -0.12, 7.32), (x + 0.9, 0.12, 8))]),
                lambda f: "tl_brass_cut" if on_cut(f) else "tl_brass")
    plate_screws(s)

    s.begin("plug", 1.0)
    holes = [solid_rod(0.60, 0.6, 3.4, "Z", (x, 0.0), 24) for x in PINS]
    key = [solid_box((-1.0, -1.0, -2.1), (11.7, 0.5, 1.15)), solid_box((-1.0, 0.3, -0.75), (11.7, 0.95, -0.15))]
    body = carve(solid_rod(2.9, -0.2, 12.2), [solid_rod(3.4, -0.55, -0.1)], [solid_box((-2.0, -20.0, -20.0), (20.0, 0.0, 20.0))] + key + holes)

    def of_plug(f):
        c = f.calc_center_median()
        if on_cut(f):
            return "tl_brass_cut"
        return "tl_keyway" if -0.54 < c.x < 12.1 and math.hypot(c.y, c.z) < 2.6 else "tl_brass"
    s.split(body, of_plug)

    s.begin("keypin", 1.3)                                                         # 1.5 high, stretched to the pin's length
    s.lathe([(0, 0), (0.17, 0.02), (0.30, 0.12), (0.50, 0.34), (0.50, 0.95), (0.46, 0.99), (0.46, 1.07), (0.50, 1.11), (0.50, 1.44), (0.46, 1.5), (0, 1.5)], (0, 0, 0), "tl_pin", segs=26)
    s.begin("driver", 1.3)
    s.lathe([(0, 0), (0.46, 0), (0.50, 0.05), (0.50, 0.30), (0.36, 0.42), (0.36, 1.20), (0.50, 1.32), (0.50, 1.55), (0.46, 1.60), (0.26, 1.60), (0.26, 1.674), (0, 1.674)],
            (0, 0, 0), "tl_driver", segs=26)
    s.begin("spring", 0.9)
    n, turns = 12, 7.0
    pts = [(0.42 * math.cos(2 * PI * k / n), 0.42 * math.sin(2 * PI * k / n), 0.07 + 1.46 * min(1.0, max(0.0, (k / n - 0.7) / (turns - 1.4)))) for k in range(int(turns * n) + 1)]
    s.tube(pts, 0.066, "tl_spring", segs=6)

    # the tools: the pick's tip is at the origin, its body along -x
    s.begin("pick", 1.0)
    s.prism([(-9.0, -1.02), (-1.36, -0.98), (-1.20, -0.86), (-1.31, -0.77), (-1.17, -0.62), (-9.0, -0.60)], 0.17, "tl_pick", rot=SIDEWAYS, bevel=0.03)
    rows = [(-8.2, 0.28), (-8.5, 0.44), (-10.0, 0.50), (-13.0, 0.58), (-16.0, 0.52), (-17.4, 0.42), (-17.7, 0.2)]
    s.loft([[(x, math.cos(a) * r * 0.62, -0.8 + math.sin(a) * r) for a in (2 * PI * k / 14 for k in range(14))] for x, r in rows], "tl_grip")
    for x in (-9.6, -12.9, -16.2):
        for f in (1, -1):
            s.rivet((x, f * 0.31, -0.8), (0, f, 0), 0.16, "tl_brass", segs=10)
    s.cyl(0.42, 0.5, (-8.35, 0, -0.8), "tl_brass", rot=ALONG_X, segs=16, bevel=0.06)
    s.begin("tip", 1.3)
    s.prism([(-1.36, -0.98), (-0.30, -1.00), (0.02, -0.88), (0.24, -0.55), (0.26, -0.16), (0.12, -0.02), (-0.06, 0.0), (-0.20, -0.10), (-0.34, -0.42), (-0.58, -0.58), (-1.17, -0.62),
             (-1.31, -0.77), (-1.20, -0.86)], 0.17, "tl_pick", rot=SIDEWAYS, bevel=0.03)
    s.begin("wrench", 1.0)                                                         # lies on the floor of the keyway, its arm comes out to the hand
    s.box((2.6, 0.34, 0.24), (1.1, 0.16, -1.86), "tl_driver", bevel=0.04)
    s.tube([(0.2, 0.16, -1.86), (-0.7, 0.16, -1.86), (-1.25, -0.10, -1.95), (-1.45, -0.9, -2.35), (-1.5, -5.6, -4.9), (-1.5, -8.6, -6.5)], 0.19, "tl_driver", segs=10, smooth_path=4)
    s.lathe([(0, 0), (0.36, 0.02), (0.42, 0.12), (0.42, 2.4), (0.34, 2.6), (0, 2.62)], (-1.5, -6.4, -5.33), "tl_rubber",
            rot=Vector((0, 0, 1)).rotation_difference(Vector((0, -3.0, -1.6)).normalized()).to_matrix().to_4x4(), segs=14)


LOCK = {"SM_Lock_Case": "case", "SM_Lock_Housing": "housing", "SM_Lock_Plug": "plug", "SM_Lock_KeyPin": "keypin", "SM_Lock_DriverPin": "driver", "SM_Lock_Spring": "spring",
        "SM_Lock_Pick": "pick", "SM_Lock_PickTip": "tip", "SM_Lock_Wrench": "wrench"}


# -- the rig -----------------------------------------------------------------------------------------------------------------
BOLTS, SEAM, GAUGE = (3.0, -62.0, 112.0), (3.4, 0.0, 115.0), (5.0, 64.0, 114.0)
DIAL, PUMP, VALVE = (5.6, 64.0, 128.0), (16.0, 64.0, 98.0), (16.0, 50.0, 111.0)
SPOTS = ((-14, 14), (14, 14), (14, -14), (-14, -14))                               # RYRocket::BoltAt of the first stage


def dial_png(name, fn):
    """A picture of the dial, +-12 cm: fn(radius in cm, degrees clockwise from the top) -> mask"""
    n = 768
    y, x = np.mgrid[0:n, 0:n]
    x, y = ((x + 0.5) / n - 0.5) * 24, ((y + 0.5) / n - 0.5) * 24
    img = np.clip(fn(np.hypot(x, y), np.degrees(np.arctan2(x, y))), 0, 1)
    im = bpy.data.images.new(name, n, n)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([img, img, img, np.ones((n, n))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(road.WORK, "txt_%s.png" % name), "PNG"
    im.save()
    return im.filepath_raw


def dial_strokes(r, a):
    img = ((np.abs(r - 8.25) < 0.05) & (np.abs(a) <= 120.4)).astype(float)
    for k in range(-24, 25):                                                       # 240 degrees: RocketRig::NeedleSweep
        long_ = k % 4 == 0
        img = np.maximum(img, ((np.abs(a - k * 5) * PI / 180 * r < (0.13 if long_ else 0.06)) & (r < 8.25) & (r > (6.7 if long_ else 7.5))).astype(float))
    return img


def frame(s, strokes, danger):
    p = Paint("tr_dial")                                                           # the frame is the first piece: it stands at the origin of the bake
    at = tuple(c * 0.01 for c in (DIAL[0] - 0.05, DIAL[1], DIAL[2]))
    for png, colour in ((danger, "#B3281C"), (strokes, "#26231F")):
        p.decal(png, at, (0, 1, 0), (0, 0, 1), (0.24, 0.24), (1, 0, 0), colour, worn=0.0, depth=0.01)

    s.begin("frame", 0.32)
    for y in (-96, -34, 36, 96):                                                   # posts, rails and feet
        s.box((7, 7, 146), (-7.5, y, 73), "tr_post", bevel=0.7)
    for y in (-96, 96):
        s.box((66, 7.5, 7), (-6, y, 3.5), "tr_post", bevel=0.7)
        s.beam((-7.5, y, 40), (22, y, 6), 5, 4, "tr_post", bevel=0.4)
        for z in (30, 84):
            s.box((0.5, 9, 9), (-0.95, y, z), "tr_iron", bevel=0.1)
            for a in (-2.6, 2.6):
                s.rivet((-0.7, y + a, z + a), (1, 0, 0), 0.8, "tr_iron", segs=8)
    for z, h in ((141, 9), (84, 8), (30, 8)):
        s.box((5, 200, h), (-3.6, 0, z), "tr_post", bevel=0.6)
    s.box((3.2, 204, 11), (0.2, 0, 141.5), "tr_post", bevel=0.6)
    for x, w in ((4.6, 13), (18.2, 12.6)):                                         # the shelf under the boards
        s.box((w, 132, 2.2), (x, -30, 80), "tr_board", bevel=0.3)
    for y in (-94, -30, 34):
        s.beam((-2, y, 60), (20, y, 77.5), 4, 3, "tr_post", bevel=0.4)

    # left: the plate the bolts go through
    s.density = 0.35
    for y in (-14, 14):
        s.box((5, 8, 58), (-1.2, BOLTS[1] + y, 113), "tr_post", bevel=0.5)
    s.density = 1.0
    x0 = BOLTS[0]
    s.box((1.6, 46, 46), (x0 - 0.8, BOLTS[1], BOLTS[2]), "tr_teal", bevel=0.35)
    for y in (-20.6, 20.6):
        for z in (-20.6, 20.6):
            s.spin([(1.5, 0), (1.5, 0.25), (0.95, 0.3), (0.85, 0.75), (0, 0.9)], "tr_iron", BOLTS[1] + y, BOLTS[2] + z, x=x0, segs=14)
    s.spin([(7.4, 0.0), (7.4, 0.55), (6.9, 0.8), (5.9, 0.8), (5.5, 0.45), (3.2, 0.45), (2.8, 0.9), (1.1, 1.05), (0, 1.05)], "tr_steel", BOLTS[1], BOLTS[2], x=x0, segs=40)
    for k in range(8):
        a = 2 * PI * (k + 0.5) / 8
        s.rivet((x0 + 0.8, BOLTS[1] + 6.4 * math.cos(a), BOLTS[2] + 6.4 * math.sin(a)), (1, 0, 0), 0.32, "tr_steel", segs=8)

    # middle: the board the plates to be welded are clamped to
    s.density = 0.6
    for k in range(4):
        s.box((1.9, 66, 10.4), (0.9, 0, SEAM[2] - 15.9 + 10.6 * k), "tr_board", bevel=0.25)
        for y in (-31.6, 31.6):
            s.rivet((1.85, y, SEAM[2] - 15.9 + 10.6 * k), (1, 0, 0), 0.5, "tr_iron", segs=8)
    s.density = 0.9
    for y in (-21, 21):
        for f in (1, -1):
            z = SEAM[2] + f * 19.6
            s.box((3.0, 4.6, 3.0), (3.2, y, z), "tr_yellow", bevel=0.3)
            s.box((1.1, 4.6, 5.4), (4.3, y, z - f * 1.9), "tr_yellow", bevel=0.3)
            s.hexa(1.15, 4.8, 6.0, "tr_steel", y, z + f * 0.1, turn=s.u(0, 1))
            s.rod(0.55, 5.9, 6.9, "tr_steel", y, z + f * 0.1, segs=12)
    s.box((2.4, 3.4, 5.0), (3.3, 30.6, SEAM[2] - 12.5), "tr_copper", bevel=0.4)    # the earth clamp and its cable
    s.box((1.0, 2.4, 7.0), (4.6, 31.2, SEAM[2] - 15.0), "tr_red", bevel=0.3)
    s.density = 0.4
    s.tube([(4.0, 31, SEAM[2] - 18), (4.5, 32, SEAM[2] - 24), (6, 33, 85), (9, 38, 70), (4, 39, 52), (3, 40, 34), (10, 41, 12), (24, 36, 1.4), (38, 20, 1.2)], 0.75, "tr_hose", segs=8, smooth_path=5)

    # right: gauge, pump, valve and the drum they feed
    s.density = 0.7
    s.box((1.6, 44, 54), (1.2, GAUGE[1], 112.5), "tr_teal", bevel=0.35)
    for y in (-19.6, 19.6):
        for z in (88.0, 137.0):
            s.spin([(1.5, 0), (1.5, 0.25), (0.95, 0.3), (0.85, 0.75), (0, 0.9)], "tr_iron", GAUGE[1] + y, z, x=2.0, segs=14)
    s.density = 1.25
    # a low rim, and a narrow last ring on the dial: the smooth edge would shade the green band and the red end otherwise
    s.spin([(12.6, -3.6), (12.6, 0.1), (12.2, 0.5), (11.4, 0.5), (11.0, 0.25), (10.9, 0.0)], "tr_brass", DIAL[1], DIAL[2], x=DIAL[0] - 0.05, segs=56)
    s.density = 1.9
    s.spin([(0, -0.3), (11.2, -0.3), (11.2, 0), (11.0, 0), (5.0, 0), (0, 0)], "tr_dial", DIAL[1], DIAL[2], x=DIAL[0] - 0.05, segs=56)
    s.density = 0.9
    for k in range(4):
        a = PI / 4 + PI / 2 * k
        s.rivet((DIAL[0] + 0.45, DIAL[1] + 11.75 * math.cos(a), DIAL[2] + 11.75 * math.sin(a)), (1, 0, 0), 0.36, "tr_iron", segs=8)
    px, pz = 6.0, 109.0                                                            # the pipes meet under the dial
    s.cyl(1.25, 9.0, (px, 64, 112.8), "tr_brass", segs=16)
    s.cyl(2.0, 1.6, (px, 64, 114.6), "tr_brass", segs=6, bevel=0.15)
    s.sphere(2.3, (px, 64, pz), "tr_brass", u=16, v=10)
    for z in (pz - 2.4, 86.0):
        s.cyl(1.9, 1.5, (px, 64, z), "tr_brass", segs=6, bevel=0.15)
    s.tube([(px, 64, pz), (px, 64, 98), (px, 64, 83.5), (px + 0.8, 64, 81.6), (px + 3, 64, 81), (PUMP[0], 64, 81)], 1.1, "tr_copper", segs=12)
    s.tube([(px, 64, pz), (px, 56, pz), (px, 51.4, pz), (px + 0.7, 50.3, pz), (px + 2.4, 50, pz), (VALVE[0], 50, pz)], 1.1, "tr_copper", segs=12)
    s.cyl(1.8, 1.5, (px, 60.6, pz), "tr_brass", rot=(PI / 2, 0, 0), segs=6, bevel=0.15)
    s.lathe([(0, -2.4), (1.5, -2.4), (2.0, -2.2), (2.0, -0.4), (1.5, 0), (1.5, 1.2), (2.3, 1.5), (2.3, 2.6), (1.3, 3.0), (0.9, 3.6), (0, 3.7)], (VALVE[0], VALVE[1], pz), "tr_brass", segs=20)
    s.box((0.4, 5.6, 0.9), (VALVE[0], VALVE[1] - 2.4, pz + 3.4), "tr_red", rot=(0.35, 0, 0), bevel=0.12)
    s.density = 0.9
    s.lathe([(4.4, 52), (4.4, 84.6), (4.9, 84.8), (4.9, 87.4), (3.0, 88.0), (3.0, 89.2), (1.0, 89.4)], (PUMP[0], 64, 0), "tr_red", segs=28)
    for z in (55, 70):
        s.cyl(4.8, 1.8, (PUMP[0], 64, z), "tr_iron", segs=28, bevel=0.15)
        s.box((14, 3, 1.4), (4.5, 64, z), "tr_iron", bevel=0.2)
    s.density = 0.4
    s.tube([(PUMP[0], 60, 54), (PUMP[0], 56.6, 52.8), (PUMP[0] + 1, 55, 47)], 1.3, "tr_hose", segs=10, smooth_path=4)
    s.lathe([(0, 2), (17, 2), (17.6, 3), (17.2, 4), (17.2, 17), (17.8, 17.6), (17.2, 18.2), (17.2, 32), (17.8, 32.6), (17.2, 33.2), (17.2, 46), (17.6, 47), (17, 48), (16.4, 47.2), (0, 47.2)],
            (13, 66, -1.9), "tr_drum", segs=32)
    s.cyl(2.4, 1.6, (PUMP[0] + 1, 55, 45.9), "tr_brass", segs=8, bevel=0.2)

    # what lies on the shelf: a tin of bolts, wire, electrodes
    s.density = 0.5
    s.lathe([(0, 0.2), (5.0, 0.2), (5.2, 0.6), (5.2, 6.8), (5.4, 7.0), (5.0, 7.0), (4.9, 1.2), (0, 1.2)], (14, -80, 81), "tr_plate_b", segs=20)
    for k in range(7):
        a = k * 0.9
        s.cyl(1.2, 1.3, (14 + 2.6 * math.cos(a), -80 + 2.6 * math.sin(a), 86.0 + 0.3 * (k % 3)), "tr_bolt", rot=(s.u(-0.7, 0.7), s.u(-0.7, 0.7), 0), segs=6, bevel=0.12)
    for k, r in enumerate((5.6, 5.9, 5.5)):
        s.tube([(16 + r * math.cos(2 * PI * j / 22), -8 + r * math.sin(2 * PI * j / 22), 81.9 + 0.9 * k) for j in range(22)], 0.42, "tr_copper", segs=6, closed=True)
    for k in range(6):
        s.cyl(0.32, 26, (13 + 0.75 * k, 14 + s.u(-1.2, 1.2), 81.5 + 0.3 * (k % 2)), "tr_bead", rot=(PI / 2, 0, s.u(-0.05, 0.05)), segs=6)
    s.solid("SM_Rig_Frame", (-0.03, 0.0, 0.73), (0.13, 2.04, 1.46))
    s.solid("SM_Rig_Frame", (0.13, 0.66, 0.24), (0.34, 0.34, 0.48))
    s.solid("SM_Rig_Frame", (0.115, -0.30, 0.80), (0.26, 1.32, 0.05))


def rig_parts(s):
    s.begin("seat", 1.0)                                                           # welded to the plate, the bolt goes into it
    s.spin([(3.7, 0), (3.6, 0.28), (3.25, 0.55), (1.75, 0.6), (1.4, 0.35), (1.4, -1.2), (0, -1.2)], "tr_seat", segs=30)
    s.begin("bolt", 1.0)                                                           # its origin is under the washer
    s.spin([(1.3, 0.0), (3.05, 0.0), (3.1, 0.08), (3.1, 0.34), (3.0, 0.42), (1.3, 0.42)], "tr_seat", segs=32)
    s.spin([(2.75, 0.42), (2.75, 0.62), (2.3, 0.75)], "tr_bolt", segs=32)
    s.hexa(2.72, 0.6, 2.75, "tr_bolt", bevel=0.14)
    s.spin([(2.12, 2.74), (1.95, 2.92), (1.3, 2.95), (1.15, 2.84), (0, 2.84)], "tr_bolt", segs=24)
    for k in range(3):                                                             # the three strokes of a strong bolt
        a = 2 * PI * k / 3 + PI / 2
        s.box((0.12, 0.75, 0.2), (2.93, 1.55 * math.cos(a), 1.55 * math.sin(a)), "tr_groove", rot=(a, 0, 0), bevel=0.03)
    thread = [(1.28, 0.0)]
    for k in range(15):
        thread += [(1.05, -0.22 - 0.42 * k), (1.30, -0.43 - 0.42 * k)]
    s.spin(thread + [(1.0, -6.9), (0, -6.9)], "tr_bolt", segs=18)

    # ring at one end, jaw at the other; the handle runs up from the ring's middle
    s.begin("spanner", 1.0)
    around = lambda i, r: (math.sin(2 * PI * i / 24) * r, math.cos(2 * PI * i / 24) * r)
    teeth = [around(i, 2.98 if i % 2 else 2.62) for i in range(24)]
    t = bmesh.new()
    V = [[t.verts.new((x, y, z)) for y, z in pts] for pts, x in (([around(i, 4.02) for i in range(24)], -0.72), ([around(i, 4.15) for i in range(24)], -0.55),
                                                                 ([around(i, 4.15) for i in range(24)], 0.55), ([around(i, 4.02) for i in range(24)], 0.72), (teeth, 0.72), (teeth, -0.72))]
    for k, (A, B) in enumerate(zip(V, V[1:] + V[:1])):
        for i in range(24):
            t.faces.new((A[i], A[(i + 1) % 24], B[(i + 1) % 24], B[i])).smooth = k == 1
    s.add(t, "tr_tool")
    s.box((0.86, 1.95, 16.4), (0, 0, 11.9), "tr_tool", bevel=0.28, segs=2)
    s.box((1.0, 1.0, 11.0), (0, 0, 12.0), "tr_seat", bevel=0.2)
    jaw = [(-1.0, 19.6), (-2.4, 20.6), (-3.3, 22.4), (-3.2, 24.6), (-2.2, 26.3), (-1.55, 26.0), (-1.55, 22.6), (-0.9, 21.9), (0.9, 21.9), (1.55, 22.6), (1.55, 26.0), (2.2, 26.3), (3.2, 24.6),
           (3.3, 22.4), (2.4, 20.6), (1.0, 19.6)]
    turn = Matrix.Translation((0, 0, 20)) @ Matrix.Rotation(0.26, 4, "X") @ Matrix.Translation((0, 0, -20))
    s.prism(jaw, 1.1, "tr_tool", rot=turn @ UPRIGHT, bevel=0.15)

    # two plates with a groove between them that runs like RYRocket::SeamY; their front is the board's x
    s.begin("plates", 0.95)
    n = 72
    ys = [-30 + 60 * i / n for i in range(n + 1)]
    for side, mat in ((1, "tr_plate_a"), (-1, "tr_plate_b")):
        t = bmesh.new()
        rows = [[t.verts.new(p) for p in ((-1.2, y, side * 18.0), (-0.25, y, side * 18.0), (0.0, y, side * 17.75), (0.0, y, seam_z(y) + side * 0.62), (-0.95, y, seam_z(y) + side * 0.12),
                                          (-1.2, y, seam_z(y) + side * 0.12))] for y in ys]
        for A, B in zip(rows, rows[1:]):
            for i in range(6):
                t.faces.new((A[i], A[(i + 1) % 6], B[(i + 1) % 6], B[i]))
        t.faces.new(rows[0])
        t.faces.new(rows[-1])
        s.add(t, mat)
    s.density = 0.2
    s.box((0.3, 59, 14), (-1.3, 0, 0), "tr_groove", bevel=0)
    s.density = 1.0
    for y in (-28.3, 28.3):                                                        # tacked at both ends
        s.sphere(0.95, (0.0, y, seam_z(y)), "tr_bead", scale=(0.5, 1.2, 0.95), u=12, v=8)

    s.begin("bead", 1.0)                                                           # one drop of the weld, along y
    t, nu, nv = bmesh.new(), 18, 8
    g = []
    for j in range(nv + 1):
        v = j / nv * 2 - 1
        row = []
        for i in range(nu + 1):
            u = i / nu * 2 - 1
            w = (1 - abs(u) ** 3.0) ** 0.5                                         # rounded ends
            ripple = 0.075 * math.sin((u * 1.55 - v * v * 0.42) * PI * 2.6)
            h = (0.62 + ripple) * math.sqrt(max(0.0, 1 - v * v)) * (0.35 + 0.65 * w)
            row.append(t.verts.new((h - 0.10, u * 1.62, v * (0.28 + 0.72 * w) * (0.94 + ripple * 0.7))))
        g.append(row)
    for A, B in zip(g, g[1:]):
        for i in range(nu):
            t.faces.new((A[i], A[i + 1], B[i + 1], B[i])).smooth = True
    s.add(t, "tr_bead")

    # the tip is at the origin, the hand holds it down on the right
    s.begin("torch", 0.9)
    s.spin([(0, 0.35), (0.16, 0.0), (0.2, 0.9), (0.62, 0.9), (0.62, 0.35), (0.95, 0.25), (1.05, 0.6), (1.1, 3.4), (0.75, 3.9), (0, 3.9)], "tr_copper", segs=20)
    s.spin([(0.8, 3.6), (1.0, 3.8), (1.0, 4.8), (0.7, 5.0)], "tr_brass", segs=16)
    s.tube([(4.4, 0, 0), (6.2, 0.2, -0.2), (8.4, 1.4, -1.5), (10.6, 3.6, -4.0), (12.6, 6.0, -6.8), (13.6, 7.2, -8.2)], 0.68, "tr_steel", segs=12, smooth_path=4)
    p0, p1 = Vector((12.9, 6.3, -7.2)), Vector((19.6, 14.4, -17.0))
    turn = Vector((0, 0, 1)).rotation_difference((p1 - p0).normalized()).to_matrix().to_4x4()
    L = (p1 - p0).length
    s.lathe([(0, 0), (1.2, 0), (1.55, 0.4), (1.55, 1.2), (1.35, 1.7), (1.5, 4.0), (1.62, 8.0), (1.5, L - 1.4), (1.75, L - 0.9), (1.75, L), (0, L)], p0, "tr_red", rot=turn, segs=20)
    for k in range(4):
        s.lathe([(1.45, 0), (1.72, 0.15), (1.72, 0.55), (1.45, 0.7)], p0 + (p1 - p0) * (0.52 + 0.10 * k), "tr_black", rot=turn, segs=20)
    s.box((0.7, 1.1, 3.6), p0 + (p1 - p0) * 0.32 + Vector((1.55, -0.4, 0.9)), "tr_black", rot=turn, bevel=0.2)
    s.density = 0.4
    s.tube([p1 + v for v in (Vector((0, 0, 0)), Vector((2.0, 2.6, -3.4)), Vector((3.2, 5.0, -9.0)), Vector((2.0, 7.0, -20.0)), Vector((0.0, 9.0, -34.0)))], 0.95, "tr_hose", segs=10, smooth_path=5)

    s.begin("mark", 1.0)                                                           # a seventh of the green band, at the top of the dial
    half = math.radians(2.6)
    pts = [(9.0 * math.sin(a), 9.0 * math.cos(a)) for a in (-half, 0, half)] + [(10.45 * math.sin(a), 10.45 * math.cos(a)) for a in (half, 0, -half)]
    s.prism(pts, 0.16, "tr_mark", loc=(0.12, 0, 0), rot=UPRIGHT)
    s.begin("needle", 1.3)
    s.prism([(-0.34, 0), (-0.10, 9.3), (0, 9.7), (0.10, 9.3), (0.34, 0), (0.5, -2.6), (0, -3.0), (-0.5, -2.6)], 0.16, "tr_needle", rot=UPRIGHT)
    s.spin([(1.15, -0.5), (1.15, 0.35), (0.9, 0.6), (0, 0.65)], "tr_brass", segs=22)
    s.begin("pump", 1.0)                                                           # the grip is at the origin, the rod goes down into the cylinder
    s.lathe([(0.62, -17.5), (0.62, -1.0), (1.2, -0.9), (1.35, -0.4)], (0, 0, 0), "tr_tool", segs=16)
    s.lathe([(0, -7.6), (1.0, -7.6), (1.45, -7.2), (1.55, -5.0), (1.25, -1.6), (1.35, 0), (1.25, 1.6), (1.55, 5.0), (1.45, 7.2), (1.0, 7.6), (0, 7.6)], (0, 0, 0), "tr_board", rot=(PI / 2, 0, 0), segs=20)


RIG = {"SM_Rig_Frame": "frame", "SM_Rig_BoltSeat": "seat", "SM_Rig_Bolt": "bolt", "SM_Rig_Spanner": "spanner", "SM_Rig_WeldPlates": "plates", "SM_Rig_Bead": "bead",
       "SM_Rig_Torch": "torch", "SM_Rig_GaugeMark": "mark", "SM_Rig_Needle": "needle", "SM_Rig_PumpHandle": "pump"}
MV, RX = lambda x, y, z: Matrix.Translation((x * 0.01, y * 0.01, z * 0.01)), lambda a: Matrix.Rotation(a, 4, "X")


# -- pictures ----------------------------------------------------------------------------------------------------------------
def picture(name, eye, to, fov, size=(1280, 720)):
    """As the player sees it: eye and target in cm, the field of view in degrees across"""
    sc = bpy.context.scene
    if "TKey" not in bpy.data.objects:
        sc.world = sc.world or bpy.data.worlds.new("w")
        sc.world.use_nodes = True
        bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
        if bg is None:
            bg = sc.world.node_tree.nodes.new("ShaderNodeBackground")
            o = sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
            sc.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.75, 0.82, 0.95, 1), 0.7
        bpy.ops.object.light_add(type="SUN", rotation=(0.65, 0.35, 0.9))
        bpy.context.object.name, bpy.context.object.data.energy, bpy.context.object.data.angle = "TKey", 3.0, 0.08
    c = bpy.data.cameras.new("c")
    c.sensor_width, c.lens, c.clip_start = 36.0, 18.0 / math.tan(math.radians(fov) / 2), 0.01
    o = bpy.data.objects.new("c", c)
    sc.collection.objects.link(o)
    a, b = Vector(eye) * 0.01, Vector(to) * 0.01
    o.location, o.rotation_euler = a, (b - a).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 48, True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = os.path.join(road.WORK, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[KIT] picture", sc.render.filepath)


def place(obs, spots):
    """Copies of the finished meshes for one picture"""
    out = []
    for mesh, mx in spots:
        o = bpy.data.objects.new("P_" + mesh, obs[mesh].data)
        o.matrix_world = mx or Matrix()
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def clear(shown):
    for o in shown:
        bpy.data.objects.remove(o)


def do_lock(q):
    s = Cm("Lock", 10, 120)
    lock_parts(s)
    s.bake(int(2048 * q))
    obs = {m: s.export(m, [(t, None)], scale=(0.1, 0.1, 0.1), show=False) for m, t in LOCK.items()}
    unit = 0.027
    spots = [("SM_Lock_Housing", None), ("SM_Lock_Plug", None), ("SM_Lock_Wrench", None)]
    for i, n in enumerate((50, 62, 44, 57, 66)):                                    # two set, the third at the line, the others at rest
        low = 2.9 + (318 - 406 + (88 - n if i < 3 else 0)) * unit
        top, roof, x = low + n * unit, 2.9 + 128 * unit, PINS[i]
        spots += [("SM_Lock_KeyPin", MV(x, 0, low) @ Matrix.Diagonal((1, 1, n * unit / 1.5, 1))), ("SM_Lock_DriverPin", MV(x, 0, top + 0.02)),
                  ("SM_Lock_Spring", MV(x, 0, top + 1.674) @ Matrix.Diagonal((1, 1, (roof - top - 1.674) / 1.6, 1)))]
        if i == 2:
            spots += [(m, MV(x, 0, low - 0.05) @ Matrix.Rotation(-math.atan2(low - 0.25, 15), 4, "Y")) for m in ("SM_Lock_Pick", "SM_Lock_PickTip")]
    shown = place(obs, spots)
    picture("lock_play", (-3.5, -37, 8.5), (6.4, 0, 1.9), 39)
    picture("lock_near", (4, -18, 6), (6.8, 0, 2.8), 39)
    clear(shown)
    shown = place(obs, [("SM_Lock_Case", None)])
    picture("lock_case", (-28, -26, 16), (5, 0, 1), 40)
    clear(shown)


def do_rig(q):
    strokes = dial_png("strokes", dial_strokes)
    danger = dial_png("danger", lambda r, a: ((r > 8.95) & (r < 10.4) & (a > (0.93 - 0.5) * 240) & (a <= 120)).astype(float))
    s = Cm("Rig", 1, 121)
    frame(s, strokes, danger)
    rig_parts(s)
    s.bake(int(2048 * q))
    obs = {m: s.export(m, [(t, None)], show=False) for m, t in RIG.items()}
    spots = [("SM_Rig_Frame", None), ("SM_Rig_WeldPlates", MV(*SEAM)), ("SM_Rig_Needle", MV(DIAL[0] + 0.8, *DIAL[1:]) @ RX(-math.radians((0.68 - 0.5) * 240))), ("SM_Rig_PumpHandle", MV(*PUMP))]
    for i, (y, z) in enumerate(SPOTS):
        at = (BOLTS[0], BOLTS[1] + y, BOLTS[2] + z)
        spots += [("SM_Rig_BoltSeat", MV(*at)), ("SM_Rig_Bolt", MV(at[0] + (0.6 if i < 1 else 3.0 if i == 1 else 5.4), at[1], at[2]) @ RX(0.5 * i))]
        if i == 1:
            spots.append(("SM_Rig_Spanner", MV(at[0] + 3.0 + 1.7, at[1], at[2]) @ RX(0.9)))
    for i in range(7):
        spots.append(("SM_Rig_GaugeMark", MV(*DIAL) @ RX(-math.radians((0.62 + 0.16 * (i + 0.5) / 7 - 0.5) * 240))))
    for i in range(16):
        y = -26 + 52 * i / 25
        spots.append(("SM_Rig_Bead", MV(SEAM[0], y, SEAM[2] + seam_z(y)) @ RX(math.atan((seam_z(y + 0.3) - seam_z(y - 0.3)) / 0.6))))
    y = -26 + 52 * 16 / 25
    spots.append(("SM_Rig_Torch", MV(SEAM[0] + 1.6, y, SEAM[2] + seam_z(y))))
    shown = place(obs, spots)
    picture("rig_all", (230, 60, 165), (0, 0, 88), 60)
    picture("rig_bolts", (68, -54, 121), BOLTS, 60)
    picture("rig_seam", (62, 7, 124), SEAM, 60)
    picture("rig_gauge", (98, 55, 122), GAUGE, 60)
    clear(shown)


if __name__ == "__main__":
    names, q_ = args()
    if not names or "lock" in names:
        do_lock(q_)
    if not names or "rig" in names:
        do_rig(q_)
