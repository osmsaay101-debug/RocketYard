"""
G-216: what the twelve fitting games of the rocket's parts are worked with (ARocketFitSpot). Three texture sets, T_RocketFit_A / _B / _C, four games each:

  a   1 Spring, 2 Blister, 3 Wedge, 4 Stretch
  b   5 Lower, 6 Porthole, 7 Pipes, 8 Leak
  c   9 Roll, 10 Jacks, 11 Tune, 12 Puff

  blender.exe --background --factory-startup --python build_rocket_fit_g216.py -- [a] [b] [c] [q=0.25] [nopics]

Everything is written in cm: x out of the board to the player, y to HIS right, z up; the origin is the middle of the board. Unreal gets (x, -y, z).
A flat piece has its back at x 0, a round one its axis; FRONT says how far out of the board each one is put (the numbers of the code).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_rocket_tasks_g173 as g173  # noqa: E402  (its styles and its class)
from build_roadside_g36_common import Paint, lin  # noqa: E402
from build_rocket_tasks_g173 import MV, PI, RX, SIDEWAYS, UPRIGHT, Matrix, Vector, args, bmesh, bpy, clear, kit, noise, picture, place, road, style  # noqa: E402
from build_roadside_g36_common import Parts  # noqa: E402
from build_tactile_props_g120 import carve, solid_box, solid_rod  # noqa: E402

road.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Rocket", "Fit")
road.TEX = kit.TEX = os.path.join(road.OUT, "Textures")
road.WORK = kit.OUT = kit.PREVIEW = os.path.join(os.environ.get("TEMP", "/tmp"), "g216", "picsB")
for d in (road.OUT, road.TEX, road.WORK):
    os.makedirs(d, exist_ok=True)

_near = dict(edge=0.004, dust=0.0, streaks=0.0)
# the grounds: dark and quiet, so that what moves stands out
for n_, a_, b_, r_ in (("fb_navy", "#33434F", "#27343E", 0.42), ("fb_blue", "#3C586B", "#2E4555", 0.38), ("fb_red", "#6B3227", "#4F241C", 0.46), ("fb_green", "#46543F", "#35412F", 0.42), ("fb_white", "#857F6D", "#6A6353", 0.46)):
    style(n_, like="paint_white", a=a_, b=b_, under="#6F6961", wear=0.62, rough=0.66, rust=r_, bump=0.14, **_near)
style("fb_hull", like="steel_dark", a="#34383A", b="#272A2C", under="#5C6062", wear=0.4, rough=0.75, metal=0.3, rust=0.45, bump=0.2, **_near)
style("fb_rust", like="steel_rusty", a="#543A2D", b="#643E28", under="#7F7468", wear=0.5, rough=0.85, metal=0.25, rust=0.62, bump=0.5, **_near)
style("fb_wood", like="wood_weathered", a="#6E5840", b="#48382A", under="#94795A", wear=0.55, rough=0.88, bump=0.6, grime=0.8, **_near)
style("fb_tarp", kind="plain", a="#434B40", b="#323930", under="#5F675A", wear=0.35, rough=0.95, bump=0.6, grime=1.0, **_near)
style("fb_quilt", kind="plain", a="#857C68", b="#696250", under="#A39B84", wear=0.35, rough=0.95, bump=0.5, grime=0.6, **_near)
# what moves: clean, bright
style("fb_sheet", like="paint_white", a="#C3BCA6", b="#A79F88", under="#8A8177", wear=0.42, rough=0.5, rust=0.22, bump=0.12, **_near)
style("fb_blister", like="paint_white", a="#7FA9C4", b="#6791AD", under="#DDE4E6", wear=0.62, rough=0.4, rust=0.05, bump=0.10, **_near)
style("fb_wedge", like="wood_pale", a="#C89B5C", b="#9C7440", under="#E6C68F", wear=0.6, rough=0.8, bump=0.5, grime=0.5, **_near)
style("fb_key", like="paint_yellow", a="#E8C34A", b="#CDA636", under="#F6E7B0", wear=0.35, rough=0.45, rust=0.05, bump=0.06, **_near)
style("fb_mark", like="paint_white", a="#E9E3D0", b="#D3CCB6", under="#8F887C", wear=0.35, rough=0.6, rust=0.06, bump=0.05, **_near)
style("fb_nose", like="paint_red", a="#B23B2A", b="#8E2C20", under="#8A8177", wear=0.55, rough=0.5, rust=0.24, bump=0.12, **_near)
style("fb_edge", like="steel", a="#C9CDCB", b="#AEB3B2", under="#F2F4F2", wear=0.5, rough=0.35, metal=0.6, rust=0.06, bump=0.08, **_near)
style("fb_drum", like="paint_blue", a="#3E7199", b="#305A7C", under="#9AA0A0", wear=0.55, rough=0.45, rust=0.22, bump=0.14, **_near)
style("fb_glass", kind="plain", a="#6E9A86", b="#507A69", under="#A4C4B4", wear=0.35, rough=0.12, bump=0.03, grime=0.9, **_near)
style("fb_vial", kind="plain", a="#86B52E", b="#6E9A22", under="#B4D66C", wear=0.1, rough=0.15, bump=0.01, **_near)
style("fb_pale", kind="plain", a="#F0F0EE", b="#E4E4E1", under="#FFFFFF", wear=0.1, rough=0.35, bump=0.02, grime=0.1, **_near)      # is tinted by the code
style("fb_foam", kind="plain", a="#F4F5F2", b="#DFE4E4", under="#FFFFFF", wear=0.2, rough=0.6, bump=0.25, grime=0.25, **_near)
style("fb_soap", kind="plain", a="#CFE6EE", b="#B4D3E4", under="#FFFFFF", wear=0.35, rough=0.05, bump=0.0, grime=0.2, **_near)
style("fb_sponge", kind="plain", a="#E2B02E", b="#C08F1E", under="#F4D372", wear=0.4, rough=0.75, bump=1.0, grime=1.0, **_near)
style("fb_pore", kind="plain", a="#7E5A12", b="#5E420C", under="#A87E28", wear=0.3, rough=0.95, bump=0.3, **_near)
style("fb_screen", kind="plain", a="#10201B", b="#0C1814", under="#1B332B", wear=0.1, rough=0.14, bump=0.01, grime=0.3, **_near)
style("fb_bakelite", kind="plain", a="#4A2A1C", b="#331B11", under="#7E5138", wear=0.4, rough=0.28, bump=0.05, **_near)
style("fb_case", kind="wood", a="#5C3D26", b="#3E2716", under="#8A6544", wear=0.4, rough=0.45, bump=0.25, grime=0.7, **_near)
style("fb_pcb", kind="plain", a="#2F7A45", b="#246237", under="#63A878", wear=0.25, rough=0.4, bump=0.05, grime=0.4, **_near)
style("fb_copper", like="steel", a="#C87A4E", b="#9C5834", under="#F2BE97", wear=0.6, rough=0.34, metal=0.8, rust=0.0, bump=0.10, grime=0.6, **_near)
style("fb_bell", like="steel", a="#A9603C", b="#7C4329", under="#E2A27B", wear=0.6, rough=0.4, metal=0.8, rust=0.0, bump=0.35, grime=0.8, **_near)
style("fb_cast", like="iron_cast", a="#6B7274", b="#545A5C", under="#A5ABAC", wear=0.6, rough=0.5, metal=0.5, rust=0.12, bump=0.4, **_near)
style("fb_rope", kind="plain", a="#BFA36C", b="#94794A", under="#DCC79A", wear=0.4, rough=0.95, bump=0.6, **_near)

# how far out of the board a piece is put (cm). From the code: rod, spring, blister, sill, sheet, curl, nose, glass (seated), pipes, tape, tank, engine, jacks, nozzle, cans, ring, tick
FRONT = {"LegRod": 2.5, "LegSpring": 2.5, "LegPin": -1.5, "Blister": 0.6, "Gate": 0.6, "SillBeam": 4.0, "SillPost": 4.0, "WedgeL": 4.0, "LevelBubble": 8.35, "HullSheet": 2.5, "HullCurl": 4.5, "HullHook": 2.5,
         "PortGlass": 1.0, "TapeWrap": 2.5, "Sponge": 3.5, "Foam_A": 3.2, "Foam_B": 3.2, "Foam_C": 3.2, "LeakBubble": 3.4, "TapeRoll": 3.7, "RollTank": 4.0, "RollLatch": 4.0, "Jack": 8.0, "JackScrew": 8.0, "JackHead": 8.0,
         "TvKnob": 2.3, "TvTick": 0.6, "TvLamp": 2.8, "PuffNozzle": 5.0, "PuffCan": 5.0, "PuffRing": 5.0}
for n_ in ("Straight", "Elbow", "Tee"):
    FRONT["Pipe" + n_] = FRONT["PipeFuel_" + n_] = 1.0
ON_Z = Matrix(((0, 0, -1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))           # arc() round an upright axis: 0..180 degrees is the side of the board, 180..360 the player's
FLAT = lambda k: Matrix.Diagonal((k, 1, 1, 1))
rad = math.radians
circle = lambda r, n, x=0.0, y=0.0, z=0.0: [(x, y + r * math.cos(2 * PI * k / n), z + r * math.sin(2 * PI * k / n)) for k in range(n)]


class Fit(g173.Tasks):
    def __init__(self, name, seed):
        Parts.__init__(self, "RocketFit_" + name, seed)
        self.unit = 0.01

    def begin(self, tag, density=1.0, out=0.0):
        """out: the whole piece is built that much further out"""
        super().begin(tag, density)
        self.frame = self.frame @ Matrix.Translation((out, 0, 0))

    def arc(self, rows, a0, a1, mat, y=0.0, z=0.0, n=12):
        """A closed section [(radius, x)] led round the x axis from a0 to a1 (degrees, against the clock from the right as the player sees it)"""
        t, R = bmesh.new(), []
        for i in range(n + 1):
            a = rad(a0 + (a1 - a0) * i / n)
            R.append([t.verts.new((x, y + r * math.cos(a), z + r * math.sin(a))) for r, x in rows])
        m = len(rows)
        for A, B in zip(R, R[1:]):
            for k in range(m):
                t.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k])).smooth = True
        t.faces.new(R[0])
        t.faces.new(R[-1])
        self.add(t, mat)

    def field(self, fn, nu, nv, mat, wrap=False):
        """A skin without a back, its front looks at the player. fn(u, v) -> (x, y, z)"""
        t = bmesh.new()
        g = [[t.verts.new(fn(i / nu, j / nv)) for i in range(nu if wrap else nu + 1)] for j in range(nv + 1)]
        for A, B in zip(g, g[1:]):
            for i in range(nu):
                t.faces.new((A[i], A[(i + 1) % len(A)], B[(i + 1) % len(A)], B[i])).smooth = True
        n = len(t.faces)
        self.add(t, mat)
        self.bm.faces.ensure_lookup_table()
        new = self.bm.faces[-n:]
        for f in new:
            f.normal_update()
        if sum(f.normal.x * f.calc_area() for f in new) < 0:
            for f in new:
                f.normal_flip()

    def back(self, y0, y1, z0, z1, x, mat, density=0.5, amp=0.0, pitch=4.0):
        """The quiet ground of a board: a flat or a corrugated sheet"""
        old, self.density = self.density, density
        sd = self.u(0, 99)

        def fn(u, v):
            y, z = y0 + (y1 - y0) * u, z0 + (z1 - z0) * v
            return x + amp * math.sin(2 * PI * y / pitch) + 0.35 * noise.noise((y * 0.06 + sd, z * 0.08, 2.0)), y, z
        self.field(fn, int((y1 - y0) / pitch * 6) if amp else 10, 3 if amp else 6, mat)
        self.density = old

    def seam(self, pts, r=0.34, mat="tr_bead"):
        """A home-made weld"""
        P, out = [Vector(p) for p in pts], []
        for a, b in zip(P, P[1:]):
            k = max(1, int((b - a).length / 0.75))
            out += [a.lerp(b, i / k) for i in range(k)]
        out.append(P[-1])
        t, rings, sd, up = bmesh.new(), [], self.u(0, 99), None
        for i, p in enumerate(out):
            d = (out[min(i + 1, len(out) - 1)] - out[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            q = d.cross(up)
            rr = r * (0.8 + 0.6 * abs(noise.noise((sd, i * 0.9, 0)))) * (1.2 if i % 2 else 0.85)
            rings.append([t.verts.new(p + (up * math.cos(k * PI / 2.5) + q * math.sin(k * PI / 2.5)) * rr) for k in range(5)])
        for A, B in zip(rings, rings[1:]):
            for k in range(5):
                t.faces.new((A[k], A[(k + 1) % 5], B[(k + 1) % 5], B[k])).smooth = True
        self.add(t, mat)

    def row(self, p0, p1, n, r, mat, segs=8, skip=None):
        for k in range(n):
            p = Vector(p0).lerp(Vector(p1), k / (n - 1) if n > 1 else 0.5)
            if not (skip and skip(p)):
                self.rivet(p, (1, 0, 0), r, mat, segs=segs)

    def twist(self, p0, p1, r, mat, turns, segs=12, step=8, strands=3):
        """Laid rope: one skin with the grooves of its strands running round"""
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        n, rings, t = max(1, int(turns * step)), [], bmesh.new()
        for i in range(n + 1):
            c = p0.lerp(p1, i / n)
            w = 2 * PI * turns * i / n
            rings.append([t.verts.new(c + (a * math.cos(q) + b * math.sin(q)) * r * (0.80 + 0.22 * abs(math.cos((q - w) * strands / 2)))) for q in (2 * PI * k / segs for k in range(segs))])
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
        self.add(t, mat)

    def oval(self, rows, x, k, mat, segs=36):
        """Turned round an upright axis and pressed flat towards the board: rows of (radius, z)"""
        with self.at((x, 0, 0), FLAT(k)):
            self.lathe(rows, (0, 0, 0), mat, segs=segs)

    def skin(self, rings, mat, caps=False):
        """Rings of points, closed round, all the same count"""
        t = bmesh.new()
        R = [[t.verts.new(p) for p in r] for r in rings]
        n = len(R[0])
        for A, B in zip(R, R[1:]):
            for k in range(n):
                t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = True
        if caps:
            t.faces.new(R[0])
            t.faces.new(R[-1])
        self.add(t, mat)


# == set A ===================================================================================================================
AX = 2.5                                                                           # how far the leg's axis is from the board


def leg(s):
    s.begin("LegBoard", 0.85, AX - 4.2)                                            # written with the axis at 4.2
    ax = 4.2
    s.back(-30, 30, -21, 21, -7.5, "fb_hull", 0.45)
    for z in (14, -13):
        s.box((1.0, 60, 2.4), (-6.6, 0, z), "fb_rust", bevel=0.15)
        s.row((-6.1, -28, z), (-6.1, 28, z), 12, 0.5, "fb_rust")
    s.box((1.2, 17, 42), (-0.6, 0, 0), "fb_navy", bevel=0.2)                       # the leg's beam: flange, web, flange
    s.box((5.0, 1.3, 42), (-3.6, 0, 0), "fb_navy", bevel=0)
    s.box((1.0, 17, 42), (-6.0, 0, 0), "fb_navy", bevel=0.1)
    for f in (-1, 1):
        s.row((0, f * 7.2, -19), (0, f * 7.2, 19), 9, 0.62, "fb_rust")
        s.prism([(f * 8.5, 16), (f * 25, 16), (f * 25, 13.2), (f * 8.5, 4)], 1.0, "fb_red", loc=(-3.4, 0, 0), rot=UPRIGHT, bevel=0.12)  # fin roots
        s.seam([(-2.7, f * 8.9, 4.5), (-2.7, f * 8.9, 15.5)], 0.4)
        s.beam((-3.6, f * 25, -20), (-3.6, f * 8.8, -6), 2.4, 1.0, "fb_rust", up=(1, 0, 0), bevel=0.12)
        s.seam([(-2.9, f * 9.0, -7.6), (-2.9, f * 9.0, -5.0)], 0.4)
        s.screw(f * 22.5, 14.6, -2.9, 0.7)
    s.tube([(-4.5, 29, 8), (-4.0, 22, 6.2), (-4.2, 14, 7.4), (-4.4, 10, 2), (-4.2, 14, -8), (-4.3, 24, -9.6), (-4.5, 29, -7)], 0.55, "tr_black", segs=7, smooth_path=4)
    s.density = 1.1
    with s.at((ax, 0, 0), ON_Z):                                                   # the outer tube, open towards the player
        s.arc([(3.42, -20), (3.55, -20.15), (3.95, -20.15), (4.05, -20), (4.05, 4.0), (3.95, 4.15), (3.55, 4.15), (3.42, 4.0)], -12, 192, "tr_teal", n=22)
        for z0, z1 in ((-20.3, -18.6), (-10.4, -9.0), (2.9, 4.4)):
            s.arc([(3.9, z0), (4.35, z0), (4.5, z0 + 0.15), (4.5, z1 - 0.15), (4.35, z1), (3.9, z1)], -14, 194, "tr_iron", n=22)
    for f in (-1, 1):
        for z in (-19.4, -9.7, 3.6):
            s.box((1.4, 2.6, 1.5), (0.7, f * 5.2, z), "tr_iron", bevel=0.15)       # clamped to the beam
            s.hexa(0.6, 1.4, 1.95, "tr_bolt", f * 5.6, z, bevel=0.07)
        # the arms that hold the ring in front of the rod
        s.prism([(f * 4.35, -2.2), (f * 4.35, 2.2), (f * 2.5, 1.7), (f * 2.5, -1.7)], 1.3, "tr_seat", loc=(7.6, 0, 0), rot=UPRIGHT, bevel=0.12)
        s.box((3.8, 0.75, 4.2), (6.1, f * 4.05, 0), "tr_seat", bevel=0.15)
        s.rivet((8.2, f * 3.7, 0), (1, 0, 0), 0.42, "tr_bolt", segs=8)
    s.spin([(1.72, 7.0), (1.72, 8.3), (1.85, 8.5), (2.55, 8.5), (2.75, 8.3), (2.75, 7.0), (1.72, 7.0)], "fb_key", segs=34)
    s.density = 0.85
    s.box((9.4, 10.5, 1.2), (4.2, 0, 20.5), "tr_iron", bevel=0.2)                  # the cap the spring pushes against: its underside is at 19.5
    s.cyl(3.5, 0.9, (ax, 0, 19.95), "tr_seat", segs=26, bevel=0.12)
    for f in (-1, 1):
        s.prism([(0, 19.95), (7.2, 19.95), (0, 14.4)], 0.8, "tr_iron", loc=(0, f * 4.6, 0), rot=SIDEWAYS, bevel=0.1)
        s.hexa(0.55, 8.9, 9.4, "tr_bolt", f * 4.0, 20.5, bevel=0.07)
    s.flat_back()

    s.begin("LegRod", 1.3)                                                         # its axis is at x 0, its hole at z 0
    s.lathe([(0, 10.0), (2.9, 10.0), (3.1, 9.8), (3.1, 9.2), (2.9, 9.0), (2.15, 8.9), (2.15, -6.6)], (0, 0, 0), "tr_tool", segs=28)
    s.lathe([(2.1, -6.2), (2.75, -6.3), (2.95, -6.6), (2.95, -7.6), (2.75, -7.9)], (0, 0, 0), "tr_black", segs=28)
    body = [(2.7, -7.8)]
    for k in range(5):                                                             # ribs of a lorry's shock absorber
        z = -8.4 - 2.05 * k
        body += [(2.78, z), (3.05, z - 0.2), (3.05, z - 0.75), (2.78, z - 0.95)]
    s.lathe(body + [(2.78, -19.0), (2.5, -19.5), (1.3, -19.7)], (0, 0, 0), "tr_yellow", segs=28)
    s.lathe([(1.3, -19.5), (1.3, -22.2), (0, -22.3)], (0, 0, 0), "tr_seat", segs=18)
    s.box((1.6, 3.9, 4.4), (1.65, 0, 0), "tr_seat", bevel=0.35, segs=2)            # a flat with the hole
    s.spin([(1.05, 2.40), (1.12, 2.56), (1.55, 2.56), (1.62, 2.40)], "fb_key", segs=30)
    s.spin([(0, 2.47), (1.08, 2.47)], "tt_dark", segs=22)
    bar = [(1.8, -8.0, -24.6), (1.5, -5.4, -24.3), (0.5, -2.2, -23.0), (0.0, 0, -22.6), (0.5, 2.2, -23.0), (1.5, 5.4, -24.3), (1.8, 8.0, -24.6)]
    s.tube(bar, 0.62, "tr_steel", segs=10, smooth_path=3)
    for f in (-1, 1):
        s.tube([(1.42, f * 4.7, -24.18), (1.62, f * 6.2, -24.42), (1.8, f * 8.05, -24.6)], 0.98, "tt_c0", segs=12)
        for q in (5.4, 6.3, 7.2):
            s.tube([(1.5 + 0.09 * (q - 5.0), f * (q - 0.12), -24.25 - 0.1 * (q - 5.0)), (1.5 + 0.09 * (q - 5.0), f * (q + 0.12), -24.27 - 0.1 * (q - 5.0))], 1.12, "tt_c0", segs=12)

    s.begin("LegSpring", 1.0)
    n, turns, P = 14, 7, []
    for k in range(turns * n + 1):
        t = k / n
        P.append((2.72 * math.cos(2 * PI * t), 2.72 * math.sin(2 * PI * t), -0.42 - 19.16 * min(1.0, max(0.0, (t - 0.6) / (turns - 1.2)))))
    s.tube(P, 0.42, "tt_c0", segs=6)

    s.begin("LegPin", 1.6)
    s.spin([(0, 0), (0.42, 0.0), (0.76, 0.7), (0.76, 7.9), (0.70, 8.1), (0.70, 8.25), (1.55, 8.3), (1.7, 8.42), (1.7, 8.85), (1.55, 9.0), (0, 9.0)], "tr_tool", segs=22)
    s.spin([(0.78, 5.9), (0.82, 5.95), (0.82, 6.6), (0.78, 6.65)], "fb_key", segs=22)


def blister(s):
    s.begin("TailSheet", 1.0, 0.5)                                                 # its skin is at 0.5, the blister and the gates go to 0.6
    HY, HZ = 31.0, 18.0

    def skin(y0, y1, x, sd):
        return lambda u, v: (x + 0.13 * noise.noise(((y0 + (y1 - y0) * u) * 0.14, (v - 0.5) * 5.0, sd)), y0 + (y1 - y0) * u, (v - 0.5) * 2 * HZ)
    for y0, y1, x, m, sd in ((-HY, -9.0, -0.12, "fb_navy", 1.0), (12.0, HY, -0.12, "fb_navy", 9.0), (-10.2, 13.2, 0.0, "fb_blue", 5.0)):
        s.field(skin(y0, y1, x, sd), 14, 12, m)
    s.density = 0.2
    s.box((0.8, 2 * HY, 2 * HZ), (-0.8, 0, 0), "fb_hull", bevel=0.05)
    s.density = 1.0
    for y in (-10.2, 13.2):                                                        # the folded edge of the sheet that lies above
        s.tube([(-0.02, y, -16), (0.05, y, -5), (0.0, y, 6), (-0.02, y, 16)], 0.22, "fb_blue", segs=6)
    for y in (-8.9, 11.9):
        s.row((0.0, y, -14.6), (0.0, y, 14.6), 9, 0.36, "fb_blue", segs=7)
    s.seam([(0.0, -27, 5.5), (0.0, -23.5, 6.6), (0.02, -20.6, 5.9)], 0.2)
    G, W = 6.0, 2.3                                                                # half a gate; how wide the frame is
    clear_ = lambda p: abs(p.z) < G + 0.4 and abs(p.y) > 20
    for f in (-1, 1):
        s.row((0.0, f * 27.6, -13.8), (0.0, f * 27.6, 13.8), 12, 0.5, "tr_iron", skip=clear_)
        for g in (-1, 1):
            z = g * (G + HZ) / 2
            s.box((0.45, W + 0.6, HZ - G), (0.2, f * (HY - W / 2 - 0.3), z), "tr_iron", bevel=0.08)       # angle iron: one leg flat, one standing
            s.box((2.1, 0.55, HZ - G), (1.05, f * (HY - 0.3), z), "tr_iron", bevel=0.12)
            s.box((2.3, W + 0.7, 1.0), (1.15, f * (HY - W / 2 - 0.3), g * (G + 0.5)), "fb_key", bevel=0.14)  # the posts of the gate
            s.rivet((2.3, f * (HY - 1.4), g * (G + 0.5)), (1, 0, 0), 0.3, "tr_bolt", segs=7)
            for q in (10.5, 15.5):
                s.rivet((0.42, f * (HY - 1.8), g * q), (1, 0, 0), 0.42, "tr_bolt", segs=7)
        s.box((0.12, W, 2 * G), (0.06, f * (HY - W / 2), 0), "fb_mark", bevel=0.02)
        y = f * (G + HY) / 2
        s.box((0.45, HY - G, W + 0.6), (0.2, y, HZ - W / 2 - 0.3), "tr_iron", bevel=0.08)
        s.box((2.1, HY - G, 0.55), (1.05, y, HZ - 0.3), "tr_iron", bevel=0.12)
        s.box((2.3, 1.0, W + 0.7), (1.15, f * (G + 0.5), HZ - W / 2 - 0.3), "fb_key", bevel=0.14)
        s.rivet((2.3, f * (G + 0.5), HZ - 1.4), (1, 0, 0), 0.3, "tr_bolt", segs=7)
        s.row((0.42, f * 9.5, HZ - 1.6), (0.42, f * 27, HZ - 1.6), 5, 0.42, "tr_bolt", segs=7)
    s.box((0.12, 2 * G, W), (0.06, 0, HZ - W / 2), "fb_mark", bevel=0.02)
    s.box((0.45, 2 * HY, W + 0.6), (0.2, 0, -HZ + W / 2 + 0.3), "tr_iron", bevel=0.08)
    s.box((2.1, 2 * HY, 0.55), (1.05, 0, -HZ + 0.3), "tr_iron", bevel=0.12)
    s.row((0.42, -27, -HZ + 1.6), (0.42, 27, -HZ + 1.6), 10, 0.42, "tr_bolt", segs=7)
    s.row((0.0, -24, -14.2), (0.0, 24, -14.2), 13, 0.5, "tr_iron")
    s.flat_back()

    n = len(s.tags)                                                                # towards its edge the bulge has the colour of the sheet
    p = Paint("fb_blister", (40.0 * (n % 8), 40.0 * (n // 8), 0.0))
    far = p.m("SQRT", p.m("ADD", p.m("MULTIPLY", p.y, p.y), p.m("MULTIPLY", p.z, p.z)))
    far = p.m("ADD", far, p.m("MULTIPLY", p.m("SUBTRACT", p.noise(60.0, 6.0), 0.5), 0.02))
    p.put(p.ramp(far, 0.034, 0.056), lin("#3C586B"), 0.6)
    s.begin("Blister", 1.6)

    def dome(u, v):
        r, a = 6.0 * v, 2 * PI * u
        h = 0.5 * (1 + math.cos(PI * v ** 0.92))
        w = 1 + 0.10 * noise.noise((1.6 * v * math.cos(a), 1.6 * v * math.sin(a), 4.0)) * (1 - v)
        return 2.6 * h * w, r * math.cos(a), r * math.sin(a)
    s.field(dome, 30, 10, "fb_blister", wrap=True)
    for a0, L in ((0.4, 2.1), (2.3, 1.7), (3.9, 2.4), (5.3, 1.5)):                 # paint cracked by the bulge
        s.tube([dome((a0 + 0.12 * math.sin(3 * k)) / (2 * PI), 0.12 + (L / 6.0) * k / 3) for k in range(4)], 0.09, "fb_edge", segs=5)

    s.begin("Gate", 1.4)                                                           # the hinge is at z 0
    s.box((0.7, 13.0, 3.4), (0.75, 0, 2.3), "fb_nose", bevel=0.16)
    s.box((0.5, 13.0, 0.7), (1.25, 0, 3.65), "tr_steel", bevel=0.1)
    for y in (-4.6, 0, 4.6):
        s.cyl(0.62, 2.7, (0.7, y, 0.05), "tr_seat", rot=SIDEWAYS, segs=12, bevel=0.06)
        s.box((0.24, 1.7, 2.3), (1.2, y, 1.4), "tr_seat", bevel=0.06)
        s.rivet((1.3, y, 1.7), (1, 0, 0), 0.32, "tr_bolt", segs=7)
    s.cyl(0.32, 13.0, (0.7, 0, 0.05), "tr_bolt", rot=SIDEWAYS, segs=10)
    s.box((1.5, 2.4, 0.8), (1.7, 0, 3.6), "tr_steel", bevel=0.18)
    for y in (-2.5, 2.5):
        s.box((0.08, 0.9, 2.1), (1.12, y, 2.15), "fb_mark", rot=(0.5, 0, 0), bevel=0)


def wedge(s):
    s.begin("SillBoard", 0.85)
    s.back(-25.5, 25.5, -20, 21, -7.0, "tt_dark", 0.35)                            # the dark inside of the rocket behind the door
    s.box((0.8, 51, 2.2), (-6.0, 0, 13.5), "fb_hull", bevel=0.12)
    for y in (-13, 0.5, 14):
        s.box((0.9, 2.0, 41), (-6.4, y, 0), "fb_hull", bevel=0.12)
        s.rivet((-5.5, y, 13.5), (1, 0, 0), 0.5, "fb_hull")
    s.box((0.12, 49.4, 0.7), (-5.0, 0, 4.0), "fb_mark", bevel=0)                   # the height it has to come to
    s.box((1.0, 49.4, 0.35), (-5.55, 0, 4.0), "fb_hull", bevel=0)
    for f in (-1, 1):
        s.box((9.0, 5.0, 42), (-1.5, f * 27.2, 0), "fb_white", bevel=0.35)         # uprights
        s.box((9.6, 0.9, 42), (-1.5, f * 25.1, 0), "fb_rust", bevel=0.12)
        s.box((0.5, 1.6, 42), (3.2, f * 29.6, 0), "fb_red", bevel=0.1)
        for z in (-12.5, -5, 11.5, 18.5):
            s.rivet((3.0, f * 27.2, z), (1, 0, 0), 0.6, "tr_iron")
        s.prism([(f * 24.5, 4.0), (f * 28.6, 6.6), (f * 28.6, 1.4)], 0.5, "fb_key", loc=(3.25, 0, 0), rot=UPRIGHT, bevel=0.08)  # points at the line
        s.box((3.6, 0.35, 0.9), (1.4, f * 24.55, 4.0), "fb_key", bevel=0.05)
        s.box((0.6, 4.6, 2.2), (3.2, f * 27.2, -15.6), "tr_iron", bevel=0.12)
        s.screw(f * 28.2, -15.6, 3.5, 0.55)
        s.screw(f * 26.0, -15.6, 3.5, 0.55)
        s.seam([(3.0, f * 25.4, -8.5), (3.0, f * 25.4, 0.5)], 0.32)
    s.box((14, 59.5, 4.2), (1.0, 0, -19.1), "fb_wood", bevel=0.35, segs=2)         # the beam: its top is at -17
    s.box((0.3, 60, 0.8), (8.05, 0, -17.7), "tr_iron", bevel=0.06)
    for y in (-22, -7.5, 7.5, 22):
        s.box((0.5, 2.0, 4.4), (8.0, y, -19.2), "tr_iron", bevel=0.1)
        s.hexa(0.6, 8.2, 8.8, "tr_bolt", y, -19.3, bevel=0.07)
    s.flat_back()

    s.begin("SillBeam", 1.2, -3.6)                                                 # written from its back; its middle comes to x 0
    s.box((7.2, 48, 0.7), (3.6, 0, 2.15), "tr_plate_a", bevel=0.14)                # the tread
    s.box((0.8, 48, 4.2), (5.6, 0, -0.1), "tr_teal", bevel=0.12)
    s.box((6.6, 48, 0.6), (3.4, 0, -2.2), "tr_teal", bevel=0.12)
    s.box((0.8, 48, 4.4), (0.6, 0, 0), "tr_teal", bevel=0)
    s.box((0.5, 48, 0.9), (7.0, 0, 2.05), "tr_plate_a", bevel=0.12)
    for k in range(24):                                                            # chequers on the tread, seen from above
        y = -23 + 2 * k
        for j, x in enumerate((1.6, 3.6, 5.6)):
            s.box((1.15, 0.36, 0.12), (x, y + (j % 2), 2.53), "tr_tool", rot=(0, 0, 0.7 if (k + j) % 2 else -0.7), bevel=0)
    for f in (-1, 1):
        for y in (10.9, 14.0, 17.1, 20.2):
            s.rivet((6.0, f * y, -0.6), (1, 0, 0), 0.52, "tr_bolt")
        s.box((0.24, 2.0, 0.55), (6.1, f * 21.6, 0.0), "fb_key", bevel=0.05)       # its own middle
        s.prism([(f * 23.9, 0), (f * 22.2, 1.05), (f * 22.2, -1.05)], 0.3, "fb_key", loc=(6.15, 0, 0), rot=UPRIGHT)
        s.seam([(6.15, f * 10.2, -1.9), (6.15, f * 21.5, -1.9)], 0.26)
    s.box((1.6, 19.4, 3.3), (6.3, 0, -0.1), "tr_yellow", bevel=0.4, segs=2)        # the spirit level
    s.box((0.2, 16.4, 2.6), (7.1, 0, 0), "tr_black", bevel=0.06)
    s.cyl(1.12, 16.0, (7.0, 0, 0), "fb_vial", rot=SIDEWAYS, segs=18)
    for f in (-1, 1):
        s.lathe([(1.14, -0.11), (1.22, -0.11), (1.22, 0.11), (1.14, 0.11)], (7.0, f * 1.75, 0), "tr_black", rot=SIDEWAYS, segs=18)
        s.cyl(1.25, 0.6, (7.0, f * 8.0, 0), "tr_brass", rot=SIDEWAYS, segs=18, bevel=0.08)
        s.rivet((7.1, f * 9.1, 0), (1, 0, 0), 0.34, "tr_bolt", segs=8)

    s.begin("LevelBubble", 1.8)                                                    # its own middle; the glass is 4.5 in front of the beam's middle
    s.sphere(1.0, (0, 0, 0), "tt_bubble", scale=(0.32, 1.3, 0.65), u=18, v=10)

    s.begin("WedgeL", 1.3)                                                         # thick end to the left
    s.prism([(-6.5, 0), (6.5, 0), (6.5, 0.45), (-5.9, 6.0), (-6.5, 5.7)], 6.4, "fb_wedge", rot=UPRIGHT, bevel=0.18)
    s.prism([(-5.35, 0.0), (-4.35, 0.0), (-4.35, 5.45), (-5.35, 5.9)], 6.7, "tr_iron", rot=UPRIGHT, bevel=0.08)            # a hoop, so that it does not split
    for z in (1.2, 4.2):
        s.rivet((3.35, -4.85, z), (1, 0, 0), 0.34, "tr_bolt", segs=8)
    for k in range(5):                                                             # the end the hammer has frayed
        s.box((s.u(0.9, 1.5), 0.35, s.u(0.7, 1.4)), (-2.2 + 1.1 * k, -6.45, s.u(1.4, 4.4)), "fb_wedge", rot=(s.u(-0.3, 0.3), 0, s.u(-0.2, 0.2)), bevel=0.08)

    s.begin("SillPost", 1.2)                                                       # stands on the wedge under the beam
    s.box((3.7, 3.7, 9.6), (0, 0, 5.7), "fb_wedge", bevel=0.25, segs=2)
    s.box((4.0, 4.0, 1.7), (0, 0, 0.85), "tr_iron", bevel=0.2)
    s.box((4.0, 4.0, 0.7), (0, 0, 9.6), "tr_iron", bevel=0.12)
    s.seam([(2.0, -1.8, 1.75), (2.0, 1.8, 1.75)], 0.18)
    for y in (-1.1, 1.1):
        s.rivet((2.0, y, 0.9), (1, 0, 0), 0.36, "tr_bolt", segs=8)
    s.box((0.1, 0.5, 2.6), (1.9, 0, 5.6), "fb_key", bevel=0)


RIBS = (-15.0, -1.0, 13.0, 27.0)


def stretch(s):
    s.begin("HullBoard", 0.85, 2.4)                                                # the ribs' front is at 2.4, the sheet slides at 2.5
    s.back(-31, 31, -21, 21, -6.5, "fb_hull", 0.45)
    for z in (-15.5, -5.3, 5.3, 15.5):                                             # rebar behind the ribs
        s.tube([(-3.4, -31, z), (-3.3, -10, z + 0.25), (-3.5, 12, z - 0.2), (-3.4, 31, z)], 0.62, "fb_rust", segs=8)
    s.tube([(-4.6, -26, -19), (-4.8, 8, 19)], 0.5, "fb_rust", segs=7)
    s.tube([(-5.2, 28, -19), (-5.0, -4, 19)], 0.5, "fb_rust", segs=7)
    for y in RIBS:
        s.box((0.7, 3.4, 40), (-0.38, y, 0), "fb_red", bevel=0.12)                 # angle iron, its flat side is where the sheet comes to lie
        s.box((3.0, 0.7, 40), (-1.7, y + 1.35, 0), "fb_red", bevel=0.1)
        for z in (-15.5, -5.3, 5.3, 15.5):
            s.seam([(-2.7, y - 1.8, z + 0.6), (-2.7, y + 0.9, z + 0.65)], 0.3)
        for z in (-17.6, 17.6):
            s.rivet((0.0, y, z), (1, 0, 0), 0.6, "tr_iron")
        s.density = 1.2                                                            # the eye
        s.spin([(1.5, 0.0), (1.5, 0.3), (0.75, 0.5), (0.62, 0.9)], "tr_seat", y, 0, segs=18)
        s.rod(0.42, 0.3, 1.5, "tr_steel", y, -1.35, segs=10)
        s.tube(circle(1.25, 16, 1.8, y), 0.36, "fb_key", segs=8, closed=True)
        s.density = 0.85
    s.box((2.0, 3.0, 36), (-1.0, -29.6, 0), "fb_wood", bevel=0.2)                  # the batten that holds the sheet's beginning
    s.box((1.7, 3.0, 36), (1.95, -29.6, 0), "tr_board", bevel=0.28, segs=2)
    for z in (-15, -7.5, 0, 7.5, 15):
        s.spin([(0.95, 0), (0.95, 0.12), (0.6, 0.35), (0, 0.4)], "tr_bolt", -29.6 + 0.25 * math.sin(z), z, x=2.8, segs=12)
    s.box((2.6, 62, 1.6), (-1.6, 0, 19.6), "fb_wood", bevel=0.2)
    s.box((2.6, 62, 1.6), (-1.6, 0, -19.6), "fb_wood", bevel=0.2)
    s.flat_back()

    # exactly 10 wide; it is pulled out sideways, so its waves run that way
    s.begin("HullSheet", 1.3)
    s.field(lambda u, v: (0.52 + 0.36 * math.sin(2 * PI * (-15 + 30 * v) / 2.5), 10.0 * u, -15 + 30 * v), 4, 96, "fb_sheet")
    s.density = 0.1
    s.box((0.1, 10.0, 30.0), (0.08, 5.0, 0), "fb_sheet", bevel=0)

    s.begin("HullCurl", 1.1)                                                       # what is still rolled up
    rows = [(0, -15.5), (3.0, -15.5)]
    for k in range(75):
        z = -15.4 + 30.8 * k / 74
        rows.append((3.24 + 0.24 * math.sin(2 * PI * z / 2.5), z))
    s.lathe(rows + [(3.0, 15.5), (0, 15.5)], (0, 0, 0), "fb_sheet", segs=22)
    for z in (-15.5, 15.5):                                                        # its layers
        s.tube([((0.7 + 2.3 * k / 40) * math.cos(0.39 * k), (0.7 + 2.3 * k / 40) * math.sin(0.39 * k), z) for k in range(41)], 0.11, "tt_dark", segs=4)
    for z in (-9.5, 9.5):
        s.lathe([(3.3, -0.5), (3.62, -0.45), (3.66, 0.45), (3.3, 0.5)], (0, 0, z), "tr_iron", segs=26)
    for z in (-3.9, 3.9):                                                          # the leather grip
        s.lathe([(3.3, -1.0), (3.68, -0.95), (3.72, 0.95), (3.3, 1.0)], (0, 0, z), "tt_leather", segs=26)
        for y in (-0.8, 0.8):
            s.rivet((3.62, y, z), (1, 0, 0), 0.36, "tr_brass", segs=8)
    s.tube([(3.4, 0, -3.9), (5.1, 0, -3.3), (5.9, 0, -1.6), (5.9, 0, 1.6), (5.1, 0, 3.3), (3.4, 0, 3.9)], 0.72, "tt_leather", segs=10, smooth_path=3)

    s.begin("HullHook", 1.6)                                                       # through the eye, its claw comes down over the sheet on the right
    s.box((0.5, 3.8, 1.7), (2.75, -0.2, 0), "tr_yellow", bevel=0.12)
    for f in (-1, 1):
        s.box((0.9, 4.2, 0.42), (2.8, -0.2, f * 0.95), "tr_yellow", bevel=0.1)
    s.cyl(0.42, 2.6, (2.8, 2.6, 0), "tr_tool", rot=SIDEWAYS, segs=10)
    s.cyl(0.42, 2.0, (2.8, -2.8, 0), "tr_tool", rot=SIDEWAYS, segs=10)
    s.prism([(2.4, 2.6), (3.4, 2.6), (3.4, 3.8), (2.9, 4.0), (0.8, 4.0), (0.8, 3.3), (2.4, 3.2)], 2.8, "tr_seat", bevel=0.1)
    s.tube(circle(0.72, 12, 2.8, -3.0), 0.28, "tt_c0", segs=7, closed=True)
    s.hexa(0.62, 3.0, 3.5, "tr_bolt", -0.2, 0, bevel=0.06)


# == set B ===================================================================================================================
NK = 0.6                                                                           # the nose is pressed flat towards the board to 60 %; its axis is at x 0


def lower(s):
    s.begin("NoseBoard", 0.8, -6.0)                                                # written with the axis at 6

    def tarp(u, v):                                                                # an old tarpaulin hung up behind, so that the red shows
        y, z = (u - 0.5) * 55, -20 + 38.5 * v
        return -6.0 + 0.9 * math.sin(y * 0.42 + 0.6 * math.sin(z * 0.2)) * (1.1 - 0.6 * v) + 0.6 * noise.noise((y * 0.15, z * 0.12, 3.0)), y, z - 1.2 * v ** 4 * abs(math.sin(PI * u * 5))
    s.density = 0.5
    s.field(tarp, 44, 9, "fb_tarp")
    s.density = 0.8
    for k in range(6):
        y = -27.5 + 11 * k
        s.tube([(-5.4, y, 17.6), (-4.4, y + 0.2, 18.8), (-3.6, y, 20.4)], 0.22, "fb_rope", segs=6)
        s.spin([(0.35, 0), (0.8, 0.0), (0.8, 0.14), (0.35, 0.14)], "tr_brass", y, 17.6, x=-5.6, segs=12)
    for f in (-1, 1):
        s.lathe([(1.75, -21), (1.9, -8), (1.7, 6), (1.8, 21)], (-1.5, f * 30.4, 0), "tr_board", segs=14)  # scaffold posts
        for k in range(5):
            s.lathe([(1.7, -0.32), (2.2, -0.1), (2.2, 0.1), (1.7, 0.32)], (-1.5, f * 30.4, 14.8 + 0.62 * k), "fb_rope", rot=(0.12, 0, 0), segs=14)
        s.beam((-3.6, f * 29.6, 7), (-3.6, f * 19.0, 19.0), 1.8, 1.4, "fb_wood", up=(1, 0, 0), bevel=0.2)
    s.box((3.6, 64, 3.2), (-1.4, 0, 19.8), "tr_board", bevel=0.35, segs=2)         # the beam and its pulley: the rope comes down on the axis
    s.box((9.0, 3.0, 0.6), (3.0, 0, 21.4), "tr_iron", bevel=0.1)
    for y in (-1.15, 1.15):
        s.box((4.2, 0.35, 4.4), (4.9, y, 19.4), "tr_iron", bevel=0.1)
    s.lathe([(0, -0.75), (2.3, -0.75), (2.5, -0.6), (1.95, 0), (2.5, 0.6), (2.3, 0.75), (0, 0.75)], (3.9, 0, 19.3), "tr_yellow", rot=SIDEWAYS, segs=22)
    s.cyl(0.5, 3.2, (3.9, 0, 19.3), "tr_bolt", rot=SIDEWAYS, segs=10)
    # the uppermost ring of the frame, its top is at -15
    s.density = 1.0
    s.oval([(0, -15.0), (10.2, -15.0), (12.75, -15.0), (13.0, -15.2), (13.0, -16.0), (12.4, -16.3), (12.4, -19.6), (13.0, -19.9), (13.0, -20.8), (12.7, -21), (0, -21)], 6, NK, "fb_navy", segs=44)
    for k in range(9):
        a = rad(-80 + 20 * k)
        s.rivet((6 + 12.45 * NK * math.cos(a), 12.45 * math.sin(a), -17.9), (math.cos(a), math.sin(a) * NK, 0), 0.55, "tr_iron")
    s.oval([(12.95, -15.35), (13.12, -15.4), (13.12, -15.8), (12.95, -15.85)], 6, NK, "fb_key", segs=44)
    for y in (-9.0, 0.0, 9.0):                                                     # three studs that go up into the ring above
        s.lathe([(1.25, -15.0), (1.25, -14.75), (0.8, -14.7), (0.8, -13.5), (0.35, -12.9), (0, -12.85)], (8.6, y, 0), "tr_tool", segs=14)
    for f in (-1, 1):
        s.box((12, 2.0, 1.4), (0, f * 14.2, -18.5), "tr_iron", bevel=0.15)
    s.flat_back()

    def cone(tag, rows, mat, r0):
        s.begin(tag, 1.15)
        s.oval([(0, 1.7), (r0 - 1.0, 1.7), (r0 - 0.75, 0.1)], 0, NK, "tt_dark", segs=44)            # one looks into it from below
        s.oval([(r0 - 0.8, 0.05), (r0 - 0.6, 0.0), (r0 - 0.12, 0.0), (r0, 0.12), (r0, 0.95), (r0 - 0.15, 1.1)], 0, NK, "fb_edge", segs=44)
        s.oval(rows, 0, NK, mat, segs=44)

    def studs(r, z, n, tilt, mat="tr_bolt"):
        for k in range(n):
            a = rad(-78 + 156 * k / (n - 1))
            s.rivet((r * NK * math.cos(a), r * math.sin(a), z), (math.cos(a), math.sin(a) * NK, tilt), 0.42, mat, segs=8)
    cone("NoseRing1", [(12.85, 1.0), (12.75, 1.2), (12.1, 2.9), (12.25, 3.1), (12.15, 3.5), (11.9, 3.6), (10.6, 6.9), (10.3, 7.4), (10.0, 7.6), (10.0, 8.0), (0, 8.0)], "fb_nose", 13.0)
    studs(12.72, 1.7, 11, 0.4)
    studs(10.95, 6.2, 9, 0.4)
    for t in (-0.36, 0.47):                                                        # its sheets overlap: a seam up the cone
        s.tube([(NK * r * math.cos(t) + 0.05, r * math.sin(t), z) for r, z in ((12.75, 1.2), (12.1, 2.9), (11.95, 3.6), (10.6, 6.9))], 0.2, "fb_nose", segs=5)
    s.box((0.25, 4.4, 2.4), (NK * 11.45 + 0.02, 0.6, 5.1), "tr_plate_b", rot=(0.06, -0.26, 0), bevel=0.08)
    for dy, dz in ((-1.7, -0.8), (1.7, -0.8), (-1.7, 0.8), (1.7, 0.8)):
        s.rivet((NK * 11.45 + 0.12 - 0.27 * dz, 0.6 + dy, 5.1 + dz), (1, 0, 0.26), 0.26, "tr_bolt", segs=7)
    cone("NoseRing2", [(9.85, 1.0), (9.75, 1.2), (9.1, 2.7), (9.25, 2.9), (9.1, 3.3), (8.85, 3.4), (6.9, 6.9), (6.4, 7.4), (6.0, 7.6), (6.0, 8.0), (0, 8.0)], "tt_white", 10.0)
    s.oval([(8.35, 4.45), (8.5, 4.4), (7.95, 5.45), (7.8, 5.5)], 0, NK, "fb_nose", segs=44)
    studs(9.75, 1.7, 9, 0.5)
    studs(7.2, 6.45, 7, 0.6)
    cone("NoseRing3", [(5.85, 1.0), (5.8, 1.3), (5.55, 2.6), (5.0, 4.0), (4.1, 5.3), (2.9, 6.2), (1.5, 6.7), (0, 6.8)], "fb_nose", 6.0)
    studs(5.75, 1.75, 7, 0.2)
    s.oval([(5.62, 2.5), (5.75, 2.6), (5.6, 3.1), (5.4, 3.1)], 0, NK, "tr_iron", segs=44)
    s.cyl(0.75, 0.7, (0, 0, 6.85), "tr_seat", segs=6, bevel=0.08)
    s.tube(circle(0.55, 14, 0, 0, 7.3), 0.18, "tr_brass", segs=7, closed=True)     # the antenna's ring

    s.begin("NoseRope", 1.2)
    s.twist((0, 0, 0), (0, 0, 10.0), 0.52, "fb_rope", 2.5)

    s.begin("NoseHook", 1.5)                                                       # the load hangs at the origin, the rope comes in at 8
    s.tube([(0, 0, 3.4), (0, 0.1, 2.6), (0, 1.0, 1.7), (0, 1.35, 0.6), (0, 0.8, -0.5), (0, -0.2, -0.85), (0, -1.1, -0.35), (0, -1.45, 0.6)], 0.46, "tr_tool", segs=10, smooth_path=4)
    s.sphere(0.5, (0, -1.47, 0.75), "tr_tool", u=10, v=6)
    s.cyl(0.85, 0.7, (0, 0, 3.5), "tr_brass", segs=14, bevel=0.1)
    for f in (-1, 1):
        s.prism([(-1.3, 3.8), (1.3, 3.8), (1.75, 5.4), (1.2, 7.3), (-1.2, 7.3), (-1.75, 5.4)], 0.35, "tr_yellow", loc=(f * 0.8, 0, 0), rot=UPRIGHT, bevel=0.08)
    s.spin([(0, -0.5), (1.55, -0.5), (1.2, 0), (1.55, 0.5), (0, 0.5)], "tr_seat", 0, 5.5, segs=18)
    s.rod(0.42, -1.2, 1.35, "tr_bolt", 0, 5.5, segs=10)
    s.lathe([(0.45, 7.1), (0.8, 7.3), (0.8, 7.9), (0.55, 8.1), (0, 8.1)], (0, 0, 0), "fb_rope", segs=12)


KEYS = (90, 210, 300)


def porthole(s):
    s.begin("PortBoard", 0.9, 1.0)                                                 # the door's front is at 1: there the glass sits when it is home
    body = carve(solid_box((-1.0, -31, -18), (0.0, 31, 18), 0.15), (), [solid_rod(7.6, -3, 3, "X", (y, 0.0), 48) for y in (-20, 0, 20)])
    s.split(body, lambda f: "tr_steel" if abs(f.normal.x) < 0.5 and math.hypot(min((abs(f.calc_center_median().y - q) for q in (-20, 0, 20))), f.calc_center_median().z) < 8 else "fb_green")
    s.density = 0.3
    s.box((0.2, 60, 18), (-4.2, 0, 0), "tt_dark", bevel=0)                         # the dark behind the door
    s.density = 0.9
    for y in (-20, 0, 20):
        s.box((0.8, 1.2, 17), (-3.6, y + 2.5, 0), "fb_hull", bevel=0.1)
        # rubber, three pieces: between them are the notches
        for a, b in zip(KEYS, KEYS[1:] + (KEYS[0] + 360,)):
            s.arc([(7.62, -0.2), (7.62, 1.15), (7.85, 1.4), (9.25, 1.4), (9.55, 1.15), (9.6, 0.0)], a + 8.6, b - 8.6, "tr_black", y, 0, n=max(4, int((b - a) / 9)))
        for a in KEYS:
            s.arc([(7.62, -0.1), (7.62, 0.14), (9.7, 0.14), (9.7, -0.1)], a - 8.2, a + 8.2, "fb_key", y, 0, n=3)
        s.prism([(y, 9.9), (y - 1.3, 11.9), (y + 1.3, 11.9)], 0.2, "fb_key", loc=(0.05, 0, 0), rot=UPRIGHT)
    for z in (-15.7, 15.7):
        s.box((0.5, 58, 2.2), (0.2, 0, z), "fb_rust", bevel=0.1)
        s.row((0.45, -27.5, z), (0.45, 27.5, z), 12, 0.5, "tr_iron")
    for y in (-30.2, 30.2):
        s.box((1.2, 1.2, 36), (0.4, y, 0), "fb_rust", bevel=0.12)
    for y in (-10, 10):
        for z in (-11.2, 11.2):
            s.screw(y, z, 0.0, 0.6)
    s.flat_back()

    s.begin("PortGlass", 1.5)
    s.spin([(5.5, 0.1), (7.2, 0.1), (7.4, 0.3), (7.4, 1.5), (7.2, 1.85), (6.7, 2.1), (6.2, 2.1), (5.8, 1.9), (5.55, 1.4)], "tt_dial", segs=48)
    s.spin([(5.45, 1.35), (5.75, 1.75), (5.95, 1.95), (5.75, 2.02), (5.35, 1.5)], "tr_brass", segs=48)
    s.spin([(5.65, 1.05), (4.6, 1.35), (3.0, 1.6), (1.4, 1.72), (0, 1.75)], "fb_glass", segs=40)
    for a in KEYS:                                                                 # the teeth
        s.arc([(7.1, 0.25), (7.1, 1.7), (9.05, 1.7), (9.3, 1.45), (9.3, 0.25)], a - 7.2, a + 7.2, "fb_key", n=3)
        s.rivet((1.7, 8.2 * math.cos(rad(a)), 8.2 * math.sin(rad(a))), (1, 0, 0), 0.36, "tr_bolt", segs=8)
    for k in range(8):
        a = rad(22.5 + 45 * k)
        s.rivet((2.08, 6.55 * math.cos(a), 6.55 * math.sin(a)), (1, 0, 0), 0.32, "tr_iron", segs=7)
    s.tube([(1.8, -6.0, 0), (3.3, -5.4, 0), (4.0, -4.2, 0), (4.0, 4.2, 0), (3.3, 5.4, 0), (1.8, 6.0, 0)], 0.6, "tr_steel", segs=10, smooth_path=3)
    s.tube([(4.0, -3.0, 0), (4.02, 0, 0), (4.0, 3.0, 0)], 0.92, "tt_leather", segs=12)
    for f in (-1, 1):
        s.spin([(1.05, 1.9), (1.05, 2.25), (0.7, 2.5)], "tr_seat", f * 6.15, 0, segs=12)


CELL, PA = 10.5, 2.1                                                               # a pipe's axis is 2.1 in front of its back


def pipes(s):
    s.begin("PipeBoard", 0.8, 1.0)                                                 # the pipes lie on it with their backs at 1
    for k in range(5):
        s.box((1.4, 62, 7.45), (-0.95, 0, -15.2 + 7.6 * k), "fb_wood", bevel=0.18, warp=0.05, cuts=3)
    s.density = 0.2
    s.box((0.4, 62, 37), (-1.6, 0, 0), "tt_dark", bevel=0)
    s.density = 0.8
    s.box((0.16, 21, 30), (-0.2, -8.5, 1.0), "fb_navy", bevel=0.04)                # tin nailed over it
    s.box((0.16, 19, 26), (-0.22, 17.5, -3.5), "fb_hull", bevel=0.04)
    for y, z in ((-18.2, 15.2), (1.2, 15.2), (-18.2, -13.2), (1.2, -13.2), (8.8, 8.6), (26.2, 8.6), (8.8, -15.7), (26.2, -15.7)):
        s.rivet((-0.12, y, z), (1, 0, 0), 0.4, "fb_rust", segs=7)
    for i in range(5):
        for j in range(3):
            y, z = (i - 2) * CELL, (j - 1) * CELL
            s.spin([(2.9, -0.3), (2.9, 0.0), (2.6, 0.1), (1.3, 0.1), (1.1, -0.05), (0, -0.05)], "fb_rust", y, z, segs=22)
            for k in range(4):
                a = PI / 4 + PI / 2 * k
                s.rivet((0.06, y + 2.1 * math.cos(a), z + 2.1 * math.sin(a)), (1, 0, 0), 0.24, "fb_hull", segs=6)
    for f in (-1, 1):
        s.box((1.6, 62, 1.4), (0.1, 0, f * 18.4), "fb_rust", bevel=0.15)
        s.box((1.6, 1.0, 38), (0.1, f * 30.6, 0), "fb_rust", bevel=0.15)
        s.row((0.9, -28, f * 18.4), (0.9, 28, f * 18.4), 9, 0.42, "tr_iron")
    s.density = 1.1
    # left: the source with its valve
    s.cyl(1.5, 5.2, (PA, -28.9, 0), "fb_copper", rot=SIDEWAYS, segs=18)
    s.cyl(2.05, 0.8, (PA, -26.7, 0), "tr_brass", rot=SIDEWAYS, segs=20, bevel=0.1)
    s.cyl(2.05, 1.2, (PA, -31.4, 0), "tr_brass", rot=SIDEWAYS, segs=20, bevel=0.1)
    s.sphere(2.0, (PA + 0.1, -29.2, 0), "tr_brass", u=16, v=10)
    s.rod(0.5, 3.6, 5.6, "tr_tool", -29.2, 0, segs=10)
    s.tube(circle(2.9, 22, 5.6, -29.2), 0.46, "tt_c0", segs=8, closed=True)
    for k in range(3):
        a = 2 * PI * k / 3 + PI / 2
        s.tube([(5.4, -29.2, 0), (5.6, -29.2 + 2.8 * math.cos(a), 2.8 * math.sin(a))], 0.34, "tt_c0", segs=7)
    s.hexa(0.62, 5.4, 6.1, "tr_bolt", -29.2, 0, bevel=0.07)
    # right: into the engine
    s.box((4.6, 3.6, 8.4), (1.9, 30.6, 0), "tr_seat", bevel=0.5, segs=2)
    for z in (-3.0, 3.0):
        s.hexa(0.6, 4.1, 4.7, "tr_bolt", 30.7, z, bevel=0.07)
    s.cyl(1.5, 3.0, (PA, 27.8, 0), "fb_copper", rot=SIDEWAYS, segs=18)
    s.cyl(2.05, 0.8, (PA, 26.7, 0), "tr_brass", rot=SIDEWAYS, segs=20, bevel=0.1)
    s.prism([(31.6, 0), (29.9, 1.1), (29.9, -1.1)], 0.3, "fb_key", loc=(4.3, 0, 0), rot=UPRIGHT)
    s.flat_back()

    H, r = CELL / 2, 3.1

    def flange(dy, dz):
        q = Vector((0, 0, 1)).rotation_difference(Vector((0, dy, dz))).to_matrix().to_4x4()
        s.lathe([(1.45, H - 1.25), (1.75, H - 1.15), (1.75, H - 0.85), (2.0, H - 0.8), (2.1, H - 0.7), (2.1, H - 0.12), (2.0, H - 0.02), (0, H - 0.02)], (PA, 0, 0), "tr_brass", rot=q, segs=20)
        side = Vector((0, -dz, dy))
        for f in (-1, 1):                                                          # two bolts in front
            s.tube([Vector((PA + 1.45, 0, 0)) + side * f * 1.0 + Vector((0, dy, dz)) * k for k in (H - 1.12, H - 0.86)], 0.3, "tr_bolt", segs=6)
    turn = [(-r + r * math.sin(a), -r + r * math.cos(a)) for a in (PI / 2 * k / 8 for k in range(9))]
    s.begin("PipeStraight", 1.4)
    s.cyl(1.5, CELL - 1.6, (PA, 0, 0), "fb_copper", rot=SIDEWAYS, segs=20)
    flange(-1, 0)
    flange(1, 0)
    s.begin("PipeElbow", 1.4)
    s.tube([(PA, -H + 0.9, 0)] + [(PA, y, z) for y, z in turn] + [(PA, 0, -H + 0.9)], 1.5, "fb_copper", segs=18)
    flange(-1, 0)
    flange(0, -1)
    s.begin("PipeTee", 1.4)
    s.cyl(1.5, CELL - 1.6, (PA, 0, 0), "fb_copper", rot=SIDEWAYS, segs=20)
    s.cyl(1.5, H - 0.9, (PA, 0, -(H - 0.9) / 2), "fb_copper", segs=20)
    s.lathe([(1.5, -2.3), (1.7, -2.2), (1.78, -1.75), (1.6, -1.5)], (PA, 0, 0), "tr_bead", segs=20)
    for y in (-1.95, 1.95):
        s.lathe([(1.5, -0.3), (1.68, -0.15), (1.68, 0.15), (1.5, 0.3)], (PA, y, 0), "tr_bead", rot=SIDEWAYS, segs=20)
    for y, z in ((-1, 0), (1, 0), (0, -1)):
        flange(y, z)

    def window(tag, runs):                                                         # the glass on top that shows the fuel
        s.begin(tag, 1.2)
        for P in runs:
            s.tube([(PA + 1.32, y, z) for y, z in P], 0.8, "fb_pale", segs=12)
    e = H - 1.0
    window("PipeFuel_Straight", [[(-e, 0), (e, 0)]])
    window("PipeFuel_Elbow", [[(-e, 0)] + turn + [(0, -e)]])
    window("PipeFuel_Tee", [[(-e, 0), (e, 0)], [(0, -0.2), (0, -e)]])


# the run of the pipe: (right, up), fixed by the code. A leak can be anywhere on it
RUN = ((-26, 10), (-20, 11), (-14, 10), (-8, 7), (-3, 3), (2, 6), (7, 10), (13, 11), (19, 10), (24, 7), (25, 2), (21, -2),
       (15, -3), (9, -2), (4, -5), (-1, -9), (-7, -10), (-12, -7), (-15, -3), (-20, -2), (-25, -5), (-24, -10), (-18, -13), (-10, -13.5))
RUN_X, RUN_R = 2.5, 1.1


def leak(s):
    s.begin("OxyBoard", 0.6)

    def quilt(u, v):
        y, z = (u - 0.5) * 63, (v - 0.5) * 40
        return -3.6 + 1.3 * abs(math.sin(PI * (y + z) / 9.0) * math.sin(PI * (y - z) / 9.0)) ** 0.5, y, z
    s.field(quilt, 49, 31, "fb_quilt")
    s.density = 0.75
    for z, m, f in ((8.2, "fb_green", 1), (-8.2, "fb_white", -1)):                 # two bottles lie across, pressed a little into the mattress
        q = Matrix.Rotation(f * PI / 2, 4, "X")                                    # the bottle's upper end: f 1 to the left, -1 to the right
        with s.at((-3.2, 0, z), FLAT(0.6)):
            s.lathe([(0, -27), (5.0, -27), (5.9, -26.2), (6.1, -25), (6.1, 15), (5.8, 17.6), (4.7, 20.0), (2.9, 21.6), (2.3, 22.0), (2.2, 23.4)], (0, 0, 0), m, rot=q, segs=30)
            s.lathe([(2.6, 23.0), (2.8, 23.2), (2.8, 24.4), (2.0, 24.6), (1.9, 25.6), (2.7, 25.8), (2.7, 27.4), (0, 27.6)], (0, 0, 0), "tr_brass", rot=q, segs=16)
            for a, b in ((-16, -14.4), (8.4, 10.0)):
                s.lathe([(6.05, a), (6.4, a + 0.1), (6.4, b - 0.1), (6.05, b)], (0, 0, 0), "fb_rust", rot=q, segs=30)
    for y in (-30, 30):
        s.box((1.0, 2.0, 40), (-2.6, y, 0), "fb_wood", bevel=0.2)
        for z in (-16, 0, 16):
            s.rivet((-2.1, y, z), (1, 0, 0), 0.5, "tr_iron")
    s.density = 1.15
    P = [(RUN_X, y, z) for y, z in RUN]
    s.tube([(-5.0, -30.6, 7.4), (0.4, -29.4, 8.7)] + P[:12], RUN_R, "fb_copper", segs=12, smooth_path=5)
    s.tube(P[11:] + [(1.0, -6.6, -14.4), (-5.5, -4.6, -15.4)], RUN_R, "tt_c3", segs=12, smooth_path=5)                     # and then a green hose

    def cuff(i, w, mat, r=1.5, segs=16, f=0.5):
        a, b = Vector(P[i]), Vector(P[i + 1])
        q = Vector((0, 0, 1)).rotation_difference((b - a).normalized()).to_matrix().to_4x4()
        s.lathe([(RUN_R, -w / 2 - 0.1), (r - 0.12, -w / 2), (r, -w / 2 + 0.15), (r, w / 2 - 0.15), (r - 0.12, w / 2), (RUN_R, w / 2 + 0.1)], a.lerp(b, f), mat, rot=q, segs=segs)
    for i, w, m in ((0, 1.1, "tr_brass"), (3, 1.1, "tr_brass"), (6, 1.1, "tr_brass"), (9, 1.1, "tr_brass"), (13, 0.8, "tr_steel"), (16, 0.8, "tr_steel"), (18, 0.8, "tr_steel"), (21, 0.8, "tr_steel")):
        cuff(i, w, m)
    cuff(11, 2.6, "tr_brass", 1.55, 6, 0.22)                                       # copper goes over into hose
    s.flat_back()

    s.begin("Sponge", 1.4)                                                         # 9 wide, 6 high, 4 out; it wipes with its back
    t = solid_box((0, -4.4, -2.9), (4.0, 4.4, 2.9), 0.7)
    bmesh.ops.subdivide_edges(t, edges=[e for e in t.edges if e.calc_length() > 2.0], cuts=5, use_grid_fill=True)
    for v in t.verts:
        n = noise.noise(v.co * 0.55 + Vector((3, 1, 7)))
        v.co = Vector((max(0.0, v.co.x + 0.28 * n * (v.co.x > 0.5)), v.co.y * (1 + 0.05 * n - 0.03 * math.cos(v.co.z)), v.co.z * (1 + 0.07 * n - 0.07 * math.cos(v.co.y * 0.5))))
    for f in t.faces:
        f.smooth = True
    s.add(t, "fb_sponge")
    for k in range(26):                                                            # its holes
        s.sphere(s.u(0.18, 0.42), (3.98, s.u(-3.7, 3.7), s.u(-2.2, 2.2)), "fb_pore", scale=(0.22, 1.0, s.u(0.7, 1.0)), u=8, v=4)
    for k in range(7):
        s.sphere(s.u(0.5, 0.85), (s.u(0.5, 1.4), -3.9 + 1.3 * k, -2.8 + s.u(-0.2, 0.2)), "fb_foam", scale=(0.6, 1.0, 0.7), u=9, v=6)

    for tag, sd, bub in (("Foam_A", 1, 9), ("Foam_B", 5, 8), ("Foam_C", 9, 10)):
        s.begin(tag, 1.2)
        rng = random.Random(sd)
        balls = [(0.0, 0.0, 1.15)]
        for k in range(bub - 1):
            a, q = 2 * PI * k / (bub - 1) + sd, 0.75 + 0.55 * rng.random()
            balls.append((q * math.cos(a), q * math.sin(a), 0.55 + 0.35 * rng.random()))

        def reach(a, balls):                                                       # how far the outline goes in a direction
            best = 0.4
            for y, z, r_ in balls:
                b = y * math.cos(a) + z * math.sin(a)
                d = r_ * r_ - (y * y + z * z - b * b)
                if d > 0:
                    best = max(best, b + math.sqrt(d))
            return min(2.2, best)

        def blob(u, v, balls=balls):
            a = 2 * PI * u
            y, z = reach(a, balls) * v * math.cos(a), reach(a, balls) * v * math.sin(a)
            h = max(math.sqrt(max(0.0, r_ * r_ - (y - y0) ** 2 - (z - z0) ** 2)) for y0, z0, r_ in balls)
            return (0.0 if v > 0.999 else 0.12 + 1.45 * h), y, z
        s.field(blob, 22, 8, "fb_foam", wrap=True)

    s.begin("LeakBubble", 1.5)
    for y, z, r_, x in ((0.1, 0.0, 1.05, 0.95), (-1.05, 0.55, 0.72, 0.6), (0.95, 0.85, 0.66, 0.55), (0.75, -1.0, 0.75, 0.6), (-0.7, -0.95, 0.62, 0.5), (0.0, 1.35, 0.5, 0.45), (-1.55, -0.3, 0.42, 0.35), (1.6, -0.1, 0.38, 0.3)):
        s.sphere(r_, (x, y, z), "fb_soap", u=14, v=9)
        s.sphere(r_ * 0.2, (x + r_ * 0.82, y - r_ * 0.36, z + r_ * 0.42), "tt_bubble", scale=(0.5, 1, 0.8), u=8, v=5)   # the light in it

    s.begin("TapeRoll", 1.4)
    s.spin([(1.75, 0.05), (3.1, 0.0), (3.2, 0.1), (3.2, 2.5), (3.1, 2.6), (1.75, 2.55)], "tt_tape", segs=34)
    s.spin([(1.55, 0.0), (1.55, 2.6), (1.68, 2.68), (1.82, 2.6), (1.82, 0.0)], "tt_paper", segs=34)
    for r_ in (2.15, 2.5, 2.85):
        s.spin([(r_ - 0.05, 2.55), (r_, 2.64), (r_ + 0.05, 2.56)], "tt_tape", segs=34)
    s.box((2.4, 3.4, 0.12), (1.3, 1.6, 3.18), "tt_tape", rot=(-0.12, 0, 0), bevel=0)
    s.box((2.4, 0.8, 0.12), (1.3, 3.5, 2.75), "tt_tape", rot=(-0.7, 0, 0), bevel=0)

    s.begin("TapeWrap", 1.4)                                                       # round a pipe that runs left and right through the origin
    rows, n = [], 18
    for j in range(17):
        y, end, ring = -2.5 + 5 * j / 16, j in (0, 16), []
        for k in range(n):
            a = 2 * PI * k / n
            w = y + 0.28 * math.sin(a + 1.0) + (0.22 * noise.noise((k * 0.8, j * 0.1, 3)) if end else 0)
            r_ = 1.14 if end else 1.34 + 0.13 * ((y * 0.62 + a / (4 * PI)) % 1.0) + 0.10 * noise.noise((math.cos(a) * 2.2, math.sin(a) * 2.2, y * 1.6))
            ring.append((r_ * math.cos(a), w, r_ * math.sin(a)))
        rows.append(ring)
    s.skin(rows, "tt_tape", caps=True)


# == set C ===================================================================================================================
edge_z = lambda y: -9 + 2.2 * (1 - math.cos(2 * PI * (y + 27) / 18))


def roll(s):
    s.begin("RollBoard", 0.8)
    s.back(-34, 34, -20, 21, -6.0, "fb_navy", 0.45)                                 # the hull behind, with the brackets that take the tanks
    for y in (-18, 18):
        s.box((1.6, 2.6, 28), (-5.0, y, 7), "fb_rust", bevel=0.15)
    s.box((1.2, 68, 2.0), (-5.0, 0, 15.5), "fb_rust", bevel=0.15)
    s.row((-4.4, -31, 15.5), (-4.4, 31, 15.5), 13, 0.5, "fb_rust")
    for y in (-27, -9, 9, 27):
        s.arc([(6.9, -5.6), (6.9, -3.6), (7.5, -3.6), (7.5, -5.6)], 20, 160, "fb_hull", y, -2.1, n=14)       # half hoops
        for f in (-1, 1):
            s.box((0.7, 2.0, 1.6), (-4.6, y + f * 6.8, 0.6), "fb_hull", bevel=0.12)
    ys = [-32.6 + 65.2 * k / 108 for k in range(109)]
    top = lambda y, d: edge_z(y) - d                                               # the wave goes on to the end stops
    for x0, x1, m in ((-2.6, 1.7, "fb_wood"), (1.9, 5.7, "tr_board"), (5.9, 9.4, "fb_wood")):                # three planks on edge, bolted together
        t = bmesh.new()
        R = [[t.verts.new(p) for p in ((x0, y, -20.6), (x0, y, top(y, 0.3)), (x1, y, top(y, 0.3)), (x1, y, -20.6))] for y in ys]
        for A, B in zip(R, R[1:]):
            for k in range(4):
                t.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
        t.faces.new(R[0])
        t.faces.new(R[-1])
        s.add(t, m, pc=lambda v: (v.co.y, v.co.z, v.co.x))
    t = bmesh.new()                                                                # the steel on it; its upper side is the line of the rules
    R = [[t.verts.new(p) for p in ((-1.6, y, top(y, 0.35)), (-1.6, y, top(y, 0.0)), (8.6, y, top(y, 0.0)), (9.6, y, top(y, 0.05)), (9.6, y, top(y, 0.85)), (9.42, y, top(y, 0.85)))] for y in ys]
    for A, B in zip(R, R[1:]):
        for k in range(6):
            t.faces.new((A[k], A[(k + 1) % 6], B[(k + 1) % 6], B[k]))
    t.faces.new(R[0])
    t.faces.new(R[-1])
    s.add(t, "tr_steel")
    for y in (-27, -9, 9, 27):                                                     # where a tank belongs
        s.prism([(y, edge_z(y) - 1.4), (y - 1.5, edge_z(y) - 3.8), (y + 1.5, edge_z(y) - 3.8)], 0.25, "fb_key", loc=(9.45, 0, 0), rot=UPRIGHT)
        s.screw(y - 5.0, -15.4, 9.4, 0.75)
        s.screw(y + 5.0, -15.4, 9.4, 0.75)
    for y in (-18, 0, 18):
        s.box((0.6, 3.2, 11.5), (9.6, y, -13.2), "tr_iron", bevel=0.12)
        for z in (-9.4, -16.4):
            s.hexa(0.7, 9.8, 10.5, "tr_bolt", y, z, turn=s.u(0, 1), bevel=0.08)
    s.box((1.0, 66, 1.6), (9.5, 0, -19.6), "tr_iron", bevel=0.12)
    for f in (-1, 1):                                                              # end stops: their inner side is at 33
        s.box((11.5, 2.0, 20), (3.6, f * 34.2, -8.5), "tr_iron", bevel=0.25)
        s.box((8.0, 0.5, 5.0), (3.6, f * 33.25, -1.6), "tr_black", bevel=0.15)
        s.rivet((9.4, f * 34.2, -0.5), (1, 0, 0), 0.6, "tr_bolt")
    s.flat_back()

    s.begin("RollTank", 1.2, -3.5)                                                 # 7 deep, its middle at x 0
    s.spin([(6.1, 0.0), (6.4, 0.05), (6.5, 0.25), (6.5, 0.7), (6.3, 0.9), (6.3, 3.0), (6.45, 3.2), (6.45, 3.6), (6.3, 3.8), (6.3, 6.1), (6.5, 6.3), (6.5, 6.75), (6.35, 7.0), (6.1, 7.0), (5.95, 6.8), (5.9, 6.2)], "fb_drum", segs=46)
    s.density = 1.3

    def lid(u, v):
        r_, a = 5.95 * v, 2 * PI * u
        y, z = r_ * math.cos(a), r_ * math.sin(a)
        return 6.25 + 0.12 * (0.55 < v < 0.8) - 0.7 * math.exp(-((y - 2.8) ** 2 + (z + 2.8) ** 2) / 2.2), y, z                  # someone hit it
    s.field(lid, 40, 12, "fb_drum", wrap=True)
    s.density = 1.2
    for a, b in ((-5.75, -0.6), (0.6, 5.75)):                                      # the stripe, so that one sees it turn
        s.box((0.14, 1.7, b - a), (6.40, 0, (a + b) / 2), "fb_mark", bevel=0)
    s.spin([(0, 6.55), (0.75, 6.55), (0.85, 6.3)], "fb_mark", segs=16)
    s.spin([(1.45, 6.2), (1.45, 6.7), (1.2, 6.85), (0.95, 6.85), (0.85, 6.6), (0, 6.6)], "tr_brass", -3.3, 1.9, segs=20)
    s.box((0.5, 1.5, 0.35), (6.72, -3.3, 1.9), "tr_brass", rot=(0.6, 0, 0), bevel=0.06)
    s.spin([(0.8, 6.2), (0.8, 6.6), (0.6, 6.72), (0, 6.72)], "tr_seat", 3.4, 2.4, segs=14)
    s.box((0.12, 2.6, 1.5), (6.4, 3.0, -0.6), "tr_plate_b", rot=(0.15, 0, 0), bevel=0.03)
    s.spin([(0, 0.1), (6.2, 0.1)], "fb_hull", segs=30)

    s.begin("RollLatch", 1.3, -3.5)                                                # 15 wide, 9 high; the tank's axis is at 2.0 above its origin
    c = 2.0
    s.arc([(6.62, 2.2), (6.62, 4.8), (6.95, 4.8), (6.95, 2.2)], 0, 180, "tt_strap", 0, c, n=26)
    for e in (2.1, 4.6):
        s.arc([(6.6, e), (6.6, e + 0.3), (7.02, e + 0.3), (7.02, e)], 0, 180, "tr_steel", 0, c, n=26)
    for f in (-1, 1):
        s.box((4.6, 0.8, 2.4), (3.6, f * 7.05, 1.2), "tr_seat", bevel=0.15)
        s.rod(0.45, 1.1, 6.6, "tr_bolt", f * 7.0, 0.8, segs=10)
    for a in (35, 90, 145):                                                        # claws that reach round to the lid
        with s.at((0, 0, c), RX(rad(a - 90))):
            s.box((3.8, 1.6, 0.4), (5.9, 0, 6.72), "tr_steel", bevel=0.1)
            s.box((0.45, 1.6, 1.9), (7.55, 0, 5.95), "tr_steel", bevel=0.1)
            s.rivet((7.75, 0, 6.0), (1, 0, 0), 0.34, "tr_bolt", segs=8)
    s.box((0.8, 5.0, 0.55), (8.2, 0.8, 8.3), "tt_c0", rot=(-0.1, 0, 0), bevel=0.12)                          # the lever that closes it
    s.rod(0.42, 7.3, 8.8, "tr_bolt", -1.4, 8.45, segs=10)


HOLES = ((-17.0, 8.9), (0.0, 19.0), (17.0, 8.9))                                   # studs and what they go into: (right, front)


def jacks(s):
    s.begin("EngineBoard", 0.8)
    s.back(-34, 34, -19, 21, -15.0, "fb_hull", 0.45, amp=0.5, pitch=5.2)
    for f in (-1, 1):
        s.beam((-13.4, f * 32, -18), (-13.4, f * 25, 13), 2.4, 1.6, "fb_rust", up=(1, 0, 0), bevel=0.15)
    # the thrust ring: a round ring seen from its edge, its underside is at 13
    s.lathe([(0, 13.0), (22.6, 13.0), (23.0, 13.2), (23.0, 14.3), (22.2, 14.6), (22.2, 17.4), (23.0, 17.7), (23.0, 18.8), (22.6, 19.0), (0, 19.0)], (0, 0, 0), "fb_navy", segs=60)
    for k in range(15):
        a = rad(-84 + 12 * k)
        s.rivet((22.25 * math.cos(a), 22.25 * math.sin(a), 16.0), (math.cos(a), math.sin(a), 0), 0.62, "tr_iron")
    s.lathe([(22.95, 13.35), (23.14, 13.4), (23.14, 14.1), (22.95, 14.15)], (0, 0, 0), "fb_key", segs=60)
    s.density = 1.1
    for y, x in HOLES:                                                             # the studs
        z1, rows = 13.0, [(1.7, 13.1), (1.7, 12.5), (0.9, 12.45)]
        for k in range(5):
            rows += [(0.72, z1 - 0.7 - 0.42 * k), (0.92, z1 - 0.9 - 0.42 * k)]
        s.lathe(rows + [(0.55, z1 - 2.95), (0, z1 - 3.0)], (x, y, 0), "tr_tool", segs=16)
    s.density = 0.7
    s.box((37, 64, 1.6), (4.0, 0, -19.8), "fb_rust", bevel=0.2)                    # the plate on the ground, its top is at -19
    for y, x in ((-17, 8), (0, 17), (17, 8)):                                      # where each jack stands
        s.box((7.6, 0.4, 0.06), (x, y - 5.1, -18.98), "fb_key", bevel=0)
        s.box((7.6, 0.4, 0.06), (x, y + 5.1, -18.98), "fb_key", bevel=0)
    for y in (-29, -10, 10, 29):
        s.hexa(0.6, 22.4, 23.0, "tr_bolt", y, -19.8, bevel=0.08)
    s.tube([(-14, -31, 6), (-12.6, -24, 3), (-13, -17, 7.5), (-12.8, -13, 13.4)], 0.6, "tr_black", segs=8, smooth_path=4)
    s.tube([(-14, 31, 2), (-12.6, 25, 5), (-13, 18, 3.5), (-12.8, 13, 13.4)], 0.5, "tr_copper", segs=8, smooth_path=4)
    s.flat_back()

    s.begin("EngineBlock", 1.0)                                                    # the flange's upper face is at 0, its axis at x 0
    n, cut = 48, -13.5                                                             # round, but its back is cut off: there is the board
    ring = lambda r, z: [(max(cut, r * math.cos(2 * PI * k / n)), r * math.sin(2 * PI * k / n), z) for k in range(n)]
    s.skin([ring(r, z) for r, z in ((21.6, -3.0), (22.0, -2.7), (22.0, -0.9), (21.7, -0.6))], "fb_cast", caps=True)
    s.skin([ring(r, z) for r, z in ((21.4, -0.65), (21.5, -0.5), (21.5, -0.12), (21.3, 0.0))], "tr_plate_a", caps=True)
    for y, x in HOLES:                                                             # what the studs go into, painted so that one can aim
        s.lathe([(1.35, 0.02), (1.5, 0.1), (2.2, 0.1), (2.35, 0.0)], (x, y, 0), "fb_key", segs=24)
        s.lathe([(0, 0.04), (1.4, 0.04)], (x, y, 0), "tt_dark", segs=20)
        a = math.atan2(y, x)
        a = math.asin(max(-1.0, min(1.0, y / 22.0)))
        with s.at((0, 0, 0), Matrix.Rotation(a, 4, "Z")):
            s.box((0.4, 4.4, 1.7), (22.0, 0, -1.75), "fb_key", bevel=0.1)
            s.box((0.2, 0.7, 1.75), (22.25, 0, -1.75), "tr_black", bevel=0)
    for d in (-72, -36, -24, -12, 12, 24, 36, 72):
        s.rivet((21.98 * math.cos(rad(d)), 21.98 * math.sin(rad(d)), -1.8), (math.cos(rad(d)), math.sin(rad(d)), 0), 0.6, "tr_bolt")
    s.lathe([(9.5, -2.9), (9.6, -3.4), (8.2, -4.0), (6.6, -4.7), (6.2, -5.4), (6.5, -6.2)], (0, 0, 0), "fb_cast", segs=36)
    hammered = lambda r, z, k: r * (1 + 0.012 * math.sin(k * 5.1 + z * 2.3) * math.sin(z * 3.1 + k))
    s.skin([[(hammered(r, z, k) * math.cos(2 * PI * k / 44), hammered(r, z, k) * math.sin(2 * PI * k / 44), z) for k in range(44)] for r, z in
            ((6.4, -5.9), (6.7, -6.6), (7.3, -7.4), (8.0, -8.2), (8.9, -9.1), (9.7, -10.0), (10.6, -11.1), (11.4, -12.2), (12.0, -13.2), (12.5, -14.2), (12.9, -14.9))], "fb_bell")
    s.lathe([(12.75, -14.35), (13.0, -14.5), (13.0, -14.95), (12.5, -15.0), (12.0, -14.6), (9.0, -11.0), (0, -9.5)], (0, 0, 0), "tr_brass", segs=44)
    for r_, z in ((8.15, -8.2), (10.6, -11.0)):
        s.lathe([(r_ - 0.1, z + 0.3), (r_ + 0.25, z), (r_ + 0.1, z - 0.4)], (0, 0, 0), "tr_iron", segs=44)
    for f in (-1, 1):
        s.tube([(9.0, f * 11.5, -2.8), (9.4, f * 11.2, -4.6), (8.0, f * 8.6, -6.4), (5.2, f * 5.4, -6.4)], 0.6, "tr_copper", segs=9, smooth_path=4)
        s.cyl(1.05, 0.7, (9.0, f * 11.5, -3.2), "tr_brass", segs=6, bevel=0.1)

    # the jack: an own upright axis at x 0
    s.begin("Jack", 1.3)
    s.box((6.4, 9.0, 0.9), (0, 0, 0.45), "fb_nose", bevel=0.2)
    s.lathe([(2.9, 0.8), (2.75, 1.4), (2.1, 3.4), (1.75, 5.2), (1.75, 5.6), (2.15, 5.8), (2.25, 6.0), (2.25, 6.8), (2.1, 7.0), (0.95, 7.0), (0.9, 6.4), (0, 6.4)], (0, 0, 0), "fb_nose", segs=26)
    for a in range(4):
        d = PI / 2 * a + PI / 4
        s.beam((2.5 * math.cos(d), 3.1 * math.sin(d), 0.9), (1.6 * math.cos(d), 1.7 * math.sin(d), 4.8), 0.5, 0.9, "fb_nose", up=(math.cos(d), math.sin(d), 0.3), bevel=0.08)
    s.lathe([(2.2, 6.05), (2.42, 6.1), (2.42, 6.7), (2.2, 6.75)], (0, 0, 0), "tr_brass", segs=26)
    for f in (-1, 1):
        s.cyl(0.55, 0.5, (2.0, f * 3.6, 1.1), "tr_bolt", segs=6, bevel=0.06)

    s.begin("JackScrew", 1.0)                                                      # 10 long
    rows = [(0, 0.0), (0.66, 0.0)]
    for k in range(20):
        rows += [(0.66, 0.05 + 0.5 * k), (0.9, 0.2 + 0.5 * k), (0.9, 0.34 + 0.5 * k)]
    s.lathe(rows + [(0.66, 10.0), (0, 10.0)], (0, 0, 0), "tr_tool", segs=14)

    s.begin("JackHead", 1.4)
    s.lathe([(0, 0), (1.5, 0.0), (1.65, 0.15), (1.65, 1.1), (1.4, 1.3), (1.4, 1.5), (2.3, 1.75), (2.45, 1.9), (2.45, 2.4), (2.2, 2.5), (0, 2.3)], (0, 0, 0), "tr_seat", segs=24)
    for k in range(6):
        a = 2 * PI * k / 6
        s.box((0.7, 0.5, 0.3), (1.95 * math.cos(a), 1.95 * math.sin(a), 2.5), "tr_seat", rot=(0, 0, a), bevel=0.06)
    s.tube([(1.2, 0, 0.65), (3.4, 0.0, 0.65), (4.5, 0.6, 0.62), (5.0, 2.0, 0.5), (5.0, 6.6, 0.4)], 0.42, "tr_tool", segs=9, smooth_path=4)   # the crank: out, then to the right
    s.lathe([(0, 0), (0.75, 0.0), (0.92, 0.2), (0.82, 1.4), (0.95, 2.6), (0.7, 2.9), (0, 2.9)], (5.0, 6.1, 0.4), "tt_c0", rot=Matrix.Rotation(-PI / 2, 4, "X"), segs=14)


def tune(s):
    s.begin("TvBoard", 0.9)
    sy, sz, z0 = 20.0, 11.0, 5.0

    def rounded(hy, hz, r_, n=5):
        out = []
        for cy, cz, a0 in ((hy - r_, hz - r_, 0), (-hy + r_, hz - r_, 90), (-hy + r_, -hz + r_, 180), (hy - r_, -hz + r_, 270)):
            out += [(cy + r_ * math.cos(rad(a0 + 90 * k / n)), cz + r_ * math.sin(rad(a0 + 90 * k / n))) for k in range(n + 1)]
        return out

    def bezel(sections, mat):                                                      # rows of (half width, half height, radius, x)
        s.skin([[(x, y, z0 + z) for y, z in rounded(hy, hz, r_)] for hy, hz, r_, x in sections], mat)

    def glass(u, v):
        y, z = (2 * u - 1), (2 * v - 1)
        return -0.75 * (0.5 * y ** 4 + 0.5 * z ** 4), y * 20.6, z0 + z * 11.6
    s.field(glass, 20, 12, "fb_screen")
    bezel([(sy + 0.7, sz + 0.7, 3.0, -1.4), (sy, sz, 2.6, 0.2), (sy + 0.1, sz + 0.1, 2.7, 0.5), (sy + 0.75, sz + 0.55, 3.0, 2.7), (sy + 0.9, sz + 0.7, 3.1, 2.9)], "tr_black")
    bezel([(sy + 0.8, sz + 0.6, 3.1, 2.4), (sy + 0.85, sz + 0.65, 3.1, 3.05), (sy + 1.1, sz + 0.85, 3.2, 3.2), (sy + 1.5, sz + 1.15, 3.2, 3.05), (sy + 1.55, sz + 1.2, 3.2, 2.4)], "tr_brass")
    bezel([(sy + 1.5, sz + 1.1, 3.2, 2.45), (sy + 1.6, sz + 1.25, 0.2, 2.45)], "fb_case")
    for f in (-1, 1):                                                              # the television's wooden case
        s.box((9, 4.2, 26.6), (-1.9, f * 23.1, z0 + 0.4), "fb_case", bevel=0.4, segs=2)
    s.box((9, 50.4, 3.7), (-1.9, 0, 18.75), "fb_case", bevel=0.4, segs=2)
    s.box((9, 50.4, 2.4), (-1.9, 0, -7.9), "fb_case", bevel=0.4, segs=2)
    for y in (-6.0, 0.0, 6.0):                                                     # the seats of the lamps
        s.spin([(1.5, 2.5), (1.5, 2.65), (1.35, 2.8), (0, 2.8)], "tr_black", y, 18.5, segs=20)
    for y in (-16, 16):                                                            # louvres for its sound
        for k in range(5):
            s.box((0.1, 6.4, 0.24), (2.62, y, 17.7 + 0.42 * k), "tt_dark", bevel=0)
    # the panel of the helm with its three seats
    s.box((3.0, 66, 11.6), (0.5, 0, -15.0), "tt_box", bevel=0.35, segs=2)
    for y in (-18.0, 0.0, 18.0):
        s.spin([(4.9, 1.95), (4.9, 2.15), (4.75, 2.3), (0, 2.3)], "tt_grey", y, -14, segs=36)
        for k in range(11):                                                        # strokes round it, the one at the top is long
            up_ = k == 5
            with s.at((2.32, y, -14), RX(rad(-150 + 30 * k))):
                s.box((0.10, 0.45 if up_ else 0.26, 1.0 if up_ else 0.7), (0, 0, 4.2), "fb_key" if up_ else "tt_c4", bevel=0)
        s.rod(0.7, 2.2, 3.0, "tr_tool", y, -14, segs=12)
    for y in (-31.5, -9, 9, 31.5):
        for z in (-10.6, -19.4):
            s.screw(y, z, 2.0, 0.5)
    for y in (-27.6, 27.6):
        for k in range(4):
            s.box((0.14, 4.2, 0.45), (2.02, y, -16.6 + 1.5 * k), "tt_dark", bevel=0)
    # left: the green chip in its socket
    s.box((1.0, 7.6, 15.0), (0.5, -30.0, 6.0), "fb_pcb", bevel=0.08)
    for k in range(4):
        s.spin([(0.62, 0), (0.62, 0.06), (0.3, 0.06)], "tr_brass", -30 + (3.0 if k % 2 else -3.0), 6 + (6.6 if k > 1 else -6.6), x=1.0, segs=10)
    s.box((0.7, 4.6, 5.2), (1.3, -30.0, 7.4), "tr_black", bevel=0.12)
    s.box((0.5, 3.4, 4.0), (1.8, -30.0, 7.4), "tt_c3", bevel=0.1)
    s.box((0.08, 1.2, 0.5), (2.08, -30.0, 8.6), "tr_brass", bevel=0)
    for k in range(5):
        for f in (-1, 1):
            s.box((0.35, 0.9, 0.34), (1.2, -30.0 + f * 2.6, 5.6 + 0.9 * k), "tr_brass", bevel=0)
    for y, z, h, m in ((-32.2, 1.0, 2.0, "tt_c1"), (-30.6, 0.8, 1.6, "tr_yellow"), (-28.4, 1.2, 2.2, "tt_c1")):
        s.spin([(0.62, 1.0), (0.62, 1.0 + h * 0.7), (0.5, 1.1 + h * 0.75), (0, 1.1 + h * 0.75)], m, y, z, segs=12)
    for z in (11.8, 12.6, 3.4):
        s.box((0.06, 6.0, 0.22), (1.02, -30.0, z), "tr_brass", bevel=0)
    # wires from it into the set and the panel
    for P, m in (([(1.6, -27.6, 9.6), (3.2, -25.6, 10.4), (3.4, -24.0, 12.6), (2.4, -23.6, 15.6)], "tt_c0"), ([(1.4, -28.6, -0.6), (3.0, -28.2, -3.6), (3.0, -26.6, -7.0), (2.2, -26.0, -9.8)], "tt_c2"),
                 ([(1.4, -31.0, -0.8), (3.2, -31.4, -4.0), (2.9, -30.2, -7.4), (2.2, -29.6, -9.8)], "tt_c1")):
        s.tube(P, 0.32, m, segs=7, smooth_path=5)
    # right: a clock and three caps of the helm
    s.box((1.4, 7.6, 15.0), (0.4, 30.0, 6.0), "tt_box", bevel=0.2)
    s.spin([(3.3, 1.0), (3.3, 1.9), (3.05, 2.2), (2.75, 2.2), (2.7, 1.7)], "tr_brass", 30.0, 8.8, segs=30)
    s.spin([(0, 1.6), (2.75, 1.6)], "tt_dial", 30.0, 8.8, segs=26)
    for k in range(9):
        with s.at((1.66, 30.0, 8.8), RX(rad(-120 + 30 * k))):
            s.box((0.05, 0.16, 0.5), (0, 0, 2.15), "tr_black", bevel=0)
    s.prism([(-0.2, -0.5), (0.2, -0.5), (0, 2.1)], 0.1, "tr_needle", loc=(1.75, 30.0, 8.8), rot=RX(-0.7) @ UPRIGHT)
    for y, m in ((28.2, "tt_c0"), (30.0, "tt_c2"), (31.8, "tt_c3")):
        s.spin([(0.8, 1.05), (0.8, 1.4), (0.6, 1.5), (0.6, 2.0), (0.45, 2.15), (0, 2.15)], m, y, 2.2, segs=14)
    s.tube([(1.2, 30, 0.0), (3.0, 30.4, -3.0), (2.8, 29.0, -7.0), (2.2, 28.6, -9.8)], 0.36, "tr_black", segs=7, smooth_path=5)
    s.flat_back()

    s.begin("TvKnob", 1.6)                                                         # its back sits on the seat, its line points up
    n, R = 48, []
    for r_, x, rib in ((3.3, 0.1, 0), (3.4, 0.3, 0), (3.4, 0.8, 0), (3.1, 1.05, 0.0), (2.95, 1.2, 0.14), (2.75, 3.7, 0.14), (2.5, 4.1, 0.05), (2.2, 4.2, 0), (1.9, 4.05, 0), (0.01, 4.05, 0)):
        R.append([(x, (r_ + (rib if k % 4 < 2 else -rib)) * math.cos(2 * PI * k / n), (r_ + (rib if k % 4 < 2 else -rib)) * math.sin(2 * PI * k / n)) for k in range(n)])
    s.skin(R, "fb_bakelite")
    s.box((0.14, 0.62, 2.3), (4.18, 0, 1.55), "tt_c4", bevel=0)
    s.box((3.0, 0.62, 0.2), (2.5, 0, 2.97), "tt_c4", rot=(0, 0.08, 0), bevel=0)
    s.box((0.7, 0.62, 0.2), (0.6, 0, 3.36), "tt_c4", bevel=0)
    s.spin([(1.0, 4.05), (0.9, 4.25), (0, 4.3)], "tr_brass", segs=18)

    s.begin("TvTick", 1.0)
    s.box((0.5, 0.7, 0.7), (0.25, 0, 0), "fb_pale", bevel=0.1)
    s.begin("TvLamp", 1.6)
    s.spin([(1.1, 0), (1.1, 0.35), (0.95, 0.5), (0.8, 0.5)], "tr_brass", segs=20)
    s.spin([(0.82, 0.4), (0.78, 0.75), (0.5, 1.15), (0, 1.3)], "fb_pale", segs=18)


PX = 5.0                                                                           # nozzle, cans and line are 5 in front of the board


def puff(s):
    s.begin("PuffBoard", 0.8)
    s.back(-34, 34, -19, 21, -5.0, "fb_hull", 0.5, amp=0.45, pitch=5.6)            # a blast screen of dead tin
    for z in (-17.5, 19.4):
        s.box((1.4, 68, 2.0), (-4.0, 0, z), "fb_rust", bevel=0.15)
        s.row((-3.3, -31, z), (-3.3, 31, z), 9, 0.5, "fb_rust")
    s.box((14, 68, 1.6), (2.0, 0, -20.0), "fb_wood", bevel=0.25)
    for y in (-5.2, 32.4):                                                         # poles and the line for the cans
        s.lathe([(0.85, -19.2), (0.8, 18.4), (0.5, 18.9), (0, 19.0)], (PX - 2.2, y, 0), "tr_board", segs=12)
        s.lathe([(0.8, 16.3), (1.25, 16.5), (1.25, 17.5), (0.8, 17.7)], (PX - 2.2, y, 0), "fb_rope", segs=12)
        s.lathe([(2.6, -19.2), (2.6, -18.6), (1.2, -18.0), (0.85, -16.8)], (PX - 2.2, y, 0), "tr_iron", segs=16)
        s.rod(0.4, PX - 2.2, PX + 0.6, "tr_iron", y, 17.0, segs=10)
    s.twist((PX, -5.4, 17.0), (PX, 32.6, 17.0), 0.36, "fb_rope", 11, segs=8, step=6)
    # the stand: a foot, a post and a fork that holds the nozzle at (-24, -10)
    s.box((9, 13, 1.2), (PX, -25.5, -18.6), "tr_iron", bevel=0.2)
    for f in (-1, 1):
        s.cyl(0.7, 0.7, (PX + 3.2, -25.5 + f * 5.2, -17.8), "tr_bolt", segs=6, bevel=0.08)
        s.beam((PX, -25.5 + f * 5.4, -18.0), (PX, -25.5 + f * 1.2, -14.4), 1.2, 0.9, "tr_iron", up=(1, 0, 0), bevel=0.1)
        s.prism([(-25.8, -15.4), (-22.9, -15.4), (-22.4, -10.0), (-22.8, -8.8), (-24.0, -8.2), (-25.2, -8.8), (-25.6, -10.0)], 0.7, "tr_seat", loc=(PX + f * 3.5, 0, 0), rot=UPRIGHT, bevel=0.12)
    s.box((2.6, 2.8, 3.6), (PX, -24.6, -16.6), "tr_iron", bevel=0.25)
    s.box((7.6, 3.2, 0.9), (PX, -24.4, -15.2), "tr_seat", bevel=0.15)
    s.hexa(1.1, PX + 3.8, PX + 4.7, "tr_brass", -24.0, -10.0, bevel=0.12)
    for k in range(7):                                                             # how it is aimed: strokes on a quadrant
        a = rad(-5 + 15 * k)
        s.box((0.2, 1.4 if k % 3 == 0 else 0.9, 0.3), (-4.55, -24 + 15.5 * math.cos(a), -10 + 15.5 * math.sin(a)), "fb_key", rot=(a, 0, 0), bevel=0)
    # the lorry battery and its leads
    s.box((8.0, 14, 6.6), (3.0, 4.0, -15.9), "tr_black", bevel=0.4, segs=2)
    s.box((8.4, 14.4, 1.0), (3.0, 4.0, -12.9), "tt_box", bevel=0.25)
    s.box((8.6, 0.9, 6.2), (3.0, 4.0, -16.0), "tr_iron", bevel=0.12)
    for k in range(6):
        s.cyl(0.62, 0.4, (1.4, -1.4 + 2.15 * k, -12.3), "tr_yellow", segs=10, bevel=0.06)
    for y, m in ((-0.9, "tt_c0"), (8.9, "tr_black")):
        s.lathe([(0.75, -12.45), (0.65, -11.2), (0, -11.15)], (4.8, y, 0), "tr_steel", segs=12)
        for f in (-1, 1):                                                          # a clip
            s.box((0.5, 3.2, 0.7), (4.8 + f * 0.75, y - 0.6, -11.1), "tr_brass", rot=(-0.25, 0, f * 0.12), bevel=0.1)
        s.box((1.8, 2.4, 1.0), (4.8, y - 2.6, -10.6), m, rot=(-0.25, 0, 0), bevel=0.25)
    s.tube([(4.8, -3.8, -10.3), (6.4, -7.5, -11.0), (7.4, -11.5, -15.6), (7.0, -15.0, -17.2), (6.0, -18.4, -16.4), (5.0, -22.6, -15.6)], 0.55, "tt_c0", segs=9, smooth_path=5)
    s.tube([(4.8, 5.2, -10.3), (8.0, 1.8, -11.0), (9.0, -4.0, -15.8), (8.8, -11.0, -18.0), (8.0, -17.0, -17.4), (6.4, -23.0, -16.2)], 0.55, "tr_black", segs=9, smooth_path=5)
    s.flat_back()

    s.begin("PuffNozzle", 1.3)                                                     # its axis goes from the pivot to the right
    q = Matrix.Rotation(-PI / 2, 4, "X")                                           # an upright axis comes to lie to the right
    s.lathe([(0, -1.6), (1.6, -1.6), (2.0, -1.3), (2.15, -0.8), (2.15, 2.6), (2.0, 3.0), (1.55, 3.2)], (0, 0, 0), "tr_seat", rot=q, segs=24)
    s.lathe([(1.5, 3.0), (2.0, 3.3), (2.05, 4.2), (1.8, 4.6)], (0, 0, 0), "tr_brass", rot=q, segs=6)
    s.lathe([(1.7, 4.4), (2.2, 5.0), (3.0, 7.2), (3.3, 8.0), (3.45, 8.0), (3.45, 8.5), (3.35, 8.6), (4.0, 11.0), (4.35, 12.4), (4.6, 12.7), (4.6, 13.0), (4.35, 13.0), (4.1, 12.5), (3.0, 8.0), (1.6, 5.2), (0, 5.2)], (0, 0, 0), "tr_yellow", rot=q, segs=30)
    s.lathe([(4.42, 12.3), (4.72, 12.45), (4.72, 12.95), (4.3, 13.0)], (0, 0, 0), "fb_edge", rot=q, segs=30)
    s.lathe([(0, 5.3), (1.75, 5.35), (2.9, 7.9)], (0, 0, 0), "tt_dark", rot=q, segs=24)
    s.rod(0.95, -3.1, 3.1, "tr_tool", 0, 0, segs=14)
    s.tube([(0, -1.4, 0), (0, -3.4, 0.4), (0.5, -5.0, 2.0), (0.8, -6.4, 2.6)], 0.6, "tr_steel", segs=9, smooth_path=4)
    s.tube([(0.65, -5.4, 2.3), (0.85, -7.2, 2.9), (0.95, -8.6, 3.1)], 0.9, "tt_c0", segs=11, smooth_path=2)                    # a grip behind to turn it by
    for k in range(5):
        a = rad(-60 + 30 * k)
        s.rivet((3.42 * math.cos(a), 8.25, 3.42 * math.sin(a)), (math.cos(a), 0, math.sin(a)), 0.3, "tr_bolt", segs=7)
    s.seam([(2.45, 5.8, 0.6), (3.15, 7.8, 0.7)], 0.2)

    s.begin("PuffCan", 1.4)                                                        # hangs on 8 cm of string from the origin
    s.tube([(0, 0, 0.35), (0, 0.05, -4.0), (0, 0, -6.6)], 0.14, "fb_rope", segs=5)
    s.tube(circle(0.42, 10, 0, 0, 0.1), 0.14, "fb_rope", segs=5, closed=True)
    s.tube([(0, -2.4, -8.7), (0, -1.6, -7.4), (0, 0, -6.5), (0, 1.6, -7.4), (0, 2.4, -8.7)], 0.12, "tr_steel", segs=5, smooth_path=3)
    rows, n = [], 24
    for r_, z in ((2.2, -8.35), (2.5, -8.05), (2.5, -8.35), (2.38, -8.5), (2.38, -9.8), (2.48, -10.0), (2.38, -10.2), (2.38, -11.4), (2.48, -11.6), (2.38, -11.8), (2.38, -13.0), (2.48, -13.2), (2.38, -13.4), (2.38, -14.6), (2.5, -14.8), (2.5, -15.05), (2.2, -15.05), (0.01, -14.8)):
        ring = []
        for k in range(n):
            a = 2 * PI * k / n
            d = 1 - 0.20 * max(0.0, math.cos(a - 0.6)) ** 6 * max(0.0, math.sin(PI * (z + 15) / 7.0)) - 0.10 * max(0.0, math.cos(a + 1.2)) ** 8 * max(0.0, math.sin(PI * (z + 14) / 7.0))
            ring.append((r_ * d * math.cos(a), r_ * d * math.sin(a), z))
        rows.append(ring)
    s.skin(rows, "fb_edge")
    s.lathe([(0, -9.0), (2.3, -9.0)], (0, 0, 0), "tt_dark", segs=20)

    s.begin("PuffRing", 1.0)                                                       # its axis is y: it flies sideways
    s.tube([(2.5 * math.cos(2 * PI * k / 20), 0, 2.5 * math.sin(2 * PI * k / 20)) for k in range(20)], 0.78, "fb_pale", segs=9, closed=True)
    for k in range(11):                                                            # lumps, so that it is smoke
        a = 2 * PI * k / 11 + s.u(-0.15, 0.15)
        s.sphere(s.u(0.74, 0.92), (2.5 * math.cos(a), s.u(-0.12, 0.12), 2.5 * math.sin(a)), "fb_pale", u=8, v=6)


# == pictures: a moment of each game as the player sees it ===================================================================
M = lambda n: "SM_Fit_" + n
SC = lambda x, y, z: Matrix.Diagonal((x, y, z, 1))


def at(n, y=0.0, z=0.0, x=0.0, turn=0.0, scale=(1, 1, 1), front=None):
    """turn: against the clock as the player sees it"""
    return M(n), MV(x + (FRONT.get(n, 0.0) if front is None else front), y, z) @ RX(rad(turn)) @ SC(*scale)


def look(obs, name, spots):
    shown = place(obs, spots)
    picture(name, (66, 0, 0), (0, 0, 0), 54.5, (1120, 692))
    clear(shown)


def pictures_a(obs):
    d = -3.0
    look(obs, "01_spring", [at("LegBoard"), at("LegRod", 0, d), at("LegSpring", 0, 19.5, scale=(1, 1, (19.5 - 10 - d) / 20)), at("LegPin", 0, 0, 9)])
    look(obs, "02_blister", [at("TailSheet"), at("Blister", 7, 1), at("Gate", 0, 14.8), at("Gate", 28.0, 0, turn=-90)])
    tilt = 1.6
    sp = [at("SillBoard"), at("SillBeam", 0, 2.6, turn=tilt), at("LevelBubble", 2.6, 3.0, turn=tilt)]
    for f in (-1, 1):
        sp += [at("WedgeL", f * 17, -17, scale=(1, -f, 1.4)), at("SillPost", f * 17, -17 + 4.6)]
    look(obs, "03_wedge", sp)
    w = 30.5
    look(obs, "04_stretch", [at("HullBoard"), at("HullSheet", -29, 0, scale=(1, w / 10, 1)), at("HullCurl", -29 + w + 2.0, 0), at("HullHook", -15, 0), at("HullHook", -1, 0)])


def pictures_b(obs):
    look(obs, "05_lower", [at("NoseBoard"), at("NoseRing1", 0, -15), at("NoseRing2", 4.0, -1, turn=-4), at("NoseHook", 4.4, 7.6), at("NoseRope", 4.4, 15.2, scale=(1, 1, 0.45))])
    look(obs, "05_lower_done", [at("NoseBoard"), at("NoseRing1", 0, -15), at("NoseRing2", 0, -7), at("NoseRing3", 0, 1)])
    look(obs, "06_porthole", [at("PortBoard"), at("PortGlass", -20, 0), at("PortGlass", 0, 0, 2.5, turn=-35)])
    g = {(0, 1): ("Straight", 0), (1, 1): ("Elbow", 0), (1, 0): ("Elbow", 180), (2, 0): ("Straight", 0), (3, 0): ("Elbow", 270), (3, 1): ("Tee", 180), (4, 1): ("Straight", 0), (0, 2): ("Elbow", 90), (2, 2): ("Tee", 0),
         (4, 2): ("Straight", 90), (0, 0): ("Elbow", 270), (2, 1): ("Straight", 90), (4, 0): ("Tee", 90), (3, 2): ("Elbow", 0), (1, 2): ("Straight", 0)}
    sp = [at("PipeBoard")]
    for (i, j), (k, a) in g.items():
        for n in ("Pipe",) + (("PipeFuel_",) if (i, j) in ((0, 1), (1, 1), (1, 0), (2, 0)) else ()):
            sp.append(at(n + k, (i - 2) * CELL, (j - 1) * CELL, turn=a))
    look(obs, "07_pipes", sp)
    sp = [at("OxyBoard"), at("Sponge", 7, 4.5), at("TapeRoll", 27, -13), at("TapeWrap", -17, 10.5, turn=-10), at("LeakBubble", -1, -9)]
    for k in range(14):
        y, z = RUN[(k * 5) % 12]
        sp.append(at("Foam_" + "ABC"[k % 3], y + 1.8 * math.sin(k * 2.1), z + 1.2 * math.cos(k * 3.3), turn=40 * k))
    look(obs, "08_leak", sp)
    look(obs, "08_leak_bare", [at("OxyBoard")])


def pictures_c(obs):
    look(obs, "09_roll", [at("RollBoard"), at("RollTank", -27, -2.06, turn=20), at("RollLatch", -27, -4.06), at("RollTank", 2.5, 1.9, turn=-50)])
    z, sp = 0.0, [at("EngineBoard")]
    sp.append(at("EngineBlock", 0, z, turn=2.0))
    for y, x in ((-17.0, 8.0), (0.0, 17.0), (17.0, 8.0)):
        u = z - 3.0 + y * math.tan(rad(2.0)) - 2.6
        sp += [at("Jack", y, -19, front=x), at("JackScrew", y, -13, front=x, scale=(1, 1, max(0.2, (u + 13) / 10))), at("JackHead", y, u, front=x)]
    look(obs, "10_jacks", sp)
    sp = [at("TvBoard"), at("TvKnob", -18, -14, turn=30), at("TvKnob", 18, -14, turn=-50)] + [at("TvLamp", y, 18.5) for y in (-6, 0, 6)]
    for k in range(48):
        y = -18.8 + 0.8 * k
        sp += [at("TvTick", y, 5 + 6 * math.sin(y * 0.5))] + ([at("TvTick", y, 5 + 4 * math.sin(y * 0.36 + 1))] if k % 2 else [])
    look(obs, "11_tune", sp)
    sp = [at("PuffBoard"), at("PuffNozzle", -24, -10, turn=32)]
    sp += [at("PuffCan", y, 17.0, turn=a) for y, a in ((2, 0), (11, 14), (20, -8), (28, 0))]
    look(obs, "12_puff", sp + [at("PuffRing", -7, 0.6, turn=32), at("PuffRing", 1.0, 5.6, turn=32, scale=(1.3, 1.3, 1.3))])


SETS = {"a": ((leg, blister, wedge, stretch), pictures_a, 2161), "b": ((lower, porthole, pipes, leak), pictures_b, 2162), "c": ((roll, jacks, tune, puff), pictures_c, 2163)}

if __name__ == "__main__":
    names_, q_ = args()
    for key in [k for k in SETS if k in names_] or list(SETS):
        build, pics, seed = SETS[key]
        s = Fit(key.upper(), seed)
        for f in build:
            f(s)
        s.bake(int(4096 * q_), samples=16)
        if q_ >= 1.0:                                                              # colour stays at 4096, the two others are enough at half of it
            for im in list(bpy.data.images):
                if im.name.endswith(("_N", "_ORM")) and im.size[0] > 2048:
                    im.scale(2048, 2048)
                    im.save()
        obs = {M(t): s.export(M(t), [(t, None)], show=False) for t in list(s.tags)}
        for n, o in obs.items():
            c = [[f(v.co[i] for v in o.data.vertices) * 100 for f in (min, max)] for i in range(3)]
            print("[G216] %-24s x %6.2f..%6.2f right %6.2f..%6.2f up %6.2f..%6.2f tris %d" % (n, *c[0], *c[1], *c[2], sum(len(p.vertices) - 2 for p in o.data.polygons)))
        print("[G216] set %s: %d meshes, %d triangles" % (key, len(obs), sum(len(p.vertices) - 2 for o in obs.values() for p in o.data.polygons)))
        if "nopics" not in names_:
            pics(obs)
