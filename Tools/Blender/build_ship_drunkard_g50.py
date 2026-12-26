"""
G-50: "Drunkard" - leaning old tavern ship: barrels, bottles, antiques, tavern in the aft castle, poop deck. Shared parts: build_ship_mafia_g50.py.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_ship_drunkard_g50.py -- [pictures: all | none | names...] [fast]

Plan (metres in the frame, waterline 0.25, pier top 1.15):
  x -7.8 .. 8.6, half beam 3.2    waist and tavern floor 0.85    ceiling 3.35    poop deck 3.52    fore deck 1.67
  opening x 1.55 .. 3.05 on both sides of the waist, tavern x -7.3 .. -2.4 with its door in the front wall, bar across it (x -5.85 .. -5.15),
  stairs to the poop on the port side (foot x 1.0, top x -2.25), four steps to the fore deck to starboard (foot x 3.3)
Everything over the main deck leans to port: y += LEAN * (z - 0.85), the collision boxes too.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_mafia_g50 import *  # noqa: E402,F403
from build_ship_mafia_g50 import TAU, lerp, shade, table  # noqa: E402

Z, CEIL, UP, FZ = 0.85, 3.35, 3.52, 1.67
GAP = (1.55, 3.05)
LEAN = 0.045
WOOD, WOOD2, TIMBER, RED = lin("#9A6E46", 1.3), lin("#7E5636", 1.3), lin("#4E3222", 1.3), lin("#8E3526", 1.3)
GREEN, OCHRE, BONE, ROPE = lin("#4C6B52", 1.25), lin("#C08A3A", 1.3), lin("#E2D5B4", 1.2), lin("#B49F79", 1.1)
COPPER, TARN = lin("#C77848", 1.3), lin("#B08A45", 1.2)
W = [(-7.3, 2.20), (-4.8, 2.62), (-2.4, 2.70)]
half_w = table(W)


def keg(k, c, r=0.28, h=0.78, tint=WOOD, rot=None, hoop=IRON, tap=False):
    """Cheaper barrel than the one of the kit."""
    m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else Matrix.Identity(3)
    k.lathe([(0, 0.03), (r * 0.80, 0.03), (r * 0.85, 0), (r * 0.97, h * 0.25), (r, h * 0.5), (r * 0.97, h * 0.75), (r * 0.85, h), (r * 0.80, h - 0.03), (0, h - 0.03)], c, DECK, shade(tint, k.r.uniform(0.8, 1.15)), 12, m)
    for z, q in ((0.08, 0.90), (0.32, 0.99), (0.68, 0.99), (0.92, 0.90)):
        k.lathe([(r * q, h * z - 0.022), (r * q + 0.012, h * z - 0.018), (r * q + 0.012, h * z + 0.018), (r * q, h * z + 0.022)], c, STEEL, hoop, 12, m)
    if tap:
        a = At(k, V(c) + m @ V((0, 0, h)), rot=m)
        a.rod([(0, -r * 0.45, -0.03), (0, -r * 0.45, 0.10)], 0.018, BRASS, TARN, 6)
        a.rod([(0, -r * 0.45, 0.08), (0, -r * 0.45 - 0.06, 0.09)], 0.014, BRASS, TARN, 6)
        a.box((0, -r * 0.45 + 0.05, 0.07), (0.07, 0.02, 0.02), BRASS, TARN, bevel=0.004)


def mug(a, c, foam=True, yaw=0.0, s=1.0, rot=None):
    b = a.at(c, yaw) if rot is None else At(a.k, a.p(c), rot=a.R @ rot)
    b.lathe([(0.048 * s, 0), (0.044 * s, 0.06 * s), (0.048 * s, 0.12 * s), (0.040 * s, 0.12 * s), (0.036 * s, 0.09 * s), (0, 0.09 * s)], (0, 0, 0), DECK, WOOD, 9)
    for z in (0.025, 0.095):
        b.lathe([(0.049 * s, z * s - 0.008), (0.050 * s, z * s + 0.008)], (0, 0, 0), BRASS, TARN, 9)
    b.ring((0.055 * s, 0, 0.06 * s), 0.032 * s, 0.008 * s, DECK, WOOD2, 8, 5, axis="y", arc=(-1.5, 1.5))
    if foam:
        for q in range(4):
            b.ball((0.018 * s * math.cos(q * 1.6), 0.018 * s * math.sin(q * 1.6), 0.118 * s), 0.024 * s, FABRIC, BONE, 6)


def candle(a, c, h=0.10, holder=True):
    b = a.at(c)
    if holder:
        b.lathe([(0.055, 0), (0.06, 0.012), (0.02, 0.016), (0.02, 0.03)], (0, 0, 0), BRASS, TARN, 9)
    b.lathe([(0.022, 0.015), (0.018, h), (0.0, h - 0.004)], (0, 0, 0), FABRIC, BONE, 7)
    b.lathe([(0.0, h), (0.010, h + 0.014), (0.0, h + 0.042)], (0, 0, 0), GLOW, lin("#FFB850"), 6)


def gull(k, c, yaw=0.0, s=1.0, cap=True):
    a = At(k, c, yaw)
    for y in (-0.03, 0.03):
        a.pipe([(0.01 * s, y * s, 0), (0, y * s, 0.10 * s)], 0.007 * s, PAINT, OCHRE, 4)
    a.k.sheet_of([[a.p((s * (-0.24 + 0.36 * t), s * w * 0.085 * math.cos(q), s * (0.17 + 0.05 * t + w * 0.08 * math.sin(q)))) for q in [TAU * i / 9 for i in range(10)]] for t, w in ((0, 0.12), (0.2, 0.55), (0.5, 1.0), (0.8, 0.95), (1.0, 0.35))], FABRIC, WHITE_, outward=a.p((-0.06 * s, 0, 0.19 * s)))
    for y in (-1, 1):
        a.k.sheet_of([[a.p((s * x, s * y * w, s * z)) for x, w, z in r_] for r_ in (((0.07, 0.075, 0.24), (-0.06, 0.092, 0.25), (-0.20, 0.06, 0.225), (-0.33, 0.02, 0.18)), ((0.05, 0.085, 0.17), (-0.08, 0.10, 0.16), (-0.20, 0.07, 0.165), (-0.33, 0.02, 0.175)))], FABRIC, lin("#8E9698", 1.2), n=a.R @ V((0, y, 0)))
    a.ball((0.13 * s, 0, 0.31 * s), 0.062 * s, FABRIC, WHITE_, 9)
    a.lathe([(0.022 * s, 0), (0.014 * s, 0.05 * s), (0, 0.075 * s)], (0.18 * s, 0, 0.30 * s), PAINT, OCHRE, 6, rot=(0, math.pi / 2 + 0.15, 0))
    for y in (-1, 1):
        a.ball((0.165 * s, y * 0.040 * s, 0.33 * s), 0.013 * s, PAINT, LACQ, 5)
    if cap:
        a.lathe([(0.052 * s, 0), (0.075 * s, 0.025 * s), (0.07 * s, 0.04 * s), (0, 0.045 * s)], (0.125 * s, 0.012 * s, 0.355 * s), FABRIC, lin("#24405E", 1.3), 9, rot=(0.25, 0.1, 0))


WHITE_ = lin("#EDEAE0", 1.2)


def amphora(k, c, h=0.6, tint=lin("#B8683A", 1.3), rot=None):
    m = Euler(rot, "XYZ").to_matrix() if rot else Matrix.Identity(3)
    a = At(k, c, rot=m)
    a.lathe([(0, 0), (0.05 * h, 0), (0.12 * h, 0.12 * h), (0.24 * h, 0.40 * h), (0.25 * h, 0.55 * h), (0.16 * h, 0.72 * h), (0.075 * h, 0.80 * h), (0.075 * h, 0.94 * h), (0.11 * h, 1.0 * h), (0.07 * h, 1.0 * h), (0.05 * h, 0.9 * h)], (0, 0, 0), STEEL, tint, 12)
    a.lathe([(0.252 * h, 0.46 * h), (0.254 * h, 0.52 * h)], (0, 0, 0), PAINT, BONE, 12)
    for s in (-1, 1):
        a.pipe([(s * 0.08 * h, 0, 0.92 * h), (s * 0.19 * h, 0, 0.90 * h), (s * 0.20 * h, 0, 0.72 * h)], 0.022 * h, STEEL, tint, 5)


def chest(k, c, yaw=0.0, open_=True, s=1.0):
    a = At(k, c, yaw)
    a.box((0, 0, 0.17 * s), (0.42 * s, 0.70 * s, 0.34 * s), DECK, WOOD2, bevel=0.01)
    for y in (-0.30, 0, 0.30):
        a.box((0, y * s, 0.17 * s), (0.44 * s, 0.05 * s, 0.35 * s), BRASS, TARN, bevel=0.004)
    b = At(k, a.p((-0.21 * s, 0, 0.35 * s)), rot=a.R @ Matrix.Rotation(-1.25 if open_ else 0, 3, "Y"))
    P = [(0.21 * s + 0.215 * s * math.cos(q), 0.17 * s * math.sin(q)) for q in [math.pi * i / 6 for i in range(7)]]
    k.sheet_of([[b.p((x, y, z)) for x, z in P] for y in (-0.35 * s, 0.35 * s)], DECK, WOOD2, n=b.R @ V((0, 0, 1)), two=True, smooth=False)
    for y in (-0.35 * s, 0.35 * s):
        b.flat([(x, y, z) for x, z in P], DECK, shade(WOOD2, 0.8), (0, y, 0))
    for y in (-0.30, 0, 0.30):
        k.sheet_of([[b.p((0.21 * s + (x - 0.21 * s) * 1.03, y * s + d, z * 1.03)) for x, z in P] for d in (-0.025 * s, 0.025 * s)], BRASS, TARN, n=b.R @ V((0, 0, 1)), two=True)
    if open_:
        for q in range(22):
            w, rr = q * 2.4, 0.03 * math.sqrt(q)
            a.lathe([(0.030, 0), (0.030, 0.008), (0, 0.008)], (rr * math.cos(w) * 0.95 * s, rr * math.sin(w) * 1.7 * s, (0.40 - 0.35 * rr) * s), BRASS, GOLD, 7, rot=(0.5 * math.sin(q * 7.0), 0.5 * math.cos(q * 5.0), 0))
        a.ball((0.06 * s, 0.18 * s, 0.40 * s), 0.035, GLASS, lin("#C02040", 1.4), 7)
        a.ball((0.02 * s, -0.18 * s, 0.40 * s), 0.032, GLASS, lin("#20A060", 1.4), 7)
        a.lathe([(0.055, 0), (0.05, 0.05), (0.065, 0.10)], (-0.06 * s, 0.05 * s, 0.38 * s), BRASS, GOLD, 10, rot=(0.3, 0.2, 0))


def net(k, a, b, c, d, nu, nv, tint=lin("#8E8460", 1.1), sag=0.1, t=0.006):
    """Fishing net between four corners."""
    a, b, c, d = V(a), V(b), V(c), V(d)
    at = lambda u, v: a.lerp(b, u).lerp(d.lerp(c, u), v) - V((0, 0, sag * 4 * u * (1 - u) * (1 - v * 0.5)))
    for i in range(nu + 1):
        k.pipe([at(i / nu, j / nv) for j in range(nv + 1)], t, FABRIC, tint, 3)
    for j in range(nv + 1):
        k.pipe([at(i / nu, j / nv) for i in range(nu + 1)], t, FABRIC, tint, 3)


def old_rail(k, pts, h=1.0, every=0.42, seed=1, col=True, low=None):
    """Turned balusters, some crooked, some lost and mended with rope. low(p): height of the foot over the point."""
    r = random.Random(seed)
    P = [V(p) for p in pts]
    for a, b in zip(P, P[1:]):
        d = b - a
        n = max(1, round(d.length / every))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            q = r.random()
            hh = h
            if i in (0, n):
                k.box(p + V((0, 0, hh / 2 + 0.03)), (0.10, 0.10, hh + 0.06), VARNISH, TIMBER, bevel=0.014)
                k.ball(p + V((0, 0, hh + 0.10)), 0.055, VARNISH, RED, 7)
            elif q < 0.12:
                e = d.normalized() * d.length / n * 0.8
                k.rope([p - e + V((0, 0, 0.12)), p + e + V((0, 0, hh - 0.08))], 0.011, ROPE)
                k.rope([p + e + V((0, 0, 0.12)), p - e + V((0, 0, hh - 0.08))], 0.011, ROPE)
            else:
                m = Euler((r.uniform(-0.05, 0.05), r.uniform(-0.07, 0.07), 0), "XYZ").to_matrix()
                k.lathe([(0.042, 0), (0.042, hh * 0.08), (0.02, hh * 0.13), (0.048, hh * 0.36), (0.02, hh * 0.64), (0.036, hh * 0.82), (0.03, hh)], p, VARNISH, shade(WOOD2, r.uniform(0.75, 1.25)), 7, m)
        strip(k, [a + V((0, 0, h - 0.01)), b + V((0, 0, h - 0.01))], 0.11, 0.065, VARNISH, TIMBER)
        if col:
            k.solid((a + b) / 2 + V((0, 0, (h + 0.1) / 2)), (d.length + 0.06, 0.14, h + 0.1), math.atan2(d.y, d.x))


# ================================================================ hull
def hull(h):
    st = [(-7.6, [(0, .30), (1.4, .35), (2.0, .55), (2.30, .9), (2.46, 1.4), (2.50, 1.95)]),
          (-4.0, [(0, 0), (2.0, .03), (2.8, .25), (3.05, .6), (3.12, .95), (3.02, 1.55)]),
          (0.0, [(0, 0), (2.2, .02), (2.92, .22), (3.12, .55), (3.17, .9), (3.10, 1.35)]),
          (3.4, [(0, 0), (1.9, .04), (2.55, .25), (2.85, .55), (2.95, .92), (2.95, 1.45)]),
          (5.6, [(0, .04), (1.1, .1), (1.7, .3), (2.1, .65), (2.35, 1.1), (2.45, 2.05)]),
          (7.2, [(0, .2), (.3, .3), (.7, .55), (1.0, .9), (1.3, 1.4), (1.5, 2.40)]),
          (8.0, [(0, .5), (.03, .6), (.06, .85), (.09, 1.2), (.13, 1.7), (.2, 2.75)])]
    s2 = lambda z, k=0.10: (lambda x: z + k * max(0, x - 2.5) ** 1.15 * 0.55 + 0.012 * max(0, -3 - x) ** 1.4)
    bands = [(0.34, PAINT, GREEN), (0.40, PAINT, BONE), (s2(0.80), PAINT, WOOD2), (s2(1.02), PAINT, RED), (9, PAINT, WOOD)]
    rows = shell(h, st, bands, Z, [GAP], (DECK, WOOD), cols=6, bulge=0.20, cap=(0.20, 0.07, VARNISH, TIMBER))
    edge = outline(rows, Z)
    inset = [(x, y - 0.09) for x, y in edge]
    h.deck(inset, -7.7, 4.36, Z, DECK, lin("#A9764C", 1.35))
    h.deck([(x, y + 0.03) for x, y in edge], GAP[0], GAP[1], Z + 0.004, DECK, lin("#8A5C3A", 1.3))
    h.deck_solid(inset, -7.6, 4.4, Z)
    ym = min(y for x, y in edge if GAP[0] - 0.01 <= x <= GAP[1] + 0.01)
    h.floor_solid(*GAP, -ym, ym, Z)
    for s in (1, -1):
        h.wall_solid([(x, s * (y - 0.02)) for x, y in edge if x < 4.6], Z - 0.2, Z + 1.12, 0.14, [GAP])
        h.wall_solid([(x, s * (y - 0.05)) for x, y in outline(rows, FZ + 0.2) if x > 4.2], FZ - 0.9, FZ + 1.10, 0.14)
    # fore deck and its bulkhead
    fe = [(x, y - 0.09) for x, y in outline(rows, FZ)]
    h.deck(fe, 4.30, 7.85, FZ, DECK, lin("#A9764C", 1.35), thick=0.06)
    h.deck_solid(fe, 4.30, 7.7, FZ)
    w0 = table(edge)(4.3) - 0.10
    h.grid((4.32, -w0, Z), (0, 2 * w0, 0), (0, 0, FZ - Z - 0.05), DECK, WOOD2, (-1, 0, 0), 0.4)
    h.box((4.30, 0, FZ - 0.05), (0.12, 2 * w0 + 0.1, 0.13), VARNISH, TIMBER, bevel=0.02)
    h.solid((4.38, 0, (Z + FZ) / 2), (0.16, 2 * w0, FZ - Z - 0.02))
    for s in (1, -1):
        h.box((4.28, s * (w0 - 0.06), (Z + FZ) / 2), (0.14, 0.14, FZ - Z), VARNISH, TIMBER, bevel=0.02)
    top = outline(rows, 9)
    ty = table(top)
    rz = lambda x: next((lerp(a[-1].z, b[-1].z, (x - a[0].x) / (b[0].x - a[0].x)) for a, b in zip(rows, rows[1:]) if a[0].x <= x <= b[0].x), 1.4)
    r = h.r
    for s in (1, -1):
        for z, w, hh, t in ((s2(0.78), 0.10, 0.09, TIMBER), (s2(1.00), 0.07, 0.05, OCHRE)):
            P = []
            for row in rows:
                x = row[0].x
                if x < 7.7:
                    y = next((lerp(a.y, b.y, (z(x) - a.z) / max(b.z - a.z, 1e-9)) for a, b in zip(row, row[1:]) if a.z <= z(x) <= b.z), row[-1].y)
                    P.append((x, s * (y + 0.015), z(x)))
            cut = [[p for p in P if p[0] <= GAP[0] + 0.01], [p for p in P if p[0] >= GAP[1] - 0.01]] if hh < 0.06 else [P]
            for c in cut:
                strip(h, c, w, hh, VARNISH, t)
        # balusters on the bulwark
        for x0, x1, base in ((-2.2, GAP[0] - 0.08, Z), (GAP[1] + 0.08, 4.25, Z), (4.35, 7.75, FZ)):
            n = max(2, round((x1 - x0) / 0.40))
            t = [V((lerp(x0, x1, i / n), s * (ty(lerp(x0, x1, i / n)) - 0.05), 0)) for i in range(n + 1)]
            for i, p in enumerate(t):
                z0, z1 = rz(p.x) + 0.04, max(rz(p.x) + 0.12, base + 1.05)
                if i in (0, n):
                    h.box((p.x, p.y, (z0 + z1) / 2 + 0.02), (0.11, 0.11, z1 - z0 + 0.10), VARNISH, TIMBER, bevel=0.015)
                    h.ball((p.x, p.y, z1 + 0.11), 0.06, VARNISH, RED, 7)
                elif r.random() > 0.08:
                    q = z1 - z0
                    h.lathe([(0.04, 0), (0.02, q * 0.16), (0.048, q * 0.42), (0.02, q * 0.74), (0.034, q)], (p.x, p.y, z0), VARNISH, shade(WOOD2, r.uniform(0.75, 1.25)), 7, (r.uniform(-0.06, 0.06), r.uniform(-0.08, 0.08), 0))
            strip(h, [V((p.x, p.y, max(rz(p.x) + 0.12, base + 1.05) - 0.01)) for p in t], 0.12, 0.065, VARNISH, TIMBER)
        # boards nailed over leaks
        for x, z, a, L in ((-5.8, 0.62, 0.14, 0.9), (-5.7, 0.78, -0.20, 0.75), (-1.3, 0.60, -0.10, 1.0), (3.7, 0.72, 0.22, 0.8), (0.4, 0.70, 0.30, 0.6)):
            if s < 0 or x in (-1.3, 3.7, -5.8):
                p, rt, u, n = on_hull(rows, x, z, s)
                R = Matrix((rt, u, n)).transposed() @ Matrix.Rotation(a, 3, "Z")
                h.box(p + n * 0.02, (L, 0.15, 0.035), DECK, shade(BONE, r.uniform(0.6, 0.8)), rot=R, bevel=0.006)
                for q in (-0.42, 0.42):
                    for w in (-0.04, 0.04):
                        h.ball(p + n * 0.04 + R @ V((q * L, w, 0)), 0.013, STEEL, IRON, 5)
        for x in (-6.6, -5.0, -3.4):
            porthole(h, *on_hull(rows, x, 1.18, s), size=0.12, metal=TARN, lit="#FFC060" if x == -5.0 else None)
        for m, ch in enumerate("SARHOŞ MARTI"):
            if ch != " ":
                x = 5.30 + (m - 5.5) * 0.185 * (1 if s < 0 else -1)
                p, rt, u, n = on_hull(rows, x, 1.42 + 0.03 * (x - 5.3) + 0.025 * math.sin(m * 1.7), s)
                q = Matrix.Rotation(0.18 * math.sin(m * 2.6 + 0.4), 3, n)
                h.text(ch, 0.25, p + n * 0.004, q @ rt, q @ u, n, 0.02, PAINT, BONE, 0.008)
        for x in (-6.3, -2.6, 1.0, 3.6):                             # rope fenders
            y = ty(x) + 0.13
            h.lathe([(0, 0), (0.07, 0.02), (0.10, 0.10), (0.10, 0.36), (0.06, 0.45), (0, 0.47)], (x, s * y, 0.55), FABRIC, ROPE, 9)
            h.rope([(x, s * y, 1.0), (x, s * (ty(x) + 0.03), rz(x) + 0.06)], 0.012)
        p, rt, u, n = on_hull(rows, 6.95, 1.30, s)                   # anchor
        a = At(h, p + n * 0.06, rot=Matrix((rt, u, n)).transposed() @ Matrix.Rotation(0.12 * s, 3, "Z"))
        a.rod([(0, 0.36, 0), (0, -0.28, 0)], 0.032, STEEL, IRON, 7)
        a.rod([(-0.17, 0.22, 0.03), (0.17, 0.22, 0.03)], 0.026, DECK, WOOD2, 6)
        a.pipe([(-0.26, -0.03, 0.03), (-0.19, -0.21, 0.03), (0, -0.30, 0.03), (0.19, -0.21, 0.03), (0.26, -0.03, 0.03)], 0.030, STEEL, IRON, 7, caps=True)
        a.ring((0, 0.41, 0), 0.06, 0.014, STEEL, IRON, 10, 5)
    h.pipe([(6.9, 0, 0.10), (7.7, 0, 0.28), (8.02, 0, 0.60), (8.08, 0, 1.5), (8.12, 0, 2.85)], 0.08, VARNISH, TIMBER, 8, caps=True)
    h.pipe([(6.9, 0, 2.05), (7.6, 0, 2.62), (8.55, 0, 3.41)], 0.10, VARNISH, WOOD2, 9, caps=True, r2=0.06)               # bowsprit
    for x in (7.3, 7.8):
        z = 2.05 + (x - 6.9) * 0.82
        At(h, (x, 0, z), rot=Matrix.Rotation(-0.69, 3, "Y")).ring((0, 0, 0), 0.115, 0.018, FABRIC, ROPE, 10, 5, axis="x")
    # figurehead: golden fish with a bottle
    a = At(h, (8.22, 0, 1.78), rot=Matrix.Rotation(-0.75, 3, "Y"))
    k = h
    k.sheet_of([[a.p((-0.36 + 0.72 * t, 0.12 * w * math.cos(q), 0.17 * w * math.sin(q))) for q in [TAU * i / 10 for i in range(11)]] for t, w in ((0, 0.15), (0.12, 0.35), (0.35, 0.85), (0.62, 1.0), (0.85, 0.75), (1.0, 0.30))], BRASS, GOLD, outward=a.p((0, 0, 0)))
    for y in (-1, 1):
        a.flat([(-0.32, 0.01 * y, 0), (-0.52, 0.02 * y, 0.17), (-0.46, 0.02 * y, 0), (-0.52, 0.02 * y, -0.17)], BRASS, shade(GOLD, 0.85), (0, y, 0))
        a.flat([(-0.10, 0.02 * y, 0.14), (0.14, 0.02 * y, 0.15), (0.0, 0.02 * y, 0.28)], BRASS, shade(GOLD, 0.85), (0, y, 0))
        a.ball((0.24, 0.085 * y, 0.055), 0.030, PAINT, BONE, 8)
        a.ball((0.255, 0.108 * y, 0.055), 0.014, PAINT, LACQ, 6)
    k.bottle(a.p((0.42, 0, -0.03)), 0.26, BOTTLES[0], 0.045, rot=a.R @ Matrix.Rotation(-1.45, 3, "Y"), label=PAPER)
    # stern: name and a carved board
    h.text("SARHOŞ MARTI", 0.32, (-7.83, 0, 1.38), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.04, PAINT, lin("#E0AE48", 1.3), 0.010)
    h.text("LİMAN: UNUTTUM", 0.13, (-7.83, 0, 1.08), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.03, PAINT, BONE, 0.004)
    h.box((-7.72, 0, 0.62), (0.10, 0.10, 1.0), VARNISH, TIMBER, bevel=0.02)
    return rows


def castle(h):
    wood, inn = (DECK, WOOD), (DECK, lin("#A87A50", 1.3))
    fr = (VARNISH, TIMBER)
    kw = dict(inner=inn, frame=fr)
    neg = lambda p: (p[0], -p[1])
    wz = (Z + 0.95, Z + 1.85)
    for a, b, wins in ((W[0], W[1], (0.75, 1.75)), (W[1], W[2], (0.70, 1.70))):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        h.wall_panel(a, b, Z, CEIL, 0.10, *wood, windows=[(*wins, *wz, "glass")], **kw)
        h.wall_panel(neg(b), neg(a), Z, CEIL, 0.10, *wood, windows=[(L - wins[1], L - wins[0], *wz, "glass")], **kw)
    h.wall_panel((-2.4, 2.70), (-2.4, -2.70), Z, CEIL, 0.10, *wood, doors=[(2.95, 4.25, Z + 2.22)], windows=[(0.55, 1.35, *wz, "glass"), (4.55, 5.05, *wz, "glass")], **kw)
    h.wall_panel((-7.3, -2.20), (-7.3, 2.20), Z, CEIL, 0.10, *wood, windows=[(0.35, 1.25, Z + 1.10, Z + 2.05, "glass"), (1.60, 2.80, Z + 1.10, Z + 2.15, "glass"), (3.15, 4.05, Z + 1.10, Z + 2.05, "glass")], **kw)
    r = random.Random(4)
    for s in (1, -1):
        for x, y in W:
            h.box((x, s * (y + 0.01), (Z + CEIL) / 2), (0.20, 0.20, CEIL - Z), VARNISH, TIMBER, bevel=0.03)
        for a, b in zip(W, W[1:]):
            ang, L = math.atan2(b[1] - a[1], b[0] - a[0]), math.hypot(b[0] - a[0], b[1] - a[1])
            m = V(((a[0] + b[0]) / 2, s * ((a[1] + b[1]) / 2), 0))
            q = At(h, m, math.degrees(s * ang) + (0 if s > 0 else 180))
            for z in (Z + 0.72, CEIL - 0.42):
                q.box((0, 0.065, z), (L, 0.06, 0.10), VARNISH, TIMBER, bevel=0.014)
            f = 1 if s > 0 else -1
            for sx in (-1, 1):                                     # shutters, hanging askew
                sh = q.at(((-0.03 if a[0] < -5 else 0.0) * f + sx * 0.76, 0.085, Z + 1.40))
                sh = At(h, sh.c, rot=sh.R @ Matrix.Rotation(r.uniform(-0.07, 0.07) if r.random() < 0.7 else 0.16, 3, "Y"))
                sh.box((0, 0, 0), (0.42, 0.035, 0.98), PAINT, GREEN, bevel=0.008)
                for z in range(5):
                    sh.box((0, 0.025, -0.36 + 0.18 * z), (0.32, 0.02, 0.10), PAINT, shade(GREEN, r.uniform(0.8, 1.2)), rot=(0.3, 0, 0), bevel=0)
            for d in (-1, 1):                                      # diagonal timbers
                q.box((d * (L / 2 - 0.26), 0.055, Z + 0.36), (0.09, 0.04, 0.78), VARNISH, TIMBER, rot=(0, d * 0.62, 0), bevel=0.01)
    # stern gallery: carved frame, arches, sills
    a = At(h, (-7.36, 0, Z), 180)
    for z, w_, t in ((0.98, 4.35, 0.13), (2.24, 4.35, 0.11)):
        a.box((0.06, 0, z), (0.16, w_, t), VARNISH, RED, bevel=0.03)
        a.box((0.10, 0, z + t / 2 + 0.02), (0.16, w_ + 0.04, 0.035), BRASS, TARN, bevel=0.01)
    for y in (-1.98, -0.78, 0.78, 1.98):
        a.lathe([(0.10, 0), (0.10, 0.06), (0.06, 0.10), (0.085, 0.30), (0.05, 0.75), (0.09, 1.05), (0.10, 1.14)], (0.08, y, 1.05), VARNISH, OCHRE, 9)
        a.ball((0.14, y, 2.42), 0.10, BRASS, GOLD, 9)
    for y in (-1.38, 0, 1.38):
        a.box((0.06, y, 0.72), (0.05, 0.86, 0.34), PAINT, RED, bevel=0.016)
        a.lathe([(0, 0.05), (0.06, 0.045), (0.12, 0.012), (0.13, 0)], (0.08, y, 0.72), BRASS, GOLD, 10, rot=(0, math.pi / 2, 0))
    # sign over the door
    s_ = At(h, (-2.28, -0.92, Z + 2.36), rot=Matrix.Rotation(0.05, 3, "X"))
    s_.box((0, 0, 0), (0.05, 1.45, 0.20), DECK, RED, bevel=0.012)
    s_.text("MEYHANE", 0.18, (0.028, 0, 0), PAINT, BONE, right=(0, 1, 0), thick=0.006)
    # poop deck
    half = [(-7.55, 2.36), (-4.8, 2.76), (-2.25, 2.84)]
    h.deck(half, -7.55, -2.25, UP, DECK, lin("#A9764C", 1.35), thick=UP - CEIL, under=(DECK, lin("#8A6242", 1.3)))
    h.deck_solid(half, -7.55, -2.25, UP, 0.16)
    e = [(x, y, UP - 0.16) for x, y in half]
    loop = e + [(x, -y, z) for x, y, z in e[::-1]]
    for p, q in zip(loop, loop[1:] + loop[:1]):
        strip(h, [p, q], 0.10, 0.175, VARNISH, TIMBER)
        strip(h, [(p[0], p[1], p[2] + 0.05), (q[0], q[1], q[2] + 0.05)], 0.13, 0.05, VARNISH, OCHRE)
    for x in (-6.3, -5.2, -4.1, -3.0):
        h.box((x, 0, CEIL - 0.07), (0.17, 2 * half_w(x) - 0.08, 0.14), VARNISH, TIMBER, skip="Z", bevel=0.02)
        for s in (1, -1):
            h.box((x, s * (half_w(x) - 0.24), CEIL - 0.30), (0.12, 0.10, 0.62), VARNISH, TIMBER, rot=(s * 0.85, 0, 0), bevel=0.02)
    rp = [(-2.36, 1.45, UP), (-2.36, -2.74, UP), (-4.8, -2.66, UP), (-7.45, -2.26, UP), (-7.45, 2.26, UP), (-4.8, 2.66, UP), (-2.36, 2.74, UP)]
    old_rail(h, rp, 1.0, 0.44, 7)
    # stairs
    kw = dict(post=(0.06, VARNISH, TIMBER), top=(0.06, VARNISH, TIMBER), bars=1, every=0.85, bar_r=0.016)
    h.stairs((1.0, 2.10, Z), 180, 1.14, UP - Z, 3.25, DECK, WOOD, (VARNISH, TIMBER), rail_kw=kw)
    h.stairs((3.28, -1.35, Z), 0, 1.24, FZ - Z, 1.02, DECK, WOOD, (VARNISH, TIMBER), rails=())
    # door, open outwards against the wall
    d = At(h, (-2.30, -2.16, Z), rot=Matrix.Rotation(-0.035, 3, "X"))
    d = At(h, (-2.29, 0.36, Z), rot=Matrix.Rotation(0.03, 3, "X"))
    for q in range(5):
        d.box((0, -0.46 + 0.23 * q, 1.08), (0.05, 0.215, 2.10 - 0.03 * (q % 2)), DECK, shade(RED, r.uniform(0.75, 1.1)), bevel=0.01)
    for z in (0.40, 1.65):
        d.box((0.035, 0, z), (0.03, 1.10, 0.09), STEEL, IRON, bevel=0.006)
    d.ring((0.05, 0.40, 1.02), 0.07, 0.013, BRASS, TARN, 10, 5, axis="x")
    d.ring((0.04, 0, 1.30), 0.15, 0.025, BRASS, TARN, 14, 6, axis="x")
    d.disc((0.035, 0, 1.30), 0.14, 0.14, GLASS, (0.35, 0.25, 0.10), n=(1, 0, 0), seg=14)


def rig(h):
    """Mast with a furled sail and a barrel for a lookout, shrouds."""
    m = V((0.15, 0.55, 0))
    h.lathe([(0.23, Z), (0.23, Z + 0.10), (0.18, Z + 0.14), (0.165, 3.4), (0.14, 5.6), (0.11, 7.9), (0.13, 7.95), (0, 8.05)], m, VARNISH, WOOD2, 12)
    for z in (1.6, 2.6, 4.2, 5.0, 6.7):
        h.lathe([(0.175 - 0.012 * (z - 1.6), z - 0.05), (0.20 - 0.012 * (z - 1.6), z - 0.03), (0.20 - 0.012 * (z - 1.6), z + 0.03), (0.175 - 0.012 * (z - 1.6), z + 0.05)], m, FABRIC, ROPE, 10)
    h.solid(m + V((0, 0, 3.5)), (0.40, 0.40, 5.4))
    # yard, rolled sail, loose corner
    y0, y1, z = -2.35, 2.35, 5.95
    h.pipe([(m.x + 0.2, m.y + y0, z - 0.12), (m.x + 0.2, m.y + y1, z + 0.18)], 0.065, VARNISH, TIMBER, 8, caps=True)
    n = 16
    rows = []
    for j in range(n + 1):
        t = j / n
        rr = 0.15 + 0.05 * abs(math.sin(t * math.pi * 5)) + 0.02 * math.sin(j * 2.3)
        c = V((m.x + 0.24, m.y + lerp(y0 + 0.15, y1 - 0.15, t), z - 0.24 + 0.30 * t))
        rows.append([c + V((rr * math.cos(q), 0, rr * 0.9 * math.sin(q))) for q in [TAU * i / 9 for i in range(10)]])
    h.sheet_of(rows, FABRIC, BONE, outward=(m.x + 0.24, m.y, z - 0.10))
    for q, s in ((rows[0], -1), (rows[-1], 1)):
        h.poly(q[:-1], FABRIC, shade(BONE, 0.8), (0, s, 0))
    for j in range(1, 6):
        t = j / 6 + 0.02
        At(h, (m.x + 0.23, m.y + lerp(y0 + 0.15, y1 - 0.15, t), z - 0.18 + 0.30 * t)).ring((0, 0, 0), 0.20, 0.014, FABRIC, ROPE, 9, 4, axis="y")
    h.sheet_of([[(m.x + 0.30 + 0.10 * v, m.y - 0.6 - 0.9 * u * (1 - 0.5 * v), z - 0.36 - 0.75 * v + 0.05 * math.sin(6 * u + 3 * v)) for u in [i / 5 for i in range(6)]] for v in (0, 0.35, 0.7, 1)], FABRIC, BONE, n=(1, 0, 0), two=True)
    h.box((m.x + 0.40, m.y - 1.0, z - 0.75), (0.012, 0.24, 0.22), FABRIC, RED, rot=(0.2, 0.1, 0), bevel=0)
    # lookout barrel
    c = V((m.x, m.y, 6.95))
    h.lathe([(0, 0), (0.34, 0), (0.40, 0.25), (0.42, 0.45), (0.40, 0.68), (0.37, 0.68), (0.36, 0.1), (0, 0.1)], c, DECK, WOOD, 14)
    for q in (0.08, 0.60):
        h.lathe([(0.37 if q < 0.3 else 0.405, q - 0.025), (0.385 if q < 0.3 else 0.42, q), (0.37 if q < 0.3 else 0.41, q + 0.025)], c, STEEL, IRON, 14)
    gull(h, c + V((0.36, -0.08, 0.68)), -40, 1.3)
    # shrouds with ladders
    for s, x0 in ((1, -0.55), (-1, -0.55)):
        t0 = V((m.x, m.y + s * 0.12, 6.75))
        feet = [V((x0 + 0.5 * i, s * 3.02, 1.42)) for i in range(4)]
        for f in feet:
            h.pipe([f, t0], 0.014, FABRIC, ROPE, 4)
            h.ball(f + (t0 - f) * 0.03, 0.045, VARNISH, TIMBER, 6)
        for i in range(1, 11):
            t = 0.05 + i * 0.072
            h.pipe([f.lerp(t0, t) for f in feet], 0.009, FABRIC, ROPE, 3)
    h.pipe([V((m.x, m.y, 7.7)), V((8.5, 0, 3.42))], 0.016, FABRIC, ROPE, 4)


def outside(h):
    # hatch in the waist, capstan on the fore deck, bell
    a = At(h, (6.05, 0, FZ))
    a.lathe([(0.26, 0), (0.26, 0.06), (0.15, 0.10), (0.13, 0.42), (0.22, 0.50), (0.24, 0.62), (0, 0.66)], (0, 0, 0), VARNISH, TIMBER, 12)
    for i in range(6):
        w = TAU * i / 6 + 0.2
        a.box((0.15 * math.cos(w), 0.15 * math.sin(w), 0.27), (0.05, 0.06, 0.32), VARNISH, OCHRE, rot=(0, 0, w), bevel=0.01)
        if i % 2:
            a.rod([(0.20 * math.cos(w), 0.20 * math.sin(w), 0.56), (0.75 * math.cos(w), 0.75 * math.sin(w), 0.57)], 0.022, DECK, WOOD, 6)
    h.solid((6.05, 0, FZ + 0.35), (0.55, 0.55, 0.7))
    coil(h, (5.15, 1.45, FZ), 0.26, 4)
    a = At(h, (4.45, 0.55, FZ))                                    # ship's bell on a frame
    for y in (-0.22, 0.22):
        a.box((0, y, 0.62), (0.08, 0.08, 1.24), VARNISH, TIMBER, bevel=0.012)
    a.box((0, 0, 1.26), (0.10, 0.62, 0.09), VARNISH, TIMBER, bevel=0.02)
    a.lathe([(0.16, 0), (0.15, 0.02), (0.11, 0.10), (0.085, 0.20), (0.04, 0.25), (0, 0.26)], (0, 0, 0.90), BRASS, GOLD, 12)
    a.lathe([(0.15, 0.01), (0.09, 0.15), (0, 0.18)], (0, 0, 0.90), BRASS, shade(GOLD, 0.35), 12)
    a.rod([(0, 0, 1.05), (0.02, 0.02, 0.86)], 0.012, STEEL, IRON, 5)
    a.ball((0.02, 0.02, 0.86), 0.028, STEEL, IRON, 6)
    h.solid((4.45, 0.55, FZ + 0.6), (0.12, 0.52, 1.2))
    old_rail(h, [(4.38, 0.90, FZ), (4.38, 2.45, FZ)], 0.98, 0.40, 3)
    old_rail(h, [(4.38, -0.68, FZ), (4.38, 0.22, FZ)], 0.98, 0.40, 5)
    old_rail(h, [(4.38, -2.45, FZ), (4.38, -2.02, FZ)], 0.98, 0.40, 6)
    # big barrels in the bulkhead under the fore deck
    for y in (0.10, 0.92, 1.74):
        keg(h, (4.20 - 0.10, y, Z + 0.36), 0.34, 0.34, OCHRE if y > 1 else WOOD, rot=(0, -math.pi / 2, 0), hoop=IRON)
        q = At(h, (3.74, y, Z + 0.30))
        q.rod([(0.05, 0, 0), (-0.09, 0, 0)], 0.022, BRASS, TARN, 6)
        q.rod([(-0.06, 0, 0.0), (-0.06, 0, 0.09)], 0.014, BRASS, TARN, 6)
        q.box((-0.06, 0, 0.10), (0.025, 0.09, 0.025), BRASS, TARN, bevel=0.005)
        for s in (-0.22, 0.22):
            h.box((4.0, y + s, Z + 0.06), (0.36, 0.10, 0.14), DECK, TIMBER, bevel=0.01)
    h.solid((4.02, 0.95, Z + 0.40), (0.50, 2.50, 0.80))


# ================================================================ inside
def tavern(i):
    r = random.Random(17)
    # ---- the bar: barrels, a thick plank, the captain at x -6.25 looks to +x
    b = At(i, (-5.50, 0, Z))
    for y in (-0.86, 0.0, 0.86):
        keg(i, b.p((0.02, y, 0)), 0.345, 0.88, [WOOD, OCHRE, WOOD2][int(y + 1)])
    for y in (-0.43, 0.43):
        b.box((0.0, y, 0.44), (0.40, 0.40, 0.80), DECK, TIMBER, bevel=0.01)
    b.box((0.0, 0, 0.05), (0.60, 2.20, 0.08), DECK, TIMBER)
    for q in range(4):
        b.box((-0.26 + 0.175 * q, r.uniform(-0.03, 0.03), 0.925), (0.168, 2.50 + r.uniform(-0.06, 0.06), 0.085), VARNISH, shade(lin("#A8652E", 1.35), r.uniform(0.8, 1.15)), bevel=0.018)
    b.rod([(0.40, -1.15, 0.24), (0.40, 1.15, 0.24)], 0.026, BRASS, TARN, 7)
    i.solid(b.p((0, 0, 0.485)), (0.72, 2.50, 0.97))
    T = 0.968
    k = b.at((-0.10, 0.88, T))                                      # beer pump of three taps
    k.lathe([(0.09, 0), (0.09, 0.02), (0.05, 0.05), (0.045, 0.30)], (0, 0, 0), BRASS, GOLD, 12)
    k.rod([(0, -0.24, 0.32), (0, 0.24, 0.32)], 0.045, BRASS, GOLD, 9)
    for y, t in ((-0.17, RED), (0, OCHRE), (0.17, GREEN)):
        k.pipe([(0.03, y, 0.31), (0.11, y, 0.30), (0.12, y, 0.24)], 0.013, BRASS, GOLD, 6)
        k.lathe([(0.010, 0), (0.012, 0.03), (0.022, 0.07), (0.018, 0.14), (0, 0.15)], (0.05, y, 0.36), PAINT, t, 8)
    mug(b, (0.10, 0.70, T), True, 40)
    mug(b, (0.20, 0.46, T), True, -60)
    mug(b, (0.12, -0.18, T + 0.045), False, 0, rot=Matrix.Rotation(1.5, 3, "X"))                                               # tipped over, with its puddle
    b.lathe([(0.0, 0.003), (0.11, 0.003), (0.13, 0.0)], (0.18, -0.30, T), GLASS, (0.62, 0.42, 0.14), 12)
    candle(b, (-0.12, -0.42, T), 0.11)
    k = b.at((0.02, -0.86, T), 90)                                  # ship in a bottle
    k.k.lathe([(0, 0), (0.06, 0.005), (0.09, 0.04), (0.09, 0.27), (0.035, 0.36), (0.03, 0.44), (0.036, 0.45), (0, 0.45)], k.p((-0.22, 0, 0.115)), GLASS, (0.50, 0.62, 0.58), 12, k.R @ Matrix.Rotation(math.pi / 2, 3, "Y"))
    for x in (-0.13, 0.05):
        k.box((x, 0, 0.018), (0.04, 0.16, 0.035), VARNISH, TIMBER, bevel=0.006)
    k.box((-0.04, 0, 0.20), (0.18, 0.05, 0.03), VARNISH, RED, bevel=0.01)
    for x in (-0.09, -0.03, 0.03):
        k.pipe([(x, 0, 0.2), (x, 0, 0.30)], 0.003, VARNISH, TIMBER, 3)
        k.flat([(x - 0.022, 0.001, 0.225), (x + 0.022, 0.001, 0.225), (x + 0.018, 0.001, 0.285), (x - 0.018, 0.001, 0.285)], FABRIC, WHITE_, (0, 1, 0))
        k.flat([(x - 0.022, -0.001, 0.225), (x + 0.022, -0.001, 0.225), (x + 0.018, -0.001, 0.285), (x - 0.018, -0.001, 0.285)], FABRIC, WHITE_, (0, -1, 0))
    for q in range(9):
        b.lathe([(0.017, 0), (0.017, 0.004), (0, 0.004)], (0.22 + 0.03 * math.cos(q * 2.4), 0.10 + 0.045 * math.sin(q * 1.9), T + 0.004 * (q % 3)), BRASS, GOLD if q % 3 else CHROME, 7)
    for q, (x, y, h_) in enumerate(((-0.22, 0.20, 0.30), (-0.25, 0.06, 0.26), (-0.21, -0.10, 0.33))):
        i.bottle(b.p((x, y, T)), h_, BOTTLES[q * 2 % 6], 0.044, label=PAPER)
    # ---- wall behind him: shelves full of bottles under and beside the stern windows
    a = At(i, (-7.10, 0, Z), -90)                                   # +y of a = into the room
    a = At(i, (-7.08, 0, Z), rot=Matrix((V((0, -1, 0)), V((1, 0, 0)), V((0, 0, 1)))).transposed())
    for z in (0.10, 0.52, 0.94):
        a.box((0, 0, z), (3.90, 0.28, 0.045), DECK, shade(TIMBER, 1.2), bevel=0.008)
    for x in (-1.93, -0.65, 0.65, 1.93):
        a.box((x, 0, 0.50), (0.06, 0.28, 0.94), DECK, TIMBER, bevel=0.008)
    for z in (0.125, 0.545):
        for x0, x1 in ((-1.88, -0.70), (-0.60, 0.60), (0.70, 1.88)):
            if z > 0.5 or x0 > 0.5:                                 # what the bar does not hide
                shelf_row(a, x0, x1 - r.uniform(0, 0.25), 0.0, z, BOTTLES, r)
    for q, x in enumerate((-1.7, -1.35, 1.25, 1.62)):
        amphora(i, a.p((x, 0, 0.965)), 0.34 + 0.04 * (q % 2), [lin("#B8683A", 1.3), lin("#4A6A72", 1.3), lin("#8A3A2A", 1.3), OCHRE][q])
    k = a.at((-0.30, 0.02, 0.965))                                  # diver's helmet
    k.lathe([(0.17, 0), (0.18, 0.03), (0.13, 0.06), (0.15, 0.14), (0.145, 0.24), (0.08, 0.32), (0, 0.335)], (0, 0, 0), BRASS, COPPER, 14)
    for yaw in (0, 75, -75):
        q = k.at((0, 0, 0.17), yaw)
        q.ring((0, 0.145, 0), 0.062, 0.014, BRASS, GOLD, 12, 5, axis="y")
        q.disc((0, 0.146, 0), 0.055, 0.055, GLASS, (0.10, 0.14, 0.15), (0, 1, 0), 10)
    k = a.at((0.35, 0.0, 0.965))                                    # clock with the wrong time
    k.box((0, 0, 0.14), (0.24, 0.14, 0.28), VARNISH, MAHO, rot=(0, 0.06, 0), bevel=0.03)
    k.disc((0, 0.072, 0.16), 0.085, 0.085, PAINT, BONE, (0, 1, 0), 14)
    k.ring((0, 0.072, 0.16), 0.088, 0.009, BRASS, GOLD, 14, 4, axis="y")
    k.rod([(0, 0.076, 0.16), (0.05, 0.076, 0.19)], 0.004, PAINT, LACQ, 4)
    k.rod([(0, 0.076, 0.16), (-0.02, 0.076, 0.21)], 0.004, PAINT, LACQ, 4)
    i.solid((-7.08, 0, Z + 0.5), (0.30, 3.95, 1.0))
    # ---- table with stools to port, by the door wall
    c = V((-3.35, 1.55, Z))
    keg(i, c, 0.32, 0.68, WOOD2)
    t = At(i, c)
    t.lathe([(0, 0.68), (0.52, 0.68), (0.54, 0.70), (0.54, 0.73), (0.52, 0.745), (0, 0.745)], (0, 0, 0), DECK, WOOD, 18)
    candle(t, (0.05, 0.02, 0.745), 0.08)
    mug(t, (-0.28, 0.12, 0.745), True, 200)
    mug(t, (0.24, -0.26, 0.745), True, 10)
    i.bottle(t.p((0.18, 0.20, 0.745)), 0.30, BOTTLES[1], 0.045, label=PAPER)
    for q in range(5):                                              # dominoes
        t.box((-0.10 + 0.055 * q, -0.20 + 0.03 * (q % 2), 0.752), (0.045, 0.024, 0.012), PAINT, BONE, rot=(0, 0, 0.3 * (q % 3)), bevel=0.003)
    plate = t.at((-0.20, -0.22, 0.745))
    plate.lathe([(0.05, 0), (0.09, 0.015), (0, 0.008)], (0, 0, 0), PAINT, BONE, 12)
    plate.k.sheet_of([[plate.p((-0.09 + 0.18 * u, 0.028 * w * math.cos(q), 0.022 + 0.014 * w * math.sin(q))) for q in [TAU * m / 6 for m in range(7)]] for u, w in ((0, 0.3), (0.3, 1), (0.6, 0.8), (0.85, 0.2), (1.0, 0.9))], BRASS, CHROME, outward=plate.p((0, 0, 0.02)))
    for w in (150, 250, 20):
        q = math.radians(w)
        s = At(i, c + V((0.82 * math.cos(q), 0.82 * math.sin(q), 0)), w)
        s.lathe([(0, 0.42), (0.17, 0.42), (0.18, 0.44), (0.17, 0.47), (0, 0.47)], (0, 0, 0), DECK, WOOD, 12)
        for m in range(3):
            e = TAU * m / 3
            s.pipe([(0.10 * math.cos(e), 0.10 * math.sin(e), 0.43), (0.17 * math.cos(e), 0.17 * math.sin(e), 0)], 0.022, VARNISH, TIMBER, 6)
    i.solid(c + V((0, 0, 0.37)), (1.02, 1.02, 0.75))
    # ---- iron stove with a kettle, pipe through the roof (port wall)
    a = At(i, (-4.75, 2.18, Z))
    a.lathe([(0.24, 0.12), (0.26, 0.16), (0.22, 0.20), (0.24, 0.45), (0.21, 0.68), (0.27, 0.72), (0.27, 0.76), (0, 0.77)], (0, 0, 0), STEEL, IRON, 14)
    for m in range(4):
        e = TAU * m / 4 + 0.78
        a.pipe([(0.20 * math.cos(e), 0.20 * math.sin(e), 0.15), (0.25 * math.cos(e), 0.25 * math.sin(e), 0)], 0.022, STEEL, IRON, 6)
    a.box((0, -0.235, 0.42), (0.22, 0.03, 0.22), STEEL, IRON, bevel=0.01)
    for q in range(3):
        a.box((-0.055 + 0.055 * q, -0.255, 0.42), (0.026, 0.012, 0.15), GLOW, lin("#FF6A1E"), bevel=0)
    a.pipe([(0.0, 0.10, 0.74), (0.0, 0.12, 1.5), (-0.06, 0.10, 1.9), (-0.06, 0.10, 2.52)], 0.065, STEEL, IRON, 9)
    a.lathe([(0.10, 0), (0.12, 0.05), (0.10, 0.13), (0.03, 0.16), (0, 0.18)], (0.05, -0.05, 0.77), BRASS, COPPER, 12)
    a.pipe([(0.14, -0.05, 0.83), (0.21, -0.05, 0.88), (0.23, -0.05, 0.94)], 0.015, BRASS, COPPER, 6)
    i.solid(a.p((0, 0.05, 0.6)), (0.56, 0.60, 1.2))
    # ---- shelf of antiques along the starboard wall, chest below
    a = At(i, (-4.10, -2.42, Z), 0)
    for z in (0.62, 1.95):
        a.box((0, 0, z), (1.75, 0.30, 0.05), DECK, TIMBER, bevel=0.01)
        for x in (-0.75, 0.75):
            a.box((x, -0.04, z - 0.10), (0.05, 0.22, 0.05), VARNISH, TIMBER, rot=(-0.6, 0, 0), bevel=0)
    k = a.at((-0.66, 0.02, 0.645))                                  # globe
    k.lathe([(0.08, 0), (0.09, 0.02), (0.02, 0.04), (0.015, 0.08)], (0, 0, 0), BRASS, TARN, 10)
    k.ball((0, 0, 0.21), 0.13, PAINT, lin("#6A9A8E", 1.3), 12)
    k.ring((0, 0, 0.21), 0.145, 0.008, BRASS, TARN, 14, 4, axis="y")
    k = a.at((-0.26, 0.02, 0.645))                                  # bust with a captain's hat
    k.lathe([(0.08, 0), (0.08, 0.03), (0.04, 0.05), (0.05, 0.08)], (0, 0, 0), PAINT, LACQ, 9)
    k.cushion((0, 0, 0.12), (0.19, 0.11, 0.10), PAINT, BONE, seg=3)
    k.cushion((0, 0, 0.225), (0.10, 0.115, 0.15), PAINT, BONE, seg=3)
    k.ball((0, 0.062, 0.225), 0.020, PAINT, BONE, 6)
    k.lathe([(0.062, 0), (0.095, 0.035), (0.09, 0.055), (0, 0.06)], (0.01, 0, 0.275), FABRIC, lin("#24405E", 1.3), 10, rot=(0, 0.25, 0))
    amphora(i, a.p((0.10, 0.0, 0.645)), 0.42, lin("#4A6A72", 1.3))
    k = a.at((0.45, 0.0, 0.645))                                    # sextant and a skull-like octopus jar
    k.lathe([(0.10, 0), (0.11, 0.015), (0, 0.015)], (0, 0, 0), VARNISH, MAHO, 12)
    k.ball((0, 0, 0.15), 0.085, STEEL, lin("#B05A6A", 1.3), 10)
    for m in range(8):
        e = TAU * m / 8
        k.pipe([(0.06 * math.cos(e), 0.06 * math.sin(e), 0.10), (0.11 * math.cos(e), 0.11 * math.sin(e), 0.04), (0.14 * math.cos(e + 0.3), 0.10 * math.sin(e + 0.3), 0.025), (0.13 * math.cos(e + 0.7), 0.12 * math.sin(e + 0.7), 0.05)], 0.020, STEEL, lin("#B05A6A", 1.3), 5, r2=0.006, caps=True)
    for s in (-1, 1):
        k.ball((s * 0.035, 0.075, 0.17), 0.018, PAINT, BONE, 6)
        k.ball((s * 0.035, 0.091, 0.17), 0.008, PAINT, LACQ, 5)
    shelf_row(a, 0.64, 0.86, 0.0, 0.645, "books", r)
    x = -0.8
    for q in range(6):
        if q % 3 == 2:
            amphora(i, a.p((-0.72 + 0.29 * q, 0, 1.975)), 0.26, [OCHRE, RED][q % 2])
        else:
            i.bottle(a.p((-0.72 + 0.29 * q, 0, 1.975)), 0.26, BOTTLES[q % 6], 0.05, label=PAPER)
    chest(i, a.p((-0.35, 0.12, 0)), 90, True)
    i.barrel(a.p((0.55, 0.05, 0)), 0.20, 0.50, WOOD2)
    i.solid(a.p((0, 0.04, 0.35)), (1.75, 0.50, 0.70))
    # ---- chandelier made of a ship's wheel, hanging nets with floats, lamps, pictures
    a = At(i, (-3.95, -0.10, CEIL - 0.14), rot=Matrix.Rotation(0.06, 3, "X"))
    a.ring((0, 0, -0.20), 0.42, 0.032, VARNISH, WOOD2, 18, 6)
    a.lathe([(0.09, -0.25), (0.09, -0.15), (0, -0.14)], (0, 0, 0), VARNISH, TIMBER, 10)
    for q in range(8):
        e = V((math.cos(TAU * q / 8), math.sin(TAU * q / 8), 0))
        a.pipe([e * 0.06 + V((0, 0, -0.20)), e * 0.58 + V((0, 0, -0.20))], 0.018, VARNISH, WOOD2, 5, caps=True)
        if q % 2 == 0:
            a.pipe([e * 0.42 + V((0, 0, -0.18)), (0, 0, 0.12)], 0.006, STEEL, IRON, 4)
            candle(a, e * 0.42 + V((0, 0, -0.175)), 0.08)
    net(i, (-7.0, 2.15, CEIL - 0.06), (-5.3, 2.45, CEIL - 0.06), (-5.3, 1.0, CEIL - 0.10), (-7.0, 0.9, CEIL - 0.10), 8, 7, sag=0.22)
    for q, (x, y, z) in enumerate(((-6.4, 1.7, 0.30), (-5.9, 1.9, 0.32), (-6.1, 1.35, 0.34))):
        i.ball((x, y, CEIL - z), 0.085, GLASS, [lin("#2F8A7A", 1.4), lin("#3A7AB0", 1.4), lin("#A8652E", 1.4)][q], 10)
    portrait(At(i, (-2.47, 0.62, Z + 1.58), 90), 0.52, 0.66, hat=lin("#24405E", 1.3), suit=lin("#24405E", 1.2), tie=BONE, tint=TARN, beard=WHITE_)
    fish_trophy(At(i, (-3.55, 2.60, Z + 2.12), rot=Matrix.Rotation(math.pi, 3, "Z") @ Matrix.Rotation(0.12, 3, "Y")), RED)
    m = At(i, (-2.47, -2.12, Z + 1.75), 90)                         # chart is under the small window
    for p, n in (((-7.22, -1.40 - 0.02, Z + 2.24), (1, 0, 0)),):
        pass
    wall_lamp(i, (-7.20, 1.48, Z + 1.75), (1, 0, 0), "#FFB860", TARN)
    wall_lamp(i, (-7.20, -1.48, Z + 1.75), (1, 0, 0), "#FFB860", TARN)
    wall_lamp(i, (-3.05, -2.62, Z + 1.75), (0, 1, 0), "#FFB860", TARN)
    for y in (0.95, -0.95):                                         # lanterns over the bar
        i.lantern((-5.20, y, CEIL - 0.13), TARN, "#FFB850", 1.35)
    # sleeping place of the captain: hammock in the starboard corner behind the bar... rope, coat and hat on nails
    a = At(i, (-2.48, -2.02, Z + 1.95), 90)
    # floor: worn rug, spilled bottles
    a = At(i, (-4.05, -0.45, Z + 0.012), 4)
    for (w, d, t) in ((1.9, 1.25, RED), (1.72, 1.07, OCHRE), (1.62, 0.97, lin("#5A2A20", 1.3)), (0.9, 0.5, lin("#38504E", 1.3))):
        a.c = a.c + V((0, 0, 0.0018))
        a.flat([(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0)], FABRIC, t)
    for x, y, q in ((-2.95, 0.42, 0.6), (-4.35, 0.75, 2.2), (-4.8, -1.55, 4.0)):
        i.bottle((x, y, Z + 0.045), 0.28, BOTTLES[int(q * 2) % 6], 0.043, rot=(math.pi / 2, 0, q), label=PAPER)


def deck_things(i):
    r = random.Random(23)
    # starboard side of the waist: stacked barrels, antiques, net
    for x, y, z in ((-1.95, -2.55, 0), (-1.35, -2.60, 0), (-1.65, -2.05, 0)):
        keg(i, (x, y, Z + z), 0.27, 0.76, [WOOD, OCHRE, WOOD2][int(-x * 5) % 3])
    keg(i, (-1.65, -2.62, Z + 1.03), 0.24, 0.66, WOOD2, rot=(math.pi / 2, 0, 0.0)) if False else keg(i, (-1.98, -2.40, Z + 1.02), 0.25, 0.66, WOOD2, rot=(0, math.pi / 2, 0), tap=False)
    i.solid((-1.65, -2.40, Z + 0.5), (1.15, 1.0, 1.0))
    i.crate((-0.65, -2.55, Z), (0.62, 0.60, 0.46), WOOD, 0.08)
    i.text("ANTİKA", 0.13, (-0.65 + 0.02, -2.232, Z + 0.24), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.008, PAINT, RED, 0.003)
    amphora(i, (-0.78, -2.60, Z + 0.47), 0.62, lin("#B8683A", 1.3), rot=(0.05, 0.06, 0))
    amphora(i, (-0.48, -2.48, Z + 0.47), 0.40, lin("#4A6A72", 1.3))
    i.solid((-0.60, -2.55, Z + 0.4), (0.75, 0.70, 0.8))
    chest(i, (0.32, -2.52, Z), 80, True, 1.05)
    i.solid((0.32, -2.55, Z + 0.25), (0.78, 0.55, 0.5))
    i.barrel((1.05, -2.55, Z), 0.23, 0.55, RED)
    for q in range(4):                                             # rolled charts and an oar in the open barrel
        i.pipe([(1.05 + 0.08 * math.cos(q * 1.6), -2.55 + 0.08 * math.sin(q * 1.6), Z + 0.45), (1.05 + 0.16 * math.cos(q * 1.6), -2.55 + 0.16 * math.sin(q * 1.6), Z + 0.95 + 0.06 * q)], 0.030, FABRIC, shade(PAPER, 0.75 + 0.08 * q), 7, caps=True)
    i.solid((1.05, -2.55, Z + 0.4), (0.44, 0.44, 0.8))
    # foot of the mast: rope, barrel seat, table made of a crate, with a cat-sized gull
    coil(i, (0.62, 0.92, Z), 0.20, 4)
    keg(i, (-0.35, 0.72, Z), 0.24, 0.52, OCHRE)
    i.bottle((-0.36, 0.66, Z + 0.50), 0.30, BOTTLES[0], 0.044, label=PAPER)
    mug(At(i, (-0.30, 0.82, Z + 0.50)), (0, 0, 0))
    i.solid((-0.35, 0.72, Z + 0.26), (0.46, 0.46, 0.52))
    lifebuoy(i, (-2.30, -2.28 + 0.0, Z + 1.55), (1, 0, 0), 0.0001, RED) if False else None
    # under the stairs: bottles in crates, broom
    for x, y, z, s in ((-1.90, 2.05, 0, (0.62, 0.50, 0.42)), (-1.88, 2.62, 0, (0.60, 0.44, 0.42)), (-1.86, 2.30, 0.43, (0.56, 0.48, 0.38)), (-1.15, 2.25, 0, (0.50, 0.60, 0.40))):
        i.crate((x, y, Z + z), s, shade(WOOD, r.uniform(0.8, 1.15)), r.uniform(-0.15, 0.15))
    for q in range(6):
        i.bottle((-1.28 + 0.13 * (q % 3), 2.12 + 0.2 * (q // 3), Z + 0.41), 0.27, BOTTLES[q], 0.042, label=PAPER)
    i.solid((-1.65, 2.30, Z + 0.4), (1.45, 1.05, 0.8))
    # net with floats and starfish on the front wall over the barrels
    net(i, (-2.30, -2.62, Z + 2.3), (-2.30, -1.70, Z + 2.3), (-2.24, -1.74, Z + 1.15), (-2.24, -2.58, Z + 1.0), 6, 8, sag=0.08)
    for y, z, t in ((-2.35, 1.45, lin("#2F8A7A", 1.4)), (-2.05, 1.30, OCHRE), (-1.95, 1.75, RED)):
        i.ball((-2.20, y, Z + z), 0.07, GLASS if t is not RED else PAINT, t, 9)
    # fore deck: buckets, mop, lobster pot, sleeping gull
    keg(i, (5.55, -1.92, FZ), 0.27, 0.70, WOOD)
    i.solid((5.55, -1.92, FZ + 0.35), (0.5, 0.5, 0.7))
    gull(i, (5.55, -1.92, FZ + 0.68), 200, 1.3, True)
    a = At(i, (5.75, 1.35, FZ), 25)                                 # lobster pot
    for x in (-0.3, 0, 0.3):
        a.pipe([(x, 0.20 * math.cos(q) * 1.1, 0.02 + 0.30 * math.sin(q)) for q in [math.pi * m / 6 for m in range(7)]], 0.014, DECK, WOOD, 5)
    for q in range(7):
        w = math.pi * q / 6
        a.pipe([(-0.33, 0.22 * math.cos(w), 0.02 + 0.30 * math.sin(w)), (0.33, 0.22 * math.cos(w), 0.02 + 0.30 * math.sin(w))], 0.010, DECK, WOOD, 4)
    a.box((0, 0, 0.02), (0.68, 0.46, 0.03), DECK, WOOD2)
    i.solid(a.p((0, 0, 0.16)), (0.68, 0.48, 0.32))
    # ---- poop deck
    helm(i, (-3.45, -0.30, UP), 0, 0.42, WOOD2, TARN, 1.05)
    i.solid((-3.42, -0.30, UP + 0.55), (0.40, 0.60, 1.1))
    a = At(i, (-6.55, 1.10, UP), -28)                              # old armchair with a patch, his bottle beside it
    club_chair(i, (-6.55, 1.10, UP), -28, lin("#7A5A3A", 1.3), 0.86)
    a.box((0.10, 0.10, 0.462), (0.16, 0.18, 0.012), FABRIC, RED, rot=(0, 0, 0.3), bevel=0)
    i.solid((-6.55, 1.10, UP + 0.4), (0.85, 0.85, 0.8))
    i.bottle((-5.98, 1.62, UP), 0.30, BOTTLES[1], 0.045, label=PAPER)
    i.bottle((-5.88, 1.50, UP + 0.045), 0.28, BOTTLES[0], 0.045, rot=(math.pi / 2, 0, 1.0), label=PAPER)
    keg(i, (-6.75, -0.15, UP), 0.26, 0.55, WOOD)
    t = At(i, (-6.75, -0.15, UP + 0.53))
    t.box((0, 0, 0.015), (0.40, 0.40, 0.03), VARNISH, MAHO, rot=(0, 0, 0.3), bevel=0.005)
    for x in range(6):
        for y in range(6):
            if (x + y) % 2:
                e = Matrix.Rotation(0.3, 3, "Z") @ V((-0.15 + 0.06 * x, -0.15 + 0.06 * y, 0.032))
                t.box(e, (0.058, 0.058, 0.004), PAINT, BONE, rot=(0, 0, 0.3), bevel=0)
                if (x * 5 + y * 3) % 4 == 0:
                    t.lathe([(0.022, 0), (0.022, 0.012), (0, 0.014)], e + V((0, 0, 0.002)), PAINT, RED if x > 2 else LACQ, 8)
    i.solid((-6.75, -0.15, UP + 0.28), (0.5, 0.5, 0.56))
    a = At(i, (-6.72, -1.35, UP), 0)                              # bath tub full of ice and bottles
    P = [(0, 0.10), (0.30, 0.12), (0.36, 0.30), (0.40, 0.55), (0.43, 0.56), (0.40, 0.58), (0.36, 0.55), (0.33, 0.44), (0, 0.44)]
    i.sheet_of([[a.p((q * math.cos(w) * 0.80, q * math.sin(w) * 1.45, z)) for w in [TAU * m / 16 for m in range(17)]] for q, z in P], PAINT, WHITE_, outward=a.p((0, 0, 0.35)))
    k = len(i.f)
    a.disc((0, 0, 0.47), 0.27, 0.48, PAINT, lin("#BFD8DC", 1.2), seg=16)
    for m in range(4):
        a.lathe([(0.05, 0), (0.035, 0.05), (0.05, 0.14)], (0.20 * (1 if m % 2 else -1), 0.36 * (1 if m // 2 else -1), 0), BRASS, TARN, 7)
    for m in range(9):
        i.bottle(a.p((0.17 * math.cos(m * 2.2), 0.045 * m - 0.18, 0.40)), 0.30, BOTTLES[m % 6], 0.042, rot=(0.35 * math.sin(m * 3), 0.35 * math.cos(m * 2), 0))
    i.solid((-6.72, -1.35, UP + 0.3), (0.72, 1.22, 0.6))
    for x, y, q in ((-4.7, -2.30, 0), (-4.15, -2.36, 1)):          # barrels and a cage with a wooden parrot
        keg(i, (x, y, UP), 0.25, 0.70, [OCHRE, WOOD2][q])
    i.solid((-4.42, -2.34, UP + 0.35), (1.05, 0.52, 0.7))
    a = At(i, (-4.70, -2.30, UP + 0.70))
    a.lathe([(0.20, 0), (0.20, 0.03), (0, 0.03)], (0, 0, 0), BRASS, TARN, 12)
    for m in range(10):
        w = TAU * m / 10
        a.pipe([(0.19 * math.cos(w), 0.19 * math.sin(w), 0.02), (0.19 * math.cos(w), 0.19 * math.sin(w), 0.34), (0.11 * math.cos(w), 0.11 * math.sin(w), 0.47), (0, 0, 0.52)], 0.005, BRASS, TARN, 3)
    a.ring((0, 0, 0.56), 0.035, 0.007, BRASS, TARN, 8, 4, axis="y")
    a.cushion((0, 0, 0.17), (0.09, 0.08, 0.17), FABRIC, lin("#3F9A3A", 1.3), rot=(0, 0.25, 0), seg=3)
    a.ball((0.035, 0, 0.27), 0.042, FABRIC, lin("#D0402A", 1.3), 7)
    a.lathe([(0.016, 0), (0, 0.035)], (0.072, 0, 0.265), PAINT, OCHRE, 5, rot=(0, 2.0, 0))
    palm(i, (-2.80, -2.32, UP), 0.7, 8, 0.42, 0.09, lin("#4A6A72", 1.3), shade(LEAF, 0.8), 0.15, seed=5)
    i.solid((-2.80, -2.32, UP + 0.4), (0.34, 0.34, 0.8))
    a = At(i, (-4.95, 2.30, UP))                                   # fishing rods on the rail, bucket with a fish
    for m in range(3):
        i.pipe([(-5.3 + 0.4 * m, 2.30, UP + 0.4), (-5.3 + 0.4 * m, 2.75, UP + 1.15), (-5.3 + 0.4 * m, 3.35, UP + 1.95)], 0.014, VARNISH, OCHRE, 5, r2=0.005)
        i.pipe([(-5.3 + 0.4 * m, 3.35, UP + 1.95), (-5.3 + 0.4 * m, 3.38, UP + 0.6)], 0.002, FABRIC, BONE, 3)
    a.lathe([(0.12, 0), (0.15, 0.26), (0.16, 0.27), (0.14, 0.27), (0.11, 0.06), (0, 0.06)], (0.55, -0.10, 0), STEEL, IRON, 12)
    a.k.sheet_of([[a.p((0.55 + 0.045 * w * math.cos(q), -0.10 + 0.02 * w * math.sin(q), 0.10 + 0.34 * u)) for q in [TAU * m / 7 for m in range(8)]] for u, w in ((0, 0.3), (0.3, 1), (0.6, 0.8), (0.85, 0.25), (1.0, 1.2))], BRASS, CHROME, outward=a.p((0.55, -0.10, 0.25)))


def night(n):
    m = V((0.15, 0.55, 0))
    # stern lanterns, big and crooked
    for y, s in ((-1.75, 1.7), (0.0, 2.2), (1.75, 1.7)):
        n.pipe([(-7.50, y, UP + 0.98), (-7.62, y, UP + 1.55 + 0.1 * (s > 2)), (-7.72, y, UP + 1.65 + 0.1 * (s > 2))], 0.022, BRASS, TARN, 6)
        n.lantern((-7.72, y, UP + 1.65 + 0.1 * (s > 2)), TARN, "#FFB850", s)
    # ropes with lanterns: mast to the poop rail and to the bow
    def line(a, b, k, sag, s=0.95):
        a, b = V(a), V(b)
        at = lambda t: a.lerp(b, t) - V((0, 0, sag * 4 * t * (1 - t)))
        n.pipe([at(i / 12) for i in range(13)], 0.010, FABRIC, ROPE, 4)
        for i in range(k):
            n.lantern(at((i + 0.6) / k), TARN, ["#FFB850", "#FFC870", "#FF9A50"][i % 3], s)
    line((m.x, m.y, 6.6), (-7.5, 0.0, UP + 2.0), 5, 0.35)
    line((m.x, m.y, 6.3), (4.40, -2.3, FZ + 2.0), 4, 0.35)
    n.pipe([(4.38, -2.42, FZ + 1.0), (4.40, -2.3, FZ + 2.05)], 0.03, VARNISH, TIMBER, 6)
    n.pipe([(-7.46, 0, UP + 1.0), (-7.5, 0, UP + 2.05)], 0.03, VARNISH, TIMBER, 6)
    # lanterns: door, gate posts, under the yard
    n.lantern((-2.12, -1.78, Z + 2.18), TARN, "#FFB850", 1.3)
    n.lantern((-2.12, -0.05, Z + 2.18), TARN, "#FFB850", 1.3)
    for y in (-1.78, -0.05):
        n.pipe([(-2.34, y, Z + 2.10), (-2.24, y, Z + 2.22), (-2.12, y, Z + 2.18)], 0.012, STEEL, IRON, 5)
    for s in (1, -1):
        for x in (GAP[0] - 0.08, GAP[1] + 0.08):
            y = s * (3.00 if x < 2 else 2.92)
            d = -0.14 if x < 2 else 0.14
            n.pipe([(x, y, Z + 1.10), (x, y, Z + 1.92), (x + d * 0.4, y, Z + 2.02), (x + d, y, Z + 2.0)], 0.024, VARNISH, TIMBER, 6)
            n.lantern((x + d, y, Z + 2.0), TARN, "#FFB850", 1.3)
    # flag: a mug on dark blue
    f = flag(n, (m.x, m.y, 7.95), 1.25, (1.25, 0.80), lin("#24405E", 1.2), [lin("#24405E", 1.2)] * 2, (-0.9, 0.35), TARN)
    d = V((-0.9, 0.35, 0)).normalized()
    w = V((-d.y, d.x, 0))
    for sd in (1, -1):
        o = w * sd * 0.007
        for pts, t, q in (([(0.36, 0.34), (0.62, 0.34), (0.60, 0.80), (0.38, 0.80)], OCHRE, 1), ([(0.34, 0.22), (0.43, 0.16), (0.55, 0.16), (0.64, 0.22), (0.63, 0.38), (0.35, 0.38)], WHITE_, 1.6),
                          ([(0.62, 0.44), (0.72, 0.44), (0.72, 0.70), (0.61, 0.70), (0.61, 0.64), (0.68, 0.64), (0.68, 0.50), (0.62, 0.50)], OCHRE, 1.2)):
            n.poly([f(*p) + o * q for p in pts], FABRIC, t, o)
    # washing on a line across the poop: socks, striped jersey
    a, b = V((-7.3, 2.0, UP + 1.95)), V((-2.45, 2.55, UP + 1.95))
    at = lambda t: a.lerp(b, t) - V((0, 0, 0.16 * 4 * t * (1 - t)))
    for p, z in ((a, 1.0), (b, 1.0)):
        n.pipe([p - V((0, 0, 1.0)), p + V((0, 0, 0.06))], 0.024, VARNISH, TIMBER, 6)
    n.pipe([at(i / 10) for i in range(11)], 0.006, FABRIC, ROPE, 4)
    for q in range(5):                                             # jersey in stripes
        p0, p1 = at(0.30) - V((0, 0, 0.11 * q)), at(0.40) - V((0, 0, 0.11 * q))
        w_ = 0.0 if q else 0.14
        e = (p1 - p0).normalized() * w_
        n.sheet_of([[p0 - e, p1 + e], [p0 - e * 0.9 - V((0, 0, 0.11)), p1 + e * 0.9 - V((0, 0, 0.11))]], FABRIC, WHITE_ if q % 2 else lin("#24405E", 1.3), n=(0, 1, 0), two=True)
    for t, c in ((0.55, RED), (0.62, OCHRE), (0.72, WHITE_)):
        p = at(t)
        n.sheet_of([[p, p + V((0.12, 0, 0))], [p - V((0, 0, 0.24)), p + V((0.12, 0, -0.24))], [p + V((0.05, 0, -0.36)), p + V((0.20, 0, -0.30))]], FABRIC, c, n=(0, 1, 0), two=True)
    gull(n, (8.24, 0, 3.24), 0, 1.4, False)


def boarding(s):
    k = gangplank(s, "SM_Ship_Antique_Boarding", 2.30, -2.70, Z + 0.005, -5.42, 1.165, 1.28, DECK, WOOD, (VARNISH, TIMBER), (VARNISH, TIMBER, TARN), ROPE, light=None)
    k.box((2.62, -4.1, Z + 0.255), (0.16, 0.9, 0.03), DECK, shade(BONE, 0.75), rot=(-0.115, 0, 0.15), bevel=0.005)                              # patch
    for sd in (-1, 1):
        k.lantern((2.30 + sd * 0.80, -5.28, 1.165 + 1.02), TARN, "#FFB850", 1.2)
        k.pipe([(2.30 + sd * 0.66, -5.28, 2.16), (2.30 + sd * 0.80, -5.28, 2.19)], 0.012, BRASS, TARN, 5)
    y = 2.96
    for z in (0.95, 0.52):                                         # chain in the other opening
        a, b = V((GAP[0] - 0.05, y, Z + z)), V((GAP[1] + 0.05, y - 0.05, Z + z))
        n = 26
        for i in range(n):
            t = (i + 0.5) / n
            p = a.lerp(b, t) - V((0, 0, 0.16 * 4 * t * (1 - t)))
            At(k, p).ring((0, 0, 0), 0.036, 0.009, STEEL, IRON, 6, 4, axis="y" if i % 2 else "z")
    a = At(k, (2.30, y - 0.02, Z + 0.62), rot=Matrix.Rotation(0.10, 3, "Y"))
    a.box((0, 0, 0), (0.72, 0.035, 0.24), DECK, WOOD, bevel=0.01)
    a.text("KAPALI", 0.16, (0, 0.019, 0), PAINT, RED, right=(-1, 0, 0), thick=0.005)
    a.text("KAPALI", 0.16, (0, -0.019, 0), PAINT, RED, right=(1, 0, 0), thick=0.005)
    k.solid((2.30, y, Z + 0.55), (1.60, 0.14, 1.30))


def lean(s, names):
    """The whole ship over the main deck leans to port; its collision too."""
    f = lambda y, z: y + LEAN * max(0.0, z - Z)
    for k in s.kits:
        if k.name in names:
            k.v[:] = [V((v[0], f(v[1], v[2]), v[2])) for v in k.v]      # new vectors: some are shared
            for b in s.boxes.get(k.name, []):
                c = b[0]
                if c[2] - b[1][2] / 2 > Z * 100 - 45:                 # not the floor of the main deck
                    c[1] = round(-f(-c[1] / 100, c[2] / 100) * 100, 1)


def main():
    s = Ship("Drunkard", 2.0)
    h = s.mesh("SM_Boat_Antique")
    hull(h)
    castle(h)
    rig(h)
    outside(h)
    dark_glass(h, (0.20, 0.17, 0.10))
    i = s.mesh("SM_Ship_Antique_Interior", 7000)
    tavern(i)
    deck_things(i)
    n = s.mesh("SM_Ship_Antique_NightKit")
    night(n)
    lean(s, [k.name for k in s.kits])
    boarding(s)
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("bar", (-3.95, 0, 2.88), "#FFB460", 950, 430, cone=76, shadow=True)
    s.light("bar_back", (-6.0, 0, 2.85), "#FFB460", 750, 370, cone=86)
    s.light("glow", (-3.95, 0, 2.91), "#FFB460", 160, 150)                                  # the beams round the wheel of candles
    s.light("waist", (0.9, -0.8, 3.30), "#FFB860", 1700, 440)
    s.light("poop", (-5.2, 0.0, 5.40), "#FFC070", 900, 370)
    s.trader((-6.28, 0.0, Z), 0, (-5.92, 0.0, Z + 0.92), (1.55, 1.90, 1.84))
    pier = [(2.30, -5.7), (2.30, -3.2), (2.30, -0.7)]
    s.walk("customer", pier + [(0.6, -0.95), (-1.0, -0.95), (-2.4, -0.90), (-3.6, -0.60), (-4.7, 0.0)])
    s.walk("poop", pier + [(2.0, 0.9), (1.9, 2.05), (1.0, 2.10), (-2.4, 2.20), (-3.2, 1.6), (-4.2, 0.6), (-5.6, 0.0)])
    s.walk("fore", pier + [(2.6, -1.35), (3.3, -1.35), (4.5, -1.35), (5.1, -1.1), (6.0, -0.95)])
    s.walk("other_side", pier + [(2.30, 2.0), (2.30, 3.8)], must_fail=True)
    s.finish(8 if "fast" in sys.argv else 20)
    e = Z + 1.62
    shots(s, "drunkard", [("out", (13.0, -13.0, 6.5), (0.3, 0, 2.9), 36), ("other", (-14.0, 11.5, 8.0), (-0.6, 0, 2.7), 36), ("side", (0, -26, 4.2), (0.2, 0, 3.8), 40), ("door", (-2.6, -0.9, e), (-6.0, 0.15, Z + 1.05), 18),
                          ("trader", (-3.75, -0.05, e), (-6.2, 0, Z + 1.05), 21), ("tavern2", (-6.4, -1.8, e + 0.1), (-2.9, 0.6, Z + 0.95), 18), ("waist", (3.6, 0.6, e + 0.5), (-1.8, -0.4, Z + 1.2), 19), ("fore", (-1.9, -1.0, e + 0.1), (4.6, 0.2, Z + 0.9), 20),
                          ("poop", (-2.8, 0.9, UP + 1.65), (-6.6, 0.0, UP + 0.7), 18), ("night", (12.5, -11.5, 5.2), (0.3, 0, 2.9), 36), ("tavern_n", (-2.6, -0.9, e), (-6.0, 0.15, Z + 1.05), 18)],
          [(-6.28, 0, Z), (1.6, 0.6, Z), (-0.9, -1.1, Z), (-4.6, 0.9, UP)], night=("night", "tavern_n"))


if __name__ == "__main__":
    main()
