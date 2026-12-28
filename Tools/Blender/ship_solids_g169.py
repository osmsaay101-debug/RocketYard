"""
G-169: the collision that the walk-in ships of G-50 lacked: the skin of the hull, roofs, awnings, beams, funnels, signs and open doors.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/ship_solids_g169.py -- [Casino,Mafia,...]

Adds its boxes to the `boxes` of SourceArt/Art/Ships/G50/<Ship>.json, behind the ones the builder made; `built` keeps how many those were,
so it can run again. Ship.finish() of ship_kit_g50.py calls complete() too: a rebuilt model keeps its roofs.
Afterwards: check_ship_collision_g169.py measures what is still open, Tools/UE5/import_ships_g50.py boxes brings the boxes to the meshes.

A box is [[centre], [size], yaw, pitch], cm and degrees in the ship's frame as Unreal has it (x forward, y to the right, z up);
pitch > 0 lifts its +x end. The numbers of roofs() are the builders' own: metres, y to the left.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50")
HULL = {"Casino": "SM_Boat_Casino", "BlackMarket": "SM_Boat_BlackMarket", "Mafia": "SM_Boat_Rich", "Stoner": "SM_Boat_Weed", "Drunkard": "SM_Boat_Antique",
        "Club": "SM_Boat_StripClub_Hull", "GuardShip": "SM_Boat_GuardShip"}
DECK = {"Casino": 163, "BlackMarket": 135, "Mafia": 145, "Stoner": 80, "Drunkard": 85, "Club": 274, "GuardShip": 175}        # cm
DX, DZ = 20.0, 6.0                          # the skin is measured on this grid
LOOSE = 5.0                                 # a panel may leave the skin by this much
OPEN = {"Casino": (758, 902, -1)}           # x from, x to, side: here the map's gangplank lies on the gunwale


# ------------------------------------------------------------------------------------------------------------ the skin of the hull
LOADED = {}


def load(name, scale):
    """Corners, triangles and the number of the connected part of every triangle of one fbx; the frame of Unreal in cm."""
    if name in LOADED:
        return LOADED[name]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SRC, name + ".fbx"))
    me = next(o for o in bpy.data.objects if o.type == "MESH").data
    me.calc_loop_triangles()
    co, tri = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int)
    me.vertices.foreach_get("co", co)
    me.loop_triangles.foreach_get("vertices", tri)
    co, tri = co.reshape(-1, 3) * (100 * scale, -100 * scale, 100 * scale), tri.reshape(-1, 3)
    _, same = np.unique(np.round(co / 0.1).astype(np.int64), axis=0, return_inverse=True)
    t = same.reshape(-1)[tri]
    up = list(range(int(t.max()) + 1))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for a, b, c in t.tolist():
        a = root(a)
        up[root(b)] = a
        up[root(c)] = a
    LOADED[name] = co, tri, np.array([root(i) for i in t[:, 0].tolist()])
    return LOADED[name]


def skin(name, scale):
    """The hull without the things that hang on it, as a tree for rays, and its corners."""
    co, tri, r = load(name, scale)
    best = None
    L = np.ptp(co[:, 0])
    for q in np.unique(r):                                                      # the longest part with the biggest skin that reaches the keel
        m = r == q
        v = co[tri[m].reshape(-1)]
        if np.ptp(v[:, 0]) < 0.7 * L or v[:, 2].min() > co[:, 2].min() + 60:
            continue
        a, b, c = (co[tri[m][:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()
        if best is None or area > best[0]:
            best = area, m
    f = tri[best[1]]
    return BVHTree.FromPolygons([Vector(p) for p in co], [tuple(q) for q in f.tolist()]), co[np.unique(f)]


def thing(name, scale, spots, over=0.0):
    """The smallest upright box around the parts of a mesh that lie at these spots; over: so much higher than it looks."""
    co, tri, r = load(name, scale)
    V = []
    for p in spots:
        near = np.unique(r[(np.abs(co[tri].mean(1) - p) < 90).all(1)])
        best = None
        for q in near:
            v = co[np.unique(tri[r == q])]
            lo, hi = v.min(0) - 3, v.max(0) + 3
            if (lo <= p).all() and (hi >= p).all() and (best is None or np.prod(hi - lo) < best[0]):
                best = np.prod(hi - lo), v
        if best is None:
            raise RuntimeError("%s: nothing at %s" % (name, p))
        V.append(best[1])
    V = np.concatenate(V)
    best = None
    for a in range(0, 90, 2):
        u = np.array((math.cos(math.radians(a)), math.sin(math.radians(a))))
        A, B = V[:, :2] @ u, V[:, :2] @ (-u[1], u[0])
        area = np.ptp(A) * np.ptp(B)
        if best is None or area < best[0] - 1:
            m = u * (A.min() + A.max()) / 2 + np.array((-u[1], u[0])) * (B.min() + B.max()) / 2
            best = area, m, np.ptp(A), np.ptp(B), a
    _, m, a, b, yaw = best
    z0, z1 = V[:, 2].min(), V[:, 2].max() + over
    return box((m[0], m[1], (z0 + z1) / 2), (max(a, 5.0), max(b, 5.0), z1 - z0), yaw)


class Skin:
    def __init__(self, ship, scale):
        self.tree, v = skin(HULL[ship], scale)
        self.x = np.arange(v[:, 0].min() + 3, v[:, 0].max() - 2, DX)
        self.z = np.arange(v[:, 2].min() + 3, v[:, 2].max() + 1, DZ)
        self.lo, self.hi = v.min(0), v.max(0)
        self.mid = float(self.lo[1] + self.hi[1]) / 2                           # the market's hull lies beside the axis
        self.Y = {}                                                             # side -> distance from the middle line
        for s in (1, -1):
            Y = np.full((len(self.x), len(self.z)), np.nan)
            for i, x in enumerate(self.x):
                for k, z in enumerate(self.z):
                    hit = self.tree.ray_cast(Vector((x, s * 2000.0, z)), Vector((0, -s, 0)))[0]
                    if hit is not None and s * (hit.y - self.mid) > -5:
                        Y[i, k] = s * (hit.y - self.mid)
            self.Y[s] = Y

    def keel(self, x):
        hit = self.tree.ray_cast(Vector((x, self.mid, self.lo[2] - 100)), Vector((0, 0, 1)))[0]
        return None if hit is None else hit.z

    def fit(self, s, i0, i1, k0, k1):
        """Plane through the skin between two stations and two heights: (centre of the face, normal to the outside, worst distance)."""
        X, Z = np.meshgrid(self.x[i0:i1 + 1], self.z[k0:k1 + 1], indexing="ij")
        Y = self.Y[s][i0:i1 + 1, k0:k1 + 1]
        q = ~np.isnan(Y)
        if q.sum() < 4 or q.mean() < 0.55:
            return None
        A = np.stack([X[q], Z[q], np.ones(q.sum())], 1)                          # y = a x + b z + c
        f = np.linalg.lstsq(A, Y[q], rcond=None)[0]
        n = np.array((-f[0], s, -f[1]))                                         # the outside
        n /= np.linalg.norm(n)
        off = (Y[q] - A @ f) * abs(n[1])
        return f, n, off.min(), off.max()

    def sides(self, z0, z1, thick, above=None, way=None, loose=LOOSE):
        """Panels along both sides between two heights, each as long as the skin lets it be.
        above: height of the deck; only where the skin goes on above it (bulwark), up to its edge, and not across the way aboard."""
        out = []
        k0, k1 = int(np.argmin(abs(self.z - z0))), int(np.argmin(abs(self.z - z1)))
        for s in (1, -1):
            seen = ~np.isnan(self.Y[s])
            if above is not None and way and way[2] == s:
                seen[(self.x > way[0]) & (self.x < way[1])] = False
            if above is None:
                has, top = seen[:, k0:k1 + 1].mean(1) > 0.5, np.full(len(self.x), z1)
            else:
                top = np.array([self.z[q].max() if q.any() else -1e9 for q in seen]) + DZ / 2
                has = top > above + 10
            i = 0
            while i < len(self.x) - 1:
                best, bend, j = None, 0.0, i + 1
                while has[i] and j < len(self.x) and has[j] and np.ptp(top[i:j + 1]) < 14:
                    k = k1 if above is None else int(np.argmin(abs(self.z - top[i:j + 1].max())))
                    f = self.fit(s, i, j, k0, k)
                    if f is None or (best and f[3] - f[2] > max(2 * loose, bend + loose)):       # one step is taken however bent it is
                        break
                    best, bend, j = (f, j), bend or f[3] - f[2], j + 1
                if best is None:
                    i += 1
                    continue
                (f, n, lo, hi), j = best
                xa, xb, zt = self.x[i] - 4, self.x[j] + 4, float(top[i:j + 1].mean())
                zc, xc = (z0 + zt) / 2, (xa + xb) / 2
                p = np.array((xc, self.mid + s * (f[0] * xc + f[1] * zc + f[2]), zc)) + n * (lo + hi) / 2         # in the middle of the skin's bends
                flat = math.hypot(n[0], n[1])
                t = min(thick, max(8.0, 1.5 * float(np.nanmin(np.append(self.Y[s][i:j + 1, k0:k1 + 1], 1e9)))))      # not out at the other side of a narrow bow
                out.append(box(p - n * t / 2, (t, (xb - xa) * flat / max(0.2 * flat, abs(n[1])), (zt - z0) / max(0.3, flat)),
                               math.degrees(math.atan2(n[1], n[0])), math.degrees(math.asin(n[2]))))
                i = j
        return out

    def inside(self, z1, step=300.0):
        """The solid middle below the deck, so that nobody is shut in when the ship comes over a swimmer."""
        out, x = [], self.x[0]
        n = max(1, round((self.x[-1] - self.x[0]) / step))
        for a in range(n):
            i0, i1 = round(a * (len(self.x) - 1) / n), round((a + 1) * (len(self.x) - 1) / n)
            if i1 <= i0:
                continue
            k = int(np.argmin(abs(self.z - (self.lo[2] + 40))))
            while i0 < i1 and np.isnan(self.Y[1][i0, k]):                           # the stern leans over: only as far as there is hull low down
                i0 += 1
            m = [self.keel(self.x[i]) for i in range(i0, i1 + 1)]
            m = [q for q in m if q is not None]
            if not m:
                continue
            z0 = float(np.percentile(m, 75)) + 2
            k = int(np.argmin(abs(self.z - (z0 + 30))))
            w = min(np.nanmin(np.append(self.Y[s][i0:i1 + 1, k], 1e9)) for s in (1, -1))
            if 45 < w < 1e8 and z1 - z0 > 20:
                out.append(box(((self.x[i0] + self.x[i1]) / 2, self.mid, (z0 + z1) / 2), (self.x[i1] - self.x[i0] + 2, 2 * (w - 12), z1 - z0)))
        return out

    def stern(self, z0, z1, thick=30.0):
        """The transom; z1 = None: as high as it goes. In bands, because it gets narrower towards the keel."""
        if z1 is None:
            up = [z for z in self.z if z > z0 and (lambda h: h is not None and h.x < self.lo[0] + 90)(
                self.tree.ray_cast(Vector((self.lo[0] - 300, self.mid + 20, z)), Vector((1, 0, 0)))[0])]
            if not up or max(up) < z0 + 25:
                return []
            z1 = max(up) + DZ / 2
        n = max(1, round((z1 - z0) / 32))
        return [b for i in range(n) for b in self.band(z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n, thick)]

    def band(self, z0, z1, thick):
        P = []
        k = (self.z > z0 - DZ) & (self.z < z1 + DZ)
        w = min(np.nanmean(np.append(np.nanmax(np.where(np.isnan(self.Y[s][0:3, k]), 0, self.Y[s][0:3, k]), 0), np.nan)) for s in (1, -1))
        if w < 20:
            return []
        for y in np.linspace(self.mid - w + 12, self.mid + w - 12, 9):
            for z in np.arange(z0 + 3, z1, DZ):
                hit = self.tree.ray_cast(Vector((self.lo[0] - 300, y, z)), Vector((1, 0, 0)))[0]
                if hit is not None and hit.x < self.lo[0] + 90:
                    P.append(hit)
        if len(P) < 6:
            return []
        P = np.array(P)
        A = np.stack([P[:, 2], np.ones(len(P))], 1)                             # x = a z + b
        f = np.linalg.lstsq(A, P[:, 0], rcond=None)[0]
        n = np.array((-1.0, 0.0, f[0]))
        n /= np.linalg.norm(n)
        zc = (z0 + z1) / 2
        p = np.array((f[0] * zc + f[1], self.mid, zc))
        return [box(p - n * thick / 2, (thick, 2 * w, (z1 - z0) / math.sqrt(1 - n[2] ** 2)), 180.0, math.degrees(math.asin(n[2])))]


def box(c, s, yaw=0.0, pitch=0.0):
    return [[round(float(q), 1) for q in c], [round(float(q), 1) for q in s], round(float(yaw), 2), round(float(pitch), 2)]


# ------------------------------------------------------------------------------------------------------------ roofs, awnings, beams
def block(x0, x1, y0, y1, z0, z1):
    """Upright block, metres in the builders' frame (y to the left)."""
    return box(((x0 + x1) * 50, -(y0 + y1) * 50, (z0 + z1) * 50), (abs(x1 - x0) * 100, abs(y1 - y0) * 100, abs(z1 - z0) * 100))


def slab(a, b, half, thick=0.10):
    """Plate whose lower face runs from the middle of one edge a to the middle of the other b, half = half its width; the builders' frame."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L, run = np.linalg.norm(d), math.hypot(d[0], d[1])
    pitch = math.atan2(d[2], run)
    yaw = math.atan2(d[1], d[0])
    n = np.array((-math.sin(pitch) * math.cos(yaw), -math.sin(pitch) * math.sin(yaw), math.cos(pitch)))
    c = (a + b) / 2 + n * thick / 2
    return box((c[0] * 100, -c[1] * 100, c[2] * 100), (L * 100, 200 * half, thick * 100), -math.degrees(yaw), math.degrees(pitch))


def vault(x0, x1, line, thick=0.10):
    """Awning bent from side to side: line = [(y, z), ...] of its lower face."""
    return [slab(((x0 + x1) / 2, p[0], p[1]), ((x0 + x1) / 2, q[0], q[1]), abs(x1 - x0) / 2, thick) for p, q in zip(line, line[1:])]


def roofs(ship):
    """{mesh: [boxes]} beside the hull. A roof goes on only a little (awning of the stoners: 19 cm) or not at all since G-272: G-169 went on invisibly where somebody on a rail (jump 113 cm) could get up otherwise."""
    if ship == "Casino":
        arch = lambda y: 6.72 + 0.55 * (1 - (y / 3.42) ** 2) - 0.02
        wheel = lambda t: (-11.75 - 1.55 * math.cos(t), 0.0, 1.45 + 1.55 * math.sin(t))
        rim = [wheel(t) for t in (1.0, 1.44, 1.88, 2.31, 2.75)]
        return {"SM_Boat_Casino": vault(-9.95, -0.35, [(y, arch(y)) for y in (-3.42, -2.28, -1.14, 0.0, 1.14, 2.28, 3.42)], 0.06)
                + [block(1.95, 5.15, -1.50, 1.50, 6.72, 6.84), block(5.05, 5.19, -1.50, 1.50, 6.72, 7.63), block(2.75, 4.25, -0.95, 0.95, 6.84, 7.35)]     # pilot house: roof, sign, what stands on it
                + [block(0.18, 0.82, s * 2.05 - 0.32, s * 2.05 + 0.32, 6.70, 7.32) for s in (1, -1)]              # funnels
                + [box((50, s * 205, 752), (84, 84, 40), a) for s in (1, -1) for a in (0, 45)]                     # and their round crowns
                + [block(-9.55, -2.45, -0.06, 0.06, 8.19, 9.26)]                                                # the big sign
                + [block(x - 0.08, x + 0.08, -3.0, 3.0, 3.98, 4.12) for x in (-3.25, -1.10, 1.05, 3.15)]          # beams of the hall
                + [slab(p, q, 2.02, 0.06) for p, q in zip(rim, rim[1:])]                                        # stern wheel: its cover and the wheel
                + [box((-1175, 0, 145), (272, 372, 112), 0, a) for a in (0, 45, 90, 135)]}
    if ship == "BlackMarket":
        return {"SM_Boat_BlackMarket": [block(-7.15, -4.70, 0.40, 3.50, 6.50, 6.60), block(-6.76, -6.34, 3.81, 4.23, 5.88, 6.95), slab((1.10, 1.35, 3.27), (1.10, 2.14, 3.62), 0.55, 0.05)],       # wheelhouse, chimney (invisibly higher, or it is a step to the wheelhouse roof), canopy of the hatch
                "SM_Ship_BlackMarket_Interior": [block(2.92, 4.75, 1.97, 4.73, 3.93, 4.02),                      # tarps before the container
                                                 box((535, -153, 186), (82, 98, 8), 90, -64.7)]}                 # open lid of the hold
    if ship == "Club":
        rim = [(5.0, 3.66), (6.4, 3.40), (7.9, 2.45)]
        return {"SM_Boat_StripClub_Hull": [block(-3.0, 2.70, -3.10, 3.10, 8.56, 8.73), block(3.55, 6.65, -1.70, 1.70, 8.57, 8.73), block(6.65, 7.05, -1.05, 1.05, 8.57, 8.73)]
                + [block(-2.50, 2.20, -0.12, 0.12, 8.73, 10.06)]                                                # hard top, wheelhouse, the sign
                + [slab((p[0], s * (p[1] - 0.30), 5.97), (q[0], s * (q[1] - 0.30), 5.97), 0.30, 0.18) for s in (1, -1) for p, q in zip(rim, rim[1:])]}      # round corners of the upper deck
    if ship == "Stoner":
        return {"SM_Boat_Weed": [slab((3.0, 0, 3.66), (4.15, 0, 3.40), 2.60), slab((4.15, 0, 3.40), (5.30, 0, 3.24), 2.30), slab((5.30, 0, 3.24), (6.45, 0, 3.19), 1.95),
                                 slab((-6.78, 0, 5.72), (-5.50, 0, 5.58), 2.25, 0.25), slab((-5.50, 0, 5.58), (-4.25, 0, 5.72), 2.35, 0.25)],
                "SM_Ship_Weed_Interior": [block(-6.40, -2.20, -2.15, 2.15, 3.13, 3.27)]}                        # cloth under the cabin's ceiling
    if ship == "Drunkard":
        return {"SM_Boat_Antique": [block(x - 0.085, x + 0.085, -2.45, 2.45, 3.21, 3.36) for x in (-6.3, -5.2, -4.1, -3.0)]                          # beams of the tavern
                + [slab((0.39, -1.65, 5.54), (0.39, 2.75, 5.84), 0.18, 0.75)]}                                  # the furled sail
    if ship == "GuardShip":
        return {"SM_Boat_GuardShip": [block(-7.755, -3.655, -2.0, 2.0, 6.89, 7.28), block(-3.79, -3.67, -1.98, 1.98, 6.72, 6.89),                     # bridge and the visor over its windows
                                      block(-8.85, -7.95, -0.47, 0.77, 6.85, 7.28)]}                            # funnel
    return {}


# single things that are as big as a wall: mesh, a spot inside of them (cm), the mesh that gets the box, how much higher than it looks
THINGS = {
    "Casino": [("SM_Boat_Casino_Games", (675, -245, 215), "SM_Boat_Casino"), ("SM_Boat_Casino_Games", (689, -238, 215), "SM_Boat_Casino"),      # the two boards at the gangplank
               ("SM_Boat_Casino_Games", (233, 216, 661), "SM_Boat_Casino", 28),                                 # sign hanging at the stairs: invisibly higher, or it is a step to the awning
               ("SM_Boat_Casino", (639, -155, 432), "SM_Boat_Casino")],                                             # sign over the door
    "BlackMarket": [("SM_Boat_BlackMarket", (542, -368, 375), "SM_Boat_BlackMarket"),                               # load of the crane
                    ("SM_Ship_BlackMarket_Interior", (-399, 50, 235), "SM_Ship_BlackMarket_Interior")],             # panel of the secret shelf
    "Club": [("SM_Boat_StripClub_Interior", (545, 142, 470), "SM_Boat_StripClub_Interior"), ("SM_Boat_StripClub_Interior", (545, -162, 470), "SM_Boat_StripClub_Interior")],     # upper loudspeakers
    "Stoner": [("SM_Ship_Weed_Interior", (-450, -174, 443), "SM_Ship_Weed_Interior"), ("SM_Ship_Weed_Interior", (420, 162, 214), "SM_Ship_Weed_Interior")],       # surfboard, price board
    "Drunkard": [("SM_Boat_Antique", (15, -55, 729), "SM_Boat_Antique"), ("SM_Ship_Antique_Interior", (-410, 230, 280), "SM_Ship_Antique_Interior")],              # lookout barrel, shelf
    "Mafia": [("SM_Boat_Rich", (250, -84, 253), "SM_Boat_Rich"), ("SM_Ship_Rich_Interior", (-240, 236, 207), "SM_Ship_Rich_Interior")],          # open door, steel door
}


# ------------------------------------------------------------------------------------------------------------ the ship
def complete(ship, say=print):
    """Puts the boxes of this file behind the builder's in <Ship>.json. Returns {mesh: number of new boxes}."""
    path = os.path.join(SRC, ship + ".json")
    with open(path, encoding="utf8") as f:
        d = json.load(f)
    built = d.setdefault("built", {m: len(b) for m, b in d["boxes"].items()})
    more = roofs(ship)
    k = Skin(ship, d["scale"])
    more.setdefault(HULL[ship], [])
    more[HULL[ship]] = hull(ship, k, d) + more[HULL[ship]]
    for mesh, spot, to, *over in THINGS.get(ship, []):
        more.setdefault(to, []).append(thing(mesh, d["scale"], [spot], *over))
    for m, L in more.items():
        d["boxes"][m] = d["boxes"].get(m, [])[:built.get(m, 0)] + L
        built.setdefault(m, 0)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    n = {m: len(L) for m, L in more.items()}
    say("[HULL] %s: %s boxes more, %d in all" % (ship, n, sum(len(b) for b in d["boxes"].values())))
    return n


def hull(ship, k, d):
    deck, keel = DECK[ship], float(k.lo[2])
    low = [keel + (deck - keel) * 0.12, keel + (deck - keel) * 0.45, deck - 4]
    out = k.inside(deck - 25) + k.sides(keel + 1, low[0], 40.0, loose=14.0)      # nobody looks at the bilge closely
    for a, b in zip(low, low[1:]):
        out += k.sides(a, b, 40.0) + k.stern(a, b)
    return out + k.sides(deck - 4, k.hi[2], 12.0, above=deck, way=OPEN.get(ship)) + k.stern(deck - 4, None, 12.0)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for s in next((a.split(",") for a in args if "=" not in a), HULL):
        complete(s)
