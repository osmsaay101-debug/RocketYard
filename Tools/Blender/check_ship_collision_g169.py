"""
G-169: is every wall, ceiling and roof of a ship as solid as it looks? Measures the visible meshes against the collision boxes.

  blender -b --factory-startup -P Tools/Blender/check_ship_collision_g169.py -- [Casino,Mafia,...] [json=<folder>] [rows=40] [pic=<folder>] [small=1]

Everything is in the ship's frame as Unreal has it, cm (x forward, y to the right, z up): <Ship>.json and SourceArt/Art/Ships/G50/*.fbx.
1 A prisoner's capsule (34 x 88) is tried on a 10 cm grid (5 cm in height) against the boxes. From the pier, the water and the walks of the json he walks,
  steps, jumps (113 cm, out of the water 209 cm) and falls to every place he can reach.
2 Every visible surface that he can push at least 7 cm of himself through on the way is a hole. Printed by part of the model: the area he
  gets through from below (ceiling, awning), from above (roof, deck) and from the side (wall), and where it is.
  Thin things (rods, ropes, bulbs) and small ones are only counted; small=1 lists them too.
3 The places he can stand on, by height: a roof that is new in this list has become easier to climb. Under it the ways up: for every high place
  (more than 230 cm over the deck he starts from) the last steps and jumps that lead there.
4 The walks of the json with the real capsule: they must arrive, and those marked must_fail must not. Under every one the head room.
5 G-272, the other way round, "ghosts": air he is kept out of although nothing is to be seen there. A place counts when a box holds the capsule off and even a
  capsule that is SLACK cm larger all round would touch no visible surface; printed by box (its number in the json) with the litres of such places.
json=<folder>: the boxes come from there (the state before a change). pic: pictures with the holes in red.
dump=<folder>: what was measured, as <Ship>.npz.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50")
ALL = ["Casino", "BlackMarket", "Mafia", "Stoner", "Drunkard", "Club", "GuardShip"]
R, H, STEP, JUMP, WATER_JUMP, SINK = 34.0, 88.0, 45.0, 113.0, 209.0, 123.0      # CH_Prisoner; he floats with 70 % under water
G, GZ, DEEP = 10.0, 5.0, 7.0                                                    # grid, and what counts as "through"
# pier edge and top, sea level, and which sides the pier can be on (Tools/UE5/ship_interiors_g09.json); the map's own gangplanks as a ramp
SEA = {"Casino": (545, 117, 27, (-1,)), "Club": (635, 213, 123, (-1,)), "BlackMarket": (685, 117, 27, (1, -1)), "Mafia": (505, 165, 75, (1, -1)),
       "Stoner": (525, 115, 25, (1, -1)), "Drunkard": (485, 115, 25, (1, -1)), "GuardShip": (None, 0, 41, ())}
SLACK = 8.0                                                                     # so far a box may stand out of what one sees
PLANK = {"Casino": [((830, -430, 150), (124, 260, 20), 0, 0)], "Club": [((172, -490, 270), (124, 330, 20), 0, 0)]}


def log(*a):
    print("[HULL]", *a, flush=True)


# ------------------------------------------------------------------------------------------------------------ what one sees
def load(name, scale):
    """Corners (n, 3), triangles (m, 3) and the slot names of one fbx, in the frame."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.wm.fbx_import(filepath=os.path.join(SRC, name + ".fbx"))
    me = next(o for o in bpy.data.objects if o.type == "MESH").data
    me.calc_loop_triangles()
    co, tri, mat = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int), np.empty(len(me.loop_triangles), int)
    me.vertices.foreach_get("co", co)
    me.loop_triangles.foreach_get("vertices", tri)
    me.loop_triangles.foreach_get("material_index", mat)
    co = co.reshape(-1, 3) * 100.0 * scale
    co[:, 1] *= -1
    return co, tri.reshape(-1, 3)[:, ::-1], [m.name.split(".")[0] for m in me.materials], mat


def parts(co, tri):
    """Number of the connected part of every triangle; points on one spot are one point."""
    _, same = np.unique(np.round(co / 0.1).astype(np.int64), axis=0, return_inverse=True)
    t = same.reshape(-1)[tri]
    up = np.arange(t.max() + 1)

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for a, b, c in t:
        a, b, c = root(a), root(b), root(c)
        up[b] = up[c] = a
        up[c] = a
    r = np.array([root(i) for i in t[:, 0]])
    return np.unique(r, return_inverse=True)[1]


def samples(co, tri, every=7.0):
    """Points spread over the triangles, the normal and the area of each, and the triangle it lies on."""
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1) / 2
    ok = area > 1e-4
    n[ok] /= (2 * area[ok])[:, None]
    longest = np.sqrt(np.maximum.reduce([((b - a) ** 2).sum(1), ((c - b) ** 2).sum(1), ((a - c) ** 2).sum(1)]))
    k = np.clip(np.ceil(longest / every), 1, 200).astype(int)
    P, N, A, T = [], [], [], []
    for q in np.unique(k[ok]):
        i = np.nonzero(ok & (k == q))[0]
        g = [((u + s) / q, (v + s) / q) for s, lim in ((1 / 3, q), (2 / 3, q - 1)) for u in range(q) for v in range(lim - u if s < 0.5 else max(0, lim - u))]
        for u, v in g:
            P.append(a[i] + (b[i] - a[i]) * u + (c[i] - a[i]) * v)
            N.append(n[i])
            A.append(area[i] / len(g))
            T.append(i)
    return np.concatenate(P), np.concatenate(N), np.concatenate(A), np.concatenate(T)


# ------------------------------------------------------------------------------------------------------------ what is solid
class Box:
    def __init__(self, c, s, yaw=0.0, pitch=0.0, owner=""):
        self.c, self.h, self.yaw, self.pitch, self.owner = np.array(c, float), np.array(s, float) / 2, yaw, pitch, owner
        y, p = math.radians(yaw), math.radians(pitch)
        self.m = np.array([[math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)], [-math.sin(y), math.cos(y), 0.0],
                           [-math.sin(p) * math.cos(y), -math.sin(p) * math.sin(y), math.cos(p)]])         # rows: its axes
        e = np.abs(self.m).T @ self.h
        self.lo, self.hi = self.c - e, self.c + e

    def dist(self, P):
        """Distance of points (.., 3) from the box."""
        q = np.abs((P - self.c) @ self.m.T) - self.h
        return np.linalg.norm(np.maximum(q, 0.0), axis=-1)

    def capsule(self, F, r=R, half=H):
        """Distance between the box and the axis of capsules with their feet at F, less than r: touching."""
        if abs(self.pitch) < 0.01:
            y = math.radians(self.yaw)
            d = F[..., :2] - self.c[:2]
            u = np.abs(d[..., 0] * math.cos(y) + d[..., 1] * math.sin(y)) - self.h[0]
            v = np.abs(-d[..., 0] * math.sin(y) + d[..., 1] * math.cos(y)) - self.h[1]
            w = np.maximum(self.c[2] - self.h[2] - (F[..., 2] + 2 * half - r), F[..., 2] + r - self.c[2] - self.h[2])
            return np.sqrt(np.maximum(u, 0) ** 2 + np.maximum(v, 0) ** 2 + np.maximum(w, 0) ** 2)
        out = None
        for t in np.linspace(r, 2 * half - r, 9):
            d = self.dist(F + np.array((0, 0, t)))
            out = d if out is None else np.minimum(out, d)
        return out


class Space:
    """Where the capsule fits, on a grid of feet positions."""
    def __init__(self, boxes, lo, hi):
        self.lo = np.array(lo, float)
        self.n = tuple(int(math.ceil((b - a) / g)) + 1 for a, b, g in zip(lo, hi, (G, G, GZ)))
        self.ax = [self.lo[i] + np.arange(self.n[i]) * (G, G, GZ)[i] for i in range(3)]
        self.free, self.hold = np.ones(self.n, bool), np.zeros(self.n, bool)     # hold: something to stand on is right below
        for b in boxes:
            i0 = [int(max(0, math.floor((b.lo[i] - R - self.lo[i]) / G))) for i in range(2)] + [int(max(0, math.floor((b.lo[2] - 2 * H - self.lo[2]) / GZ)))]
            i1 = [int(min(self.n[i], math.ceil((b.hi[i] + R - self.lo[i]) / G) + 1)) for i in range(2)] + [int(min(self.n[2], math.ceil((b.hi[2] - self.lo[2]) / GZ) + 1))]
            if any(p >= q for p, q in zip(i0, i1)):
                continue
            s = tuple(slice(p, q) for p, q in zip(i0, i1))
            F = np.stack(np.meshgrid(*[self.ax[i][s[i]] for i in range(3)], indexing="ij"), -1)
            D = b.capsule(F)
            self.free[s] &= D >= R - 1.5
            on = D[:, :, :-1] < R - 1.5
            if abs(b.pitch) > 0.01:                                             # a leaning wall holds nobody
                on &= D[:, :, 1:] - D[:, :, :-1] > 0.6 * GZ
            self.hold[s][:, :, 1:] |= on

    def flood(self, seeds):
        """seeds: [(mask, height the feet can get to)]. Returns the highest the feet can get to on the way through each cell (-inf: never there)."""
        z = self.ax[2][None, None, :].astype(np.float32)
        B = np.full(self.n, -np.inf, np.float32)
        O = np.full(self.n, -1, np.int32)                                       # the cell he jumped off
        own = np.arange(B.size, dtype=np.int32).reshape(self.n)
        self.before = np.full(self.n, -2, np.int32)                             # and the one before that
        for m, top in seeds:
            q = m & self.free & (z <= top)
            B[q] = np.maximum(B[q], top)
        ground = self.free & self.hold
        zz = np.broadcast_to(z, self.n)

        def run(axis, back):
            n = self.n[axis]
            order = range(n - 2, -1, -1) if back else range(1, n)
            for i in order:
                a = [slice(None)] * 3
                p = list(a)
                a[axis], p[axis] = i, i + 1 if back else i - 1
                a, p = tuple(a), tuple(p)
                m = self.free[a] & (B[p] >= zz[a]) & (B[p] > B[a])
                B[a][m], O[a][m] = B[p][m], O[p][m]
        for turn in range(60):
            was = B.copy()
            for axis in (0, 1):
                run(axis, False)
                run(axis, True)
            run(2, True)
            run(2, False)
            q = ground & (B >= zz) & (zz + JUMP > B)
            self.before[q], O[q], B[q] = O[q], own[q], zz[q] + JUMP
            if np.array_equal(was, B):
                break
        self.turns, self.B, self.ground, self.O = turn + 1, B, ground & (B >= zz), O
        self.reach = B >= zz
        return self.reach

    def ways_up(self, over):
        """For the standing places higher than `over`, in patches: how he got there."""
        out, done = [], np.zeros(self.n[:2], bool)
        g = self.ground.copy()
        g[:, :, self.ax[2] < over] = False
        for h in np.nonzero(g.any((0, 1)))[0][::-1]:
            left = np.argwhere(g[:, :, h] & ~done)
            while len(left):
                i, j = left[len(left) // 2]
                near = np.abs(left - (i, j)).max(1) <= 12
                n = int(near.sum())
                done[max(0, i - 12):i + 13, max(0, j - 12):j + 13] = True
                left = left[~near]
                if n < 6:
                    continue
                steps, at, last = [], int(np.ravel_multi_index((i, j, h), self.n)), None
                while at >= 0 and len(steps) < 400:
                    c = np.unravel_index(at, self.n)
                    steps.append([round(float(self.ax[q][c[q]])) for q in range(3)])
                    at = int(self.before[c]) if self.before[c] != -2 else int(self.O[c])
                keep = [steps[0]]
                for q in steps[1:]:
                    if abs(q[2] - keep[-1][2]) >= 20:
                        keep.append(q)
                out.append("z %d (%d cells) at %d,%d <- %s" % (steps[0][2], n, steps[0][0], steps[0][1], " <- ".join("%d at %d,%d" % (q[2], q[0], q[1]) for q in keep[1:7])))
        return out

    def through(self, P):
        """Points that a reachable capsule covers DEEP or deeper."""
        r, k = R - DEEP, int((R - DEEP) // G) + 1
        c = np.concatenate([np.zeros(self.n[:2] + (1,), np.int16), np.cumsum(self.reach, axis=2, dtype=np.int16)], axis=2)
        i0 = [np.round((P[:, m] - self.lo[m]) / G).astype(int) for m in range(2)]
        out = np.zeros(len(P), bool)
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                x, y = i0[0] + i, i0[1] + j
                d2 = (self.lo[0] + x * G - P[:, 0]) ** 2 + (self.lo[1] + y * G - P[:, 1]) ** 2
                q = np.nonzero(~out & (d2 < r * r) & (x >= 0) & (y >= 0) & (x < self.n[0]) & (y < self.n[1]))[0]
                dip = np.sqrt(r * r - d2[q])                                    # the feet can be from here to there
                a = np.ceil((P[q, 2] - (2 * H - R + dip) - self.lo[2]) / GZ).astype(int)
                b = np.floor((P[q, 2] - (R - dip) - self.lo[2]) / GZ).astype(int)
                a, b = np.clip(a, 0, self.n[2]), np.clip(b + 1, 0, self.n[2])
                out[q] = (b > a) & (c[x[q], y[q], b] - c[x[q], y[q], np.minimum(a, b)] > 0)
        return out


def seen(space, P, slack=SLACK):
    """Feet positions of the grid where a capsule larger by `slack` touches a visible surface (its points P)."""
    r, low = R + slack, 4
    n = space.n
    occ = np.zeros((n[0], n[1], n[2] + 80), np.int16)                           # the feet's steps in height, starting `low` steps lower
    i = [np.round((P[:, q] - space.lo[q]) / (G, G, GZ)[q]).astype(int) + (low if q == 2 else 0) for q in range(3)]
    q = (i[0] >= 0) & (i[1] >= 0) & (i[2] >= 0) & (i[0] < n[0]) & (i[1] < n[1]) & (i[2] < occ.shape[2])
    occ[i[0][q], i[1][q], i[2][q]] = 1
    c = np.concatenate([np.zeros(n[:2] + (1,), np.int32), np.cumsum(occ, axis=2, dtype=np.int32)], axis=2)
    out, k = np.zeros(n, bool), int(r // G)
    z = np.arange(n[2])
    for a in range(-k, k + 1):
        for b in range(-k, k + 1):
            d2 = (a * a + b * b) * G * G
            if d2 >= r * r:
                continue
            dip = math.sqrt(r * r - d2)
            lo, hi = low + int(math.ceil((R - dip) / GZ)), low + int(math.floor((2 * H - R + dip) / GZ))
            hit = c[:, :, np.minimum(z + hi + 1, c.shape[2] - 1)] - c[:, :, np.minimum(z + lo, c.shape[2] - 1)] > 0
            s = [slice(max(0, -q), min(m, m - q)) for q, m in ((a, n[0]), (b, n[1]))]
            t = [slice(max(0, q), min(m, m + q)) for q, m in ((a, n[0]), (b, n[1]))]
            out[s[0], s[1]] |= hit[t[0], t[1]]
    return out


def ghosts(space, P, body, extra):
    """Air behind invisible walls: [(litres, number of the box, lo, hi, how he meets it, how deep)], and the mask."""
    air = ~space.free & ~seen(space, P)
    for b in extra:                                                             # gangplank and pier are measured elsewhere
        i0, i1 = zone(space, b)
        if i0 is None:
            continue
        s = tuple(slice(p, q) for p, q in zip(i0, i1))
        F = np.stack(np.meshgrid(*[space.ax[i][s[i]] for i in range(3)], indexing="ij"), -1)
        air[s] &= b.capsule(F) >= R - 1.5
    deep = np.full(space.n, 99, np.int8)
    now, was = space.reach.copy(), space.reach
    way = {q: np.zeros(space.n, bool) for q in ("side", "top", "below")}
    for turn in range(1, 40):
        new = np.zeros(space.n, bool)
        for axis in range(3):
            for back in (0, 1):
                a, b = [slice(None)] * 3, [slice(None)] * 3
                a[axis], b[axis] = (slice(0, -1), slice(1, None)) if back else (slice(1, None), slice(0, -1))
                q = was[tuple(b)] & air[tuple(a)] & ~now[tuple(a)]
                new[tuple(a)] |= q
                if turn == 1:
                    way["side" if axis < 2 else "top" if back else "below"][tuple(a)] |= q
        if not new.any():
            break
        deep[new] = turn
        now |= new
        was = new
    bad, out = deep < 99, []
    if not bad.any():
        return out, bad
    for i, b in enumerate(body):
        i0, i1 = zone(space, b)
        if i0 is None:
            continue
        s = tuple(slice(p, q) for p, q in zip(i0, i1))
        if not bad[s].any():
            continue
        F = np.stack(np.meshgrid(*[space.ax[q][s[q]] for q in range(3)], indexing="ij"), -1)
        m = bad[s] & (b.capsule(F) < R - 1.5)
        if m.sum() < 12:
            continue
        at = np.argwhere(m)
        lo, hi = [np.array([space.ax[q][s[q]][k[q]] for q in range(3)]) for k in (at.min(0), at.max(0))]
        how = {q: int((v[s] & m).sum()) for q, v in way.items()}
        out.append((m.sum() * G * G * GZ / 1000, i, lo, hi, how, int(np.max(deep[s][m]))))
    return sorted(out, key=lambda q: -q[0]), bad


def zone(space, b):
    i0 = [int(max(0, math.floor((b.lo[i] - R - space.lo[i]) / G))) for i in range(2)] + [int(max(0, math.floor((b.lo[2] - 2 * H - space.lo[2]) / GZ)))]
    i1 = [int(min(space.n[i], math.ceil((b.hi[i] + R - space.lo[i]) / G) + 1)) for i in range(2)] + [int(min(space.n[2], math.ceil((b.hi[2] - space.lo[2]) / GZ) + 1))]
    return (None, None) if any(p >= q for p, q in zip(i0, i1)) else (i0, i1)


# ------------------------------------------------------------------------------------------------------------ the walks
def walk(boxes, pts, z=None):
    """The capsule along pts, 4 cm at a time, as measure_ships_g50.py does it in the engine. Returns (arrived, text, lowest head room, the end)."""
    def hit(p, slack=1.0):
        F = np.array(p, float)
        return any(b.lo[0] - R < p[0] < b.hi[0] + R and b.lo[1] - R < p[1] < b.hi[1] + R and b.lo[2] < p[2] + 2 * H and b.hi[2] > p[2] and b.capsule(F) < R - slack for b in boxes)

    def drop(x, y, z0, far=400.0):
        z1 = z0
        while z1 > z0 - far:
            if hit((x, y, z1 - 4.0)):
                for _ in range(4):
                    if not hit((x, y, z1 - 1.0)):
                        z1 -= 1.0
                return z1
            z1 -= 4.0
        return None
    x, y = pts[0]
    z = drop(x, y, 600.0 if z is None else z, 900.0)
    if z is None:
        return False, "no floor at the start", 0, None
    room, last = 1e9, (x, y)
    for p, q in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 4))
        for i in range(n + 1):
            x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
            for up in (0.0, 8.0, 20.0, 32.0, STEP):
                if not hit((x, y, z + up)) and not hit((last[0], last[1], z + up)):
                    break
            else:
                who = sorted((float(b.capsule(np.array((x, y, z + 20.0)))), b.owner, [round(float(v)) for v in b.c], [round(float(v) * 2) for v in b.h]) for b in boxes)[0]
                return False, "stopped at %.0f %.0f feet %.0f by %s" % (x, y, z, who[1:]), room, None
            z1 = drop(x, y, z + up)
            if z1 is None or z - z1 > 62:
                return False, "fell at %.0f %.0f from %.0f to %s" % (x, y, z, z1), room, None
            z, last = z1, (x, y)
            top = 0.0
            while top < 130.0 and not hit((x, y, z + top + 5.0)):
                top += 5.0
            room = min(room, top + 2 * H)
    return True, "arrived at %.0f %.0f feet %.0f" % (x, y, z), room, (x, y, z)


def way_in(ship, pts, side, must_fail):
    """measure_ships_g50.berth_route: at the other berth the pier is on the other side."""
    if ship in ("Casino", "Club", "GuardShip") or side > 0:
        return pts
    if must_fail:
        return [] if ship == "BlackMarket" else [(x, -y) for x, y in pts]
    if ship == "BlackMarket":
        return [(390, -690), (390, -250)] + [tuple(p) for p in pts if p[1] < 100][1 if pts[2][1] == -220 else 0:]
    k = max(i for i, p in enumerate(pts) if i < 3 and p[1] >= 200)
    return [(x, -y) for x, y in pts[:k + 1]] + [tuple(p) for p in pts[k + 1:]]


def mirrored(b):
    return Box((b.c[0], -b.c[1], b.c[2]), b.h * 2, -b.yaw, b.pitch, b.owner)


# ------------------------------------------------------------------------------------------------------------ report
def check(ship, opt):
    d = json.load(open(os.path.join(opt.get("json", SRC), ship + ".json"), encoding="utf8"))
    k = d["scale"]
    solid = {m: [Box(*b, owner=m) for b in L] for m, L in d["boxes"].items()}
    board = [m for m in solid if "Boarding" in m]
    body = [b for m, L in solid.items() if m not in board for b in L]
    edge, top, sea, sides = SEA[ship]
    out = []
    for side in sides or (1,):
        gang = [Box(c, s, y, p, "gangplank") for c, s, y, p in PLANK.get(ship, [])]
        for m in board:
            if ship == "BlackMarket":
                gang += solid[m] if ("Left" in m) == (side < 0) else []
            else:
                gang += solid[m] if side > 0 else [mirrored(b) for b in solid[m]]
        pier = [Box((0, side * (edge + 175), top - 100), (6000, 350, 200), owner="pier")] if edge else []
        out.append((side, gang + pier))
    # what one sees
    P, N, A, C, S, names = [], [], [], [], [], []
    info, geo = [], []
    for m in d["culls"]:
        co, tri, slots, mat = load(m, k)
        if "Boarding" in m:
            continue
        part = parts(co, tri)
        p, n, a, t = samples(co, tri)
        base = len(info)
        order = np.argsort(part)
        cut = np.nonzero(np.diff(part[order]))[0] + 1
        for g in np.split(order, cut):
            v = co[np.unique(tri[g])]
            q = v - v.mean(0)
            ev = np.linalg.eigh(q.T @ q)[1]
            e = q @ ev
            info.append(dict(mesh=m, slot=slots[np.bincount(mat[g]).argmax()], lo=v.min(0), hi=v.max(0), size=np.sort(e.max(0) - e.min(0))[::-1], tris=len(g)))
        P.append(p), N.append(n), A.append(a), C.append(part[t] + base), S.append(mat[t])
        geo.append((co, tri, part + base))
    P, N, A, C = (np.concatenate(q) for q in (P, N, A, C))
    lo = np.minimum(P.min(0), [-300, -300, sea]) - (150, 150, 0)
    hi = P.max(0) + (150, 150, 60)
    lo[2] = sea - 330
    if edge:                                                                    # the pier is part of the way
        for side in sides:
            lo[1], hi[1] = min(lo[1], side * (edge + 120)), max(hi[1], side * (edge + 120))
    through = np.zeros(len(P), bool)
    stand, ways, up, ghost = {}, [], [], {}
    for side, extra in out:
        s = Space(body + extra, lo, hi)
        ends = []
        for name, w in d["walks"].items():
            pts = way_in(ship, w["pts"], side, w["must_fail"])
            if pts:
                ok, text, room, at = walk(body + extra, pts, top + 60.0 if edge else None)
                ends += [at] if ok and not w["must_fail"] else []
                ways.append("%s walk %-13s pier %s: %s %s, head room %.0f" % ("ok   " if ok != w["must_fail"] else "WRONG", name, {1: "+y", -1: "-y"}[side], ship, text, room))
        X, Y, Z = np.meshgrid(*s.ax, indexing="ij", sparse=True)
        seeds = []
        rim = np.zeros(s.n, bool)
        rim[:2], rim[-2:], rim[:, :2], rim[:, -2:] = True, True, True, True
        seeds.append((rim & (Z <= sea - SINK), sea - SINK + WATER_JUMP))
        if edge:
            seeds.append((np.broadcast_to((np.abs(Y - side * (edge + 175)) < 170) & (np.abs(Z - top) < 12), s.n), top + JUMP))
        for x, y, z in ends:
            seeds.append((np.broadcast_to((np.hypot(X - x, Y - y) < 12) & (Z >= z - 1) & (Z < z + 12), s.n), z + JUMP))
        s.flood(seeds)
        through |= s.through(P)
        for q in ghosts(s, P, body, extra)[0]:
            if q[1] not in ghost or ghost[q[1]][0] < q[0]:
                ghost[q[1]] = q
        g = s.ground
        for h in np.unique(np.nonzero(g)[2]):
            stand[round(float(s.ax[2][h]))] = max(stand.get(round(float(s.ax[2][h])), 0), int(g[:, :, h].sum()))
        if not up:
            up = s.ways_up((ends[0][2] if ends else top) + 230)
        log("%s, pier %s: %d boxes, flooded in %d turns" % (ship, {1: "+y", -1: "-y"}[side] if edge else "none", len(body) + len(extra), s.turns))
    # holes by part
    area = np.bincount(C, A, len(info))
    kinds = {"up": N[:, 2] > 0.7, "down": N[:, 2] < -0.7}
    kinds["side"] = ~kinds["up"] & ~kinds["down"]
    hole = {q: np.bincount(C, A * (through & m), len(info)) for q, m in kinds.items()}
    total = sum(hole.values())
    thin = np.array([i["size"][1] < 14 or i["size"][0] < 32 for i in info])
    log("%s: %.1f m2 of %.1f m2 of the surface can be gone through; of it thin or small parts %.1f m2" % (ship, total.sum() / 1e4, area.sum() / 1e4, total[thin].sum() / 1e4))
    show = [i for i in np.argsort(-total) if total[i] > 400 and (not thin[i] or "small" in opt)]
    for i in show[:int(opt.get("rows", 40))]:
        q = info[i]
        T = P[(C == i) & through]
        log("  hole %6.0f cm2 of %7.0f (from below %5.0f, above %5.0f, side %5.0f) x %5.0f..%5.0f y %5.0f..%5.0f z %4.0f..%4.0f | part %s x %s x %s, %s %s, %s..%s" % (
            total[i], area[i], hole["down"][i], hole["up"][i], hole["side"][i], T[:, 0].min(), T[:, 0].max(), T[:, 1].min(), T[:, 1].max(), T[:, 2].min(), T[:, 2].max(),
            *["%.0f" % v for v in q["size"]], q["mesh"].replace("SM_Boat_", "").replace("SM_Ship_", ""), q["slot"], *[" ".join("%.0f" % v for v in q[e]) for e in ("lo", "hi")]))
    log("  ... %d parts with a hole of 400 cm2 or more that are not thin or small, %.1f m2" % (len(show), total[~thin].sum() / 1e4))
    num = [(m, i) for m, L in solid.items() if m not in board for i in range(len(L))]
    old = d.get("built", {})
    for lit, i, a, b, how, deep in sorted(ghost.values(), key=lambda q: -q[0])[:int(opt.get("rows", 40))]:
        m, j = num[i]
        q = body[i]
        log("  ghost %6.0f l, %2d deep, side %4d top %4d below %4d, feet %s..%s | %s %d%s c %s s %s yaw %.0f pitch %.0f" % (
            lit, deep, how["side"], how["top"], how["below"], *[" ".join("%.0f" % v for v in e) for e in (a, b)], m.replace("SM_Boat_", "").replace("SM_Ship_", ""), j,
            "+" if j >= old.get(m, 0) else "", " ".join("%.0f" % v for v in q.c), " ".join("%.0f" % (v * 2) for v in q.h), q.yaw, q.pitch))
    log("%s: %d boxes with ghosts, %.1f m3 in all" % (ship, len(ghost), sum(q[0] for q in ghost.values()) / 1000))
    if "dump" in opt:                                                           # for ship_fit_g272.py
        os.makedirs(opt["dump"], exist_ok=True)
        np.savez_compressed(os.path.join(opt["dump"], ship + ".npz"), P=P.astype(np.float32), through=through, C=C, hole=total, area=area,
                            lo=np.array([i["lo"] for i in info]), hi=np.array([i["hi"] for i in info]), tris=np.array([i["tris"] for i in info]),
                            mesh=np.array([i["mesh"] for i in info]), slot=np.array([i["slot"] for i in info]),
                            ghost=np.array([(num[q[1]][1], q[0]) for q in ghost.values()], float), ghost_mesh=np.array([num[q[1]][0] for q in ghost.values()]))
    log("%s can be stood on at (height: 10 cm cells): %s" % (ship, " ".join("%d:%d" % q for q in sorted(stand.items()) if q[1] >= 4)))
    for t in up[:int(opt.get("rows", 40))]:
        log("  up to", t)
    for t in ways:
        log(t)
    if "pic" in opt:
        picture(ship, geo, P, through, C, thin, opt["pic"], body)


def picture(ship, geo, P, through, C, thin, folder, body):
    """The ship from four sides and from below its ceilings, the parts with holes in red (thin ones in orange), as Blender's workbench draws it."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    m = bpy.data.materials.new("dots")
    m.diffuse_color = (1, 0.05, 0.02, 1)
    grey = bpy.data.materials.new("grey")
    grey.diffuse_color = (0.6, 0.62, 0.65, 1)
    for co, tri, part in geo:
        me = bpy.data.meshes.new("ship")
        me.from_pydata([(p[0] / 100, -p[1] / 100, p[2] / 100) for p in co], [], [tuple(int(i) for i in t[::-1]) for t in tri])
        me.materials.append(grey)
        o = bpy.data.objects.new("ship", me)
        sc.collection.objects.link(o)
    q = P[through & ~thin[C]]
    if len(q) > 60000:
        q = q[:: len(q) // 60000 + 1]
    v, f, s = [], [], 0.035
    for p in q:
        x, y, z, b = p[0] / 100, -p[1] / 100, p[2] / 100, len(v)
        v += [(x - s, y, z), (x + s, y, z), (x, y - s, z), (x, y + s, z), (x, y, z - s), (x, y, z + s)]
        f += [(b, b + 2, b + 5), (b + 2, b + 1, b + 5), (b + 1, b + 3, b + 5), (b + 3, b, b + 5), (b + 2, b, b + 4), (b + 1, b + 2, b + 4), (b + 3, b + 1, b + 4), (b, b + 3, b + 4)]
    me = bpy.data.meshes.new("holes")
    me.from_pydata(v, [], f)
    me.materials.append(m)
    sc.collection.objects.link(bpy.data.objects.new("holes", me))
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light, sc.display.shading.color_type, sc.display.shading.show_cavity = "STUDIO", "MATERIAL", True
    sc.render.resolution_x, sc.render.resolution_y = 1500, 850
    lo, hi = np.min([g[0].min(0) for g in geo], 0) / 100, np.max([g[0].max(0) for g in geo], 0) / 100
    mid, L = (lo + hi) / 2, float((hi - lo).max())
    from mathutils import Vector
    for name, eye in (("port", (0.35, -1, 0.55)), ("starboard", (-0.35, 1, 0.55)), ("below", (0.3, -0.8, -0.7)), ("top", (0.001, -0.25, 1))):
        c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
        sc.collection.objects.link(c)
        t = Vector((mid[0], -mid[1], mid[2]))
        c.location = t + Vector((eye[0], -eye[1], eye[2])).normalized() * L * 1.25
        c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler()
        c.data.lens, c.data.clip_end = 45, 500
        sc.camera = c
        sc.render.filepath = os.path.join(folder, "holes_%s_%s.png" % (ship.lower(), name))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = dict(a.split("=", 1) for a in args if "=" in a)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for s in next((a.split(",") for a in args if "=" not in a), ALL):
        check(s, opts)
