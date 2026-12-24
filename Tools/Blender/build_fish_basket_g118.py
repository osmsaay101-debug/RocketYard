"""
G-118: the fish basket - oblong, of round withies with an open belt that shows the fish, two bands dyed teal, a plaited rim and rope handles -
and the stand it is taken from at the fishing pier. Then fish are dropped into the basket one after the other (rigid bodies); where each came
to rest is where the game shows it.

  blender --background --factory-startup --python Tools/Blender/build_fish_basket_g118.py -- [basket] [rack] [bake] [drop] [look]
      -> SourceArt/Art/Props/Goods (fbx, textures), pictures in Saved/GoodsPreview;
      drop: Source/RocketYard/WorkStations/FishBasketFish.h; look: pictures of the filled basket and of the stand with its piles
"""
import math
import os
import random
import re
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DORM_PREVIEW", "1")
import build_corn_basket_g78 as corn                                                               # noqa: E402
import dorm_detail_kit as kit                                                                      # noqa: E402
from dorm_detail_kit import style                                                                  # noqa: E402

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Goods")
FISHES = os.path.join(kit.ROOT, "SourceArt", "Art", "Fishing")
HEADER = os.path.join(kit.ROOT, "Source", "RocketYard", "WorkStations", "FishBasketFish.h")
kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "GoodsPreview")
# wet: dark and rather smooth, darkest where the water stands
style("fb_withy", kind="wood", a="#A38C63", b="#6A573C", under="#C6AF84", wear=0.35, rough=0.40, bump=0.55, grime=0.45)
style("fb_stake", kind="wood", a="#8A7049", b="#57452E", under="#B0966B", wear=0.35, rough=0.42, bump=0.5, grime=0.6)
style("fb_teal", kind="wood", a="#43A8A2", b="#2C7F7F", under="#B09B75", wear=0.45, rough=0.38, bump=0.5, grime=0.3)
style("fb_rim", kind="wood", a="#5A4128", b="#36271A", under="#8C7049", wear=0.55, rough=0.40, bump=0.5, grime=0.35)
style("fb_rope", kind="plain", a="#D3C49C", b="#A08B5E", under="#E6DAB8", wear=0.3, rough=0.72, bump=0.6, grime=0.5)
style("fb_post", kind="wood", a="#83725B", b="#54473A", under="#B5A284", wear=0.55, rough=0.66, bump=0.9, grime=0.55)
style("fb_board", kind="wood", a="#927C5E", b="#5C4A36", under="#C0A985", wear=0.55, rough=0.52, bump=0.9, grime=0.6)
style("fb_net", kind="plain", a="#3E7F79", b="#2A5C5A", under="#6FA79F", wear=0.3, rough=0.8, bump=0.3)
style("fb_float", kind="plain", a="#B9472C", b="#8E3220", under="#E0C9A2", wear=0.55, rough=0.45, bump=0.25, grime=0.35)
style("fb_cream", kind="plain", a="#D9CDAF", b="#B4A581", under="#8E7A58", wear=0.5, rough=0.5, bump=0.25, grime=0.4)

IN0, IN1, FLOOR, RIM = (0.170, 0.262), (0.202, 0.298), 0.026, 0.290                                # half of the inside at floor and rim (x, y), their heights
CORNER, STAKES = 0.055, 26
FINS, SEED = 0.030, 118
FISH, LONG = 14, 0.42                                                                              # so many are seen in it; how long a fish is in there

FISH_H = '''// G-118: where the fish lie in the fish basket, from the first one that goes in to the last (cm, from the middle of the basket's underside).
// Written by Tools/Blender/build_fish_basket_g118.py (drop): each fish really fell onto the ones before it. At = the middle of the fish.
#pragma once

#include "CoreMinimal.h"

namespace FishBasket
{
	/** So long is a fish in there (cm), whatever the size of its model */
	constexpr float FishLong = %.1ff;
	struct FFish { FVector3f At; FQuat4f Rot; };
	inline const FFish Fish[] = {
%s
	};
}
'''


# -- shapes ------------------------------------------------------------------------------------------------------------
def band(a, sections, mat, closed):
    """Skin over sections of any number of points, grain along it"""
    t = bmesh.new()
    rows = [[t.verts.new(p) for p in s] for s in sections]
    n, m = len(rows), len(rows[0])
    for i in range(n if closed else n - 1):
        p, q = rows[i], rows[(i + 1) % n]
        for k in range(m):
            t.faces.new((p[k], p[(k + 1) % m], q[(k + 1) % m], q[k]))
    if not closed:
        t.faces.new(rows[0])
        t.faces.new(list(reversed(rows[-1])))
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    at, run = {}, 0.0
    for i, r in enumerate(rows):
        run += (r[0].co - rows[i - 1][0].co).length if i else 0.0
        for k, v in enumerate(r):
            at[v] = (run, 0.02 * k, 0.0)
    a.add(t, mat, pc=lambda v: at[v], smooth=True)


def along(t, ax, ay, r):
    """Point and way out at t (0..1) of a rectangle with round corners; the same t is above itself at every size"""
    lx, ly, arc = 2 * (0.186 - CORNER), 2 * (0.280 - CORNER), PI / 2 * CORNER
    d = (t % 1.0) * 2 * (lx + ly + 2 * arc)
    ex, ey = ax - r, ay - r
    for k, (length, kind) in enumerate(((ly, 0), (arc, 1), (lx, 0), (arc, 1), (ly, 0), (arc, 1), (lx, 0), (arc, 1))):
        if d <= length or k == 7:
            u, side = d / length, k // 2
            g = side * PI / 2
            if kind == 0:
                p = {0: (ax, -ey + 2 * ey * u), 1: (ex - 2 * ex * u, ay), 2: (-ax, ey - 2 * ey * u), 3: (-ex + 2 * ex * u, -ay)}[side]
                return Vector((p[0], p[1], 0)), Vector((math.cos(g), math.sin(g), 0))
            g += PI / 2 * u
            c = ((ex, ey), (-ex, ey), (-ex, -ey), (ex, -ey))[side]
            way = Vector((math.cos(g), math.sin(g), 0))
            return Vector((c[0], c[1], 0)) + way * r, way
        d -= length


def wall(t, z, off):
    """On the wall at this height, so far outside the inner face"""
    f = (z - FLOOR) / (RIM - FLOOR)
    p, way = along(t, IN0[0] + (IN1[0] - IN0[0]) * f + off, IN0[1] + (IN1[1] - IN0[1]) * f + off, CORNER + off)
    return p + Vector((0, 0, z)), way


def twist(a, centre, thick, turns, mat, closed=False, strands=3):
    """Strands laid round each other along a line of (point, across, up)"""
    n = len(centre)
    for j in range(strands):
        sec = []
        for i, (p, u, v) in enumerate(centre):
            g = 2 * PI * (j / strands + turns * i / (n if closed else n - 1))
            c = p + (u * math.cos(g) + v * math.sin(g)) * thick * 0.52
            sec.append([c + (u * math.cos(h) + v * math.sin(h)) * thick * 0.60 for h in (PI / 4 + PI / 2 * k for k in range(4))])
        band(a, sec, mat, closed)


def frame(pts):
    """(point, across, up) along a free line"""
    out = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
        out.append((p, u, d.cross(u).normalized()))
    return out


# -- the basket --------------------------------------------------------------------------------------------------------
def basket(a):
    n, up = STAKES * 2, Vector((0, 0, 1))
    pitch, gap = 0.0208, (0.1345, 0.1795)
    low = [0.0300 + pitch * i for i in range(5)]
    high = [gap[1] + pitch * i for i in range(5)]
    profile = ((0.02, -0.0012), (0.24, 0.0040), (0.50, 0.0014), (0.76, 0.0040), (0.98, -0.0012))      # two withies side by side
    for b, z0 in enumerate(low + high):                                                            # the weave: over one stake, under the next
        s, wob = 1 if b % 2 else -1, a.rng.uniform(0, 6.28)
        sec = []
        for i in range(n):
            o = 0.0075 + s * 0.0046 * math.cos(PI * i / 2)
            dz = 0.0012 * math.sin(5 * PI * i / n + wob)
            row = []
            for f, t in profile:
                p, way = wall(i / n, z0 + f * 0.0200, o + t)
                row.append(p + up * dz)
            sec.append(row)
        band(a, sec, "fb_teal" if b in (4, 5) else "fb_withy", True)
    for i in range(STAKES):                                                                        # upright stakes; in the belt they cross
        t = (i + 0.0) / STAKES
        rows = []
        for z in (0.010, 0.07, gap[0] + 0.004):
            p, way = wall(t, z, 0.0075)
            side = up.cross(way)
            rows.append([p + side * (0.0058 * x) + way * (0.0036 * y) for x, y in ((-1, 0), (0, 1), (1, 0), (0, -1))])
        band(a, rows, "fb_stake", False)
        rows = []
        for z in (gap[1] - 0.004, 0.23, RIM):
            p, way = wall(t, z, 0.0075)
            side = up.cross(way)
            rows.append([p + side * (0.0058 * x) + way * (0.0036 * y) for x, y in ((-1, 0), (0, 1), (1, 0), (0, -1))])
        band(a, rows, "fb_stake", False)
        for s in (-1, 1):
            rows = []
            for k in range(4):
                f = k / 3
                p, way = wall(t + s * f / STAKES, gap[0] - 0.006 + (gap[1] - gap[0] + 0.012) * f, 0.0075 + s * 0.0024)
                side = up.cross(way)
                rows.append([p + side * (0.0042 * x) + way * (0.0032 * y) for x, y in ((-1, 0), (0, 1), (1, 0), (0, -1))])
            band(a, rows, "fb_stake", False)
    for z, thick, off, turns, m, strands in ((0.0225, 0.0085, 0.0085, 14, 56, 2), (RIM + 0.001, 0.0105, 0.0085, 19, 68, 3)):
        twist(a, [(*wall(i / m, z, off), up) for i in range(m)], thick, turns, "fb_rim", True, strands)
    for k in range(7):                                                                             # the floor: slats with gaps on two runners
        x = -0.147 + 0.049 * k
        a.box((0.039, 2 * IN0[1] - 0.004 - (0.05 if k in (0, 6) else 0.0), 0.010), (x, a.rng.uniform(-0.003, 0.003), 0.0205), "fb_withy", rot=(0, 0, a.rng.uniform(-0.01, 0.01)), bevel=0.0)
    for y in (-0.165, 0.165):
        a.box((0.345, 0.034, 0.0155), (0, y, 0.00775), "fb_rim", bevel=0.003)
    for s in (-1, 1):                                                                              # rope handles, knotted where they come through the wall
        zk = 0.232
        y0 = IN0[1] + (IN1[1] - IN0[1]) * (zk - FLOOR) / (RIM - FLOOR)
        pts = []
        for k in range(27):
            u = k / 26
            w = math.sin(PI * u)
            pts.append(Vector((-0.082 * math.cos(PI * u) * (1 + 0.10 * w), s * (y0 + 0.008 + 0.052 * w ** 0.8), zk + 0.092 * w ** 0.75)))
        twist(a, frame(pts), 0.0088, 7.5, "fb_rope")
        for x in (-0.082, 0.082):
            for r, dy, dz in ((0.0165, 0.020, 0.0), (0.0140, 0.030, 0.008)):
                ring = [(Vector((x + r * math.cos(2 * PI * i / 10), s * (y0 + dy), zk + dz + r * math.sin(2 * PI * i / 10))), Vector((math.cos(2 * PI * i / 10), 0, math.sin(2 * PI * i / 10))), Vector((0, 1, 0))) for i in range(10)]
                band(a, [[p + u * (0.0075 * math.cos(h)) + v * (0.0075 * math.sin(h)) for h in (2 * PI * k / 5 for k in range(5))] for p, u, v in ring], "fb_rope", True)
            a.sphere(0.013, (x, s * (y0 - 0.008), zk), "fb_rope", u=10, v=7)
        ring = [(pts[13] + Vector((dx, 0, 0)), None, None) for dx in (-0.026, -0.013, 0.0, 0.013, 0.026)]          # the grip is wound with teal cord
        for p, *_ in ring:
            band(a, [[p + Vector((0, math.cos(g), math.sin(g))) * r + Vector((x, 0, 0)) for r, x in ((0.0150, -0.0062), (0.0172, 0.0), (0.0150, 0.0062))] for g in (2 * PI * i / 8 for i in range(8))], "fb_net", True)


# -- the stand ---------------------------------------------------------------------------------------------------------
L, D, TOP = 1.72, 0.62, 0.38


def post(a, p, q, r, mat="fb_post"):
    """A bough: not quite round, not quite straight"""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    u = d.cross(Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))).normalized()
    v = d.cross(u)
    n, wob = 6, [a.rng.uniform(0, 6.28) for _ in range(3)]
    sec = []
    for i in range(n):
        f = i / (n - 1)
        c = p.lerp(q, f) + (u * math.sin(3.1 * f + wob[0]) + v * math.sin(2.3 * f + wob[1])) * r * 0.16
        rr = r * (1.0 - 0.10 * f + 0.05 * math.sin(7 * f + wob[2])) * (0.90 if i in (0, n - 1) else 1.0)
        sec.append([c + (u * math.cos(g) + v * math.sin(g)) * rr * (1 + 0.05 * math.sin(2 * g + wob[0])) for g in (2 * PI * k / 10 for k in range(10))])
    band(a, sec, mat, False)


def lash(a, at, axis, r, rounds=4, thick=0.0062, mat="fb_rope"):
    """Rope wound round a bough"""
    at, axis = Vector(at), Vector(axis).normalized()
    u = axis.cross(Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))).normalized()
    v = axis.cross(u)
    pts = [at + axis * (thick * 1.9 * (i / 10 - rounds / 2)) + (u * math.cos(2 * PI * i / 10) + v * math.sin(2 * PI * i / 10)) * (r + thick * 0.7) for i in range(10 * rounds + 1)]
    band(a, [[p + (w * math.cos(h) + axis * math.sin(h)) * thick for h in (2 * PI * k / 5 for k in range(5))] for p, w in ((p, (p - at - axis * (p - at).dot(axis)).normalized()) for p in pts)], mat, False)


def rack(a):
    """Bench along x, open towards -y; behind it a rail with net, floats and a coil of rope"""
    for i in range(5):
        a.box((L + a.rng.uniform(-0.03, 0.03), 0.106, 0.030), (a.rng.uniform(-0.01, 0.01), -D / 2 + 0.058 + 0.126 * i, TOP - 0.015), "fb_board",
              rot=(0, a.rng.uniform(-0.003, 0.003), a.rng.uniform(-0.007, 0.007)), bevel=0.005, warp=0.003, cuts=3)
        for x in (-0.66, 0.66):
            for o in (-0.028, 0.028):
                a.bolt((x + o * 0.5, -D / 2 + 0.058 + 0.126 * i + o, TOP + 0.0005), "steel_rusty", (0, 0, 1), 0.006)
    X, Y = 0.66, D / 2 - 0.075
    for x in (-X, X):
        a.box((0.072, D - 0.03, 0.058), (x, 0, TOP - 0.060), "fb_post", bevel=0.006, warp=0.002, cuts=1)
        post(a, (x * 1.05, -Y - 0.02, 0.0), (x, -Y, TOP - 0.032), 0.040)
        post(a, (x * 1.05, Y + 0.03, 0.0), (x * 0.985, Y + 0.045, 1.13), 0.040)
        post(a, (x * 1.03, -Y - 0.07, 0.115), (x * 1.03, Y + 0.10, 0.130), 0.023)
        for y in (-Y - 0.013, Y + 0.032):
            lash(a, (x * 1.035, y, 0.123), (0, 0, 1), 0.040, 4)
        lash(a, (x * 1.01, Y + 0.040, TOP - 0.060), (0, 0, 1), 0.040, 5)
    post(a, (-X * 1.02, Y + 0.075, 0.13), (X * 1.0, Y + 0.075, 0.33), 0.020)                          # braces behind, crossed
    post(a, (X * 1.02, Y + 0.105, 0.13), (-X * 1.0, Y + 0.105, 0.33), 0.020)
    zr, yr = 1.055, Y + 0.045
    post(a, (-L / 2 - 0.02, yr - 0.045, zr), (L / 2 + 0.03, yr - 0.045, zr + 0.012), 0.027)
    for x in (-X, X):
        lash(a, (x * 0.985, yr - 0.045, zr + 0.004), (1, 0, 0), 0.027, 5)
        lash(a, (x * 0.985, yr, zr - 0.050), (0, 0, 1), 0.039, 3)
    # a net over the rail: diamonds, longer in the middle
    x0, x1, m, yn = -0.16, 0.56, 12, yr - 0.080
    step = (x1 - x0) / m

    def node(i, k):
        f = (i + (k % 2) * 0.5) / m
        pinch = 1.0 - 0.13 * (k / 9) ** 1.3
        return Vector(((x0 + x1) / 2 + (x1 - x0) * (f - 0.5) * pinch, yn - 0.016 * math.sin(3 * PI * f + 0.4 * k) - 0.006 * k / 9, zr - 0.012 - 0.052 * k - 0.055 * (k / 9) * math.sin(PI * min(1, max(0, f)))))

    def cord(p, q, r, mat):
        d = (q - p).normalized()
        u = d.cross(Vector((0, 1, 0))).normalized()
        v = d.cross(u)
        band(a, [[c + (u * math.cos(g) + v * math.sin(g)) * r for g in (2 * PI * j / 3 for j in range(3))] for c in (p, q)], mat, False)

    for k in range(9):
        for i in range(m):
            for q in ((node(i, k + 1), node(i + 1, k + 1) if i + 1 < m else None) if k % 2 else (node(i, k + 1), node(i - 1, k + 1) if i else None)):
                if q:
                    cord(node(i, k), q, 0.0026, "fb_net")
    lead = [node(i, 9) for i in range(m)]
    for p, q in zip(lead, lead[1:]):
        cord(p, q, 0.0048, "fb_rope")
    for i in range(0, m, 2):
        lash(a, node(i, 0) + Vector((0, 0.035, 0.014)), (1, 0, 0), 0.027, 1, 0.0034, "fb_net")
    # three floats on a cord, a coil of rope
    for x, z, r, mat in ((-0.305, 0.905, 0.046, "fb_float"), (-0.375, 0.815, 0.050, "fb_cream"), (-0.300, 0.745, 0.046, "fb_float")):
        a.lathe([(0.0, -r * 1.25), (r * 0.42, -r * 1.22), (r * 0.80, -r * 0.92), (r, -r * 0.25), (r, r * 0.25), (r * 0.80, r * 0.92), (r * 0.42, r * 1.22), (0.0, r * 1.25)], (x, yn, z), mat, rot=(0, 0.25 if x < -0.33 else -0.2, 0), segs=20)
        cord(Vector((x, yn, z + r * 1.15)), Vector((-0.335, yn + 0.02, zr - 0.02)), 0.0048, "fb_rope")
    lash(a, (-0.335, yr - 0.045, zr), (1, 0, 0), 0.027, 3, 0.0052)
    for j in range(6):
        o, w, h = a.rng.uniform(-0.008, 0.008), 0.092 + 0.007 * (j % 3), 0.165 + 0.012 * j
        pts = [Vector((0.735 + o + w * math.sin(g), yn + 0.004 - 0.007 * j * (0.4 + 0.6 * abs(math.sin(g / 2))) + 0.03 * math.cos(g / 2) ** 8, zr + 0.036 - h + h * math.cos(g))) for g in (2 * PI * i / 20 for i in range(20))]
        fr = [(p, *f[1:]) for p, f in zip(pts, frame(pts + pts[:1]))]
        band(a, [[p + (u * math.cos(q) + v * math.sin(q)) * 0.0092 for q in (2 * PI * k / 6 for k in range(6))] for p, u, v in fr], "fb_rope", True)


# -- fish, one after the other -------------------------------------------------------------------------------------------
def drop():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    hull = bmesh.new()                                                                             # what a fish collides with
    prof = ((-0.5, 0.05, 0.010), (-0.30, 0.055, 0.03), (-0.10, 0.125, 0.055), (0.12, 0.155, 0.070), (0.32, 0.115, 0.06), (0.5, 0.025, 0.018))
    rows = [[hull.verts.new((x * LONG, w * LONG * math.cos(PI * k / 4), h * LONG * math.sin(PI * k / 4))) for k in range(8)] for x, h, w in prof]
    for p, q in zip(rows, rows[1:]):
        for k in range(8):
            hull.faces.new((p[k], p[(k + 1) % 8], q[(k + 1) % 8], q[k]))
    hull.faces.new(rows[0]), hull.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(hull, faces=hull.faces)
    hm = bpy.data.meshes.new("hull")
    hull.to_mesh(hm)
    w = bmesh.new()                                                                                # the basket's inside, its wall 8 cm thick so that nothing slips through

    def ring(ax, ay, z):
        return [w.verts.new((x, y, z)) for x, y in ((-ax, -ay), (ax, -ay), (ax, ay), (-ax, ay))]
    # narrower than it is: the fins stand out of what collides
    rs = [ring(IN0[0] - FINS, IN0[1] - 0.012, FLOOR), ring(IN1[0] - FINS, IN1[1] - 0.012, RIM), ring(IN1[0] + 0.08, IN1[1] + 0.08, RIM), ring(IN0[0] + 0.08, IN0[1] + 0.08, -0.06)]
    w.faces.new(rs[0])
    for p, q in zip(rs, rs[1:]):
        for k in range(4):
            w.faces.new((p[k], q[k], q[(k + 1) % 4], p[(k + 1) % 4]))
    w.faces.new(rs[-1])
    bmesh.ops.recalc_face_normals(w, faces=w.faces)
    bmesh.ops.triangulate(w, faces=w.faces)
    wm = bpy.data.meshes.new("wall")
    w.to_mesh(wm)
    bpy.ops.rigidbody.world_add()
    sc.rigidbody_world.substeps_per_frame, sc.rigidbody_world.solver_iterations = 20, 30
    sc.render.fps = 60
    last = 140
    sc.rigidbody_world.point_cache.frame_start, sc.rigidbody_world.point_cache.frame_end = 1, last

    def body(name, mesh, kind, shape):
        o = bpy.data.objects.new(name, mesh)
        sc.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.rigidbody.object_add(type=kind)
        o.select_set(False)
        r = o.rigid_body
        r.collision_shape, r.friction, r.restitution = shape, 0.35, 0.0
        r.use_margin, r.collision_margin = True, 0.001
        r.linear_damping, r.angular_damping = 0.25, 0.45
        return o

    body("basket", wm, "PASSIVE", "MESH")
    rng, lie, tries = random.Random(SEED), [], 0
    while len(lie) < FISH and tries < 120:
        tries += 1
        sc.frame_set(1)
        o = body("fish%d" % tries, hm, "ACTIVE", "CONVEX_HULL")
        o.rigid_body.mass = 0.8
        top = max([m.translation.z for m in lie], default=0.06)
        turn = (0 if len(lie) % 2 else PI) + rng.uniform(-0.45, 0.45)                              # mostly along the basket (y), heads both ways
        o.matrix_world = (Matrix.Translation((rng.uniform(-0.09, 0.09), rng.uniform(-0.07, 0.07), max(0.16, top + 0.12))) @ Matrix.Rotation(PI / 2 + turn, 4, "Z")
                          @ Euler((rng.choice((0, PI)) + PI / 2 + rng.uniform(-0.5, 0.5), rng.uniform(-0.25, 0.25), 0)).to_matrix().to_4x4())
        bpy.context.view_layer.update()
        for f in range(1, last + 1):
            sc.frame_set(f)
        m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
        ends = [m @ Vector((x * LONG, 0, 0)) for x in (-0.5, 0.5)]
        good = min(e.z for e in ends) > 0.02 and max(e.z for e in ends) < 0.38 and max(abs(e.x) for e in ends) < 0.225 and max(abs(e.y) for e in ends) < 0.33
        sc.frame_set(1)
        if not good:
            bpy.data.objects.remove(o)
            continue
        o.matrix_world = m
        o.rigid_body.type = "PASSIVE"
        bpy.context.view_layer.update()
        lie.append(m)
    print("[G118] %d fish lie in it after %d tries, z %s" % (len(lie), tries, [round(m.translation.z, 3) for m in lie]))
    rows = []
    for m in lie:                                                                                  # Unreal: cm, y the other way round
        q, t = m.to_quaternion(), m.translation
        rows.append((100 * t.x, -100 * t.y, 100 * t.z, -q.x, q.y, -q.z, q.w))
    open(HEADER, "w", newline="\r\n").write(FISH_H % (100 * LONG, "\n".join("\t\t{ FVector3f(%.2ff, %.2ff, %.2ff), FQuat4f(%.5ff, %.5ff, %.5ff, %.5ff) }," % r for r in rows)))


# -- pictures ----------------------------------------------------------------------------------------------------------
def model(folder, name, tex=None):
    bpy.ops.import_scene.fbx(filepath=os.path.join(folder, name + ".fbx"))
    o = [o for o in bpy.context.selected_objects if o.type == "MESH"][0]
    bpy.context.view_layer.update()
    me = o.data.copy()
    me.transform(o.matrix_world)
    for x in list(bpy.context.selected_objects):
        bpy.data.objects.remove(x)
    if tex:
        me.materials.clear()
        me.materials.append(corn.baked(tex))
    return me


def look():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def put(me, m):
        o = bpy.data.objects.new("show", me)
        sc.collection.objects.link(o)
        o.matrix_world = m
        return o
    cage, stand = model(OUT, "SM_Goods_FishBasket", "Goods_FishBasket"), model(OUT, "SM_Fish_BasketRack", "Fish_BasketRack")
    fishes = [model(FISHES, n) for n in ("SM_Fish_Snapper", "SM_Fish_Mackerel")]
    put(cage, Matrix())
    at = re.findall(r"FVector3f\((.*?)\), FQuat4f\((.*?)\)", open(HEADER).read())
    for i, (p, q) in enumerate(at):
        p, q = ([float(x.rstrip("f")) for x in t.split(", ")] for t in (p, q))
        me = fishes[i % 3 == 1]
        lo, hi = (Vector([fn(v.co[k] for v in me.vertices) for k in range(3)]) for fn in (min, max))
        put(me, Matrix.Translation((p[0] / 100, -p[1] / 100, p[2] / 100)) @ Quaternion((q[3], -q[0], q[1], -q[2])).to_matrix().to_4x4() @ Matrix.Scale(LONG / max(hi - lo), 4) @ Matrix.Translation(-(lo + hi) / 2))
        if i + 1 in (4, len(at)):
            kit.shoot("FishFill_%02d" % (i + 1), ((-0.25, -0.34, 0), (0.25, 0.34, 0.36)), (1.0, -0.7, 0.85), (900, 680))
    for o in list(sc.objects):
        bpy.data.objects.remove(o)
    put(stand, Matrix())
    for i in range(8):
        put(cage, Matrix.Translation((0.41 * (1 if i % 2 else -1), -0.04, 0.382 + PILE * (i // 2))) @ Matrix.Rotation(PI / 2 + 0.028 * (i // 2 % 3 - 1), 4, "Z"))
    kit.shoot("FishStand", ((-0.9, -0.35, 0), (0.9, 0.35, 1.15)), (0.55, -1.3, 0.55), (1200, 900))


PILE = 0.120                                                                                       # AFishBasketRack::PileStep

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
    os.makedirs(kit.PREVIEW, exist_ok=True)
    for want, name, fn, tex, cam in (("basket", "SM_Goods_FishBasket", basket, 1024, (0.95, -0.9, 0.85)), ("rack", "SM_Fish_BasketRack", rack, 1024, (0.5, -1.3, 0.6))):
        if want in args:
            a = corn.Part(name, 118)
            fn(a)
            c = [v.co for v in a.bm.verts]
            print("[G118] %s: %d tris, %s..%s" % (name, sum(len(f.verts) - 2 for f in a.bm.faces), [round(min(v[i] for v in c), 3) for i in range(3)], [round(max(v[i] for v in c), 3) for i in range(3)]))
            if "bake" in args:
                a.finish(tex=tex, samples=24, preview=True, cam=cam)
    if "drop" in args:
        drop()
    if "look" in args:
        look()
