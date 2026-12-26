"""
G-173: what the scrap rocket of G-53 still lacked: rivets, seam straps, patches, conduits, pumps, valves, gauges, a ring main round the
engine and an instrument wall in the cabin. The parts of G-53 stay as they are; each of the twelve gets ONE more mesh that lies on it
(SM_RocketDetail_01..12, the same coordinates: z 0 = top of the pad, the door looks along -Y here and +Y in Unreal), all of them on ONE set
of textures (T_RocketDetail). SM_RocketDetail_Lamp is the lit glass of the lamps before the launch (ARocketPrelaunchFX).

  blender -b --factory-startup -P build_rocket_detail_g173.py -- [q=0.25] [old=<folder with the FBX of G-53>] [pics=front,back,...]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_roadside_g36_common as road  # noqa: E402
from rocket_kit_g53 import PI, TAU, UP, Euler, Matrix, Part, Vector, aged, axes, bmesh, bpy, kit, noise, style  # noqa: E402

ARG = dict(x.split("=", 1) for x in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if "=" in x)
WORK = os.path.join(kit.ROOT, "Saved", "RocketG173")
road.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Rocket", "Detail")
kit.TEX = os.path.join(road.OUT, "Textures")
road.WORK = kit.OUT = kit.PREVIEW = WORK
for d_ in (WORK, kit.TEX):
    os.makedirs(d_, exist_ok=True)

# ---- the outline, as in build_rocket_g53.py -----------------------------------------------------------------------------------
RB, ZB, ZD, ZM, ZT, ZN = 1.85, 0.95, 2.05, 3.42, 4.75, 8.9
DOOR = -PI / 2
LON = [DOOR + PI / 8 + k * PI / 4 for k in range(8)]
BAY = [DOOR + k * PI / 4 for k in range(8)]
TANK = [0.0, PI / 2, PI]
LEG = [PI / 4 + k * PI / 2 for k in range(4)]
CABLE = DOOR + 1.03                                                                # where the big conduit climbs


def rad(z):
    if z <= ZT:
        return RB + (0.08 * (ZD - z) / (ZD - ZB) if z < ZD else 0.0)
    return RB * math.sqrt(max(0.0004, 1 - ((z - ZT) / (ZN - ZT)) ** 1.35))


def lean(z):
    t = max(0.0, z - ZD)
    return Vector((0.045 * math.sin(t * 0.75), 0.03 * math.sin(t * 0.9 + 0.6) - 0.017, 0))


def P(a, z, o=0.0):
    r = rad(z) + o
    return Vector((r * math.cos(a), r * math.sin(a), z)) + lean(z)


def N(a, z=0.0):
    n = Vector((math.cos(a), math.sin(a), 0))
    if z > ZT:
        n.z = -(rad(z + 0.02) - rad(z - 0.02)) / 0.04
    return n.normalized()


def side(a):
    return Vector((-math.sin(a), math.cos(a), 0))


def column(an):
    return Vector((math.cos(an), math.sin(an), 0)) * (RB + 0.50)


def frame(x, y, z):
    return Matrix((x, y, z)).transposed()


def on(an, z, o=0.0):
    """Place and axes on the hull seen from outside: x to the right, y up, z out"""
    n = N(an, z)
    s = side(an)
    return P(an, z, o), frame(s, n.cross(s), n)


def inside(an, z, o=0.0):
    """The same on the wall of the room, seen from its middle"""
    return P(an, z, -o), frame(-side(an), UP, -N(an))


STEEL, RUST = "steel", "steel_rusty"
style("tk_dial", like="enamel_white", a="#CFC8B4", b="#A79F8A", under="#8A8070", wear=0.4, rough=0.5, rust=0.1, dust=0.3, grime=0.8)
style("tk_red", kind="plain", a="#A8301F", b="#7E2317", under="#5B4336", wear=0.5, rough=0.45, bump=0.1)
style("tk_glass", kind="plain", a="#6E5B3E", b="#54452E", under="#8D7A5A", wear=0.2, rough=0.25, bump=0.02)
style("tk_green", kind="plain", a="#4C7A46", b="#355a31", under="#8D7A5A", wear=0.3, rough=0.35, bump=0.02)


class Detail(Part):
    begin, _end, export, freeze = road.Parts.begin, road.Parts._end, road.Parts.export, road.Parts.freeze

    def __init__(self, name, seed):
        super().__init__("SM_" + name, seed)
        self.tags, self.boxes = {}, {}

    def bake(self, tex, samples=20):
        for m in self.mats:
            aged(m)
        road.Parts.bake(self, tex, samples)

    # -- small things, by the hundred
    def stud(self, loc, normal, r=0.011, mat=RUST):
        t = bmesh.new()
        lo, top = [t.verts.new((r * math.cos(k * TAU / 6), r * math.sin(k * TAU / 6), -0.002)) for k in range(6)], t.verts.new((0, 0, r * 0.62))
        for k in range(6):
            t.faces.new((lo[k], lo[(k + 1) % 6], top)).smooth = True
        self.add(t, mat, loc, Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix())

    def strap(self, pts, nrm, w, mat, every=0.13, rows=2, r=0.011, closed=False, th=0.006, stud=RUST, deep=0.006):
        """A riveted strip along points; nrm: its normal at each of them; deep: how far its sides reach down, so that it never floats"""
        dens, self.density = self.density, self.density * 0.65
        pts, n = [Vector(p) for p in pts], len(pts)
        t, rings = bmesh.new(), []
        for i, p in enumerate(pts):
            a, b = (pts[i - 1], pts[(i + 1) % n]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)])
            d, m = (b - a).normalized(), Vector(nrm[i])
            s = d.cross(m).normalized()
            wob = w * (1 + 0.05 * noise.noise((i * 1.7, w * 40, n)))
            rings.append([t.verts.new(p + s * x * wob / 2 + m * h) for x, h in ((-1, -deep), (-0.93, th), (0.93, th), (1, -deep))])
        for i in range(n if closed else n - 1):
            A, B = rings[i], rings[(i + 1) % n]
            for k in range(3):
                t.faces.new((A[k], A[k + 1], B[k + 1], B[k]))
        if not closed:
            t.faces.new(rings[0])
            t.faces.new(rings[-1][::-1])
        self.add(t, mat)
        self.density = dens
        if not every:
            return
        L = [0.0]
        for a, b in zip(pts, pts[1:] + (pts[:1] if closed else [])):
            L.append(L[-1] + (b - a).length)
        k = max(1, round(L[-1] / every))
        for j in range(k + (0 if closed else 1)):
            s = min(L[-1] - 1e-6, max(1e-6, L[-1] * (j / k if closed else (0.03 + 0.94 * j / k))))
            i = max(q for q in range(len(L) - 1) if L[q] <= s)
            f, a, b = (s - L[i]) / (L[i + 1] - L[i]), pts[i], pts[(i + 1) % n]
            m = Vector(nrm[i]).lerp(Vector(nrm[(i + 1) % n]), f).normalized()
            across = (b - a).normalized().cross(m)
            for q in ((0.0,) if rows == 1 else (-0.29, 0.29)):
                self.stud(a.lerp(b, f) + across * w * q + m * th, m, r, stud)

    def plate(self, an, z, w, h, mat, o=0.075, tilt=0.0, inch=0.075, r=0.010):
        """A patch cut by hand and bent to the hull"""
        sd, ca, sa = self.u(0, 99), math.cos(tilt), math.sin(tilt)

        def at(u, v, lift=0.0):
            x, y = (u - 0.5) * w * (1 + 0.05 * noise.noise((v * 3, sd, 1))), (v - 0.5) * h * (1 + 0.05 * noise.noise((u * 3, sd, 7)))
            x, y = x * ca - y * sa, x * sa + y * ca
            return P(an + x / rad(z), z + y, o + lift + 0.008 * noise.noise((x * 4 + sd, y * 4, 0)))
        dens, self.density = self.density, self.density * 0.75
        self.shell(lambda u, v: at(u, v), 4, 3, 0.005, mat, smooth=True)
        self.density = dens
        nx, ny = max(2, round(w / inch)), max(2, round(h / inch))
        for i in range(nx):
            for v in (0.07, 0.93):
                self.stud(at((i + 0.5) / nx, v, 0.004), N(an, z), r)
        for i in range(1, ny - 1):
            for u in (0.05, 0.95):
                self.stud(at(u, (i + 0.5) / ny, 0.004), N(an, z), r)

    def gauge(self, c, q, r=0.06, hand=0.6, case="brass"):
        """A dial that looks along z of the axes q"""
        with self.at(c, q):
            self.lathe([(r * 0.9, -0.03), (r * 1.06, -0.026), (r * 1.12, 0.004), (r * 1.06, 0.016), (r * 0.94, 0.016), (r * 0.92, 0.006)], (0, 0, 0), case, segs=18)
            self.lathe([(r * 0.93, 0.007), (0, 0.007)], (0, 0, 0), "tk_dial", segs=18)
            for k in range(7):
                t = math.radians(-30 + k * 40)
                self.box((r * 0.22, 0.006, 0.0016), (r * 0.72 * math.cos(t), r * 0.72 * math.sin(t), 0.0085), "tk_red" if k == 0 else "rubber", rot=(0, 0, t), bevel=0)
            self.box((r * 0.78, 0.007, 0.0016), (r * 0.28 * math.cos(hand), r * 0.28 * math.sin(hand), 0.0105), "tk_red", rot=(0, 0, hand), bevel=0)
            self.stud((0, 0, 0.010), (0, 0, 1), r * 0.16, "rubber")

    def flange(self, c, axis, r, mat=RUST, bolts=6):
        q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix()
        with self.at(c, q):
            self.cyl(r, 0.034, (0, 0, 0), mat, segs=14)
            for k in range(bolts):
                a = k * TAU / bolts
                self.stud((r * 0.76 * math.cos(a), r * 0.76 * math.sin(a), 0.017), (0, 0, 1), r * 0.16)

    def lamp(self, c, n):
        """A caged lamp, dark: before the launch its lit glass goes over it (LAMPS)"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix()
        with self.at(c, q):
            self.cyl(0.062, 0.028, (0, 0, 0.0), "tin_dead", segs=14)
            self.lathe([(0.047, 0.012), (0.045, 0.034), (0.031, 0.056), (0, 0.066)], (0, 0, 0), "tk_glass", segs=12)
            for k in range(2):
                x, y = (1, 0) if k else (0, 1)
                self.tube([(0.056 * x * s, 0.056 * y * s, h) for s, h in ((-1, 0.01), (-0.86, 0.056), (-0.3, 0.082), (0.3, 0.082), (0.86, 0.056), (1, 0.01))], 0.0045, RUST, segs=4)

    def rung(self, an, z, w=0.30, o=0.13, mat=RUST):
        d = w / 2 / rad(z)
        self.tube([P(an - d, z, 0.05), P(an - d, z, o), P(an + d, z, o), P(an + d, z, 0.05)], 0.013, mat, segs=6)

    def cable(self, pts, r, mat, clamps=0.0, segs=6):
        """A cable along points with a clamp every so often (0: none)"""
        pts = [Vector(p) for p in pts]
        self.tube(pts, r, mat, segs=segs, smooth_path=3 if len(pts) > 2 else 0)
        if clamps:
            for a, b in zip(pts, pts[1:]):
                for k in range(max(1, int((b - a).length / clamps))):
                    self.wrap(a.lerp(b, (k + 0.5) / max(1, int((b - a).length / clamps))), b - a, r + 0.002, 0.022, "tin_dead")

    def jbox(self, c, q, w, h, d, mat, cover="tin_dead"):
        with self.at(c, q):
            self.box((w, h, d), (0, 0, d / 2), mat, bevel=0.006)
            self.box((w * 0.9, h * 0.9, 0.010), (0, 0, d + 0.004), cover, bevel=0.0)
            for x in (-0.39, 0.39):
                for y in (-0.41, 0.41):
                    self.stud((w * x, h * y, d + 0.009), (0, 0, 1), 0.008)
            for x in (-0.25, 0.25):
                self.cyl(0.017, 0.03, (w * x, -h / 2 - 0.012, d / 2), "brass", rot=(PI / 2, 0, 0), segs=8)

    def louvre(self, c, q, w, h, n, mat):
        with self.at(c, q):
            for y in (-1, 1):
                self.box((w + 0.05, 0.028, 0.03), (0, y * (h / 2 + 0.006), 0.008), "tin_dead", bevel=0)
                self.box((0.028, h, 0.03), (y * (w / 2 + 0.012), 0, 0.008), "tin_dead", bevel=0)
            self.box((w, h, 0.004), (0, 0, 0.001), "soot", bevel=0)
            for k in range(n):
                self.box((w, h / n * 1.05, 0.005), (0, -h / 2 + (k + 0.5) * h / n, 0.012), mat, rot=(0.6, 0, 0), bevel=0)
            for x in (-1, 1):
                for y in (-1, 1):
                    self.stud((x * (w / 2 + 0.012), y * (h / 2 + 0.006), 0.022), (0, 0, 1), 0.009)

    def hatch(self, an, z, w, h, mat, o=0.082):
        self.plate(an, z, w, h, mat, o, inch=0.09)
        for v in (-0.28, 0.28):                                                    # hinges left, latches right
            c, q = on(an - w * 0.52 / rad(z), z + h * v, o + 0.006)
            with self.at(c, q):
                self.box((0.07, 0.045, 0.008), (0, 0, 0.004), RUST, bevel=0)
                self.cyl(0.010, 0.055, (-0.006, 0, 0.012), STEEL, rot=(PI / 2, 0, 0), segs=8)
            c, q = on(an + w * 0.48 / rad(z), z + h * v, o + 0.006)
            with self.at(c, q):
                self.box((0.030, 0.060, 0.012), (0, 0, 0.006), STEEL, bevel=0)
                self.tube([(0, -0.02, 0.012), (0.03, -0.01, 0.034), (0.035, 0.03, 0.03)], 0.005, STEEL, segs=5)
        c, q = on(an + w * 0.12 / rad(z), z - h * 0.05, o + 0.006)
        with self.at(c, q):
            self.tube([(-0.06, 0, 0), (-0.055, 0, 0.04), (0.055, 0, 0.04), (0.06, 0, 0)], 0.008, STEEL, segs=6)

    def pump(self, c, q, s=1.0, mat="iron_cast", motor="ship_red"):
        """Volute, shaft housing and motor along x"""
        with self.at(c, q):
            self.cyl(0.115 * s, 0.075 * s, (-0.11 * s, 0, 0), mat, rot=(0, PI / 2, 0), segs=18, bevel=0.006)
            self.cyl(0.085 * s, 0.100 * s, (-0.11 * s, 0, 0), mat, rot=(0, PI / 2, 0), segs=14)
            self.tube([(-0.11 * s, 0.10 * s, 0.03 * s), (-0.11 * s, 0.14 * s, 0.09 * s), (-0.11 * s, 0.12 * s, 0.16 * s)], 0.038 * s, mat, segs=8, smooth_path=2)
            self.cyl(0.045 * s, 0.08 * s, (-0.035 * s, 0, 0), RUST, rot=(0, PI / 2, 0), segs=12)
            self.cyl(0.082 * s, 0.20 * s, (0.10 * s, 0, 0), motor, rot=(0, PI / 2, 0), segs=16, bevel=0.006)
            for k in range(8):                                                     # cooling ribs
                a = k * TAU / 8
                self.box((0.17 * s, 0.010 * s, 0.022 * s), (0.10 * s, 0.088 * s * math.cos(a), 0.088 * s * math.sin(a)), motor, rot=(a - PI / 2, 0, 0), bevel=0)
            self.box((0.07 * s, 0.06 * s, 0.045 * s), (0.10 * s, 0.0, 0.10 * s), "tin_dead", bevel=0.004)
            for k in range(6):
                a = k * TAU / 6
                self.stud((-0.150 * s, 0.098 * s * math.cos(a), 0.098 * s * math.sin(a)), (-1, 0, 0), 0.011 * s)
            for x in (-0.10, 0.11):
                self.box((0.045 * s, 0.16 * s, 0.018 * s), (x * s, 0, -0.105 * s), RUST, bevel=0)

    def toggle(self, x, y, up, mat=STEEL):
        self.cyl(0.011, 0.010, (x, y, 0.004), "rubber", segs=8)
        self.tube([(x, y, 0.004), (x, y + (0.016 if up else -0.016), 0.036)], 0.0045, mat, segs=5)
        self.stud((x, y + (0.017 if up else -0.017), 0.034), (0, 0.4 if up else -0.4, 0.9), 0.0085, mat)


LAMPS = []  # (part, place, way it looks): also written down for Unreal


def lamp(a, part, c, n):
    a.lamp(c, n)
    LAMPS.append((part, Vector(c), Vector(n).normalized()))


# ---- the twelve ----------------------------------------------------------------------------------------------------------------
def d01(a):
    """Legs and fins: dampers, hoses, angle irons that hold the fins, lamps at their tips"""
    for k, an in enumerate(LEG):
        n, t = N(an), side(an)
        f = Vector((2.92 * math.cos(an), 2.92 * math.sin(an), 0))
        lo, hi = f + UP * 0.60 - n * 0.115, P(an, 1.06, 0.05)
        mid = lo.lerp(hi, 0.46)
        a.tube([lo, mid], 0.017, STEEL, segs=8)
        a.tube([mid, hi], 0.034, ("ship_navy", "sign_yellow")[k % 2], segs=10)
        a.wrap(mid.lerp(hi, 0.04), hi - lo, 0.034, 0.03, RUST)
        for p in (lo, hi):
            a.box((0.055, 0.075, 0.075), p, RUST, rot=(0, 0, an), bevel=0)
            a.bolt(p + t * 0.038, normal=t, r=0.018)
        top, foot = P(an, 1.99, 0.09), f + UP * 1.24 - n * 0.14
        for s in (-1, 1):
            m = ("hose_old", "copper_old")[s > 0]
            a.cable([top + t * s * 0.06 + UP * 0.05, top.lerp(foot, 0.3) + t * s * 0.068 + UP * 0.02, top.lerp(foot, 0.75) + t * s * 0.068 - UP * 0.01, foot + t * s * 0.075 - UP * 0.10, f + UP * 1.02 + t * s * 0.09],
                    0.013 if s < 0 else 0.010, m)
        for g in (0.22, 0.5, 0.78):
            a.box((0.030, 0.17, 0.10), top.lerp(foot, g) - UP * 0.035, "tin_dead", rot=(0, 0.38, an), bevel=0)
        for s in (-1, 1):                                                          # the angle irons at the root of the fin
            z0, z1 = 1.40, 3.12
            p0, p1 = n * (rad(z0) + 0.062) + UP * z0 + t * s * 0.020, n * (rad(z1) + 0.062) + UP * z1 + t * s * 0.020
            a.angle(p0, p1, 0.070, "rail", n, t * s, 0.007)
            for i in range(8):
                p = p0.lerp(p1, (i + 0.5) / 8)
                a.stud(p + n * 0.045 + t * s * 0.007, t * s, 0.013)
                a.stud(p + t * s * 0.045 + n * 0.007, n, 0.013)
        tip = n * 2.585 + UP * 2.30
        lamp(a, 1, tip, n * 0.9 + UP * 0.45)
        a.cable([tip - n * 0.03 - UP * 0.02, n * 2.40 + UP * 2.44 + t * 0.03, n * 2.12 + UP * 2.30 + t * 0.05, P(an, 2.16, 0.09) + t * 0.05], 0.007, "rubber")
        for i in range(5):
            b = i * TAU / 5
            a.bolt(f + UP * 0.205 + Vector((0.085 * math.cos(b), 0.085 * math.sin(b), 0)), r=0.015)


def d02(a):
    """The tail: hoop, seam straps, a hatch, drains"""
    ring = [DOOR + TAU * k / 40 for k in range(40)]
    a.strap([P(b, 1.115, 0.078) for b in ring], [N(b) for b in ring], 0.085, "tin_dead", 0.17, 2, closed=True, deep=0.04)
    for i in range(12):
        b = DOOR + (i + 0.5) * TAU / 12
        zs = (0.985, 1.32, 1.66, 1.985)
        a.strap([P(b, z, 0.080) for z in zs], [N(b)] * 4, 0.075, ("rail", "ship_white", "tin_roof")[i % 3], 0.13, deep=0.04)
    a.hatch(DOOR, 1.56, 0.38, 0.32, "sign_yellow", 0.075)
    for b, m in ((DOOR + 0.80, "tin_dead"), (DOOR - 0.80, "copper_old"), (DOOR + 2.32, "tin_dead"), (DOOR - 2.32, "tin_dead")):
        a.tube([P(b, 1.07, 0.02), P(b, 1.07, 0.15), P(b, 0.98, 0.19), P(b, 0.80, 0.19)], 0.032, m, segs=9, smooth_path=2)
        a.flange(P(b, 1.07, 0.085), N(b), 0.062)
        a.wrap(P(b, 0.81, 0.19), UP, 0.034, 0.03, RUST)
    a.cable([P(DOOR + 0.55 + k * 0.42, 0.985 + (0.02 if k % 2 else -0.01), 0.075) for k in range(13)], 0.011, "rubber", 0.5, segs=5)
    for b in (DOOR + 1.18, DOOR - 1.18):
        c, q = on(b, 1.055, 0.085)
        a.louvre(c, q, 0.26, 0.11, 3, "tin_roof")


def d03(a):
    """Sill and rails: bolts, a hanging chain, lamps on both rails"""
    y = -2.128
    for i in range(11):
        a.stud((-0.55 + i * 0.11, y, ZD - 0.018), (0, -1, 0), 0.013)
    for i in range(9):
        a.box((0.030, 0.004, 0.092), (-0.505 + i * 0.126, y + 0.001, ZD - 0.015), "rubber", rot=(0, 0.75, 0), bevel=0)
    for s in (-1, 1):
        x = s * 0.60
        lamp(a, 3, (x + s * 0.005, -2.085, ZD + 1.005), (0.0, -0.45, 0.89))
        a.cable([(x + s * 0.02, -2.06, ZD + 0.98), (x + s * 0.03, -2.075, ZD + 0.7), (x + s * 0.03, -2.075, ZD + 0.1), (x + s * 0.03, -1.99, ZD - 0.06)], 0.007, "rubber", 0.35, segs=5)
        for z in (ZD - 0.02, ZD + 0.485):
            a.flange((x, -2.095, z), UP, 0.034, bolts=4)
        # gussets under the step
        a.prism([(0, 0), (-0.17, 0), (0, -0.20)], 0.010, "tin_dead", loc=(s * 0.33, -2.115 + 0.17, ZD - 0.045), rot=axes((0, 1, 0), (0, 0, 1), (1, 0, 0)).to_4x4())
        a.weld([(s * 0.33, -2.10, ZD - 0.042), (s * 0.33, -1.97, ZD - 0.042)], 0.009)
        a.box((0.05, 0.10, 0.03), (s * 0.56, -2.0, ZD + 0.03), RUST, bevel=0)
    a.chain((-0.615, -2.115, ZD + 0.84), (-0.635, -2.125, ZD + 0.22), link=0.062, r=0.0065, seg=6)
    a.tube([(-0.635, -2.125, ZD + 0.22), (-0.635, -2.15, ZD + 0.18), (-0.635, -2.13, ZD + 0.15), (-0.635, -2.11, ZD + 0.17)], 0.006, STEEL, segs=5)
    a.tube([(0.60, -2.10, ZD + 0.86), (0.60, -2.135, ZD + 0.86), (0.60, -2.14, ZD + 0.82)], 0.006, STEEL, segs=5)
    for b in (DOOR - 0.62, DOOR + 0.66, DOOR + 1.9, DOOR - 1.9):                     # turnbuckles on the belts
        c = P(b, ZD - 0.07, 0.090)
        a.tube([c - side(b) * 0.09, c + side(b) * 0.09], 0.016, STEEL, segs=7)
        for s in (-1, 1):
            a.tube([c + side(b) * s * 0.09, c + side(b) * s * 0.14 - N(b) * 0.012], 0.007, RUST, segs=5)


def d04(a):
    """The hull: seam straps, hoop, the conduit with its box, rungs, hatch, louvres, patches"""
    zs = [ZD + 0.06 + k * (ZT - ZD - 0.10) / 6 for k in range(7)]
    for k, b in enumerate(LON):
        a.strap([P(b, z, 0.086) for z in zs], [N(b)] * 7, 0.085, ("tin_dead", "ship_white", "ship_red", "tin_roof")[k % 4], 0.135, deep=0.045)
    hoop = [DOOR + 0.42 + (TAU - 0.84) * k / 34 for k in range(35)]
    a.strap([P(b, ZM + 0.01, 0.080) for b in hoop], [N(b) for b in hoop], 0.065, "rail", 0.16, 1, r=0.012, deep=0.04)
    for k, (m, r) in enumerate((("rubber", 0.014), ("cloth_red", 0.011), ("hose_old", 0.014))):
        d = (k - 1) * 0.021
        a.cable([P(CABLE + d, z, 0.105) for z in (2.10, 2.7, 3.35, 4.0, 4.72)], r, m, segs=6)
    for z in (2.22, 2.62, 3.45, 3.85, 4.25, 4.62):
        c, q = on(CABLE, z, 0.10)
        with a.at(c, q):
            a.box((0.150, 0.030, 0.034), (0, 0, 0.004), "tin_dead", bevel=0)
            for s in (-1, 1):
                a.stud((s * 0.062, 0, 0.021), (0, 0, 1), 0.010)
    c, q = on(CABLE, 3.04, 0.085)
    a.jbox(c, q, 0.24, 0.30, 0.10, "ship_green")
    a.cable([P(CABLE - 0.06, 2.88, 0.13), P(CABLE - 0.12, 2.62, 0.12), P(CABLE - 0.30, 2.50, 0.09), P(CABLE - 0.44, 2.60, 0.06)], 0.010, "rubber")
    a.cable([P(CABLE - 0.02, 4.60, 0.12), P(CABLE - 0.20, 4.66, 0.10), P(CABLE - 0.45, 4.62, 0.10), P(DOOR + 0.40, 4.60, 0.09)], 0.009, "rubber", 0.3)
    for k in range(5):
        a.rung(DOOR - 1.03, 3.35 + 0.27 * k)
    a.hatch(DOOR - 0.95, 2.72, 0.36, 0.40, "tin_old")
    c, q = on(DOOR + 0.72, 2.40, 0.085)
    a.louvre(c, q, 0.30, 0.24, 5, "tin_roof")
    c, q = on(DOOR - 2.05, 4.08, 0.095)
    a.louvre(c, q, 0.42, 0.26, 5, "ship_white")
    for b, z, w, h, m, t in ((DOOR + 2.03, 4.30, 0.42, 0.30, "sign_yellow", 0.10), (DOOR + 2.80, 2.66, 0.34, 0.44, "ship_white", -0.07), (DOOR - 2.45, 2.70, 0.40, 0.30, "drum_blue", 0.05), (DOOR - 1.32, 2.52, 0.24, 0.32, "tin_dead", 0.12),
                             (DOOR + 0.63, 4.36, 0.30, 0.22, "ship_red", -0.10), (DOOR - 2.72, 4.36, 0.30, 0.24, "van_blue", 0.08), (DOOR + 2.35, 3.05, 0.26, 0.20, "tin_dead", 0.03)):
        a.plate(b, z, w, h, m, 0.082, t)
    for b, z in ((DOOR + 2.03, 4.12), (DOOR - 2.45, 2.88)):
        a.weld([P(b - 0.10, z, 0.09), P(b, z + 0.012, 0.092), P(b + 0.10, z, 0.09)], 0.011)
    for b in (LON[1], LON[3], LON[4], LON[6]):
        lamp(a, 4, P(b, 3.66, 0.105), N(b))


def d05(a):
    """The nose: straps over every joint, a round cover, the cable to the lamp on top"""
    for i in range(11):
        b = DOOR + (i + 0.8) * TAU / 11
        zs = [4.80 + 0.285 * k for k in range(5)]
        a.strap([P(b, z, 0.062) for z in zs], [N(b, z) for z in zs], 0.075, ("tin_dead", "ship_white", "rail")[i % 3], 0.14, deep=0.026)
    for i in range(8):
        b = DOOR + (i + 0.35) * TAU / 8
        zs = [6.02 + 0.26 * k for k in range(5)]
        a.strap([P(b, z, 0.072) for z in zs], [N(b, z) for z in zs], 0.070, ("tin_roof", "ship_navy", "ship_red")[i % 3], 0.14, deep=0.026)
    c, q = on(DOOR + 0.42, 5.36, 0.085)
    with a.at(c, q):                                                               # an inspection cover
        a.lathe([(0.20, -0.02), (0.20, 0.010), (0.17, 0.018), (0.06, 0.030), (0, 0.032)], (0, 0, 0), "ship_navy", segs=22)
        for k in range(10):
            t = k * TAU / 10
            a.bolt((0.184 * math.cos(t), 0.184 * math.sin(t), 0.014), r=0.013)
        a.tube([(-0.06, 0, 0.02), (-0.055, 0, 0.065), (0.055, 0, 0.065), (0.06, 0, 0.02)], 0.008, STEEL, segs=6)
    for b, z, w, h, m, t in ((DOOR + 1.35, 5.30, 0.40, 0.28, "ship_navy", -0.12), (DOOR - 1.9, 5.45, 0.36, 0.30, "primer_old", 0.10), (DOOR + 2.7, 5.40, 0.42, 0.26, "tin_dead", 0.06), (DOOR + 0.9, 6.55, 0.28, 0.26, "sign_yellow", 0.15)):
        a.plate(b, z, w, h, m, 0.090, t)
    zb = 7.10
    r0 = rad(zb) + 0.075
    up = [P(CABLE, z, 0.115) for z in (4.72, 5.3, 5.9, 6.5, 7.02)]
    d = Vector((math.cos(CABLE), math.sin(CABLE), 0))
    up += [lean(zb) + UP * zb + d * (r0 * f + 0.022) + UP * h for f, h in ((1.0, 0.12), (0.93, 0.35), (0.78, 0.73), (0.56, 1.03), (0.34, 1.22), (0.11, 1.33))]
    a.cable(up, 0.013, "rubber", 0.5)
    for k in range(3):
        b = DOOR + 0.95 + k * TAU / 3
        lamp(a, 5, P(b, 5.70, 0.095), N(b, 5.70))
    b = DOOR - 0.55                                                                # a pitot tube off some boat
    a.tube([P(b, 6.62, 0.06), P(b, 6.62, 0.06) + N(b, 6.62) * 0.09, P(b, 6.62, 0.06) + N(b, 6.62) * 0.11 + UP * 0.20], 0.014, "copper_old", segs=6, smooth_path=2)
    a.flange(P(b, 6.62, 0.085), N(b, 6.62), 0.045, bolts=4)


def d06(a):
    """Round the door and the portholes"""
    x0, x1, y, z0, z1 = -0.47, 0.47, -(RB + 0.075), ZD + 0.03, ZD + 1.98
    for x in (x0 - 0.072, x1 + 0.072):
        for i in range(11):
            a.stud((x, y - 0.007, z0 + 0.06 + i * 0.18), (0, -1, 0), 0.013)
    for i in range(7):
        a.stud((x0 - 0.03 + i * (x1 - x0 + 0.06) / 6, y - 0.007, z1 + 0.088), (0, -1, 0), 0.013)
    # a roof of tin over it
    a.sheet(lambda u, v: Vector(((u - 0.5) * 1.30, y - 0.02 - 0.24 * v, z1 + 0.135 - 0.075 * v * v + 0.010 * math.sin(u * 25))), [k / 14 for k in range(15)], (0, 0.5, 1), "tin_roof")
    a.box((1.30, 0.030, 0.045), (0, y - 0.005, z1 + 0.14), "wood_grey", bevel=0)
    for s in (-1, 1):
        a.beam((s * 0.55, y - 0.01, z1 - 0.06), (s * 0.55, y - 0.20, z1 + 0.075), 0.028, 0.008, RUST, up=(1, 0, 0), bevel=0)
    lamp(a, 6, P(DOOR, z1 + 0.245, 0.075), N(DOOR))
    a.cable([P(DOOR + 0.03, z1 + 0.25, 0.07), P(DOOR + 0.13, z1 + 0.33, 0.075), P(DOOR + 0.24, z1 + 0.42, 0.075)], 0.007, "rubber")
    for b in (DOOR - 0.40,):                                                       # a grip beside the door
        a.tube([P(b, 3.02, 0.05), P(b, 3.02, 0.13), P(b, 3.58, 0.13), P(b, 3.58, 0.05)], 0.015, "sign_yellow", segs=8, smooth_path=2)
        for z in (3.02, 3.58):
            a.flange(P(b, z, 0.060), N(b), 0.040, bolts=4)
    a.box((0.055, 0.05, 0.20), (x0 - 0.055, y - 0.03, z0 + 0.93), RUST, bevel=0.005)  # where the bolt goes in
    for i in (7, 2):
        z = ZM + 0.47 * (ZT - ZM) + 0.01
        c, q = on(BAY[i], z, 0.072)
        with a.at(c, q):
            hood = [math.radians(18 + 144 * k / 9) for k in range(10)]
            a.sheet(lambda u, v: Vector(((0.300 + 0.02 * v) * math.cos(math.radians(18 + 144 * u)), (0.300 + 0.02 * v) * math.sin(math.radians(18 + 144 * u)), -0.01 + 0.13 * v * (0.35 + 0.65 * math.sin(PI * u)))), [k / 9 for k in range(10)], (0, 1), "tin_dead")
            for t in hood[1::2]:
                a.stud((0.318 * math.cos(t), 0.318 * math.sin(t), 0.0), (math.cos(t), math.sin(t), 0.4), 0.011)
            for t in (-0.9, -2.24):                                                # clamps below
                p = Vector((0.285 * math.cos(t), 0.285 * math.sin(t), 0.0))
                a.box((0.075, 0.034, 0.030), p + Vector((0, 0, 0.022)), STEEL, rot=(0, 0, t), bevel=0)
                a.bolt(p * 1.04 + Vector((0, 0, 0.038)), r=0.013)


def d07(a):
    """Fuel lines: a pump, a filter and a gauge at every tank, a pipe that joins the tanks behind the rocket"""
    for i, an in enumerate(TANK):
        b = an + 0.36
        c, q = on(b, 1.06, 0.215)
        a.pump(c, q, 0.80, motor=("ship_red", "sign_yellow", "drum_blue")[i])
        a.cable([P(b - 0.045, 1.18, 0.27), P(an + 0.30, 1.27, 0.27), P(an + 0.235, 1.35, 0.23)], 0.022, "copper_old", segs=8)
        a.cable([P(b + 0.05, 1.12, 0.17), P(b + 0.14, 1.10, 0.10), P(b + 0.20, 1.04, 0.075)], 0.009, "rubber")
        f = P(an - 0.235, 2.86, 0.19)                                              # filter in the line, a glass bowl under it
        a.cyl(0.058, 0.10, f + UP * 0.02, "ship_white", segs=14)
        a.lathe([(0, -0.15), (0.034, -0.14), (0.046, -0.10), (0.048, -0.035)], f, "tk_glass", segs=12)
        a.wrap(f - UP * 0.034, UP, 0.054, 0.022, "brass")
        a.wrap(f + UP * 0.08, UP, 0.050, 0.030, RUST)
        for s, z in ((-1, 3.02), (1, 2.44), (1, 4.18)):
            a.flange(P(an + s * (0.265 if z > 2.7 else 0.235), z, 0.15), UP, 0.052, bolts=5)
        g = P(an + 0.265, 2.98, 0.15)
        a.tube([g, g + N(an + 0.265) * 0.07], 0.010, "brass", segs=6)
        c, q = on(an + 0.265, 2.98, 0.24)
        a.gauge(c, q, 0.062, 0.5 + 0.7 * i)
    for a0, a1 in ((0.32, PI / 2 - 0.32), (PI / 2 + 0.32, PI - 0.32)):
        run = [a0 + (a1 - a0) * k / 8 for k in range(9)]
        a.tube([P(a0 - 0.055, 2.44, 0.15), P(a0 - 0.02, 2.34, 0.15)] + [P(b, 2.30, 0.14) for b in run] + [P(a1 + 0.02, 2.34, 0.15), P(a1 + 0.055, 2.44, 0.15)], 0.019, "copper_old", segs=8)
        for b in run[1::2]:
            a.wrap(P(b, 2.30, 0.14), side(b), 0.021, 0.026, RUST)
            a.box((0.13, 0.022, 0.018), P(b, 2.30, 0.07), RUST, rot=(0, 0, b), bevel=0)
        m = run[4] + 0.045
        a.wheel_valve(P(m, 2.30, 0.24), N(m), 0.062, "sign_yellow")
        a.sphere(0.036, P(m, 2.30, 0.14), "brass", u=9, v=6)


def d08(a):
    """Insulation: taped joints; regulators and hoses on the oxygen bottles"""
    g = 0.36
    for i in range(10):
        b = DOOR + g + (TAU - 2 * g) * i / 9
        zs = (1.17, 1.32, 1.55, 1.78, 1.92)
        a.strap([P(b, z, o) for z, o in zip(zs, (0.062, 0.100, 0.112, 0.100, 0.062))], [N(b)] * 5, 0.105, "tape_grey" if i % 3 else "leather_strap", 0, th=0.003, deep=0.02)
    for s in (-1, 1):
        an = DOOR + s * 0.56
        ends = []
        for k in (-1, 1):
            b = an + k * 0.063
            c = P(b, 2.18, 0.17) + UP * 1.03 + N(b) * 0.085
            a.sphere(0.027, c, "brass", u=9, v=6)
            a.tube([c, c + N(b) * 0.035], 0.012, "brass", segs=6)
            ends.append(c - UP * 0.02)
            q = frame(side(b), UP, N(b))
            a.gauge(c + UP * 0.050 + side(b) * k * 0.012 + N(b) * 0.020, q, 0.036, 0.9 - 0.8 * k)
            a.tube([c, c + UP * 0.050 + side(b) * k * 0.012], 0.007, "brass", segs=5)
        a.cable([ends[0], P(an - 0.05, 3.08, 0.32), P(an, 2.98, 0.31), P(an + 0.05, 3.06, 0.32), ends[1]], 0.011, "hose_old")
        a.cable([P(an, 2.98, 0.31), P(an + s * 0.10, 2.80, 0.27), P(an + s * 0.19, 2.86, 0.16), P(an + s * 0.24, 3.10, 0.07)], 0.013, "hose_old")
        a.flange(P(an + s * 0.24, 3.12, 0.075), N(an + s * 0.24), 0.045, bolts=4)
        for z in (2.36, 2.86):                                                     # buckles on the belts
            c = P(an, z, 0.292)
            q = frame(side(an), UP, N(an))
            with a.at(c, q):
                for y in (-1, 1):
                    a.box((0.060, 0.007, 0.007), (0, y * 0.030, 0.003), "brass", bevel=0)
                    a.box((0.007, 0.060, 0.007), (y * 0.030, 0, 0.003), "brass", bevel=0)
                a.box((0.056, 0.006, 0.006), (0.0, 0, 0.007), "brass", bevel=0)


def d09(a):
    """Tanks: sight glasses, taps, rungs, caps with a lever"""
    for i, an in enumerate(TANK):
        c, r = column(an), 0.375 if i == 0 else 0.352
        out = lambda d, z, o=0.0: c + UP * z + N(an + d) * (r + o)
        d = (-0.75, 0.75, 0.75)[i]                                                 # towards the door
        a.tube([out(d, 1.80, 0.045), out(d, 2.70, 0.045)], 0.014, "tk_glass", segs=7)
        for z in (1.78, 2.72):
            a.sphere(0.026, out(d, z, 0.045), "brass", u=8, v=5)
            a.tube([out(d, z, -0.03), out(d, z, 0.045)], 0.013, "brass", segs=6)
        for s in (-1, 1):
            a.tube([out(d + s * 0.075, 1.78, 0.052), out(d + s * 0.075, 2.72, 0.052)], 0.005, RUST, segs=4)
        for k in range(6):
            a.box((0.004, 0.032, 0.007), out(d + 0.16, 1.90 + 0.15 * k, 0.004), "tk_red" if k == 0 else "rubber", rot=(0, 0, an + d + 0.16), bevel=0)
        t = out(-d * 0.55, 1.46, 0.0)                                              # the tap
        n = N(an - d * 0.55)
        a.tube([t - n * 0.03, t + n * 0.09, t + n * 0.115 - UP * 0.03, t + n * 0.115 - UP * 0.11], 0.017, "brass", segs=7, smooth_path=2)
        a.wheel_valve(t + n * 0.075 + UP * 0.075, UP, 0.045)
        a.flange(t + n * 0.004, n, 0.042, bolts=5)
        a.box((0.004, 0.16, 0.10), out(-d * 0.2, 2.18, 0.004), "sign_yellow", rot=(0, 0, an - d * 0.2), bevel=0)  # a plate: what is in it nobody knows
        a.box((0.005, 0.12, 0.022), out(-d * 0.2, 2.18, 0.006), "rubber", rot=(0.7, 0, an - d * 0.2), bevel=0)
        for y in (-0.069, 0.069):
            for z in (2.14, 2.22):
                a.stud(out(-d * 0.2, z, 0.006) + side(an - d * 0.2) * y, N(an - d * 0.2), 0.008)
        b = -d * 1.5
        for k in range(8):                                                         # rungs up to the cap
            z = 1.95 + 0.36 * k
            if abs(z - 2.98) > 0.06 and abs(z - 4.36) > 0.06:
                a.tube([out(b - 0.34, z, -0.02), out(b - 0.34, z, 0.075), out(b + 0.34, z, 0.075), out(b + 0.34, z, -0.02)], 0.012, RUST, segs=5)
        top = c + UP * (5.12 if i == 0 else 5.33)
        a.cyl(0.085, 0.05, top + UP * 0.02, "ship_red", segs=16, bevel=0.006)
        a.tube([top + UP * 0.04 - side(an) * 0.10, top + UP * 0.085 - side(an) * 0.06, top + UP * 0.085 + side(an) * 0.06, top + UP * 0.04 + side(an) * 0.10], 0.010, STEEL, segs=6)
        a.tube([top + N(an) * 0.10 - UP * 0.10, top + N(an) * 0.13 + UP * 0.06, top + N(an) * 0.22 + UP * 0.08, top + N(an) * 0.24], 0.014, "copper_old", segs=6, smooth_path=2)
        p = out(0.12, 2.98, 0.055)                                                 # the strip's turnbuckle
        a.tube([p - side(an + 0.12) * 0.08, p + side(an + 0.12) * 0.08], 0.018, STEEL, segs=7)
        a.gauge(out(d * 0.45, 2.52, 0.075), frame(side(an + d * 0.45), UP, N(an + d * 0.45)), 0.055, 1.9 - 0.9 * i)
        a.tube([out(d * 0.45, 2.52, -0.02), out(d * 0.45, 2.52, 0.05)], 0.012, "brass", segs=6)


def d10(a):
    """The engine: ring main with feeders, two turbo pumps, dampers, valves, exhausts"""
    R, Z = 0.70, 0.80
    at = lambda b, r, z: Vector((r * math.cos(b), r * math.sin(b), z))
    a.tube([at(k * TAU / 28, R, Z) for k in range(28)], 0.034, "copper_old", segs=8, closed=True)
    for k in range(14):
        b = (k + 0.5) * TAU / 14
        a.tube([at(b, R - 0.01, Z - 0.02), at(b, R - 0.03, Z - 0.13), at(b, 0.575, Z - 0.20), at(b, 0.515, Z - 0.17)], 0.013, ("tin_dead", "copper_old")[k % 2], segs=6, smooth_path=2)
        a.wrap(at(b, R - 0.022, Z - 0.075), UP, 0.015, 0.024, "brass")
    a.tube([at(k * TAU / 30, 0.835, 0.205) for k in range(30)], 0.017, RUST, segs=6, closed=True)  # guard ring round the mouth
    for k in range(10):
        b = k * TAU / 10
        a.beam(at(b, 0.755, 0.21), at(b, 0.835, 0.205), 0.035, 0.012, RUST, up=UP, bevel=0)
        a.stud(at(b, 0.79, 0.215), UP, 0.011)
    for b in (-2.36, -0.78, 0.80, 2.34):                                           # dampers that hold the bell: over the corners of the crib to the ring beams
        lo, hi = at(b, 0.60, 0.57), at(b, 1.71, 0.93)
        mid = lo.lerp(hi, 0.48)
        a.tube([lo, mid], 0.018, STEEL, segs=8)
        a.tube([mid, hi], 0.036, "sign_yellow", segs=10)
        a.wrap(mid.lerp(hi, 0.05), hi - lo, 0.036, 0.03, RUST)
        for p in (lo, hi):
            a.box((0.07, 0.07, 0.07), p, RUST, rot=(0, 0, b), bevel=0)
            a.bolt(p + side(b) * 0.036, normal=side(b), r=0.018)
        a.cable([mid.lerp(hi, 0.2) + UP * 0.03, mid.lerp(hi, 0.6) + UP * 0.09, hi + UP * 0.07 + side(b) * 0.08], 0.010, "hose_old")
    # Three pumps hang outside the crib of sleepers (it fills 0.88 .. 1.14 m up to z 0.90), where one sees them; their pipes go through its gaps.
    for k, (b, s, m, way) in enumerate(((-1.98, 1.35, "ship_red", ((-0.80, -1.19, 0.65), (-0.80, -0.92, 0.67), (-0.62, -0.66, 0.77), (-0.50, -0.49, 0.80))),
                                        (-1.16, 1.12, "drum_blue", ((0.80, -1.19, 0.65), (0.80, -0.92, 0.67), (0.62, -0.66, 0.77), (0.50, -0.49, 0.80))),
                                        (2.70, 1.20, "ship_green", ((-1.20, 0.50, 0.82), (-0.94, 0.42, 0.83), (-0.74, 0.34, 0.81), (-0.63, 0.30, 0.80))))):
        c = at(b, 1.50, 0.66)
        t = side(b) if b == -1.98 else -side(b)                                    # the volute towards the pipe
        t = t if t.dot(Vector(way[0]) - c) < 0 else -t
        q = frame(t, UP.cross(t), UP)
        a.pump(c, q, s, motor=m)
        v = c - t * 0.11 * s
        n = UP.cross(t) * (1 if UP.cross(t).dot(N(b)) > 0 else -1)                 # outwards
        a.cable([v - n * 0.06 * s, v - n * 0.13 * s] + [Vector(w) for w in way], 0.030, "copper_old", segs=8)
        a.flange(v - n * 0.115 * s, n, 0.058)
        up = v + UP.cross(t) * 0.12 * s + UP * 0.16 * s
        a.cable([up, up + UP * 0.10, up + UP * 0.22 + n * 0.02, up + UP * 0.40 + n * 0.04], 0.034, "tin_dead", segs=8)
        a.flange(up + UP * 0.025, UP, 0.068)
        a.wheel_valve(up + UP * 0.10 + n * 0.12, n, 0.070, "ship_red" if s < 1.3 else "sign_yellow")
        e = c + t * 0.21 * s
        a.cable([e, e + t * 0.08, e + t * 0.13 - UP * 0.10 + n * 0.03, e + t * 0.14 - UP * 0.36 + n * 0.10], 0.036, "steel_dark", segs=8)
        a.flange(e + t * 0.14 - UP * 0.33 + n * 0.092, UP, 0.058)
        a.cable([c + UP * 0.13 * s + t * 0.1, c + UP * 0.24 * s + t * 0.13, c + UP * 0.33 + t * 0.10 + n * 0.12], 0.011, "cloth_red")
        g = v + n * 0.105 * s + UP * 0.03
        a.tube([g - n * 0.03, g + n * 0.05], 0.011, "brass", segs=6)
        a.gauge(g + n * 0.075, frame(UP.cross(n), UP, n), 0.058, 0.3 + k)
        for w in (-0.13, 0.13):                                                    # hangers to the ring beam
            foot = c - UP * 0.105 * s + t * w * s
            f = 1.70 / max(abs(foot.x), abs(foot.y))
            a.tube([foot, Vector((foot.x * f, foot.y * f, 0.95))], 0.013, RUST, segs=5)
            a.stud(foot - UP * 0.012, -UP, 0.017)
        a.beam(c - UP * 0.113 * s - t * 0.17 * s, c - UP * 0.113 * s + t * 0.17 * s, 0.16 * s, 0.012, RUST, up=UP, bevel=0)
    for k in range(5):                                                             # leads to the plugs in the throat
        b = -2.1 + k * 0.42
        a.cable([at(b, 0.42, 0.79), at(b + 0.04, 0.50, 0.90), at(b + 0.15, 0.62, 0.93), at(-1.35, 0.78, 0.97)], 0.007, ("cloth_red", "rubber")[k % 2], segs=5)
        a.cyl(0.014, 0.05, at(b, 0.41, 0.785), "enamel_white", rot=(0, 0.7, b), segs=7)


def wall_board(a):
    """What the pilot sees behind the desk"""
    an = BAY[4]
    c, q = inside(an, 3.52, 0.17)
    with a.at(c, q):
        for x in (-0.36, 0.36):
            a.box((0.05, 0.95, 0.045), (x, 0, -0.045), "rail", bevel=0)
        for k in range(4):
            a.box((0.98 - 0.03 * (k % 2), 0.142, 0.022), (0.006 * (-1) ** k, -0.225 + 0.150 * k, 0), ("wood_dark", "wood_grey")[k % 2], bevel=0.004)
            for x in (-0.36, 0.36):
                a.stud((x, -0.225 + 0.150 * k + 0.03, 0.012), (0, 0, 1), 0.009)
        a.box((0.52, 0.30, 0.012), (-0.17, 0.10, 0.017), "tin_old", bevel=0.003)
        a.box((0.30, 0.44, 0.012), (0.29, 0.03, 0.017), "ship_navy", bevel=0.003)
        Q = Matrix.Identity(3)
        a.gauge((-0.30, 0.13, 0.055), Q, 0.088, 2.0)
        a.gauge((-0.09, 0.15, 0.055), Q, 0.068, 0.7, RUST)
        a.gauge((0.035, 0.18, 0.055), Q, 0.040, 1.3)
        a.gauge((0.29, 0.155, 0.055), Q, 0.078, 2.6)
        for k in range(6):
            a.toggle(-0.37 + 0.075 * k, -0.115, k in (0, 3, 4))
        for k in range(5):
            m = ("tk_red", "tk_glass", "tk_green", "tk_glass", "tk_red")[k]
            a.wrap((-0.36 + 0.088 * k, -0.015, 0.026), (0, 0, 1), 0.015, 0.014, "brass")
            a.sphere(0.0145, (-0.36 + 0.088 * k, -0.015, 0.030), m, u=8, v=5)
        for k in range(3):                                                         # three breakers under one bar
            a.box((0.045, 0.085, 0.045), (0.21 + 0.075 * k, -0.075, 0.045), "rubber", bevel=0.004)
            a.box((0.016, 0.036, 0.040), (0.21 + 0.075 * k, -0.060 - 0.02 * (k == 1), 0.075), ("sign_yellow", "tk_red", "sign_yellow")[k], bevel=0)
        with a.at((-0.17, -0.225, 0.022)):                                         # the knife switch
            a.box((0.22, 0.075, 0.018), (0, 0, 0), "wood_dark", bevel=0.003)
            for y in (-0.02, 0.02):
                a.box((0.13, 0.010, 0.006), (0.0, y, 0.040), "brass", rot=(0, -0.35, 0), bevel=0)
                for x in (-0.07, 0.07):
                    a.box((0.016, 0.014, 0.030), (x, y, 0.020), "brass", bevel=0)
            a.tube([(0.065, 0, 0.064), (0.12, 0, 0.085)], 0.011, "rubber", segs=7)
        for k, (x, m) in enumerate(((-0.30, "cloth_red"), (-0.09, "rubber"), (0.035, "cloth_blue"), (0.29, "rubber"), (0.14, "cloth_red"))):
            a.cable([(x, 0.27, 0.02), (x + 0.02, 0.36, 0.045), (x * 0.6, 0.52, 0.03), (x * 0.5, 1.02, -0.02)], 0.006, m, segs=5)


def d11(a):
    """The cabin: instrument wall, pipes with valves, fuses, lamps, small things. Outside only the lead to the dish"""
    a.density = 1.5
    wall_board(a)
    # right of it: water pipes with their wheels and an extinguisher
    an = BAY[5]
    for k, (d, m, r) in enumerate(((-0.17, "copper_old", 0.022), (-0.08, "tin_dead", 0.026), (0.03, "copper_old", 0.018))):
        b = an + d
        a.tube([P(b, 2.30, -0.06), P(b, 2.34, -0.13), P(b, 3.2, -0.13), P(b + 0.03 * k, 3.4, -0.13), P(b + 0.03 * k, 4.62, -0.13)], r, m, segs=8)
        a.flange(P(b, 2.90 + 0.12 * k, -0.13), UP, r * 2.1, bolts=5)
        for z in (2.55, 3.75, 4.40):
            a.box((0.10, 0.030, 0.014), P(b + (0.03 * k if z > 3.3 else 0), z, -0.085), RUST, rot=(0, 0, b), bevel=0)
    a.wheel_valve(P(an - 0.17, 3.28, -0.24), -N(an - 0.17), 0.085)
    a.wheel_valve(P(an + 0.03 + 0.06, 3.66, -0.22), -N(an + 0.06), 0.062, "sign_yellow")
    c, q = inside(an - 0.055, 3.52, 0.20)
    a.gauge(c, q, 0.06, 0.2)
    c, q = inside(an + 0.24, 3.02, 0.15)
    with a.at(c, q):
        a.lathe([(0, -0.24), (0.058, -0.235), (0.066, -0.20), (0.066, 0.12), (0.045, 0.17), (0.022, 0.185), (0.022, 0.21)], (0, 0, 0), "tk_red", rot=Matrix.Rotation(-PI / 2, 3, "X").to_4x4(), segs=14)
        a.box((0.05, 0.020, 0.09), (0, 0.225, 0.02), STEEL, bevel=0)
        a.cable([(0.01, 0.215, 0.02), (0.09, 0.20, 0.03), (0.10, 0.02, 0.04), (0.085, -0.10, 0.03)], 0.010, "rubber", segs=6)
        for y in (-0.10, 0.06):
            a.wrap((0, y, 0), (0, 1, 0), 0.067, 0.020, RUST)
    # left of it: the fuse box with its door open and a shelf
    an = BAY[3]
    c, q = inside(an - 0.12, 3.58, 0.10)
    with a.at(c, q):
        for x, y, w, h in ((-0.17, 0, 0.012, 0.44), (0.17, 0, 0.012, 0.44), (0, -0.22, 0.352, 0.012), (0, 0.22, 0.352, 0.012)):
            a.box((w, h, 0.10), (x, y, 0.05), "ship_green", bevel=0)
        a.box((0.34, 0.44, 0.010), (0, 0, 0.0), "tin_dead", bevel=0)
        a.box((0.012, 0.44, 0.33), (-0.19, 0, 0.23), "ship_green", rot=(0, -0.42, 0), bevel=0.003)
        for j in range(3):
            a.box((0.28, 0.018, 0.012), (0, 0.13 - 0.13 * j, 0.012), "ply", bevel=0)
            for k in range(5):
                a.cyl(0.018, 0.030, (-0.11 + 0.055 * k, 0.13 - 0.13 * j, 0.030), ("enamel_white", "enamel_white", "tk_red")[(k * 2 + j) % 3], segs=9)
        for k in range(5):
            a.cable([(-0.10 + 0.05 * k, -0.15, 0.03), (-0.08 + 0.05 * k, -0.24, 0.09), (0.02 + 0.03 * k, -0.42, 0.05), (0.03 + 0.03 * k, -0.62, -0.02)], 0.006, ("cloth_red", "rubber", "cloth_blue", "sign_yellow", "rubber")[k], segs=5)
    c, q = inside(an + 0.19, 3.22, 0.155)
    with a.at(c, q):
        a.box((0.44, 0.022, 0.16), (0, 0, 0.02), "wood_grey", bevel=0.003)
        for x in (-0.17, 0.17):
            a.prism([(0, 0), (0.12, 0), (0, -0.12)], 0.006, RUST, loc=(x, -0.012, -0.055), rot=axes((0, 0, 1), (0, 1, 0), (-1, 0, 0)).to_4x4())
        q2 = Matrix.Rotation(-PI / 2, 3, "X").to_4x4()                               # things stand along y here
        a.lathe([(0, 0.0), (0.037, 0.002), (0.040, 0.085), (0.037, 0.085), (0.034, 0.008), (0, 0.006)], (-0.15, 0.011, 0.03), "enamel_white", rot=q2, segs=12)
        a.tube([(-0.112, 0.075, 0.03), (-0.088, 0.068, 0.03), (-0.088, 0.035, 0.03), (-0.112, 0.028, 0.03)], 0.0045, "enamel_white", segs=5)
        a.lathe([(0, 0), (0.045, 0.0), (0.045, 0.17), (0.030, 0.20), (0.030, 0.235), (0, 0.24)], (-0.03, 0.011, 0.015), "ship_green", rot=q2, segs=12)
        a.lathe([(0, 0), (0.040, 0), (0.040, 0.10), (0.043, 0.103), (0, 0.103)], (0.075, 0.011, 0.045), "tin_old", rot=q2, segs=12)
        a.lathe([(0, 0), (0.036, 0), (0.036, 0.09), (0.039, 0.093), (0, 0.093)], (0.155, 0.011, 0.010), "sign_yellow", rot=q2, segs=12)
    # a loose tool and a coil of lead on hooks
    c, q = inside(BAY[6] - 0.10, 3.42, 0.10)
    with a.at(c, q):
        a.box((0.40, 0.07, 0.022), (0, 0.06, 0), "wood_grey", bevel=0.003)
        for x in (-0.13, 0.02, 0.14):
            a.tube([(x, 0.05, 0.01), (x, 0.045, 0.05), (x, 0.065, 0.06)], 0.005, STEEL, segs=5)
        a.box((0.030, 0.26, 0.008), (-0.13, -0.09, 0.03), STEEL, bevel=0)
        a.box((0.060, 0.050, 0.010), (-0.13, 0.045, 0.03), STEEL, rot=(0, 0, 0.3), bevel=0)
        for j in range(3):
            a.tube([(0.08 + (0.085 + 0.007 * j) * math.cos(k * TAU / 16), -0.055 + (0.105 - 0.005 * j) * math.sin(k * TAU / 16), 0.035 + 0.012 * j) for k in range(16)], 0.007, ("rubber", "cloth_blue", "rubber")[j], segs=5, closed=True)
    # leads all round under the roof, a lamp on a wire across the room
    for j, (m, r) in enumerate((("rubber", 0.011), ("cloth_red", 0.008), ("hose_old", 0.012))):
        pts = []
        for k in range(8):
            pts.append(P(LON[k], 4.58 - 0.035 * j, -0.165))
            if k < 7:
                m_ = (LON[k] + LON[k + 1]) / 2
                pts.append(P(m_, 4.50 - 0.05 * j - 0.02 * ((k + j) % 3), -0.12))
        a.tube(pts, r, m, segs=5, smooth_path=3)
    for b in LON:
        c, q = inside(b, 4.545, 0.150)
        with a.at(c, q):
            a.box((0.035, 0.15, 0.012), (0, 0, 0.034), "tin_dead", bevel=0)
    w0, w1 = P(LON[2], 4.66, -0.14), P(LON[6], 4.66, -0.14)
    mid = Vector((0, 0, 4.52))
    a.tube([w0, w0.lerp(mid, 0.5) - UP * 0.012, mid, w1.lerp(mid, 0.5) - UP * 0.012, w1], 0.005, RUST, segs=4)
    a.lathe([(0, 0.0), (0.030, -0.005), (0.034, -0.06), (0.15, -0.115), (0.155, -0.120), (0.145, -0.118), (0.03, -0.066)], mid, "ship_green", segs=18)
    a.sphere(0.034, mid - UP * 0.105, "tk_glass", u=10, v=7)
    for k in range(4):
        b = k * TAU / 4 + 0.4
        a.tube([mid + Vector((0.135 * math.cos(b), 0.135 * math.sin(b), -0.115)), mid + Vector((0.09 * math.cos(b), 0.09 * math.sin(b), -0.175)), mid - UP * 0.185], 0.004, RUST, segs=4)
    a.cable([mid - UP * 0.0, w0.lerp(mid, 0.6) + UP * 0.015, w0.lerp(mid, 0.2) + UP * 0.012, w0 + UP * 0.02], 0.006, "rubber", segs=5)
    # beside the television: two levers, a cup
    with a.at((0, 0.1, ZD + 0.03), (0, 0, 0.12)):
        with a.at((0.405, -0.08, 0.705)):
            a.box((0.085, 0.20, 0.075), (0, 0, 0), "tin_dead", bevel=0.006)
            for x, t, m in ((-0.018, 0.35, "tk_red"), (0.018, -0.25, "rubber")):
                a.tube([(x, 0, 0.02), (x, 0.14 * math.sin(t), 0.02 + 0.14 * math.cos(t))], 0.006, STEEL, segs=6)
                a.sphere(0.017, (x, 0.145 * math.sin(t), 0.02 + 0.145 * math.cos(t)), m, u=9, v=6)
        a.lathe([(0, 0.0), (0.034, 0.002), (0.037, 0.080), (0.034, 0.080), (0.031, 0.010), (0, 0.008)], (0.315, 0.185, 0.688), "tk_red", segs=12)
    a.density = 1.0
    an = DOOR + 0.62                                                               # the lead of the dish
    a.cable([P(an, 6.22, 0.05) + N(an) * 0.20, P(an + 0.05, 6.05, 0.12), P(an + 0.16, 5.70, 0.11), P(CABLE - 0.02, 5.32, 0.115)], 0.010, "rubber", 0.35)


def d12(a):
    """Side thrusters: a ring main of their own, a valve with its coil, a riveted mouth"""
    for i, an in enumerate(TANK):
        c = column(an)
        with a.at(c):
            at = lambda b, r, z: Vector((r * math.cos(b), r * math.sin(b), z))
            ring = [k * TAU / 20 for k in range(20)]
            a.strap([at(b, 0.312, 0.435) for b in ring], [Vector((math.cos(b), math.sin(b), 0.12)).normalized() for b in ring], 0.055, RUST, 0.11, 1, closed=True)
            a.tube([at(b, 0.305, 0.80) for b in ring], 0.019, "copper_old", segs=7, closed=True)
            for k in range(8):
                b = (k + 0.5) * TAU / 8
                a.tube([at(b, 0.302, 0.785), at(b, 0.292, 0.70), at(b, 0.232, 0.70)], 0.009, "copper_old", segs=5, smooth_path=2)
            for w in (-0.9, 0.9):                                                  # outwards, left and right
                b = an + w
                a.box((0.075, 0.065, 0.085), at(b, 0.315, 0.98), "iron_cast", rot=(0, 0, b), bevel=0.004)
                a.cyl(0.030, 0.085, at(b, 0.315, 1.06), "copper_old", segs=12, bevel=0.004)
                a.stud(at(b, 0.315, 1.103), UP, 0.014)
                a.tube([at(b, 0.315, 0.94), at(b, 0.305, 0.81)], 0.014, "tin_dead", segs=6)
                a.tube([at(b, 0.28, 0.985), at(b, 0.21, 1.02), at(b, 0.12, 1.01)], 0.015, "tin_dead", segs=6, smooth_path=2)
                a.cable([at(b, 0.335, 1.07), at(b + 0.25 * w, 0.40, 1.02), at(b + 0.75 * w, 0.42, 1.06), at(b + 1.15 * w, 0.40, 1.13)], 0.008, ("cloth_red", "rubber")[w > 0], segs=5)
            a.gauge(at(an, 0.36, 0.83), frame(side(an), UP, N(an)), 0.048, 0.8 * i + 0.4)
            a.tube([at(an, 0.30, 0.81), at(an, 0.35, 0.83)], 0.009, "brass", segs=5)
            for k in range(3):
                b = an + PI + (k - 1) * 0.5
                a.tube([at(b, 0.20, 1.12), at(b, 0.26, 1.02), at(b, 0.36, 0.98)], 0.012, RUST, segs=5)


BUILD = (d01, d02, d03, d04, d05, d06, d07, d08, d09, d10, d11, d12)


# ---- pictures: on the old parts, if their files are there ------------------------------------------------------------------------
VIEWS = dict(front=((2.6, -7.6, 2.0), (0, 0, 2.9), 50), right=((6.2, -4.6, 1.6), (0.3, -0.2, 2.4), 46), back=((-4.8, 6.2, 1.7), (0, 0, 2.6), 50), engine=((-2.3, -3.3, 1.05), (-0.2, -1.1, 0.72), 48), engine2=((-3.4, 1.9, 0.75), (0, 0, 0.75), 50),
             door=((-0.7, -4.6, 3.3), (0, -1.9, 3.3), 48), tank=((3.9, -2.0, 1.75), (2.2, 0.1, 2.0), 50), nose=((3.4, -5.4, 4.6), (0, 0, 6.0), 48), cabin=((-0.1, -1.35, 3.62), (0.05, 1.7, 3.35), 78), cabin2=((-0.2, 0.9, 3.65), (1.35, 1.2, 3.35), 78),
             hull=((-3.6, -2.6, 3.0), (-1.5, -1.0, 3.2), 55))


def old_parts(folder):
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".fbx"):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(folder, f))
        for o in set(bpy.data.objects) - before:
            if o.type != "MESH" or o.name.startswith("UCX"):
                bpy.data.objects.remove(o)
                continue
            m = bpy.data.materials.new(f)
            m.use_nodes = True
            nt, bc = m.node_tree, os.path.join(folder, "T_" + f[3:-4] + "_BC.png")
            sh = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
            sh.inputs["Roughness"].default_value = 0.75
            if os.path.exists(bc):
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(bc)
                nt.links.new(t.outputs["Color"], sh.inputs["Base Color"])
            o.data.materials.clear()
            o.data.materials.append(m)


def shoot(names):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 32, True
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND").inputs[0].default_value = (0.42, 0.44, 0.48, 1)
    for e, to, p in (((5, -7, 7), (0, 0, 2), 900), ((-6, -5, 4), (0, 0, 2), 500), ((-5, 6, 6), (0, 0, 2), 700), ((0, 0, 4.3), (0, 0, 0), 60)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size = p, 2.5 if p > 30 else 0.2
        l.location = e
        l.rotation_euler = (Vector(to) - Vector(e)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.05
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1120, 800, 100
    for n in names:
        e, to, fov = VIEWS[n]
        cam.location, cam.rotation_euler, cam.data.angle = e, (Vector(to) - Vector(e)).to_track_quat("-Z", "Y").to_euler(), math.radians(fov)
        sc.render.filepath = os.path.join(WORK, "rocket_%s.png" % n)
        bpy.ops.render.render(write_still=True)
        print("[G173] picture", sc.render.filepath)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    a = Detail("RocketDetail", 173)
    for i, fn in enumerate(BUILD):
        a.begin("d%02d" % (i + 1))
        a.rng = random.Random(1730 + i)
        a.density = 1.25 if i == 9 else 1.0
        fn(a)
    a.begin("lamp")
    a.lathe([(0.052, 0.012), (0.050, 0.036), (0.034, 0.060), (0, 0.070)], (0, 0, 0), "tk_glass", segs=14)
    a.bake(int(2048 * float(ARG.get("q", 1))))
    total = 0
    for i in range(12):
        ob = a.export("SM_RocketDetail_%02d" % (i + 1), [("d%02d" % (i + 1), None)], show=False)
        n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        total += n
        ob.hide_render = False
        print("[G173] detail %02d: %d triangles" % (i + 1, n))
    a.export("SM_RocketDetail_Lamp", [("lamp", None)], show=False).hide_render = True
    print("[G173] details: %d triangles in 12 meshes" % total)
    for part, p, n in LAMPS:                                                       # Unreal: cm, y turned over
        print("[LAMP] { %d, FVector(%.1ff, %.1ff, %.1ff), FVector(%.3ff, %.3ff, %.3ff) }," % (part, p.x * 100, -p.y * 100, p.z * 100, n.x, -n.y, n.z))
    if ARG.get("pics"):
        if ARG.get("old"):
            old_parts(ARG["old"])
        shoot(ARG["pics"].split(","))
