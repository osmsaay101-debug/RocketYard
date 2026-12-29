"""
G-272: the collision boxes of the walk-in ships brought to the shape one sees, in both directions.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/ship_fit_g272.py -- [Casino,Mafia,...] [dry=1]

Works on the builder's boxes of SourceArt/Art/Ships/G50/<Ship>.json (the first `built` of each mesh; the skin of the hull and the roofs are ship_solids_g169.py's):
1 furniture   a box that holds much air (a sofa up to the top of its back, a sun lounger) becomes up to six boxes that follow the thing's height
2 rails       a railing ends at its hand rail
3 stair rails three upright boxes per side become one that leans like the rail
4 THINGS      pieces that had no box at all get theirs
Can run again: the boxes as they were before are kept as `before_fit` and are always the start. Order: ship_solids_g169.py, this, check_ship_collision_g169.py
(measures both directions), then Tools/UE5/import_ships_g50.py boxes.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_ship_collision_g169 as C  # noqa: E402

ROOMS = ("_Interior", "_Games")
CELL = 6.0                                  # the height of a thing is measured on this grid
AIR = 14.0                                  # litres of air that are worth another box


class Seen:
    """What one sees of a ship: points on the surface, with the part they belong to."""
    def __init__(self, ship, d):
        P, W, lo, hi, area, mesh, slot = [], [], [], [], [], [], []
        for m in d["culls"]:
            if "Boarding" in m or "NightKit" in m:
                continue
            co, tri, slots, mat = C.load(m, d["scale"])
            part = C.parts(co, tri)
            p, n, a, t = C.samples(co, tri, 5.0)
            base = len(lo)
            P.append(p)
            W.append(part[t] + base)
            order = np.argsort(part, kind="stable")
            for g in np.split(order, np.nonzero(np.diff(part[order]))[0] + 1):
                v = co[np.unique(tri[g])]
                lo.append(v.min(0)), hi.append(v.max(0)), mesh.append(m), slot.append(slots[np.bincount(mat[g]).argmax()])
        self.P, self.W, self.lo, self.hi = np.concatenate(P), np.concatenate(W), np.array(lo), np.array(hi)
        o = np.argsort(self.P[:, 0])
        self.P, self.W = self.P[o], self.W[o]
        self.mid = (self.lo + self.hi) / 2
        self.mesh, self.slot = np.array(mesh), np.array(slot)
        self.n = np.bincount(self.W, minlength=len(lo))
        s = np.sort(self.hi - self.lo, 1)
        flat = (self.hi - self.lo)[:, :2]
        self.body = ~np.char.find(self.slot, "Glow").__ge__(0) & (s[:, 2] >= 24) & ~((flat.max(1) < 13) & ((self.hi - self.lo)[:, 2] < 45))      # no bottles, bulbs, glasses

    def around(self, b, by=3.0, share=0.7):
        """Points, in the box's own frame, of the parts that lie in it for the most part."""
        q, W = self.near(b, 60)
        inside = (np.abs(q) <= b.h + by).all(1)
        k = np.bincount(W[inside], minlength=len(self.n))
        wide = np.bincount(W[(np.abs(q) <= b.h + 14).all(1)], minlength=len(self.n))
        good = ((k > share * self.n) | (wide > 0.97 * self.n) & (k > 0.3 * self.n)) & self.body & (self.n > 0)
        m = good[W]
        core = (np.abs(q) < b.h - 2).all(1) & self.body[W]                      # a part that goes on outside of the box: a piece of a bigger thing, leave it
        return (q[m], W[m]) if (core & ~m).sum() < 0.2 * max(1, core.sum()) else (q[:0], W[:0])

    def near(self, b, by):
        """Points near the box in its own frame, and their parts."""
        r = np.abs(b.m.T) @ b.h + by
        i, j = np.searchsorted(self.P[:, 0], (b.c[0] - r[0], b.c[0] + r[0]))
        P, W = self.P[i:j], self.W[i:j]
        m = (np.abs(P[:, 1:] - b.c[1:]) < r[1:]).all(1)
        return (P[m] - b.c) @ b.m.T, W[m]


def follow(q, bottom, most=6):
    """Points of a thing (own frame) -> [(lo, hi)] that follow its height; everything goes down to `bottom`."""
    lo = q[:, :2].min(0)
    n = np.maximum(1, np.ceil((q[:, :2].max(0) - lo) / CELL - 1e-6).astype(int))
    i = np.minimum(((q[:, :2] - lo) / CELL).astype(int), n - 1)
    top = np.full(n, -1e9)
    np.maximum.at(top, (i[:, 0], i[:, 1]), q[:, 2])
    left = np.full(tuple(n) + (2,), 1e9)
    right = np.full(tuple(n) + (2,), -1e9)
    for a in (0, 1):
        np.minimum.at(left[..., a], (i[:, 0], i[:, 1]), q[:, a])
        np.maximum.at(right[..., a], (i[:, 0], i[:, 1]), q[:, a])

    def tight(r):
        t = top[r[0]:r[1], r[2]:r[3]]
        m = t > bottom + 4
        if not m.any():
            return None
        x, y = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
        r = (r[0] + x[0], r[0] + x[-1] + 1, r[2] + y[0], r[2] + y[-1] + 1)
        t = top[r[0]:r[1], r[2]:r[3]]
        m = t > bottom + 4
        a, b = left[r[0]:r[1], r[2]:r[3]][m].min(0), right[r[0]:r[1], r[2]:r[3]][m].max(0)
        h = np.percentile(t[m], 97)
        size = np.prod(b - a) * (h - bottom)
        full = np.where(m, np.minimum(t, h) - bottom, 0).sum() * CELL * CELL
        return r, a, b, h, max(0.0, size - full) / 1000, size / 1000

    def cut(r, k):
        one = tight(r)
        if one is None:
            return []
        if k < 2 or one[4] < AIR:
            return [one]
        r, best = one[0], None
        for axis in (0, 1):
            for c in range(r[2 * axis] + 2, r[2 * axis + 1] - 1):
                p, s = list(r), list(r)
                p[2 * axis + 1], s[2 * axis] = c, c
                u, v = tight(tuple(p)), tight(tuple(s))
                size = sum(w[5] for w in (u, v) if w)
                if best is None or size < best[0]:
                    best = size, tuple(p), tuple(s)
        if best is None or one[5] - best[0] < max(0.45 * AIR, 0.08 * one[5]):
            return [one]
        u, v = tight(best[1]), tight(best[2])
        share = [w[4] if w else 0 for w in (u, v)]
        ku = min(k - 1, max(1, round(k * (share[0] + 1) / (sum(share) + 2))))
        return cut(best[1], ku) + cut(best[2], k - ku)
    return [(np.append(a, bottom), np.append(b, h)) for _, a, b, h, _, _ in cut((0, n[0], 0, n[1]), most)]


def as_box(b, lo, hi):
    c = b.c + ((lo + hi) / 2) @ b.m
    return [[round(float(v), 1) for v in c], [round(float(v), 1) for v in np.maximum(hi - lo, 3.0)], round(b.yaw, 2), round(b.pitch, 2)]


def furniture(s, b):
    q, _ = s.around(b)
    if len(q) < 30:
        return None
    out = follow(q, -b.h[2])
    air = 8 * np.prod(b.h) - sum(np.prod(h - l) for l, h in out)
    if air < AIR * 1000 or air < 0.06 * 8 * np.prod(b.h):
        return None
    return [as_box(b, l, h) for l, h in out if (h - l)[:2].min() >= 6 or np.prod(h - l) > 9000]      # no slivers


def rail(s, b, up):
    """Bring a railing to the height one sees (up: also higher). Its ends and its thickness stay."""
    q = s.near(b, 45)[0]
    q = q[(np.abs(q[:, 0]) < b.h[0]) & (np.abs(q[:, 1]) < b.h[1] + 6) & (q[:, 2] < b.h[2] + (26 if up else 4)) & (q[:, 2] > -b.h[2] * 0.2)]
    if len(q) < 20:
        return None
    n = max(1, int(b.h[0] * 2 // 12))
    i = np.clip(((q[:, 0] + b.h[0]) / (2 * b.h[0]) * n).astype(int), 0, n - 1)
    top = np.array([q[i == k, 2].max() if (i == k).any() else np.nan for k in range(n)])
    if np.isnan(top).mean() > 0.4:
        return None
    t = float(np.nanpercentile(top, 85)) + 1.0
    if abs(b.h[2] - t) < 4.0 or t < 0 or t > b.h[2] and np.isnan(top).any():
        return None
    return [as_box(b, -b.h, np.array((b.h[0], b.h[1], t)))]


def leaning(s, group):
    """One side of a stair: the upright boxes of its rail -> one that leans."""
    y = group[0]
    P = (s.P - y.c) @ y.m.T
    x0 = min(((g.c - y.c) @ y.m.T)[0] - g.h[0] for g in group)
    x1 = max(((g.c - y.c) @ y.m.T)[0] + g.h[0] for g in group)
    z0, z1 = min(g.c[2] - g.h[2] for g in group) - y.c[2], max(g.c[2] + g.h[2] for g in group) - y.c[2]
    q = P[(P[:, 0] > x0) & (P[:, 0] < x1) & (np.abs(P[:, 1]) < 9) & (P[:, 2] > z0 - 5) & (P[:, 2] < z1 + 5)]
    first, last = [((g.c - y.c) @ y.m.T) for g in sorted(group, key=lambda g: ((g.c - y.c) @ y.m.T)[0])][::len(group) - 1]
    slope = (last[2] - first[2]) / (last[0] - first[0])
    off = q[:, 2] - slope * q[:, 0]
    mid = first[2] - slope * first[0]
    # hand rail: the highest line with many points; its foot: the side board of the stairs, 24 cm high
    h = np.histogram(off, bins=np.arange(mid - 120, mid + 120, 4.0))
    many = np.nonzero(h[0] > 0.25 * h[0].max())[0]
    top, low = h[1][many[-1] + 1], h[1][many[0]]
    a = math.atan(slope)
    top, low = top + 1, max(low, top - 125)
    T, X, e = (top - low) * math.cos(a), x1 - x0, 22.0
    L = (X - T * math.sin(abs(a))) / math.cos(a)                                # it ends where the rail ends: its corners do not stick out, the two posts do the rest
    print("[FIT]   stair rail: top %.0f low %.0f over the line, slope %.0f" % (top, low, math.degrees(a)))
    at = lambda x, z: [round(float(v), 1) for v in y.c + np.array((x, 0.0, slope * x + z)) @ y.m]
    out = [[at((x0 + x1) / 2, (top + low) / 2), [round(L, 1), round(float(y.h[1] * 2), 1), round(T, 1)], round(y.yaw, 2), round(math.degrees(a), 2)]]
    for x in (x0 + e / 2, x1 - e / 2):
        out.append([at(x, (top + low) / 2), [e, round(float(y.h[1] * 2), 1), round(top - low, 1)], round(y.yaw, 2), 0.0])
    return out


# Pieces without a box: (mesh the box goes to, middles of the parts that make up the piece, options for thing()) or (mesh, box).
SEAT = dict(seat=1)
WHEEL = ((-1105, 281.5, 285, 59.2),)                                            # the slanting strut on each side of the stern wheel
THINGS = {
    "Casino": [("SM_Boat_Casino", [[x, y, 291], [19, 19, 234], 0, 0]) for x in (-775, -545, -325, -110, 105, 315) for y in (-324, 324)]                    # posts of the upper deck
    + [("SM_Boat_Casino", [(-1110, y, 142)], dict(one=1)) for y in (-208, 208)] + [("SM_Boat_Casino", [[x, y, z], [n, 6, 12], 0, t]) for y in (-208, 208) for x, z, n, t in WHEEL]     # what holds the wheel
    + [("SM_Boat_Casino_Games", [(425, 0, 484)], dict(one=1))] + [("SM_Boat_Casino_Games", [(x, 303, 443), (x, 303, 453)], dict(one=1)) for x in (290, 440)]     # helm, shelves
    + [("SM_Boat_Casino_Games", [(x, y, 470)], dict(down=430, **SEAT)) for x, y in ((-697, 245), (-553, 245), (-472, 245), (-328, 245), (-302, -235), (-247, 245), (-158, -235), (-103, 245))]
    + [("SM_Boat_Casino_Games", [(x, 202, 222)], dict(down=163, **SEAT)) for x in (72, 152, 232, 312, 392, 472)]
    + [("SM_Boat_Casino_Games", [(x, -136, 236)], dict(down=163, **SEAT)) for x in (-475, -413, -351, -289)] + [("SM_Boat_Casino_Games", [(-873, 0, 477)], dict(down=430, **SEAT))]
    + [("SM_Boat_Casino_Games", [[x, y, 485], [16, 16, 108], 0, 0]) for x, y in ((435, 85), (435, -85), (572, -160))]                                  # brass stands
    + [("SM_Boat_Casino_Games", [p], dict(one=1)) for p in ((-960, -275, 445), (-860, 275, 445), (-90, -275, 445), (600, -255, 178), (600, 275, 178))],     # flower pots, not the leaves
    "BlackMarket": [("SM_Boat_BlackMarket", b) for b in ([[80, 460, 42], [795, 86, 86], 0, 0], [[502, 460, 42], [50, 66, 66], 0, 0], [[-340, 460, 42], [44, 66, 66], 0, 0],      # floats at the side
                                                         *[[[x, y, z], [n, 22, 26], 90, t] for x in (-270, 190) for y, z, n, t in ((98, 191, 108, 11.3), (203, 196, 108, -6.5), (360, 136, 236, -26.6))],     # their bent arms
                                                         [[615, -195, 380], [28, 28, 80], 0, 0],                                                                  # top of the crane's post
                                                         [[584.4, -269, 358.5], [300, 16, 16], -111.8, 57.4])]                                                   # jib of the crane, without its tip: that is a step
    + [("SM_Boat_BlackMarket", [p], dict(one=1)) for p in ((-50, 290, 88), (-140, 230, 108), (50, 220, 109), (70, 310, 93), (542, -368, 375))]       # crates in the net and at the hook
    + [("SM_Ship_BlackMarket_Interior", [(15, -425, 431)], dict(one=1)), ("SM_Ship_BlackMarket_Interior", [(-660, -75, 173), (-660, -55, 149), (-655, -95, 148)], dict(down=134)),
       ("SM_Ship_BlackMarket_Interior", [(-595, -245, 471)], dict(down=409, **SEAT)), ("SM_Ship_BlackMarket_Interior", [(-475, -355, 181)], dict(down=134, **SEAT))],
    "Mafia": [("SM_Boat_Rich", [(705, 0, 169)], dict(one=1)), ("SM_Boat_Rich", [[75, 0, 770], [18, 18, 220], 0, 0]),                      # capstan, mast
              ("SM_Ship_Rich_Interior", [(-262, -45, 162), (-246, -72, 185), (-257, -42, 179), (-287, -60, 209), (-277, -18, 185)], dict(down=144)),
              ("SM_Ship_Rich_Interior", [(286, -216, 180), (286, -216, 198), (286, -216, 157)], dict(down=144)), ("SM_Ship_Rich_Interior", [(-255, 120, 166)], dict(down=144, one=1)),
              ("SM_Ship_Rich_Interior", [(69, -162, 189)], dict(down=144, **SEAT)), ("SM_Ship_Rich_Interior", [(168, -71, 189)], dict(down=144, **SEAT))],
    "Stoner": [("SM_Boat_Weed", [(663, 0, 99)], dict(one=1)), ("SM_Ship_Weed_Interior", [(605, 0, 96)], dict(down=80, one=1))]
    + [("SM_Ship_Weed_Interior", [(585, y, 99), (585, y, z)], dict(down=80)) for y, z in ((-95, 156), (95, 131))],       # G-299: peace sign, flower pot
    "Club": [("SM_Boat_StripClub_Hull", [[x, -356, 438], [14, 14, 289], 0, 0]) for x in (93, 251)]                                       # brass arch at the gangplank
    + [("SM_Boat_StripClub_Interior", [p], dict(down=614, one=1)) for p in ((135, -175, 636), (-25, -135, 636))]
    + [("SM_Boat_StripClub_Interior", [[40, 170, 634.4], [43, 43, 40.7], 32.6, 0])]                    # turned: who stands up from the sofa behind it needs the room
    + [("SM_Boat_StripClub_Interior", [(-63, y, 341)], dict(down=274, **SEAT)) for y in (-95, 95)]
    + [("SM_Boat_StripClub_Interior", [(495, 30, 667), (474, 30, 705)], dict(down=614)), ("SM_Boat_StripClub_Interior", [(500, -147, 287)], dict(one=1))]
    + [("SM_Boat_StripClub_Interior", [p], dict(one=1)) for p in ((-830, 295, 289), (-388, -112, 289), (735, -235, 289), (320, -300, 630), (320, 300, 630))],
}


# Boxes that nothing here gets right
INSTEAD = {("BlackMarket", 535, -100, 160): [[[535, -95, 146.5], [108, 98, 23], 0, 0]],                  # the hold: its rim, without the lid
           ("Stoner", -225, 85, 402): [[[-249, 85, 388.1], [12, 9.3, 92.2], 0, 0], [[-234.8, 66.9, 374.5], [12.6, 18, 65.1], 0, 0], [[-234, 84.9, 394.7], [18, 18, 105.4], 0, 0],
                                       [[-234.8, 102.9, 374.7], [12.7, 18, 65.3], 0, 0], [[-206.3, 85, 395], [37.4, 12.9, 106], 0, 0]],      # 23 cm lower than it looks: a step to the awning
           ("Stoner", -585, -195, 382): [[[-585, -195, 367.2], [38, 38, 50.4], 0, 0]], ("Stoner", -395, -212, 382): [[[-395, -212, 367.2], [40, 40, 50.4], 0, 0]]}      # G-299: the tubs, not the paper windmills and the flowers
# The stools can not be walked through any more: these ways end in front of them.
ENDS = {"Casino": dict({"slot_%d" % i: (72.0 + 80 * i, 146.0) for i in range(6)}, piano=(-815.0, 0.0), sun_side=(530.0, -200.0))}


def trim(s, b):
    """An upright box that is wider than what one sees of it."""
    q = s.near(b, 45)[0]
    over = ((np.abs(q[:, :2]) < b.h[:2] + 8).all(1) & (q[:, 2] > b.h[2] + 2) & (q[:, 2] < b.h[2] + 40)).sum() > 8      # something goes on above
    q = q[(np.abs(q) < b.h + (6, 6, 6)).all(1)]
    if len(q) < 40:
        return None
    lo, hi = np.maximum(np.percentile(q, 0.5, 0) - 1, -b.h), np.minimum(np.percentile(q, 99.5, 0) + 1, b.h)
    keep = lo < -b.h + 5
    lo[keep] = -b.h[keep]
    keep = hi > b.h - 5
    hi[keep] = b.h[keep]
    lo[2] = -b.h[2]
    hi[2] = b.h[2] if over else hi[2]
    if (hi - lo < 6).any() or np.allclose(lo, -b.h) and np.allclose(hi, b.h):
        return None
    return [as_box(b, lo, hi)]


def fit(ship, dry=False):
    path = os.path.join(C.SRC, ship + ".json")
    d = json.load(open(path, encoding="utf8"))
    was = d.setdefault("before_fit", {m: L[:d["built"].get(m, 0)] for m, L in d["boxes"].items()})
    s = Seen(ship, d)
    for m, L in was.items():
        if "Boarding" in m:
            continue
        B = [C.Box(*b) for b in L]
        out, stairs, n = [], {}, [0, 0, 0, 0]
        for b, raw in zip(B, L):
            w = b.h * 2
            thin = w[1] <= 14.5 or w[0] <= 14.5
            new = INSTEAD.get((ship, *[round(v) for v in raw[0]]))
            if new:
                out += new
                continue
            if b.pitch == 0 and w[1] == 10.0 and w[2] > 150 and 60 < w[0] < 170:
                stairs.setdefault((round(b.yaw) % 180, round(float(b.c @ np.array((-math.sin(math.radians(b.yaw)), math.cos(math.radians(b.yaw)), 0))) / 8)), []).append(b)
                continue
            if b.pitch == 0 and thin and 90 <= w[2] <= 135:
                new = rail(s, b, ship == "Mafia" and b.c[2] < 250)                # its bow has a second hand rail over the bulwark; a higher rail elsewhere is a step to the roof
                n[1] += new is not None
            elif b.pitch == 0 and (any(r in m for r in ROOMS) or 25 < w[:2].min() and w[:2].max() < 150 and w[2] > 35):
                new = furniture(s, b)
                n[0] += new is not None
                if new:
                    print("[FIT]   %s %s -> %s" % (m[8:], raw, new))
            if new is None and b.pitch == 0 and w[2] > 35:
                new = trim(s, b)
                n[3] += new is not None
                if new:
                    print("[FIT]   trim %s %s -> %s" % (m[8:], raw, new[0]))
            elif abs(b.pitch) > 20 and w[2] == 30.0:                                # the ramp of a stair: thinner from below
                new = [as_box(b, np.array((-b.h[0], -b.h[1], b.h[2] - 20.0)), b.h)]
            out += new or [raw]
        for g in stairs.values():
            if len(g) > 1:
                out += leaning(s, g)
                n[2] += 1
            else:
                out += [as_box(g[0], -g[0].h, g[0].h)]
        extra = [t for t in THINGS.get(ship, []) if t[0] == m]
        for t in extra:
            new = [t[1]] if len(t) == 2 else thing(s, t[1], **t[2])
            print("[FIT]   new %s: %s" % (m[8:], new))
            out += new
        print("[FIT] %s %s: %d boxes -> %d; furniture %d, rails %d, stair rails %d, trimmed %d, new things %d" % (ship, m, len(L), len(out), *n, len(extra)))
        d["boxes"][m] = out + d["boxes"][m][d["built"].get(m, 0):]
        d["built"][m] = len(out)
    for name, end in ENDS.get(ship, {}).items():
        d["walks"][name]["pts"][-1] = list(end)
    if not dry:
        with open(path, "w", encoding="utf8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))


def thing(s, spots, down=None, one=0, seat=0):
    """Box(es) round the parts with their middles at these spots. down: they go down to this height; one: a single box; seat: with the back of the chair, if it has one."""
    ids = []
    for p in spots:
        far = np.linalg.norm(s.mid - p, axis=1)
        k = int(np.argmin(np.where(s.body, far, 1e9)))
        if far[k] > 4:
            raise RuntimeError("nothing at %s" % (p,))
        ids.append(k)
    if seat:
        a, b = s.lo[ids[0]] - 7, s.hi[ids[0]] + 7
        ids += np.nonzero((s.lo[:, :2] > a[:2]).all(1) & (s.hi[:, :2] < b[:2]).all(1) & (s.lo[:, 2] > down - 3) & (s.hi[:, 2] < b[2] + 65))[0].tolist()
    V = s.P[np.isin(s.W, ids)]
    yaw = min((np.prod(np.ptp(V[:, :2] @ np.array(((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t)))), 0)) + a * 1e-3, a) for a in range(0, 90, 2) for t in [math.radians(a)])[1]
    z0 = V[:, 2].min() if down is None else down
    mid = np.array((*(V[:, :2].min(0) + V[:, :2].max(0)) / 2, z0))
    b = C.Box(mid, (1, 1, 1), yaw)
    q = (V - b.c) @ b.m.T
    L = [(np.append(q[:, :2].min(0), 0.0), q.max(0))] if one else follow(q, 0.0, 2 if seat else 4)
    return [as_box(b, l, h) for l, h in L]


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in next((a.split(",") for a in args if "=" not in a), ["Casino", "BlackMarket", "Mafia", "Stoner", "Club"]):
        fit(name, "dry=1" in args)
