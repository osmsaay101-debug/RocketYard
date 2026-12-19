"""
Shore and cliff-top dressing for the dorm island (G-29): grass, shrubs, fern, beach vine, driftwood, tide-line litter, coconuts.

These are scattered many times on slightly sloped ground, so every asset is built to look right from all sides, and stems /
undersides reach down to z = -0.10 so nothing floats. Leaves and blades are thin single-sided geometry (the Unreal material is
two-sided, no alpha textures). Origin: middle of the footprint, ground at z = 0.

  blender --background --factory-startup --python build_dorm_shore_g29.py -- GrassTuftA Fern     (names optional, default all)
  extra flags: dry (only build the mesh and print size/tris), tex512 (bake small while shaping)
Blender (x, y, z) -> Unreal (x, -y, z).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import dorm_detail_kit as K  # noqa: E402
from dorm_detail_kit import Asset, shoot, style  # noqa: E402

Z = Vector((0, 0, 1))
PI = math.pi
cos, sin = math.cos, math.sin


# -- styles ------------------------------------------------------------------------------------------------------------
def plain(name, a, b, under=None, **kw):
    d = dict(wear=0.1, rough=0.7, bump=0.12, edge=0.004, dust=0.2, grime=0.3, streaks=0.0)
    d.update(kw)
    style(name, kind="plain", a=a, b=b, under=under or a, **d)


for n_, a_, b_ in (("g_lush", "#4C8A2C", "#3A6F22"), ("g_mid", "#6A9A3A", "#4E7C2C"), ("g_dark", "#2E5A2A", "#234822"),
                   ("g_lime", "#90B040", "#77983A"), ("g_yellow", "#B7B445", "#9A9738"), ("straw", "#C4AE70", "#A58F56"),
                   ("dry", "#8C6D43", "#6F5535"), ("g_olive", "#7F8751", "#676E3E"), ("pale_straw", "#D6C990", "#BBAB74")):
    plain(n_, a_, b_, dust=0.3)
for n_, a_, b_ in (("l_green1", "#3F7B32", "#2F6027"), ("l_green2", "#58903A", "#417530"), ("l_yellow", "#8FAA3C", "#74913A"),
                   ("l_dark", "#2B5429", "#224521"), ("l_brown", "#7A5C34", "#5F4527")):
    plain(n_, a_, b_, rough=0.5, bump=0.1, dust=0.12)
for n_, a_, b_ in (("f_green", "#3C7A34", "#2C612B"), ("f_light", "#6A9B3C", "#528030"), ("f_dark", "#29582C", "#1F4623"),
                   ("f_brown", "#7B6B3A", "#5E5130")):
    plain(n_, a_, b_, rough=0.6, dust=0.1)
plain("stem_green", "#6C8C3A", "#51702C", dust=0.2)
plain("v_green", "#4C8838", "#3A6E2B", rough=0.45, dust=0.15)
plain("v_dark", "#2E5A2D", "#244824", rough=0.45, dust=0.15)
plain("v_stem", "#80663E", "#5F4A2C", dust=0.25)
plain("flower_white", "#EFEBDD", "#D9D4C2", rough=0.5, dust=0.0)
plain("flower_yellow", "#E9C94A", "#CDA932", rough=0.5, dust=0.0)
plain("petal_purple", "#A24CB6", "#873A9F", under="#C486D2", rough=0.45, dust=0.0)
plain("throat_dark", "#5C1D70", "#431452", rough=0.5, dust=0.0)
plain("sw_black", "#262015", "#18150E", rough=0.4, dust=0.25)
plain("sw_olive", "#4C4B22", "#393819", rough=0.4, dust=0.3)
plain("sw_brown", "#604525", "#46321C", rough=0.45, dust=0.3)
plain("sw_green", "#3C5C2B", "#2B4620", rough=0.4, dust=0.25)
plain("bladder", "#7D7B33", "#5F5E26", rough=0.35, bump=0.05, dust=0.2)
plain("shell_white", "#E3DAC8", "#CBC0AB", rough=0.4, bump=0.2, dust=0.3)
plain("shell_pink", "#DEBBA9", "#C59D8A", rough=0.4, bump=0.2, dust=0.3)
plain("shell_brown", "#B59B79", "#8D7557", rough=0.45, bump=0.25, dust=0.3)
plain("crab", "#C1603F", "#9B4629", under="#E9C8A4", rough=0.5, bump=0.3, dust=0.2)
plain("coral", "#E8E0D2", "#D0C6B3", rough=0.85, bump=0.6, dust=0.35)
style("cap_red", like="paint_red", a="#B5382C", b="#8F2B22")
style("husk", like="wood_weathered", a="#7B6144", b="#4E3A27", under="#9C8159", wear=0.55, rough=0.92, bump=1.0, dust=0.2, grime=0.7)
plain("husk_cut", "#B39668", "#8E7449", rough=0.95, bump=0.8, dust=0.1)
plain("nut_shell", "#3E2C1D", "#2B1E14", rough=0.5, bump=0.3, dust=0.0)
plain("meat", "#EEE9DD", "#DCD6C6", rough=0.45, bump=0.1, dust=0.0, grime=0.1)
plain("eye", "#2B1D13", "#1C130C", rough=0.6, bump=0.1, dust=0.0)
style("drift_a", like="wood_pale", a="#D0C6B4", b="#A99E8B", under="#E8E1D2", wear=0.55, rough=0.88, dust=0.3)
style("drift_b", like="wood_pale", a="#BFB6A5", b="#968C7B", under="#DDD5C5", wear=0.5, rough=0.9, dust=0.3)
style("drift_grey", like="wood_pale", a="#A8A194", b="#827B6F", under="#CFC8B9", wear=0.45, rough=0.9, dust=0.3)
style("bark", like="wood_weathered", a="#6D5842", b="#4B3C2C", under="#8F7757", wear=0.4)


# -- helpers -----------------------------------------------------------------------------------------------------------
def pick(rng, table):
    tot = sum(w for _, w in table)
    x = rng.random() * tot
    for m, w in table:
        x -= w
        if x <= 0:
            return m
    return table[-1][0]


class Bag:
    """One bmesh per material: parts that should share a tone go in together, then flush() adds them."""

    def __init__(self, a):
        self.a, self.d = a, {}

    def __call__(self, mat):
        if mat not in self.d:
            self.d[mat] = bmesh.new()
        return self.d[mat]

    def flush(self):
        for m, b in self.d.items():
            if b.verts:
                self.a.add(b, m)
        self.d.clear()


def spline(P, n=3):
    P = [Vector(p) for p in P]
    c, out = len(P), []
    for i in range(c - 1):
        a, b, d, e = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, c - 1)]
        for s in range(n):
            u = s / n
            out.append(0.5 * ((2 * b) + (d - a) * u + (2 * a - 5 * b + 4 * d - e) * u * u + (3 * b - a - 3 * d + e) * u ** 3))
    out.append(P[-1])
    return out


def sweep(path, rad, segs=8, jag=(0.0, 0.0), rng=None, up0=None):
    """Tube along path, radius rad(i, u, phi). jag=(start, end): splintered break of that size, else a flat cap.
    Returns (bmesh, pc dict) for Asset.add(bm, mat, pc=lambda v: pcd[v])."""
    P = [Vector(p) for p in path]
    c = len(P)
    t, pcd, rings, tans = bmesh.new(), {}, [], []
    up, run = up0, 0.0
    for i, p in enumerate(P):
        d = (P[min(i + 1, c - 1)] - P[max(i - 1, 0)]).normalized()
        up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        if i:
            run += (p - P[i - 1]).length
        ring = []
        for k in range(segs):
            phi = 2 * PI * k / segs
            R = rad(i, i / (c - 1), phi)
            v = t.verts.new(p + (up * cos(phi) + side * sin(phi)) * R)
            pcd[v] = (run, cos(phi) * R, sin(phi) * R)
            ring.append(v)
        rings.append(ring)
        tans.append(d)
    for i in range(c - 1):
        for k in range(segs):
            t.faces.new((rings[i][k], rings[i][(k + 1) % segs], rings[i + 1][(k + 1) % segs], rings[i + 1][k])).smooth = True
    for ring, p, d, j, sgn in ((rings[0], P[0], tans[0], jag[0], -1), (rings[-1], P[-1], tans[-1], jag[1], 1)):
        if j > 0 and rng:
            for k, v in enumerate(ring):
                v.co += d * sgn * rng.uniform(0.0, j) * (1.0 if k % 2 else 0.35)
            ap = t.verts.new(p + d * sgn * j * 0.9)
            pcd[ap] = (run, 0.0, 0.0)
            for k in range(segs):
                t.faces.new((ring[k], ring[(k + 1) % segs], ap) if sgn < 0 else (ring[(k + 1) % segs], ring[k], ap))
        else:
            t.faces.new(ring)
    return t, pcd


def add_sweep(a, mat, path, rad, segs=8, jag=(0.0, 0.0), up0=None):
    t, pcd = sweep(path, rad, segs, jag, a.rng, up0)
    a.add(t, mat, pc=lambda v: pcd[v])


def blade(bm, p0, az, lean, L, w, bend, twist=0.0, rings=4):
    """One curved tapering blade: `rings` rows of two verts, then the tip. lean/bend in radians from vertical."""
    n = rings - 1
    out = Vector((cos(az), sin(az), 0))
    side = Vector((-sin(az), cos(az), 0))
    p, prev, ds = Vector(p0), None, L / n
    for i in range(n):
        u = i / n
        th = min(lean + bend * u ** 1.4, 1.5)
        tg = out * sin(th) + Z * cos(th)
        tw = twist * u
        wd = side * cos(tw) + tg.cross(side) * sin(tw)
        wi = w * 0.5 * (1 - 0.72 * u ** 1.2)
        l_, r_ = bm.verts.new(p - wd * wi), bm.verts.new(p + wd * wi)
        if prev:
            bm.faces.new((prev[0], prev[1], r_, l_))
        prev = (l_, r_)
        p = p + tg * ds
    tip = bm.verts.new(p)
    bm.faces.new((prev[0], prev[1], tip))


def flower(bp, bc, c, nrm, R, rng, n=5):
    """Small flat flower: n petals (bp) and a centre disc (bc), facing nrm."""
    nrm = Vector(nrm).normalized()
    u = nrm.orthogonal().normalized()
    v = nrm.cross(u)
    c, ph = Vector(c), rng.uniform(0, 6.28)
    ctr = bp.verts.new(c)
    for k in range(n):
        ang = ph + 2 * PI * k / n
        d = u * cos(ang) + v * sin(ang)
        s = -u * sin(ang) + v * cos(ang)
        mid = c + d * R * 0.6 + nrm * R * 0.16
        lf, rt = bp.verts.new(mid - s * R * 0.4), bp.verts.new(mid + s * R * 0.4)
        tp = bp.verts.new(c + d * R + nrm * R * 0.02)
        bp.faces.new((ctr, lf, rt))
        bp.faces.new((lf, tp, rt))
    cen = [bc.verts.new(c + nrm * R * 0.12 + (u * cos(2 * PI * k / 6) + v * sin(2 * PI * k / 6)) * R * 0.2) for k in range(6)]
    bc.faces.new(cen)


def bounds(a):
    vs = [v.co for v in a.bm.verts]
    return ([min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)])


def tri_count(a):
    return sum(len(f.verts) - 2 for f in a.bm.faces)


# -- 1-3 grass ---------------------------------------------------------------------------------------------------------
GREENS = [("g_lush", 3), ("g_mid", 3), ("g_dark", 1.4), ("g_lime", 1.6), ("g_yellow", 0.9), ("straw", 1.0), ("dry", 0.5)]


def grass_a():
    a = Asset("SM_Dorm_GrassTuftA", seed=101)
    r = a.rng
    for _ in range(100):
        k = math.sqrt(r.random())
        rad, ang = 0.09 * k, r.uniform(0, 2 * PI)
        p = Vector((rad * cos(ang), rad * sin(ang), -0.09))
        bm = bmesh.new()
        blade(bm, p, ang + r.gauss(0, 0.55), 0.05 + 0.30 * k + r.uniform(-0.05, 0.2), 0.68 * (1 - 0.34 * k) * r.uniform(0.65, 1.0),
              r.uniform(0.016, 0.028), r.uniform(0.5, 1.4) * (0.6 + k), r.uniform(-0.8, 0.8), rings=4)
        a.add(bm, pick(r, GREENS))
    return a, 1024, [(1.0, -1.3, 0.7), (0.2, -0.4, 1.8)]


def grass_b():
    a = Asset("SM_Dorm_GrassTuftB", seed=102)
    r = a.rng
    for _ in range(165):
        k = math.sqrt(r.random()) if _ < 125 else 0.25 * r.random()
        rad, ang = 0.44 * k, r.uniform(0, 2 * PI)
        p = Vector((rad * cos(ang), rad * sin(ang), -0.08))
        bm = bmesh.new()
        blade(bm, p, ang + r.gauss(0, 0.5), 0.35 + 0.5 * k + r.uniform(-0.1, 0.25), r.uniform(0.19, 0.34) * (1.0 - 0.25 * k) if _ < 125 else r.uniform(0.15, 0.25),
              r.uniform(0.010, 0.016), r.uniform(0.3, 0.9), r.uniform(-0.7, 0.7), rings=4)
        a.add(bm, pick(r, GREENS))
    bp, bc = {}, {}
    for _ in range(7):
        ang, rad = r.uniform(0, 2 * PI), 0.35 * math.sqrt(r.random())
        base = Vector((rad * cos(ang), rad * sin(ang), -0.06))
        top = base + Vector((cos(ang), sin(ang), 0)) * 0.05 + Z * r.uniform(0.17, 0.25)
        add_sweep(a, "stem_green", [base, (base + top) * 0.5 + Vector((0.01, 0, 0)), top], lambda i, u, ph: 0.0024, segs=3)
        white = r.random() < 0.6
        b1, b2 = bmesh.new(), bmesh.new()
        flower(b1, b2, top, (cos(ang) * 0.4, sin(ang) * 0.4, 1.0), r.uniform(0.016, 0.022), r)
        a.add(b1, "flower_white" if white else "flower_yellow")
        a.add(b2, "flower_yellow")
    return a, 1024, [(1.0, -1.3, 0.7), (0.2, -0.4, 1.8)]


def beach_grass():
    a = Asset("SM_Dorm_BeachGrass", seed=103)
    r = a.rng
    table = [("pale_straw", 3), ("straw", 2.5), ("g_olive", 2.5), ("g_lime", 0.8), ("dry", 0.6)]
    for _ in range(66):
        k = math.sqrt(r.random())
        rad, ang = 0.06 * k, r.uniform(0, 2 * PI)
        p = Vector((rad * cos(ang), rad * sin(ang), -0.09))
        bm = bmesh.new()
        blade(bm, p, ang + r.gauss(0, 0.5), 0.04 + 0.2 * k + r.uniform(0, 0.15), r.uniform(0.85, 1.22) * (1 - 0.15 * k),
              r.uniform(0.008, 0.013), r.uniform(0.8, 1.5), r.uniform(-0.7, 0.7), rings=6)
        a.add(bm, pick(r, table))
    return a, 1024, [(1.0, -1.3, 0.5), (0.2, -0.4, 1.8)]


# -- 4 shrub -----------------------------------------------------------------------------------------------------------
def leaf(bm, b, d, L, W, rng, roll=None, fold=0.28, droop=0.22):
    """Pointed oval leaf with a raised midrib: base b, pointing along d. 8 tris."""
    d = Vector(d).normalized()
    s = d.cross(Z)
    if s.length < 1e-3:
        s = Vector((1, 0, 0))
    s.normalize()
    n = s.cross(d)
    ro = rng.uniform(-0.8, 0.8) if roll is None else roll
    s, n = s * cos(ro) + n * sin(ro), n * cos(ro) - s * sin(ro)

    def ctr(t):
        return b + d * (L * t) - Z * (droop * L * t * t)

    c1, c2 = ctr(0.38), ctr(0.72)
    r0 = bm.verts.new(b)
    l1, m1, r1 = bm.verts.new(c1 - s * W * 0.5), bm.verts.new(c1 + n * (fold * W * 0.5)), bm.verts.new(c1 + s * W * 0.5)
    l2, m2, r2 = bm.verts.new(c2 - s * W * 0.33), bm.verts.new(c2 + n * (fold * W * 0.33)), bm.verts.new(c2 + s * W * 0.33)
    tip = bm.verts.new(ctr(1.0))
    bm.faces.new((r0, l1, m1))
    bm.faces.new((r0, m1, r1))
    bm.faces.new((l1, l2, m2, m1))
    bm.faces.new((m1, m2, r2, r1))
    bm.faces.new((l2, tip, m2))
    bm.faces.new((m2, tip, r2))


def grow(r, p, d, length, r0, depth, out, n=5):
    pts = [Vector(p)]
    step = length / n
    for _ in range(n):
        d = (d + Vector((r.gauss(0, 0.2), r.gauss(0, 0.2), r.gauss(0, 0.08) + 0.12))).normalized()
        pts.append(pts[-1] + d * step)
    out.append(dict(pts=pts, r0=r0, depth=depth))
    if depth < 2:
        for _ in range(3 if depth == 0 else 2):
            i = r.randint(1, n - 1)
            loc = (pts[i + 1] - pts[i - 1]).normalized()
            side = loc.cross(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 0.3)))).normalized()
            nd = (loc * 0.55 + side * 0.85 + Z * 0.15).normalized()
            grow(r, pts[i], nd, length * r.uniform(0.45, 0.62), r0 * 0.5, depth + 1, out, n=5 if depth == 0 else 4)


LEAVES = [("l_green1", 3), ("l_green2", 3), ("l_dark", 1.2), ("l_yellow", 1.2), ("l_brown", 0.25)]


def shore_bush():
    a = Asset("SM_Dorm_ShoreBush", seed=104)
    r = a.rng
    br = []
    for k in range(7):
        az = 2 * PI * k / 7 + r.uniform(-0.3, 0.3)
        d = Vector((cos(az) * 0.65, sin(az) * 0.65, 0.75)).normalized()
        grow(r, Vector((0.10 * cos(az), 0.10 * sin(az), -0.10)), d, r.uniform(0.95, 1.2), 0.026, 0, br, n=6)
    # fit the skeleton: about 1.6 m wide, 0.95 m high (leaves add the rest)
    tips = [p for b in br for p in b["pts"]]
    cx = (max(p.x for p in tips) + min(p.x for p in tips)) / 2
    cy = (max(p.y for p in tips) + min(p.y for p in tips)) / 2
    sx = 1.06 / max(math.hypot(p.x - cx, p.y - cy) for p in tips)
    sz = 1.05 / max(p.z for p in tips)
    for b in br:
        b["pts"] = [Vector(((p.x - cx) * sx, (p.y - cy) * sx, (p.z + 0.10) * sz - 0.10)) for p in b["pts"]]
    for b in br:
        pts = b["pts"]
        deep = b["depth"]
        if deep < 2:
            pts = spline(pts, 2)
        r0 = b["r0"]
        add_sweep(a, "bark", pts, lambda i, u, ph, r0=r0: max(0.0018, r0 * (1 - 0.8 * u)) * (1 + 0.12 * sin(5 * u + 3 * ph)),
                  segs=5 if deep == 0 else (4 if deep == 1 else 3), jag=(0, 0))
    for b in br:
        pts = b["pts"]
        if b["depth"] == 0:
            continue
        for i in range(2, len(pts)):
            dirv = (pts[i] - pts[i - 1]).normalized()
            last = i == len(pts) - 1
            for _ in range(6 if last else (2 if (b["depth"] == 2 or i >= 4) else 1)):
                side = dirv.cross(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1)))).normalized()
                ang = r.uniform(0.3, 0.9) if last else r.uniform(0.8, 1.3)
                nd = dirv * cos(ang) + side * sin(ang) + Z * r.uniform(0.0, 0.25)
                bm = bmesh.new()
                leaf(bm, pts[i], nd, r.uniform(0.10, 0.15), r.uniform(0.055, 0.08), r)
                a.add(bm, pick(r, LEAVES))
    return a, 2048, [(1.0, -1.3, 0.5), (0.2, -0.4, 1.8)]


# -- 5 fern ------------------------------------------------------------------------------------------------------------
def fern():
    a = Asset("SM_Dorm_Fern", seed=105)
    r = a.rng
    bag = Bag(a)
    nf = 13
    pals = [("f_green", "f_light"), ("f_green", "f_dark"), ("f_light", "f_green"), ("f_dark", "f_green")]
    for f in range(nf):
        az = 2 * PI * f / nf + r.uniform(-0.12, 0.12)
        Lf = r.uniform(0.76, 0.95) * (1.0 if f % 2 else 0.88)
        e0, e1 = r.uniform(0.85, 1.2), r.uniform(-0.7, -0.2)
        out, sd = Vector((cos(az), sin(az), 0)), Vector((-sin(az), cos(az), 0))
        n = 18
        p = out * 0.03 + Vector((0, 0, -0.09))
        pts = [p]
        for i in range(n):
            el = e0 + (e1 - e0) * (i / n) ** 1.3
            p = p + (out * cos(el) + Z * sin(el)) * (Lf / n) + sd * 0.004 * sin(az * 3 + i * 0.5)
            pts.append(p)
        add_sweep(a, "stem_green", pts, lambda i, u, ph: 0.0042 * (1 - 0.7 * u), segs=4, up0=Z)
        pal = pals[f % len(pals)] if f != 5 else ("f_brown", "f_light")
        npair = 24
        for q in range(npair):
            u = 0.10 + 0.88 * q / (npair - 1)
            fi = u * n
            i0 = min(int(fi), n - 1)
            b = pts[i0].lerp(pts[i0 + 1], fi - i0)
            tg = (pts[min(i0 + 1, n)] - pts[i0]).normalized()
            sdv = Vector((-sin(az), cos(az), 0))
            nr = sdv.cross(tg)
            if nr.z < 0:
                nr = -nr
            l = 0.13 * (sin(PI * (0.08 + 0.92 * u) ** 0.9) ** 0.7) + 0.02
            for sgn in (1, -1):
                g = r.uniform(1.05, 1.25)
                d = (sdv * sgn * sin(g) + tg * cos(g) - nr * 0.2).normalized()
                wv = (tg - d * tg.dot(d)).normalized()
                wh = l * 0.15
                bm = bag(pal[0] if (q + (sgn > 0)) % 3 else pal[1])
                dr = -nr * l * 0.12
                v0 = bm.verts.new(b)
                p1 = b + d * l * 0.38
                p2 = b + d * l * 0.74 + dr * 0.5
                a1, a2 = bm.verts.new(p1 - wv * wh), bm.verts.new(p1 + wv * wh)
                b1, b2 = bm.verts.new(p2 - wv * wh * 0.72), bm.verts.new(p2 + wv * wh * 0.72)
                tp = bm.verts.new(b + d * l + dr)
                bm.faces.new((v0, a1, a2))
                bm.faces.new((a1, b1, b2, a2))
                bm.faces.new((b1, tp, b2))
    bag.flush()
    return a, 1024, [(1.0, -1.3, 0.6), (0.2, -0.4, 1.8)]


# -- 6 beach vine ------------------------------------------------------------------------------------------------------
def beach_vine():
    a = Asset("SM_Dorm_BeachVine", seed=106)
    r = a.rng
    bag = Bag(a)
    runners = []

    def run(p, h, length):
        pts = [Vector(p)]
        for _ in range(int(length / 0.07)):
            q = pts[-1]
            h += r.gauss(0, 0.28)
            if (q.x / 1.1) ** 2 + (q.y / 0.68) ** 2 > 0.8:
                tgt = math.atan2(-q.y, -q.x)
                h += 0.4 * ((tgt - h + PI) % (2 * PI) - PI)
            pts.append(Vector((q.x + cos(h) * 0.07, q.y + sin(h) * 0.07, 0.006 + r.uniform(0, 0.004))))
        runners.append((pts, h))
        return pts

    prim = []
    for k, h in enumerate((0.1, PI + 0.2, 1.0, -1.0, PI - 0.9)):
        prim.append(run((r.uniform(-0.1, 0.1), r.uniform(-0.1, 0.1), 0.006), h, r.uniform(1.4, 1.9)))
    for _ in range(6):
        src = r.choice(prim)
        i = r.randint(5, len(src) - 6)
        hd = math.atan2(src[i + 1].y - src[i - 1].y, src[i + 1].x - src[i - 1].x)
        run(src[i], hd + r.choice((-1, 1)) * r.uniform(0.8, 1.3), r.uniform(0.5, 0.9))
    nleaf = 0
    flowers = []
    for pts, _h in runners:
        add_sweep(a, "v_stem", pts, lambda i, u, ph: 0.0068 * (1 - 0.4 * u), segs=3, jag=(0, 0))
        side = 1
        for i in range(2, len(pts) - 1, 2):
            if nleaf >= 96 or r.random() < 0.08:
                continue
            q = pts[i]
            hd = math.atan2(pts[i + 1].y - pts[i - 1].y, pts[i + 1].x - pts[i - 1].x)
            side = -side
            dr = hd + side * r.uniform(0.9, 1.4)
            dv = Vector((cos(dr), sin(dr), 0))
            plen = r.uniform(0.05, 0.10)
            tip = q + dv * plen * 0.75 + Z * r.uniform(0.035, 0.065)
            add_sweep(a, "v_stem", [q, tip], lambda i2, u, ph: 0.0026, segs=3)
            Lf, W = r.uniform(0.09, 0.125), r.uniform(0.11, 0.155)
            cn = tip + dv * Lf * 0.5 - Z * 0.008
            bm = bag(pick(r, [("v_green", 3), ("v_dark", 1.5)]))
            perp = Vector((-dv.y, dv.x, 0))
            ctr = bm.verts.new(cn + Z * 0.004)
            inner, outer = [], []
            for k in range(10):
                ph = 2 * PI * k / 10
                nt = 1 - 0.3 * math.exp(-(min(ph, 2 * PI - ph) / 0.45) ** 2)
                for ring, rr, zz, lst in ((0.5, 0.5, 0.010, inner), (1.0, 1.0, 0.012, outer)):
                    zf = zz * abs(sin(ph)) * rr - 0.012 * max(0.0, cos(ph)) * rr ** 2
                    lst.append(bm.verts.new(cn + dv * (Lf * 0.5 * rr * nt * cos(ph)) + perp * (W * 0.5 * rr * nt * sin(ph)) + Z * (zf + 0.003)))
            for k in range(10):
                j = (k + 1) % 10
                bm.faces.new((ctr, inner[k], inner[j]))
                bm.faces.new((inner[k], outer[k], outer[j], inner[j]))
            nleaf += 1
            if r.random() < 0.2 and len(flowers) < 13:
                flowers.append((q, dv))
    bag.flush()
    for q, dv in flowers:
        nrm = (Z * 0.8 + dv * 0.5).normalized()
        base = q + dv * 0.04
        top = base + Z * r.uniform(0.07, 0.11)
        add_sweep(a, "v_stem", [q, base + Z * 0.04, top], lambda i, u, ph: 0.0026, segs=3)
        u_ = nrm.orthogonal().normalized()
        v_ = nrm.cross(u_)
        t, th = bmesh.new(), bmesh.new()
        segs = 10
        spec = ((0.012, 0.0), (0.036, 0.013), (0.062, 0.022))
        rings = []
        for k_, (rr, zz) in enumerate(spec):
            ring = []
            for k in range(segs):
                ph = 2 * PI * k / segs
                m = 1 + (0.0 if k_ == 0 else (0.07 if k_ == 1 else 0.11)) * cos(5 * ph)
                ring.append(t.verts.new(top + (u_ * cos(ph) + v_ * sin(ph)) * rr * m + nrm * zz))
            rings.append(ring)
        for i in range(2):
            for k in range(segs):
                j = (k + 1) % segs
                t.faces.new((rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k])).smooth = True
        a.add(t, "petal_purple")
        deep = th.verts.new(top - nrm * 0.010)
        ring0 = [th.verts.new(top + (u_ * cos(2 * PI * k / segs) + v_ * sin(2 * PI * k / segs)) * 0.017 + nrm * 0.004) for k in range(segs)]
        for k in range(segs):
            th.faces.new((deep, ring0[k], ring0[(k + 1) % segs]))
        a.add(th, "throat_dark")
    return a, 2048, [(1.0, -1.3, 0.6), (0.2, -0.4, 1.9)]


# -- 7-8 driftwood -----------------------------------------------------------------------------------------------------
def drift_a():
    a = Asset("SM_Dorm_Driftwood_A", seed=107)
    r = a.rng
    ph = [r.uniform(0, 6.28) for _ in range(6)]
    cracks = []
    for _ in range(11):
        u0 = r.uniform(0.08, 0.78)
        cracks.append((r.uniform(0, 6.28), u0, min(0.97, u0 + r.uniform(0.12, 0.3)), r.uniform(0.12, 0.26), r.uniform(0.018, 0.04), r.uniform(-1.0, 1.0)))

    def R(u, phi):
        b = 0.165 * (1 - 0.2 * u) * (1 + 0.09 * sin(13 * u + ph[0]))
        b *= 1 + 0.07 * sin(2 * phi + ph[1] + 4 * u) + 0.04 * sin(3 * phi + ph[2] + 7 * u) + 0.03 * sin(7 * phi + ph[5] + 3 * u)
        f = max(0.0, (0.2 - u) / 0.2)
        b *= 1 + 1.2 * f ** 2.2 * (0.4 + 0.6 * abs(cos(2 * phi + ph[3])) ** 1.5)
        for p0, u0, u1, w, d, dr in cracks:
            if u0 < u < u1:
                s = sin(PI * (u - u0) / (u1 - u0))
                dp = ((phi - (p0 + dr * u) + PI) % (2 * PI)) - PI
                b -= d * s * math.exp(-(dp / w) ** 2)
        return b

    n, segs = 66, 32
    path, zc = [], []
    for i in range(n + 1):
        u = i / n
        zc.append(R(u, PI) - 0.03)
    for _ in range(3):
        zc = [zc[0]] + [(zc[i - 1] + 2 * zc[i] + zc[i + 1]) / 4 for i in range(1, n)] + [zc[-1]]
    for i in range(n + 1):
        u = i / n
        path.append(Vector((-1.15 + 2.7 * u, 0.10 * sin(1.7 * PI * u + ph[4]), zc[i])))
    add_sweep(a, "drift_a", path, lambda i, u, phi: R(u, phi), segs=segs, jag=(0.0, 0.07), up0=Z)
    # roots
    for k in range(4):
        th = 2 * PI * k / 4 + r.uniform(-0.3, 0.3)
        c0 = path[2]
        s0 = c0 + Vector((0.12, 0.2 * sin(th), 0.2 * cos(th)))
        tip = Vector((-1.15 - r.uniform(0.12, 0.34), c0.y + 0.42 * sin(th) * r.uniform(0.6, 1.0), 0.03 + 0.04 * max(0.0, cos(th)) * r.uniform(0, 1)))
        mid = (s0 + tip) * 0.5 + Z * 0.05 + Vector((0, 0.05 * sin(th), 0))
        pts = spline([s0, mid, tip], 4)
        add_sweep(a, "drift_b", pts, lambda i, u, phi, k=k: (0.10 * (1 - u) + 0.022) * (1 + 0.1 * sin(7 * u + k + 2 * phi)),
                  segs=10, jag=(0, 0.05))
    # broken branch stubs
    for k, u in enumerate((0.27, 0.42, 0.55, 0.69, 0.83)):
        i = int(u * n)
        c = path[i]
        th = r.uniform(-1.9, 1.9) + (0.0 if k % 2 else 0.4)
        dv = Vector((r.uniform(0.2, 0.5), sin(th), cos(th))).normalized()
        base = c + Vector((0, sin(th), cos(th))) * R(u, th) * 0.5
        ln, r0 = (r.uniform(0.3, 0.42) if k in (1, 3) else r.uniform(0.08, 0.2)), r.uniform(0.05, 0.07)
        pts = [base + dv * ln * t + Vector((0, 0, 0.03 * ln * t * t)) for t in (0, 0.3, 0.6, 1.0)]
        add_sweep(a, "drift_grey" if k % 2 else "drift_a", pts,
                  lambda i2, uu, phi, r0=r0, k=k: r0 * (1 - 0.4 * uu) * (1 + 0.9 * max(0.0, 1 - uu * 2.5) ** 2) * (1 + 0.1 * sin(3 * phi + k)),
                  segs=10, jag=(0, 0.06))
    return a, 2048, [(1.0, -1.3, 0.5), (0.2, -0.4, 1.9)]


def drift_b():
    a = Asset("SM_Dorm_Driftwood_B", seed=108)
    r = a.rng
    placed = []

    def settle(pts, rn):
        zs = []
        for p in pts:
            z = rn * 0.9
            for ex, ey, ez, er in placed:
                d = math.hypot(p.x - ex, p.y - ey)
                if d < er + rn:
                    z = max(z, ez + math.sqrt((er + rn) ** 2 - d * d) * 0.95)
            zs.append(z)
        for _ in range(3):
            zs = [zs[0]] + [(zs[i - 1] + 2 * zs[i] + zs[i + 1]) / 4 for i in range(1, len(zs) - 1)] + [zs[-1]]
        return [Vector((p.x, p.y, z)) for p, z in zip(pts, zs)]

    specs = [((-0.72, -0.18), (0.74, 0.10), 0.050), ((-0.50, 0.34), (0.58, -0.36), 0.040), ((-0.64, 0.02), (0.66, 0.28), 0.036),
             ((-0.28, -0.40), (0.64, -0.05), 0.032), ((-0.42, 0.20), (0.50, 0.05), 0.028)]
    for bi, (p0, p1, r0) in enumerate(specs):
        pts = []
        ph = r.uniform(0, 6.28)
        for i in range(21):
            u = i / 20
            x, y = p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u
            bow = 0.07 * sin(PI * u + ph) + 0.03 * sin(3 * PI * u + 2 * ph)
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dy)
            pts.append(Vector((x - dy / ln * bow, y + dx / ln * bow, 0)))
        pts = settle(pts, r0 * 0.8)
        r1 = r0 * 0.38
        add_sweep(a, ("drift_a", "drift_b", "drift_grey")[bi % 3], pts,
                  lambda i, u, phi, r0=r0, r1=r1, bi=bi: (r0 * (1 - u) + r1 * u) * (1 + 0.1 * sin(11 * u + bi) + 0.06 * sin(3 * phi + bi * 2)),
                  segs=12, jag=(0.05, 0.08), up0=Z)
        for p in pts:
            placed.append((p.x, p.y, p.z, r0 * (1 - 0.5 * 0.5)))
        # a fork and a broken stub on each branch
        for fk in range(2):
            i = r.randint(5, 14)
            tg = (pts[i + 1] - pts[i - 1]).normalized()
            sd = Vector((-tg.y, tg.x, 0)).normalized() * r.choice((-1, 1))
            dv = (tg * 0.7 + sd * 0.5 + Z * 0.3).normalized()
            ln = r.uniform(0.2, 0.45) if fk == 0 else r.uniform(0.07, 0.12)
            rc = r0 * (0.55 if fk == 0 else 0.4)
            cp = [pts[i] - dv * 0.02, pts[i] + dv * ln * 0.35 + Z * 0.01, pts[i] + dv * ln * 0.7 + Vector((0, 0, 0.0)), pts[i] + dv * ln]
            cp[1].z, cp[2].z, cp[3].z = pts[i].z + 0.012, max(cp[2].z * 0.7, rc * 0.9), max(cp[3].z * 0.5, rc * 0.5)
            add_sweep(a, "drift_b", cp, lambda i2, u, phi, rc=rc: rc * (1 - 0.6 * u) * (1 + 0.5 * max(0.0, 1 - 4 * u) ** 2),
                      segs=8, jag=(0.0, 0.04))
    return a, 1024, [(1.0, -1.3, 0.6), (0.2, -0.4, 1.9)]


# -- 9 sea wrack -------------------------------------------------------------------------------------------------------
def sea_wrack():
    a = Asset("SM_Dorm_SeaWrack", seed=109)
    r = a.rng
    mounds = [(-0.65, 0.05, 0.034, 0.22), (0.15, -0.1, 0.03, 0.26), (0.8, 0.08, 0.026, 0.18), (-0.05, 0.18, 0.02, 0.16)]

    def hf(x, y):
        return 0.004 + sum(h * math.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * s * s)) for mx, my, h, s in mounds)

    bag = Bag(a)
    bladders = []
    for k in range(46):
        mx, my, _, _ = r.choice(mounds) if k < 32 else (r.uniform(-1.0, 1.0), r.uniform(-0.25, 0.25), 0, 0)
        x, y = mx + r.gauss(0, 0.16), my + r.gauss(0, 0.07)
        h = r.uniform(-0.8, 0.8) + (0 if r.random() < 0.7 else PI)
        L, w = r.uniform(0.2, 0.5), r.uniform(0.03, 0.07)
        n = int(L / 0.035)
        pts, zs = [], []
        for i in range(n):
            pts.append((x, y))
            h += r.gauss(0, 0.25)
            x, y = x + cos(h) * 0.035, y + sin(h) * 0.035
            x, y = max(-1.1, min(1.1, x)), max(-0.3, min(0.3, y))
        ph = r.uniform(0, 6.28)
        bm = bag(pick(r, [("sw_black", 3), ("sw_olive", 2.5), ("sw_brown", 2), ("sw_green", 1)]))
        prev = None
        for i, (px, py) in enumerate(pts):
            nx, ny = pts[min(i + 1, n - 1)], pts[max(i - 1, 0)]
            dx, dy = nx[0] - ny[0], nx[1] - ny[1]
            ln = math.hypot(dx, dy) or 1.0
            sd = Vector((-dy / ln, dx / ln, 0))
            wi = w * 0.5 * (1 - 0.5 * (i / n) ** 2)
            zb = hf(px, py) + 0.003
            zr = 0.009 * sin(i * 1.9 + ph)
            c = Vector((px, py, zb))
            row = (bm.verts.new(c - sd * wi + Z * max(0.0, zr)), bm.verts.new(c + Z * wi * 0.5), bm.verts.new(c + sd * wi + Z * max(0.0, -zr)))
            if prev:
                bm.faces.new((prev[0], prev[1], row[1], row[0])).smooth = True
                bm.faces.new((prev[1], prev[2], row[2], row[1])).smooth = True
            prev = row
            if w > 0.04 and i % 5 == 2 and len(bladders) < 14 and r.random() < 0.6:
                bladders.append(c + Z * 0.006)
    bag.flush()
    for c in bladders:
        a.sphere(r.uniform(0.008, 0.012), c + Z * 0.006, "bladder", scale=(1, 1, 0.9), u=8, v=5)
    # shells
    for k, (x, y) in enumerate(((-0.35, -0.12), (0.45, 0.14), (0.95, -0.12), (-0.9, 0.12), (0.2, 0.22))):
        H, Rr = r.uniform(0.04, 0.055), r.uniform(0.016, 0.022)
        prof = [(0.0, 0.0)]
        for j in range(1, 10):
            t = j / 9
            prof.append((Rr * t ** 0.85 * (1 + (0.16 if j % 2 else 0.0)), H * t))
        prof.append((Rr * 0.65, H + 0.002))
        prof.append((0.0, H + 0.002))
        a.lathe(prof, (x, y, 0.014), ("shell_white", "shell_pink", "shell_brown")[k % 3], rot=(PI / 2 + r.uniform(-0.3, 0.3), r.uniform(-0.2, 0.2), r.uniform(0, 6.28)), segs=10)
    for k, (x, y) in enumerate(((-0.1, -0.2), (0.62, -0.18), (-0.78, -0.1))):
        t = bmesh.new()
        Rr, nr, rows = r.uniform(0.03, 0.04), 14, 5
        rowsv = []
        for j in range(rows):
            rr = Rr * j / (rows - 1)
            row = []
            for i in range(nr):
                ph = -0.95 + 1.9 * i / (nr - 1)
                row.append(t.verts.new((rr * sin(ph), rr * cos(ph), 0.010 * (1 - (j / (rows - 1)) ** 2) * (1.0 if j else 0.4) + (0.0012 * (1 if i % 2 else -1) if j else 0))))
            rowsv.append(row)
        for j in range(rows - 1):
            for i in range(nr - 1):
                t.faces.new((rowsv[j][i], rowsv[j][i + 1], rowsv[j + 1][i + 1], rowsv[j + 1][i])).smooth = True
        a.add(t, ("shell_pink", "shell_white", "shell_brown")[k], (x, y, 0.004), rot=(r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15), r.uniform(0, 6.28)))
    # crab claw
    cx, cy, cz = 0.32, -0.04, 0.012
    m = Matrix.Rotation(0.9, 4, "Z")
    for pts, r0 in (([(0, 0, 0), (0.02, 0.004, 0.002), (0.038, 0.012, 0.004), (0.05, 0.026, 0.004)], 0.0085),
                    ([(0, 0.006, 0), (0.02, 0.016, 0.003), (0.036, 0.025, 0.004), (0.044, 0.033, 0.003)], 0.006)):
        add_sweep(a, "crab", [m @ Vector(p) + Vector((cx, cy, cz)) for p in pts], lambda i, u, ph, r0=r0: r0 * (1 - 0.75 * u ** 1.3), segs=6, up0=Z)
    a.sphere(0.011, (cx - 0.004, cy + 0.003, cz), "crab", scale=(1.4, 1.0, 0.8), rot=(0, 0, 0.9), u=8, v=6)
    add_sweep(a, "crab", [m @ Vector(p) + Vector((cx, cy, cz)) for p in ((-0.0, 0.002, 0), (-0.02, 0.0, 0.0), (-0.045, -0.004, 0.003))],
              lambda i, u, ph: 0.0075, segs=6, jag=(0, 0.006), up0=Z)
    # coral bits
    for k, (x, y) in enumerate(((-0.45, 0.13), (0.7, -0.05), (-0.2, 0.0))):
        o = Vector((x, y, 0.008))
        yaw = r.uniform(0, 6.28)
        mm = Matrix.Rotation(yaw, 4, "Z")
        for j in range(4):
            d = Vector((cos(0.5 * j - 0.7), sin(0.5 * j - 0.7) * 0.7, 0.55 + 0.2 * (j % 2))).normalized()
            ln = r.uniform(0.04, 0.07)
            base = Vector((0.01 * j - 0.015, 0.004 * j, 0))
            pts = [mm @ (base + d * ln * t + Vector((0, 0, -0.006 * t * t))) + o for t in (0, 0.5, 1.0)]
            add_sweep(a, "coral", pts, lambda i, u, ph, k=k: (0.0085 if i == 0 else 0.0075 - 0.0035 * u) * (1 + 0.15 * sin(4 * u + 3 * ph)), segs=6, jag=(0, 0.004), up0=Z)
    # bottle cap
    t = bmesh.new()
    rings = []
    for rr, zz in ((0.0122, 0.0062), (0.0145, 0.0048), (0.0145, 0.001), (0.0138, 0.0)):
        rings.append([t.verts.new((cos(2 * PI * k / 20) * rr * (1.0 if (k % 2 == 0 or rr < 0.013) else 0.93),
                                   sin(2 * PI * k / 20) * rr * (1.0 if (k % 2 == 0 or rr < 0.013) else 0.93), zz)) for k in range(20)])
    for i in range(3):
        for k in range(20):
            t.faces.new((rings[i][k], rings[i][(k + 1) % 20], rings[i + 1][(k + 1) % 20], rings[i + 1][k])).smooth = i == 0
    t.faces.new(rings[0])
    a.add(t, "cap_red", (0.55, 0.2, 0.006), rot=(0.35, 0.15, 1.0))
    return a, 1024, [(1.0, -1.1, 0.7), (0.0, -0.3, 2.0)]


# -- 10 coconuts -------------------------------------------------------------------------------------------------------
NL, NR, NSEG = 0.25, 0.088, 20


def nut_pt(u, phi, ph0, k=1.0):
    """Husked coconut along local Z: u 0..1 tip to tip, three soft ridges."""
    s = max(sin(PI * u ** 0.8), 0.0) ** 0.72 * (1 - 0.12 * u)
    ridge = 1 + 0.24 * cos(3 * phi + ph0) * (0.4 + 0.6 * s) + 0.035 * sin(11 * phi + 9 * u + ph0)
    r = NR * s * ridge * k
    return Vector((r * cos(phi), r * sin(phi), (u - 0.5) * NL))


def nut_mesh(rows, u0, u1, k=1.0, ph0=0.0, zk=1.0, flip=False):
    """Surface from u0 to u1 with apex points where r = 0. Returns (bm, last ring or None)."""
    t = bmesh.new()
    prev = None
    ring = None
    for j in range(rows + 1):
        u = u0 + (u1 - u0) * j / rows
        if u <= 1e-6 or u >= 1 - 1e-6:
            q = nut_pt(u, 0, ph0, k)
            q.z *= zk
            ring = [t.verts.new(q)]
        else:
            ring = []
            for i in range(NSEG):
                q = nut_pt(u, 2 * PI * i / NSEG, ph0, k)
                q.z *= zk
                ring.append(t.verts.new(q))
        if prev:
            for i in range(NSEG):
                j2 = (i + 1) % NSEG
                A = [prev[i % len(prev)], prev[j2 % len(prev)], ring[j2 % len(ring)], ring[i % len(ring)]]
                A = [v for n_, v in enumerate(A) if v not in A[:n_]]
                if len(A) >= 3:
                    t.faces.new(A[::-1] if flip else A).smooth = True
        prev = ring
    return t, ring


def drop(parts, loc_xy, rot):
    """Add the (bm, style) parts rotated by rot (4x4) so the lowest vertex touches z = 0."""
    zs = min((rot @ v.co).z for b, _ in parts for v in b.verts)
    for b, st in parts:
        K_a.add(b, st, (loc_xy[0], loc_xy[1], -zs), rot)


K_a = None


def coconuts():
    global K_a
    a = K_a = Asset("SM_Dorm_Coconuts", seed=110)
    r = a.rng

    def whole(xy, rot, ph0):
        husk, _ = nut_mesh(15, 0.0, 1.0, ph0=ph0)
        eyes = bmesh.new()
        fib = bmesh.new()
        for k in range(3):
            phi = -ph0 / 3.0 + 2 * PI * k / 3
            c = nut_pt(0.93, phi, ph0)
            out = Vector((cos(phi), sin(phi), 0.45)).normalized()
            ring = [eyes.verts.new(c + (out.orthogonal().normalized() * cos(2 * PI * i / 7) + out.cross(out.orthogonal().normalized()) * sin(2 * PI * i / 7)) * 0.0085 + out * 0.0018) for i in range(7)]
            eyes.faces.new(ring)
        for i in range(8):
            ang = r.uniform(0, 2 * PI)
            base = Vector((0.006 * cos(ang), 0.006 * sin(ang), NL * 0.5 - 0.004))
            blade(fib, base, ang, r.uniform(0.3, 0.9), r.uniform(0.02, 0.035), 0.003, r.uniform(0.2, 0.7), 0.0, rings=3)
        drop([(husk, "husk"), (eyes, "eye"), (fib, "husk_cut")], xy, rot)

    def half(xy, rot, ph0):
        outer, ro = nut_mesh(8, 0.0, 0.5, ph0=ph0)
        parts = [(outer, "husk")]
        ringc = {}
        for name, kk in (("o", 1.0), ("s1", 0.80), ("s2", 0.77), ("m", 0.60)):
            ringc[name] = [Vector((nut_pt(0.5, 2 * PI * i / NSEG, ph0).x * kk, nut_pt(0.5, 2 * PI * i / NSEG, ph0).y * kk, 0.0)) for i in range(NSEG)]
        for (n1, n2), st in ((("o", "s1"), "husk_cut"), (("s1", "s2"), "nut_shell"), (("s2", "m"), "meat")):
            t = bmesh.new()
            A = [t.verts.new(p) for p in ringc[n1]]
            B = [t.verts.new(p) for p in ringc[n2]]
            for i in range(NSEG):
                t.faces.new((A[i], A[(i + 1) % NSEG], B[(i + 1) % NSEG], B[i])).smooth = False
            parts.append((t, st))
        # shell and meat cup inside: scaled copies of the outer surface, meat is the thick white layer
        for kk, zk, st in ((0.80, 0.90, "nut_shell"), (0.60, 0.80, "meat")):
            t, _ = nut_mesh(5, 0.0, 0.5, k=kk, ph0=ph0, zk=zk, flip=True)
            parts.append((t, st))
        drop(parts, xy, rot)

    whole((-0.17, 0.02), Matrix.Rotation(PI / 2 + 0.1, 4, "X") @ Matrix.Rotation(0.4, 4, "Z"), 0.3)
    whole((0.17, 0.17), Matrix.Rotation(PI / 2 - 0.25, 4, "X") @ Matrix.Rotation(2.4, 4, "Y"), 1.9)
    # split nut: the cup half lies open side up, the other leans against it
    half((0.02, -0.16), Matrix.Rotation(PI + 0.18, 4, "X"), 0.6)
    half((0.22, -0.30), Vector((0, 0, 1)).rotation_difference(Vector((-0.3, -0.75, 0.6))).to_matrix().to_4x4() @ Matrix.Rotation(0.7, 4, "Z"), 2.2)
    return a, 1024, [(1.0, -1.2, 0.9), (0.2, -0.4, 1.8)]


BUILD = {"GrassTuftA": grass_a, "GrassTuftB": grass_b, "BeachGrass": beach_grass, "ShoreBush": shore_bush, "Fern": fern,
         "BeachVine": beach_vine, "Driftwood_A": drift_a, "Driftwood_B": drift_b, "SeaWrack": sea_wrack, "Coconuts": coconuts}


def montage(name, box, cams):
    """Two daylight pictures side by side in one PNG."""
    import numpy as np
    sh = []
    for i, cam in enumerate(cams):
        shoot("%s_v%d" % (name, i), box, cam, size=(800, 600), lens=40)
        sh.append(bpy.data.images.load(os.path.join(K.PREVIEW, "%s_v%d.png" % (name, i))))
    px = [np.array(im.pixels[:], dtype=np.float32).reshape(600, 800, 4) for im in sh]
    both = np.concatenate(px, axis=1)
    im = bpy.data.images.new("montage", both.shape[1], both.shape[0])
    im.pixels.foreach_set(both.ravel())
    im.filepath_raw = os.path.join(K.PREVIEW, name + ".png")
    im.file_format = "PNG"
    im.save()


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = [x for x in args if x in BUILD] or list(BUILD)
    dry, small = "dry" in args, "tex512" in args
    for nm in names:
        a, tex, cams = BUILD[nm]()
        lo, hi = bounds(a)
        print("[G29] %s: %d tris, x %.2f..%.2f (%.2f) y %.2f..%.2f (%.2f) z %.3f..%.3f" % (
            a.name, tri_count(a), lo[0], hi[0], hi[0] - lo[0], lo[1], hi[1], hi[1] - lo[1], lo[2], hi[2]))
        if dry:
            continue
        a.finish(tex=512 if small else tex, preview=False)
        montage(a.name, (lo, hi), cams)


main()
