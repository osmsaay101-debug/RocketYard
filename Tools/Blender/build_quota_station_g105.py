"""
Where the daily quota is handed in, and the roof over the tool bench beside it (G-105). One texture set, T_Road_Quota:

  SM_QuotaStation            a stand of planks under a tin roof: a rack for wood, a bin for stone, a crate for corn, a tub of ice for fish,
                             each with its name above it, and a platform scale at the end
  SM_QuotaPile_<x>_<1..3>    what lies in the four places; the code shows the heap that fits how much has been handed in (x: Wood, Stone, Corn, Fish)
  SM_ToolBenchShelter        planks and a tin roof for SM_PickBench, which stands on it at (0, 0, SHELTER_DECK)

  blender.exe --background --factory-startup --python build_quota_station_g105.py -- [q=0.5]

Metres, Z up, the front looks at +X, +Y is the right hand of who stands before it; Unreal gets (x, -y, z). The heaps have the station's origin.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403
from build_roadside_g36_common import PI, WORK, Matrix, Paint, Parts, Vector, args, bmesh, bpy, lin, math, np, style, text_png  # noqa: E402

style("q_deck", like="wood_weathered", a="#957C5D", b="#655039", under="#C2A785", wear=0.65, dust=0.8)
style("q_wall", like="wood_weathered", a="#8C7455", b="#5E4A35", under="#BBA07C", wear=0.55, dust=0.4)
style("q_post", like="wood_dark", a="#735A41", b="#4A3828", under="#A58A68", wear=0.6, dust=0.5)
style("q_bin", like="wood_pale", a="#A9875A", b="#7C5F3D", under="#D0B081", wear=0.6, dust=0.35)
style("q_iron", like="steel_rusty", rust=0.7, dust=0.4)
style("q_teal", like="sheet_teal", rust=0.5, wear=0.6)
style("q_rust", like="paint_red", a="#A8562F", b="#8A4324", under="#8D8A84", wear=0.6, rust=0.6, dust=0.0)
style("q_red", like="paint_red", a="#8E2F25", b="#70241C", wear=0.6, rust=0.4, dust=0.0)
style("q_cream", like="paint_white", a="#D8CFB6", b="#BDB296", wear=0.45, rust=0.35, dust=0.0)
style("q_label", like="paint_white", a="#DDD5BE", b="#C4BAA0", wear=0.35, rust=0.25, dust=0.0)
style("q_hazard", like="paint_yellow", a="#D0A136", b="#AC842B", wear=0.6, rust=0.3, dust=0.3)
style("q_green", like="paint_green", a="#4A6350", b="#37503F", under="#83807A", wear=0.65, rust=0.4, dust=0.4)
style("q_plate", like="steel", a="#85898A", b="#666B6D", rust=0.35, dust=0.3)
style("q_dial", like="enamel_white", a="#E6E0CF", b="#D2CBB8", wear=0.08, rust=0.1, dust=0.0)
style("q_needle", like="plastic_orange", a="#B02A20", b="#8A1F18", under="#D9776A", wear=0.2)
style("q_zinc", like="tin", a="#939A9C", b="#767E80", rust=0.3, dust=0.1)
style("q_ice", kind="plain", a="#D3E6EC", b="#A8C6D2", under="#F2FAFC", wear=0.4, rough=0.22, bump=0.25, dust=0.0, streaks=0.0, grime=0.15)
style("q_bark", like="wood_dark", a="#6E5943", b="#3F3125", under="#937B5E", bump=1.6, dust=0.1)
style("q_cut", kind="wood", a="#CBAA79", b="#98784E", under="#DFC69C", wear=0.3, bump=0.5, dust=0.0)
style("q_stone", kind="plain", a="#857D70", b="#534D44", under="#B9B09E", wear=0.7, rough=0.92, bump=1.4, dust=0.3)
style("q_gravel", kind="plain", a="#7B7468", b="#544E44", under="#9A9384", wear=0.3, rough=0.96, bump=1.2, dust=0.1)
style("q_corn", kind="plain", a="#EDB62F", b="#D28E26", under="#F7DC86", wear=0.3, rough=0.42, bump=0.10, dust=0.0, streaks=0.0, grime=0.2)
style("q_husk", kind="plain", a="#93A54C", b="#6B8034", under="#CBCC8A", wear=0.45, rough=0.75, bump=0.35, dust=0.0, streaks=0.0)
style("q_dry", kind="plain", a="#A08A48", b="#6F5F2E", under="#C7B57A", wear=0.4, rough=0.9, bump=1.0, dust=0.0, streaks=0.0)
style("q_back", kind="plain", a="#4F6F80", b="#33505F", under="#8FA9B2", wear=0.25, rough=0.28, bump=0.12, dust=0.0, streaks=0.0, grime=0.2)
style("q_belly", kind="plain", a="#C9D2D0", b="#A3B0B1", under="#E9EDEA", wear=0.2, rough=0.25, bump=0.08, dust=0.0, streaks=0.0, grime=0.1)
style("q_paper", like="plastic_white", a="#DAD2BC", b="#C3B99F", wear=0.1)

DECK = 0.15                                                                        # top of the planks
EDGE = (-2.24, -1.30, -0.36, 0.58, 1.52, 2.24)                                     # sides of the four places and of the scale's
BAYS = [((a + b) / 2, b - a) for a, b in zip(EDGE, EDGE[1:])]
NAMES = ("ODUN", "TAŞ", "MISIR", "BALIK")
BACK, FRONT, TILT = -0.80, 0.80, 0.155
under = lambda x, lift=2.40: lift + math.tan(TILT) * x                              # lower side of the tin
SHELTER_DECK = 0.12
LAMP = (0.34, 0.11, 2.06)                                                           # between the stone and the corn, behind the names
Q = "SM_QuotaStation"
W = "SM_ToolBenchShelter"
RZ = lambda a: Matrix.Rotation(a, 4, "Z")
RX = lambda a: Matrix.Rotation(a, 4, "X")
RY = lambda a: Matrix.Rotation(a, 4, "Y")
MV = lambda x, y, z: Matrix.Translation((x, y, z))


def dial_png():
    """The face of the scale: a ring, long and short strokes"""
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    x, y = (x - n / 2 + 0.5) / (n / 2), (y - n / 2 + 0.5) / (n / 2)
    r, a = np.hypot(x, y), np.degrees(np.arctan2(x, y))                            # 0 = up, clockwise
    img = (np.abs(r - 0.93) < 0.012).astype(float)
    for k in range(-24, 25):
        long_ = k % 4 == 0
        d = np.abs((a - k * 5.6 + 180) % 360 - 180) * np.pi / 180 * r
        img = np.maximum(img, ((d < (0.016 if long_ else 0.008)) & (r < 0.88) & (r > (0.68 if long_ else 0.78))).astype(float))
    im = bpy.data.images.new("dial", n, n)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([img, img, img, np.ones((n, n))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(WORK, "txt_dial.png"), "PNG"
    im.save()
    return im.filepath_raw


# -- pieces that are used many times ----------------------------------------------------------------------------------------
def pieces(s):
    for tag, mat in (("sheet", "q_teal"), ("sheet_r", "q_rust")):                   # waves across x, runs along y
        s.begin(tag)
        s.density = 0.62
        s.tin(1.06, 2.34, (0, 0, 0), mat, rows=1, pitch=0.152, amp=0.018)
    for i in range(4):                                                             # board of the deck, along x
        s.begin("deck%d" % i)
        s.density = 1.0
        s.plank((1.64, 0.146, 0.036), (0, 0, -0.018), "q_deck", bevel=0.007, warp=s.u(-0.002, 0.002))
        for x in (-0.72, 0.02, 0.73):
            for y in (-0.045, 0.045):
                s.nail((x + s.u(-0.01, 0.01), y, 0.001), r=0.008, mat="q_iron")
    for i in range(3):                                                             # upright board of the back wall, seen from both sides
        s.begin("wall%d" % i)
        s.density = 0.8
        s.box((0.022, 0.168, 1.20 + 0.02 * i), (0, 0, 0.60 + 0.01 * i), "q_wall", bevel=0.004)
        for z in (0.16, 1.04):
            for y in (-0.05, 0.05):
                s.rivet((0.0115, y, z), (1, 0, 0), 0.007, "q_iron")
    s.begin("post")                                                                # 1 m of it is under the deck and in the ground
    s.density = 0.85
    s.box((0.10, 0.10, 2.90), (0, 0, 1.05), "q_post", bevel=0.010)
    s.box((0.116, 0.116, 0.07), (0, 0, 0.30), "q_iron", bevel=0.003)
    for f in (1, -1):
        s.rivet((f * 0.058, 0, 0.30), (f, 0, 0), 0.012, "q_iron")
        s.rivet((0, f * 0.058, 0.30), (0, f, 0), 0.012, "q_iron")
    s.begin("rafter")                                                              # along x
    s.density = 0.7
    s.box((2.20, 0.06, 0.10), (0, 0, -0.05), "q_post", bevel=0.006)
    s.begin("brace")                                                               # 0.55 long, along x
    s.box((0.56, 0.05, 0.06), (0, 0, 0), "q_post", bevel=0.006)
    for f in (1, -1):
        s.rivet((f * 0.24, 0, 0.031), (0, 0, 1), 0.011, "q_iron")
        s.rivet((f * 0.24, 0, -0.031), (0, 0, -1), 0.011, "q_iron")
    s.begin("side")                                                                # what parts two places from each other: three boards and two stakes
    s.density = 0.9
    for k in range(3):
        s.box((1.34, 0.022, 0.158), (0, 0, 0.09 + 0.175 * k), "q_wall", rot=(0, s.u(-0.006, 0.006), 0), bevel=0.004)
        for x in (-0.58, 0.60):
            for f in (1, -1):
                s.rivet((x, f * 0.0335 if x > 0 else f * 0.0115, 0.09 + 0.175 * k), (0, f, 0), 0.008, "q_iron")
    s.box((0.055, 0.066, 0.60), (0.60, 0, 0.30), "q_post", bevel=0.006)


def goods(s):
    s.density = 1.0
    for i, r in enumerate((0.100, 0.094, 0.104)):                                   # logs along x, cut at both ends
        s.begin("log%d" % i)
        s.density = 1.0
        L = 0.62 - 0.02 * i
        s.limb((-L, 0, 0), (L, 0.004, 0), r, r * 0.95, "q_bark", wob=0.006, n=3, segs=12)
        for f in (1, -1):
            s.cyl(r * (0.93 if f < 0 else 0.90), 0.010, (f * (L + 0.001), 0.002, 0), "q_cut", rot=(0, PI / 2, 0), segs=12)
    for i in range(5):                                                             # broken stones: flat faces cut off a ball, the edges a little round
        s.begin("stone%d" % i)
        s.density = 1.5
        cutstone(s, 0.158, (1.0, s.u(0.78, 0.95), s.u(0.66, 0.82)), "q_stone")
    s.begin("gravel")                                                              # what is seen between the stones
    s.density = 0.5
    s.shell(lambda u, v: ((u - 0.5) * 1.10, (v - 0.5) * 0.80, 0.02 * math.sin(9 * u) * math.cos(7 * v)), 5, 4, 0.004, "q_gravel")
    for i in range(2):                                                             # corn cobs along x, 0.25 long
        s.begin("cob%d" % i)
        s.density = 1.5
        prof = [(0.0, -0.125), (0.025, -0.120), (0.036, -0.06), (0.037, 0.0), (0.032, 0.065), (0.021, 0.115), (0.0, 0.140)]
        s.lathe(prof, (0, 0, 0), "q_corn", rot=(0, PI / 2, 0), segs=9)
        for k in range(2 + i):
            a = 2 * PI * k / (2 + i) + 0.5 * i
            c, n, open_ = math.cos(a), math.sin(a), 0.030 + 0.022 * ((k * 7 + i) % 3)

            def leaf(u, v, c=c, n=n, open_=open_):
                w = (u - 0.5) * 0.062 * math.sin(PI * min(1.0, 0.25 + 0.8 * v)) * (1.15 - v)
                r = 0.030 + 0.012 * v + open_ * v * v
                return -0.132 + 0.120 * v, r * c - w * n * 1.5, r * n + w * c * 1.5
            s.shell(leaf, 2, 3, 0.002, "q_husk")
        s.tube([(-0.120, 0, 0), (-0.175, 0.006, 0.004)], 0.009, "q_husk", segs=5)
    s.begin("cornbed")
    s.density = 0.5
    s.shell(lambda u, v: ((u - 0.5) * 0.98, (v - 0.5) * 0.74, 0.015 * math.sin(11 * u) * math.cos(9 * v)), 5, 4, 0.004, "q_dry")
    for i, L in enumerate((0.60, 0.52)):
        s.begin("fish%d" % i)
        s.density = 1.3
        fish(s, L)


def cutstone(s, r, scale, mat, cuts=7):
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=1, radius=r)
    for _ in range(cuts):
        d = Vector((s.u(-1, 1), s.u(-1, 1), s.u(-1, 1))).normalized()
        out = bmesh.ops.bisect_plane(t, geom=list(t.verts) + list(t.edges) + list(t.faces), plane_co=d * r * s.u(0.62, 0.80), plane_no=d, clear_outer=True)
        rim = [e for e in out["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if rim:
            bmesh.ops.contextual_create(t, geom=rim)
    bmesh.ops.dissolve_limit(t, angle_limit=0.35, verts=list(t.verts), edges=list(t.edges))
    bmesh.ops.bevel(t, geom=list(t.edges), offset=r * 0.045, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    bmesh.ops.triangulate(t, faces=[f for f in t.faces if len(f.verts) > 4])
    for v in t.verts:
        v.co = Vector([v.co[i] * scale[i] for i in range(3)])
    s.add(t, mat, (0, 0, 0))


def fish(s, L):
    """A whole fish lying on its side on z = 0, the head at +x, its back towards +y"""
    prof = [(0.0, 0.010, 0.010), (0.04, 0.045, 0.028), (0.12, 0.085, 0.045), (0.22, 0.120, 0.055), (0.34, 0.135, 0.058), (0.48, 0.125, 0.050), (0.63, 0.090, 0.036), (0.77, 0.050, 0.022), (0.88, 0.028, 0.012)]
    at = lambda u: (0.5 - u) * L
    ring = lambda u, h, w: [(at(u), h * L * math.cos(t), 0.058 * L + w * L * math.sin(t)) for t in [2 * PI * i / 10 for i in range(10)]]
    s.loft([ring(*p) for p in prof], "q_belly")
    s.shell(lambda u, v: (at(0.86 + 0.15 * v + 0.05 * v * abs(2 * u - 1)), (2 * u - 1) * (0.026 + 0.125 * v) * L, (0.058 + 0.02 * v * math.sin(3 * u)) * L), 6, 2, 0.003, "q_back")
    s.shell(lambda u, v: (at(0.22 + 0.34 * u + 0.05 * v), (0.118 + 0.010 * math.sin(PI * u) + v * 0.062 * math.sin(PI * min(1.0, 0.15 + u))) * L, 0.058 * L), 6, 1, 0.003, "q_back")
    s.shell(lambda u, v: (at(0.60 + 0.10 * u + 0.04 * v), (-0.090 + 0.02 * u - 0.05 * v * (1 - 0.6 * u)) * L, 0.058 * L), 2, 1, 0.003, "q_back")
    s.shell(lambda u, v: (at(0.24 + 0.12 * v), (-0.02 - 0.05 * v + (u - 0.5) * 0.07 * (0.3 + v)) * L, (0.114 + 0.014 * v) * L), 2, 2, 0.002, "q_back")
    s.sphere(0.017 * L, (at(0.075), 0.020 * L, 0.094 * L), "q_paper", (1, 1, 0.5), u=8, v=5)
    s.sphere(0.010 * L, (at(0.075), 0.020 * L, 0.101 * L), "black_rubber", (1, 1, 0.5), u=6, v=4)


# -- the stand itself -------------------------------------------------------------------------------------------------------
def tub(s, x0, x1, y, w, z0, z1, mat):
    """Zinc tub with round corners"""
    def ring(k, z, r=0.10):
        a, b, c = (x1 - x0) / 2 - k, w / 2 - k, []
        for i in range(16):
            t = 2 * PI * (i + 0.5) / 16
            e = lambda v, h: math.copysign(min(1.0, abs(v) * 1.28), v) * h
            c.append(((x0 + x1) / 2 + e(math.cos(t), a), y + e(math.sin(t), b), z))
        return c
    s.loft([ring(0.07, z0), ring(0.05, z0 + 0.02), ring(0.0, z1 - 0.03), ring(-0.018, z1 - 0.012), ring(-0.018, z1), ring(0.006, z1), ring(0.02, z1 - 0.05), ring(0.06, z0 + 0.03)], mat, smooth=False)
    for f in (1, -1):                                                              # handles
        s.tube([(x1 + 0.0, y + f * 0.09, z1 - 0.09), (x1 + 0.035, y + f * 0.075, z1 - 0.10), (x1 + 0.035, y, z1 - 0.105)], 0.007, "q_iron", segs=5, smooth_path=2)


def stand(s, txt, rows, dial):
    o = s.begin("rest")
    lo, hi = EDGE[0], EDGE[-1]
    mid, wide = (lo + hi) / 2, hi - lo
    s.density = 0.7
    for x in (-0.70, 0.0, 0.70):                                                   # sleepers under the deck, they reach into the sloping ground
        s.box((0.12, wide + 0.02, 0.40), (x, mid, DECK - 0.036 - 0.20), "q_post", bevel=0.010)
    s.box((0.03, wide + 0.10, 0.24), (FRONT + 0.03, mid, DECK - 0.150), "q_deck", bevel=0.006)
    s.box((0.052, wide + 0.12, 0.046), (FRONT + 0.028, mid, DECK - 0.010), "q_hazard", bevel=0.006)
    for y in (lo - 0.035, hi + 0.035):
        s.box((1.60, 0.03, 0.22), (0, y, DECK - 0.135), "q_deck", bevel=0.006)
    s.density = 0.8
    s.box((0.09, wide + 0.34, 0.12), (FRONT - 0.09, mid, under(FRONT - 0.09) - 0.165), "q_post", bevel=0.008)     # beams that carry the rafters
    s.box((0.09, wide + 0.34, 0.12), (BACK + 0.07, mid, under(BACK + 0.07) - 0.165), "q_post", bevel=0.008)
    for z in (DECK + 0.16, DECK + 1.04):                                           # rails of the back wall
        s.box((0.045, wide, 0.07), (BACK + 0.085, mid, z), "q_post", bevel=0.005)
    s.box((0.19, 1.88, 0.028), (BACK + 0.155, -0.36, DECK + 1.255), "q_bin", bevel=0.005)      # shelf on the wall
    for y in (-1.22, -0.36, 0.50):
        s.beam((BACK + 0.10, y, DECK + 1.06), (BACK + 0.23, y, DECK + 1.235), 0.03, 0.03, "q_iron", bevel=0.003)

    # sign over the roof
    s.density = 1.05
    zc = under(1.0) + 0.42
    with s.at((1.02, 0, zc), (0, 0.05, 0)):
        s.box((0.035, 3.20, 0.72), (0, 0, 0), "q_red", bevel=0.008)
        s.box((0.022, 3.02, 0.56), (0.020, 0, 0), "q_cream", bevel=0.005)
        for y in (-1.545, -0.52, 0.52, 1.545):
            for z in (-0.32, 0.32):
                s.rivet((0.0178, y, z), (1, 0, 0), 0.014, "q_iron")
        for y in (-1.2, 0, 1.2):
            s.beam((-0.03, y, -0.40), (-0.03, y, 0.30), 0.05, 0.04, "q_post", up=(1, 0, 0), bevel=0.004)
            s.beam((-0.04, y, 0.12), (-0.52, y, -0.42), 0.04, 0.03, "q_iron", up=(0, 1, 0), bevel=0.003)

    # names of the places, hung from the beam
    zb = under(FRONT - 0.09) - 0.225
    s.density = 1.7
    for (y, _), t in zip(BAYS, NAMES):
        x = FRONT - 0.06
        s.box((0.020, 0.70, 0.215), (x, y, zb - 0.185), "q_red", bevel=0.004)
        s.box((0.012, 0.655, 0.172), (x + 0.0085, y, zb - 0.185), "q_label", bevel=0.002)
        for f in (1, -1):
            s.tube([(x, y + f * 0.29, zb + 0.005), (x + 0.004, y + f * 0.29, zb - 0.035), (x, y + f * 0.29, zb - 0.080)], 0.006, "q_iron", segs=4)
            s.rivet((x + 0.0145, y + f * 0.30, zb - 0.185), (1, 0, 0), 0.008, "q_iron")
    s.density = 0.95

    # 1: wood, a rack of four stakes on two bearers
    y, w = BAYS[0]
    for x in (-0.42, 0.42):
        s.box((0.10, w - 0.06, 0.10), (x, y, DECK + 0.05), "q_post", bevel=0.008)
        for f in (1, -1):
            s.cyl(0.024, 0.90, (x, y + f * (w / 2 - 0.050), DECK + 0.45), "q_iron", segs=9)
            s.lathe([(0.024, 0.0), (0.036, 0.0), (0.036, 0.03), (0.0, 0.045)], (x, y + f * (w / 2 - 0.050), DECK + 0.895), "q_iron", segs=9)

    # 2: stone, a bin of thick boards with iron corners, its front is lower
    y, w = BAYS[1]
    w -= 0.06
    x0, x1, low, high = -0.62, 0.60, 0.46, 0.74
    for k in range(3):
        s.box((0.042, w, 0.144), (x1, y, DECK + 0.075 + 0.150 * k), "q_bin", rot=(0, 0, s.u(-0.004, 0.004)), bevel=0.007)
    for k in range(5):
        s.box((0.042, w, 0.144), (x0, y, DECK + 0.075 + 0.150 * k), "q_bin", bevel=0.007)
    for f in (1, -1):
        for k in range(5):
            z = 0.075 + 0.150 * k
            e = x1 - 0.03 if z < low else x1 - 0.03 - (z - low + 0.07) * 1.9
            s.box((e - x0, 0.036, 0.144), ((x0 + e) / 2, y + f * (w / 2 - 0.018), DECK + z), "q_bin", bevel=0.007)
        s.beam((x1 - 0.02, y + f * (w / 2 + 0.003), DECK + low + 0.01), (x0 + 0.16, y + f * (w / 2 + 0.003), DECK + high + 0.03), 0.012, 0.05, "q_iron", bevel=0.002)
        for x, h in ((x1 + 0.0, low), (x0, high)):
            s.box((0.055, 0.012, h), (x, y + f * (w / 2 + 0.004), DECK + h / 2), "q_iron", bevel=0.002)
        s.box((0.012, 0.075, low), (x1 + 0.024, y + f * (w / 2 - 0.036), DECK + low / 2), "q_iron", bevel=0.002)
        for z in (0.07, 0.22, 0.37):
            s.rivet((x1 + 0.030, y + f * (w / 2 - 0.036), DECK + z), (1, 0, 0), 0.012, "q_iron")
    s.box((x1 - x0, w - 0.05, 0.02), ((x0 + x1) / 2, y, DECK + 0.03), "q_bin", bevel=0)
    s.box((0.058, w + 0.01, 0.022), (x1, y, DECK + low + 0.008), "q_iron", bevel=0.004)

    # 3: corn, a slatted crate tipped towards the front
    y, w = BAYS[2]
    with s.at((0.02, y, DECK + 0.20), (0, 0.16, 0)):
        L, H, w2 = 1.14, 0.42, w - 0.10
        for f in (1, -1):
            for k in range(3):
                s.box((L, 0.018, 0.112), (0, f * (w2 / 2 - 0.009), 0.065 + 0.140 * k), "q_bin", rot=(0, s.u(-0.008, 0.008), 0), bevel=0.004)
                s.box((0.018, w2 - 0.03, 0.112), (f * (L / 2 - 0.009), 0, 0.065 + 0.140 * k), "q_bin", rot=(s.u(-0.008, 0.008), 0, 0), bevel=0.004)
                for e in (1, -1):
                    s.rivet((L / 2 + 0.001, f * (w2 / 2 - 0.035), 0.065 + 0.140 * k + e * 0.025), (1, 0, 0), 0.006, "q_iron")
            for x in (-1, 1):
                s.box((0.045, 0.045, H + 0.03), (x * (L / 2 - 0.042), f * (w2 / 2 - 0.042), (H + 0.03) / 2), "q_bin", bevel=0.005)
            s.tube([(L / 2 - 0.40, f * (w2 / 2 + 0.002), 0.345), (L / 2 - 0.42, f * (w2 / 2 + 0.016), 0.30), (L / 2 - 0.58, f * (w2 / 2 + 0.016), 0.29), (L / 2 - 0.62, f * (w2 / 2 + 0.002), 0.345)], 0.009, "rope", segs=5, smooth_path=2)
        s.box((L - 0.02, w2 - 0.02, 0.018), (0, 0, 0.012), "q_bin", bevel=0)
    for f in (1, -1):                                                              # wedge-shaped feet under it
        s.prism([(-0.56, 0.0), (0.54, 0.0), (0.54, 0.095), (-0.56, 0.275)], 0.05, "q_post", (0.02, y + f * 0.30, DECK), rot=(PI / 2, 0, 0), bevel=0.004)

    # 4: fish, a zinc tub of ice on a trestle
    y, w = BAYS[3]
    x0, x1, z0, z1 = -0.52, 0.58, DECK + 0.40, DECK + 0.68
    for x in (-0.40, 0.46):
        for f in (1, -1):
            s.beam((x, y + f * 0.36, DECK), (x, y + f * 0.30, z0 - 0.02), 0.065, 0.065, "q_post", up=(1, 0, 0), bevel=0.006)
        s.box((0.07, 0.80, 0.07), (x, y, z0 - 0.035), "q_post", bevel=0.006)
        s.box((0.03, 0.66, 0.06), (x, y, DECK + 0.13), "q_post", bevel=0.005)
    s.beam((-0.40, y, DECK + 0.13), (0.46, y, DECK + 0.13), 0.06, 0.03, "q_post", bevel=0.004)
    s.density = 1.0
    tub(s, x0, x1, y, w - 0.08, z0, z1, "q_zinc")
    s.tube([(x1 - 0.12, y, z0 + 0.03), (x1 - 0.12, y, z0 - 0.06), (x1 - 0.10, y, z0 - 0.09)], 0.016, "q_iron", segs=6)      # drain, and a bucket under it
    with s.at((x1 - 0.10, y + 0.0, DECK)):
        s.bucket(0.12, 0.22, "q_zinc")

    def mound(u, v):
        x, yy = (x0 + 0.045) + u * (x1 - x0 - 0.09), y + (v - 0.5) * (w - 0.17)
        e = min(1.0, 4 * min(u, 1 - u)) * min(1.0, 4 * min(v, 1 - v))
        return x, yy, z1 - 0.075 + 0.055 * e + 0.012 * math.sin(23 * u + 5 * v) * math.cos(19 * v - 3 * u)
    s.shell(mound, 11, 8, 0.004, "q_ice", smooth=False)
    for k in range(26):                                                            # bigger pieces of ice along the rim
        t = 2 * PI * (k + s.u(-0.3, 0.3)) / 26
        x, yy = (x0 + x1) / 2 + 0.44 * math.cos(t) * s.u(0.86, 1.04), y + 0.33 * math.sin(t) * s.u(0.86, 1.04)
        s.lump(s.u(0.022, 0.038), (x, yy, z1 - 0.035 + s.u(-0.012, 0.008)), "q_ice", (1.2, 0.9, 0.8), sub=0, rough=0.35, rot=(s.u(-1, 1), s.u(-1, 1), s.u(0, 6)))

    # 5: platform scale
    y, _ = BAYS[4]
    s.density = 1.2
    with s.at((0.10, y, DECK)):
        for sx in (1, -1):
            for sy in (1, -1):
                s.cyl(0.035, 0.03, (sx * 0.29, sy * 0.19, 0.035), "q_iron", rot=(PI / 2, 0, 0), segs=10)
        s.box((0.74, 0.50, 0.085), (0, 0, 0.095), "q_green", bevel=0.012)
        s.box((0.68, 0.44, 0.022), (0, 0, 0.150), "q_plate", bevel=0.004)
        for i in range(7):                                                         # raised strokes on the plate
            for j in range(4):
                s.box((0.055, 0.012, 0.004), (-0.28 + 0.093 * i, -0.165 + 0.11 * j, 0.1625), "q_plate", rot=(0, 0, 0.7 if (i + j) % 2 else -0.7), bevel=0)
        s.box((0.11, 0.15, 1.10), (-0.40, 0, 0.60), "q_green", bevel=0.014)
        s.box((0.15, 0.22, 0.12), (-0.40, 0, 0.11), "q_green", bevel=0.012)
        for z in (0.30, 0.95):
            s.box((0.116, 0.156, 0.03), (-0.40, 0, z), "q_iron", bevel=0.003)
        with s.at((-0.38, 0, 1.33), (0, -0.16, 0)):                                # head with the dial
            s.cyl(0.215, 0.12, (0, 0, 0), "q_green", rot=(0, PI / 2, 0), segs=28, bevel=0.012)
            s.lathe([(0.192, 0.060), (0.215, 0.060), (0.215, 0.078), (0.205, 0.084), (0.190, 0.078), (0.186, 0.064)], (0, 0, 0), "brass", rot=(0, PI / 2, 0), segs=28)
            s.cyl(0.190, 0.006, (0.062, 0, 0), "q_dial", rot=(0, PI / 2, 0), segs=28)
            s.beam((0.070, -0.045, -0.026), (0.070, 0.118, 0.068), 0.004, 0.012, "q_needle", up=(0, 0, 1), bevel=0.001)
            s.cyl(0.016, 0.012, (0.071, 0, 0), "brass", rot=(0, PI / 2, 0), segs=10, bevel=0.002)
        s.box((0.015, 0.44, 0.03), (-0.33, 0, 0.99), "q_iron", bevel=0.003)          # arm with a sliding weight
        s.lathe([(0.0, -0.035), (0.026, -0.030), (0.030, 0.0), (0.026, 0.030), (0.0, 0.035)], (-0.33, 0.13, 0.965), "brass", segs=10)

    # small things: weights and a rope on the shelf, a list on the post
    zs = DECK + 1.27
    for yy, r, m in ((-1.14, 0.050, "q_iron"), (-1.02, 0.042, "q_iron"), (-0.92, 0.034, "brass"), (-0.84, 0.027, "brass")):
        s.lathe([(0.0, 0.0), (r, 0.0), (r, r * 1.7), (r * 0.8, r * 1.9), (r * 0.30, r * 1.95), (r * 0.28, r * 2.2), (r * 0.42, r * 2.45), (r * 0.3, r * 2.7), (0.0, r * 2.75)], (BACK + 0.155, yy, zs), m, segs=12)
    for k in range(4):
        with s.at((BACK + 0.155, -0.50 + 0.003 * (k % 2), zs + 0.011 + 0.019 * k), (0, 0, k)):
            s.tube([((0.072 + 0.004 * (k % 2)) * math.cos(t), (0.072 + 0.004 * (k % 2)) * math.sin(t), 0) for t in [2 * PI * i / 14 for i in range(14)]], 0.010, "rope", segs=5, closed=True)
    with s.at((BACK + 0.155, 0.05, zs)):
        s.bucket(0.075, 0.13, "q_zinc")
    with s.at((BACK + 0.155, 0.32, zs)):
        s.box((0.13, 0.20, 0.035), (0, 0, 0.0175), "q_red", rot=(0, 0, 0.12), bevel=0.004)
        s.box((0.122, 0.192, 0.026), (0.004, 0, 0.0175), "q_paper", rot=(0, 0, 0.12), bevel=0)
    with s.at((FRONT - 0.09 + 0.062, -0.36, 1.46), (0, 0.03, 0)):
        s.box((0.010, 0.205, 0.29), (0, 0, 0), "q_bin", bevel=0.003)
        s.box((0.003, 0.175, 0.235), (0.0065, 0, -0.018), "q_paper", bevel=0)
        s.box((0.012, 0.075, 0.024), (0.010, 0, 0.118), "q_plate", bevel=0.003)

    x, y, z = LAMP                                                                 # lamp under the roof; the light itself is in the code (AQuotaDropoffActor)
    s.tube([(x, y, under(x) - 0.01), (x + 0.006, y, z + 0.30), (x, y, z + 0.17)], 0.008, "black_rubber", segs=5)
    s.lathe([(0.0, 0.200), (0.032, 0.195), (0.040, 0.12), (0.056, 0.095), (0.175, 0.0), (0.195, -0.030), (0.187, -0.030), (0.165, -0.004), (0.045, 0.075), (0.0, 0.075)], (x, y, z), "enamel_green", segs=20)
    s.sphere(0.036, (x, y, z - 0.005), "bulb", (1, 1, 1.25), u=12, v=8)

    # -- paint
    p = Paint("q_hazard", o)
    k = p.m("FRACT", p.m("DIVIDE", p.m("ADD", p.m("ADD", p.y, p.m("ADD", p.z, p.x)), 20.0), 0.22))
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", k, 0.5)), 0.245, 0.255), p.ramp(p.noise(21.0, 8.0), 0.36, 0.42)), lin("#23201C"), 0.65)
    n = Vector((math.cos(0.05), 0, -math.sin(0.05)))
    Paint("q_cream", o).decal(txt, Vector((1.02, 0, zc)) + n * 0.031, (0, 1, 0), (math.sin(0.05), 0, math.cos(0.05)), (2.90, 0.53), n, "#2A2119", 0.8, 0.35, 0.03)
    p = Paint("q_label", o)
    for (y, _), t in zip(BAYS, rows):
        p.decal(t, (FRONT - 0.045, y, zb - 0.185), (0, 1, 0), (0, 0, 1), (0.62, 0.155), (1, 0, 0), "#7A281E", 0.8, 0.0, 0.02)
    n = Vector((math.cos(0.16), 0, math.sin(0.16)))
    Paint("q_dial", o).decal(dial, Vector((0.10 - 0.38, BAYS[4][0], DECK + 1.33)) + n * 0.065, (0, 1, 0), (-math.sin(0.16), 0, math.cos(0.16)), (0.37, 0.37), n, "#26221D", 0.5, 0.0, 0.02)
    p = Paint("q_paper", o)                                                        # lines of writing on the list
    r = p.m("FRACT", p.m("DIVIDE", p.z, 0.021))
    p.put(p.mul(p.m("LESS_THAN", r, 0.28), p.m("GREATER_THAN", p.n("ShaderNodeSeparateXYZ", {0: p.nor}, 0), 0.8), p.m("GREATER_THAN", p.x, 0.5), p.ramp(p.noise(55.0, 3.0, (1, 1, 0.05)), 0.40, 0.46)), lin("#4A4138"), 0.9)

    solids(s)


def solids(s):
    lo, hi = EDGE[0], EDGE[-1]
    s.solid(Q, (0.02, 0, DECK - 0.17), (1.72, hi - lo + 0.10, 0.34))
    s.solid(Q, (BACK + 0.07, 0, DECK + 0.62), (0.10, hi - lo + 0.06, 1.24))
    s.solid(Q, (0.0, (EDGE[0] + EDGE[4]) / 2, DECK + 0.33), (1.36, EDGE[4] - EDGE[0], 0.66))
    s.solid(Q, (0.10, BAYS[4][0], DECK + 0.08), (0.76, 0.52, 0.17))
    s.solid(Q, (-0.30, BAYS[4][0], DECK + 0.80), (0.20, 0.42, 1.52))
    for y in (EDGE[0], -0.36, EDGE[5]):
        s.solid(Q, (FRONT - 0.09, y, 1.25), (0.11, 0.11, 2.4))
    s.solid(Q, (0.06, 0, under(0.06) + 0.02), (2.24, hi - lo + 0.5, 0.10), 0.0)
    s.solid(Q, (1.02, 0, under(1.0) + 0.42), (0.08, 3.2, 0.72))
    s.solid(W, (0, 0, SHELTER_DECK - 0.16), (1.66, 2.36, 0.32))
    s.solid(W, (-0.74, 0, SHELTER_DECK + 0.62), (0.10, 2.36, 1.24))
    for y in (-1.13, 1.13):
        s.solid(W, (0.70, y, 1.25), (0.11, 0.11, 2.4))


def roofed(s, y0, y1, count, lift, red=()):
    """Tin over rafters, front to back; the sheets overlap by a wave"""
    out, step = [], (y1 - y0 - 1.06) / (count - 1)
    T = MV(0.06, 0, under(0.06, lift)) @ RY(-TILT)
    for k in range(count):
        out.append(("sheet_r" if k in red else "sheet", T @ MV(0, y0 + 0.53 + step * k, 0.024 + 0.004 * (k % 2)) @ RZ(PI / 2) @ (RZ(PI) if k % 2 else Matrix())))
    n = max(3, round((y1 - y0) / 1.1))
    for k in range(n + 1):
        out.append(("rafter", T @ MV(0, y0 + 0.13 + (y1 - y0 - 0.26) * k / n, 0.0)))
    return out


def planked(y0, y1, z, seed):
    n = round((y1 - y0) / 0.151)
    w = (y1 - y0) / n
    return [("deck%d" % ((k * 7 + seed) % 4), MV(0.012 * math.sin(k * 5.1 + seed), y0 + w * (k + 0.5), z) @ (RZ(PI) if (k * 5 + seed) % 3 == 0 else Matrix())) for k in range(n)]


def boarded(y0, y1, x, z, seed):
    n = round((y1 - y0) / 0.174)
    w = (y1 - y0) / n
    return [("wall%d" % ((k * 5 + seed) % 3), MV(x, y0 + w * (k + 0.5), z) @ (RZ(PI) if (k * 3 + seed) % 4 == 0 else Matrix())) for k in range(n)]


def knees(x, y, z, sides):
    """Braces from a post up to the beam"""
    return [("brace", MV(x, y + f * 0.21, z - 0.20) @ RZ(PI / 2 * f) @ RY(-PI / 4)) for f in sides]


def heaps(rng):
    """Mesh name -> [(tag, matrix)]: every heap is complete in itself, only what can be seen is in it"""
    out = {}
    y, _ = BAYS[0]
    z0 = DECK + 0.10 + 0.098
    rows = []
    for r, n in enumerate((4, 3, 4)):
        for k in range(n):
            rows.append((r, ("log%d" % ((r + k * 2) % 3), MV(rng.uniform(-0.03, 0.03), y + (k - (n - 1) / 2) * 0.203, z0 + 0.170 * r) @ RX(rng.uniform(0, 6)) @ (RZ(PI) if rng.random() < 0.5 else Matrix()))))
    for k in range(3):
        out["SM_QuotaPile_Wood_%d" % (k + 1)] = [m for r, m in rows if r <= k]

    y, w = BAYS[1]
    for k, (z, dome) in enumerate(((0.12, 0.0), (0.28, 0.02), (0.42, 0.17))):
        its = [("gravel", MV(-0.01, y, DECK + z + 0.01))]
        for i in range(5):
            for j in range(4):
                u, v = (i + 0.5) / 5 - 0.5, (j + 0.5) / 4 - 0.5
                h = dome * max(0.0, 1 - 5.0 * (u * u + v * v)) + (0.05 if k == 2 else 0.0) * (0.5 - u)
                its.append(("stone%d" % rng.randrange(5), MV(-0.01 + u * 1.04 + rng.uniform(-0.02, 0.02), y + v * 0.74 + rng.uniform(-0.015, 0.015), DECK + z + 0.045 + h + rng.uniform(-0.01, 0.02))
                            @ RZ(rng.uniform(0, 6)) @ RX(rng.uniform(-0.5, 0.5)) @ Matrix.Scale(rng.uniform(0.82, 1.08), 4)))
        if k == 2:
            for i in range(7):
                a = 2 * PI * i / 6
                r = 0.0 if i == 6 else 0.17
                its.append(("stone%d" % (i % 5), MV(-0.06 + r * 1.3 * math.cos(a), y + r * math.sin(a), DECK + z + 0.235 + (0.09 if i == 6 else 0.0)) @ RZ(a * 2.3) @ RX(0.4 * math.sin(a)) @ Matrix.Scale(0.98, 4)))
        out["SM_QuotaPile_Stone_%d" % (k + 1)] = its

    y, w = BAYS[2]
    T = MV(0.02, y, DECK + 0.20) @ RY(0.16)
    for k, z in enumerate((0.07, 0.20, 0.34)):
        its = [("cornbed", T @ MV(0, 0, z))]
        for i in range(4):
            for j in range(6):
                u, v = (i + 0.5 + 0.25 * (j % 2 - 0.5)) / 4 - 0.5, (j + 0.5) / 6 - 0.5
                h = (0.06 if k == 2 else 0.01) * max(0.0, 1 - 4 * (u * u + v * v))
                its.append(("cob%d" % ((i + j) % 2), T @ MV(u * 0.94 + rng.uniform(-0.02, 0.02), v * 0.68 + rng.uniform(-0.01, 0.01), z + 0.036 + h) @ RZ(rng.uniform(-0.45, 0.45) + (PI if rng.random() < 0.5 else 0)) @ RY(rng.uniform(-0.12, 0.12)) @ RX(rng.uniform(0, 6))))
        if k == 2:
            for i in range(8):
                a = 2 * PI * i / 8
                its.append(("cob%d" % (i % 2), T @ MV(0.24 * math.cos(a), 0.17 * math.sin(a), z + 0.125 + 0.012 * (i % 2)) @ RZ(a * 1.7) @ RY(0.15) @ RX(i)))
        out["SM_QuotaPile_Corn_%d" % (k + 1)] = its

    y, w = BAYS[3]
    z = DECK + 0.68 - 0.026
    spots = [(0.02, 0.00, 0.0, 0.08), (0.05, -0.22, 0.0, -0.10), (-0.02, 0.22, 0.0, 0.14),
             (0.06, -0.11, 0.050, 0.22), (-0.04, 0.12, 0.052, -0.12), (0.00, 0.265, 0.040, 0.02),
             (0.02, 0.01, 0.100, PI - 0.18), (0.03, -0.20, 0.070, 0.0), (0.04, 0.16, 0.108, 0.20)]
    its = [("fish%d" % (i % 2), MV(0.03 + x, y + yy, z + h) @ RZ(a) @ RX(0.05 * math.sin(i * 3))) for i, (x, yy, h, a) in enumerate(spots)]
    for k, n in enumerate((3, 6, 9)):
        out["SM_QuotaPile_Fish_%d" % (k + 1)] = its[:n]
    return out


def paint_goods(s):
    p = Paint("q_cut")                                                             # year rings on the cut ends
    y = local(p, p.y)
    r = p.m("SQRT", p.m("ADD", p.mul(y, y), p.mul(p.z, p.z)))
    r = p.m("ADD", r, p.mul(p.m("SUBTRACT", p.noise(9.0, 4.0), 0.5), 0.012))
    k = p.m("FRACT", p.m("DIVIDE", r, 0.0125))
    p.put(p.mul(p.ramp(k, 0.55, 0.85), 0.55), lin("#7D5E3A"), 0.85)
    p.put(p.ramp(r, 0.012, 0.004, 0.7), lin("#6B4C2C"), 0.85)
    p = Paint("q_stone")                                                           # stains and pale veins
    p.put(p.ramp(p.noise(5.5, 6.0), 0.50, 0.66, 0.55), lin("#6B5A43"), 0.95)
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", p.noise(4.0, 5.0), 0.5)), 0.016, 0.006), 0.5), lin("#C8C0AF"), 0.85)
    p = Paint("q_belly")                                                           # the fish: dark back (+y), a line of spots, bars across it
    y = local(p, p.y)
    x = local(p, p.x)
    edge = p.m("ADD", y, p.mul(p.m("SUBTRACT", p.noise(30.0, 4.0), 0.5), 0.02))
    p.put(p.ramp(edge, 0.004, 0.022), lin("#3F6273"), 0.25)
    p.put(p.mul(p.ramp(edge, 0.016, 0.040), p.ramp(p.m("SINE", p.mul(x, 190.0)), 0.1, 0.6, 0.75)), lin("#1F3540"), 0.28)
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", y, -0.004)), 0.0035, 0.0015), p.ramp(p.m("SINE", p.mul(x, 420.0)), 0.0, 0.4, 0.8)), lin("#B98A3E"), 0.35)
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", x, p.m("ADD", 0.170, p.mul(p.mul(y, y), -9.0)))), 0.0045, 0.002), 0.9), lin("#22343C"), 0.4)      # gill


def local(p, v):
    """The tags stand 40 m apart in the bake: the place inside the tag, whichever it is"""
    return p.m("SUBTRACT", p.m("FLOORED_MODULO", p.m("ADD", v, 20.0), 40.0), 20.0)


def main():
    names, q = args()
    txt = text_png("quota2", [("GÜNLÜK KOTA", 0.50, 0.63), ("BURAYA BIRAK", 0.24, 0.19)], (1536, 280), 1.08)
    rows = [text_png("bay%d" % i, [(t, 0.74, 0.5)], (512, 128), 1.1) for i, t in enumerate(NAMES)]
    s = Parts("Road_Quota", 105)
    dial = dial_png()
    pieces(s)
    goods(s)
    paint_goods(s)
    kern(s)
    stand(s, txt, rows, dial)
    s.bake(int(2048 * q))

    station = [("rest", None)] + planked(EDGE[0] - 0.02, EDGE[-1] + 0.02, DECK, 1) + boarded(EDGE[0], EDGE[-1], BACK + 0.052, DECK + 0.005, 2)
    station += roofed(s, EDGE[0] - 0.28, EDGE[-1] + 0.28, 5, 2.40, red=(3,))
    for y in (EDGE[0], -0.36, EDGE[5]):
        station += [("post", MV(FRONT - 0.09, y, 0.0) @ MV(0, 0, under(FRONT - 0.09) - 2.725)), ("post", MV(BACK + 0.07, y, under(BACK + 0.07) - 2.725) @ RZ(PI / 2))]
        z = under(FRONT - 0.09) - 0.22
        station += knees(FRONT - 0.09, y, z, (1,) if y == EDGE[0] else (-1,) if y == EDGE[5] else (1, -1))
    station += [("side", MV(-0.02, y, DECK)) for y in EDGE[1:5]]
    s.export(Q, station, show=False)
    import random
    piles = heaps(random.Random(105))
    for n, its in piles.items():
        s.export(n, its, show=False)

    deck = SHELTER_DECK
    hut = [("hut", None)] + planked(-1.17, 1.17, deck, 3) + boarded(-1.10, 1.10, -0.745, deck, 1) + roofed(s, -1.42, 1.42, 3, 2.36, red=(0,))
    for y in (-1.13, 1.13):
        hut += [("post", MV(0.70, y, under(0.70, 2.36) - 2.725)), ("post", MV(-0.70, y, under(-0.70, 2.36) - 2.725) @ RZ(PI / 2))]
        hut += knees(0.70, y, under(0.70, 2.36) - 0.22, (1,) if y < 0 else (-1,))
    s.export(W, hut, show=False)
    if "nopics" not in names:
        pictures(q)


def kern(s):
    """Rows of kernels on the cobs, and the bearers of the shelter (they need a tag of their own)"""
    p = Paint("q_corn")
    x, y = local(p, p.x), local(p, p.y)
    a = p.m("DIVIDE", p.m("ARCTAN2", y, p.z), 2 * PI)
    u, v = p.m("MULTIPLY", a, 14.0), p.m("DIVIDE", x, 0.0105)
    du = p.absv(p.m("SUBTRACT", p.m("FRACT", p.m("ADD", u, 50.0)), 0.5))
    dv = p.absv(p.m("SUBTRACT", p.m("FRACT", p.m("ADD", v, 500.0)), 0.5))
    gap = p.m("MAXIMUM", p.ramp(du, 0.36, 0.50), p.ramp(dv, 0.34, 0.50))
    p.put(p.mul(gap, 0.75), lin("#8A5A18"), 0.7)
    p.relief(gap, 0.004)
    s.begin("hut")
    s.density = 0.7
    for x in (-0.66, 0.0, 0.66):
        s.box((0.12, 2.36, 0.40), (x, 0, SHELTER_DECK - 0.036 - 0.20), "q_post", bevel=0.010)
    s.box((0.03, 2.42, 0.22), (0.83, 0, SHELTER_DECK - 0.120), "q_deck", bevel=0.006)
    for y in (-1.20, 1.20):
        s.box((1.60, 0.03, 0.22), (0, y, SHELTER_DECK - 0.135), "q_deck", bevel=0.006)
    s.box((0.09, 2.66, 0.12), (0.70, 0, under(0.70, 2.36) - 0.165), "q_post", bevel=0.008)
    s.box((0.09, 2.66, 0.12), (-0.70, 0, under(-0.70, 2.36) - 0.165), "q_post", bevel=0.008)
    for z in (SHELTER_DECK + 0.16, SHELTER_DECK + 1.04):
        s.box((0.045, 2.26, 0.07), (-0.712, 0, z), "q_post", bevel=0.005)


def pictures(q):
    from build_roadside_g36_common import shoot
    obs = {o.name: o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SM_Quota") or o.name == W}

    def show(*names):
        for n, o in obs.items():
            o.hide_render = n not in names
    full = [Q] + ["SM_QuotaPile_%s_3" % x for x in ("Wood", "Stone", "Corn", "Fish")]
    show(*full)
    shoot("quota_front", ((-1.6, -2.4, 0), (1.6, 2.4, 3.2)), (1.0, -0.42, 0.22), size=(1500, 900), lens=40)
    shoot("quota_near", ((-0.9, -1.6, 0.2), (0.9, 1.6, 1.6)), (1.0, 0.25, 0.42), size=(1500, 900), lens=32)
    if q >= 1:
        shoot("quota_back", ((-1.6, -2.4, 0), (1.6, 2.4, 3.2)), (-1.0, 0.6, 0.35), size=(1300, 800), lens=40)
        show(Q, "SM_QuotaPile_Wood_1", "SM_QuotaPile_Stone_2", "SM_QuotaPile_Corn_1", "SM_QuotaPile_Fish_2")
        shoot("quota_half", ((-1.6, -2.4, 0), (1.6, 2.4, 2.4)), (1.0, 0.45, 0.42), size=(1300, 800), lens=40)
        show(W)
        shoot("shelter", ((-0.9, -1.4, 0), (1.1, 1.4, 2.6)), (1.0, -0.5, 0.3), size=(1100, 800), lens=40)


if __name__ == "__main__":
    main()
