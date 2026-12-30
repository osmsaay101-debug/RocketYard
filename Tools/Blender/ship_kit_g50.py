"""
G-50: kit for the walk-in ships. Geometry on the shared repeating surfaces (tinted by vertex colour, occlusion in its alpha), so that
a 20 m ship is as sharp from 50 cm as the cellblock of G-47 (whose Kit is the base class here).

Metres in the ship's FRAME: x forward, z up, y to the left (Unreal y = -y). Frame = the hull actor's axes without its scale.
One ShipKit = one mesh. Collision, walk routes, lights and the trader's place go into <Ship>.json in Unreal's frame (cm).

  from ship_kit_g50 import *
  s = Ship("Mafia", scale=2.1)                 # collects the meshes and the json
  h = s.mesh("SM_Boat_Rich")                   # hull and structure (must have the biggest box: it leads the voyage)
  h.hull([...]); h.deck(...); h.rail(...); h.stairs(...)
  i = s.mesh("SM_Ship_Rich_Interior")          # furniture
  s.walk("customer", [(3.85, 2.4), ...])       # metres; the import script walks a capsule along it from the pier
  s.light("salon", (1, 0, 5), "#FFD9A0", 1500, 600)
  s.trader(feet=(x, y, z), yaw=0, box_c=(..), box_s=(..))    # yaw in degrees round z in THIS frame, 0 = looks to +x
  s.finish()                                   # occlusion, fbx, json
  s.preview("mafia", [("out", eye, target, lens), ...])      # real surfaces, Cycles; hold heavy.lock

Surfaces (U runs along the grain / boards):
  DECK    bare or oiled planks 2 m     PAINT  painted boards, chips to wood 2 m    VARNISH  fine polished wood 1.5 m
  FABRIC  woven cloth, velvet, carpet, canvas 0.6 m     BRASS  polished to tarnished 1 m (tint it for chrome, copper, gold)
  STEEL   painted steel with rust 1 m  SHEET  painted sheet, rust runs 2 m         GLASS  dark mirror-like pane     GLOW  lamps, neon: the colour glows
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cellblock_g47 as base  # noqa: E402

ROOT = base.ROOT
OUT = os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50")
TEX = os.path.join(OUT, "Textures")
DORM_TEX = os.path.join(ROOT, "SourceArt", "Art", "DormIsland", "Textures")
SHOTS = os.path.join(ROOT, "Saved", "G50", "ships")
DECK, PAINT, VARNISH, FABRIC, BRASS, STEEL, SHEET, GLASS, GLOW = SLOTS = (
    "ShipK_Deck", "ShipK_Paint", "ShipK_Varnish", "ShipK_Fabric", "ShipK_Brass", "DormB_Steel", "DormB_Sheet", "ShipK_Glass", "M_ShipGlow")
base.SLOTS = SLOTS
TILE = {DECK: 2.0, PAINT: 2.0, VARNISH: 1.5, FABRIC: 0.6, BRASS: 1.0, STEEL: 1.0, SHEET: 2.0}
V, W1 = Vector, (1.0, 1.0, 1.0)


def lin(h, k=1.0):
    """sRGB hex -> tint. The tintable pictures are about 0.8 bright, so k=1.2 gives the colour itself."""
    return base.lin(h, k)


def lerp(a, b, t):
    return a + (b - a) * t


class ShipKit(base.Kit):
    def __init__(self, name, ship, cull=0):
        super().__init__(0)
        self.name, self.ship, self.cull = name, ship, cull
        self.r = random.Random(name)

    # ---------------------------------------------------------------- surfaces
    def grid(self, o, u, v, slot, tint=W1, n=None, step=0.4, off=None, smooth=False, holes=(), uv_rot=False):
        """Flat panel from corner o along vectors u and v, cut into squares so that the occlusion has points. The grain runs along u
        (uv_rot: along v). holes: (u0, u1, v0, v1) in metres left open."""
        o, u, v = V(o), V(u), V(v)
        lu, lv = u.length, v.length
        off = self.some() if off is None else off
        A, B = {0.0, lu}, {0.0, lv}
        for q in holes:
            A |= {min(max(q[0], 0), lu), min(max(q[1], 0), lu)}
            B |= {min(max(q[2], 0), lv), min(max(q[3], 0), lv)}

        def fill(s):
            s, out = sorted(s), []
            for p, q in zip(s, s[1:]):
                if q - p < 1e-5:
                    continue
                k = max(1, math.ceil((q - p) / step - 0.01))
                out += [p + (q - p) * i / k for i in range(k)]
            return out + [s[-1]]
        A, B = fill(A), fill(B)
        eu, ev = u / lu, v / lv
        nn = V(n) if n is not None else eu.cross(ev)
        for a, b in zip(A, A[1:]):
            for c, d in zip(B, B[1:]):
                if any(q[0] < (a + b) / 2 < q[1] and q[2] < (c + d) / 2 < q[3] for q in holes):
                    continue
                P = [(a, c), (b, c), (b, d), (a, d)]
                self.poly([o + eu * p[0] + ev * p[1] for p in P], slot, tint, nn, [((p[1], p[0]) if uv_rot else p) for p in P], smooth=smooth, off=off)

    def box(self, c, s, slot=PAINT, tint=W1, rot=None, bevel=0.012, skip="", ao=1.0, segs=1):
        """Bevelled box; the grain runs along its longest side. rot: Euler radians or a 3x3 Matrix. skip as in the base: x X y Y z Z."""
        h, c = V(s) * 0.5, V(c)
        m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else None
        off, L = self.some(), max(range(3), key=lambda i: h[i])
        e = min(bevel, min(h) * 0.9)
        at = lambda p: c + (m @ p if m else p)
        for ax in range(3):
            for sg in (-1, 1):
                if ("xyz" if sg < 0 else "XYZ")[ax] in skip:
                    continue
                i, j = (ax + 1) % 3, (ax + 2) % 3
                gu, gv = (i, j) if i == L or (j != L and h[i] >= h[j]) else (j, i)
                P = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = V((0, 0, 0))
                    p[ax], p[i], p[j] = sg * h[ax], a * (h[i] - e), b * (h[j] - e)
                    P.append(p)
                n = V((0, 0, 0))
                n[ax] = sg
                self.poly([at(p) for p in P], slot, tint, at(n) - c, [(p[gu], p[gv] + sg * h[ax]) for p in P], off=off)
        if e <= 1e-5:
            return
        for ax in range(3):
            i, j = (ax + 1) % 3, (ax + 2) % 3
            for a in (-1, 1):
                for b in (-1, 1):
                    P = []
                    for t, (ea, eb) in ((-1, (0, e)), (-1, (e, 0)), (1, (e, 0)), (1, (0, e))):
                        p = V((0, 0, 0))
                        p[ax], p[i], p[j] = t * (h[ax] - e), a * (h[i] - ea), b * (h[j] - eb)
                        P.append(p)
                    n = V((0, 0, 0))
                    n[i], n[j] = a, b
                    self.poly([at(p) for p in P], slot, tint, at(n) - c, [(p[ax], p[i] - p[j]) for p in P], off=off)
        for a in (-1, 1):
            for b in (-1, 1):
                for d in (-1, 1):
                    g = V((a, b, d))
                    P = [V((a * (h.x - e * (k != 0)), b * (h.y - e * (k != 1)), d * (h.z - e * (k != 2)))) for k in range(3)]
                    self.poly([at(p) for p in P], slot, tint, at(g) - c, off=off)

    def cushion(self, c, s, slot=FABRIC, tint=W1, rot=None, r=None, puff=0.04, seg=6):
        """Soft rounded block (seats, pillows, sacks): a superellipsoid, bulged."""
        h, c = V(s) * 0.5, V(c)
        m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else Matrix.Identity(3)
        k = 0.35 if r is None else max(0.1, min(1.0, r / min(h)))
        nu, nv = seg * 4, seg * 2
        f = lambda w: math.copysign(abs(w) ** k, w)
        P = []
        for j in range(nv + 1):
            t = -math.pi / 2 + math.pi * j / nv
            P.append([V((h.x * f(math.cos(t)) * f(math.cos(2 * math.pi * i / nu)), h.y * f(math.cos(t)) * f(math.sin(2 * math.pi * i / nu)),
                         h.z * f(math.sin(t)) * (1 + puff * 4 * math.cos(t)))) for i in range(nu + 1)])
        self.sheet_of(P, slot, tint, lambda p: m @ p + c, outward=c)

    def sheet_of(self, rows, slot, tint=W1, place=None, outward=None, n=None, smooth=True, uv=None, off=None, two=False, tints=None):
        """Smooth skin over a table of points rows[j][i] (points are shared, so the light runs round it). outward: a point inside the
        body, or n: a direction, to tell the front. tints(j, i): own colour per point. two: both sides."""
        place = place or (lambda p: V(p))
        P = [[place(V(p)) for p in row] for row in rows]
        off = self.some() if off is None else off
        nj, ni = len(P), len(P[0])
        for side in ((1, -1) if two else (1,)):
            b = len(self.v)
            run = [0.0] * ni
            for j in range(nj):
                a = 0.0
                for i in range(ni):
                    if i:
                        a += (P[j][i] - P[j][i - 1]).length
                    if j:
                        run[i] += (P[j][i] - P[j - 1][i]).length
                    self.v.append(P[j][i])
                    q = uv(j, i) if uv else (a, run[i])
                    self.uv.append((q[0] + off[0], q[1] + off[1]))
                    self.uv1.append((0.0, 0.0))
                    self.col.append((*(tints(j, i) if tints else tint), 1.0))
            score = 0.0
            F = []
            for j in range(nj - 1):
                for i in range(ni - 1):
                    q = (b + j * ni + i, b + j * ni + i + 1, b + (j + 1) * ni + i + 1, b + (j + 1) * ni + i)
                    A, B, C, D = (self.v[k] for k in q)
                    nn = (C - A).cross(D - B)
                    if nn.length < 1e-10:
                        continue
                    d = V(n) if n is not None else (A + B + C + D) / 4 - V(outward if outward is not None else (0, 0, 0))
                    score += nn.dot(d)
                    F.append(q)
            flip = (score < 0) != (side < 0)
            for q in F:
                q = tuple(dict.fromkeys(q)) if len({tuple(self.v[k]) for k in q}) == 4 else q
                self.f.append(tuple(reversed(q)) if flip else q)
                self.slot.append(SLOTS.index(slot))
                self.smooth.append(smooth)

    def lathe(self, prof, c, slot, tint=W1, seg=16, rot=None, tints=None):
        """Turned body: prof = [(radius, z)...] from bottom to top, round z at c."""
        m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else Matrix.Identity(3)
        c = V(c)
        rows = [[V((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg + 1)] for r, z in prof]
        zs = [z for _, z in prof]
        self.sheet_of(rows, slot, tint, lambda p: m @ p + c, outward=m @ V((0, 0, (min(zs) + max(zs)) / 2)) + c, tints=(lambda j, i: tints(j)) if tints else None)

    def ball(self, c, r, slot, tint=W1, seg=12, squash=1.0):
        self.lathe([(r * math.sin(math.pi * k / (seg // 2)), -r * squash * math.cos(math.pi * k / (seg // 2))) for k in range(seg // 2 + 1)], c, slot, tint, seg)

    # ---------------------------------------------------------------- ship parts
    def hull(self, stations, bands, sides=(1, -1), cols=5, inside=None, slot=PAINT):
        """Skin of the hull. stations = [(x, [(half_width, z), ...from keel to rail])...], the same number of points each, stern to bow.
        bands = [(z_top, slot, tint), ...] from below: boot top, stripes. inside: distance of an inner skin (bulwark) above its z: (d, z, slot, tint).
        Points between the stations are rounded (Catmull-Rom) along x; `cols` per span."""
        def cr(a, b, c, d, t):
            return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
        S = [(x, [V((0, p[0], p[1])) for p in pts]) for x, pts in stations]
        X, R = [], []
        for i in range(len(S) - 1):
            g = [S[max(0, min(len(S) - 1, i + k))] for k in (-1, 0, 1, 2)]
            for q in range(cols):
                t = q / cols
                X.append(lerp(g[1][0], g[2][0], t))
                R.append([cr(*(g[k][1][m] for k in range(4)), t) for m in range(len(S[0][1]))])
        X.append(S[-1][0])
        R.append(S[-1][1])
        for row in R:
            for p in row:
                p.y = max(0.0, p.y)
        # fine rows: every span of the section in 3, plus a cut at every band edge
        rows = []
        for x, pts in zip(X, R):
            fine = []
            for a, b in zip(pts, pts[1:]):
                fine += [a.lerp(b, k / 3) for k in range(3)]
            fine.append(pts[-1])
            rows.append([V((x, p.y, p.z)) for p in fine])
        for s in sides:
            zlo = -1e9
            for z1, sl, tint in bands:
                part = [self._clip(row, zlo, z1) for row in rows]
                if any(p for p in part):
                    n = max(len(p) for p in part if p)
                    tab = [self._even(p, n) for p in part if p]
                    if len(tab) > 1:
                        self.sheet_of([[V((q.x, s * q.y, q.z)) for q in row] for row in tab], sl, tint, n=None, outward=None, uv=lambda j, i, T=tab: (T[j][i].x, T[j][i].z), off=(0, 0)) \
                            if False else self._skin(tab, s, sl, tint)
                zlo = z1
        if inside:
            d, z0, sl, tint = inside
            for s in sides:
                tab = []
                for row in rows:
                    p = self._clip(row, z0, 1e9)
                    if p:
                        tab.append([V((q.x, max(0.0, q.y - d), q.z)) for q in self._even(p, 4)])
                if len(tab) > 1:
                    self._skin(tab, s, sl, tint, inward=True)
        return rows

    @staticmethod
    def _clip(row, z0, z1):
        out = []
        for a, b in zip(row, row[1:]):
            lo, hi = (a, b) if a.z <= b.z else (b, a)
            if hi.z < z0 or lo.z > z1:
                continue
            pa, pb = a.copy(), b.copy()
            dz = b.z - a.z
            if abs(dz) > 1e-9:
                for p, q in ((pa, a), (pb, b)):
                    t = (min(max(q.z, z0), z1) - a.z) / dz
                    p.xyz = a.lerp(b, t)
            if not out or (out[-1] - pa).length > 1e-6:
                out.append(pa)
            if (out[-1] - pb).length > 1e-6:
                out.append(pb)
        return out if len(out) > 1 else []

    @staticmethod
    def _even(pts, n):
        L = [0.0]
        for a, b in zip(pts, pts[1:]):
            L.append(L[-1] + (b - a).length)
        out, k = [], 0
        for i in range(n):
            t = L[-1] * i / (n - 1)
            while k < len(L) - 2 and L[k + 1] < t:
                k += 1
            out.append(pts[k].lerp(pts[k + 1], (t - L[k]) / max(L[k + 1] - L[k], 1e-9)))
        return out

    def _skin(self, tab, s, slot, tint, inward=False):
        b, ni = len(self.v), len(tab[0])
        for row in tab:
            g = 0.0
            for i, p in enumerate(row):
                g += (p - row[i - 1]).length if i else row[0].z
                self.v.append(V((p.x, s * p.y, p.z)))
                self.uv.append((p.x, g))
                self.uv1.append((0.0, 0.0))
                self.col.append((*tint, 1.0))
        for j in range(len(tab) - 1):
            for i in range(ni - 1):
                q = (b + j * ni + i, b + (j + 1) * ni + i, b + (j + 1) * ni + i + 1, b + j * ni + i + 1)
                q = tuple(k for m, k in enumerate(q) if all((self.v[k] - self.v[o]).length > 1e-6 for o in q[:m]))
                if len(q) < 3:
                    continue
                self.f.append(q if (s < 0) != inward else tuple(reversed(q)))
                self.slot.append(SLOTS.index(slot))
                self.smooth.append(True)

    def deck(self, half, x0, x1, z, slot=DECK, tint=W1, thick=0.0, step=0.35, holes=(), under=None):
        """Flat floor between -half(x) and half(x) (half: number, table [(x, y)...] or function). z: number or function of x.
        holes: (x0, x1, y0, y1). thick > 0 closes the edge; under: (slot, tint) of the ceiling below."""
        hf = table(half)
        zf = z if callable(z) else (lambda x: z)
        X = sorted({x0, x1} | {q for h in holes for q in h[:2] if x0 < q < x1} | {x0 + (x1 - x0) * i / max(1, math.ceil((x1 - x0) / step)) for i in range(max(1, math.ceil((x1 - x0) / step)))})
        ys = sorted({0.0} | {q for h in holes for q in h[2:]})
        for a, b in zip(X, X[1:]):
            if b - a < 1e-5:
                continue
            ha, hb = hf(a), hf(b)
            top = max(ha, hb)
            Y = [q for q in ys if abs(q) < min(ha, hb)]
            m = max(1, math.ceil(top / step))
            Y = sorted(set(Y) | {round(top * i / m, 4) for i in range(-m, m + 1) if abs(top * i / m) < min(ha, hb) - 0.02})
            La, Lb = [-ha] + Y + [ha], [-hb] + Y + [hb]
            for i in range(len(La) - 1):
                ym, xm = (La[i] + La[i + 1] + Lb[i] + Lb[i + 1]) / 4, (a + b) / 2
                if any(h[0] < xm < h[1] and h[2] < ym < h[3] for h in holes):
                    continue
                P = [(a, La[i]), (b, Lb[i]), (b, Lb[i + 1]), (a, La[i + 1])]
                self.poly([(p[0], p[1], zf(p[0])) for p in P], slot, tint, (0, 0, 1), P, off=(0, 0))
                if under:
                    self.poly([(p[0], p[1], zf(p[0]) - max(thick, 0.01)) for p in P], under[0], under[1], (0, 0, -1), P, off=(3, 1))
            if thick:
                for s in (-1, 1):
                    P = [(a, s * ha), (b, s * hb)]
                    self.poly([(*P[0], zf(a) - thick), (*P[1], zf(b) - thick), (*P[1], zf(b)), (*P[0], zf(a))], slot, tint, (0, s, 0), [(a, 0), (b, 0), (b, thick), (a, thick)])
        if thick:
            for x, n in ((x0, -1), (x1, 1)):
                h = hf(x)
                if h > 0.02:
                    self.grid((x, -h, zf(x) - thick), (0, 2 * h, 0), (0, 0, thick), slot, tint, (n, 0, 0))

    def wall_panel(self, a, b, z0, z1, thick, slot, tint, doors=(), windows=(), inner=None, frame=(VARNISH, W1), step=0.4, col=True):
        """Upright wall from a to b (x, y). doors: (t0, t1, z_top); windows: (t0, t1, z0, z1, 'glass'|'open'|'round'), t = metres from a.
        inner: (slot, tint) of the other face (the left side seen from a to b is the outer face). Frames, sills and panes come with it, and the collision."""
        a, b = V((*a, 0)), V((*b, 0))
        d = (b - a)
        L = d.length
        e = d / L
        n = V((-e.y, e.x, 0))
        holes = [(q[0], q[1], -1, q[2] - z0) for q in doors] + [(q[0], q[1], q[2] - z0, q[3] - z0) for q in windows]
        up = V((0, 0, z1 - z0))
        for side, (sl, ti) in ((1, (slot, tint)), (-1, inner or (slot, tint))):
            self.grid(a + V((0, 0, z0)) + n * side * thick / 2, d, up, sl, ti, n * side, step, holes=holes)
        for p, q in ((0, L), ):
            for t, sg in ((p, -1), (q, 1)):
                self.grid(a + e * t + V((0, 0, z0)) - n * thick / 2, n * thick, up, slot, tint, e * sg, 9)
        self.grid(a + V((0, 0, z1)) - n * thick / 2, d, n * thick, slot, tint, (0, 0, 1), 9)
        rot = Matrix((e, n, V((0, 0, 1)))).transposed()
        at = lambda t, z, o=0.0: a + e * t + n * o + V((0, 0, z))
        fr, w = frame, 0.07
        for t0, t1, zt in doors:
            for t in (t0, t1):
                self.box(at(t, (z0 + zt) / 2), (w, thick + 0.05, zt - z0), *fr, rot=rot, bevel=0.01)
            self.box(at((t0 + t1) / 2, zt + w / 2), (t1 - t0 + 2 * w, thick + 0.07, w), *fr, rot=rot, bevel=0.01)
        for q in windows:
            t0, t1, za, zb = q[:4]
            for t in (t0, t1):
                self.box(at(t, (za + zb) / 2), (0.05, thick + 0.04, zb - za + 0.05), *fr, rot=rot, bevel=0.008)
            for z in (za, zb):
                self.box(at((t0 + t1) / 2, z), (t1 - t0 + 0.09, thick + (0.10 if z == za else 0.04), 0.05), *fr, rot=rot, bevel=0.008)
            if len(q) < 5 or q[4] != "open":
                for m in range(1, max(1, round((t1 - t0) / 0.55))):
                    self.box(at(t0 + (t1 - t0) * m / max(1, round((t1 - t0) / 0.55)), (za + zb) / 2), (0.025, 0.04, zb - za), *fr, rot=rot, bevel=0.004)
                self.box(at((t0 + t1) / 2, (za + zb) / 2), (t1 - t0, 0.012, zb - za), GLASS, W1, rot=rot, bevel=0)
        if col:
            cuts = sorted([(q[0], q[1], q[2]) for q in doors])
            t = 0.0
            yaw = math.atan2(e.y, e.x)
            for t0, t1, zt in cuts + [(L, L, z1)]:
                if t0 - t > 0.02:
                    self.solid(at((t + t0) / 2, (z0 + z1) / 2), (t0 - t, max(thick, 0.12), z1 - z0), yaw)
                if t1 > t0 and z1 - zt > 0.02:
                    self.solid(at((t0 + t1) / 2, (zt + z1) / 2), (t1 - t0, max(thick, 0.12), z1 - zt), yaw)
                t = t1

    def rail(self, pts, h=1.0, post=(0.045, PAINT, W1), top=(0.05, VARNISH, W1), bars=2, every=0.9, bar_r=0.014, gap=None, style="bars", col=True):
        """Railing along pts (x, y, z). gap: list of (x0, x1) left open. style: bars | baluster | rope | panel. Comes with its collision."""
        P = [V(p) for p in pts]
        segs = []
        for a, b in zip(P, P[1:]):
            cut = [(0.0, 1.0)]
            for g0, g1 in gap or ():
                nxt = []
                for t0, t1 in cut:
                    if abs(b.x - a.x) < 1e-6:
                        nxt.append((t0, t1)) if not (g0 < a.x < g1) else None
                        continue
                    ta, tb = sorted(((g0 - a.x) / (b.x - a.x), (g1 - a.x) / (b.x - a.x)))
                    nxt += [(p, q) for p, q in ((t0, min(t1, ta)), (max(t0, tb), t1)) if q - p > 0.02]
                cut = nxt
            segs += [(a.lerp(b, p), a.lerp(b, q)) for p, q in cut]
        for a, b in segs:
            d = b - a
            n = max(1, round(d.length / every))
            e = d.normalized()
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                if style == "baluster":
                    self.lathe([(0.045, 0), (0.045, 0.08), (0.02, 0.12), (0.045, h * 0.35), (0.02, h * 0.62), (0.036, h * 0.8), (0.03, h)], p, post[1], post[2], 7)
                else:
                    self.pipe([p, p + V((0, 0, h + (0.05 if style == "rope" else 0)))], post[0] / 2 + 0.006, post[1], post[2], 6)
            if style == "rope":
                for z in (0.55, 0.98):
                    for i in range(n):
                        p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
                        self.pipe([p.lerp(q, t) + V((0, 0, h * z - 0.10 * math.sin(math.pi * t))) for t in (0, 0.17, 0.33, 0.5, 0.67, 0.83, 1)], 0.016, FABRIC, top[2], 6)
            else:
                self.pipe([a + V((0, 0, h)) - e * 0.02, b + V((0, 0, h)) + e * 0.02], top[0] / 2 + 0.008, top[1], top[2], 8, caps=True)
                if style == "bars":
                    for k in range(bars):
                        z = h * (k + 1) / (bars + 1)
                        self.pipe([a + V((0, 0, z)), b + V((0, 0, z))], bar_r, post[1], post[2], 5)
                elif style == "panel":
                    for sd in (1, -1):
                        self.grid(a + V((0, 0, 0.06)), d, (0, 0, h - 0.16), post[1], post[2], V((-e.y, e.x, 0)) * sd, 0.5)
            if col:
                mid = (a + b) / 2
                self.solid(mid + V((0, 0, (h + 0.1) / 2)), (d.length + 0.06, 0.14, h + 0.1 + abs(d.z)), math.atan2(d.y, d.x))

    def stairs(self, foot, yaw, width, rise, run, slot=DECK, tint=W1, side=(VARNISH, W1), rails=(1, -1), rail_kw=None, closed=False, col=True):
        """Steps going up from foot (x, y, z: middle of the lower edge) in direction yaw (degrees). Steps at most 0.21 high; the collision is one ramp."""
        n = math.ceil(rise / 0.21)
        f = V(foot)
        a = math.radians(yaw)
        e, w = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        R = Matrix((e, w, V((0, 0, 1)))).transposed()
        dz, dx = rise / n, run / n
        for i in range(n):
            p = f + e * (dx * (i + 0.5)) + V((0, 0, dz * (i + 1) - 0.02))
            self.box(p + e * -0.012, (dx + 0.025, width, 0.04), slot, tint, rot=R, bevel=0.008)
            if closed:
                self.grid(f + e * dx * i - w * width / 2 + V((0, 0, dz * i)), w * width, (0, 0, dz), side[0], side[1], -e, 9)
        ln, sl = math.hypot(rise, run), math.atan2(rise, run)
        for s in (-1, 1):
            c = f + e * run / 2 + w * s * (width / 2 + 0.02) + V((0, 0, rise / 2 - 0.05))
            self.box(c, (ln, 0.05, 0.24), side[0], side[1], rot=R @ Matrix.Rotation(-sl, 3, "Y"), bevel=0.012)
            if s in rails:
                q = f + w * s * (width / 2 + 0.02)
                self.rail([q + V((0, 0, 0.05)), q + e * run + V((0, 0, rise + 0.05))], 0.92, col=False, **(rail_kw or {}))
                if col:
                    for k in range(3):
                        t = (k + 0.5) / 3
                        self.solid(q + e * run * t + V((0, 0, rise * t + 0.5)), (run / 3 + 0.02, 0.10, 1.0 + rise / 3), a)
        if col:
            t = 0.3
            c = f + e * run / 2 + V((0, 0, rise / 2)) - V((-math.sin(sl) * math.cos(a), -math.sin(sl) * math.sin(a), math.cos(sl))) * t / 2
            self.solid(c, (ln, width, t), a, sl)

    # ---------------------------------------------------------------- small things
    def barrel(self, c, r=0.28, h=0.78, tint=W1, hoop=lin("#4A4644", 1.2), rot=None, slot=DECK):
        P = [(0.0, 0.03), (r * 0.80, 0.03), (r * 0.84, 0), (r * 0.95, h * 0.2), (r, h * 0.5), (r * 0.95, h * 0.8), (r * 0.84, h), (r * 0.80, h - 0.03), (0.0, h - 0.03)]
        self.lathe(P, c, slot, tint, 16, rot)
        m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else Matrix.Identity(3)
        for z, k in ((0.07, 0.885), (0.3, 0.985), (0.7, 0.985), (0.93, 0.885)):
            self.lathe([(r * k + 0.002, h * z - 0.022), (r * k + 0.012, h * z - 0.02), (r * k + 0.012, h * z + 0.02), (r * k + 0.002, h * z + 0.022)], c, STEEL, hoop, 16, m)

    def crate(self, c, s, tint=W1, yaw=0.0, slot=DECK, slat=0.11):
        """Slatted crate standing on c."""
        R, h, c = Matrix.Rotation(yaw, 3, "Z"), V(s) * 0.5, V(c)
        self.box(c + V((0, 0, h.z)), (s[0] - 0.05, s[1] - 0.05, s[2] - 0.03), slot, tuple(t * 0.45 for t in tint), rot=R, bevel=0)
        k = max(2, round(s[2] / (slat + 0.015)))
        for i in range(k):
            z, g = (i + 0.5) * s[2] / k, tuple(t * self.r.uniform(0.82, 1.08) for t in tint)
            for ax in (0, 1):
                for sg in (-1, 1):
                    p = V((0, 0, z))
                    p[1 - ax] = sg * (h[1 - ax] - 0.012)
                    q = [0.02, 0.02, s[2] / k - 0.014]
                    q[ax] = s[ax]
                    self.box(c + R @ p, q, slot, g, rot=R, bevel=0.004)
        for a in (-1, 1):
            for b in (-1, 1):
                self.box(c + R @ V((a * (h.x + 0.004), b * (h.y + 0.004), h.z)), (0.06, 0.06, s[2] + 0.01), slot, tint, rot=R, bevel=0.006)
        k = max(2, round(s[0] / 0.13))
        for i in range(k):
            self.box(c + R @ V(((i + 0.5) * s[0] / k - h.x, 0, s[2])), (s[0] / k - 0.012, s[1], 0.02), slot, tuple(t * self.r.uniform(0.85, 1.05) for t in tint), rot=R, bevel=0.004)

    def bottle(self, c, h=0.28, tint=lin("#2F5A33", 1.3), r=0.04, rot=None, label=None):
        P = [(0, 0), (r, 0), (r, h * 0.55), (r * 0.9, h * 0.64), (r * 0.36, h * 0.76), (r * 0.36, h * 0.95), (r * 0.45, h * 0.95), (r * 0.45, h), (0, h)]
        self.lathe(P, c, GLASS, tint, 8, rot)
        if label:
            self.lathe([(r + 0.001, h * 0.15), (r + 0.001, h * 0.45)], c, FABRIC, label, 8, rot)

    def rope(self, pts, r=0.02, tint=lin("#B49F79", 1.1), sag=0.0, seg=6):
        P = [V(p) for p in pts]
        if sag:
            Q = []
            for a, b in zip(P, P[1:]):
                Q += [a.lerp(b, i / 8) - V((0, 0, sag * math.sin(math.pi * i / 8))) for i in range(8)]
            P = Q + [P[-1]]
        self.pipe(P, r, FABRIC, tint, seg, caps=True)

    def lantern(self, c, tint=lin("#4A4038", 1.2), light="#FFC46B", s=1.0, metal=BRASS):
        """Hangs below c."""
        c = V(c)
        self.pipe([c, c - V((0, 0, 0.06 * s))], 0.006 * s, metal, tint, 5)
        self.lathe([(0.01 * s, -0.05 * s), (0.075 * s, -0.10 * s), (0.08 * s, -0.115 * s)], c, metal, tint, 10)
        self.lathe([(0.0, -0.30 * s), (0.045 * s, -0.30 * s), (0.058 * s, -0.21 * s), (0.045 * s, -0.115 * s)], c, GLOW, lin(light), 10)
        self.lathe([(0.0, -0.345 * s), (0.07 * s, -0.345 * s), (0.075 * s, -0.31 * s), (0.05 * s, -0.295 * s)], c, metal, tint, 10)
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            d = V((math.cos(a), math.sin(a), 0)) * 0.068 * s
            self.pipe([c + d - V((0, 0, 0.11 * s)), c + d * 1.05 - V((0, 0, 0.21 * s)), c + d - V((0, 0, 0.31 * s))], 0.0045 * s, metal, tint, 4)

    def bulbs(self, pts, light="#FFD9A0", every=0.35, r=0.028, cord=0.006, sag=0.0):
        """A string of bulbs along pts."""
        P = [V(p) for p in pts]
        for a, b in zip(P, P[1:]):
            n = max(1, round((b - a).length / every))
            at = lambda t: a.lerp(b, t) - V((0, 0, sag * 4 * t * (1 - t)))
            self.pipe([at(i / n) for i in range(n + 1)], cord, STEEL, (0.05, 0.05, 0.05), 4)
            for i in range(n):
                self.ball(at((i + 0.5) / n) - V((0, 0, r)), r, GLOW, lin(light), 6)

    def cloth(self, a, b, c, d, slot=FABRIC, tint=W1, sag=0.12, n=8, stripes=None, two=True):
        """Awning or flag between four corners a b c d (a-b one edge, d-c the other). stripes: list of tints across a-b."""
        a, b, c, d = V(a), V(b), V(c), V(d)
        m = (len(stripes) if stripes else 1)
        k = max(n, m)
        k = math.ceil(k / m) * m
        for q in range(m):
            rows = []
            for j in range(n + 1):
                v = j / n
                rows.append([a.lerp(b, u).lerp(d.lerp(c, u), v) - V((0, 0, sag * 4 * v * (1 - v) * (0.6 + 0.4 * math.sin(math.pi * u)))) for u in [(q * (k // m) + i) / k for i in range(k // m + 1)]])
            self.sheet_of(rows, slot, stripes[q] if stripes else tint, n=(0, 0, 1), two=two, off=(q * 0.37, 0))

    # ---------------------------------------------------------------- collision
    def solid(self, c, s, yaw=0.0, pitch=0.0):
        """Collision box, metres and radians in this frame. pitch > 0: its +x end is higher."""
        self.ship.boxes.setdefault(self.name, []).append([[round(c[0] * 100, 1), round(-c[1] * 100, 1), round(c[2] * 100, 1)], [round(q * 100, 1) for q in s],
                                                          round(-math.degrees(yaw), 2), round(math.degrees(pitch), 2)])

    def floor_solid(self, x0, x1, y0, y1, z, thick=0.3):
        self.solid(((x0 + x1) / 2, (y0 + y1) / 2, z - thick / 2), (x1 - x0, abs(y1 - y0), thick))

    def deck_solid(self, half, x0, x1, z, thick=0.3, step=1.0, holes=()):
        """Boxes under a deck() with the same outline."""
        hf, n = table(half), max(1, math.ceil((x1 - x0) / step))
        X = sorted({x0 + (x1 - x0) * i / n for i in range(n + 1)} | {q for h in holes for q in h[:2]})
        for a, b in zip(X, X[1:]):
            w, m = min(hf(a), hf(b)), (a + b) / 2
            zz = z((a + b) / 2) if callable(z) else z
            runs = [(-w, w)]
            for h in holes:
                if h[0] < m < h[1]:
                    runs = [(p, q) for r0, r1 in runs for p, q in ((r0, min(r1, h[2])), (max(r0, h[3]), r1)) if q - p > 0.02]
            for p, q in runs:
                self.floor_solid(a, b, p, q, zz, thick)

    def wall_solid(self, pts, z0, z1, thick=0.15, gap=None):
        """Upright boxes along pts (x, y). gap: list of (x0, x1)."""
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            runs = [(0.0, 1.0)]
            for g0, g1 in gap or ():
                if abs(xb - xa) < 1e-6:
                    continue
                ta, tb = sorted(((g0 - xa) / (xb - xa), (g1 - xa) / (xb - xa)))
                runs = [(p, q) for r0, r1 in runs for p, q in ((r0, min(r1, ta)), (max(r0, tb), r1)) if q - p > 0.01]
            for p, q in runs:
                a, b = V((lerp(xa, xb, p), lerp(ya, yb, p), 0)), V((lerp(xa, xb, q), lerp(ya, yb, q), 0))
                d = b - a
                self.solid(((a.x + b.x) / 2, (a.y + b.y) / 2, (z0 + z1) / 2), (d.length + 0.05, thick, z1 - z0), math.atan2(d.y, d.x))

    # ---------------------------------------------------------------- out
    def occlude(self, others=(), rays=20, reach=1.4):
        """Occlusion into the alpha of the vertex colour. others: kits whose surfaces cast it too."""
        vs, fs = [tuple(v) for v in self.v], list(self.f)
        for k in others:
            b = len(vs)
            vs += [tuple(v) for v in k.v]
            fs += [tuple(i + b for i in f) for f in k.f]
        tree = BVHTree.FromPolygons(vs, fs, epsilon=0.0)
        rnd = random.Random(5)
        dirs = []
        for i in range(rays):                                  # cosine spread
            u, a = (i + 0.5) / rays, i * 2.399963
            q = math.sqrt(u)
            dirs.append(V((q * math.cos(a), q * math.sin(a), math.sqrt(1 - u))))
        cache, out = {}, {}
        glow = SLOTS.index(GLOW)
        for f, sl in zip(self.f, self.slot):
            P = [self.v[i] for i in f]
            n = (P[1] - P[0]).cross(P[2] - P[0])
            if n.length < 1e-12 and len(P) > 3:
                n = (P[2] - P[0]).cross(P[3] - P[0])
            if n.length < 1e-12 or sl == glow:
                continue
            n.normalize()
            mid = sum(P, V((0, 0, 0))) / len(P)
            q = n.to_track_quat("Z", "Y")
            for i, p in zip(f, P):
                key = (round(p.x, 2), round(p.y, 2), round(p.z, 2), round(n.x, 1), round(n.y, 1), round(n.z, 1))
                a = cache.get(key)
                if a is None:
                    o = p + n * 0.012 + (mid - p) * 0.06
                    hit = 0.0
                    for d in dirs:
                        r = tree.ray_cast(o, q @ d, reach)
                        if r[0] is not None:
                            hit += 1.0 - 0.6 * r[3] / reach
                    a = cache[key] = max(0.12, 1.0 - hit / rays)
                s = out.setdefault(i, [0.0, 0])
                s[0] += a
                s[1] += 1
        for i, (s, n) in out.items():
            self.col[i] = (*self.col[i][:3], s / n)

    def mesh_object(self, scale=1.0, flat=False):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(q / scale for q in v) for v in self.v], [], self.f)
        used = [i for i in range(len(SLOTS)) if i in set(self.slot)]
        for i in used:
            me.materials.append(bpy.data.materials.get(SLOTS[i]) or bpy.data.materials.new(SLOTS[i]))
        me.polygons.foreach_set("material_index", [used.index(s) for s in self.slot])
        me.polygons.foreach_set("use_smooth", self.smooth)
        uv, co = me.uv_layers.new(name="UV0"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        uv1 = me.uv_layers.new(name="UV1")
        li = [0] * len(me.loops)
        me.loops.foreach_get("vertex_index", li)
        uv.uv.foreach_set("vector", [q for i in li for q in self.uv[i]])
        uv1.uv.foreach_set("vector", [0.0] * (2 * len(li)))
        co.data.foreach_set("color", [q for i in li for q in self.col[i]])
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def report(self):
        per = {}
        for f, s in zip(self.f, self.slot):
            per[SLOTS[s]] = per.get(SLOTS[s], 0) + len(f) - 2
        lo, hi = ([fn(v[i] for v in self.v) for i in range(3)] for fn in (min, max))
        print("[SHIP] %s %d tris %s box %s %s, %d solids" % (self.name, self.tris(), per, [round(q, 2) for q in lo], [round(q, 2) for q in hi], len(self.ship.boxes.get(self.name, []))))


def table(t):
    """number, function or [(x, y)...] -> function"""
    if callable(t):
        return t
    if not hasattr(t, "__len__"):
        return lambda x: t

    def f(x):
        if x <= t[0][0]:
            return t[0][1]
        for (a, p), (b, q) in zip(t, t[1:]):
            if x <= b:
                return p + (q - p) * (x - a) / max(b - a, 1e-9)
        return t[-1][1]
    return f


class Seats(list):
    """G-330: where one can sit, for "seats" of <Ship>.json exactly as the club ship writes them (G-100): the point on the floor under the
    sitter's pelvis in the hull's space of the game (cm, y to the right), yaw = the way he looks there, pose "Sofa" (the clip sits 42 cm high)
    or "Bar" (72 cm). The height of the clip is taken from the real seat, so the body lands on the cushion."""
    HIGH = {"Sofa": 0.42, "Bar": 0.72}

    def add(self, x, y, z, yaw, surface, pose="Sofa"):
        """(x, y): under the pelvis, z: the floor, metres in the ship's frame; yaw: degrees in this frame; surface: the real seat over z."""
        w = -yaw % 360
        self.append(dict(at=[round(x * 100, 1), round(-y * 100, 1) + 0.0, round((z + surface - self.HIGH[pose]) * 100, 1)], yaw=round(w if w <= 180 else w - 360, 1) + 0.0, pose=pose))

    def on(self, o, turn, x, y, look, surface, pose="Sofa"):
        """The seat of a thing that stands at o = (x, y, z), turned by `turn` degrees: (x, y) and look (degrees) in the thing's own space."""
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        self.add(o[0] + x * c - y * s, o[1] + x * s + y * c, o[2], turn + look, surface, pose)

    def check(self):
        for q, a in enumerate(self):
            for b in self[:q]:
                if (V(a["at"]) - V(b["at"])).length < 59.9:
                    print("[SEAT] FAIL closer than 60 cm:", a, b)
        print("[SEAT] %d seats: %s" % (len(self), ", ".join("%s %s %g" % (a["pose"], a["at"], a["yaw"]) for a in self)))
        return list(self)


def scope(x, y, z, yaw, pitch=0.0):
    """G-330: something to look through, for "scopes" of <Ship>.json: the eye right behind the eyepiece (metres and degrees in the ship's frame)
    -> the hull's space of the game (cm, y to the right); yaw = the way it looks, pitch > 0 = upwards."""
    w = -yaw % 360
    return dict(at=[round(x * 100, 1), round(-y * 100, 1) + 0.0, round(z * 100, 1)], yaw=round(w if w <= 180 else w - 360, 1) + 0.0, pitch=round(pitch, 1))


class Ship:
    def __init__(self, name, scale=1.0):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name, self.scale, self.kits, self.boxes = name, scale, [], {}
        self.data = {"ship": name, "scale": scale, "walks": {}, "lights": [], "trader": None, "culls": {}}

    def mesh(self, name, cull=0):
        """cull: largest distance in cm at which it is drawn, 0 = always"""
        k = ShipKit(name, self, cull)
        self.kits.append(k)
        return k

    def walk(self, name, pts, must_fail=False):
        """Points (x, y) in metres; pier side as built for a pier on -y here = Unreal +y (berth 0)."""
        self.data["walks"][name] = {"pts": [[round(p[0] * 100, 1), round(-p[1] * 100, 1)] for p in pts], "must_fail": must_fail}

    def light(self, name, at, colour, lumens, radius, **more):
        """A lamp to all sides, or with cone (half angle in degrees) a spot that shines along aim (pitch and yaw as Unreal has them; without it straight down).
        shadow: casts shadows, one per ship. specular: strength of its mirror image, 1 without it."""
        more = {k: list(v) if isinstance(v, tuple) else v for k, v in more.items()}
        self.data["lights"].append(dict(name=name, at=[round(at[0] * 100, 1), round(-at[1] * 100, 1), round(at[2] * 100, 1)], color=[round(q, 3) for q in base.lin(colour)], lumens=lumens, radius=radius, **more))

    def trader(self, feet, yaw, box_c, box_s, name="trader"):
        cm = lambda p: [round(p[0] * 100, 1), round(-p[1] * 100, 1), round(p[2] * 100, 1)]
        self.data[name] = dict(feet=cm(feet), yaw=-yaw, box_center=cm(box_c), box_extent=[round(q * 50, 1) for q in box_s])

    def extra(self, **kw):
        self.data.update(kw)

    def finish(self, rays=20):
        os.makedirs(OUT, exist_ok=True)
        for k in self.kits:
            k.occlude([o for o in self.kits if o is not k], rays)
            for o in list(bpy.context.selected_objects):
                o.select_set(False)
            ob = k.mesh_object(self.scale)
            bpy.context.view_layer.objects.active = ob
            ob.select_set(True)
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, k.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                     mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", use_triangles=True)
            bpy.data.objects.remove(ob)
            k.report()
            self.data["culls"][k.name] = k.cull
        self.data["boxes"] = self.boxes
        with open(os.path.join(OUT, self.name + ".json"), "w", encoding="utf8") as f:
            json.dump(self.data, f, indent=None, separators=(",", ":"))
        import ship_solids_g169                                         # G-169: hull skin, roofs, awnings, beams
        ship_solids_g169.complete(self.name)

    # ---------------------------------------------------------------- pictures
    def preview(self, prefix, views, size=(960, 600), samples=24, night=False, man=()):
        """views: (name, eye, target, lens mm). man: (x, y, z) places of a 1.78 m figure for scale."""
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        sc = bpy.context.scene
        for k in self.kits:
            k.mesh_object(1.0)
        for m in SLOTS:
            if m in bpy.data.materials:
                _look(bpy.data.materials[m])
        for p in man:
            for z, r, h in ((0.45, 0.16, 0.9), (1.2, 0.22, 0.6), (1.62, 0.13, 0.28)):
                bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=(p[0], p[1], p[2] + z))
        water = {"Mafia": 0.75, "Club": 1.23, "Casino": 0.27, "BlackMarket": 0.27}.get(self.name, 0.25)
        bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, water))
        m = bpy.data.materials.new("sea")
        m.use_nodes = True
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.02, 0.09, 0.11, 1), 0.25
        bpy.context.object.data.materials.append(m)
        w = sc.world or bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        bg = next((x for x in w.node_tree.nodes if x.type == "BACKGROUND"), None)
        if bg is None:
            bg = w.node_tree.nodes.new("ShaderNodeBackground")
            w.node_tree.links.new(bg.outputs[0], w.node_tree.nodes.new("ShaderNodeOutputWorld").inputs[0])
        bg.inputs[0].default_value, bg.inputs[1].default_value = ((0.10, 0.14, 0.26, 1), 0.35) if night else ((0.55, 0.68, 0.9, 1), 0.9)
        if not night:
            bpy.ops.object.light_add(type="SUN", rotation=(0.8, 0.2, 0.7))
            bpy.context.object.data.energy = 3.0
        for q in self.data["lights"]:
            bpy.ops.object.light_add(type="POINT", location=(q["at"][0] / 100, -q["at"][1] / 100, q["at"][2] / 100))
            bpy.context.object.data.energy, bpy.context.object.data.color = q["lumens"] / 12.0, q["color"]
            if q.get("cone"):
                o, (p, y) = bpy.context.object, (math.radians(v) for v in q.get("aim", (-90, 0)))
                o.data.type = "SPOT"
                o.data.spot_size, o.data.spot_blend, o.data.energy = math.radians(2 * q["cone"]), 0.3, o.data.energy * 2 / (1 - math.cos(math.radians(q["cone"])))
                o.rotation_euler = V((math.cos(p) * math.cos(y), -math.cos(p) * math.sin(y), math.sin(p))).to_track_quat("-Z", "Y").to_euler()
            bpy.context.object.data.shadow_soft_size = 0.1
        import dorm_detail_kit as dk
        sc.render.engine = "CYCLES"
        dk._gpu(sc)
        sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = samples, True, 5
        sc.render.resolution_x, sc.render.resolution_y = size
        os.makedirs(SHOTS, exist_ok=True)
        for name, eye, target, lens in views:
            c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
            sc.collection.objects.link(c)
            c.data.lens, c.data.clip_start, c.location = lens, 0.05, eye
            c.rotation_euler = (V(target) - V(eye)).to_track_quat("-Z", "Y").to_euler()
            sc.camera = c
            sc.render.filepath = os.path.join(SHOTS, "%s_%s.png" % (prefix, name))
            bpy.ops.render.render(write_still=True)
            print("[SHIP] picture", sc.render.filepath, flush=True)


def _look(m):
    """The surface as the game draws it: picture x tint x occlusion."""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, bs, vc = N("ShaderNodeOutputMaterial"), N("ShaderNodeBsdfPrincipled"), N("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    L(bs.outputs[0], out.inputs[0])
    if m.name == GLOW:
        e = N("ShaderNodeEmission")
        e.inputs[1].default_value = 6.0
        L(vc.outputs[0], e.inputs[0])
        L(e.outputs[0], out.inputs[0])
        return
    if m.name == GLASS:
        L(vc.outputs[0], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.08
        bs.inputs["Alpha"].default_value = 0.35
        return
    short = m.name
    folder = DORM_TEX if short.startswith("DormB") else TEX
    path = lambda s: os.path.join(folder, "T_%s_%s.png" % (short, s))
    mul = N("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    cols = [i for i in mul.inputs if i.type == "RGBA"]
    res = next(o for o in mul.outputs if o.type == "RGBA")
    if os.path.exists(path("BC")):
        uv, mp = N("ShaderNodeUVMap"), N("ShaderNodeMapping")
        uv.uv_map = "UV0"
        mp.inputs["Scale"].default_value = (1 / TILE[short],) * 3
        L(uv.outputs[0], mp.inputs[0])
        t = {}
        for s in ("BC", "N", "ORM"):
            t[s] = N("ShaderNodeTexImage")
            t[s].image = bpy.data.images.load(path(s), check_existing=True)
            t[s].image.colorspace_settings.name = "sRGB" if s == "BC" else "Non-Color"
            t[s].image.alpha_mode = "CHANNEL_PACKED"
            L(mp.outputs[0], t[s].inputs[0])
        L(t["BC"].outputs[0], cols[0])
        L(t["BC"].outputs[1], mul.inputs[0])
        sep = N("ShaderNodeSeparateColor")
        L(t["ORM"].outputs[0], sep.inputs[0])
        L(sep.outputs[1], bs.inputs["Roughness"])
        L(sep.outputs[2], bs.inputs["Metallic"])
        g, inv, cb, nm = N("ShaderNodeSeparateColor"), N("ShaderNodeMath"), N("ShaderNodeCombineColor"), N("ShaderNodeNormalMap")
        inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
        nm.uv_map = "UV0"
        for a, b in ((t["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
            L(a, b)
    else:
        cols[0].default_value, mul.inputs[0].default_value = (0.7, 0.7, 0.7, 1), 1.0
    L(vc.outputs[0], cols[1])
    ao = N("ShaderNodeMix")
    ao.data_type, ao.blend_type = "RGBA", "MULTIPLY"
    ao.inputs[0].default_value = 1.0
    c2 = [i for i in ao.inputs if i.type == "RGBA"]
    rng = N("ShaderNodeMapRange")
    rng.inputs["To Min"].default_value = 0.45
    L(vc.outputs[1], rng.inputs["Value"])
    L(res, c2[0])
    L(rng.outputs[0], c2[1])
    L(next(o for o in ao.outputs if o.type == "RGBA"), bs.inputs["Base Color"])


if __name__ == "__main__":                                      # a small boat with one of everything: does the kit work?
    s = Ship("KitTest", 2.0)
    h = s.mesh("SM_KitTest")
    st = [(-4, [(0, .2), (1.2, .3), (1.6, 1.0), (1.7, 2.0)]), (0, [(0, 0), (1.5, .2), (2.0, 1.0), (2.2, 1.9)]), (3, [(0, .1), (.8, .4), (1.4, 1.1), (1.8, 2.1)]), (5, [(0, .8), (0.02, 1.2), (.04, 1.8), (.06, 2.5)])]
    h.hull(st, [(0.5, PAINT, lin("#7A2A22", 1.2)), (1.6, PAINT, lin("#274A5A", 1.2)), (9, PAINT, lin("#D9CFB2", 1.2))], inside=(0.1, 1.2, PAINT, lin("#D9CFB2", 1.1)))
    half = [(-4, 1.55), (0, 2.0), (3, 1.5), (4.8, 0.05)]
    h.deck(half, -4, 4.8, 1.2)
    h.deck_solid(half, -4, 4.5, 1.2)
    h.wall_panel((-3, -1.3), (0, -1.3), 1.2, 3.5, 0.08, PAINT, lin("#D9CFB2", 1.2), doors=[(1.6, 2.8, 3.35)], windows=[(0.3, 1.3, 2.1, 3.0, "glass")])
    h.stairs((0.6, 0.8, 1.2), 180, 1.1, 2.3, 2.4)
    h.rail([(0, -2.0, 1.9), (3, -1.6, 2.0)], 0.5, style="baluster")
    h.barrel((1.5, 0, 1.2))
    h.crate((2.3, 0.4, 1.2), (0.6, 0.5, 0.45), yaw=0.3)
    h.lantern((0.8, -0.6, 3.4))
    h.cushion((-1.5, 0, 1.45), (1.4, 0.7, 0.5), tint=lin("#7E1D20", 1.3))
    h.cloth((-3, -1.5, 3.7), (-3, 1.5, 3.7), (0.3, 1.5, 3.6), (0.3, -1.5, 3.6), stripes=[lin("#A8402F"), lin("#CFC3A4")] * 4)
    s.light("a", (0, 0, 3.2), "#FFD9A0", 1200, 500)
    s.finish(12)
    s.preview("kit", [("a", (6.5, -7.5, 5.5), (0, 0, 1.7), 40)], size=(800, 520), samples=12, man=[(0.9, -0.9, 1.2)])
