"""
G-91: the miner's headlamp, one complete model per level (kit: tool_kit_g91.py).

  blender --background --factory-startup --python Tools/Blender/build_tool_lamp_g91.py -- [1..5] [bake] [look] [lines] [icon] [check]
      1..5: only these levels (default all); bake: textures and FBX; look: the pictures; lines: only all five side by side; icon: T_Icon_IB_Flashlight
      check: measures and turned-over faces of the exported models

The strap follows the egg-shaped path of the old lamp (build_headlamp.py), its inside 0.010 within it. Front = +X, wearer's left = +Y.
Everything sits on the strap through S: along (metres from the middle of the forehead, + to the left), up, out (from the inside of the strap).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tool_kit_g91 as tk                                                                          # noqa: E402
from tool_kit_g91 import PI, Tool, icon, studio, words                                             # noqa: E402

RX_FRONT, RX_BACK, RY, INSIDE = 0.174, 0.223, 0.191, -0.010
EGG = 0.125                                                                                        # wider behind the ears than at the temples: measured on SK_Zargana and SK_Prisoner_G50_1
ZC = 0.014                                                                                         # the middle of the lens


def split(t, angle):
    """Smooth faces with real edges, for a mesh whose faces already look the right way"""
    for f in t.faces:
        f.smooth = True
    es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle]
    if es:
        bmesh.ops.split_edges(t, edges=es)
    keep(t)


def keep(t):
    """The kit's add() then doesn't guess anew which side of a face is the outside (open and flat pieces: it guesses wrong)"""
    t.faces.layers.int.get("sharp") or t.faces.layers.int.new("sharp")


class Strap:
    def __init__(self, n=1440):
        self.g, self.s = [2 * PI * i / n for i in range(n + 1)], [0.0]
        P = [self._p(g) for g in self.g]
        for p, q in zip(P, P[1:]):
            self.s.append(self.s[-1] + (q - p).length)
        self.long = self.s[-1]
        self.back = self.long / 2

    @staticmethod
    def _p(g):
        c = math.cos(g)
        return Vector(((RX_FRONT + (RX_BACK - RX_FRONT) * (0.5 - 0.5 * c) + INSIDE) * c, (RY + INSIDE) * math.sin(g) * (1 - EGG * c), 0))

    def _g(self, s):
        s = s % self.long
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            lo, hi = (m, hi) if self.s[m] <= s else (lo, m)
        return self.g[lo] + (self.g[hi] - self.g[lo]) * (s - self.s[lo]) / max(1e-9, self.s[hi] - self.s[lo])

    def n(self, s):
        g = self._g(s)
        t = self._p(g + 1e-3) - self._p(g - 1e-3)
        return Vector((t.y, -t.x, 0)).normalized()

    def at(self, s, up=0.0, out=0.0):
        return self._p(self._g(s)) + self.n(s) * out + Vector((0, 0, up))

    def frame(self, s, up=0.0, out=0.0):
        """Local x along the strap, y up, z outwards"""
        n = self.n(s)
        return Matrix.Translation(self.at(s, up, out)) @ Matrix((Vector((-n.y, n.x, 0)), Vector((0, 0, 1)), n)).transposed().to_4x4()


S = Strap()
BACK = S.back


# -- outlines (lists of (along, up)) ----------------------------------------------------------------------------------------
def rrect(w, h, r, n=3, x=0.0, y=0.0):
    """A rectangle with round corners; r < 0: with corners bitten out"""
    q, out = abs(r), []
    for i, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        cx, cy = sx * (w / 2 - (q if r > 0 else 0)), sy * (h / 2 - (q if r > 0 else 0))
        for k in range(n + 1):
            u = k / n
            g = -PI / 2 + PI / 2 * (i + u) if r > 0 else PI + PI / 2 * (i - u)
            out.append((x + cx + q * math.cos(g), y + cy + q * math.sin(g)))
    return out


def mirrored(half):
    """From the upper half of an outline, left to right, the whole of it"""
    return [(x, -y) for x, y in half] + [(x, y) for x, y in reversed(half) if y > 1e-6]


def moved(pts, x, y=0.0, flip=False):
    q = [(x + (-p if flip else p), y + r) for p, r in pts]
    return q[::-1] if flip else q


def resample(pts, step):
    out = []
    for p, q in zip(pts, pts[1:] + pts[:1]):
        n = max(1, math.ceil(math.hypot(q[0] - p[0], q[1] - p[1]) / step))
        out += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
    return out


def inset(pts, w):
    """The outline moved w inwards"""
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    s, out = (1 if area > 0 else -1), []
    for a, b, c in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        d, e = Vector((b[0] - a[0], b[1] - a[1])).normalized(), Vector((c[0] - b[0], c[1] - b[1])).normalized()
        m = Vector((-d.y - e.y, d.x + e.x)) * s
        m = m.normalized() * min(w * 1.6, w / max(0.3, m.length / 2))
        out.append((b[0] + m.x, b[1] + m.y))
    return out


# -- shapes -----------------------------------------------------------------------------------------------------------------
def turn(a, prof, mat, segs=24, push=None, angle=0.6):
    """(radius, z) points spun round Z with real edges, given from the back over the outside to the front; push(g, z) moves the wall (dents)"""
    t, rings = bmesh.new(), []
    for r, z in prof:
        if r < 1e-5:
            rings.append([t.verts.new((0, 0, z))])
            continue
        rings.append([t.verts.new(((r + (push(2 * PI * k / segs, z) if push else 0)) * math.cos(2 * PI * k / segs),
                                   (r + (push(2 * PI * k / segs, z) if push else 0)) * math.sin(2 * PI * k / segs), z)) for k in range(segs)])
    for A, B in zip(rings, rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            vs = [A[k % len(A)], A[j % len(A)], B[j % len(B)], B[k % len(B)]]
            t.faces.new([v for i, v in enumerate(vs) if v not in vs[:i]])
    for f in t.faces:
        f.normal_update()
    split(t, angle)
    a.add(t, mat)


def on(p, n):
    return Matrix.Translation(Vector(p)) @ Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()


def dot(a, p, n, r, mat, high=0.6, segs=8):
    """A small round head"""
    with a.moved(on(p, n)):
        turn(a, [(r, -0.0008), (r * 0.82, r * high * 0.72), (0, r * high)], mat, segs, angle=1.2)


def hexn(a, p, n, r, mat, washer=None, high=0.8):
    with a.moved(on(p, n) @ Matrix.Rotation(a.rng.uniform(0, 1), 4, "Z")):
        if washer:
            turn(a, [(r * 1.5, -0.0006), (r * 1.5, r * 0.22), (r * 0.8, r * 0.26)], washer, 12)
        turn(a, [(r, 0), (r, r * high), (r * 0.8, r * (high + 0.18)), (0, r * (high + 0.18))], mat, 6, angle=0.4)


def bent(a, pts, o0, o1, mat, step=0.02, bevel=0.0015, segs=1, lift=None, angle=0.5, back=None):
    """A piece with the outline (along, up) laid round the strap, from o0 to o1 outwards; no back where the strap hides it"""
    t = bmesh.new()
    f = t.faces.new([t.verts.new((x, y, o0)) for x, y in pts])
    new = bmesh.ops.extrude_face_region(t, geom=[f])["geom"]
    bmesh.ops.translate(t, vec=(0, 0, o1 - o0), verts=[v for v in new if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    if not (max(abs(p[1]) for p in pts) > 0.024 if back is None else back):
        bmesh.ops.delete(t, geom=[f for f in t.faces if all(abs(v.co.z - o0) < 1e-7 for v in f.verts)], context="FACES_ONLY")
    if bevel:
        es = [e for e in t.edges if all(abs(v.co.z - o1) < 1e-7 for v in e.verts)]
        bmesh.ops.bevel(t, geom=es, offset=bevel, segments=segs, affect="EDGES", profile=0.5, clamp_overlap=True)
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    n = max(1, round((x1 - x0) / step))
    for i in range(1, n):
        bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=(x0 + (x1 - x0) * i / n, 0, 0), plane_no=(1, 0, 0))
    for v in t.verts:
        x, y, o = v.co
        v.co = S.at(x, y, o + (lift(x, y) if lift else 0))
    for f in t.faces:
        f.normal_update()
    split(t, angle)
    a.add(t, mat)


def rim(a, pts, wide, o0, o1, mat, step=0.02, crown=0.0):
    """A border that follows an outline laid round the strap: buckles, frames, edges of plates"""
    p = resample(pts, step)
    q = inset(p, wide)
    rows = []
    for (x, y), (u, v) in zip(p, q):
        row = [S.at(x, y, o0), S.at(x, y, o1)]
        if crown:
            row.append(S.at((x + u) / 2, (y + v) / 2, o1 + crown))
        rows.append(row + [S.at(u, v, o1), S.at(u, v, o0)])
    a.loft(rows, mat, closed=True, angle=0.75)


def belt(a, prof, mat, lining=None, n=52, s0=None, s1=None, shape=None, angle=0.62):
    """The strap: its section (up, out) carried all round, or from s0 to s1; shape(s, up, out) -> (up, out). lining: what its inside is made of"""
    first, whole = len(a.bm.faces), s0 is None
    s0, s1 = (0, S.long) if whole else (s0, s1)
    ss = [s0 + (s1 - s0) * i / n for i in range(n if whole else n + 1)]
    a.loft([[S.at(s, *(shape(s, u, o) if shape else (u, o))) for u, o in prof] for s in ss], mat, closed=whole, angle=angle)
    if lining:
        if lining not in a.mats:
            a.mats.append(lining)
        a.bm.faces.ensure_lookup_table()
        for f in a.bm.faces[first:]:
            f.normal_update()
            c = f.calc_center_median()
            if f.normal.x * c.x + f.normal.y * c.y < -0.5 * math.hypot(c.x, c.y):
                f.material_index, f[a.td] = a.mats.index(lining), 0.45


def stitches(a, at, long, mat="tk_thread", size=0.010, gap=0.0075, r=0.0013):
    """Thread along a line; at(u) -> point and normal for u from 0 to long"""
    t, n = bmesh.new(), max(1, round(long / (size + gap)))
    for i in range(n):
        m = (i + 0.5) * long / n
        (p, u), (q, _) = at(m - size / 2), at(m + size / 2)
        p, q = Vector(p), Vector(q)
        d, u = (q - p).normalized(), Vector(u).normalized()
        w = u.cross(d) * r
        b = [t.verts.new(x) for x in (p - w - u * 0.0004, p + w - u * 0.0004, q + w - u * 0.0004, q - w - u * 0.0004)]
        c = [t.verts.new(x) for x in (p + d * size * 0.2 + u * r * 1.2, q - d * size * 0.2 + u * r * 1.2)]
        for f in ((b[1], b[2], c[1], c[0]), (b[3], b[0], c[0], c[1]), (b[0], b[1], c[0]), (b[2], b[3], c[1])):
            t.faces.new([v for v in f]).smooth = True
        t.faces.ensure_lookup_table()
        for f in t.faces[-4:]:
            f.normal_update()
            if f.normal.dot(u) < 0:
                f.normal_flip()
    keep(t)
    a.add(t, mat)


def hem(a, up, out, s0, s1, **kw):
    """Stitches along the strap"""
    stitches(a, lambda u: (S.at(s0 + u, up, out), S.n(s0 + u)), s1 - s0, **kw)


def outline_hem(a, pts, out, **kw):
    """Stitches along an outline"""
    p = pts + pts[:1]
    run = [0.0]
    for x, y in zip(p, p[1:]):
        run.append(run[-1] + math.hypot(y[0] - x[0], y[1] - x[1]))

    def at(u):
        i = max(j for j in range(len(p) - 1) if run[j] <= u + 1e-9)
        k = (u - run[i]) / max(1e-9, run[i + 1] - run[i])
        s = p[i][0] + (p[i + 1][0] - p[i][0]) * k
        return S.at(s, p[i][1] + (p[i + 1][1] - p[i][1]) * k, out), S.n(s)
    stitches(a, at, run[-1] - 1e-6, **kw)


def framed(a, pts, o1, wide, high, mat, border, step=0.018, crown=0.0):
    """A plate with a border of another metal round it"""
    bent(a, inset(pts, 0.0020), 0.005, o1, mat, step=step, bevel=0)
    rim(a, pts, wide, 0.0045, o1 + high, border, step=step, crown=crown)


def cable(a, start, s0, s1, up, out, end, r, mat, segs=6, step=0.055):
    """One line from the lamp (points in front()) along the strap to the battery (points in the world)"""
    n, F = max(2, round(abs(s1 - s0) / step)), front()
    a.tube([F @ Vector(p) for p in start] + run_along(s0, s1, up, out, n) + end, r, mat, segs=segs, smooth_path=2)


def ribbon(a, rows, thick, mat, angle=0.7):
    """A flat band along points: rows of (point, vector from its middle to its edge)"""
    secs = []
    for i, (p, w) in enumerate(rows):
        p, w = Vector(p), Vector(w)
        d = (Vector(rows[min(i + 1, len(rows) - 1)][0]) - Vector(rows[max(i - 1, 0)][0])).normalized()
        n = d.cross(w).normalized() * thick / 2
        secs.append([p - w - n, p + w - n, p + w * 0.86 + n, p - w * 0.86 + n])
    a.loft(secs, mat, angle=angle)


def twisted(a, pts, r, mat, turns, lobes=3):
    """A cable of twisted strands: a lobed section that turns as it goes"""
    P, rows, up = [Vector(p) for p in pts], [], None
    n = len(P)
    for i, p in enumerate(P):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        g0 = 2 * PI * turns * i / (n - 1)
        rows.append([p + (up * math.cos(g0 + PI * k / lobes) + side * math.sin(g0 + PI * k / lobes)) * r * (1.0 if k % 2 == 0 else 0.68) for k in range(2 * lobes)])
    a.loft(rows, mat, angle=2.0)


def run_along(s0, s1, up, out, n):
    """Points of something that lies along the strap; up and out may be functions of 0..1"""
    f = lambda v, u: v(u) if callable(v) else v
    return [S.at(s0 + (s1 - s0) * i / n, f(up, i / n), f(out, i / n)) for i in range(n + 1)]


# -- lenses: what glows is broken up by thin dark steps, so that its relief shows although it is lit ---------------------------
def mirror(a, r, z, segs=24):
    turn(a, [(r, z), (0, z)], "tk_mirror", segs)


def forwards(t):
    for f in t.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    keep(t)


def lens_steps(a, radii, z, high, segs=24, gap=0.0016, bulge=0.0030):
    """Rings of glass, every one a step higher than the one round it; radii from the outside in, the last one is the round middle"""
    with a.glowing(), a.fine(0.5):
        for i, r in enumerate(radii):
            z0 = z + high * i
            if i == len(radii) - 1:
                turn(a, [(r, z0 - 0.003), (r * 0.96, z0 + r * 0.05), (r * 0.62, z0 + r * 0.24), (0, z0 + r * 0.33)], "tk_glass", segs, angle=1.3)
            else:
                q = radii[i + 1] + gap
                turn(a, [(r, z0 - 0.002), ((r * 2 + q) / 3, z0 + bulge), (q, z0 + bulge * 0.5), (q, z0 - 0.003)], "tk_glass", segs, angle=1.3)


def lens_ribs(a, r, z, n, rib=0.0032, dome=0.007, gap=0.0007, rows=4):
    """Upright ribs of glass, cut round"""
    t = bmesh.new()
    lift = lambda x, y: z + dome * (1 - min(1, (x * x + y * y) / r / r))
    half = lambda x: math.sqrt(max(0.0, r * r - x * x))
    for i in range(n):
        x0, x1 = -r + 2 * r * i / n + gap, -r + 2 * r * (i + 1) / n - gap
        xs = (x0, x0 + (x1 - x0) * 0.25, (x0 + x1) / 2, x1 - (x1 - x0) * 0.25, x1)
        hs = (-0.002, rib * 0.7, rib, rib * 0.7, -0.002)
        g = [[t.verts.new((x, half(x) * (2 * j / rows - 1), lift(x, half(x) * (2 * j / rows - 1)) + h)) for j in range(rows + 1)] for x, h in zip(xs, hs)]
        for p, q in zip(g, g[1:]):
            for j in range(rows):
                t.faces.new((p[j], q[j], q[j + 1], p[j + 1])).smooth = True
    forwards(t)
    with a.glowing(), a.fine(0.5):
        a.add(t, "tk_glass")


def lens_petals(a, r0, r1, z, n, high=0.0045, gap=0.0012, slope=0.004):
    """A ring of cut facets"""
    t = bmesh.new()
    for i in range(n):
        g, w = 2 * PI * i / n, PI / n
        pt = lambda r, dg, up: t.verts.new((r * math.cos(g + dg), r * math.sin(g + dg), z + up + slope * (r1 - r) / (r1 - r0)))
        d0, d1 = w - gap / r0, w - gap / r1
        a0, a1, b0, b1 = pt(r0, -d0, 0), pt(r1, -d1, 0), pt(r0, d0, 0), pt(r1, d1, 0)
        c0, c1 = pt(r0 + (r1 - r0) * 0.16, 0, high), pt(r1 - (r1 - r0) * 0.22, 0, high)
        e = pt(r1 * 1.004, 0, 0)
        for f in ((a0, a1, c1, c0), (b1, b0, c0, c1), (a1, e, c1), (e, b1, c1), (b0, a0, c0)):
            t.faces.new(f)
    forwards(t)
    with a.glowing(), a.fine(0.5):
        a.add(t, "tk_glass")


# -- things several levels have ---------------------------------------------------------------------------------------------
def front(out=0.0, up=ZC):
    """The lamp's own frame: x to the wearer's left, y up, z forwards"""
    return S.frame(0, up, out)


def buckle(a, s, high, out, mat, way=1, wide=0.036, bar=0.0045):
    """Frame, middle bar and prong round the strap at s; the prong points along way"""
    rim(a, rrect(wide, high, 0.007, 2, x=s), bar, out, out + 0.0045, mat, step=0.03)
    x = s - way * wide * 0.28
    a.tube([S.at(x, u, out + 0.0035) for u in (-high / 2 + 0.003, 0, high / 2 - 0.003)], 0.0020, mat, segs=6)
    a.tube([S.at(x + way * wide * k, 0, out + o) for k, o in ((-0.04, 0.0052), (0.06, 0.0075), (0.35, 0.0068), (0.76, 0.0056))], 0.0019, mat, segs=6)


def keeper(a, s, high, out, mat, wide=0.013, thick=0.0032):
    """A loop that holds the loose end down"""
    bent(a, rrect(wide, high, 0.002, 1, x=s), 0.002, out + thick, mat, bevel=0.0014)


def eyelets(a, ss, out, r=0.0028, ringed=None):
    for s in ss:
        p, n = S.at(s, 0, out), S.n(s)
        with a.moved(on(p, n)):
            if ringed:
                turn(a, [(r * 1.9, -0.0004), (r * 1.6, 0.0010), (r, 0.0008), (r, 0.0002)], ringed, 10)
            turn(a, [(r, 0.0003), (0, 0.0003)], "tk_rubber", 8)


def clip(a, s, up, out, r, mat, wide=0.008, flat=0.007, screw="tk_steel"):
    """A saddle over a cable of radius r that lies on the strap, with one screwed tongue below"""
    pts = [(up + r + 0.003, 0.0004), (up + r + 0.0012, r), (up + r * 0.7, 2 * r + 0.0010), (up - r * 0.7, 2 * r + 0.0010), (up - r - 0.0012, r), (up - r - 0.0016, 0.0016), (up - r - 0.002 - flat, 0.0014)]
    a.loft([[S.at(s + d, u, out + o + e) for u, o in pts for e in (0,)] + [S.at(s + d, u, out + max(-0.001, o - 0.0018)) for u, o in reversed(pts)] for d in (-wide / 2, wide / 2)], mat, angle=0.5)
    dot(a, S.at(s, up - r - 0.002 - flat * 0.5, out + 0.0014), S.n(s), 0.0024, screw)


# -- the levels -------------------------------------------------------------------------------------------------------------
def level1(a):
    """A dented tin on a strip of rag, held by wire and a bent plate"""
    w, knot = 2 * PI / S.long, 0.300

    flat = ((0, 0.056), (BACK, 0.058), (-0.335, 0.034), (0.185, 0.034))                            # smooth under the plate, the battery and the patches
    near = lambda s, c, d: math.exp(-(math.remainder(s - c, S.long) / d) ** 4)

    def rag(s, u, o):
        """Folds, but nowhere thinner than a leather strap: cap and skin must not come through"""
        tie = math.exp(-((s - knot) / 0.030) ** 2)                                                 # gathered where it is tied
        if o > 0:
            o += 0.0036 * math.sin(19 * w * s + 150 * u) + 0.0020 * math.sin(29 * w * s - 260 * u) + 0.003 * tie
            o = max(o, 0.0105 if abs(u) < 0.020 else 0.0088)
            o += (0.0112 - o) * max(near(s, c, d) for c, d in flat)
        return (u * (1.02 + 0.05 * math.sin(9 * w * s + 1) + 0.05 * math.sin(17 * w * s)) + 0.0018 * math.sin(5 * w * s)) * (1 - 0.22 * tie), o
    prof = [(-0.0225, 0), (-0.0245, 0.0088), (-0.016, 0.0136), (-0.008, 0.0112), (0.001, 0.0142), (0.009, 0.0112), (0.017, 0.0136), (0.0245, 0.0088), (0.0225, 0)]
    belt(a, prof, "tk_cloth", n=56, shape=rag, angle=0.75)

    def skin(s, y):
        """How far out the rag is at that place"""
        q = [rag(s % S.long, u, o) for u, o in prof[1:-1]]
        for (y0, o0), (y1, o1) in zip(q, q[1:]):
            if y <= y1:
                return o0 + (o1 - o0) * max(0.0, (y - y0) / (y1 - y0))
        return q[-1][1]
    _knot(a, knot)
    for s, h, g in ((-0.335, 0.030, 0.10), (0.185, 0.026, -0.08)):                                 # where it tore: patches sewn on with cord
        c, d = math.cos(g), math.sin(g)
        pts = [(s + x * c - y * d, x * d + y * c) for x, y in ((-0.025, -h / 2), (0.022, -h / 2 - 0.003), (0.027, h / 2 - 0.004), (0.004, h / 2 + 0.003), (-0.023, h / 2))]
        bent(a, pts, 0.009, 0.0172, "tk_leather", bevel=0.0012)
        for e in (-1, 1):                                                                          # each stitch from the patch over its edge into the rag
            for y in (-0.008, 0.001, 0.010):
                x0, x1 = s + e * 0.0180, s + e * 0.0320
                a.tube([S.at(x0, y - 0.003, 0.0166), S.at(x0 + e * 0.0025, y - 0.002, 0.0188), S.at(s + e * 0.0265, y, 0.0186), S.at(x1, y + 0.002, skin(x1, y + 0.002) - 0.0006)], 0.0015, "tk_cord", segs=4)
    curl = lambda x, y: 0.009 * max(0, (x + y - 0.064) / 0.016) ** 1.5 + 0.004 * max(0, (-x - y - 0.052) / 0.02) + 0.0006 * math.sin(90 * x + 60 * y)
    bent(a, [(-0.050, -0.022), (-0.046, 0.030), (-0.018, 0.039), (0.012, 0.035), (0.034, 0.038), (0.048, 0.030), (0.051, 0.004), (0.045, -0.023), (0.012, -0.031), (-0.030, -0.028)],
         0.009, 0.0150, "tk_iron_rust", step=0.0125, bevel=0.0010, lift=curl)
    nails = ((-0.041, 0.024), (-0.042, -0.015), (0.040, -0.014), (0.039, 0.024))
    for x, y in nails:
        dot(a, S.at(x, y, 0.0150 + curl(x, y)), S.n(x), 0.0044, "tk_iron", 0.55)
    R = 0.036
    dents = ((2.25, 0.047, 0.0050, 0.34, 0.010), (0.55, 0.040, 0.0032, 0.28, 0.008), (4.3, 0.050, 0.0040, 0.40, 0.009))

    def push(g, z):
        return -sum(d * math.exp(-(math.remainder(g - h, 2 * PI) / v) ** 2 - ((z - c) / q) ** 2) for h, c, d, v, q in dents) + 0.0005 * math.sin(5 * g)
    F = front(0.0030)
    with a.moved(F @ Matrix.Rotation(0.045, 4, "Y") @ Matrix.Rotation(0.05, 4, "X")):
        turn(a, [(0.016, 0.006), (0.016, 0.018), (0.024, 0.021), (0.033, 0.026), (0.037, 0.031), (0.0372, 0.035), (0.0386, 0.0365), (0.0372, 0.038), (0.0370, 0.047), (0.0372, 0.056)],
             "tk_iron_rust", 22, push)
        turn(a, [(0.0300, 0.0545), (0.0425, 0.056), (0.0445, 0.0585), (0.0445, 0.0625), (0.0425, 0.0655), (0.0395, 0.0660), (0.0370, 0.0640)], "tk_iron", 24,
             lambda g, z: 0.0008 * math.sin(3 * g + 1) - 0.0022 * math.exp(-(math.remainder(g - 2.3, 2 * PI) / 0.2) ** 2))
        mirror(a, 0.0375, 0.0615, 20)
        lens_steps(a, [R, 0.021], 0.0625, 0.0024, 22, gap=0.0022)
        coil = [(0.0175 * math.cos(g), 0.0175 * math.sin(g), 0.0105 + 0.0009 * g / 1.6) for g in (0.8 * i for i in range(21))]
        a.tube(coil, 0.0017, "tk_steel", segs=4)                                                   # wire round the neck, and from it to the plate
        loop = [((0.0388 + push(g, 0.0445) * 0.6) * math.cos(g), (0.0388 + push(g, 0.0445) * 0.6) * math.sin(g), 0.0445 + 0.0012 * math.sin(2 * g)) for g in (2 * PI * i / 16 for i in range(16))]
        a.tube(loop, 0.0016, "tk_steel", segs=4, closed=True)                                      # one round the can, its ends twisted together on top
        a.tube([(0.004 + 0.0016 * math.cos(1.5 * i) + 0.0008 * i, 0.0375 + 0.0014 * i, 0.0445 + 0.0016 * math.sin(1.5 * i)) for i in range(11)], 0.0015, "tk_steel", segs=5)
        for g in (0.72, 0.72 + PI / 2):                                                            # two wires over the glass
            c, d = math.cos(g), math.sin(g)
            a.tube([(c * r, d * r, z) for r, z in ((-0.0440, 0.0540), (-0.0462, 0.0610), (-0.0420, 0.0680), (-0.0250, 0.0715), (0, 0.0750), (0.0250, 0.0715), (0.0420, 0.0680), (0.0462, 0.0610), (0.0440, 0.0540))],
                   0.0016, "tk_iron_rust", segs=5)
    for x, y in nails[:3]:                                                                         # wire from the neck to the nails, once round each
        k = 0.0165 / math.hypot(x, y - ZC)
        h = math.atan2(ZC - y, -x)
        p = lambda g: S.at(x + 0.0056 * math.cos(g), y + 0.0056 * math.sin(g), 0.0164 + curl(x, y))
        a.tube([F @ Vector((x * k, (y - ZC) * k, 0.0150)), F @ Vector((x * k * 1.5, (y - ZC) * k * 1.5, 0.0145))] + [p(h + g) for g in (0.9, 2.2, 3.5, 4.8, 6.1)], 0.0015, "tk_steel", segs=4)

    lie = lambda s: 0.004 * math.sin(16 * s) + 0.002                                               # the cable lies on the rag, above its folds
    over = lambda s: max(skin(s + d, lie(s) + y) for d in (-0.012, 0, 0.012) for y in (-0.003, 0.003)) + 0.0028 + 0.0032 * near(s, -0.335, 0.034)
    s0, s1 = -0.072, -BACK + 0.062
    B = S.frame(BACK, 0.002, 0.0120) @ Matrix.Rotation(0.05, 4, "Z")
    cable(a, [(-0.022, 0.012, 0.0255), (-0.034, 0.012, 0.0275), (-0.054, 0.002, 0.0230)], s0, s1, lambda u: lie(s0 + (s1 - s0) * u), lambda u: over(s0 + (s1 - s0) * u),
          [B @ Vector(p) for p in ((0.0500, 0.0060, 0.0100), (0.0440, 0.0110, 0.0140), (0.0360, 0.0120, 0.0140))], 0.0034, "tk_rubber", 5)
    for s, long in ((-0.130, 0.034), (-0.262, 0.020), (-0.430, 0.036)):                            # rag wound round it like tape
        p, q = S.at(s, lie(s), over(s)), S.at(s - long, lie(s - long), over(s - long))
        d, m = (q - p).length, S.at(s - long / 2, lie(s - long / 2), over(s - long / 2))
        with a.moved(on(p + (m - (p + q) / 2) * 0.5, q - p)):
            turn(a, [(0.0030, 0), (0.0058, 0.001), (0.0062, d * 0.42), (0.0051, d * 0.45), (0.0060, d * 0.50), (0.0054, d - 0.001), (0.0030, d)], "tk_cloth", 7, angle=1.2)
    for s in (-0.100, -0.215, -0.290, -0.500):                                                     # sewn onto the strap
        for d in (-0.0022, 0.0022):
            y, o = lie(s), over(s)
            a.tube([S.at(s + d, y - 0.0085, skin(s + d, y - 0.0085) - 0.0006), S.at(s + d, y - 0.0036, o + 0.0040), S.at(s + d, y + 0.0036, o + 0.0040), S.at(s + d, y + 0.0085, skin(s + d, y + 0.0085) - 0.0006)], 0.0014, "tk_cord", segs=4)

    bent(a, rrect(0.094, 0.044, 0.006, 1, x=BACK), 0.009, 0.0150, "tk_leather", bevel=0.0015)       # the battery: a little old tin
    with a.moved(B):
        a.box((0.070, 0.056, 0.032), (0, -0.003, 0.016), "tk_iron_rust", bevel=0.0045, segs=2)
        a.box((0.0745, 0.015, 0.0355), (0.0005, 0.0275, 0.0165), "tk_iron_rust", rot=(0.03, 0, -0.035), bevel=0.0030)
        a.box((0.050, 0.026, 0.002), (0.002, -0.008, 0.0325), "tk_iron", bevel=0.0010)
        for x in (-0.018, 0.021):
            y = 0.0365
            a.tube([(x, 0.030, -0.001), (x, y, 0.004), (x + 0.001, y, 0.030), (x, 0.031, 0.0355), (x - 0.001, -0.005, 0.0352), (x, -0.029, 0.0350), (x, -0.0325, 0.030), (x, -0.0325, 0.004), (x, -0.026, -0.001)],
                   0.0021, "tk_cord", segs=6)
        a.tube([(-0.034, -0.007, -0.001), (-0.0372, -0.007, 0.004), (-0.0372, -0.007, 0.029), (-0.032, -0.007, 0.0347), (0, -0.006, 0.0362), (0.032, -0.005, 0.0347), (0.0372, -0.005, 0.029), (0.0372, -0.005, 0.004), (0.034, -0.005, -0.001)],
               0.0021, "tk_cord", segs=6)
        a.sphere(0.0056, (0.021, -0.0055, 0.0375), "tk_cord", scale=(1.15, 1, 0.75), u=8, v=6)
        for e in ((0.012, -0.012), (0.004, -0.017)):
            a.tube([(0.021, -0.006, 0.0385), (0.021 + e[0] * 0.6, -0.006 + e[1] * 0.3, 0.0410), (0.021 + e[0], -0.006 + e[1], 0.0372)], 0.0019, "tk_cord", segs=5)
        turn_at(a, (0.0345, 0.012, 0.014), (1, 0.1, 0), [(0.0062, 0), (0.0062, 0.003), (0.0046, 0.005), (0, 0.005)], "tk_iron", 8)


def turn_at(a, p, n, prof, mat, segs=16, **kw):
    with a.moved(on(p, n)):
        turn(a, prof, mat, segs, angle=0.75, **kw)


def _knot(a, s):
    """The rag is tied here: a lump, the turn that holds it, two torn ends"""
    with a.moved(S.frame(s, 0.0, 0.0040)):
        a.sphere(0.0125, (-0.0060, 0.0020, 0.0130), "tk_cloth", scale=(0.80, 1.65, 0.80), rot=(0, 0, 0.55), u=10, v=7)
        a.sphere(0.0125, (0.0070, -0.0010, 0.0155), "tk_cloth", scale=(0.78, 1.60, 0.82), rot=(0, 0.15, -0.35), u=10, v=7)
        a.sphere(0.0100, (-0.0190, -0.0020, 0.0100), "tk_cloth", scale=(1.3, 1.1, 0.62), rot=(0, 0, 0.3), u=10, v=6)
    for along, turned in ((((0.006, -0.004, 0.0150), (0.022, -0.012, 0.0190), (0.040, -0.024, 0.0150), (0.056, -0.036, 0.0170), (0.068, -0.046, 0.0130)), 0.62),
                          (((0.004, 0.006, 0.0140), (0.022, 0.010, 0.0200), (0.044, 0.009, 0.0155), (0.066, 0.013, 0.0180), (0.084, 0.010, 0.0140)), -0.05)):
        rows = []
        for i, (x, y, o) in enumerate(along):
            c, d, h = math.sin(turned), math.cos(turned), (0.0075, 0.0100, 0.0125, 0.0130, 0.0100)[i]
            rows.append((S.at(s + x, y, o + 0.0040), (S.at(s + x + 0.001, 0, 0) - S.at(s + x - 0.001, 0, 0)).normalized() * c * h + Vector((0, 0, d * h)) + S.n(s + x) * 0.0014 * (-1) ** i))
        ribbon(a, rows, 0.0044, "tk_cloth", angle=1.0)


def leather(a, high, thick, mat, lining, n=52, edge=0.0025):
    belt(a, [(-high, 0), (-high, thick - edge), (-high + edge, thick), (high - edge, thick), (high, thick - edge), (high, 0)], mat, lining, n=n)


def level2(a):
    """A clean round iron lamp on a leather strap"""
    T = 0.0095
    leather(a, 0.0240, T, "tk_leather", "tk_cloth")
    s = 0.262                                                                                      # buckle and loose end on the left side
    for u in (-0.0185, 0.0185):
        hem(a, u, T, 0.080, s - 0.014)
        hem(a, u, T, s + 0.122, BACK - 0.066)
        hem(a, u, T, BACK + 0.066, S.long - 0.080)
    tongue = [(s - 0.010, -0.0205), (s + 0.098, -0.0205), (s + 0.111, -0.0125), (s + 0.118, 0), (s + 0.111, 0.0125), (s + 0.098, 0.0205), (s - 0.010, 0.0205)]
    bent(a, tongue, T - 0.002, T + 0.0048, "tk_leather", bevel=0.0016)
    for u in (-0.0155, 0.0155):
        hem(a, u, T + 0.0048, s + 0.016, s + 0.096)
    buckle(a, s, 0.062, T + 0.0035, "tk_iron", way=1)
    keeper(a, s + 0.036, 0.0540, T + 0.0048, "tk_leather_dark")
    keeper(a, s + 0.082, 0.0540, T + 0.0048, "tk_leather_dark")
    eyelets(a, (s + 0.054, s + 0.068, s + 0.098), T + 0.0048)

    pad = rrect(0.128, 0.070, 0.016, 3, y=0.002)                                                   # forehead: leather, on it the plate
    bent(a, pad, 0.004, T + 0.0035, "tk_leather_dark", bevel=0.0015)
    outline_hem(a, inset(pad, 0.0045), T + 0.0035)
    bent(a, rrect(0.098, 0.050, 0.010, 2, y=0.004), T, T + 0.0072, "tk_iron", bevel=0.0018)
    for x in (-0.0405, 0.0405):
        for y in (-0.013, 0.021):
            dot(a, S.at(x, y, T + 0.0070), S.n(x), 0.0050, "tk_brass_old")

    with a.moved(front()):
        turn(a, [(0, 0.012), (0.027, 0.012), (0.027, 0.0195), (0.0245, 0.0215), (0.020, 0.0225), (0.020, 0.0270), (0.030, 0.0295), (0.0385, 0.0350), (0.0425, 0.0420), (0.0430, 0.0465)], "tk_iron", 28, angle=0.5)
        turn(a, [(0.0430, 0.0460), (0.0452, 0.0475), (0.0452, 0.0505), (0.0430, 0.0520), (0.0430, 0.0600)], "tk_iron", 28, angle=0.9)
        turn(a, [(0.0430, 0.0585), (0.0495, 0.0595), (0.0522, 0.0625), (0.0528, 0.0680), (0.0515, 0.0730), (0.0480, 0.0755), (0.0445, 0.0750), (0.0425, 0.0725), (0.0425, 0.0690)], "tk_brass_old", 32, angle=0.9)
        for k in range(3):
            g = PI / 2 + 2 * PI * k / 3 + PI / 3
            a.screw((0.0520 * math.cos(g), 0.0520 * math.sin(g), 0.0660), (math.cos(g), math.sin(g), 0), "tk_iron", 0.0042, 0.5 + k)
        mirror(a, 0.0430, 0.0700)
        lens_steps(a, [0.0415, 0.0300, 0.0180], 0.0710, 0.0022, 26, gap=0.0018)
        a.box((0.022, 0.010, 0.022), (0, 0.0440, 0.0440 - 0.006), "tk_brass_old", bevel=0.0025)     # the switch
        a.tube([(0, 0.0475, 0.0380), (0, 0.0555, 0.0335)], 0.0027, "tk_steel", segs=8)
        a.sphere(0.0043, (0, 0.0572, 0.0326), "tk_red", u=8, v=6)
        turn_at(a, (-0.034, 0.004, 0.0345), (-1, 0.0, -0.25), [(0.0072, -0.004), (0.0072, 0.005), (0.0055, 0.0075), (0.0040, 0.0080)], "tk_brass_old", 12)
    cable(a, [(-0.036, 0.0042, 0.0335), (-0.050, 0.0025, 0.0300), (-0.066, -0.0080, 0.0185)], -0.092, -BACK + 0.070, 0.0, T + 0.0030,
          [S.at(-BACK + 0.0600, 0, 0.0170), S.at(-BACK + 0.0500, 0, 0.0200)], 0.0036, "tk_rubber")
    for x in (-0.118, -0.215, -0.315, -0.420):
        clip(a, x, 0.0, T, 0.0034, "tk_brass_old", screw="tk_iron")

    case(a, 0.100, 0.068, 0.008, 0.046, "tk_iron", y=0.002, r=0.010, bevel=0.005)
    bent(a, rrect(0.106, 0.020, 0.006, 2, x=BACK, y=0.029), 0.006, 0.0495, "tk_iron", bevel=0.0035)
    for x in (-0.034, 0.034):                                                                      # two leather straps hold the box
        bent(a, rrect(0.015, 0.0760, 0.003, 1, x=BACK + x, y=0.0025), 0.008, 0.0525, "tk_leather", bevel=0.0028)
        for y in (-0.022, 0.006):
            dot(a, S.at(BACK + x, y, 0.0523), S.n(BACK + x), 0.0036, "tk_brass_old")
    bent(a, rrect(0.018, 0.030, 0.004, 2, x=BACK, y=0.016), 0.044, 0.0520, "tk_brass_old", bevel=0.0015)
    a.tube([S.at(BACK + x, y, o) for x, y, o in ((-0.006, 0.020, 0.0515), (-0.006, 0.010, 0.0545), (0.006, 0.010, 0.0545), (0.006, 0.020, 0.0515))], 0.0015, "tk_steel", segs=5)
    for x in (-0.0445, 0.0445):
        for y in (-0.024, 0.010):
            dot(a, S.at(BACK + x, y, 0.0445), S.n(BACK + x), 0.0032, "tk_steel")
    turn_at(a, S.at(-BACK + 0.0485, 0.0, 0.0200), -(S.at(-BACK, 0, 0) - S.at(-BACK + 0.05, 0, 0)), [(0, -0.002), (0.0070, -0.002), (0.0070, 0.005), (0.0050, 0.008), (0, 0.008)], "tk_brass_old", 10)


def case(a, w, h, o0, o1, mat, y=0.0, r=0.008, bevel=0.004, lift=None):
    """The battery's case, bent round the back of the head"""
    bent(a, rrect(w, h, r, 3, x=BACK, y=y), o0, o1, mat, step=0.02, bevel=bevel, segs=2, lift=lift, angle=0.8)


def level3(a):
    """A steel lamp that tilts in a bracket, cooling ribs, a wire guard; padded strap"""
    T, pads = 0.0085, 21
    long = S.long / pads

    def pad(s, u, o):
        x = (s / long) % 1.0
        k = math.sin(PI * x) ** 0.55 if 0.01 < x < 0.99 else 0.0
        return u, o + 0.0055 * k if o > T else o
    belt(a, [(-0.0265, 0), (-0.0262, T), (-0.0195, T), (-0.0155, T + 0.0014), (0, T + 0.0024), (0.0155, T + 0.0014), (0.0195, T), (0.0262, T), (0.0265, 0)],
         "tk_leather_dark", "tk_cloth", n=pads * 4, shape=pad, angle=1.0)
    for i in range(2, pads - 1):                                                                   # the seams between the pads
        if abs(i * long - BACK) > 0.070:
            stitches(a, lambda u, s=i * long: (S.at(s, u - 0.0165, T + 0.0016), S.n(s)), 0.033, size=0.0075, gap=0.0035, r=0.0012)
    for u in (-0.0222, 0.0222):
        hem(a, u, T, 0.080, BACK - 0.066, size=0.011, gap=0.008)
        hem(a, u, T, BACK + 0.066, S.long - 0.080, size=0.011, gap=0.008)
    for e in (-1, 1):                                                                              # the side fittings: steel, bolted through
        c = e * long * 4.5
        pts = moved(mirrored([(-0.040, 0), (-0.036, 0.0085), (-0.024, 0.0125), (-0.017, 0.0285), (0.017, 0.0285), (0.024, 0.0125), (0.036, 0.0085), (0.040, 0)]), c)
        bent(a, pts, T, T + 0.0100, "tk_steel", bevel=0.0018)
        bent(a, rrect(0.022, 0.044, 0.004, 2, x=c), T + 0.009, T + 0.0122, "tk_brass_old", bevel=0.0012)
        hexn(a, S.at(c, 0, T + 0.0120), S.n(c), 0.0062, "tk_steel")
        for x in (-0.030, 0.030):
            dot(a, S.at(c + x, 0, T + 0.0098), S.n(c + x), 0.0040, "tk_brass_old")

    wave = mirrored([(-0.076, 0), (-0.072, 0.014), (-0.060, 0.021), (-0.052, 0.035), (-0.034, 0.040), (-0.018, 0.0355), (0, 0.041), (0.018, 0.0355), (0.034, 0.040), (0.052, 0.035), (0.060, 0.021), (0.072, 0.014), (0.076, 0)])
    wave = moved(wave, 0, 0.004)
    bent(a, wave, 0.005, T + 0.0085, "tk_steel", step=0.018, bevel=0.0020)
    bent(a, rrect(0.090, 0.050, -0.009, 3, y=0.006), T + 0.007, T + 0.0118, "tk_edge", step=0.018, bevel=0.0015)
    for x in (-0.0635, 0.0635):
        hexn(a, S.at(x, 0.004, T + 0.0083), S.n(x), 0.0058, "tk_brass_old", "tk_edge")
    for x in (-0.0335, 0.0335):
        for y in (-0.0125, 0.0245):
            hexn(a, S.at(x, y, T + 0.0116), S.n(x), 0.0045, "tk_steel")

    with a.moved(front()):
        PIV = 0.070
        for e in (-1, 1):                                                                          # the bracket and its thumbscrews
            arm = [((0.026, 0.0175), 0.013), ((0.046, 0.0190), 0.013), ((0.0590, 0.0250), 0.0135), ((0.0640, 0.0360), 0.013), ((0.0640, 0.0560), 0.012), ((0.0640, PIV - 0.002), 0.0135), ((0.0640, PIV + 0.009), 0.0105), ((0.0640, PIV + 0.0145), 0.0045)]
            rows = [((e * x, 0, z), (0, w, 0)) for (x, z), w in arm]
            ribbon(a, rows if e > 0 else rows, 0.0055, "tk_steel")
            turn_at(a, (e * 0.040, 0, PIV), (e, 0, 0), [(0.0125, 0), (0.0125, 0.012), (0.0095, 0.0135), (0.0095, 0.0225)], "tk_brass_old", 14)
            with a.moved(on((e * 0.0665, 0, PIV), (e, 0, 0))):
                turn(a, [(0.0115, -0.001), (0.0115, 0.0025), (0.0070, 0.0045), (0.0064, 0.0125), (0, 0.0140)], "tk_brass_old", 12)
                for k in (-1, 1):
                    a.plate([(k * 0.004, 0.004), (k * 0.011, 0.0065), (k * 0.0165, 0.0125), (k * 0.0150, 0.0185), (k * 0.0105, 0.0180), (k * 0.004, 0.0105)], -0.0017, 0.0017, "tk_brass_old", bevel=0.0010)
        R = 0.0480
        body = [(0, 0.0225), (0.030, 0.0235), (0.0385, 0.0300)]
        for k in range(4):                                                                         # cooling ribs
            z, r = 0.0325 + 0.0085 * k, 0.0455 + 0.0022 * k
            body += [(r, z), (r, z + 0.0042), (r - 0.0075, z + 0.0046)] + ([(r - 0.0075, z + 0.0083)] if k < 3 else [])
        turn(a, body + [(0.0480, 0.0690), (0.0480, 0.0860)], "tk_steel", 26, angle=0.5)
        turn(a, [(0.0480, 0.0845), (0.0555, 0.0855), (0.0580, 0.0880), (0.0580, 0.0950), (0.0550, 0.0985), (0.0510, 0.0990), (0.0490, 0.0965), (0.0490, 0.0920)], "tk_edge", 32, angle=0.7)
        mirror(a, 0.0495, 0.0935)
        lens_steps(a, [R, 0.0345, 0.0195], 0.0945, 0.0024, 26, gap=0.0020)
        ring = 0.0330                                                                              # the guard: a ring and four bent bars
        a.tube([(ring * math.cos(g), ring * math.sin(g), 0.1125) for g in (2 * PI * k / 20 for k in range(20))], 0.0022, "tk_steel", segs=5, closed=True)
        for k in range(4):
            g = PI / 4 + PI / 2 * k
            c, d = math.cos(g), math.sin(g)
            a.tube([(c * r, d * r, z) for r, z in ((0.0600, 0.0880), (0.0600, 0.0985), (0.0560, 0.1060), (0.0450, 0.1110), (ring, 0.1135), (0, 0.1140))], 0.0022, "tk_steel", segs=5)
            turn_at(a, (c * 0.0575, d * 0.0575, 0.0905), (c, d, 0), [(0.0052, -0.001), (0.0052, 0.0035), (0.0036, 0.0048), (0, 0.0048)], "tk_brass_old", 10)
        turn_at(a, (-0.021, -0.017, 0.0265), (-0.6, -0.5, -0.45), [(0.0078, -0.006), (0.0078, 0.004), (0.0056, 0.0065), (0.0045, 0.0110), (0.0040, 0.0112)], "tk_brass_old", 12)
    up = -0.0175
    cable(a, [(-0.0235, -0.0195, 0.0230), (-0.0380, -0.0290, 0.0185), (-0.0600, -0.0315, 0.0140)], -0.086, -BACK + 0.082, up, T + 0.0045,
          [S.at(-BACK + 0.0730, up, 0.0180), S.at(-BACK + 0.0620, up, 0.0222)], 0.0042, "tk_rubber")
    for i in (2, 3, 6, 8):
        clip(a, -long * i, up, T + 0.0006, 0.0042, "tk_steel", flat=0.0010, wide=0.010, screw="tk_brass_old")

    case(a, 0.118, 0.076, 0.008, 0.050, "tk_steel", y=0.003, r=0.010, bevel=0.005)
    for y in (-0.018, 0.003, 0.024):                                                               # pressed ribs, bolted bands, corners
        bent(a, rrect(0.052, 0.0110, 0.005, 2, x=BACK, y=y), 0.049, 0.0530, "tk_steel", bevel=0.0018)
    for x in (-0.041, 0.041):
        bent(a, rrect(0.017, 0.0835, 0.003, 1, x=BACK + x, y=0.003), 0.008, 0.0550, "tk_edge", bevel=0.0025)
        for y in (-0.024, 0.030):
            hexn(a, S.at(BACK + x, y, 0.0548), S.n(BACK + x), 0.0048, "tk_brass_old")
    turn_at(a, S.at(-BACK + 0.0570, up, 0.0225), S.at(-BACK + 0.075, up, 0.019) - S.at(-BACK + 0.057, up, 0.0225), [(0, -0.003), (0.0085, -0.003), (0.0085, 0.005), (0.0062, 0.008), (0.0055, 0.016), (0.0042, 0.0165)], "tk_brass_old", 12)


def level4(a):
    """Blued steel and brass, a hood over a ribbed lens, rollers that tighten the strap"""
    T, T2 = 0.0080, 0.0130
    leather(a, 0.0270, T, "tk_leather_dark", "tk_cloth")
    leather_top = [(-0.0165, 0.004), (-0.0165, T2 - 0.002), (-0.0145, T2), (0.0145, T2), (0.0165, T2 - 0.002), (0.0165, 0.004)]
    belt(a, leather_top, "tk_leather", n=52)
    c = 0.245
    for u in (-0.0118, 0.0118):
        for p, q in ((0.092, c - 0.036), (c + 0.036, BACK - 0.074), (BACK + 0.074, S.long - c - 0.036), (S.long - c + 0.036, S.long - 0.092)):
            hem(a, u, T2, p, q, size=0.011, gap=0.0075)
    for s in (0.110, 0.150, 0.190, 0.310, 0.355, 0.400, 0.445):
        for e in (-1, 1):
            dot(a, S.at(e * s, 0, T2 - 0.0004), S.n(e * s), 0.0050, "tk_brass", 0.7)
    for e in (-1, 1):
        rollers(a, e * c, T2)

    shield = [(-0.088, 0), (-0.082, 0.0125), (-0.070, 0.0180), (-0.062, 0.0320), (-0.046, 0.0395), (-0.026, 0.0385), (0, 0.0440), (0.026, 0.0385), (0.046, 0.0395), (0.062, 0.0320), (0.070, 0.0180), (0.082, 0.0125), (0.088, 0)]
    shield = moved(mirrored(shield), 0, 0.003)
    framed(a, shield, T2 + 0.0045, 0.0060, 0.0024, "tk_blue", "tk_brass", crown=0.0008)
    for x in (-0.0715, 0.0715):
        hexn(a, S.at(x, 0.003, T2 + 0.0043), S.n(x), 0.0055, "tk_brass", "tk_steel")

    with a.moved(front()):
        turn(a, [(0, 0.012), (0.044, 0.014), (0.044, 0.0190), (0.0415, 0.0215), (0.030, 0.0230), (0.030, 0.0270)], "tk_brass", 24, angle=0.5)
        turn(a, [(0.030, 0.0255), (0.0360, 0.0275), (0.0465, 0.0350), (0.0530, 0.0450), (0.0565, 0.0570), (0.0580, 0.0700)], "tk_blue", 32, angle=0.9)
        for k in range(10):                                                                        # ribs down the bell
            with a.turned(2 * PI * (k + 0.5) / 10):
                a.loft([[(r - 0.003, -w, z), (r + h, -w * 0.6, z), (r + h, w * 0.6, z), (r - 0.003, w, z)] for r, z, w, h in ((0.0360, 0.0285, 0.0020, 0.0008), (0.0465, 0.0350, 0.0030, 0.0035), (0.0530, 0.0450, 0.0032, 0.0040), (0.0565, 0.0570, 0.0030, 0.0036), (0.0578, 0.0670, 0.0026, 0.0024))],
                       "tk_blue", angle=0.8)
        turn(a, [(0.0570, 0.0650), (0.0650, 0.0660), (0.0690, 0.0690), (0.0705, 0.0730), (0.0705, 0.0830), (0.0690, 0.0862), (0.0660, 0.0875), (0.0600, 0.0880), (0.0575, 0.0865), (0.0560, 0.0835), (0.0560, 0.0790)], "tk_brass", 32, angle=0.55)
        for k in range(8):
            g = PI / 8 + 2 * PI * k / 8
            hexn(a, (0.0635 * math.cos(g), 0.0635 * math.sin(g), 0.0874), (0, 0, 1), 0.0043, "tk_steel")
        mirror(a, 0.0565, 0.0800, 28)
        lens_ribs(a, 0.0550, 0.0815, 9)
        hood(a, 0.0730, 0.0690, 0.0885, 0.0290)
        for e in (-1, 1):
            turn_at(a, (e * 0.0385, 0.0, 0.0350), (e, 0, -0.35), [(0.0088, -0.004), (0.0088, 0.0050), (0.0066, 0.0080), (0.0054, 0.0130), (0.0044, 0.0132)], "tk_brass", 12)
    up = 0.0220
    for e in (-1, 1):
        cable(a, [(e * 0.0480, 0.0, 0.0320), (e * 0.0600, 0.0010, 0.0275), (e * 0.0760, 0.0060, 0.0200)], e * 0.102, e * (BACK - 0.082), up, T + 0.0036,
              [S.at(e * (BACK - 0.0750), up, 0.0165), S.at(e * (BACK - 0.0670), up, 0.0215)], 0.0040, "tk_copper")
        for s in (0.130, 0.170, 0.210, 0.285, 0.335, 0.378, 0.424):
            band = [(up + 0.0056, -0.0010), (up + 0.0050, 0.0050), (up + 0.0020, 0.0088), (up - 0.0020, 0.0088), (up - 0.0050, 0.0050), (up - 0.0056, 0.0004)]
            a.loft([[S.at(e * s + d, u, T + o) for u, o in band] for d in (-0.0030, 0.0030)], "tk_brass", angle=0.8)

    case(a, 0.134, 0.088, 0.008, 0.050, "tk_blue", y=0.004, r=0.012, bevel=0.005)
    for y in (-0.0355, 0.0435):                                                                    # brass along the edges
        bent(a, rrect(0.1385, 0.0140, 0.0060, 2, x=BACK, y=y), 0.007, 0.0535, "tk_brass", bevel=0.0030)
        for x in (-0.056, 0.056):
            dot(a, S.at(BACK + x, y, 0.0533), S.n(BACK + x), 0.0040, "tk_steel")
    for x in (-0.0605, 0.0605):
        bent(a, rrect(0.0140, 0.0700, 0.0020, 1, x=BACK + x, y=0.004), 0.007, 0.0525, "tk_brass", bevel=0.0025)
    panel = rrect(0.0880, 0.0560, -0.0090, 3, x=BACK, y=0.004)
    bent(a, panel, 0.048, 0.0525, "tk_leather", step=0.02, bevel=0.0012)
    outline_hem(a, inset(panel, 0.0045), 0.0525, size=0.0075, gap=0.0050, r=0.0012)
    clasp = [(-0.0085, -0.0040), (-0.0050, -0.0085), (0.0050, -0.0085), (0.0085, -0.0040), (0.0085, 0.0180), (0.0135, 0.0240), (0.0135, 0.0420), (-0.0135, 0.0420), (-0.0135, 0.0240), (-0.0085, 0.0180)]
    bent(a, moved(clasp, BACK), 0.050, 0.0560, "tk_brass", bevel=0.0018, back=False)               # the lid's hasp over its stud
    turn_at(a, S.at(BACK, 0.0010, 0.0555), S.n(BACK), [(0.0056, 0), (0.0056, 0.0020), (0.0040, 0.0030), (0.0040, 0.0046), (0, 0.0056)], "tk_blue", 12)
    for x in (-0.0075, 0.0075):
        dot(a, S.at(BACK + x, 0.0330, 0.0558), S.n(BACK), 0.0032, "tk_steel")
    bent(a, rrect(0.0300, 0.0100, 0.0030, 1, x=BACK, y=-0.0150), 0.050, 0.0550, "tk_brass", bevel=0.0014, back=False)

    for e in (-1, 1):
        s = e * (BACK - 0.0660)
        d = S.at(e * (BACK - 0.082), 0, 0.016) - S.at(s, 0, 0.022)
        turn_at(a, S.at(s, up, 0.0220), d, [(0, -0.003), (0.0082, -0.003), (0.0082, 0.0040), (0.0060, 0.0070), (0.0044, 0.0075)], "tk_brass", 12)


def rollers(a, c, out, mat="tk_brass", bars="tk_blue"):
    """Two knurled rollers in a frame, the upper strap runs under them"""
    for u in (-0.0290, 0.0290):
        pts = moved(rrect(0.0600, 0.0120, 0.0050, 2), c, u)
        bent(a, pts, 0.002, out + 0.0105, bars, bevel=0.0020)
        for x in (-0.0140, 0.0140):
            hexn(a, S.at(c + x, u, out + 0.0103), S.n(c + x), 0.0038, mat)
    for x in (-0.0140, 0.0140):
        p = S.at(c + x, -0.0240, out + 0.0028)
        prof = [(0.0082, 0)]
        for i in range(4):
            z = 0.0002 + 0.0126 * i
            prof += [(0.0082, z), (0.0082, z + 0.0099), (0.0062, z + 0.0112)]
        with a.moved(on(p, (0, 0, 1))):
            turn(a, prof[1:-1] + [(0, 0.0479)], mat, 8, angle=0.3)


def hood(a, r, z0, z1, reach, mat="tk_blue", edge="tk_brass", g0=0.16, n=16):
    """A visor over the lens: longest above, running out at the sides"""
    ends, rows = [], []
    for i in range(n + 1):
        u = i / n
        g = g0 + (PI - 2 * g0) * u
        z = z1 - 0.004 + reach * math.sin(PI * u) ** 0.8
        q = r + 0.0030 * math.sin(PI * u) * 0.6
        c, d = math.cos(g), math.sin(g)
        rows.append([Vector((c * r, d * r, z0)), Vector((c * q, d * q, z)), Vector((c * (q - 0.0026), d * (q - 0.0026), z)), Vector((c * (r - 0.0030), d * (r - 0.0030), z0))])
        ends.append((c * (q - 0.0013), d * (q - 0.0013), z))
    a.loft(rows, mat, angle=0.7)
    a.tube(ends, 0.0024, edge, segs=6)


tk.style("lamp_blue", like="tk_blue", wear=0.40)                                                   # the best one is better kept
tk.style("lamp_red", like="tk_leather_red", wear=0.42)


def level5(a):
    """The master's lamp: a big lens in stepped brass, a small lamp on a jointed arm at each side"""
    T = 0.0100
    belt(a, [(-0.0265, 0), (-0.0255, T), (0.0255, T), (0.0265, 0)], "lamp_red", "tk_leather_dark", n=42)
    for e in (-1, 1):                                                                              # brass along both edges
        belt(a, [(e * 0.0232, T - 0.003), (e * 0.0238, T + 0.0020), (e * 0.0276, T + 0.0020), (e * 0.0290, T - 0.0050)], "tk_brass", n=42, angle=0.9)
    c, d = 0.232, 0.408
    for u in (-0.0178, 0.0178):
        for p, q in ((0.100, c - 0.042), (c + 0.042, d - 0.020), (d + 0.020, BACK - 0.080)):
            hem(a, u, T, p, q, size=0.0110, gap=0.0080)
            hem(a, u, T, S.long - q, S.long - p, size=0.0110, gap=0.0080)
    for e in (-1, 1):
        fitting(a, e * c, T)
        bent(a, rrect(0.0240, 0.0610, -0.0060, 2, x=e * d), 0.004, T + 0.0072, "tk_brass", bevel=0.0016)
        for u in (-0.0205, 0.0205):
            dot(a, S.at(e * d, u, T + 0.0070), S.n(e * d), 0.0042, "lamp_blue")
        twisted(a, run_along(e * 0.096, e * (BACK - 0.074), 0.0, T + 0.0050, 25), 0.0066, "tk_copper", 3.5)
        for s in (0.128, 0.166, 0.300, 0.340, 0.372, 0.446):                                       # clips over the braid
            band = [(0.0080, -0.0010), (0.0072, 0.0070), (0.0034, 0.0124), (-0.0034, 0.0124), (-0.0072, 0.0070), (-0.0080, -0.0010)]
            a.loft([[S.at(e * s + x, u, T + o) for u, o in band] for x in (-0.0036, 0.0036)], "tk_brass", angle=0.8)

    half = [(-0.108, 0), (-0.101, 0.0105), (-0.086, 0.0140), (-0.078, 0.0260), (-0.064, 0.0300), (-0.056, 0.0410), (-0.030, 0.0440), (0, 0.0500), (0.030, 0.0440), (0.056, 0.0410), (0.064, 0.0300), (0.078, 0.0260), (0.086, 0.0140), (0.101, 0.0105), (0.108, 0)]
    shield = moved(mirrored(half), 0, 0.002)
    framed(a, shield, T + 0.0085, 0.0056, 0.0027, "lamp_blue", "tk_brass", step=0.022)

    with a.moved(front()):
        turn(a, [(0, 0.012), (0.050, 0.014), (0.050, 0.0195), (0.0470, 0.0225), (0.034, 0.0240), (0.034, 0.0300)], "tk_brass", 20, angle=0.5)
        body = [(0.034, 0.0280), (0.0430, 0.0300)]
        for k in range(4):                                                                         # fins, wider towards the lens
            z, r = 0.0325 + 0.0094 * k, 0.0505 + 0.0042 * k
            body += [(r, z), (r, z + 0.0045), (r - 0.0090, z + 0.0050)] + ([(r - 0.0080, z + 0.0090)] if k < 3 else [])
        turn(a, body + [(0.0600, 0.0730)], "lamp_blue", 24, angle=0.5)
        turn(a, [(0.0600, 0.0710), (0.0700, 0.0718), (0.0728, 0.0745), (0.0728, 0.0825), (0.0708, 0.0848), (0.0692, 0.0850), (0.0692, 0.0905), (0.0672, 0.0930), (0.0650, 0.0934), (0.0642, 0.0985), (0.0612, 0.0988), (0.0600, 0.0960), (0.0600, 0.0915)],
             "tk_brass", 30, angle=0.55)
        for k in range(8):
            g = PI / 8 + 2 * PI * k / 8
            dot(a, (0.0725 * math.cos(g), 0.0725 * math.sin(g), 0.0785), (math.cos(g), math.sin(g), 0), 0.0036, "lamp_blue", 0.5, 6)
        mirror(a, 0.0605, 0.0920, 28)
        with a.glowing(), a.fine(0.5):
            turn(a, [(0.0592, 0.0925), (0.0565, 0.0965), (0.0530, 0.0950), (0.0530, 0.0920)], "tk_glass", 26, angle=1.3)
        lens_petals(a, 0.0290, 0.0512, 0.0950, 14, high=0.0042)
        turn(a, [(0.0282, 0.0930), (0.0282, 0.0985), (0.0254, 0.1000), (0.0252, 0.0960)], "tk_brass", 22, angle=0.9)
        lens_steps(a, [0.0245, 0.0150], 0.0985, 0.0020, 20, gap=0.0018)
        with a.moved(on((0, 0.0500, 0.0480), (0, 1, 0))):                                          # a little vent on top
            turn(a, [(0.0125, -0.006), (0.0125, 0.0090), (0.0155, 0.0105), (0.0155, 0.0135), (0.0110, 0.0180), (0, 0.0205)], "tk_brass", 14, angle=0.6)
            for k in range(6):
                g = 2 * PI * k / 6
                a.box((0.0030, 0.0052, 0.0060), (0.0118 * math.cos(g), 0.0118 * math.sin(g), 0.0055), "tk_rubber", rot=(0, 0, g), bevel=0.0)
        for e in (-1, 1):
            side_lamp(a, e)
    battery5(a, T)


def fitting(a, s, T):
    """A shaped brass plate on the side of the strap, blued inside, with a stud"""
    half = [(-0.046, 0), (-0.040, 0.0085), (-0.029, 0.0110), (-0.024, 0.0230), (-0.014, 0.0300), (0, 0.0325), (0.014, 0.0300), (0.024, 0.0230), (0.029, 0.0110), (0.040, 0.0085), (0.046, 0)]
    pts = moved(mirrored(half), s)
    bent(a, pts, 0.004, T + 0.0125, "tk_brass", bevel=0.0018)
    bent(a, inset(pts, 0.0062), T + 0.0115, T + 0.0142, "lamp_blue", bevel=0.0010, back=False)
    with a.moved(on(S.at(s, 0, T + 0.0135), S.n(s))):
        turn(a, [(0.0150, 0), (0.0150, 0.0026), (0.0128, 0.0042), (0.0096, 0.0036), (0.0076, 0.0076), (0, 0.0092)], "tk_brass", 11, angle=0.6)
    for x in (-0.0360, 0.0360):
        dot(a, S.at(s + x, 0, T + 0.0123), S.n(s + x), 0.0034, "lamp_blue")


def side_lamp(a, e):
    """In the big lamp's frame: foot on the plate, two links with a joint between them, the small lamp turned a little outwards"""
    foot, knee, hip = Vector((e * 0.0700, -0.0040, 0.0060)), Vector((e * 0.0860, -0.0080, 0.0290)), Vector((e * 0.1130, -0.0080, 0.0310))
    turn_at(a, foot, (e * 0.35, 0, 1), [(0.0105, -0.004), (0.0105, 0.0060), (0.0070, 0.0088), (0, 0.0088)], "tk_brass", 10)
    for p, q in ((foot + Vector((0, 0, 0.004)), knee), (knee, hip)):
        for y in (-0.0050, 0.0050):
            v = Vector((0, y, 0))
            ribbon(a, [(p + v, (q - p).cross(Vector((0, 1, 0))).normalized() * 0.0050), (q + v, (q - p).cross(Vector((0, 1, 0))).normalized() * 0.0050)], 0.0030, "lamp_blue")
    for p in (knee, hip):
        turn_at(a, p + Vector((0, -0.0090, 0)), (0, 1, 0), [(0, 0), (0.0062, 0.0008), (0.0062, 0.0172), (0, 0.0180)], "tk_brass", 10)
    with a.moved(Matrix.Translation(hip) @ Matrix.Rotation(e * 0.20, 4, "Y")):
        turn(a, [(0.0060, 0.0000), (0.0120, 0.0040), (0.0125, 0.0085), (0.0215, 0.0115), (0.0258, 0.0190), (0.0270, 0.0300)], "lamp_blue", 16, angle=0.6)
        turn(a, [(0.0265, 0.0280), (0.0318, 0.0292), (0.0322, 0.0368), (0.0296, 0.0396), (0.0288, 0.0432), (0.0256, 0.0434), (0.0252, 0.0390)], "tk_brass", 20, angle=0.55)
        mirror(a, 0.0252, 0.0395, 18)
        lens_steps(a, [0.0242, 0.0150], 0.0405, 0.0022, 16, gap=0.0020, bulge=0.0022)
    p = hip + Vector((e * 0.004, 0.0, 0.0085))
    twisted(a, [p + Vector((e * 0.012, 0.004, 0.0060)), p + Vector((e * 0.020, 0.007, -0.0020)), p + Vector((e * 0.018, 0.010, -0.0180)), S.frame(0, ZC).inverted() @ S.at(e * 0.114, 0.004, 0.0240), S.frame(0, ZC).inverted() @ S.at(e * 0.124, 0.0, 0.0165)],
            0.0040, "tk_copper", 1.0)


def battery5(a, T):
    """Two cells with brass caps in a blued cradle, belted"""
    cradle = moved(mirrored([(-0.080, 0), (-0.077, 0.0200), (-0.066, 0.0300), (-0.040, 0.0330), (0, 0.0390), (0.040, 0.0330), (0.066, 0.0300), (0.077, 0.0200), (0.080, 0)]), BACK, 0.002)
    framed(a, cradle, T + 0.0100, 0.0054, 0.0026, "lamp_blue", "tk_brass", step=0.022)
    F = S.frame(BACK)
    R, X, OUT = 0.0225, 0.0295, 0.0325
    for e in (-1, 1):
        with a.moved(F @ Matrix.Translation((e * X, 0, OUT)) @ Matrix.Rotation(-PI / 2, 4, "X")):
            turn(a, [(R, -0.0380), (R, 0.0520)], "lamp_blue", 18)
            for z, k in ((-0.0360, -1), (0.0500, 1)):                                              # the caps
                cap = [(R, z - k * 0.0030), (R + 0.0024, z - k * 0.0020), (R + 0.0024, z + k * 0.0065), (R - 0.0010, z + k * 0.0086), (R - 0.0050, z + k * 0.0090), (R - 0.0085, z + k * 0.0145), (0, z + k * 0.0155)]
                turn(a, cap if k > 0 else [(0, z - 0.0100), (R - 0.0060, z - 0.0095)] + cap[2::-1], "tk_brass", 18, angle=0.55)
            turn(a, [(0.0060, 0.0640), (0.0060, 0.0700), (0.0040, 0.0720), (0, 0.0720)], "lamp_blue", 10)
    with a.moved(F):                                                                               # the red belt round both and its buckle
        r = R + 0.0022
        arc = [(X + r * math.sin(g), OUT + r * math.cos(g)) for g in (PI * 0.62 - i * PI * 0.62 / 6 for i in range(7))]
        arc += [(X * 0.55, OUT + r * 0.90)]
        run = [(x, z) for x, z in arc] + [(-x, z) for x, z in reversed(arc)]
        ribbon(a, [((x, 0.0070, z), (0, -0.0125, 0)) for x, z in run], 0.0040, "lamp_red", angle=0.9)
        for u in (-0.0022, 0.0162):
            pts = [Vector((x, u, z)) for x, z in run[2:-2]]
            long = sum((q - p).length for p, q in zip(pts, pts[1:]))

            def at(t):
                for i, (p, q) in enumerate(zip(pts, pts[1:])):
                    k = (q - p).length
                    if t <= k or i == len(pts) - 2:
                        v = (q - p).normalized()
                        return p + v * t + Vector((-v.z, 0, v.x)) * -0.0021 * (1 if v.x > 0 else -1) * -1, Vector((-v.z, 0, v.x)) * (1 if v.x > 0 else -1)
                    t -= k
            stitches(a, at, long - 1e-5, size=0.0080, gap=0.0055, r=0.0012)
        z = OUT + r * 0.90
        a.plate(rrect(0.0300, 0.0380, -0.0060, 2, y=0.0070), z - 0.004, z + 0.0050, "tk_brass", bevel=0.0018, axis="Z")
        a.plate(rrect(0.0170, 0.0240, 0.0040, 2, y=0.0070), z + 0.0045, z + 0.0068, "lamp_blue", bevel=0.0010, axis="Z")
        dot(a, (0, 0.0070, z + 0.0066), (0, 0, 1), 0.0048, "tk_brass", 0.6)
    for e in (-1, 1):
        s = e * (BACK - 0.0640)
        d = S.at(e * (BACK - 0.080), 0, 0.0180) - S.at(s, 0, 0.0250)
        turn_at(a, S.at(e * (BACK - 0.0455), 0, 0.0320), d, [(0, 0), (0.0098, 0), (0.0098, 0.0240), (0.0082, 0.0260), (0.0082, 0.0345), (0.0055, 0.0360)], "tk_brass", 10)


LEVELS = (level1, level2, level3, level4, level5)


def baked(name, at=(0, 0, 0), rot=(0, 0, 0)):
    """The kit's, with a lens that doesn't burn out, so that the pictures show its cut"""
    obs = tk.baked(name, at, rot)
    for m in bpy.data.materials:
        if m.name.startswith("M_ToolLens"):
            next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Emission Strength"].default_value = 0.62
    return obs


# -- what was made, looked at ------------------------------------------------------------------------------------------------
def check(n):
    """Measures of the exported model against the head, and how much of it is turned over (seen from outside through its back)"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = baked("SM_Tool_Lamp_L%d" % n)[0]
    m, me = ob.matrix_world, ob.data
    P = [m @ v.co for v in me.vertices]
    lo, hi = ([f(p[i] for p in P) for i in range(3)] for f in (min, max))
    deep, out, back = 1.0, 0.0, 0.0
    for p in P:
        g = min(S.g[::4], key=lambda g: (S._p(g) - Vector((p.x, p.y, 0))).length_squared)
        q = S._p(g)
        k = (Vector((p.x, p.y, 0)) - q).dot(Vector((q.x, q.y, 0)).normalized())
        deep = min(deep, k)
        if abs(g - PI) < 0.5:
            back = max(back, k)
        elif 0.95 < g < 2 * PI - 0.95:
            out = max(out, k)
    lens = [m @ me.vertices[i].co for p in me.polygons if p.material_index == 1 for i in p.vertices]
    main = [p for p in lens if abs(p.y) < 0.065]
    print("[LAMP] L%d %d tris, x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f | inside of the strap %.4f (never < -0.001), sides out %.3f, back out %.3f" % (
        (n, sum(len(p.vertices) - 2 for p in me.polygons)) + tuple(v for i in range(3) for v in (lo[i], hi[i])) + (deep, out, back)))
    thin = [1.0]                                                                                   # the outside of the strap, felt from outside at 3 heights
    tree = BVHTree.FromPolygons(P, [p.vertices[:] for p in me.polygons])
    for i in range(240):
        s = S.long * i / 240
        for up in (-0.018, 0.0, 0.018):
            at, *_ = tree.ray_cast(S.at(s, up, 0.2), -S.n(s))
            k = (at - S.at(s, up)).dot(S.n(s)) if at else -1.0
            thin[0] = min(thin[0], k)
    print("[LAMP]    outside of the strap never less than %.4f from its inside" % thin[0])
    print("[LAMP]    main lens: x %.3f..%.3f, middle z %.3f, radius %.3f, slots %d" % (
        min(p.x for p in main), max(p.x for p in main), (min(p.z for p in main) + max(p.z for p in main)) / 2, max(p.y for p in main), len(me.materials)))


def flipped(n, eye, to, name):
    """A picture in which every face seen from its back is magenta"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obs = baked("SM_Tool_Lamp_L%d" % n)
    for o in obs:
        for m in o.data.materials:
            nt = m.node_tree
            out, bs = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
            g, e, x = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixShader")
            e.inputs[0].default_value = (1, 0, 1, 1)
            nt.links.new(g.outputs["Backfacing"], x.inputs[0])
            nt.links.new(bs.outputs[0], x.inputs[1])
            nt.links.new(e.outputs[0], x.inputs[2])
            nt.links.new(x.outputs[0], out.inputs[0])
    studio(name, eye, to, (900, 700), 50, samples=8)


def look(levels, lines):
    turned = (0, 0, -PI / 2)                                                                       # in the pictures they look towards -Y, like the key light
    if lines:
        for name, z in (("lineup_lamp", -PI / 2 + 0.42), ("lineup_lamp_back", PI / 2 + 0.55)):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            for n in range(1, 6):
                baked("SM_Tool_Lamp_L%d" % n, (0.47 * (n - 3), 0, 0), (0, 0, z))
            studio(name, (0, -3.1, 0.95), (0, 0, 0.0), (2000, 520), 46)
        bpy.ops.wm.read_factory_settings(use_empty=True)                                           # on eggs of the size of a head
        skin = bpy.data.materials.new("skin")
        skin.use_nodes = True
        next(x for x in skin.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.42, 0.20, 0.11, 1)
        for n in range(1, 6):
            xf = Matrix.Translation((0.47 * (n - 3), 0, 0)) @ Matrix.Rotation(-PI / 2 + 0.30, 4, "Z")
            baked("SM_Tool_Lamp_L%d" % n, (0.47 * (n - 3), 0, 0), (0, 0, -PI / 2 + 0.30))
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1)
            o = bpy.context.object
            for v in o.data.vertices:
                g = math.atan2(v.co.y, v.co.x)
                h = math.hypot(v.co.x, v.co.y)
                q = S._p(g if g >= 0 else g + 2 * PI)
                v.co = Vector((q.x * h, q.y * h, -0.045 + 0.215 * v.co.z))
            o.data.materials.append(skin)
            o.matrix_world = xf
            bpy.ops.object.shade_smooth()
        studio("lineup_lamp_worn", (0.02, -3.1, 0.35), (0.02, 0, -0.03), (2000, 584), 45)
    for n in levels:
        for name, eye, to, lens in (("near_lamp_%d", (0.30, -0.78, 0.26), (0.0, -0.06, 0.0), 50), ("near_lamp_%d_front", (-0.13, -0.60, 0.07), (-0.01, -0.2, 0.012), 60), ("near_lamp_%d_back", (-0.30, 0.72, 0.24), (0.0, 0.08, 0.0), 50)):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            baked("SM_Tool_Lamp_L%d" % n, rot=turned)
            studio(name % n, eye, to, (1200, 860), lens)


def main():
    w = words()
    levels = [int(x) for x in w if x.isdigit()] or [1, 2, 3, 4, 5]
    for n in levels:
        if "bake" in w or "draft" in w:
            a = Tool("Lamp", n)
            LEVELS[n - 1](a)
            a.done(bake="bake" in w)
            if "draft" in w:
                studio("draft_lamp_%d" % n, (0.78, 0.30, 0.26), (0.06, 0, 0), (1200, 860), 50, samples=24)
    if "check" in w:
        for n in levels:
            check(n)
            flipped(n, (0.75, 0.35, 0.35), (0.04, 0, 0), "check_lamp_%d" % n)
            flipped(n, (-0.70, -0.40, 0.30), (-0.04, 0, 0), "check_lamp_%d_back" % n)
    if "look" in w or "lines" in w:                                                                # lines: only the pictures of all five side by side
        look(levels if "look" in w else [], lines="lines" in w or len(levels) == 5)
    if "icon" in w:                                                                                # level 2: brass and leather read best when small
        head_icon("Flashlight", 2)


def head_icon(name, n, cam=(1.0, 0.50, 0.55), roll=0.30, near=0.42):
    """The kit's icon camera has no perspective, the lamp would be a small spot on a big ring: so the model is drawn as from `near` metres before the lamp"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obs, d, c = baked("SM_Tool_Lamp_L%d" % n), Vector(cam).normalized(), Vector((RX_FRONT + 0.07, 0, ZC))
    for o in obs:
        back = o.matrix_world.inverted()
        for v in o.data.vertices:
            p = o.matrix_world @ v.co - c
            t = p.dot(d)
            v.co = back @ (c + d * t + (p - d * t) * near / (near - t))
    icon(name, obs, cam, roll, None)


if __name__ == "__main__":
    main()
