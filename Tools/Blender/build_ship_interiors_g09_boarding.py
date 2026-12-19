"""
Night ships (G-09): the gangplanks from the dorm pier onto the ships.

  blender --background --factory-startup --python Tools/Blender/build_ship_interiors_g09_boarding.py -- [--tex=512] [Rich Weed ...]

Rich Weed Antique BlackMarket BlackMarketLeft: in the hull's local space (divided by the actor's scale).
Club Casino: the two gangplank actors that already stand on the map (SM_Boat_StripClub_Gangplank, SM_Boat_Gangplank).

A plank is built in its own frame: x across, y = distance from the hull's centre line towards the pier, z up, in metres.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_interiors_g09_common import *

W = 1.24   # over all; 1.12 m free between the rails
TH = 0.030  # boards


def post(a, kind, u, t, z, h=0.95):
    """A rail post standing at (u, t, z); returns the heights of its upper and lower eye."""
    p = Vector((u, t, z))
    if kind == "brass":
        turn(a, [(0.055, 0), (0.055, 0.012), (0.032, 0.022), (0.019, 0.05), (0.017, h * 0.5), (0.023, h * 0.5 + 0.012), (0.017, h * 0.5 + 0.024), (0.017, h - 0.04), (0.026, h - 0.03), (0.026, h)],
             p, "brass", segs=14)
        a.sphere(0.038, p + Z * (h + 0.030), "brass", u=14, v=9)
        return h - 0.03, h * 0.5 + 0.012
    if kind == "bamboo":
        r = a.rng.uniform(0.020, 0.025)
        a.cyl(r, h + 0.06, p + Z * (h + 0.06) / 2, "bamboo", rot=(a.rng.uniform(-0.03, 0.03), a.rng.uniform(-0.03, 0.03), 0), segs=12, r2=r * 0.9, bevel=0.003)
        for k in (0.22, 0.55, 0.86):
            a.cyl(r * 1.12, 0.010, p + Z * h * k, "bamboo_knot", segs=12)
        for k in (h - 0.04, h * 0.5):  # lashings
            for j in (-1, 0, 1):
                a.tube([p + Vector((math.cos(g) * r * 1.22, math.sin(g) * r * 1.22, k + j * 0.013 + 0.006 * math.sin(g))) for g in [2 * PI * i / 9 for i in range(9)]],
                       0.0075, "rope_ship", segs=5, closed=True)
        return h - 0.04, h * 0.5
    if kind == "turned":
        turn(a, [(0.040, 0), (0.040, 0.10), (0.026, 0.13), (0.034, 0.20), (0.040, 0.30), (0.030, 0.42), (0.024, 0.50), (0.034, 0.53), (0.034, 0.60), (0.024, 0.63), (0.026, h - 0.13),
                 (0.038, h - 0.10), (0.038, h - 0.02), (0.020, h)], p, "oak_old", segs=12)
        a.sphere(0.036, p + Z * (h + 0.025), "oak_dark", u=12, v=8)
        return h - 0.06, 0.565
    r = 0.019  # rusty pipe with rings
    a.cyl(r, h, p + Z * h / 2, "pipe_rust", segs=12, bevel=0.002)
    a.cyl(0.05, 0.010, p + Z * 0.005, "iron_ship", segs=12, bevel=0.002)
    for k in (h - 0.03, h * 0.5):
        a.cyl(r * 1.45, 0.05, p + Z * k, "iron_ship", segs=12, bevel=0.004)
        a.tube([p + Vector((0, math.cos(g) * 0.030, k + math.sin(g) * 0.030)) for g in [2 * PI * i / 10 for i in range(10)]], 0.0055, "iron_ship", segs=5, closed=True)
    return h - 0.03, h * 0.5


def hang(p, q, sag, n=9):
    return [p.lerp(q, i / n) - Z * sag * 4 * (i / n) * (1 - i / n) for i in range(n + 1)]


def plank(name, c, seed):
    """c: pier (y, z): lower end | out (y, z): crest on the pier side of the gunwale | inn y: inner end of the crest | grip y: inner
    side of the gunwale | steps [(y from, y to, z)] | floor: ship's deck z | deck: pier deck z | look.
    Returns the asset and its collision hulls, both in the plank's frame."""
    a = Asset(name, seed=seed)
    rng, look = a.rng, c["look"]
    (t0, z0), (t1, z1), t2 = c["pier"], c["out"], c["inn"]
    hw, pier, wild = W / 2, c["deck"], look.get("rough", 1.0)
    A, B, C = Vector((0, t0, z0)), Vector((0, t1, z1)), Vector((0, t2, z1))
    d, L = (B - A).normalized(), (B - A).length
    up = X.cross(d)
    up = up if up.z > 0 else -up
    ax = Vector((0, -1, 0))

    def rot(e, n):  # x across, y along e, z along n
        return Matrix((e.cross(n), e, n)).transposed().to_4x4()

    def boards(p, e, ln, n, cleats):
        R, s, i = rot(e, n), 0.0, 0
        while s < ln - 0.02:
            w = min(rng.uniform(*look.get("board", (0.115, 0.15))), ln - s)
            if ln - s - w < 0.05:
                w = ln - s
            over = rng.uniform(-0.012, 0.012) * wild
            a.box((W - 0.03 + over, w - 0.007, TH), p + e * (s + w / 2) - n * (TH / 2 + rng.uniform(0, 0.0025)) + X * over / 2, rng.choice(look["boards"]),
                  rot=R @ rotm("Z", rng.uniform(-0.6, 0.6) * wild), bevel=0.004, warp=0.0015 * wild, cuts=2)
            for u in (-1, 1):
                with dens(a, 0.5):
                    nail(a, p + e * (s + w / 2) + X * u * (hw - 0.085), n, r=0.0065, mat=look["nail"])
            if cleats and not look.get("carpet") and i % 3 == 1:
                a.box((W - 0.30, 0.034, 0.020), p + e * (s + w / 2) + n * 0.010, look["batten"], rot=R, bevel=0.004)
            s, i = s + w, i + 1

    boards(A, d, L, up, True)
    boards(B, ax, t1 - t2, Z, False)

    # side beams under the boards, thin over the gunwale; hooks, fish plates, bolts
    fall = d.z / abs(d.y)
    for u in (-1, 1):
        o = X * u * (hw - 0.075)
        beam(a, A + o - up * (TH + 0.040) + d * 0.16, B + o - up * (TH + 0.040), 0.055, 0.085, look["beam"], up=up, bevel=0.005)
        beam(a, B + o - Z * (TH + 0.023) - ax * 0.03, C + o - Z * (TH + 0.023), 0.055, 0.045, look["beam"], bevel=0.005)
        s = o + X * u * 0.032
        strap(a, [B + s - ax * 0.22 - Z * (0.22 * fall + 0.07), B + s - Z * 0.055, C + s - Z * 0.055], Z, 0.045, 0.008, look["iron"])
        g = c["grip"]
        strap(a, [B + o - Z * (TH + 0.050) + ax * 0.02, Vector((o.x, g, z1 - TH - 0.052)), Vector((o.x, g - 0.012, z1 - TH - 0.085)), Vector((o.x, g - 0.016, z1 - TH - 0.17)),
                  Vector((o.x, g - 0.004, z1 - TH - 0.20))], X, 0.045, 0.008, look["iron"])
        for q in (B - ax * 0.15 - Z * (0.15 * fall + 0.069), B - ax * 0.03 - Z * (0.03 * fall + 0.057), B + ax * 0.08 - Z * 0.055):
            a.bolt(q + s + X * u * 0.004, look["iron"], normal=X * u, r=0.011)
    k = max(1, round((L - 0.5) / 0.9))
    for i in range(k + 1):
        q = A + d * (0.30 + i * (L - 0.5) / k) - up * (TH + 0.03)
        beam(a, q - X * (hw - 0.10), q + X * (hw - 0.10), 0.05, 0.05, look["beam"], up=up, bevel=0.004)

    # toe: an iron flap that lies on the pier, and two little wheels
    toe = A - d * 0.20
    toe.z = pier + 0.006
    strap(a, [A + up * 0.003 + d * 0.07, A + up * 0.003, toe], X, W - 0.10, 0.007, look["iron"])
    e = (A - toe).normalized()
    for i in range(5):
        a.box((W - 0.22, 0.012, 0.005), (A + up * 0.006).lerp(toe + Z * 0.005, 0.12 + 0.18 * i), look["iron"], rot=rot(e, X.cross(e) if X.cross(e).z > 0 else -X.cross(e)), bevel=0.0015)
    for u in (-1, 1):
        wc = A + d * 0.20 + X * u * (hw - 0.010)
        wc.z = max(pier + 0.052, wc.z - 0.10)
        with at(a, around(X * u, wc)):
            turn(a, [(0.0, -0.016), (0.030, -0.016), (0.052, -0.012), (0.052, 0.012), (0.030, 0.016), (0.014, 0.016), (0.014, 0.024), (0, 0.024)], (0, 0, 0), look["iron"], segs=16)
        beam(a, wc - X * u * 0.026, A + d * 0.20 + X * u * (hw - 0.036) - up * 0.05, 0.03, 0.008, look["iron"], up=X, bevel=0.001)

    # rails
    n = c.get("posts", 2)
    spots = [A + d * (0.24 + i * (L - 0.30) / n) for i in range(n + 1)] + [C - ax * 0.06]
    r = look.get("rope_r", 0.014)
    for u in (-1, 1):
        o, eyes = X * u * (hw - 0.032), []
        for q in spots:
            hi, lo = post(a, look["post"], o.x, q.y, q.z)
            eyes.append((q + o + Z * hi, q + o + Z * lo))
        for p, q in zip(eyes, eyes[1:]):
            for j in (0, 1):
                ln = (p[j] - q[j]).length
                if look["rail"] == "chain" and j == 1 and n < 4:
                    chain(a, hang(p[j], q[j], 0.05 * ln), "chain_ship", ln=0.110, w=0.056, r=0.0075, segs=4)
                else:
                    rope(a, hang(p[j], q[j], (0.045 if j == 0 else 0.03) * ln), r * (1 if j == 0 else 0.8), look["rope"], step=0.075, segs=7)
            if look.get("flags"):
                line = hang(p[0], q[0], 0.045 * (p[0] - q[0]).length, 24)
                m = int((p[0] - q[0]).length / 0.17)
                for j in range(m):
                    i = min(22, max(1, int((j + 0.5) / m * 24)))
                    b0, b1 = line[i - 1], line[i + 1]
                    mid, dd = (b0 + b1) / 2, (b1 - b0).normalized() * 0.058
                    plate(a, [mid - dd - Z * 0.008, mid + dd - Z * 0.008, mid - Z * 0.155 + X * u * rng.uniform(0.005, 0.035)], 0.003,
                          "cloth_" + rng.choice(("red", "yellow", "green", "blue", "cream")), bevel=0)
        e = eyes[0][0]  # loose end at the pier
        rope(a, [e, e + Vector((u * 0.03, 0.03, -0.06)), e + Vector((u * 0.035, 0.035, -0.28)), e + Vector((u * 0.030, 0.030, -0.46))], r, look["rope"], step=0.06, segs=7)
        whip(a, e + Vector((u * 0.030, 0.030, -0.46)), Vector((0, 0, -1)), r)

    # steps down to the ship's deck
    hulls, zf, prev = [], c["floor"], z1
    for ta, tb, zs in c["steps"]:
        wid = ta - tb
        k = max(2, round(wid / 0.13))
        for i in range(k):
            a.box((W - 0.06 + rng.uniform(-0.01, 0.01), wid / k - 0.006, TH), (0, ta - (i + 0.5) * wid / k, zs - TH / 2 - rng.uniform(0, 0.002)), rng.choice(look["boards"]),
                  bevel=0.004, cuts=1, warp=0.001)
        for u in (-1, 1):
            o = u * (hw - 0.085)
            a.box((0.05, wid - 0.02, 0.075), (o, (ta + tb) / 2, zs - TH - 0.0375), look["beam"], bevel=0.005)
            for t in (ta - 0.05, tb + 0.05):
                a.box((0.055, 0.055, zs - TH - zf + 0.02), (o, t, (zs - TH + zf - 0.02) / 2), look["beam"], bevel=0.005)
            for i in (0.25, 0.75):
                nail(a, Vector((o, ta - wid * i, zs)), Z, r=0.0065, mat=look["nail"])
        a.box((W - 0.16, 0.022, prev - zs - 0.05), (0, ta - 0.014, (prev + zs) / 2 - 0.02), look["batten"], bevel=0.003)
        hulls.append(box_hull((0, (ta + tb) / 2, (zs + zf - 0.04) / 2), (W, wid, zs - zf + 0.04)))
        prev = zs
    if c["steps"]:
        ta, tb, zs = c["steps"][-1]
        a.box((W - 0.16, 0.022, max(0.03, zs - zf - 0.05)), (0, tb + 0.030, (zs + zf) / 2 - 0.01), look["batten"], bevel=0.003)

    if look.get("carpet"):  # runner with a gold edge, brass rods on the slope
        path, pr = [A + up * 0.004 + d * 0.10, B + up * 0.004 - d * 0.02, B + Z * 0.005 + ax * 0.02, C + Z * 0.005 - ax * 0.012], C.z
        for ta, tb, zs in c["steps"]:
            path += [Vector((0, ta + 0.002, pr - 0.02)), Vector((0, ta - 0.006, zs + 0.012)), Vector((0, tb + 0.012, zs + 0.005))]
            pr = zs
        way = Path(path)
        k = max(12, round(way.len / 0.09))
        pts = [way.on(way.len * i / k) for i in range(k + 1)]
        for lo, hi, m in ((-0.40, 0.40, "carpet_red"), (-0.445, -0.40, "carpet_trim"), (0.40, 0.445, "carpet_trim")):
            def fn(uu, v, w):
                i = min(k, int(round(v * k)))
                t_ = (pts[min(i + 1, k)] - pts[max(i - 1, 0)]).normalized()
                nn = X.cross(t_)
                nn = nn if nn.z > 0 else -nn
                return pts[i] + X * (lo + (hi - lo) * uu) + nn * 0.007 * w
            shell(a, fn, 6 if m == "carpet_red" else 1, k, m)
        for i in range(int((L - 0.4) / 0.36) + 1):
            pin = A + d * (0.30 + i * 0.36) + up * 0.016
            a.cyl(0.0075, 0.98, pin, "brass", rot=(0, PI / 2, 0), segs=8)
            for u in (-1, 1):
                a.sphere(0.014, pin + X * u * 0.49, "brass", u=8, v=6)

    if c.get("float"):  # a raft of oil drums carries the middle of the long plank
        tm, zw = c["float"]
        zt = (A + d * ((t0 - tm) / abs(d.y))).z
        for u in (-1, 1):
            m = ("drum_blue", "pipe_rust")[u > 0]
            a.cyl(0.285, 0.86, (u * 0.46, tm, zw + 0.10), m, rot=(PI / 2, 0, 0), segs=24, bevel=0.012)
            for k in (-0.28, 0.0, 0.28):
                a.cyl(0.295, 0.025, (u * 0.46, tm + k, zw + 0.10), m, rot=(PI / 2, 0, 0), segs=24, bevel=0.006)
        for t in (tm - 0.30, tm + 0.30):
            a.box((1.50, 0.11, 0.055), (0, t, zw + 0.415), "rough_dark", bevel=0.006, warp=0.004, cuts=2)
            for u in (-1, 1):
                a.box((0.075, 0.075, zt - zw - 0.50), (u * 0.50, t, (zt + zw + 0.34) / 2 - 0.02), "rough_dark", bevel=0.006)
        for u in (-1, 1):
            beam(a, (u * 0.54, tm - 0.30, zw + 0.46), (u * 0.54, tm + 0.30, zt - 0.14), 0.07, 0.022, "rough_board", up=X)
            rope(a, [Vector((u * 0.50 + math.cos(g) * 0.062, tm - 0.30 + math.sin(g) * 0.062, zw + 0.50 + g * 0.004)) for g in [2 * PI * i / 10 for i in range(31)]],
                 0.010, "rope_ship", step=0.05, segs=5)
        beam(a, (-0.50, tm, zt - 0.15), (0.50, tm, zt - 0.15), 0.60, 0.05, "rough_dark")

    if look.get("tarp"):  # a ragged strip of tarp over some boards
        q0 = A + d * (L * 0.42)

        def ft(uu, v, w):
            b_ = 0.010 * math.sin(7 * uu + 3 * v) * math.sin(9 * v + 1)
            side = max(0.0, abs(uu - 0.5) - 0.44) / 0.06
            return q0 + d * (v * 0.9 + 0.05 * math.sin(6 * uu + 2)) + X * (uu - 0.5) * 1.30 + up * (0.007 + abs(b_) + 0.003 * w) - Z * side * 0.10
        shell(a, ft, 16, 12, "tarp_green")

    # collision: slope, crest and rails (the steps came first)
    low = Vector((0, t0 + abs(d.y) * 0.18, pier))
    hulls.append([p + X * u * hw for u in (-1, 1) for p in (low, A, B, B - Z * 0.14, A - Z * 0.14, low - Z * 0.10)])
    hulls.append(box_hull((0, (t1 + t2) / 2, z1 - 0.05), (W, t1 - t2 + 0.02, 0.10)))
    for u in (-1, 1):
        o = X * u * (hw - 0.025)
        for p, q in ((A + d * 0.18, B), (B, C)):
            hulls.append([v + o + X * s * 0.025 + Z * h for s in (-1, 1) for h in (-0.05, 1.0) for v in (p, q)])
    print("[G09] %s: slope %.1f degrees, %.2f m" % (name, math.degrees(math.atan2(z1 - z0, t0 - t1)), L))
    return a, hulls


LOOKS = {
    "Rich": dict(boards=("lacquer", "lacquer_hi"), batten="lacquer_hi", beam="lacquer", nail="brass", iron="brass_old", post="brass", rail="rope", rope="rope_white", rope_r=0.015, carpet=True, rough=0.3),
    "Club": dict(boards=("black_wood",), batten="black_wood", beam="black_wood", nail="brass", iron="brass_old", post="brass", rail="rope", rope="rope_red", rope_r=0.018, carpet=True, rough=0.2),
    "Casino": dict(boards=("teak", "oak_old"), batten="teak", beam="lacquer", nail="brass", iron="brass_old", post="brass", rail="rope", rope="rope_red", rope_r=0.018, carpet=True, rough=0.4),
    "Weed": dict(boards=("drift", "drift", "drift_warm"), batten="drift_warm", beam="drift_warm", nail="nail_rust", iron="iron_ship", post="bamboo", rail="rope", rope="rope_ship", flags=True, rough=1.6, board=(0.10, 0.17)),
    "Antique": dict(boards=("oak_old", "oak_old", "oak_dark"), batten="oak_dark", beam="oak_dark", nail="nail_rust", iron="iron_ship", post="turned", rail="rope", rope="rope_ship", rope_r=0.016),
    "BlackMarket": dict(boards=("rough_board", "rough_dark", "rough_board", "drift"), batten="rough_dark", beam="rough_dark", nail="nail_rust", iron="iron_ship", post="pipe", rail="chain", rope="rope_ship",
                        rough=2.0, board=(0.09, 0.19), tarp=True),
}

# metres of the hull frame (see ship_interiors_g09.json). x: where on the ship; side -1: the pier is on Unreal's -Y
PLANKS = {
    "Rich": dict(name="SM_Ship_Rich_Boarding", x=3.85, scale=2.1, pier=(5.62, 1.69), deck=1.65, out=(2.69, 2.945), inn=2.25, grip=2.23, floor=2.79, steps=[],
                 gate=((3.19, -2.47, -2.31), (4.51, -2.13, -1.97), 2.70, 3.42)),
    "Weed": dict(name="SM_Ship_Weed_Boarding", x=-0.80, scale=1.8, pier=(5.95, 1.21), deck=1.15, out=(2.82, 1.80), inn=2.36, grip=2.37, floor=1.05, steps=[(2.36, 2.06, 1.55), (2.06, 1.76, 1.30)],
                 gate=((-1.46, -2.68, -2.38), (-0.14, -2.68, -2.38), 0.95, 1.65)),
    "Antique": dict(name="SM_Ship_Antique_Boarding", x=3.85, scale=2.0, pier=(5.45, 1.19), deck=1.15, out=(2.78, 2.42), inn=2.02, grip=2.03, floor=1.67, steps=[(2.02, 1.72, 2.16), (1.72, 1.42, 1.91)],
                    gate=((3.19, -2.70, -2.34), (4.51, -2.24, -1.86), 1.50, 2.25)),
    "BlackMarket": dict(name="SM_Ship_BlackMarket_Boarding", x=3.78, scale=1.55, pier=(7.52, 1.21), deck=1.17, out=(0.22, 2.39), inn=-0.42, grip=-0.30, floor=0.89, posts=6, float=(3.1, 0.27),
                        steps=[(-0.42, -0.70, 2.13), (-0.70, -0.98, 1.87), (-0.98, -1.26, 1.61), (-1.26, -1.54, 1.36), (-1.54, -1.82, 1.12)],
                        gate=((3.12, -4.71, -4.26), (4.44, -4.44, -4.00), 0.80, 2.35)),
    "BlackMarketLeft": dict(name="SM_Ship_BlackMarket_BoardingLeft", x=3.78, scale=1.55, side=-1, pier=(7.52, 1.21), deck=1.17, out=(4.80, 2.45), inn=4.22, grip=4.30, floor=0.90,
                            steps=[(4.22, 3.94, 2.19), (3.94, 3.66, 1.93), (3.66, 3.38, 1.67), (3.38, 3.10, 1.41), (3.10, 2.82, 1.15)],
                            gate=((3.12, -0.28, 0.23), (4.44, -0.48, -0.08), 0.80, 2.28)),
    "Club": dict(name="SM_Boat_StripClub_Gangplank", x=1.72, scale=1.0, side=-1, pier=(6.90, 2.17), deck=2.13, out=(3.86, 3.37), inn=3.22, grip=3.28, floor=2.74, steps=[(3.22, 2.86, 3.05)]),
    "Casino": dict(name="SM_Boat_Gangplank", x=8.30, scale=1.0, side=-1, pier=(6.00, 1.23), deck=1.17, out=(3.12, 1.98), inn=2.22, grip=2.28, floor=1.63, steps=[(2.22, 1.90, 1.80)]),
}
RAIL = ((3.23, 2.39), (4.47, 2.085))  # ends of the rich boat's rail, see build_ship_interiors_g09_hulls.py
CLUB_ROLL = -9.12  # the club's plank actor: 150, -450, 244 cm from the hull, rolled


def build(key):
    def go(tex):
        c = PLANKS[key]
        a, hulls = plank(c["name"], dict(c, look=LOOKS[key.replace("Left", "")]), seed=sum(map(ord, key)))
        M = move(c["x"], 0, 0) @ (Matrix.Identity(4) if c.get("side", 1) < 0 else rotm("Z", 180))  # Unreal's +Y is Blender's -y
        if key == "Rich":  # wooden steps from the foredeck down into the well, so that nobody is trapped there
            inv = M.inverted()
            for x0, x1, z0, z1 in ((2.30, 2.56, 2.27, 2.54), (1.60, 1.86, 1.46, 2.00), (1.33, 1.60, 1.46, 1.73)):
                with at(a, inv):
                    for i in (0, 1):
                        a.box((0.125, 0.86, 0.03), (x0 + (i + 0.5) * (x1 - x0) / 2, 0, z1 - 0.015), "lacquer_hi", bevel=0.004)
                    a.box((0.02, 0.80, z1 - z0 - 0.04), (x0 + 0.02, 0, (z0 + z1) / 2 - 0.02), "lacquer", bevel=0.003)
                    for s in (-1, 1):
                        a.box((x1 - x0 - 0.02, 0.035, z1 - z0 - 0.03), ((x0 + x1) / 2, s * 0.40, (z0 + z1) / 2 - 0.015), "lacquer", bevel=0.004)
                        a.cyl(0.010, 0.012, (x0 + 0.02, s * 0.40, z1 + 0.002), "brass", segs=10)
                hulls.append([inv @ p for p in box_hull(((x0 + x1) / 2, 0, (z0 + z1) / 2), (x1 - x0, 0.86, z1 - z0))])
        for v in a.bm.verts:
            v.co = M @ v.co
        hulls = [[M @ Vector(p) for p in h] for h in hulls]
        if c.get("gate"):  # closes the opening in the rail on the side away from the pier
            (xa, a0, a1), (xb, b0, b1), za, zb = c["gate"]
            hulls.append([Vector((x, -y, z)) for x, y in ((xa, a0), (xa, a1), (xb, b0), (xb, b1)) for z in (za, zb)])
        if key == "Rich":  # ropes in that opening
            for z, sag in ((3.02, 0.05), (2.92, 0.04)):
                rope(a, hang(Vector((RAIL[0][0], RAIL[0][1], z)), Vector((RAIL[1][0], RAIL[1][1], z + 0.01)), sag, 12), 0.013, "rope_white", step=0.07, segs=7)
                for q in (Vector((RAIL[0][0], RAIL[0][1], z)), Vector((RAIL[1][0], RAIL[1][1], z + 0.01))):
                    a.sphere(0.022, q, "brass", u=10, v=7)
        off = None
        if key == "Club":
            off = (move(1.50, 4.50, 2.44) @ rotm("X", CLUB_ROLL)).inverted()
        if key == "Casino":  # the actor: 360 cm beside the hull, 124 over it, turned 180 degrees against it; the map script puts it at this x
            off = (move(c["x"], 3.60, 1.24) @ rotm("Z", 180)).inverted()
        ob = export(a, tex or 1024, hulls=hulls, scale=c["scale"], offset=off)
        s = -1 if c.get("side", 1) > 0 else 1
        x, t0, t1, z1 = c["x"], c["pier"][0], c["out"][0], c["out"][1]
        pictures(ob, {"out": ((x - 2.6, s * (t0 + 1.6), z1 + 1.1), (x, s * (t0 + t1) / 2, z1 - 0.3), 30),
                      "in": ((x + 1.9, s * (t1 - 3.2), z1 + 1.1), (x, s * (t1 - 0.3), z1 - 0.4), 30)})
    return go


if __name__ == "__main__":
    run({k: build(k) for k in PLANKS})
