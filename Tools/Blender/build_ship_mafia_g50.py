"""
G-50: "Mafia" - black lacquer motor yacht of the 1930s. The first half holds the parts that the Stoner and Drunkard scripts borrow.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_ship_mafia_g50.py -- [pictures: all | none | names...] [fast]

Plan (metres in the frame, waterline 0.75):
  x -8.3 .. 8.6, half beam 3.05    main deck and salon floor 1.45    ceiling 3.87    upper deck 4.03    wheelhouse ceiling 6.43
  opening x 3.10 .. 4.60 on both sides, foredeck -> salon (x -3.4 .. 2.4, front door, aft door to port) -> aft deck -> stairs -> upper deck, wheelhouse
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_kit_g50 import *  # noqa: E402,F403
from ship_kit_g50 import lerp, table  # noqa: E402

LACQ, MAHO, DARKW, OAK = lin("#1A1A1F", 1.2), lin("#8A3A1E", 1.35), lin("#43201A", 1.3), lin("#B98A5A", 1.3)
BURG, CREAM, GOLD, CHROME = lin("#7A1424", 1.3), lin("#E6DABD", 1.2), lin("#E8B450", 1.25), (0.92, 0.94, 0.96)
IRON, FELT, PAPER, LEAF = lin("#4A4644", 1.2), lin("#1F7048", 1.25), lin("#E9E0C8", 1.2), lin("#3F7A35", 1.25)
TAU = 2 * math.pi


def shade(t, k):
    return tuple(min(1.0, q * k) for q in t)


# ================================================================ parts for all three ships
class At:
    """Things built round their own point c, turned by yaw degrees."""
    def __init__(self, k, c, yaw=0.0, rot=None):
        self.k, self.c = k, V(c)
        self.R = Matrix.Rotation(math.radians(yaw), 3, "Z") if rot is None else rot

    def p(self, q):
        return self.c + self.R @ V(q)

    def m(self, rot):
        return self.R if rot is None else self.R @ (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix())

    def box(self, c, s, slot=PAINT, tint=W1, rot=None, bevel=0.008, **kw):
        self.k.box(self.p(c), s, slot, tint, rot=self.m(rot), bevel=bevel, **kw)

    def cushion(self, c, s, slot=FABRIC, tint=W1, rot=None, seg=4, **kw):
        self.k.cushion(self.p(c), s, slot, tint, rot=self.m(rot), seg=seg, **kw)

    def lathe(self, prof, c, slot, tint=W1, seg=12, rot=None):
        self.k.lathe(prof, self.p(c), slot, tint, seg, self.m(rot))

    def ball(self, c, r, slot, tint=W1, seg=8, squash=1.0):
        self.k.ball(self.p(c), r, slot, tint, seg, squash)

    def pipe(self, pts, r, slot=BRASS, tint=W1, seg=6, **kw):
        self.k.pipe([self.p(q) for q in pts], r, slot, tint, seg, **kw)

    def rod(self, pts, r, slot=BRASS, tint=W1, seg=6):
        self.pipe(pts, r, slot, tint, seg, caps=True)

    def ring(self, c, r, t, slot=BRASS, tint=W1, seg=16, sides=6, axis="z", arc=None):
        a = (lambda s, q: (s, q, 0)) if axis == "z" else (lambda s, q: (0, s, q)) if axis == "x" else (lambda s, q: (s, 0, q))
        c = V(c)
        n = seg if arc is None else seg + 1
        a0, a1 = arc or (0, TAU)
        P = [c + V(a(r * math.cos(lerp(a0, a1, i / seg)), r * math.sin(lerp(a0, a1, i / seg)))) for i in range(n)]
        self.pipe(P, t, slot, tint, sides, closed=arc is None)

    def disc(self, c, rx, ry, slot, tint=W1, n=(0, 0, 1), seg=14, up=None):
        n, c = V(n).normalized(), V(c)
        u = (V(up) if up else (V((0, 0, 1)) if abs(n.z) < 0.9 else V((0, 1, 0))))
        w = u.cross(n).normalized()
        u = n.cross(w)
        P = [c + w * rx * math.cos(TAU * i / seg) + u * ry * math.sin(TAU * i / seg) for i in range(seg)]
        self.k.poly([self.p(q) for q in P], slot, tint, self.R @ n, [(rx * math.cos(TAU * i / seg), ry * math.sin(TAU * i / seg)) for i in range(seg)], off=self.k.some())

    def flat(self, pts, slot, tint=W1, n=(0, 0, 1)):
        self.k.poly([self.p(q) for q in pts], slot, tint, self.R @ V(n), off=self.k.some())

    def text(self, body, size, c, slot=PAINT, tint=W1, right=(1, 0, 0), up=(0, 0, 1), deep=0.004, thick=0.0):
        r, u = V(right), V(up)
        self.k.text(body, size, self.p(c), self.R @ r, self.R @ u, self.R @ r.cross(u), deep, slot, tint, thick)

    def at(self, c, yaw=0.0):
        return At(self.k, self.p(c), rot=self.R @ Matrix.Rotation(math.radians(yaw), 3, "Z"))


def strip(k, pts, w, h, slot, tint, up=0.0, faces="tbio"):
    """Rectangular moulding along pts (its lower middle line), w wide sideways, h high. The grain follows it."""
    P = [V(p) for p in pts]
    P = [p for i, p in enumerate(P) if i == 0 or (p - P[i - 1]).length > 1e-4]
    side = []
    for i in range(len(P)):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        side.append(V((-d.y, d.x, 0)).normalized() * w / 2)
    run, off = 0.0, k.some()
    for i in range(len(P) - 1):
        a, b, s, t = P[i], P[i + 1], side[i], side[i + 1]
        L, z = (b - a).length, V((0, 0, h))
        u = [(run, 0), (run + L, 0), (run + L, w), (run, w)]
        g = [(run, 0), (run + L, 0), (run + L, h), (run, h)]
        if "t" in faces:
            k.poly([a - s + z, b - t + z, b + t + z, a + s + z], slot, tint, (0, 0, 1), u, off=off)
        if "b" in faces:
            k.poly([a - s, b - t, b + t, a + s], slot, tint, (0, 0, -1), u, off=off)
        k.poly([a - s, b - t, b - t + z, a - s + z], slot, tint, -s, g, off=off)
        k.poly([a + s, b + t, b + t + z, a + s + z], slot, tint, s, g, off=off)
        run += L
    for p, s, q in ((P[0], side[0], P[0] - P[1]), (P[-1], side[-1], P[-1] - P[-2])):
        k.poly([p - s, p + s, p + s + V((0, 0, h)), p - s + V((0, 0, h))], slot, tint, q, off=off)


def shell(k, stations, bands, zdeck, gaps=(), inner=(PAINT, W1), cols=5, bulge=0.22, thick=0.10, cap=None, transom=True):
    """Hull skin with openings. bands: [(top, slot, tint)...] from below, top = number or function of x; everything over zdeck is left out
    in the gaps [(x0, x1)]. Inner skin from zdeck up. cap: (w, h, slot, tint) rail on the edge. Returns the rounded rows."""
    rows = k.hull(stations, [], sides=(), cols=cols)
    for g in sorted({q for gap in gaps for q in gap}):
        for i in range(len(rows) - 1):
            a, b = rows[i][0].x, rows[i + 1][0].x
            if a + 1e-3 < g < b - 1e-3:
                rows.insert(i + 1, [p.lerp(q, (g - a) / (b - a)) for p, q in zip(rows[i], rows[i + 1])])
                break
    fn = lambda z: z if callable(z) else (lambda x, z=z: z)
    cutb, lo = [], fn(-1e9)
    for z1, sl, ti in bands:
        z1 = fn(z1)
        cutb += [(lo, lambda x, z=z1: min(z(x), zdeck), sl, ti, False), (lambda x, z=lo: max(z(x), zdeck), z1, sl, ti, True)]
        lo = z1
    ingap = lambda a, b: any(g0 - 1e-3 < a and b < g1 + 1e-3 for g0, g1 in gaps)

    def runs(z0, z1, above):
        out, cur = [], []
        for i, row in enumerate(rows):
            x = row[0].x
            if above and i and ingap(rows[i - 1][0].x, x):
                out.append(cur)
                cur = []
            a, b = z0(x), z1(x)
            p = k._clip(row, a, b) if b - a > 1e-4 else []
            if p:
                cur.append(p)
            else:
                out.append(cur)
                cur = []
        out.append(cur)
        return [r for r in out if len(r) > 1]
    for z0, z1, sl, ti, above in cutb:
        for run in runs(z0, z1, above):
            n = max(len(p) for p in run)
            tab = [k._even(p, n) for p in run]
            for s in (1, -1):
                k._skin(tab, s, sl, ti)
        if transom:
            p = k._clip(rows[0], z0(rows[0][0].x), z1(rows[0][0].x)) if z1(rows[0][0].x) - z0(rows[0][0].x) > 1e-4 else []
            if p:
                w = max(q.y for q in rows[0])
                m = 10
                tab = [[V((q.x - bulge * (1 - (q.y * t / w) ** 2), q.y * t, q.z)) for t in [2 * i / m - 1 for i in range(m + 1)]] for q in p]
                k.sheet_of(tab, sl, ti, n=(-1, 0, 0), uv=lambda j, i, T=tab: (T[j][i].y, T[j][i].z))
    top = lambda r: r[-1]
    for run in runs(lambda x: zdeck, lambda x: 1e9, True):
        tab = [[V((q.x, max(0.0, q.y - thick), q.z)) for q in k._even(p, 3)] for p in run]
        for s in (1, -1):
            k._skin(tab, s, inner[0], inner[1], inward=True)
            if cap:
                strip(k, [V((p[-1].x, s * max(0.0, p[-1].y - thick / 2), p[-1].z - 0.01)) for p in run], *cap)
        for p, e in ((run[0], -1), (run[-1], 1)):
            if any(abs(p[0].x - q) < 1e-3 for g in gaps for q in g):
                for s in (1, -1):
                    k.poly([V((q.x, s * (q.y - d), q.z)) for q, d in ((p[0], 0), (p[-1], 0), (p[-1], thick), (p[0], thick))], inner[0], inner[1], (e, 0, 0))
    if transom:
        r0 = k._clip(rows[0], zdeck, 1e9)
        w, x = max(q.y for q in r0), r0[0].x
        arc = lambda y, d: x - bulge * (1 - (y / w) ** 2) + d
        ys = [w * (2 * i / 10 - 1) for i in range(11)]
        k.sheet_of([[V((arc(y, thick), y, z)) for y in ys] for z in (zdeck, r0[-1].z)], inner[0], inner[1], n=(1, 0, 0))
        if cap:
            strip(k, [V((arc(y, thick / 2), y, r0[-1].z - 0.01)) for y in ys], *cap)
    return rows


def outline(rows, z, inset=0.0):
    """[(x, half width)...] of the hull at height z."""
    out = []
    for r in rows:
        y = r[-1].y
        for a, b in zip(r, r[1:]):
            if a.z <= z <= b.z:
                y = lerp(a.y, b.y, (z - a.z) / max(b.z - a.z, 1e-9))
                break
        out.append((r[0].x, max(0.0, y - inset)))
    return out


def on_hull(rows, x, z, s):
    """Point on the side of the hull, with (right, up, out) for somebody who looks at it."""
    f = lambda x, z: V((x, s * table(outline(rows, z))(x), z))
    p, r, u = f(x, z), (f(x + 0.15, z) - f(x - 0.15, z)).normalized(), (f(x, z + 0.06) - f(x, z - 0.06)).normalized()
    r = r if s < 0 else -r
    return p, r, u, r.cross(u).normalized()


def porthole(k, p, r, u, n, size=0.17, metal=GOLD, lit=None):
    a = At(k, p, rot=Matrix((r, u, n)).transposed())
    a.ring((0, 0, 0.012), size, 0.028, BRASS, metal, 16, 6)
    a.disc((0, 0, 0.010), size, size, GLOW if lit else GLASS, lin(lit) if lit else (0.10, 0.13, 0.15), n=(0, 0, 1), seg=16)
    for i in range(6):
        q = TAU * (i + 0.5) / 6
        a.ball((math.cos(q) * size * 1.0, math.sin(q) * size * 1.0, 0.040), 0.011, BRASS, shade(metal, 0.8), 6)


def lifebuoy(k, c, n, r=0.30, tint=lin("#C8412C", 1.2), text=None):
    """Ring hanging on a wall that looks to n."""
    n = V(n).normalized()
    w = V((0, 0, 1)).cross(n).normalized()
    a = At(k, V(c) + n * 0.06, rot=Matrix((w, n.cross(w), n)).transposed())
    for i in range(8):
        a.ring((0, 0, 0), r, 0.058, FABRIC, tint if i % 2 else CREAM, 3, 7, arc=(TAU * (i - 0.5) / 8, TAU * (i + 0.5) / 8))
    P = [(math.cos(TAU * i / 16) * (r + 0.07 + 0.03 * (i % 4 == 2)), math.sin(TAU * i / 16) * (r + 0.07 + 0.03 * (i % 4 == 2)), 0.01) for i in range(16)]
    a.pipe(P, 0.010, FABRIC, PAPER, 5, closed=True)


def cowl(k, c, yaw=0.0, r=0.14, h=0.8, tint=CREAM, inside=BURG):
    """Bent ventilator."""
    a = At(k, c, yaw)
    a.lathe([(r * 1.5, 0), (r * 1.5, 0.03), (r * 1.05, 0.06), (r, h * 0.55)], (0, 0, 0), SHEET, tint, 12)
    a.pipe([(0, 0, h * 0.5), (0, 0, h * 0.72), (r * 0.25, 0, h * 0.86), (r * 0.8, 0, h * 0.95)], r, SHEET, tint, 12)
    rot = Matrix.Rotation(math.radians(75), 3, "Y")
    a.lathe([(r, 0), (r * 1.25, 0.08), (r * 1.7, 0.17), (r * 1.78, 0.18)], (r * 0.6, 0, h * 0.92), SHEET, tint, 14, rot)
    a.lathe([(0.0, 0.03), (r * 0.9, 0.05), (r * 1.2, 0.10), (r * 1.72, 0.182)], (r * 0.6, 0, h * 0.92), SHEET, inside, 14, rot)
    a.ring((r * 0.6 + 0.18 * math.sin(math.radians(75)), 0, h * 0.92 + 0.18 * math.cos(math.radians(75))), 0.001, 0.001)


def bollard(k, c, yaw=0.0, tint=IRON, slot=STEEL):
    a = At(k, c, yaw)
    a.box((0, 0, 0.02), (0.46, 0.20, 0.04), slot, tint)
    for x in (-0.13, 0.13):
        a.lathe([(0.055, 0.03), (0.050, 0.18), (0.075, 0.21), (0.075, 0.25), (0.0, 0.27)], (x, 0, 0), slot, tint, 10)
    for i in range(3):
        a.pipe([(0.13 * math.cos(t) * 1.5, 0.075 * math.sin(t) * 1.0, 0.07 + 0.035 * i) for t in [TAU * q / 12 for q in range(12)]], 0.017, FABRIC, OAK, 5, closed=True)


def coil(k, c, r=0.24, turns=4, tint=lin("#B49F79", 1.1), t=0.022):
    """Coiled rope lying on c."""
    c = V(c)
    P = []
    for i in range(turns * 12 + 1):
        a, q = TAU * i / 12, r * (1 - 0.10 * math.sin(i * 0.9)) * (1.0 - 0.45 * i / (turns * 12))
        P.append(c + V((q * math.cos(a), q * math.sin(a), t + t * 1.3 * (i / 12) * 0.5)))
    k.pipe(P + [c + V((r * 1.5, r * 0.6, t)), c + V((r * 2.0, r * 0.3, t))], t, FABRIC, tint, 5, caps=True)


def helm(k, c, yaw=0.0, r=0.36, wood=MAHO, metal=GOLD, post=1.0):
    """Steering wheel on its pillar; the helmsman stands at -x and looks to +x."""
    a = At(k, c, yaw)
    a.lathe([(0.17, 0), (0.17, 0.05), (0.10, 0.09), (0.085, post * 0.5), (0.11, post * 0.86), (0.13, post)], (0.10, 0, 0), VARNISH, wood, 12)
    a.lathe([(0.12, 0), (0.13, 0.03), (0.125, 0.07), (0.07, 0.13), (0, 0.15)], (0.10, 0, post), BRASS, metal, 12)
    z = post - 0.08
    a.rod([(-0.12, 0, z), (0.02, 0, z)], 0.03, BRASS, metal, 8)
    a.ring((-0.10, 0, z), r, 0.026, VARNISH, wood, 20, 7, axis="x")
    a.ring((-0.10, 0, z), r * 0.92, 0.010, BRASS, metal, 20, 4, axis="x")
    a.lathe([(0, -0.045), (0.06, -0.04), (0.07, 0), (0.06, 0.04), (0, 0.045)], (-0.10, 0, z), BRASS, metal, 10, rot=(0, math.pi / 2, 0))
    for i in range(8):
        d = V((0, math.cos(TAU * i / 8), math.sin(TAU * i / 8)))
        o = V((-0.10, 0, z))
        a.pipe([o + d * 0.05, o + d * r], 0.015, VARNISH, wood, 6)
        a.pipe([o + d * r, o + d * (r + 0.06), o + d * (r + 0.13)], 0.017, VARNISH, shade(wood, 1.2), 6, caps=True, r2=0.022)


def clutter(k, seed):
    return random.Random(seed)


def shelf_row(a, x0, x1, y, z, kinds, r, deep=0.16):
    """Things standing on a shelf along x at height z: 'books' or a list of bottle tints."""
    x = x0
    while x < x1 - 0.05:
        if kinds == "books":
            w, h = r.uniform(0.030, 0.062), r.uniform(0.17, 0.25)
            t = r.choice(["#6E1D20", "#27424F", "#3B5A34", "#8A6A2E", "#4A3560", "#30302E", "#A5552B", "#D8CBA6"])
            tilt = r.uniform(0.10, 0.25) if r.random() < 0.12 else 0
            a.box((x + w / 2 + tilt * 0.08, y, z + h / 2), (w, r.uniform(deep * 0.75, deep), h), FABRIC, shade(lin(t, 1.2), r.uniform(0.7, 1.15)), rot=(0, tilt, 0), bevel=0.004)
            if r.random() < 0.4:
                a.box((x + w / 2 + tilt * 0.08, y, z + h * r.choice((0.25, 0.75))), (w + 0.002, deep * 1.0 + 0.002, 0.012), BRASS, GOLD, bevel=0)
            x += w + 0.004 + tilt * 0.2 + (r.uniform(0.05, 0.12) if r.random() < 0.08 else 0)
        else:
            w = r.uniform(0.032, 0.046)
            a.k.bottle(a.p((x + w, y + r.uniform(-0.02, 0.02), z)), r.uniform(0.22, 0.33), shade(r.choice(kinds), r.uniform(0.8, 1.2)), w, label=r.choice((PAPER, PAPER, BURG, GOLD, LACQ, None)))
            x += w * 2 + r.uniform(0.012, 0.04)


BOTTLES = [lin("#2F6B3A", 1.4), lin("#7A3F16", 1.4), lin("#A8651E", 1.4), lin("#C9D4CC", 1.0), lin("#1F3A5E", 1.4), lin("#8E1F24", 1.4)]


def frame_picture(a, w, h, tint=GOLD, ground=lin("#4A3A26", 1.2)):
    """Picture in a frame; a: At with +y away from the wall, middle of the picture at its origin."""
    a.box((0, 0.012, 0), (w, 0.02, h), FABRIC, ground, bevel=0)
    for s in (-1, 1):
        a.box((s * (w / 2 + 0.02), 0.025, 0), (0.07, 0.05, h + 0.11), BRASS, tint, bevel=0.016)
        a.box((0, 0.025, s * (h / 2 + 0.02)), (w + 0.11, 0.05, 0.07), BRASS, tint, bevel=0.016)
        for q in (-1, 1):
            a.ball((s * (w / 2 + 0.02), 0.045, q * (h / 2 + 0.02)), 0.05, BRASS, shade(tint, 1.1), 7, 0.7)


def portrait(a, w, h, hat=LACQ, skin=lin("#C98E68", 1.2), suit=LACQ, tie=BURG, tint=GOLD, beard=None):
    """A stern head and shoulders, flat shapes one over the other."""
    frame_picture(a, w, h, tint)
    n = (0, 1, 0)
    u, y = min(w, h * 0.8), 0.024
    a.flat([(-w * 0.44, y, -h * 0.5), (w * 0.44, y, -h * 0.5), (w * 0.36, y, -h * 0.20), (w * 0.12, y, -h * 0.10), (-w * 0.12, y, -h * 0.10), (-w * 0.36, y, -h * 0.20)], FABRIC, suit, n)
    a.flat([(-w * 0.10, y + 0.002, -h * 0.11), (w * 0.10, y + 0.002, -h * 0.11), (0, y + 0.002, -h * 0.40)], FABRIC, PAPER, n)
    a.flat([(-0.02 * u / 0.5, y + 0.004, -h * 0.13), (0.02 * u / 0.5, y + 0.004, -h * 0.13), (0.03 * u / 0.5, y + 0.004, -h * 0.34), (0, y + 0.004, -h * 0.40), (-0.03 * u / 0.5, y + 0.004, -h * 0.34)], FABRIC, tie, n)
    a.disc((0, y + 0.006, h * 0.08), u * 0.19, u * 0.25, FABRIC, skin, n)
    if beard:
        a.disc((0, y + 0.008, h * 0.0), u * 0.19, u * 0.20, FABRIC, beard, n)
        a.disc((0, y + 0.0085, h * 0.12), u * 0.17, u * 0.13, FABRIC, skin, n)
    a.disc((0, y + 0.010, h * 0.05), u * 0.055, u * 0.075, FABRIC, shade(skin, 0.75), n, 10)
    for s in (-1, 1):
        a.disc((s * u * 0.075, y + 0.010, h * 0.115), u * 0.030, u * 0.022, FABRIC, PAPER, n, 8)
        a.disc((s * u * 0.075, y + 0.012, h * 0.115), u * 0.014, u * 0.017, FABRIC, LACQ, n, 6)
        a.flat([(s * u * 0.03, y + 0.012, h * 0.135), (s * u * 0.12, y + 0.012, h * 0.165), (s * u * 0.12, y + 0.012, h * 0.185), (s * u * 0.03, y + 0.012, h * 0.155)], FABRIC, LACQ, n)
        a.flat([(0, y + 0.012, -h * 0.01), (s * u * 0.10, y + 0.012, -h * 0.045), (s * u * 0.09, y + 0.012, -h * 0.025), (0, y + 0.012, h * 0.012)], FABRIC, beard or LACQ, n)
    a.disc((0, y + 0.014, h * 0.21), u * 0.31, u * 0.045, FABRIC, hat, n)
    a.flat([(-u * 0.18, y + 0.013, h * 0.21), (u * 0.18, y + 0.013, h * 0.21), (u * 0.15, y + 0.013, h * 0.36), (0, y + 0.013, h * 0.335), (-u * 0.15, y + 0.013, h * 0.36)], FABRIC, hat, n)
    a.flat([(-u * 0.18, y + 0.016, h * 0.22), (u * 0.18, y + 0.016, h * 0.22), (u * 0.175, y + 0.016, h * 0.255), (-u * 0.175, y + 0.016, h * 0.255)], FABRIC, tie, n)


def club_chair(k, c, yaw, tint=BURG, w=0.86, seats=1, wood=DARKW, seg=4):
    """Deep leather armchair (seats=2, 3: sofa); the sitter looks to +x. Returns its width."""
    a = At(k, c, yaw)
    n = w * seats - (seats - 1) * 0.22
    a.box((0, 0, 0.17), (0.74, n - 0.10, 0.16), FABRIC, shade(tint, 0.75), bevel=0.03)
    for s in (-1, 1):
        for x in (-0.30, 0.30):
            a.lathe([(0.02, 0), (0.035, 0.05), (0.03, 0.10)], (x, s * (n / 2 - 0.12), 0), VARNISH, wood, 7)
        a.cushion((0.0, s * (n / 2 - 0.09), 0.40), (0.80, 0.20, 0.44), FABRIC, tint, seg=seg, r=0.045, puff=0.02)
        a.lathe([(0, 0), (0.035, 0.0), (0.02, 0.012), (0, 0.014)], (0.405, s * (n / 2 - 0.09), 0.54), BRASS, GOLD, 8, rot=(0, math.pi / 2, 0))
    cw = (n - 0.36) / seats
    for i in range(seats):
        y = -n / 2 + 0.18 + cw * (i + 0.5)
        a.cushion((0.06, y, 0.34), (0.66, cw - 0.01, 0.22), FABRIC, shade(tint, 1.08), seg=seg, r=0.035, puff=0.02)
        a.cushion((-0.29, y, 0.64), (0.24, cw + 0.02, 0.58), FABRIC, tint, rot=(0, -0.16, 0), seg=seg, r=0.05, puff=0.02)
        for u in (-0.25, 0.25):
            for z in (0.60, 0.76):
                a.ball((-0.172 - (z - 0.6) * 0.16, y + u * cw, z), 0.016, BRASS, shade(GOLD, 0.8), 6)
    return n


def wood_chair(k, c, yaw, tint=DARKW, seat=BURG, back=0.92):
    a = At(k, c, yaw)
    for x in (-0.18, 0.18):
        for y in (-0.18, 0.18):
            a.pipe([(x * 1.12, y * 1.12, 0), (x, y, 0.44)], 0.018, VARNISH, tint, 6)
    a.box((0, 0, 0.44), (0.44, 0.44, 0.04), VARNISH, tint, bevel=0.012)
    a.cushion((0, 0, 0.475), (0.38, 0.38, 0.07), FABRIC, seat, seg=3)
    for y in (-0.19, 0.19):
        a.pipe([(-0.19, y, 0.44), (-0.23, y, 0.70), (-0.29, y, back)], 0.017, VARNISH, tint, 6, caps=True)
    for z, x in ((0.62, -0.215), (back - 0.03, -0.285)):
        a.box((x, 0, z), (0.02, 0.40, 0.07), VARNISH, tint, bevel=0.006)
    for y in (-0.10, 0, 0.10):
        a.pipe([(-0.21, y, 0.62), (-0.28, y, back - 0.05)], 0.010, VARNISH, tint, 5)
    a.pipe([(-0.19, -0.19, 0.2), (0.19, -0.19, 0.2)], 0.010, VARNISH, tint, 5)
    a.pipe([(-0.19, 0.19, 0.2), (0.19, 0.19, 0.2)], 0.010, VARNISH, tint, 5)


class gone:
    """G-331, no money on the tables: what is built inside is taken out of the model again. It is still built first, so that every random
    number after it, and with it the look of everything else, stays exactly as it was."""
    def __init__(self, k):
        self.k = k

    def __enter__(self):
        self.n = len(self.k.v), len(self.k.f)

    def __exit__(self, *a):
        k, (nv, nf) = self.k, self.n
        del k.v[nv:], k.uv[nv:], k.uv1[nv:], k.col[nv:], k.f[nf:], k.slot[nf:], k.smooth[nf:]


def cash(a, c, yaw=0.0, n=1, tint=lin("#6FA36A", 1.2)):
    """Bundles of notes, n high."""
    b = a.at(c, yaw)
    for i in range(n):
        q = a.k.r.uniform(-0.12, 0.12)
        g = b.at((a.k.r.uniform(-0.006, 0.006), a.k.r.uniform(-0.006, 0.006), 0.0135 + 0.027 * i), math.degrees(q))
        g.box((0, 0, 0), (0.15, 0.07, 0.025), FABRIC, shade(tint, a.k.r.uniform(0.85, 1.15)), bevel=0)
        g.box((0, 0, 0), (0.032, 0.072, 0.0265), FABRIC, PAPER if (i % 3) else BURG, bevel=0)


def ingot(a, c, yaw=0.0):
    b = a.at(c, yaw)
    lo, hi = [(-0.10, -0.04), (0.10, -0.04), (0.10, 0.04), (-0.10, 0.04)], [(-0.085, -0.027), (0.085, -0.027), (0.085, 0.027), (-0.085, 0.027)]
    for i in range(4):
        j = (i + 1) % 4
        b.flat([(*lo[i], 0), (*lo[j], 0), (*hi[j], 0.042), (*hi[i], 0.042)], BRASS, GOLD, ((lo[i][0] + lo[j][0]), (lo[i][1] + lo[j][1]) * 3, 0.03))
    b.flat([(*q, 0.042) for q in hi], BRASS, shade(GOLD, 1.1))


def money_bag(a, c, s=1.0, tint=lin("#B79C6A", 1.2), yaw=0.0, mark="$"):
    b = a.at(c, yaw)
    b.lathe([(0.0, 0.0), (0.13 * s, 0.0), (0.19 * s, 0.05 * s), (0.20 * s, 0.14 * s), (0.15 * s, 0.25 * s), (0.055 * s, 0.32 * s), (0.05 * s, 0.34 * s), (0.10 * s, 0.41 * s), (0.02 * s, 0.39 * s)], (0, 0, 0), FABRIC, tint, 12)
    b.ring((0, 0, 0.33 * s), 0.056 * s, 0.013 * s, FABRIC, BURG, 10, 5)
    if mark:
        b.text(mark, 0.16 * s, (0.197 * s, 0, 0.13 * s), PAINT, LACQ, right=(0, 1, 0), deep=0.012 * s, thick=0.004)


def banker_lamp(a, c, yaw=0.0):
    b = a.at(c, yaw)
    b.lathe([(0.075, 0), (0.08, 0.012), (0.03, 0.03), (0.012, 0.05), (0.012, 0.30)], (0, 0, 0), BRASS, GOLD, 10)
    P = [(0.055 * math.cos(t), 0, 0.31 + 0.05 * math.sin(t)) for t in [math.pi * i / 6 for i in range(7)]]
    b.k.sheet_of([[b.p((q[0], y, q[2])) for q in P] for y in (-0.13, 0.13)], GLASS, lin("#1F8A4A", 1.4), n=(0, 0, 1), two=True)
    b.box((0, 0, 0.322), (0.05, 0.22, 0.02), GLOW, lin("#E8F0B0"), bevel=0)


def wall_lamp(k, c, n, light="#FFD08A", metal=GOLD, s=1.0):
    n = V(n).normalized()
    w = V((0, 0, 1)).cross(n)
    a = At(k, c, rot=Matrix((n, -w, V((0, 0, 1)))).transposed() if False else Matrix((n, w, V((0, 0, 1)))).transposed())
    a.lathe([(0, 0.03), (0.05 * s, 0.02), (0.06 * s, 0)], (0, 0, 0), BRASS, metal, 10, rot=(0, math.pi / 2, 0))
    a.pipe([(0.01, 0, 0), (0.10 * s, 0, -0.03 * s), (0.14 * s, 0, 0.03 * s)], 0.011 * s, BRASS, metal, 6)
    a.lathe([(0.02 * s, 0), (0.05 * s, 0.015), (0.05 * s, 0.03)], (0.14 * s, 0, 0.03 * s), BRASS, metal, 10)
    a.lathe([(0.04 * s, 0.03 * s), (0.075 * s, 0.08 * s), (0.07 * s, 0.13 * s), (0.045 * s, 0.17 * s)], (0.14 * s, 0, 0.03 * s), GLOW, lin(light), 10)


def flag(k, foot, h, size, tint, stripes=None, blow=(-1, 0), metal=GOLD):
    """Staff with a waving flag; blow = direction (x, y) it flies to. stripes: tints from top to bottom."""
    foot = V(foot)
    k.pipe([foot, foot + V((0, 0, h))], 0.018, VARNISH, MAHO, 6)
    k.ball(foot + V((0, 0, h + 0.03)), 0.04, BRASS, metal, 8)
    d = V((*blow, 0)).normalized()
    w = V((-d.y, d.x, 0))
    st = stripes or [tint]
    f = lambda u, v: foot + V((0, 0, h - 0.05)) + d * (0.02 + size[0] * u) + w * 0.09 * size[0] * u * math.sin(u * 7 + v) - V((0, 0, size[1] * v + 0.10 * size[0] * u * u))
    for i, t in enumerate(st):
        v0, v1 = i / len(st), (i + 1) / len(st)
        k.sheet_of([[f(u / 10, v) for u in range(11)] for v in (v0, (v0 + v1) / 2, v1)], FABRIC, t, n=w, two=True)
    return f


def leaf(k, p, d, L, w, tint, droop=0.5, n=4, slot=FABRIC):
    """One blade from p in direction d (horizontal part = where it bends to)."""
    p, d = V(p), V(d).normalized()
    side = d.cross(V((0, 0, 1)))
    side = side.normalized() if side.length > 0.05 else V((1, 0, 0))
    rows, q, e = [], p.copy(), d.copy()
    for i in range(n + 1):
        t = i / n
        ww = w * math.sin(math.pi * min(0.98, 0.12 + t * 0.88)) ** 0.8
        up = side.cross(e).normalized()
        rows.append([q - side * ww / 2 + up * ww * 0.18, q, q + side * ww / 2 + up * ww * 0.18])
        q = q + e * L / n
        e = (e + V((0, 0, -droop / n * 1.6))).normalized()
    k.sheet_of(rows, slot, tint, n=(0, 0, 1), two=True, tints=lambda j, i: shade(tint, 0.65 + 0.45 * j / n + (0.12 if i != 1 else -0.1)))


def palm(k, c, h=0.9, leaves=9, L=0.6, w=0.10, pot=lin("#A5522F", 1.2), tint=LEAF, potr=0.16, slot=STEEL, seed=1):
    r = random.Random(seed)
    c = V(c)
    ph = potr * 1.7
    k.lathe([(0, 0.0), (potr * 0.72, 0), (potr * 0.95, ph * 0.8), (potr * 1.12, ph * 0.82), (potr * 1.12, ph), (potr * 0.92, ph), (potr * 0.90, ph * 0.88), (0, ph * 0.88)], c, slot, pot, 14)
    top = c + V((0, 0, ph + h * 0.35))
    for i in range(3):
        a = i * 2.1
        k.pipe([c + V((0.02 * math.cos(a), 0.02 * math.sin(a), ph * 0.85)), top + V((0.03 * math.cos(a), 0.03 * math.sin(a), 0))], 0.014, FABRIC, shade(tint, 0.7), 5)
    for i in range(leaves):
        a = TAU * i / leaves + r.uniform(-0.25, 0.25)
        q = r.uniform(0.6, 1.8)
        leaf(k, top - V((0, 0, r.uniform(0, h * 0.2))), (math.cos(a), math.sin(a), q), L * r.uniform(0.8, 1.15), w * r.uniform(0.85, 1.2), shade(tint, r.uniform(0.75, 1.25)), 0.9)


def gangplank(s, name, x, y0, z0, y1, z1, w, slot, tint, edge, post, rope_tint=lin("#B49F79", 1.1), cleats=True, light=None, planks=None):
    """Gangplank for the pier at kit -y: from the deck (y0, z0) out to the pier (y1, z1); z = where it lies."""
    k = s.mesh(name)
    a, b = V((x, y0, z0)), V((x, y1, z1))
    d = b - a
    L, e = d.length, d.normalized()
    n = V((1, 0, 0)).cross(e)
    n = n if n.z > 0 else -n
    R = Matrix((e, n.cross(e), n)).transposed()
    t, m = 0.035, max(3, round(w / 0.20))
    for i in range(m):                                            # long planks, each with its own colour
        c = (a + b) / 2 + V((1, 0, 0)) * ((i + 0.5) / m - 0.5) * w + n * t / 2
        k.box(c, (L + k.r.uniform(-0.05, 0.02), w / m - 0.012, t), slot, shade(planks[i % len(planks)] if planks else tint, k.r.uniform(0.8, 1.1)), rot=R, bevel=0.006)
    for q in (0.18, 0.5, 0.82):
        k.box(a.lerp(b, q) - n * 0.03, (0.09, w + 0.02, 0.05), slot, shade(tint, 0.7), rot=R, bevel=0.006)
    if cleats:
        for i in range(int(L / 0.38)):
            k.box(a.lerp(b, (i + 0.7) / int(L / 0.38 + 0.4)) + n * (t + 0.007), (0.045, w * 0.86, 0.016), slot, shade(tint, 0.8), rot=R, bevel=0.004)
    for sd in (-1, 1):
        o = V((sd * (w / 2 + 0.02), 0, 0))
        k.box((a + b) / 2 + o + n * 0.02, (L, 0.045, 0.12), *edge, rot=R, bevel=0.01)
        P = [a.lerp(b, q) + o for q in (0.05, 0.36, 0.66, 0.95)]
        for p in P:
            k.pipe([p - V((0, 0, 0.02)), p + V((0, 0, 1.0))], 0.024, post[0], post[1], 8)
            k.ball(p + V((0, 0, 1.02)), 0.042, BRASS, post[2], 8)
        for z in (0.55, 0.93):
            k.rope([p + V((0, 0, z)) for p in P], 0.016 if z < 0.9 else 0.022, rope_tint, sag=0.06)
        mid = (a + b) / 2 + o + V((0, 0, 0.55))
        k.solid(mid, (L, 0.08, 1.1), -math.pi / 2, math.atan2(z1 - z0, abs(y1 - y0)))
    c = (a + b) / 2 + n * (t - 0.10)
    k.solid(c, (L, w, 0.20), -math.pi / 2, math.atan2(z1 - z0, abs(y1 - y0)))
    if light:
        for sd in (-1, 1):
            p = a.lerp(b, 0.95) + V((sd * (w / 2 + 0.02), 0, 1.06))
            k.lathe([(0.0, 0.0), (0.05, 0.01), (0.075, 0.07), (0.05, 0.13), (0, 0.15)], p, GLOW, lin(light), 8)
    return k


def dark_glass(k, tint=(0.13, 0.17, 0.19)):
    """wall_panel() leaves its panes white."""
    g = SLOTS.index(GLASS)
    for f, sl in zip(k.f, k.slot):
        if sl == g:
            for i in f:
                if tuple(k.col[i][:3]) == (1.0, 1.0, 1.0):
                    k.col[i] = (*tint, k.col[i][3])


def shots(s, prefix, views, man, night=()):
    """Pictures asked for on the command line, one Blender render at a time on this PC."""
    import time
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
    if "none" in arg:
        return
    lock = os.path.join(ROOT, "Saved", "G50", "heavy.lock")
    while True:
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            time.sleep(3)
    try:
        want = [v for v in views if v[0] in arg or "all" in arg]
        for dark in (False, True):
            part = [v for v in want if (v[0] in night) == dark]
            if part:
                s.preview(prefix, part, samples=16 if "fast" in arg else 28, night=dark, man=man)
    finally:
        os.rmdir(lock)


# ================================================================ the yacht
Z, CEIL, UP = 1.45, 3.87, 4.03
GAP = (3.10, 4.60)
POSTS = []                                                       # posts of the openings, filled by hull()
SEATS = Seats()                                                  # G-331: where one can sit, filled by salon() and decks()


def hull(h):
    rail = lambda x: table([(-8.3, 2.05), (0, 1.95), (3.5, 2.0), (6.5, 2.18), (8.6, 2.50)])(x)
    st = [(-8.3, [(0, .35), (1.3, .42), (1.95, .8), (2.3, 1.2), (2.42, 1.6), (2.45, 2.05)]),
          (-5, [(0, .10), (1.7, .2), (2.5, .7), (2.8, 1.2), (2.9, 1.6), (2.92, 1.97)]),
          (0, [(0, 0), (1.9, .12), (2.75, .65), (3.0, 1.2), (3.06, 1.6), (3.08, 1.95)]),
          (3.5, [(0, .05), (1.5, .2), (2.3, .7), (2.66, 1.2), (2.82, 1.6), (2.92, 2.0)]),
          (6.3, [(0, .15), (.6, .3), (1.15, .75), (1.6, 1.2), (1.9, 1.65), (2.12, 2.16)]),
          (8.0, [(0, .5), (.1, .6), (.3, .9), (.5, 1.25), (.75, 1.7), (.98, 2.36)]),
          (8.6, [(0, .9), (.015, 1.0), (.03, 1.2), (.04, 1.5), (.05, 1.9), (.06, 2.50)])]
    bands = [(0.74, PAINT, lin("#5E1420", 1.25)), (0.82, PAINT, CREAM), (1.62, VARNISH, LACQ), (1.67, BRASS, GOLD), (9, VARNISH, LACQ)]
    rows = shell(h, st, bands, Z, [GAP], (PAINT, CREAM), cap=(0.17, 0.05, VARNISH, MAHO))
    edge = outline(rows, Z)
    inset = [(x, y - 0.09) for x, y in edge]
    h.deck(inset, -8.42, 8.35, Z, DECK, lin("#C99868", 1.35))
    h.deck([(x, y + 0.03) for x, y in edge if GAP[0] - 0.4 < x < GAP[1] + 0.4], GAP[0], GAP[1], Z + 0.004, VARNISH, MAHO)              # sill in the openings
    h.deck_solid(inset, -8.3, 8.2, Z)
    ym = min(y for x, y in edge if GAP[0] - 0.01 <= x <= GAP[1] + 0.01)
    h.floor_solid(*GAP, -ym, ym, Z)
    h.wall_solid([(x, y - 0.02) for x, y in edge], Z - 0.2, Z + 1.12, 0.14, [GAP])
    h.wall_solid([(x, -y + 0.02) for x, y in edge], Z - 0.2, Z + 1.12, 0.14, [GAP])
    h.solid((-8.35, 0, Z + 0.46), (0.14, 4.9, 1.32))
    top = outline(rows, 9)
    for s in (1, -1):
        # rub rail and gold line of rope work
        for z, w, t, ti in ((1.18, 0.07, 0.07, DARKW), (0.86, 0.02, 0.025, GOLD)):
            strip(h, [(x, s * (y + w * 0.2), z) for x, y in outline(rows, z) if x < 8.4], w, t, VARNISH if ti == DARKW else BRASS, ti)
        # brass rail on the bulwark
        for x0, x1 in ((-8.2, GAP[0]), (GAP[1], 8.3)):
            P = [(x, s * (y - 0.05), rail(x) + 0.03) for x, y in top if x0 - 0.01 <= x <= x1 + 0.01]
            keep = [P[0]] + [p for i, p in enumerate(P[1:-1]) if i % 2] + [P[-1]]
            for i, p in enumerate(keep):
                hh = max(0.30, Z + 1.05 - p[2])
                if not (-3.5 < p[0] < 2.5):
                    h.lathe([(0.03, 0), (0.03, 0.02), (0.013, 0.04), (0.013, hh - 0.03), (0.024, hh)], p, BRASS, GOLD, 7)
            fore = [(p[0], p[1], max(p[2] + 0.30, Z + 1.05)) for p in P]
            for part in ([q for q in fore if q[0] < -3.45], [q for q in fore if q[0] > 2.45]):
                if len(part) > 1:
                    h.pipe(part, 0.024, BRASS, GOLD, 8, caps=True)
        # posts of the opening
        for x in GAP:
            y = table(edge)(x) - 0.05
            POSTS.append((x + (0.03 if x > 4 else -0.03), s * y))
            h.lathe([(0.07, 0), (0.07, 0.05), (0.045, 0.08), (0.045, 0.98), (0.06, 1.0), (0.06, 1.05)], (x + (0.03 if x > 4 else -0.03), s * y, Z), VARNISH, MAHO, 10)
            h.ball((x + (0.03 if x > 4 else -0.03), s * y, Z + 1.11), 0.07, BRASS, GOLD, 10)
        for x in (-7.2, -6.0, -4.8, -2.6, -1.4, -0.2, 1.0, 2.2, 5.4, 6.4):
            porthole(h, *on_hull(rows, x, 1.42, s), size=0.12 if abs(x) < 6.2 else 0.10, lit="#FFCF80" if x in (-4.8, -1.4, 1.0) else None)
        p, r, u, n = on_hull(rows, 6.05, 1.90, s)
        h.text("BABA", 0.36, p + n * 0.004, r, u, n, 0.02, BRASS, GOLD, 0.008)
        for x in (-7.6, -4.2, 0.4, 5.0):                         # scuppers with a stain below
            p, r, u, n = on_hull(rows, x, 1.53, s)
            h.box(p, (0.16, 0.03, 0.05), BRASS, shade(GOLD, 0.6), rot=Matrix((r, n, u)).transposed(), bevel=0.006)
        # anchor in its place at the bow
        p, r, u, n = on_hull(rows, 7.35, 1.55, s)
        a = At(h, p + n * 0.05, rot=Matrix((r, u, n)).transposed())
        a.rod([(0, 0.32, 0), (0, -0.22, 0)], 0.028, STEEL, IRON, 7)
        a.rod([(-0.14, 0.20, 0.03), (0.14, 0.20, 0.03)], 0.018, STEEL, IRON, 6)
        a.pipe([(-0.22, -0.02, 0.03), (-0.16, -0.17, 0.03), (0, -0.24, 0.03), (0.16, -0.17, 0.03), (0.22, -0.02, 0.03)], 0.026, STEEL, IRON, 7, caps=True)
        a.ring((0, 0.36, 0), 0.05, 0.012, STEEL, IRON, 10, 5)
        # fenders
        for x in (-6.4, -3.9, -1.0, 1.9):
            y = table(outline(rows, 1.25))(x) + 0.05
            h.lathe([(0, 0), (0.06, 0.02), (0.08, 0.10), (0.08, 0.38), (0.06, 0.46), (0, 0.48)], (x, s * y, 0.95), FABRIC, CREAM if x in (-3.9,) else BURG, 10)
            h.rope([(x, s * y, 1.42), (x, s * (table(top)(x) + 0.03), rail(x) + 0.02)], 0.010)
    # stem and stern
    P = [V((r[0].x, 0, 0)) for r in rows[-1:]]
    h.pipe([(7.3, 0, 0.32), (8.05, 0, 0.55), (8.62, 0, 1.0), (8.66, 0, 1.6), (8.66, 0, 2.5)], 0.045, BRASS, GOLD, 8, caps=True)
    a = At(h, (8.55, 0, 2.55))
    a.lathe([(0.08, 0), (0.09, 0.03), (0.05, 0.06), (0.03, 0.12)], (0, 0, 0), BRASS, GOLD, 10)                                       # winged figure
    a.cushion((0.02, 0, 0.27), (0.11, 0.10, 0.30), BRASS, GOLD, rot=(0, 0.35, 0), seg=3, r=0.05)
    a.ball((0.10, 0, 0.44), 0.05, BRASS, GOLD, 8)
    for s in (-1, 1):
        a.k.sheet_of([[a.p((-0.02 - 0.34 * t - 0.02 * q, s * (0.03 + 0.13 * t), 0.36 + 0.20 * t - q * (0.16 - 0.07 * t))) for q in (0, 1, 2)] for t in (0, 0.33, 0.66, 1)], BRASS, GOLD, n=(0, s, 0.3), two=True)
    b = At(h, (-8.52, 0, 1.36), 0)
    b.k.text("BABA", 0.42, (-8.535, 0, 1.40), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.04, BRASS, GOLD, 0.010)
    b.k.text("LİMAN: SORMA", 0.13, (-8.53, 0, 1.08), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.03, BRASS, GOLD, 0.003)
    return rows


W = [(-3.4, 2.55), (-0.5, 2.66), (2.4, 2.48)]                     # the walls of the salon


def house(h):
    wood, red = (VARNISH, MAHO), (FABRIC, lin("#8E1C2C", 1.25))
    fr = (VARNISH, DARKW)
    kw = dict(inner=red, frame=fr)
    for i, (a, b) in enumerate(zip(W, W[1:])):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        win = [(0.42, 1.22, 2.42, 3.32, "glass"), (1.66, 2.46, 2.42, 3.32, "glass")]
        h.wall_panel(a, b, Z, CEIL, 0.10, *wood, windows=win, **kw)
        h.wall_panel((b[0], -b[1]), (a[0], -a[1]), Z, CEIL, 0.10, *wood, windows=win, **kw)
        for s in (1, -1):
            for q0, q1 in ((0.30, 1.34), (1.54, 2.58)):          # deep panels outside under the windows, brass drip over them
                t = (q0 + q1) / 2 / L
                c = V((lerp(a[0], b[0], t), s * (lerp(a[1], b[1], t) + 0.065), 2.08))
                h.box(c, (q1 - q0 - 0.1, 0.035, 0.34), VARNISH, shade(LACQ, 1.3), rot=(0, 0, s * math.atan2(b[1] - a[1], b[0] - a[0])), bevel=0.012)
    h.wall_panel((2.4, 2.48), (2.4, -2.48), Z, CEIL, 0.10, *wood, doors=[(2.33, 3.63, 3.66)], windows=[(0.36, 0.94, 2.42, 3.32, "glass"), (3.95, 4.55, 2.42, 3.32, "glass")], **kw)
    h.wall_panel((-3.4, -2.55), (-3.4, 2.55), Z, CEIL, 0.10, *wood, doors=[(3.55, 4.85, 3.66)], **kw)
    # lower lacquer band and brass lines round the house
    ring = [(-3.4, 2.55), (-0.5, 2.66), (2.4, 2.48)]
    for s in (1, -1):
        strip(h, [(x, s * (y + 0.055), 2.30) for x, y in ring], 0.05, 0.03, BRASS, GOLD)
        strip(h, [(x, s * (y + 0.055), 3.46) for x, y in ring], 0.03, 0.02, BRASS, GOLD)
        for x, y in ring:
            h.lathe([(0.10, 0), (0.10, 0.10), (0.065, 0.14), (0.065, 2.26), (0.10, 2.32), (0.10, 2.42)], (x, s * y, Z), VARNISH, DARKW, 12)
            h.ring = None
    # floor: inlaid squares, dark and pale, with a border
    n = 0
    hf = table(W)
    xs, ys = [-3.35 + i * 5.70 / 11 for i in range(12)], [-2.6 + i * 5.2 / 10 for i in range(11)]
    for i in range(11):
        for j in range(10):
            lim = min(hf(xs[i]), hf(xs[i + 1])) - 0.05
            y0, y1 = max(ys[j], -lim), min(ys[j + 1], lim)
            h.poly([(xs[i], y0, Z + 0.008), (xs[i + 1], y0, Z + 0.008), (xs[i + 1], y1, Z + 0.008), (xs[i], y1, Z + 0.008)], VARNISH, shade(lin("#D9B98A", 1.3) if (i + j) % 2 else lin("#4A2418", 1.3), h.r.uniform(0.85, 1.1)), (0, 0, 1),
                   [(0, 0), (0.52, 0), (0.52, 0.52), (0, 0.52)] if (i + j) % 2 else [(0, 0), (0, 0.52), (0.52, 0.52), (0.52, 0)], off=h.some())
    # upper deck with its ceiling
    half = [(-3.72, 2.66), (-0.5, 2.80), (2.72, 2.60)]
    h.deck(half, -3.72, 2.72, UP, DECK, lin("#C99868", 1.35), thick=UP - CEIL, under=(PAINT, CREAM))
    h.deck_solid(half, -3.72, 2.72, UP, 0.16)
    edge = [(x, y, UP - 0.17) for x, y in half]
    loop = edge + [(2.72, 0, UP - 0.17)] + [(x, -y, z) for x, y, z in edge[::-1]] + [(-3.72, 0, UP - 0.17)]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        strip(h, [a, b], 0.07, 0.19, VARNISH, LACQ)
        strip(h, [(a[0], a[1], a[2] + 0.06), (b[0], b[1], b[2] + 0.06)], 0.09, 0.035, BRASS, GOLD)
    for x in (-2.45, -0.5, 1.45):                                                       # ceiling beams
        h.box((x, 0, CEIL - 0.045), (0.14, 2 * hf(x) - 0.1, 0.09), VARNISH, MAHO, skip="Z")
    for y in (-1.1, 1.1):
        h.box((-0.5, y, CEIL - 0.03), (5.7, 0.10, 0.06), VARNISH, MAHO, skip="Z")
    # wainscot inside: panels under the windows
    for i, (a, b) in enumerate(zip(W, W[1:])):
        ang, L = math.atan2(b[1] - a[1], b[0] - a[0]), math.hypot(b[0] - a[0], b[1] - a[1])
        for s in (1, -1):
            for q in range(4):
                t = (q + 0.5) / 4
                c = V((lerp(a[0], b[0], t), s * (lerp(a[1], b[1], t) - 0.065), 0))
                R = (0, 0, s * ang)
                h.box(c + V((0, 0, Z + 0.40)), (L / 4 - 0.02, 0.03, 0.80), VARNISH, shade(MAHO, h.r.uniform(0.75, 0.95)), rot=R, bevel=0.008)
                h.box(c + V((0, -s * 0.018, Z + 0.42)), (L / 4 - 0.20, 0.03, 0.52), VARNISH, shade(MAHO, h.r.uniform(0.95, 1.15)), rot=R, bevel=0.014)
            m = V(((a[0] + b[0]) / 2, s * ((a[1] + b[1]) / 2 - 0.08), Z + 0.83))
            h.box(m, (L, 0.07, 0.05), VARNISH, DARKW, rot=(0, 0, s * ang), bevel=0.012)
            h.box(m + V((0, -s * -0.005, CEIL - 0.13 - Z - 0.83)), (L, 0.09, 0.10), VARNISH, DARKW, rot=(0, 0, s * ang), bevel=0.02)
    for x, sgn, runs in ((2.4, -1, ((-2.4, -1.22), (0.22, 2.4))), (-3.4, 1, ((-2.45, 0.92), (2.38, 2.5)))):
        for y0, y1 in runs:
            k = max(1, round((y1 - y0) / 0.7))
            for q in range(k):
                y = lerp(y0, y1, (q + 0.5) / k)
                h.box((x + sgn * 0.065, y, Z + 0.40), (0.03, (y1 - y0) / k - 0.02, 0.80), VARNISH, shade(MAHO, h.r.uniform(0.75, 0.95)), bevel=0.008)
                if (y1 - y0) / k > 0.3:
                    h.box((x + sgn * 0.083, y, Z + 0.42), (0.03, (y1 - y0) / k - 0.20, 0.52), VARNISH, shade(MAHO, h.r.uniform(0.95, 1.15)), bevel=0.014)
            h.box((x + sgn * 0.08, (y0 + y1) / 2, Z + 0.83), (0.07, y1 - y0, 0.05), VARNISH, DARKW, bevel=0.012)
    # doors standing open, hinged at the frame, flat against the wall
    for x, y, n in ((2.4 + 0.10, 0.22 + 0.62, 1), (-3.4 - 0.10, 0.90 - 0.64, -1)):
        a = At(h, (x, y, Z), 0 if n > 0 else 180)
        a.box((0, 0, 1.08), (0.05, 1.18, 2.10), VARNISH, MAHO, bevel=0.012)
        a.box((0.02, 0, 0.42), (0.04, 0.90, 0.56), VARNISH, shade(MAHO, 1.15), bevel=0.016)
        a.disc((0.032, 0, 1.52), 0.27, 0.27, GLASS, (0.12, 0.15, 0.17), n=(1, 0, 0), seg=18)
        a.ring((0.03, 0, 1.52), 0.28, 0.028, BRASS, GOLD, 18, 6, axis="x")
        a.box((0.035, 0, 0.93), (0.02, 1.0, 0.10), BRASS, GOLD, bevel=0.006)
    h.text("SALON", 0.16, (2.46, -0.50, 3.80), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.02, BRASS, GOLD, 0.004)


def upper(h):
    # stairs from the aft deck to the roof
    brass = dict(post=(0.035, BRASS, GOLD), top=(0.05, VARNISH, MAHO), bars=2, every=0.8, bar_r=0.010)
    h.stairs((-6.92, -1.78, Z), 0, 1.16, UP - Z, 3.20, DECK, lin("#B8895C", 1.3), (VARNISH, MAHO), rail_kw=brass)
    for i in range(1, 14):                                       # brass noses
        h.box((-6.92 + 3.2 / 13 * (i - 1) - 0.018, -1.78, Z + (UP - Z) / 13 * i - 0.018), (0.02, 1.14, 0.045), BRASS, GOLD, bevel=0)
    top = [(-3.62, 2.58), (-0.5, 2.71), (2.64, 2.52)]
    h.rail([(-3.62, -1.14, UP)] + [(x, y, UP) for x, y in top] + [(x, -y, UP) for x, y in top[::-1]] + [(-3.62, -2.42, UP)], 1.02, **brass)
    # wheelhouse x 0.10 .. 2.50, y -1.25 .. 1.25
    c0, wood = UP + 2.42, (VARNISH, MAHO)
    kw = dict(inner=(VARNISH, OAK), frame=(VARNISH, DARKW))
    x0, x1, y1 = 0.10, 2.50, 1.25
    h.wall_panel((x0, y1), (x1, y1), UP, c0, 0.08, *wood, windows=[(0.30, 1.10, UP + 1.0, UP + 1.95, "glass"), (1.35, 2.15, UP + 1.0, UP + 1.95, "glass")], **kw)
    h.wall_panel((x1, -y1), (x0, -y1), UP, c0, 0.08, *wood, windows=[(0.25, 1.05, UP + 1.0, UP + 1.95, "glass"), (1.30, 2.10, UP + 1.0, UP + 1.95, "glass")], **kw)
    h.wall_panel((x1, y1), (x1, -y1), UP, c0, 0.08, *wood, windows=[(0.18, 0.83, UP + 1.0, UP + 1.95, "glass"), (0.93, 1.57, UP + 1.0, UP + 1.95, "glass"), (1.67, 2.32, UP + 1.0, UP + 1.95, "glass")], **kw)
    h.wall_panel((x0, -y1), (x0, y1), UP, c0, 0.08, *wood, doors=[(0.62, 1.88, UP + 2.18)], **kw)
    h.solid((1.3, 0, c0 + 0.1), (2.9, 2.9, 0.2))
    for z, d, t, sl in ((c0, 0.30, 0.09, CREAM, ), (c0 + 0.09, 0.18, 0.06, LACQ)):
        h.box((1.32, 0, z + t / 2), (x1 - x0 + 2 * d, 2 * y1 + 2 * d, t), VARNISH, sl, bevel=0.03)
    hh = 0.30
    loop = [(x0 - hh + 0.02, y1 + hh), (x1 + hh + 0.02, y1 + hh), (x1 + hh + 0.02, -y1 - hh), (x0 - hh + 0.02, -y1 - hh)]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        h.pipe([(*a, c0 + 0.045), (*b, c0 + 0.045)], 0.022, BRASS, GOLD, 6)
    for a, b in (((x0, y1 + 0.05), (x1, y1 + 0.05)), ((x0, -y1 - 0.05), (x1, -y1 - 0.05)), ((x1 + 0.05, y1), (x1 + 0.05, -y1))):
        strip(h, [(*a, UP + 0.86), (*b, UP + 0.86)], 0.04, 0.03, BRASS, GOLD)
        m = V(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, UP + 0.44))
        s = (abs(a[0] - b[0]) - 0.2 or 0.02, 0.03, 0.62) if a[1] == b[1] else (0.03, 2.3, 0.62)
        h.box(m - V((0.0, 0.0, 0)), s, VARNISH, LACQ, bevel=0.012)
    # funnel, raked
    R = Matrix.Rotation(-0.16, 3, "Y")
    c = (-1.55, 0, UP - 0.05)
    h.lathe([(0.56, 0.0), (0.56, 0.12), (0.45, 0.17)], (-1.55, 0, UP), PAINT, LACQ, 20)
    for z0, z1, t, sl in ((0.05, 1.30, LACQ, SHEET), (1.30, 1.62, lin("#A01C2C", 1.3), SHEET), (1.62, 1.95, LACQ, SHEET)):
        h.lathe([(0.42, z0), (0.42, z1)], c, sl, t, 20, R)
    for z in (1.29, 1.62, 1.93):
        h.lathe([(0.42, z - 0.02), (0.445, z - 0.015), (0.445, z + 0.015), (0.42, z + 0.02)], c, BRASS, GOLD, 20, R)
    h.lathe([(0.42, 1.95), (0.38, 1.95), (0.36, 1.5), (0, 1.5)], c, SHEET, (0.02, 0.02, 0.02), 20, R)
    h.text("B", 0.30, (-1.80 + 0.0, -0.448, UP + 1.42), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0.03, BRASS, GOLD, 0.008)
    h.text("B", 0.30, (-1.80 + 0.0, 0.448, UP + 1.42), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.03, BRASS, GOLD, 0.008)
    h.solid((-1.65, 0, UP + 1.0), (1.05, 0.95, 2.0))
    for s in (1, -1):
        h.pipe([(-1.42, s * 0.47, UP + 0.1), (-1.70, s * 0.465, UP + 1.75)], 0.028, BRASS, GOLD, 7)


def outside(h):
    # foredeck: hatch with skylight, capstan, chain, bollards
    a = At(h, (6.0, 0, Z))
    a.box((0, 0, 0.17), (1.0, 1.1, 0.34), VARNISH, MAHO, bevel=0.02)
    for s in (-1, 1):
        a.box((0, s * 0.27, 0.43), (1.04, 0.60, 0.04), VARNISH, shade(MAHO, 1.1), rot=(-s * 0.38, 0, 0), bevel=0.01)
        for x in (-0.25, 0.25):
            a.box((x, s * 0.28, 0.455), (0.38, 0.40, 0.015), GLASS, (0.12, 0.15, 0.17), rot=(-s * 0.38, 0, 0), bevel=0)
            for q in (-0.1, 0, 0.1):
                a.box((x + q, s * 0.28, 0.468), (0.012, 0.42, 0.012), BRASS, GOLD, rot=(-s * 0.38, 0, 0), bevel=0)
    a.box((0, 0, 0.55), (1.06, 0.07, 0.05), BRASS, GOLD, bevel=0.01)
    h.solid((6.0, 0, Z + 0.28), (1.05, 1.15, 0.56))
    a = At(h, (7.05, 0, Z))
    a.lathe([(0.20, 0), (0.20, 0.06), (0.13, 0.10), (0.10, 0.22), (0.12, 0.34), (0.17, 0.40), (0.17, 0.45), (0.0, 0.48)], (0, 0, 0), BRASS, GOLD, 14)
    for i in range(6):
        q = TAU * i / 6
        a.box((0.115 * math.cos(q), 0.115 * math.sin(q), 0.24), (0.02, 0.03, 0.18), BRASS, shade(GOLD, 0.8), rot=(0, 0, q), bevel=0.004)
    for s in (-1, 1):
        for i in range(9):
            t = i / 8
            a.ring((0.10 + 0.42 * t, s * (0.14 + 0.18 * t), 0.045), 0.040, 0.011, STEEL, IRON, 8, 4, axis="z" if i % 2 else "y")
        bollard(h, (5.25, s * 1.85, Z), 12 * -s, GOLD, BRASS)
        bollard(h, (-7.55, s * 1.95 + (0.12 if s < 0 else 0), Z), 90, GOLD, BRASS)
    coil(h, (6.95, -0.55, Z), 0.18)
    cowl(h, (5.22, 0.40, Z), 0, 0.12, 0.75, LACQ)
    cowl(h, (5.22, -0.40, Z), 0, 0.12, 0.75, LACQ)
    h.solid((5.22, 0, Z + 0.4), (0.4, 1.2, 0.8))
    # red carpet with gold edges from both openings to the door
    red, z = lin("#9C1A2A", 1.3), Z + 0.010
    for (x0, x1, y0, y1) in ((3.30, 4.40, -2.62, 2.62), (2.46, 3.30, -1.05, 0.05)):
        h.grid((x0, y0, z), (0, y1 - y0, 0) if y1 - y0 > x1 - x0 else (x1 - x0, 0, 0), (x1 - x0, 0, 0) if y1 - y0 > x1 - x0 else (0, y1 - y0, 0), FABRIC, red, (0, 0, 1), 0.5)
    for a, b in (((4.36, -2.62), (4.36, 2.62)), ((3.34, -2.62), (3.34, -1.05)), ((3.34, 0.05), (3.34, 2.62)), ((2.46, -1.01), (3.34, -1.01)), ((2.46, 0.01), (3.34, 0.01))):
        strip(h, [(*a, z + 0.001), (*b, z + 0.001)], 0.045, 0.003, FABRIC, GOLD)


def salon(i):
    r = random.Random(3)
    # carpet
    for x0, x1, y0, y1, z, t in ((-0.80, 2.05, -1.45, 0.75, 0.014, GOLD), (-0.74, 1.99, -1.39, 0.69, 0.017, lin("#7E1626", 1.3)), (-0.60, 1.85, -1.25, 0.55, 0.019, GOLD), (-0.57, 1.82, -1.22, 0.52, 0.021, lin("#5A1020", 1.3))):
        i.grid((x0, y0, Z + z), (x1 - x0, 0, 0), (0, y1 - y0, 0), FABRIC, t, (0, 0, 1), 0.6)
    a = At(i, (0.62, -0.35, Z + 0.024))
    for q in range(8):
        w = TAU * q / 8
        a.flat([(0, 0, 0), (0.5 * math.cos(w - 0.2), 0.36 * math.sin(w - 0.2), 0), (0.78 * math.cos(w), 0.58 * math.sin(w), 0), (0.5 * math.cos(w + 0.2), 0.36 * math.sin(w + 0.2), 0)], FABRIC, GOLD if q % 2 else lin("#B0503A", 1.2))
    # ---- the Don's desk: he stands at x -2.05 and looks to +x
    d = At(i, (-1.20, -0.40, Z))
    d.box((0, 0, 0.93), (0.72, 1.96, 0.06), VARNISH, MAHO, bevel=0.018)
    d.box((0, 0, 0.965), (0.56, 1.76, 0.012), FABRIC, lin("#1E5A3C", 1.25), bevel=0)
    d.box((0, 0, 0.885), (0.68, 1.88, 0.04), BRASS, GOLD, bevel=0.01)
    d.box((0.02, 0, 0.46), (0.56, 1.76, 0.84), VARNISH, DARKW, bevel=0.012)
    d.box((0.02, 0, 0.05), (0.64, 1.86, 0.10), VARNISH, MAHO, bevel=0.016)
    for q in range(3):                                           # carved front
        y = (q - 1) * 0.58
        d.box((0.305, y, 0.49), (0.03, 0.50, 0.66), VARNISH, MAHO, bevel=0.012)
        d.box((0.322, y, 0.49), (0.03, 0.38, 0.54), VARNISH, shade(DARKW, 1.4), bevel=0.014)
        d.lathe([(0, 0.03), (0.05, 0.028), (0.075, 0.01), (0.085, 0)], (0.337, y, 0.49), BRASS, GOLD, 12, rot=(0, math.pi / 2, 0))
    for y in (-0.88, -0.29, 0.29, 0.88):
        d.lathe([(0.045, 0.10), (0.045, 0.16), (0.028, 0.20), (0.036, 0.45), (0.028, 0.74), (0.045, 0.78), (0.045, 0.86)], (0.31, y, 0), VARNISH, MAHO, 10)
    top = 0.972
    banker_lamp(d, (-0.05, 0.74, top), 10)
    c = d.at((0.08, -0.56, top), 100)                              # briefcase, open; G-331: its notes are gone
    c.box((0, 0, 0.045), (0.50, 0.34, 0.09), VARNISH, DARKW, bevel=0.01)
    c.box((0, 0.195, 0.23), (0.50, 0.05, 0.34), VARNISH, DARKW, rot=(-0.22, 0, 0), bevel=0.01)
    c.box((0, 0.165, 0.23), (0.46, 0.012, 0.30), FABRIC, BURG, rot=(-0.22, 0, 0), bevel=0)
    with gone(i):
        for x in range(3):
            for y in range(4):
                cash(c, (-0.155 + 0.155 * x, -0.12 + 0.078 * y, 0.075), 0, 1 + (r.random() < 0.6))
    d.box((-0.16, 0.30, top + 0.03), (0.16, 0.24, 0.06), VARNISH, OAK, bevel=0.008)                 # cigar box
    for q in range(5):
        d.rod([(-0.21 + 0.024 * q, 0.22, top + 0.066), (-0.21 + 0.024 * q, 0.36, top + 0.066)], 0.010, FABRIC, lin("#6B3F20", 1.2), 6)
    d.lathe([(0, 0.008), (0.05, 0.01), (0.065, 0.035), (0.075, 0.035), (0.07, 0), (0, 0)], (0.05, 0.30, top), GLASS, (0.55, 0.62, 0.62), 12)
    d.rod([(0.03, 0.30, top + 0.045), (0.13, 0.33, top + 0.04)], 0.011, FABRIC, lin("#5A3418", 1.2), 6)
    d.ball((0.137, 0.332, top + 0.04), 0.011, GLOW, lin("#FF6A20"), 6)
    p = d.at((-0.10, 0.02, top), 20)                              # telephone
    p.lathe([(0.085, 0), (0.09, 0.02), (0.06, 0.06), (0.045, 0.11)], (0, 0, 0), VARNISH, LACQ, 12)
    p.lathe([(0, 0.012), (0.05, 0.01), (0.055, 0)], (0.062, 0, 0.055), BRASS, GOLD, 12, rot=(0, 1.0, 0))
    p.rod([(0, -0.10, 0.135), (0, -0.05, 0.155), (0, 0.05, 0.155), (0, 0.10, 0.135)], 0.018, VARNISH, LACQ, 7)
    for s in (-1, 1):
        p.lathe([(0.035, 0), (0.03, 0.03), (0, 0.035)], (0, s * 0.11, 0.095), VARNISH, LACQ, 9)
    with gone(i):                                                # G-331: no notes on the desk
        for q in range(5):
            cash(d, (0.22 - 0.02 * (q % 2), 0.05 + 0.09 * q - 0.0, top), 90 + r.uniform(-14, 14), 1 + q % 3)
    ingot(d, (0.20, -0.92, top), 90)
    ingot(d, (0.11, -0.92, top), 90)
    ingot(d, (0.155, -0.92, top + 0.042), 80)
    i.solid((-1.20, -0.40, Z + 0.5), (0.72, 1.96, 1.0))
    # his throne
    ch = At(i, (-2.62, 0.42, Z), -35)
    club_chair(i, (-2.62, 0.45, Z), -30, BURG, 0.80)
    # ---- wall behind him: bar, big portrait, open safe
    b = At(i, (-3.12, -0.62, Z), 0)
    b.box((0, 0, 0.45), (0.42, 1.50, 0.86), VARNISH, DARKW)
    b.box((0, 0, 0.90), (0.48, 1.58, 0.05), VARNISH, MAHO, bevel=0.014)
    for y in (-0.50, 0, 0.50):
        b.box((0.215, y, 0.46), (0.02, 0.44, 0.70), VARNISH, MAHO, bevel=0.01)
        b.ring((0.232, y, 0.46), 0.12, 0.012, BRASS, GOLD, 12, 5, axis="x")
        b.ball((0.24, y + 0.17, 0.46), 0.018, BRASS, GOLD, 7)
    w = b.at((0, 0, 0), 90)
    shelf_row(w, -0.72, -0.12, 0.05, 0.925, BOTTLES, r)
    shelf_row(w, 0.30, 0.72, 0.05, 0.925, BOTTLES, r)
    b.lathe([(0.10, 0), (0.12, 0.01), (0.12, 0.02), (0, 0.02)], (0.02, 0.10, 0.925), BRASS, CHROME, 14)                     # tray with glasses
    for q in range(3):
        b.lathe([(0.025, 0), (0.03, 0.07), (0.027, 0.07), (0.02, 0.012), (0, 0.012)], (0.02 + 0.055 * math.cos(q * 2.1), 0.10 + 0.055 * math.sin(q * 2.1), 0.945), GLASS, (0.75, 0.80, 0.80), 8)
    portrait(At(i, (-3.335, -0.62, Z + 1.60), -90), 0.74, 0.92)
    a = At(i, (-3.335, 0.32, Z + 1.62), -90)                          # small sea picture beside it
    frame_picture(a, 0.56, 0.44, GOLD, lin("#D98A4A", 1.2))
    n_ = (0, 1, 0)
    a.flat([(-0.28, 0.024, -0.22), (0.28, 0.024, -0.22), (0.28, 0.024, -0.04), (-0.28, 0.024, -0.04)], FABRIC, lin("#2A5A6E", 1.2), n_)
    a.disc((0.13, 0.0235, -0.02), 0.075, 0.075, FABRIC, lin("#F0D070", 1.2), n_)
    a.flat([(-0.20, 0.026, -0.03), (0.06, 0.026, -0.03), (0.02, 0.026, -0.09), (-0.16, 0.026, -0.09)], FABRIC, LACQ, n_)
    a.flat([(-0.12, 0.026, -0.03), (-0.02, 0.026, -0.03), (-0.02, 0.026, 0.03), (-0.12, 0.026, 0.03)], FABRIC, BURG, n_)
    a.flat([(-0.09, 0.027, 0.03), (-0.06, 0.027, 0.03), (-0.07, 0.027, 0.09), (-0.10, 0.027, 0.09)], FABRIC, LACQ, n_)
    sf = At(i, (-3.05, -1.95, Z), 0)
    sf.box((0, 0, 0.06), (0.60, 0.84, 0.12), VARNISH, DARKW)
    for s_, c_ in (((0.58, 0.07, 1.0), (0, -0.365, 0.62)), ((0.58, 0.07, 1.0), (0, 0.365, 0.62)), ((0.58, 0.80, 0.07), (0, 0, 1.09)), ((0.58, 0.80, 0.07), (0, 0, 0.155)), ((0.05, 0.80, 1.0), (-0.265, 0, 0.62))):
        sf.box(c_, s_, STEEL, lin("#2E4A3C", 1.3), bevel=0.012)
    sf.box((-0.02, 0, 0.62), (0.50, 0.66, 0.02), STEEL, IRON, bevel=0)
    for y in range(3):
        for z in range(3 - (y == 2)):
            for x in range(2):
                ingot(sf, (0.02 + 0.09 * x, -0.21 + 0.21 * y, 0.632 + 0.043 * z), 90)
    for y in range(4):
        for x in range(2):
            cash(sf, (0.03 + 0.15 * x, -0.24 + 0.16 * y, 0.19), 0, 4 + (x * 3 + y * 5) % 6)
    do = sf.at((0.29, -0.40, 0.62), 0)                              # its door stands open along the wall side
    g = At(i, do.p((0.0, 0, 0)), 0)
    g.box((0.36, 0.0, 0), (0.72, 0.09, 0.94), STEEL, lin("#2E4A3C", 1.3), bevel=0.014)
    g.box((0.36, 0.055, 0), (0.60, 0.03, 0.80), STEEL, shade(CHROME, 0.7), bevel=0.01)
    for z in (-0.28, 0, 0.28):
        g.rod([(0.62, 0.055, z), (0.77, 0.055, z)], 0.022, BRASS, CHROME, 7)
    i.solid((-3.05, -1.95, Z + 0.57), (0.60, 0.84, 1.14))
    i.solid((-3.12, -0.62, Z + 0.47), (0.48, 1.58, 0.94))
    money_bag(At(i, (0, 0, 0)), (-2.55, -1.20, Z), 1.0, yaw=20)
    money_bag(At(i, (0, 0, 0)), (-2.62, -2.10, Z + 1.13 - 1.13), 0.9, yaw=-30)
    money_bag(At(i, (0, 0, 0)), (-3.05, -1.98, Z + 1.13), 0.85, yaw=10)
    # ---- sofa, violin case with a surprise, radio cabinet along the right wall
    n = club_chair(i, (1.38, -2.02, Z), 90, BURG, seats=2, w=0.92)
    i.solid((1.38, -2.06, Z + 0.4), (n, 0.80, 0.8))
    SEATS.on((-2.62, 0.45, Z), -30, 0.08, 0, 0, 0.45)             # G-331: the armchair behind the desk, the two places of the sofa
    for q in (-1, 1):
        SEATS.on((1.38, -2.02, Z), 90, 0.08, q * (n - 0.36) / 4, 0, 0.45)
    v = At(i, (0.12, -2.12, Z + 0.004), 98)                        # G-331: it lay on the sofa; now on the floor beside it, so one can sit there
    violin_case(v, open_=True)
    i.solid((0.15, -2.12, Z + 0.2), (0.50, 0.84, 0.4))
    c = At(i, (-0.55, -2.22, Z), 90)
    c.box((0, 0, 0.42), (0.80, 0.44, 0.84), VARNISH, MAHO, bevel=0.03)
    c.box((0, 0.225, 0.52), (0.60, 0.02, 0.44), FABRIC, OAK, bevel=0)
    for q in range(5):
        c.box((-0.24 + 0.12 * q, 0.24, 0.52), (0.03, 0.02, 0.46), VARNISH, DARKW, bevel=0.005)
    for q in (-0.15, 0, 0.15):
        c.lathe([(0.03, 0), (0.028, 0.02), (0, 0.025)], (q, 0.225, 0.22), BRASS, GOLD, 9, rot=(-math.pi / 2, 0, 0))
    c.box((-0.02, 0.0, 0.88), (0.44, 0.38, 0.09), VARNISH, DARKW, bevel=0.01)                          # gramophone
    c.lathe([(0, 0.012), (0.15, 0.012), (0.155, 0.0)], (-0.02, 0, 0.925), VARNISH, LACQ, 18)
    c.lathe([(0, 0.016), (0.045, 0.014)], (-0.02, 0, 0.925), FABRIC, BURG, 10)
    c.pipe([(0.17, -0.12, 0.92), (0.17, -0.12, 1.06), (0.10, -0.08, 1.12), (0.0, 0.0, 1.10)], 0.014, BRASS, GOLD, 7)
    c.lathe([(0.022, 0), (0.035, 0.10), (0.07, 0.20), (0.15, 0.30), (0.24, 0.36), (0.25, 0.355), (0.14, 0.28), (0.05, 0.16), (0, 0.10)], (0.16, -0.12, 1.06), BRASS, GOLD, 14, rot=(-0.75, 0.2, 0))
    i.solid((-0.55, -2.22, Z + 0.45), (0.80, 0.46, 0.9))
    # ---- card table with three chairs in the corner by the door
    t = At(i, (1.42, 1.42, Z))
    t.lathe([(0.30, 0), (0.30, 0.04), (0.10, 0.08), (0.06, 0.16), (0.07, 0.40), (0.05, 0.60), (0.12, 0.70)], (0, 0, 0), VARNISH, DARKW, 14)
    t.lathe([(0.0, 0.70), (0.56, 0.70), (0.60, 0.72), (0.60, 0.76), (0.56, 0.78), (0.53, 0.77)], (0, 0, 0), VARNISH, MAHO, 24)
    t.disc((0, 0, 0.771), 0.54, 0.54, FABRIC, FELT, seg=24)
    for q in range(8):
        t.ball((0.60 * math.cos(TAU * q / 8), 0.60 * math.sin(TAU * q / 8), 0.74), 0.012, BRASS, GOLD, 6)
    for q in range(4):
        w = TAU * q / 4 + 0.5
        for m in range(5):
            u = t.at((0.40 * math.cos(w) - 0.03 * (m - 2) * math.sin(w), 0.40 * math.sin(w) + 0.03 * (m - 2) * math.cos(w), 0.773 + m * 0.0012), math.degrees(w) + (m - 2) * 9)
            u.box((0, 0, 0), (0.085, 0.058, 0.001), FABRIC, PAPER if q % 2 else BURG, bevel=0)
            if q % 2:
                u.disc((0.02, 0.0, 0.0008), 0.010, 0.013, FABRIC, BURG if m % 2 else LACQ, seg=6)
    with gone(i):                                                # G-331: the stacks of chips and the notes are off the table; cards, bottle and glasses stay
        for q, (x, y, n_, ti) in enumerate(((0.10, 0.02, 6, BURG), (0.05, -0.08, 4, LACQ), (-0.05, 0.03, 8, lin("#2A5A8A", 1.3)), (-0.09, -0.06, 3, CREAM), (0.02, 0.10, 5, GOLD), (0.26, -0.22, 7, BURG), (-0.28, 0.2, 5, LACQ))):
            for m in range(n_):
                t.lathe([(0.021, 0), (0.021, 0.007), (0, 0.007)], (x + r.uniform(-0.003, 0.003), y + r.uniform(-0.003, 0.003), 0.772 + 0.0075 * m), PAINT, ti, 6)
        cash(t, (-0.02, -0.02, 0.772), 30, 2)
    i.bottle(t.p((0.30, 0.18, 0.772)), 0.27, BOTTLES[1], 0.04, label=PAPER)
    for q in ((0.22, 0.30), (-0.30, -0.15)):
        t.lathe([(0.024, 0), (0.03, 0.08), (0.027, 0.08), (0.02, 0.02), (0, 0.02)], (*q, 0.772), GLASS, (0.70, 0.48, 0.25), 8)
    for w in (75, 165, -70):
        q = math.radians(w)
        wood_chair(i, (1.42 + 0.76 * math.cos(q), 1.42 + 0.76 * math.sin(q), Z), w + 180, DARKW, BURG)
        SEATS.on((1.42 + 0.76 * math.cos(q), 1.42 + 0.76 * math.sin(q), Z), w + 180, 0.03, 0, 0, 0.51)
    i.solid((1.42, 1.50, Z + 0.4), (1.15, 1.50, 0.8))
    # hat left on the table (G-331: it lay on a chair, where one sits now)
    u = At(i, (1.38, 1.44, Z + 0.773))
    fedora(u, LACQ, BURG)
    # ---- book case on the left wall
    k = At(i, (-1.15, 2.42, Z), 180)
    for x in (-0.78, 0, 0.78):
        k.box((x, 0, 1.0), (0.05, 0.28, 2.0), VARNISH, DARKW, bevel=0.008)
    for z in (0.06, 0.45, 0.84, 1.23, 1.62, 2.0):
        k.box((0, 0, z), (1.62, 0.28, 0.04), VARNISH, DARKW if z > 0.1 else MAHO, bevel=0.008)
    k.box((0, 0, 2.06), (1.74, 0.34, 0.08), VARNISH, MAHO, bevel=0.02)
    k.box((0, -0.13, 1.0), (1.56, 0.02, 1.95), VARNISH, MAHO, bevel=0)
    for n_, z in enumerate((0.08, 0.47, 0.86, 1.25, 1.64)):
        if n_ != 3:
            shelf_row(k, -0.74, -0.04, 0.0, z, "books" if n_ != 2 else BOTTLES, r, 0.18)
        if n_ != 1:
            shelf_row(k, 0.05, 0.74, 0.0, z, "books", r, 0.18)
    bust = k.at((-0.38, 0.0, 1.25))
    bust.lathe([(0.09, 0), (0.09, 0.03), (0.04, 0.06), (0.05, 0.09)], (0, 0, 0), VARNISH, LACQ, 10)
    bust.cushion((0, 0, 0.13), (0.20, 0.11, 0.10), PAINT, CREAM, seg=3)
    bust.cushion((0, 0, 0.235), (0.105, 0.12, 0.15), PAINT, CREAM, seg=3, r=0.05)
    bust.ball((0, 0.066, 0.23), 0.022, PAINT, CREAM, 6)
    globe = k.at((0.40, 0.02, 0.47))
    globe.lathe([(0.07, 0), (0.075, 0.015), (0.015, 0.03), (0.012, 0.06)], (0, 0, 0), BRASS, GOLD, 10)
    globe.ball((0, 0, 0.17), 0.10, PAINT, lin("#3F7A8A", 1.3), 10)
    globe.ring((0, 0, 0.17), 0.112, 0.006, BRASS, GOLD, 14, 4, axis="y")
    i.solid((-1.15, 2.42, Z + 1.0), (1.70, 0.32, 2.1))
    # ---- lamps: chandelier, wall lamps, curtains, trophy fish
    c = At(i, (0.45, -0.35, CEIL))
    c.lathe([(0.12, 0), (0.10, -0.03), (0.02, -0.05), (0.018, -0.16), (0.06, -0.20), (0.03, -0.26), (0, -0.27)], (0, 0, 0), BRASS, GOLD, 12)
    c.ring((0, 0, -0.19), 0.36, 0.014, BRASS, GOLD, 20, 6)
    for q in range(8):
        w = TAU * q / 8
        e = V((math.cos(w), math.sin(w), 0))
        c.pipe([e * 0.04 + V((0, 0, -0.21)), e * 0.2 + V((0, 0, -0.25)), e * 0.36 + V((0, 0, -0.19))], 0.009, BRASS, GOLD, 5)
        c.lathe([(0.035, 0), (0.03, 0.015), (0.012, 0.02)], e * 0.36 + V((0, 0, -0.18)), BRASS, GOLD, 8)
        c.lathe([(0.012, 0), (0.028, 0.04), (0.022, 0.08), (0, 0.11)], e * 0.36 + V((0, 0, -0.165)), GLOW, lin("#FFD590"), 7)
        c.lathe([(0, -0.05), (0.012, -0.03), (0, 0)], e * 0.36 + V((0, 0, -0.205)), GLASS, (0.9, 0.95, 0.95), 5)
    for p, n_ in (((-3.33, -1.25, 3.05), (1, 0, 0)), ((-3.33, 0.02, 3.05), (1, 0, 0)), ((2.33, 0.42, 3.05), (-1, 0, 0)), ((2.33, -1.42, 3.05), (-1, 0, 0)), ((-0.5, -2.58, 3.05), (0, 1, 0)), ((-0.42, 2.58, 3.05), (0, -1, 0))):
        wall_lamp(i, p, n_)
    for s in (1, -1):
        for a_, b_ in zip(W, W[1:]):
            L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            for t0, t1 in ((0.42, 1.22), (1.66, 2.46)):
                if s > 0 and a_[0] < -1 and True or (s > 0 and a_[0] > -1 and t0 < 1 and False):
                    pass
                for e, sg in ((t0, 1), (t1, -1)):                    # tied curtains
                    rows = []
                    for z, w in ((3.42, 0.20), (3.0, 0.17), (2.72, 0.09), (2.64, 0.075), (2.35, 0.13)):
                        rows.append([])
                        for m in range(7):
                            u = e - sg * 0.09 + sg * w * m / 6
                            x, y = lerp(a_[0], b_[0], u / L), lerp(a_[1], b_[1], u / L) - 0.10 - 0.022 * (m % 2)
                            rows[-1].append((x, s * y, z))
                    i.sheet_of(rows, FABRIC, lin("#A3182C", 1.3), n=(0, -s, 0), two=False)
                u = (t0 + t1) / 2 / L
                m = V((lerp(a_[0], b_[0], u), s * (lerp(a_[1], b_[1], u) - 0.12), 3.44))
                i.pipe([m - V((0.55, s * 0.0, 0)), m + V((0.55, 0, 0))], 0.013, BRASS, GOLD, 6, caps=True)
    fish_trophy(At(i, (2.30, 1.25, Z + 2.13), 90))


def fedora(a, tint, band):
    a.k.sheet_of([[a.p((q * math.cos(t) * 1.12, q * math.sin(t), z + 0.018 * math.cos(2 * t) * (q > 0.12))) for t in [TAU * i / 14 for i in range(15)]] for q, z in ((0.165, 0.012), (0.115, 0.0), (0.095, 0.01), (0.09, 0.06), (0.075, 0.11), (0.03, 0.10), (0.0, 0.095))], FABRIC, tint, n=(0, 0, 1), two=False)
    a.k.sheet_of([[a.p((q * math.cos(t) * 1.12, q * math.sin(t), z)) for t in [TAU * i / 14 for i in range(15)]] for q, z in ((0.0975, 0.012), (0.0945, 0.040))], FABRIC, band, outward=a.p((0, 0, 0.02)))


def violin_case(a, open_=False, tint=LACQ):
    """Case of a violin about 0.8 long along x; open: stuffed with notes."""
    f = lambda t: 0.075 + 0.075 * math.sin(math.pi * min(1, max(0, (t - 0.0) / 0.42))) ** 0.7 * (1 if t < 0.42 else 0) + (0.125 * math.sin(math.pi * min(1, max(0, (t - 0.40) / 0.60))) ** 0.6 if t > 0.40 else 0)
    T = [i / 14 for i in range(15)]
    w = [0.02 if i == 0 else 0.03 if i == 14 else max(0.055, f(t)) for i, t in enumerate(T)]
    P = [(-0.40 + 0.80 * t, q) for t, q in zip(T, w)] + [(-0.40 + 0.80 * t, -q) for t, q in reversed(list(zip(T, w)))]
    n = len(P)

    def tray(b, h, inner):
        for i in range(n):
            p, q = P[i], P[(i + 1) % n]
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0)
            b.flat([(*p, 0), (*q, 0), (*q, h), (*p, h)], VARNISH, tint, (q[1] - p[1] if False else m[0] * 0.3, m[1] * 3 + (0.001), 0))
        b.k.poly([b.p((*p, 0)) for p in P], VARNISH, tint, b.R @ V((0, 0, -1)))
        b.k.poly([b.p((*p, h * (0.5 if inner else 1))) for p in P], FABRIC if inner else VARNISH, BURG if inner else tint, b.R @ V((0, 0, 1)))
        b.pipe([(*p, h) for p in P], 0.006, BRASS, GOLD, 4, closed=True)
    tray(a, 0.075, open_)
    if open_:
        b = At(a.k, a.p((0, -0.16, 0.10)), rot=a.R @ Matrix.Rotation(math.radians(100), 3, "X"))
        tray(b, 0.04, True)
        for i in range(7):
            cash(a, (-0.27 + 0.085 * i, 0.03 * (-1) ** i, 0.04), 60 + 13 * i, 1 + (i > 2))


def fish_trophy(a, tint=lin("#4F7F8A", 1.3)):
    """Mounted fish; +y looks away from the wall."""
    a.lathe([(0.24, 0), (0.24, 0.02), (0.20, 0.035), (0, 0.035)], (0, 0, 0), VARNISH, DARKW, 18, rot=Matrix.Rotation(-math.pi / 2, 3, "X"))
    a.k.sheet_of([[a.p((-0.30 + 0.62 * t, 0.09 + 0.055 * w * math.cos(q), 0.10 * w * math.sin(q) + 0.05 * math.sin(math.pi * t))) for q in [TAU * i / 10 for i in range(11)]] for t, w in ((0, 0.2), (0.06, 0.55), (0.2, 0.95), (0.4, 1.0), (0.65, 0.7), (0.85, 0.32), (0.93, 0.22), (1, 0.25))], VARNISH, tint, outward=a.p((0, 0.09, 0.03)))
    a.flat([(0.28, 0.09, 0.02), (0.44, 0.10, 0.14), (0.39, 0.10, 0.02), (0.44, 0.10, -0.10)], VARNISH, shade(tint, 0.7), (0, 1, 0))
    a.flat([(-0.05, 0.09, 0.13), (0.12, 0.09, 0.12), (0.06, 0.09, 0.22)], VARNISH, shade(tint, 0.7), (0, 1, 0))
    a.ball((-0.24, 0.135, 0.035), 0.018, PAINT, CREAM, 7)
    a.ball((-0.245, 0.150, 0.035), 0.008, PAINT, LACQ, 6)
    a.box((0, 0.042, -0.17), (0.16, 0.012, 0.05), BRASS, GOLD, bevel=0.004)


def decks(i):
    """Things on the open decks."""
    r = random.Random(8)
    # by the front door: palms, velvet ropes, luggage
    for y, sd in ((1.42, 3), (-1.75, 4)):
        palm(i, (2.84, y, Z), 1.0, 11, 0.44, 0.10, LACQ, LEAF, 0.19, VARNISH, sd)
        i.solid((2.82, y, Z + 0.4), (0.42, 0.42, 0.8))
    b = At(i, (2.86, 2.16, Z), 8)
    for z, s, t in ((0.0, (0.34, 0.62, 0.24), lin("#7A4A26", 1.3)), (0.245, (0.30, 0.54, 0.20), BURG), (0.45, (0.24, 0.42, 0.15), lin("#B08A54", 1.2))):
        c = b.at((0, 0, z), r.uniform(-10, 10))
        c.box((0, 0, s[2] / 2), s, FABRIC, t, bevel=0.02)
        for y in (-0.3, 0.3):
            c.box((0, y * s[1], s[2] / 2), (s[0] + 0.008, 0.035, s[2] + 0.008), VARNISH, DARKW, bevel=0.004)
        c.pipe([(s[0] / 2, -0.06, s[2] * 0.55), (s[0] / 2 + 0.04, -0.03, s[2] * 0.6), (s[0] / 2 + 0.04, 0.03, s[2] * 0.6), (s[0] / 2, 0.06, s[2] * 0.55)], 0.01, VARNISH, DARKW, 5)
    # aft deck to port: two armchairs, table with champagne
    club_chair(i, (-7.35, 1.35, Z), -10, lin("#D8C9A2", 1.2), 0.80)
    club_chair(i, (-5.75, 1.75, Z), 190, lin("#D8C9A2", 1.2), 0.80)
    SEATS.on((-7.35, 1.35, Z), -10, 0.08, 0, 0, 0.45)
    SEATS.on((-5.75, 1.75, Z), 190, 0.08, 0, 0, 0.45)
    i.solid((-7.35, 1.35, Z + 0.4), (0.8, 0.8, 0.8))
    i.solid((-5.75, 1.75, Z + 0.4), (0.8, 0.8, 0.8))
    t = At(i, (-6.55, 1.62, Z))
    t.lathe([(0.20, 0), (0.20, 0.03), (0.04, 0.06), (0.035, 0.48), (0.10, 0.52)], (0, 0, 0), BRASS, GOLD, 12)
    t.lathe([(0, 0.52), (0.34, 0.52), (0.36, 0.535), (0.34, 0.55), (0, 0.55)], (0, 0, 0), VARNISH, MAHO, 20)
    t.lathe([(0.09, 0), (0.12, 0.18), (0.135, 0.19), (0.125, 0.2), (0.11, 0.17), (0, 0.17)], (-0.08, 0.05, 0.55), BRASS, CHROME, 14)
    i.bottle(t.p((-0.05, 0.05, 0.64)), 0.32, BOTTLES[0], 0.045, rot=(0.25, 0.2, 0), label=GOLD)
    for q in ((0.18, 0.10), (0.14, -0.16)):
        t.lathe([(0.035, 0), (0.005, 0.01), (0.005, 0.08), (0.05, 0.12), (0.045, 0.12), (0, 0.085)], (*q, 0.55), GLASS, (0.85, 0.8, 0.55), 9)
    i.solid(t.p((0, 0, 0.3)), (0.66, 0.66, 0.6))
    # under the stairs: juice that is no juice, the cement shoes
    for x, y, z, s, yaw in ((-3.98, -1.55, 0, (0.62, 0.46, 0.42), 0.05), (-4.02, -2.10, 0, (0.60, 0.44, 0.42), -0.08), (-4.0, -1.80, 0.43, (0.56, 0.44, 0.38), 0.25)):
        i.crate((x, y, Z + z), s, shade(OAK, r.uniform(0.85, 1.1)), yaw)
    i.text("MEYVE SUYU", 0.085, (-4.305, -1.55, Z + 0.225), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.008, PAINT, BURG, 0.002)
    i.solid((-4.0, -1.82, Z + 0.42), (0.66, 1.08, 0.84))
    c = At(i, (-4.85, -1.95, Z), 30)
    c.lathe([(0.17, 0), (0.21, 0.24), (0.225, 0.25), (0.215, 0.26), (0.20, 0.235), (0, 0.235)], (0, 0, 0), STEEL, IRON, 14)
    c.disc((0, 0, 0.238), 0.20, 0.20, PAINT, lin("#8E8C86", 1.2), seg=14)
    for s in (-1, 1):
        c.cushion((0.03, s * 0.065, 0.27), (0.24, 0.085, 0.08), VARNISH, LACQ, seg=3, r=0.03)
        c.lathe([(0.042, 0), (0.046, 0.05), (0.038, 0.05), (0.03, 0.01), (0, 0.01)], (-0.05, s * 0.065, 0.285), VARNISH, LACQ, 8)
    i.barrel((-5.35, -2.15, Z), 0.25, 0.66, shade(OAK, 0.8), GOLD)
    i.solid((-5.35, -2.15, Z + 0.33), (0.5, 0.5, 0.66))
    lifebuoy(i, (-3.46, 0.26 - 0.02, Z + 1.62), (-1, 0, 0), 0.26, BURG) if False else None
    lifebuoy(i, (-3.46, -0.62, Z + 1.55), (-1, 0, 0), 0.30, BURG)
    # ---- upper deck: loungers, table (G-331: the money that was counted on it is gone, the bag beside it stays)
    for y in (0.95, 1.95):
        a = At(i, (-2.75, y, UP), 0)
        for s in (-1, 1):
            a.box((0.0, s * 0.30, 0.26), (1.50, 0.05, 0.06), VARNISH, MAHO)
            for x in (-0.62, 0.62):
                a.box((x, s * 0.30, 0.12), (0.05, 0.05, 0.24), VARNISH, MAHO)
            a.box((0.52, s * 0.30, 0.42), (0.06, 0.05, 0.34), VARNISH, MAHO, rot=(0, 0.4, 0))
        a.cushion((-0.22, 0, 0.33), (1.10, 0.56, 0.12), FABRIC, CREAM, r=0.05)
        a.cushion((0.52, 0, 0.52), (0.62, 0.56, 0.12), FABRIC, CREAM, rot=(0, -0.75, 0), r=0.05)
        a.cushion((0.66, 0, 0.75), (0.24, 0.42, 0.12), FABRIC, BURG, rot=(0, -0.75, 0), r=0.05)
        for q in range(3):
            a.box((-0.60 + 0.35 * q, 0, 0.386), (0.10, 0.565, 0.012), FABRIC, BURG, bevel=0)
        i.solid((-2.75, y, UP + 0.3), (1.5, 0.64, 0.6))
        sd = 1 if y > 1.5 else -1                                # one sits across it, the feet on the deck: the outer one looks to the sea, the inner one to the deck
        SEATS.on((-2.75, y, UP), 0, -0.22, -0.08 * sd, 90 * sd, 0.39)
    a = At(i, (-1.35, 1.50, UP))
    a.lathe([(0.20, 0), (0.20, 0.03), (0.04, 0.06), (0.035, 0.52), (0.10, 0.56)], (0, 0, 0), BRASS, GOLD, 12)
    a.lathe([(0, 0.56), (0.34, 0.56), (0.36, 0.575), (0.34, 0.59), (0, 0.59)], (0, 0, 0), VARNISH, MAHO, 20)
    with gone(i):                                                # G-331: nothing is counted on it any more
        for q in range(6):
            cash(a, (0.17 * math.cos(q * 1.05), 0.17 * math.sin(q * 1.05), 0.59), q * 50, 2 + q % 4)
    i.solid((-1.35, 1.50, UP + 0.3), (0.66, 0.66, 0.6))
    money_bag(a, (0.42, 0.42, 0), 1.0, yaw=-60)
    cowl(i, (-0.35, 1.95, UP), 0, 0.12, 0.72, LACQ)
    i.solid((-0.35, 1.95, UP + 0.4), (0.4, 0.4, 0.8))
    lifebuoy(i, (0.05, 0.93, UP + 1.45), (-1, 0, 0), 0.24, BURG)
    # ---- wheelhouse
    a = At(i, (2.18, 0, UP))
    a.box((0, 0, 0.42), (0.44, 2.30, 0.84), VARNISH, DARKW)
    a.box((-0.02, 0, 0.87), (0.52, 2.36, 0.06), VARNISH, MAHO, bevel=0.014)
    a.box((-0.12, 0, 0.95), (0.06, 1.0, 0.16), VARNISH, DARKW, rot=(0, -0.3, 0))
    for y in (-0.36, -0.12, 0.12, 0.36):
        a.lathe([(0.085, 0), (0.09, 0.012), (0.075, 0.018)], (-0.15, y, 0.955), BRASS, GOLD, 14, rot=(0, -math.pi / 2 - 0.3, 0))
        a.disc((-0.168, y, 0.962), 0.075, 0.075, PAINT, PAPER, n=(-1, 0, 0.31), seg=12)
        q = r.uniform(0.4, 2.6)
        a.rod([(-0.172, y, 0.963), (-0.170, y + 0.055 * math.cos(q), 0.963 + 0.055 * math.sin(q))], 0.004, PAINT, LACQ, 4)
    helm(i, (1.72, 0.0, UP), 0, 0.34)
    for y, c in ((-0.68, GOLD), (0.68, GOLD)):                    # engine telegraph, compass
        a.lathe([(0.07, 0), (0.05, 0.03), (0.04, 0.16)], (-0.05, y, 0.90), BRASS, c, 10)
        a.lathe([(0.10, -0.05), (0.11, 0), (0.10, 0.05), (0, 0.05)], (-0.05, y, 1.13), BRASS, c, 14, rot=(math.pi / 2, 0, 0))
        a.lathe([(0.10, 0.05), (0, 0.051)], (-0.05, y, 1.13), PAINT, PAPER, 14, rot=(math.pi / 2, 0, 0))
        a.rod([(-0.05, y - 0.06, 1.13), (-0.12, y - 0.06, 1.30)], 0.012, BRASS, c, 6)
    a.box((0.02, -0.98, 0.903), (0.40, 0.30, 0.006), FABRIC, PAPER, bevel=0)
    a.rod([(-0.12, -1.05, 0.92), (0.1, -0.9, 0.92)], 0.008, BRASS, GOLD, 5)
    i.solid((2.16, 0, UP + 0.45), (0.52, 2.36, 0.9))
    i.solid((1.76, 0, UP + 0.55), (0.34, 0.5, 1.1))
    st = At(i, (0.95, 0.88, UP))
    st.lathe([(0.17, 0), (0.17, 0.03), (0.03, 0.05), (0.03, 0.62), (0.12, 0.64)], (0, 0, 0), BRASS, GOLD, 12)
    st.cushion((0, 0, 0.69), (0.38, 0.38, 0.11), FABRIC, BURG, seg=4)
    i.solid((0.95, 0.88, UP + 0.35), (0.4, 0.4, 0.7))
    SEATS.add(0.95, 0.88, UP, 0, 0.745, "Bar")                    # high stool in the wheelhouse, he looks ahead
    c = At(i, (1.30, 0, UP + 2.42))
    c.lathe([(0.10, 0), (0.10, -0.03), (0.05, -0.05)], (0, 0, 0), BRASS, GOLD, 12)
    c.lathe([(0.14, -0.05), (0.13, -0.10), (0.07, -0.14), (0, -0.15)], (0, 0, 0), GLOW, lin("#FFD9A0"), 12)
    wall = At(i, (0.15, -0.95, UP + 1.45), -90)
    wall.box((0, 0.01, 0), (0.42, 0.012, 0.34), FABRIC, lin("#D8C79A", 1.2), bevel=0)
    for q in range(5):
        wall.disc((r.uniform(-0.15, 0.15), 0.018, r.uniform(-0.12, 0.12)), r.uniform(0.02, 0.05), r.uniform(0.015, 0.04), FABRIC, lin("#8A9A5A", 1.2), n=(0, 1, 0), seg=7)
    wall.pipe([(-0.16, 0.022, -0.1), (-0.04, 0.022, 0.02), (0.05, 0.022, -0.03), (0.14, 0.022, 0.1)], 0.004, FABRIC, BURG, 4)


def night(n):
    c0 = UP + 2.42 + 0.15
    # mast on the wheelhouse, yard, lamps
    n.lathe([(0.10, 0), (0.09, 0.05), (0.055, 0.10), (0.045, 1.0), (0.035, 2.1), (0.05, 2.14), (0.0, 2.2)], (0.75, 0, c0), VARNISH, MAHO, 10)
    n.pipe([(0.75, -0.8, c0 + 1.45), (0.75, 0.8, c0 + 1.45)], 0.022, VARNISH, MAHO, 7, caps=True)
    for z, t in ((1.05, "#FFE9B8"), (1.80, "#FF5A3A")):
        n.lathe([(0.05, 0), (0.06, 0.02), (0.02, 0.03)], (0.84, 0, c0 + z - 0.05), BRASS, GOLD, 8)
        n.ball((0.84, 0, c0 + z + 0.03), 0.055, GLOW, lin(t), 8)
    # searchlight
    a = At(n, (2.0, 0, c0), 0)
    a.lathe([(0.10, 0), (0.09, 0.03), (0.03, 0.05), (0.03, 0.14)], (0, 0, 0), BRASS, GOLD, 10)
    a.ring((0, 0, 0.32), 0.19, 0.016, BRASS, GOLD, 14, 5, axis="x")
    a.lathe([(0.0, -0.14), (0.10, -0.12), (0.17, 0.0), (0.18, 0.12), (0.165, 0.12)], (0, 0, 0.32), BRASS, GOLD, 14, rot=(0, math.pi / 2, 0))
    a.disc((0.115, 0, 0.32), 0.165, 0.165, GLOW, lin("#FFF0C8"), n=(1, 0, 0))
    # string of bulbs: mast - funnel - stern, mast - bow
    top = V((0.75, 0, c0 + 2.05))
    n.bulbs([top, (-1.90, 0, UP + 1.98), (-3.6, 0, UP + 1.45)], "#FFD9A0", 0.40, 0.03, sag=0.10)
    n.bulbs([top, (8.45, 0, 3.05)], "#FFD9A0", 0.44, 0.03, sag=0.55)
    n.pipe([(-3.6, 0, UP + 1.0), (-3.6, 0, UP + 1.5)], 0.014, BRASS, GOLD, 5)
    for s in (1, -1):
        n.pipe([top, (0.0, s * 2.62, UP + 1.0)], 0.006, STEEL, IRON, 4)
        n.pipe([(0.75, s * 0.78, c0 + 1.45), (0.95, s * 1.4, c0)], 0.006, STEEL, IRON, 4)
    # lanterns at the openings, port and starboard lamps
    for s, t in ((1, "#FF4030"), (-1, "#40E070")):
        n.box((2.0, s * 1.36, UP + 2.18), (0.30, 0.10, 0.18), BRASS, GOLD, bevel=0.02)
        n.ball((2.06, s * 1.44, UP + 2.18), 0.065, GLOW, lin(t), 8)
        for xx, y in [p for p in POSTS if p[1] * s > 0]:
            q = -0.16 if xx < 4 else 0.16
            n.pipe([(xx, y, Z + 1.12), (xx, y, Z + 1.98), (xx + q * 0.5, y, Z + 2.08), (xx + q, y, Z + 2.05)], 0.016, BRASS, GOLD, 6)
            n.lantern((xx + q, y, Z + 2.05), GOLD, "#FFC46B", 1.1)
        n.lantern((2.75, s * 1.15 - 0.5, CEIL - 0.03), GOLD, "#FFD08A", 1.1)
        n.lantern((-3.62, 0.62 if s < 0 else 2.52, CEIL - 0.02), GOLD, "#FFD08A", 1.0)
    f = flag(n, (-8.32, 0, 2.05), 1.75, (1.15, 0.72), LACQ, [LACQ, LACQ], (-0.8, -0.6))
    # mark on the flag: hat and moustache
    for sd in (1, -1):
        w = V((0.6, -0.8, 0)) * sd * 0.006
        P = lambda u, v: f(u, v) + w
        for pts, t in (([(0.25, 0.42), (0.75, 0.42), (0.75, 0.50), (0.25, 0.50)], CREAM), ([(0.36, 0.42), (0.40, 0.18), (0.50, 0.23), (0.60, 0.18), (0.64, 0.42)], CREAM), ([(0.36, 0.42), (0.37, 0.34), (0.63, 0.34), (0.64, 0.42)], BURG),
                       ([(0.50, 0.62), (0.30, 0.80), (0.24, 0.68)], CREAM), ([(0.50, 0.62), (0.70, 0.80), (0.76, 0.68)], CREAM)):
            n.poly([P(*q) + (w * 0.8 if t is BURG else V((0, 0, 0))) for q in pts], FABRIC, t, w)
    fl = [BURG, GOLD, CREAM, LACQ]
    for i in range(9):                                            # small flags between the mast and the stern rail
        a, b = V((0.75, 0.0, c0 + 1.9)), V((-3.6, 1.6, UP + 1.02))
        p, q = a.lerp(b, (i + 0.3) / 9), a.lerp(b, (i + 0.75) / 9)
        n.sheet_of([[p, q], [(p + q) / 2 - V((0, 0, 0.24)), (p + q) / 2 - V((0, 0, 0.24)) + V((0.01, 0, 0))]], FABRIC, fl[i % 4], n=(0.3, 1, 0), two=True)
    n.pipe([V((0.75, 0.0, c0 + 1.9)), V((-3.6, 1.6, UP + 1.02))], 0.005, FABRIC, CREAM, 4)


def boarding(s):
    k = gangplank(s, "SM_Ship_Rich_Boarding", 3.85, -2.36, Z + 0.005, -5.60, 1.665, 1.26, VARNISH, MAHO, (VARNISH, LACQ), (BRASS, GOLD, GOLD), BURG, light="#FFD9A0")
    a, b = V((3.85, -2.36, Z + 0.046)), V((3.85, -5.60, 1.706))      # carpet on it
    k.grid(a - V((0.45, 0, 0)), b - a, (0.90, 0, 0), FABRIC, lin("#9C1A2A", 1.3), (0, 0, 1), 0.5)
    # velvet rope across the other opening
    y = 2.66
    for z, sag in ((0.92, 0.14), (0.55, 0.10)):
        k.rope([(GAP[0], y, Z + z), (GAP[1], y - 0.10, Z + z)], 0.030, BURG, sag=sag, seg=7)
    g = At(k, (3.85, y - 0.02, Z + 0.66), 0)
    g.box((0, 0, 0), (0.52, 0.03, 0.24), VARNISH, LACQ, bevel=0.01)
    g.text("ÖZEL", 0.15, (0, 0.016, 0), BRASS, GOLD, right=(-1, 0, 0), deep=0.008, thick=0.003)
    g.text("ÖZEL", 0.15, (0, -0.016, 0), BRASS, GOLD, right=(1, 0, 0), deep=0.008, thick=0.003)
    k.solid((3.85, 2.68, Z + 0.55), (1.60, 0.14, 1.30))


def main():
    s = Ship("Mafia", 2.1)
    h = s.mesh("SM_Boat_Rich")
    hull(h)
    house(h)
    upper(h)
    outside(h)
    i = s.mesh("SM_Ship_Rich_Interior", 7000)
    salon(i)
    decks(i)
    n = s.mesh("SM_Ship_Rich_NightKit")
    night(n)
    boarding(s)
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("salon", (0.45, -0.35, 3.55), "#FFCF90", 1650, 460, cone=76, shadow=True)
    s.light("desk", (-1.9, -0.2, 3.65), "#FFD9A0", 1200, 400, cone=86)
    s.light("glow", (0.45, -0.35, 3.45), "#FFCF90", 160, 150)                               # the ceiling round the chandelier
    s.light("foredeck", (2.62, 0, 3.80), "#FFC880", 900, 460, cone=62, aim=(-42, 0))        # over the front door
    s.trader((-2.02, -0.40, Z), 0, (-1.70, -0.40, Z + 0.92), (1.50, 1.90, 1.84))
    pier = [(3.85, -5.75), (3.85, -3.0), (3.85, -0.50)]
    s.walk("customer", pier + [(2.4, -0.50), (0.4, -0.45), (-0.38, -0.40)])
    s.walk("aft", pier + [(2.4, -0.50), (0.2, 0.10), (-0.5, 1.30), (-2.6, 1.65), (-3.4, 1.65), (-4.4, 1.0), (-4.8, 0.0), (-7.5, -0.2)])
    s.walk("upper", pier + [(2.4, -0.50), (0.2, 0.10), (-0.5, 1.30), (-2.6, 1.65), (-3.4, 1.65), (-4.4, 1.0), (-4.8, 0.0), (-7.4, -0.4), (-7.5, -1.78), (-6.9, -1.78), (-3.5, -1.78), (-2.6, -1.4), (-0.8, -1.0), (-0.3, 0.0), (0.9, 0.0)])
    s.walk("bow", pier + [(3.9, 1.2), (5.0, 1.45), (6.2, 1.15)])
    s.walk("other_side", pier + [(3.85, 2.0), (3.85, 3.6)], must_fail=True)
    s.extra(seats=SEATS.check())
    fast = "fast" in sys.argv
    dark_glass(h)
    s.finish(8 if fast else 20)
    e = Z + 1.62
    shots(s, "mafia", [("out", (13.5, -12.5, 6.5), (0.6, 0, 2.4), 38), ("other", (-14, 11.5, 7.5), (-0.6, 0, 2.6), 38), ("side", (0, -24, 4.2), (0.2, 0, 3.2), 42), ("door", (2.1, -0.5, e), (-1.6, -0.1, Z + 1.05), 19),
                       ("trader", (0.35, -0.40, e), (-2.0, -0.42, Z + 1.05), 22), ("corner", (-2.6, 1.9, e + 0.2), (1.6, -0.4, Z + 0.7), 19), ("table", (-0.5, 0.1, e + 0.35), (1.5, 1.5, Z + 0.65), 20), ("upper", (-3.4, -2.2, UP + 1.75), (0.6, 0.5, UP + 0.8), 20), ("wheel", (0.35, -0.3, UP + 1.62), (2.4, 0.2, UP + 1.0), 18),
                       ("aft", (-3.7, 0.4, e + 0.1), (-7.2, -0.3, Z + 0.7), 19), ("fore", (7.4, -1.0, e + 0.2), (2.4, 0, Z + 1.1), 22), ("night", (13.0, -11.0, 5.0), (0.6, 0, 2.6), 36), ("salon_n", (2.1, 0.0, e), (-1.6, -0.3, Z + 1.05), 19)],
          [(-2.02, -0.40, Z), (3.85, 0.9, Z), (-4.6, 0.4, Z), (-0.5, -1.9, UP)], night=("night", "salon_n"))


if __name__ == "__main__":
    main()
