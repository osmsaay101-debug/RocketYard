"""
G-50: "Stoner" - painted hippie houseboat: bamboo, tie-dye awning, flowers, beanbags, lanterns. Shared parts: build_ship_mafia_g50.py.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_ship_stoner_g50.py -- [pictures: all | none | names...] [fast]

Plan (metres in the frame, waterline 0.25, pier top 1.15):
  x -7.2 .. 7.5, half beam 2.92    main deck and cabin floor 0.80    ceiling 3.26    terrace 3.42
  opening x 1.60 .. 3.10 on both sides, right in front of the bamboo counter (x 4.15 .. 4.80) under the awning; the trader looks aft
  G-299: no plant on board that could be taken for weed. In their places: records and a player, a toy bus, sand jars, peace signs, dream catchers, macrame, beads, flowers
  cabin x -6.7 .. -1.9 with its door in the front wall, stairs along the port side (foot x 1.45, top x -1.75) to the terrace on its roof
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_mafia_g50 import *  # noqa: E402,F403
from build_ship_mafia_g50 import TAU, lerp, shade, table  # noqa: E402

Z, CEIL, UP = 0.80, 3.26, 3.42
GAP = (1.60, 3.10)
BAM, BAM2 = lin("#C9A85A", 1.35), lin("#A8904A", 1.3)
TEAL, ORANGE, YELLOW, PINK, PURPLE, LIME = lin("#2F9A92", 1.3), lin("#E07B2E", 1.25), lin("#EDBE3C", 1.25), lin("#D9548A", 1.25), lin("#7A4FA0", 1.35), lin("#8FB83A", 1.25)
SKY, WHITE, RUST = lin("#5FB3C9", 1.25), lin("#EFE6D0", 1.2), lin("#A8432A", 1.3)
RAINBOW = [RUST, ORANGE, YELLOW, LIME, TEAL, PURPLE, PINK]
W = [(-6.7, 2.12), (-4.3, 2.42), (-1.9, 2.50)]
half_w = table(W)


def bamboo(k, a, b, r=0.035, tint=BAM, node=0.42, seg=7):
    """Bamboo pole with its rings."""
    a, b = V(a), V(b)
    d = b - a
    L = d.length
    n = max(1, round(L / node))
    P = [(0.0, 0.0), (r, 0.0)]
    for i in range(1, n):
        z = L * i / n
        P += [(r * 0.96, z - 0.02), (r * 1.18, z), (r * 0.96, z + 0.02)]
    P += [(r * 0.98, L), (0.0, L)]
    k.lathe(P, a, VARNISH, shade(tint, k.r.uniform(0.82, 1.15)), seg, d.to_track_quat("Z", "Y").to_matrix())


def lash(k, p, r=0.05, tint=lin("#B49F79", 1.1)):
    k.lathe([(r * 0.8, -0.045), (r * 1.12, -0.03), (r * 0.98, -0.01), (r * 1.14, 0.012), (r * 0.8, 0.045)], p, FABRIC, tint, 7)


def flower(a, r, tint, eye=YELLOW, petals=7, slot=PAINT, d=0.004):
    """Painted flower in the plane of a (looks to its +z)."""
    for i in range(petals):
        w = TAU * i / petals
        c, s = math.cos(w), math.sin(w)
        P = [(0.18, 0.0), (0.45, 0.20), (0.78, 0.22), (0.98, 0.10), (0.98, -0.10), (0.78, -0.22), (0.45, -0.20)]
        a.flat([((x * c - y * s) * r, (x * s + y * c) * r, d) for x, y in P], slot, shade(tint, 1.0 if i % 2 else 0.86))
    a.disc((0, 0, d + 0.003), r * 0.27, r * 0.27, slot, eye, seg=10)


def peace(a, r, t, slot, tint, seg=22, sides=6):
    """Peace sign in the plane x-z of a."""
    a.ring((0, 0, 0), r, t, slot, tint, seg, sides, axis="y")
    for q in (math.pi / 2, -math.pi / 2, -math.pi * 0.25, -math.pi * 0.75):
        a.pipe([(0, 0, 0), (r * math.cos(q), 0, r * math.sin(q))], t * 0.9, slot, tint, sides)


def tiedye(u, v, turns=1.6, arms=1):
    """Colour of a spiral at u, v = -1 .. 1."""
    q = math.hypot(u, v) * turns + arms * math.atan2(v, u) / TAU
    n = len(RAINBOW)
    t = (q % 1.0) * n
    i = int(t)
    a, b, f = RAINBOW[i % n], RAINBOW[(i + 1) % n], t - i
    k = 0.92 + 0.16 * math.sin(7 * u + 5 * v) * math.sin(9 * v - 4 * u)
    return tuple(min(1.0, lerp(p, q_, f) * k + 0.02) for p, q_ in zip(a, b))


def dyed(k, a, b, c, d, nu, nv, sag, turns=1.6, two=True, wave=0.0):
    a, b, c, d = V(a), V(b), V(c), V(d)
    rows = [[a.lerp(b, i / nu).lerp(d.lerp(c, i / nu), j / nv) - V((0, 0, sag * 4 * (j / nv) * (1 - j / nv) * (0.55 + 0.45 * math.sin(math.pi * i / nu)) + wave * math.sin(i * 2.1)))
             for i in range(nu + 1)] for j in range(nv + 1)]
    k.sheet_of(rows, FABRIC, W1, n=(0, 0, 1), two=two, tints=lambda j, i: tiedye(2 * i / nu - 1, (2 * j / nv - 1), turns))


def fringe(k, a, b, n, h, tints, sag=0.0, pom=True):
    """Row of rag flaps hanging from a-b."""
    a, b = V(a), V(b)
    d = (b - a) / n
    w = V((-d.y, d.x, 0)).normalized()
    at = lambda t: a.lerp(b, t) - V((0, 0, sag * 4 * t * (1 - t)))
    for i in range(n):
        p, q = at((i + 0.03) / n), at((i + 0.97) / n)
        m = (p + q) / 2
        t = tints[i % len(tints)]
        z = V((0, 0, h * k.r.uniform(0.85, 1.1)))
        k.sheet_of([[p, m, q], [p - z * 0.6 + w * 0.02, m - z * 0.72 + w * 0.03, q - z * 0.6 + w * 0.02], [p.lerp(m, 0.55) - z * 0.93, m - z, q.lerp(m, 0.55) - z * 0.93]], FABRIC, t, n=w, two=True)
        if pom:
            k.ball(m - z - V((0, 0, 0.02)), 0.026, FABRIC, tints[(i + 2) % len(tints)], 6)


def beanbag(k, c, r, tint, yaw=0.0, tint2=None):
    """Slumped bag with a seat pressed into it; its back is at -x."""
    a = At(k, c, yaw)
    n, tint2 = 14, tint2 or tint
    rows = []
    for j, (q, z) in enumerate(((0.55, 0.0), (0.92, 0.03), (1.0, 0.16), (0.96, 0.30), (0.80, 0.44), (0.56, 0.54), (0.30, 0.58), (0.0, 0.59))):
        row = []
        for i in range(n + 1):
            w = TAU * i / n
            x, y = q * math.cos(w), q * math.sin(w)
            lift = max(0.0, -x) * 0.62 * (z / 0.59)
            dent = -0.24 * math.exp(-((x - 0.15) ** 2 + y * y) / 0.22) * (z / 0.59) ** 2
            row.append(a.p((x * r, y * r * 0.96, (z + lift + dent) * r * 1.05 + 0.012 * math.sin(5 * w + j) * (0 < j < 7))))
        rows.append(row)
    k.sheet_of(rows, FABRIC, tint, outward=a.p((0, 0, r * 0.2)), tints=lambda j, i: shade(tint if (i // 2) % 2 else tint2, 1.0))


def nub(k, p, r, slot, tint, seg=5, squash=1.0):
    """Small bead: two pyramids with soft shading, 2 x seg triangles."""
    b, o = len(k.v), k.some()
    p = V(p)
    P = [p - V((0, 0, r * squash))] + [p + V((r * math.cos(TAU * i / seg), r * math.sin(TAU * i / seg), 0)) for i in range(seg)] + [p + V((0, 0, r * squash))]
    for i, q in enumerate(P):
        k.v.append(q)
        k.uv.append((o[0] + r * i, o[1] + q.z))
        k.uv1.append((0.0, 0.0))
        k.col.append((*tint, 1.0))
    for i in range(seg):
        m, n = b + 1 + i, b + 1 + (i + 1) % seg
        for f in ((b, n, m), (b + seg + 1, m, n)):
            k.f.append(f)
            k.slot.append(SLOTS.index(slot))
            k.smooth.append(True)


def sand_jar(a, c, r=0.055, h=0.15, tints=RAINBOW, lid=OAK, seed=0, string=True):
    """Glass jar with layers of coloured sand and a cork."""
    b = a.at(c)
    m, rows, col = len(tints), [], []
    for j in range(m + 1):
        z = lambda i: h * 0.74 * j / m + (0.009 * math.sin(2 * TAU * i / 8 + j * 1.9 + seed) if 0 < j < m else 0.0)
        row = [b.p((r * math.cos(TAU * i / 8), r * math.sin(TAU * i / 8), z(i))) for i in range(9)]
        for t in ((j - 1,) if j == m else (0,) if j == 0 else (j - 1, j)):
            rows.append(row)
            col.append(tints[t])
    a.k.sheet_of(rows, FABRIC, W1, outward=b.p((0, 0, h * 0.4)), tints=lambda j, i: col[j])
    b.lathe([(r * 1.0, h * 0.73), (r * 1.02, h * 0.78), (r * 0.80, h * 0.88), (r * 0.80, h * 0.92)], (0, 0, 0), GLASS, (0.70, 0.80, 0.76), 8)
    b.lathe([(r * 0.70, h * 0.90), (r * 0.76, h * 1.04), (0, h * 1.05)], (0, 0, 0), DECK, lid, 8)
    if string:
        b.ring((0, 0, h * 0.89), r * 0.82, 0.004, FABRIC, WHITE, 8, 3)


def bloom(k, p, d, r, tint, eye=YELLOW, petals=7, cup=0.22):
    """Flower head that looks along d; its petals are cupped and have a back."""
    a = At(k, p, rot=V(d).normalized().to_track_quat("Z", "Y").to_matrix())
    for i in range(petals):
        w = TAU * i / petals
        c, s = math.cos(w), math.sin(w)
        rows = [[a.p(((x * c - y * s) * r, (x * s + y * c) * r, z * r)) for y in (-b, b)] for x, b, z in ((0.12, 0.05, 0.0), (0.68, 0.23, cup * 0.55), (1.0, 0.10, cup))]
        e = 1.0 if i % 2 else 0.88
        k.sheet_of(rows, FABRIC, tint, n=a.R @ V((0, 0, 1)), tints=lambda j, _: shade(tint, e * (0.70, 1.0, 1.1)[j]))
        k.sheet_of(rows[::2], FABRIC, tint, n=a.R @ V((0, 0, -1)), tints=lambda j, _: shade(tint, e * (0.6, 0.85)[j]))
    a.lathe([(0.25 * r, 0.02 * r), (0.19 * r, 0.16 * r), (0, 0.21 * r)], (0, 0, 0), FABRIC, eye, 6)


def blooms(k, c, h, seed, tints, n=8, spread=0.18, r=0.07, look=None):
    """Bunch of flowers that grows out of c: stems, heads, a few round leaves. look: the way the heads lean."""
    q, c = random.Random(seed), V(c)
    for i in range(n):
        w = 2.4 * i + q.uniform(-0.2, 0.2)
        e = V((math.cos(w), math.sin(w), 0)) * spread * math.sqrt((i + 0.3) / n)
        t = c + e + V((0, 0, h * q.uniform(0.86, 1.0) * (1 - 0.30 * i / n)))
        k.pipe([c + e * 0.25, c + e * 0.55 + V((0, 0, (t.z - c.z) * 0.55)), t], 0.007, FABRIC, shade(LEAF, q.uniform(0.8, 1.2)), 4)
        bloom(k, t, e.normalized() * 0.55 + V((0, 0, 0.8)) + V(look or (0, 0, 0)), r * q.uniform(0.85, 1.15), tints[i % len(tints)], ORANGE if tints[i % len(tints)] == YELLOW else YELLOW)
        if i % 2:
            leaf(k, c + e * 0.3 + V((0, 0, h * 0.08)), (math.cos(w + 0.9), math.sin(w + 0.9), 0.9), h * 0.42, h * 0.16, shade(LEAF, q.uniform(0.8, 1.25)), 1.3, 3)


def flowerpot(k, c, h, seed, tints, pot=RUST, band=WHITE, potr=0.14, n=9, look=None):
    """Painted clay pot with a band of dots, full of flowers."""
    c = V(c)
    k.lathe([(0, 0), (potr * 0.78, 0), (potr, potr * 1.45), (potr * 1.12, potr * 1.47), (potr * 1.12, potr * 1.8), (potr * 0.94, potr * 1.8), (potr * 0.92, potr * 1.60)], c, STEEL, pot, 12)
    At(k, c).disc((0, 0, potr * 1.62), potr * 0.93, potr * 0.93, FABRIC, lin("#3A2A1C", 1.2), seg=12)
    k.lathe([(potr * 0.885, potr * 0.55), (potr * 0.90, potr * 0.57), (potr * 0.958, potr * 1.02), (potr * 0.945, potr * 1.04)], c, PAINT, band, 12)
    for i in range(9):
        w = TAU * (i + 0.5) / 9
        nub(k, c + V((potr * 0.92 * math.cos(w), potr * 0.92 * math.sin(w), potr * 0.80)), potr * 0.14, PAINT, RAINBOW[i % 7], 6)
    blooms(k, c + V((0, 0, potr * 1.62)), h, seed, tints, n, potr * 1.45, potr * 0.52, look)


def feather(k, p, d, side, L, w, tint, tip):
    """Hangs from p along d; side = across it."""
    p, d, side = V(p), V(d).normalized(), V(side).normalized()
    nn = d.cross(side)
    rows = []
    for t, b in ((0.0, 0.05), (0.14, 0.62), (0.45, 1.0), (0.76, 0.82), (1.0, 0.04)):
        q = p + d * L * t + nn * L * 0.10 * t * t
        rows.append([q - side * w / 2 * b - d * L * 0.05 * b, q + nn * 0.002, q + side * w / 2 * b - d * L * 0.05 * b])
    k.sheet_of(rows, FABRIC, tint, n=nn, two=True, tints=lambda j, i: shade(tip if j > 2 else tint, 0.72 if i == 1 else 1.05))


def catcher(k, c, r, yaw, ring=RUST, tints=(PINK, YELLOW, TEAL), n=8, tail=0.9):
    """Dream catcher: wound hoop, woven net, beads and feathers. It hangs across x of yaw and looks along y."""
    a = At(k, c, yaw)
    a.ring((0, 0, 0), r, r * 0.065, FABRIC, ring, 18, 5, axis="y")
    for i in range(6):                                           # winding
        w = TAU * (i + 0.5) / 6
        a.pipe([(r * math.cos(w + q), 0, r * math.sin(w + q)) for q in (-0.12, 0.12)], r * 0.080, FABRIC, tints[i % len(tints)], 5)
    at = lambda q, w: (q * r * math.cos(w), 0, q * r * math.sin(w))
    R = (0.97, 0.76, 0.54, 0.34, 0.17)
    for m in range(4):                                           # every round hangs in the middle of the one before
        P = []
        for i in range(n):
            P += [at(R[m], TAU * (i + 0.5 * m) / n), at(R[m + 1], TAU * (i + 0.5 * m + 0.5) / n)]
        a.pipe(P, max(0.0022, r * 0.011), FABRIC, WHITE, 3, closed=True)
    a.ball((0, 0, 0), r * 0.10, BRASS, GOLD, 8)
    a.ring((0, 0, 0), r * 0.17, r * 0.018, BRASS, GOLD, 9, 3, axis="y")
    for i in range(3):
        nub(k, a.p(at(0.54, TAU * (i * 3 + 1) / n)), r * 0.060, PAINT, tints[i % len(tints)], 6)
    a.pipe([(0, 0, r), (0, 0, r * 1.55)], 0.005, FABRIC, WHITE, 4)
    for i, q in enumerate((-0.80, -0.42, 0.0, 0.42, 0.80)):
        z = -math.sqrt(1 - q * q) * r
        L = r * tail * (1.0 - 0.42 * abs(q))
        a.pipe([(q * r, 0, z), (q * r, 0, z - L * 0.55)], 0.0035, FABRIC, WHITE, 3)
        nub(k, a.p((q * r, 0, z - L * 0.28)), r * 0.065, PAINT, tints[i % len(tints)], 6)
        nub(k, a.p((q * r, 0, z - L * 0.50)), r * 0.080, BRASS if i % 2 else PAINT, GOLD if i % 2 else SKY, 6)
        feather(k, a.p((q * r, 0, z - L * 0.52)), (0, 0, -1), a.R @ Matrix.Rotation(0.35 * (i - 2), 3, "Z") @ V((1, 0, 0)), r * 0.95, r * 0.30, WHITE if i % 2 else tints[i // 2], tints[(i // 2 + 1) % len(tints)] if i % 2 else shade(tints[i // 2], 0.5))


def macrame(k, a, b, h, n, tint=WHITE, bead=RUST):
    """Knotted cord work that hangs from a-b, longest in the middle."""
    a, b = V(a), V(b)
    z = h * 0.17
    at = lambda i, j: a.lerp(b, min(1.0, max(0.0, (i + 0.5 * (j % 2)) / n))) - V((0, 0, z * j))
    for j in range(3):
        k.pipe([at(i // 2 + (i % 2 and j % 2), j + i % 2) for i in range(2 * n + 1)], 0.0042, FABRIC, tint, 3)
        for i in range(n):
            nub(k, at(i, j + 1), 0.0125, FABRIC, shade(tint, 0.9), 4)
    for i in range(n):
        p = at(i, 3)
        t = (i + 0.5) / n
        L = (h - 3 * z) * (0.45 + 0.55 * math.sin(math.pi * t)) * (1.0 if i % 2 else 0.8)
        k.pipe([p, p - V((0, 0, L))], 0.0075, FABRIC, shade(tint, 0.95 if i % 2 else 0.82), 4, r2=0.013)
        if i % 3 == 1:
            nub(k, p - V((0, 0, 0.022)), 0.018, PAINT, bead, 6)


def beads(k, p, L, seed, tints=RAINBOW, gap=0.068):
    """String of wooden beads."""
    p = V(p)
    k.pipe([p, p - V((0, 0, L))], 0.0028, FABRIC, WHITE, 3)
    for i in range(max(1, int(L / gap))):
        q = i + seed
        nub(k, p - V((0, 0, L - gap * i - 0.01)), (0.021, 0.014, 0.017)[q % 3], (PAINT, VARNISH, PAINT)[q % 3], tints[(q * 2 + seed) % len(tints)] if q % 3 != 1 else BAM, 5, (1.0, 1.5, 1.0)[q % 3])


def chimes(k, c, r=0.09, n=6):
    """Wind chime of brass tubes under a painted disc."""
    c = V(c)
    k.lathe([(0, -0.012), (r * 1.15, -0.012), (r * 1.15, 0.006), (0, 0.012)], c, VARNISH, RUST, 12)
    k.pipe([c, c + V((0, 0, 0.20))], 0.004, FABRIC, WHITE, 3)
    for i in range(n):
        w = TAU * i / n
        p = c + V((r * math.cos(w), r * math.sin(w), -0.07))
        k.pipe([p + V((0, 0, 0.07)), p], 0.002, FABRIC, WHITE, 3)
        k.pipe([p, p - V((0, 0, 0.20 + 0.035 * i))], 0.011, BRASS, GOLD if i % 2 else CHROME, 6, caps=True)
    k.pipe([c, c - V((0, 0, 0.42))], 0.002, FABRIC, WHITE, 3)
    k.lathe([(0, -0.012), (0.045, -0.008), (0.045, 0.008), (0, 0.012)], c - V((0, 0, 0.21)), VARNISH, BAM2, 9)
    bloom(k, c - V((0, 0, 0.45)), (0.3, 1, 0), 0.06, PINK, petals=6)


def cloth_roll(k, p, d, r, L, tints):
    """Rolled up cloth: the layers show at its ends."""
    P, col = [], []
    edge = [(0.0, 0), (0.30, 1), (0.62, 0), (1.0, 1)]
    for z in (0.0, L):
        ring = []
        for (q0, _), (q1, t) in zip(edge, edge[1:]):
            ring += [(q0 * r, z, t), (q1 * r, z, t)]
        ring = ring if z == 0 else ring[::-1]
        if z:
            m = len(tints)
            for i in range(m):
                P += [(r * (1.0 if 0 < i else 0.98), L * i / m), (r, L * (i + 1) / m)]
                col += [tints[i]] * 2
        P += [(q, w) for q, w, _ in ring]
        col += [tints[0] if t else shade(tints[1], 0.8) for _, _, t in ring]
    k.lathe(P, p, FABRIC, W1, 8, V(d).normalized().to_track_quat("Z", "Y").to_matrix(), tints=lambda j: col[j])
    a = At(k, p, rot=V(d).normalized().to_track_quat("Z", "Y").to_matrix())
    a.ring((0, 0, L * 0.62), r * 1.01, 0.006, FABRIC, WHITE, 8, 3)


def pinwheel(k, p, d, r, t1, t2):
    """Paper windmill at p that looks along d."""
    a = At(k, p, rot=V(d).normalized().to_track_quat("Z", "Y").to_matrix())
    for i in range(8):
        w = TAU * i / 8
        at = lambda q, u, z: a.p((q * r * math.cos(w + u), q * r * math.sin(w + u), z * r))
        k.sheet_of([[at(0.05, 0, 0.0), at(0.05, 0.6, 0.05)], [at(0.62, -0.05, 0.0), at(0.55, 0.62, 0.20)], [at(1.0, 0.0, 0.0), at(0.80, 0.50, 0.24)]], FABRIC, t2 if i % 2 else t1, n=a.R @ V((0, 0, 1)), two=True)
    a.ball((0, 0, 0.10 * r), 0.13 * r, PAINT, YELLOW, 8)


def peace_stand(k, c, r, yaw, tint, wood=OAK):
    """Peace sign on a turned foot."""
    a = At(k, c, yaw)
    a.lathe([(0, 0), (r * 0.55, 0), (r * 0.55, r * 0.10), (r * 0.40, r * 0.16), (r * 0.14, r * 0.22), (r * 0.12, r * 0.34)], (0, 0, 0), VARNISH, wood, 12)
    peace(a.at((0, 0, r * 1.38)), r, r * 0.095, PAINT, tint, 20, 5)
    return a.at((0, 0, r * 1.38))


def toy_bus(a, low=ORANGE, top=WHITE):
    """Round little camper bus out of tin, 0.56 long, front at +x."""
    A, B, K, n = 0.28, 0.115, 0.35, 20
    pane = (0.055, 0.12, 0.15)
    f = lambda w: math.copysign(abs(w) ** K, w)
    loop = lambda sa, sb, z: [a.p((A * sa * f(math.cos(TAU * i / n)), B * sb * f(math.sin(TAU * i / n)), z)) for i in range(n + 1)]
    nose = lambda y, sa=1.0: A * sa * (1 - min(1.0, abs(y) / B) ** (2 / K)) ** (K / 2)
    mid = a.p((0, 0, 0.16))
    a.k.sheet_of([loop(*q) for q in ((0, 0, 0.045), (0.93, 0.90, 0.045), (0.985, 0.97, 0.06), (1, 1, 0.10), (1, 1, 0.168))], PAINT, low, outward=mid)
    a.k.sheet_of([loop(*q) for q in ((1, 1, 0.168), (0.985, 0.975, 0.172), (0.955, 0.92, 0.235), (0.93, 0.88, 0.262), (0.86, 0.80, 0.283), (0.70, 0.62, 0.294), (0, 0, 0.299))], PAINT, top, outward=mid)
    a.k.pipe(loop(1.004, 1.01, 0.168)[:-1], 0.0045, BRASS, CHROME, 4, closed=True)
    v = lambda z: 0.012 + 0.092 * ((z - 0.07) / 0.098) ** 1.25                     # the light V on the nose
    Z_ = (0.070, 0.095, 0.120, 0.145, 0.166)
    a.k.sheet_of([[a.p((nose(v(z) * q / 3) + 0.0025, v(z) * q / 3, z)) for q in range(-3, 4)] for z in Z_], PAINT, top, n=a.R @ V((1, 0, 0)))
    for s in (-1, 1):
        a.pipe([(nose(v(z)) + 0.003, s * v(z), z) for z in Z_], 0.0035, BRASS, CHROME, 4)
        a.box((0.2675, s * 0.046, 0.206), (0.012, 0.078, 0.050), GLASS, pane, rot=(0, -0.13, s * 0.10), bevel=0)
        a.box((-0.2655, s * 0.030, 0.206), (0.012, 0.058, 0.044), GLASS, pane, rot=(0, 0.13, -s * 0.03), bevel=0)
        for x, w in ((-0.180, 0.082), (-0.085, 0.082), (0.010, 0.082), (0.120, 0.095)):
            a.box((x, s * 0.1045, 0.206), (w, 0.012, 0.048), GLASS, pane, rot=(s * 0.09, 0, 0), bevel=0)
        a.box((0.066, s * 0.1145, 0.115), (0.003, 0.004, 0.100), PAINT, shade(low, 0.45), bevel=0)      # joint and handle of the door
        a.box((0.084, s * 0.1185, 0.150), (0.024, 0.006, 0.006), BRASS, CHROME, bevel=0)
        a.lathe([(0.024, -0.012), (0.026, 0.006), (0.020, 0.011)], (0.272, s * 0.076, 0.105), BRASS, CHROME, 10, rot=(0, math.pi / 2, 0))
        a.lathe([(0.021, 0.008), (0.012, 0.014), (0, 0.016)], (0.272, s * 0.076, 0.105), PAINT, lin("#FFF0C0", 1.25), 10, rot=(0, math.pi / 2, 0))
        a.ball((-0.272, s * 0.085, 0.120), 0.012, PAINT, RUST, 6)
        for x in (-0.165, 0.165):
            a.lathe([(0.034, -0.02), (0.043, -0.012), (0.043, 0.012), (0.034, 0.02), (0, 0.02)], (x, s * 0.099, 0.043), FABRIC, LACQ, 10, rot=(math.pi / 2, 0, 0))
            a.disc((x, s * 0.1195, 0.043), 0.028, 0.028, PAINT, top, n=(0, s, 0), seg=12)
            a.lathe([(0.013, 0.0), (0.010, 0.006), (0, 0.008)], (x, s * 0.1195, 0.043), BRASS, CHROME, 8, rot=(-s * math.pi / 2, 0, 0))
        side = Matrix((V((-s, 0, 0)), V((0, 0, 1)), V((0, s, 0)))).transposed()
        for x, r, t, e in ((-0.215, 0.036, PINK, YELLOW), (-0.030, 0.046, YELLOW, RUST), (0.135, 0.030, WHITE, PURPLE)):
            flower(At(a.k, a.p((x, s * 0.1155, 0.112)), rot=a.R @ side), r, t, e, 7)
        peace(a.at((-0.115, s * 0.117, 0.112)), 0.032, 0.0045, PAINT, SKY, 12, 3)
    for x in (-1, 1):
        a.pipe([(x * 0.235, -0.122, 0.060), (x * 0.283, -0.092, 0.060), (x * 0.294, 0, 0.060), (x * 0.283, 0.092, 0.060), (x * 0.235, 0.122, 0.060)], 0.0085, BRASS, CHROME, 6, caps=True)
    bloom(a.k, a.p((nose(0) + 0.007, 0, 0.128)), a.R @ V((1, 0, 0)), 0.030, YELLOW, ORANGE, 8, 0.12)
    for x in (-0.13, 0.11):                                        # rack with a board and a case on the roof
        a.pipe([(x, -0.078, 0.280), (x, -0.078, 0.312), (x, 0.078, 0.312), (x, 0.078, 0.280)], 0.0045, BRASS, CHROME, 4)
    a.cushion((0.0, -0.036, 0.325), (0.44, 0.082, 0.018), VARNISH, SKY, seg=3)
    a.box((0.0, -0.036, 0.3262), (0.40, 0.016, 0.0180), VARNISH, YELLOW, bevel=0)
    a.box((-0.02, 0.044, 0.338), (0.13, 0.062, 0.042), VARNISH, RUST, bevel=0.007)
    a.box((-0.02, 0.044, 0.338), (0.012, 0.065, 0.045), VARNISH, BAM2, bevel=0)


def record_player(a, tint=PINK):
    """Suitcase player, open, with a record on it; its front at +x."""
    a.box((0.02, 0, 0.055), (0.32, 0.40, 0.11), PAINT, tint, bevel=0.014)
    a.box((0.02, 0, 0.1105), (0.285, 0.365, 0.004), FABRIC, WHITE, bevel=0)
    b = a.at((-0.150, 0, 0.115))
    b.box((-0.022, 0, 0.150), (0.055, 0.40, 0.30), PAINT, tint, rot=(0, -0.10, 0), bevel=0.014)
    b.box((0.008, 0, 0.151), (0.006, 0.35, 0.25), FABRIC, WHITE, rot=(0, -0.10, 0), bevel=0)
    flower(At(a.k, b.p((0.0125, 0, 0.15)), rot=b.R @ Matrix.Rotation(-0.10, 3, "Y") @ Matrix((V((0, 1, 0)), V((0, 0, 1)), V((1, 0, 0)))).transposed()), 0.095, YELLOW, RUST, 8)
    c = a.p((0.025, -0.035, 0.112))
    g = (LACQ, shade(LACQ, 2.4))
    P = [(0.150, 0.0), (0.150, 0.012)] + [(q, 0.012) for q in (0.148, 0.120, 0.120, 0.112, 0.112, 0.084, 0.084, 0.076, 0.076, 0.050)]
    a.k.lathe(P, c, VARNISH, W1, 20, a.R, tints=lambda j: g[1] if j in (4, 5, 8, 9) else g[0])
    a.k.lathe([(0.050, 0.0125), (0.018, 0.0125), (0.018, 0.0125), (0, 0.0125)], c, PAINT, W1, 14, a.R, tints=lambda j: ORANGE if j < 2 else YELLOW)
    a.lathe([(0.005, 0.012), (0.004, 0.024), (0, 0.026)], (0.025, -0.035, 0.112), BRASS, CHROME, 6)
    a.lathe([(0.026, 0), (0.024, 0.022), (0.010, 0.030), (0, 0.030)], (-0.085, 0.155, 0.112), BRASS, CHROME, 10)
    a.pipe([(-0.085, 0.155, 0.146), (0.045, 0.145, 0.146), (0.090, 0.085, 0.136)], 0.0055, BRASS, CHROME, 5)
    a.box((0.096, 0.077, 0.133), (0.034, 0.018, 0.012), PAINT, LACQ, rot=(0, 0.1, -0.9), bevel=0.003)
    for i, t in enumerate((TEAL, YELLOW)):
        a.lathe([(0.016, 0), (0.014, 0.014), (0, 0.016)], (0.135, 0.130 + 0.04 * i, 0.112), PAINT, t, 8)
    for y in (-0.13, 0.13):
        a.box((0.183, y, 0.095), (0.008, 0.030, 0.030), BRASS, GOLD, bevel=0.002)
    a.pipe([(0.178, -0.055, 0.055), (0.205, -0.045, 0.055), (0.205, 0.045, 0.055), (0.178, 0.055, 0.055)], 0.007, VARNISH, DARKW, 5)


def loudspeaker(a, h=0.54, tint=TEAL):
    a.box((0, 0, h / 2), (0.24, 0.28, h), VARNISH, tint, bevel=0.012)
    a.box((0.118, 0, h / 2), (0.012, 0.235, h - 0.05), FABRIC, lin("#C9A070", 1.2), bevel=0.003)
    axis = (0, math.pi / 2, 0)
    for z, r in ((h * 0.33, 0.098), (h * 0.76, 0.055)):
        a.ring((0.126, 0, z), r, 0.008, BRASS, GOLD, 14, 4, axis="x")
        a.lathe([(r * 0.95, 0.002), (r * 0.86, 0.013), (r * 0.74, 0.010), (r * 0.34, 0.001), (r * 0.30, 0.010), (0, 0.018)], (0.124, 0, z), FABRIC, shade(LACQ, 1.7), 14, rot=axis)
    a.lathe([(0.013, 0), (0.011, 0.012), (0, 0.013)], (0.124, 0.075, h * 0.93), BRASS, GOLD, 8, rot=axis)


def record_box(a, r):
    """Open crate with records in their sleeves."""
    a.box((0, 0, 0.012), (0.33, 0.40, 0.02), DECK, shade(OAK, 0.6), bevel=0)
    for z in (0.055, 0.150):
        for s in (-1, 1):
            a.box((s * 0.165, 0, z), (0.018, 0.42, 0.080), DECK, shade(YELLOW, r.uniform(0.8, 1.05)), bevel=0.004)
            a.box((0, s * 0.200, z), (0.33, 0.018, 0.080), DECK, shade(YELLOW, r.uniform(0.8, 1.05)), bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.box((sx * 0.148, sy * 0.182, 0.10), (0.028, 0.028, 0.19), DECK, shade(YELLOW, 0.7), bevel=0)
    T = [PURPLE, YELLOW, SKY, RUST, WHITE, TEAL, PINK, ORANGE, WHITE, PURPLE, YELLOW, PINK, TEAL]
    for i, t in enumerate(T):
        q = i / (len(T) - 1)
        lean = lerp(-0.30, 0.10, q)
        b = At(a.k, a.p((lerp(-0.085, 0.125, q), r.uniform(-0.015, 0.015), 0.024)), rot=a.R @ Matrix.Rotation(lean, 3, "Y"))
        b.box((0, 0, 0.155 + 0.008 * (i % 3)), (0.007, 0.315, 0.315), FABRIC, t, bevel=0)
        if i % 4 == 2:                                             # the record looks out
            b.lathe([(0.148, -0.0012), (0.148, 0.0012)], (0, 0.012, 0.195), VARNISH, LACQ, 18, rot=(0, math.pi / 2, 0))
            for s in (-1, 1):
                b.disc((s * 0.0013, 0.012, 0.195), 0.148, 0.148, VARNISH, LACQ, n=(s, 0, 0), seg=18)
    for j, t in enumerate((RUST, ORANGE, YELLOW, WHITE, SKY, PURPLE)):  # cover of the first one
        b.disc((0.0042 + 0.0006 * j, 0, 0.175), 0.125 - 0.021 * j, 0.125 - 0.021 * j, FABRIC, t, n=(1, 0, 0), seg=16)


def lava(a, c, light="#FF5AA0", s=1.0, metal=CHROME):
    b = a.at(c)
    b.lathe([(0.065 * s, 0), (0.045 * s, 0.05 * s), (0.055 * s, 0.09 * s)], (0, 0, 0), BRASS, metal, 10)
    b.lathe([(0.055 * s, 0.09 * s), (0.060 * s, 0.15 * s), (0.045 * s, 0.26 * s), (0.028 * s, 0.34 * s)], (0, 0, 0), GLOW, lin(light), 10)
    b.lathe([(0.030 * s, 0.335 * s), (0.022 * s, 0.38 * s), (0, 0.385 * s)], (0, 0, 0), BRASS, metal, 10)


def mushroom(k, c, s, cap=RUST, glow=None, yaw=0, seg=12):
    a = At(k, c, yaw)
    a.lathe([(0.30 * s, 0), (0.22 * s, 0.2 * s), (0.18 * s, 0.6 * s), (0.22 * s, 0.78 * s)], (0, 0, 0), FABRIC, WHITE, seg * 3 // 4)
    a.lathe([(0.20 * s, 0.70 * s), (0.62 * s, 0.66 * s), (0.66 * s, 0.76 * s), (0.50 * s, 1.0 * s), (0.25 * s, 1.14 * s), (0, 1.18 * s)], (0, 0, 0), GLOW if glow else PAINT, lin(glow) if glow else cap, seg)
    for i in range(6):
        w, q = i * 2.4, (0.50 if i % 2 else 0.30) * s
        a.disc((q * math.cos(w), q * math.sin(w), (1.03 if i % 2 else 1.135) * s), 0.075 * s, 0.075 * s, PAINT, WHITE, n=(math.cos(w) * (0.8 if i % 2 else 0.3), math.sin(w) * (0.8 if i % 2 else 0.3), 1), seg=7)


def guitar(a, tint=ORANGE):
    """Lies along z, looks to +y."""
    out = [(0.0, 0.0), (0.12, 0.015), (0.185, 0.09), (0.19, 0.18), (0.15, 0.26), (0.125, 0.31), (0.14, 0.38), (0.135, 0.46), (0.08, 0.51), (0.0, 0.52)]
    P = out + [(-x, z) for x, z in out[-2:0:-1]]
    for y, n in ((0.045, 1), (-0.045, -1)):
        a.flat([(x, y, z) for x, z in P], VARNISH, tint, (0, n, 0))
    for p, q in zip(P, P[1:] + P[:1]):
        a.flat([(p[0], -0.045, p[1]), (q[0], -0.045, q[1]), (q[0], 0.045, q[1]), (p[0], 0.045, p[1])], VARNISH, shade(tint, 0.5), ((p[0] + q[0]), 0, (p[1] + q[1]) - 0.52))
    a.disc((0, 0.047, 0.33), 0.048, 0.048, PAINT, LACQ, (0, 1, 0), 12)
    a.box((0, 0.05, 0.16), (0.12, 0.014, 0.025), VARNISH, DARKW, bevel=0)
    a.box((0, 0.042, 0.66), (0.045, 0.03, 0.42), VARNISH, DARKW, bevel=0.004)
    a.box((0, 0.035, 0.92), (0.07, 0.025, 0.13), VARNISH, DARKW, bevel=0.006)
    for x in (-0.012, 0, 0.012):
        a.pipe([(x, 0.062, 0.16), (x, 0.060, 0.86)], 0.0016, BRASS, CHROME, 3)
    flower(At(a.k, a.p((0.09, 0.046, 0.12)), rot=a.R @ Matrix.Rotation(-math.pi / 2, 3, "X")), 0.06, PINK, petals=6)


def paper_lamp(k, c, r, light, cord=0.25):
    c = V(c)
    k.pipe([c, c - V((0, 0, cord))], 0.005, FABRIC, WHITE, 4)
    k.lathe([(0.25 * r, -r * 0.92), (0.62 * r, -r * 0.75), (0.95 * r, -r * 0.3), (r, 0), (0.95 * r, r * 0.3), (0.62 * r, r * 0.75), (0.25 * r, r * 0.92)], c - V((0, 0, cord + r)), GLOW, lin(light, 0.75), 12)
    for z in (-0.92, 0.92):
        k.lathe([(0.27 * r, z * r - 0.012), (0.27 * r, z * r + 0.012), (0, z * r + 0.012)], c - V((0, 0, cord + r)), VARNISH, DARKW, 8)


def hanging_pot(k, c, drop, seed, tint=LEAF, pot=ORANGE, L=0.34):
    c = V(c)
    p = c - V((0, 0, drop))
    for i in range(3):
        w = TAU * i / 3
        k.pipe([c, p + V((0.11 * math.cos(w), 0.11 * math.sin(w), 0.10)), p + V((0, 0, -0.10))], 0.005, FABRIC, WHITE, 4)
    k.ball(p + V((0, 0, -0.12)), 0.02, FABRIC, WHITE, 6)
    k.lathe([(0, -0.08), (0.07, -0.07), (0.105, 0.0), (0.11, 0.08), (0.09, 0.08), (0, 0.06)], p, STEEL, pot, 10)
    r = random.Random(seed)
    for i in range(9):
        w = TAU * i / 9 + r.uniform(-0.2, 0.2)
        leaf(k, p + V((0, 0, 0.07)), (math.cos(w), math.sin(w), r.uniform(0.3, 1.1)), L * r.uniform(0.7, 1.4), 0.06, shade(tint, r.uniform(0.7, 1.3)), 2.0, 4)


def spool(k, c, r=0.36, h=0.38, tint=OAK):
    k.lathe([(0, 0), (r, 0), (r, 0.05), (r * 0.45, 0.05), (r * 0.45, h - 0.05), (r, h - 0.05), (r, h), (0, h)], c, DECK, tint, 16)


# ================================================================ hull and house
def hull(h):
    st = [(-7.2, [(0, .05), (1.4, .08), (1.95, .25), (2.15, .55), (2.26, .85), (2.32, 1.32)]),
          (-3.5, [(0, 0), (1.9, .02), (2.55, .2), (2.72, .5), (2.80, .85), (2.84, 1.22)]),
          (1.0, [(0, 0), (2.0, .02), (2.65, .2), (2.82, .5), (2.88, .85), (2.92, 1.20)]),
          (4.0, [(0, 0), (1.6, .04), (2.2, .22), (2.45, .5), (2.58, .85), (2.66, 1.26)]),
          (6.0, [(0, .05), (.7, .12), (1.2, .3), (1.55, .55), (1.78, .9), (1.92, 1.45)]),
          (7.1, [(0, .2), (.15, .3), (.4, .5), (.62, .75), (.85, 1.05), (1.02, 1.62)]),
          (7.5, [(0, .45), (.02, .55), (.04, .7), (.06, .9), (.08, 1.2), (.1, 1.80)])]
    wave = lambda z, a=0.035, p=0.0, u=0.03: (lambda x: z + a * math.sin(x * 1.5 + p) + u * max(0, x - 4) ** 1.4)
    bands = [(0.30, PAINT, lin("#2F5A4A", 1.25)), (wave(0.40), PAINT, PURPLE), (wave(0.50), PAINT, PINK), (wave(0.60), PAINT, ORANGE), (wave(0.70), PAINT, YELLOW), (9, PAINT, TEAL)]
    rows = shell(h, st, bands, Z, [GAP], (PAINT, lin("#E9CF9A", 1.2)), cols=6, bulge=0.12, cap=(0.17, 0.05, VARNISH, BAM2))
    edge = outline(rows, Z)
    inset = [(x, y - 0.09) for x, y in edge]
    h.deck(inset, -7.25, 7.3, Z, DECK, lin("#D8B892", 1.35))
    h.deck([(x, y + 0.03) for x, y in edge], GAP[0], GAP[1], Z + 0.004, VARNISH, BAM2)
    h.deck_solid(inset, -7.2, 7.2, Z)
    ym = min(y for x, y in edge if GAP[0] - 0.01 <= x <= GAP[1] + 0.01)
    h.floor_solid(*GAP, -ym, ym, Z)
    for s in (1, -1):
        h.wall_solid([(x, s * (y - 0.02)) for x, y in edge], Z - 0.2, Z + 1.12, 0.14, [GAP])
    h.solid((-7.22, 0, Z + 0.46), (0.14, 4.6, 1.32))
    top = outline(rows, 9)
    rz = lambda x: next((lerp(a[-1].z, b[-1].z, (x - a[0].x) / (b[0].x - a[0].x)) for a, b in zip(rows, rows[1:]) if a[0].x <= x <= b[0].x), 1.3)
    ty = table(top)
    r = h.r
    for s in (1, -1):
        strip(h, [(x, s * (y + 0.01), 0.80) for x, y in outline(rows, 0.80) if x < 7.4], 0.07, 0.06, VARNISH, BAM2)
        # bamboo railing on the bulwark, tied with rope
        for x0, x1 in ((-1.7, GAP[0] - 0.02), (GAP[1] + 0.02, 7.2)):
            n = max(2, round((x1 - x0) / 0.85))
            xs = [lerp(x0, x1, i / n) for i in range(n + 1)]
            P = [V((x, s * (ty(x) - 0.05), rz(x) + 0.02)) for x in xs]
            for p in P:
                bamboo(h, p - V((0, 0, 0.02)), (p.x, p.y, Z + 1.12), 0.033, node=0.6, seg=6)
                lash(h, (p.x, p.y, Z + 0.99), 0.048)
            for z in (0.99, 0.72):
                for a, b in zip(P, P[1:]):
                    d = (b - a).normalized() * 0.07
                    bamboo(h, V((a.x, a.y, Z + z)) - d, V((b.x, b.y, Z + z)) + d, 0.028 if z > 0.9 else 0.022, node=0.62, seg=6)
        # flowers and round windows painted on the side
        for q, (x, rr, t, e) in enumerate(((-6.3, 0.17, PINK, YELLOW), (-3.1, 0.22, WHITE, ORANGE), (0.2, 0.20, YELLOW, RUST), (3.9, 0.19, PINK, YELLOW), (5.2, 0.23, WHITE, PURPLE))):
            p, rt, u, n = on_hull(rows, x, 0.62, s)
            flower(At(h, p + n * 0.006, rot=Matrix((rt, u, n)).transposed()), rr, t, e, 7 + q % 2)
        for x in (-5.4, -4.4, -1.6, -0.7):
            p, rt, u, n = on_hull(rows, x, 0.60, s)
            porthole(h, p, rt, u, n, 0.11, BAM, lit="#FFCF80" if x in (-4.4, -0.7) else None)
        p, rt, u, n = on_hull(rows, 6.25, 0.98, s)
        for m, ch in enumerate("KEYİF"):                           # dancing letters
            o = (m - 2) * 0.19
            p, rt, u, n = on_hull(rows, 6.05 + o * (1 if s < 0 else -1), 1.06 + 0.03 * math.sin(m * 1.9), s)
            q = Matrix.Rotation(0.16 * math.sin(m * 2.3), 3, n)
            h.text(ch, 0.27, p + n * 0.004, q @ rt, q @ u, n, 0.02, PAINT, [YELLOW, WHITE, PINK, ORANGE, YELLOW][m], 0.012)
        # old tyres as fenders
        for x in (-5.9, -2.4, 0.9, 3.7):
            p, rt, u, n = on_hull(rows, x, 0.78, s)
            At(h, p + n * 0.02, rot=Matrix((rt, u, n)).transposed()).ring((0, 0, 0), 0.17, 0.055, FABRIC, [PINK, YELLOW, LACQ, SKY][int(x) % 4], 14, 6)
            h.rope([p + u * 0.16, V((x, s * (ty(x) + 0.03), rz(x) + 0.02))], 0.011)
    h.pipe([(6.7, 0, 0.08), (7.2, 0, 0.24), (7.52, 0, 0.50), (7.56, 0, 1.1), (7.60, 0, 1.95)], 0.055, VARNISH, BAM2, 8, caps=True)
    # carved sun on the stem
    a = At(h, (7.63, 0, 1.92), rot=Matrix((V((0, 1, 0)), V((0, 0, 1)), V((1, 0, 0)))).transposed())
    a.lathe([(0.20, -0.02), (0.21, 0.02), (0.15, 0.06), (0, 0.075)], (0, 0, 0), PAINT, YELLOW, 14)
    for i in range(12):
        w = TAU * i / 12
        c, s, L = math.cos(w), math.sin(w), 0.37 if i % 2 else 0.30
        for z, n in ((0.018, 1), (-0.018, -1)):
            a.flat([(0.18 * c - 0.045 * s, 0.18 * s + 0.045 * c, z), (0.18 * c + 0.045 * s, 0.18 * s - 0.045 * c, z), (L * c, L * s, 0)], PAINT, ORANGE if i % 2 else YELLOW, (0, 0, n))
    for x in (-0.07, 0.07):
        a.ball((x, 0.04, 0.066), 0.020, PAINT, LACQ, 6)
    a.pipe([(-0.09, -0.04, 0.055), (-0.04, -0.085, 0.056), (0.04, -0.085, 0.056), (0.09, -0.04, 0.055)], 0.010, PAINT, RUST, 5)
    h.text("KEYFE KEDER", 0.33, (-7.34, 0, 0.98), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.03, PAINT, YELLOW, 0.010)
    for y in (-1.75, 1.75):
        flower(At(h, (-7.30, y, 0.95), rot=Matrix((V((0, -1, 0)), V((0, 0, 1)), V((-1, 0, 0)))).transposed()), 0.20, PINK, YELLOW)
    return rows


def house(h):
    fr = (VARNISH, BAM2)
    ply = (VARNISH, lin("#D2A468", 1.3))
    L0, L1 = (math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(W, W[1:]))
    kw = dict(frame=fr)
    h.wall_panel(W[0], W[1], Z, CEIL, 0.09, PAINT, ORANGE, windows=[(0.45, 1.75, 1.72, 2.62, "glass")], inner=(PAINT, lin("#E8D49A", 1.2)), **kw)
    h.wall_panel(W[1], W[2], Z, CEIL, 0.09, PAINT, YELLOW, windows=[(0.55, 1.65, 1.72, 2.62, "glass")], inner=(PAINT, lin("#E8D49A", 1.2)), **kw)
    n = lambda p: (p[0], -p[1])
    h.wall_panel(n(W[2]), n(W[1]), Z, CEIL, 0.09, PAINT, SKY, windows=[(0.55, 1.65, 1.72, 2.62, "glass")], inner=(PAINT, lin("#9CCBB8", 1.2)), **kw)
    h.wall_panel(n(W[1]), n(W[0]), Z, CEIL, 0.09, PAINT, PINK, windows=[(0.65, 1.85, 1.72, 2.62, "glass")], inner=(PAINT, lin("#9CCBB8", 1.2)), **kw)
    h.wall_panel((-1.9, 2.5), (-1.9, -2.5), Z, CEIL, 0.09, PAINT, TEAL, doors=[(2.15, 3.45, 3.00)], windows=[(3.85, 4.65, 1.72, 2.62, "glass")], inner=(PAINT, lin("#E3A05A", 1.2)), **kw)
    h.wall_panel((-6.7, -2.12), (-6.7, 2.12), Z, CEIL, 0.09, PAINT, PURPLE, windows=[(0.55, 1.65, 1.72, 2.62, "glass"), (2.35, 3.70, 1.72, 2.62, "glass")], inner=(PAINT, lin("#C98AA8", 1.2)), **kw)
    for s in (1, -1):
        for x, y in W:
            bamboo(h, (x, s * (y + 0.02), Z), (x, s * (y + 0.02), CEIL), 0.065, node=0.5, seg=9)
            lash(h, (x, s * (y + 0.02), Z + 0.5), 0.08)
            lash(h, (x, s * (y + 0.02), CEIL - 0.25), 0.08)
        for a, b in zip(W, W[1:]):                               # window boxes, awnings of rag, painted hills below
            m = V(((a[0] + b[0]) / 2, s * ((a[1] + b[1]) / 2), 0))
            ang = s * math.atan2(b[1] - a[1], b[0] - a[0])
            q = At(h, m + V((0, s * 0.05, 0)), math.degrees(ang) + (0 if s > 0 else 180))
            xo = (-0.10 if a[0] < -5 else -0.10) * (1 if s > 0 else -1)
            q.box((xo, 0.12, 1.60), (1.30, 0.20, 0.18), PAINT, [RUST, LIME][int(a[0] < -5)], bevel=0.012)
            rr = random.Random(int(a[0] * 10) + s)
            for i in range(13):
                e = q.R @ V((rr.uniform(-0.4, 0.4), rr.uniform(0.1, 1.0), 1.0))
                p = q.p((xo - 0.58 + 0.097 * i, 0.12, 1.68))
                if i % 3 == 1:
                    h.pipe([p, p + e.normalized() * 0.20], 0.006, FABRIC, LEAF, 4)
                    k = At(h, p + e.normalized() * 0.21, rot=e.to_track_quat("Z", "Y").to_matrix())
                    flower(k, 0.065, rr.choice([PINK, YELLOW, WHITE, ORANGE]), YELLOW if i % 2 else RUST, 6, FABRIC)
                else:
                    leaf(h, p, e, rr.uniform(0.18, 0.30), 0.06, shade(LEAF, rr.uniform(0.7, 1.3)), 1.4, 3)
            h.cloth(q.p((xo - 0.72, 0.03, 2.86)), q.p((xo + 0.72, 0.03, 2.86)), q.p((xo + 0.76, 0.34, 2.66)), q.p((xo - 0.76, 0.34, 2.66)), stripes=[WHITE, RUST if a[0] < -5 else TEAL] * 4, sag=0.02, n=3)
            for i, t in enumerate((PURPLE, PINK, WHITE)):
                k = At(h, q.p((-0.75 + 0.78 * i, 0.048, 1.18 + 0.05 * (i % 2))), rot=q.R @ Matrix((V((-1, 0, 0)), V((0, 0, 1)), V((0, 1, 0)))).transposed())
                flower(k, 0.17, t if a[0] > -5 else [YELLOW, WHITE, LIME][i], ORANGE, 8)
    # front wall: name board, peace sign
    h.box((-1.83, -0.30, 3.13), (0.05, 1.5, 0.20), DECK, lin("#C99868", 1.3), rot=(0.02, 0, 0), bevel=0.01)
    h.text("HUZUR EVİ", 0.17, (-1.803, -0.30, 3.13), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.008, PAINT, YELLOW, 0.006)
    peace(At(h, (-1.81, -2.02, 1.24), -90), 0.23, 0.022, PAINT, WHITE)
    # floor boards in the cabin, stained
    h.deck([(x, y - 0.05) for x, y in W], -6.66, -1.94, Z + 0.006, DECK, lin("#B8683A", 1.35))
    # terrace
    half = [(-6.92, 2.24), (-4.3, 2.56), (-1.75, 2.64)]
    h.deck(half, -6.92, -1.75, UP, DECK, lin("#D8B892", 1.35), thick=UP - CEIL, under=(VARNISH, lin("#D8BC80", 1.25)))
    h.deck_solid(half, -6.92, -1.75, UP, 0.16)
    edge = [(x, y, UP - 0.08) for x, y in half]
    loop = edge + [(x, -y, z) for x, y, z in edge[::-1]]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        a, b = V(a), V(b)
        out = V((b.y - a.y, a.x - b.x, 0)).normalized()
        out = out if out.dot((a + b) / 2 - V((-4.3, 0, a.z))) > 0 else -out
        for z in (0.045, -0.035):
            bamboo(h, a + out * 0.04 + V((0, 0, z)), b + out * 0.04 + V((0, 0, z)), 0.042, node=0.8)
    for x in (-5.6, -4.3, -3.0):
        bamboo(h, (x, -half_w(x) + 0.05, CEIL - 0.05), (x, half_w(x) - 0.05, CEIL - 0.05), 0.055, node=0.5, seg=8)
    # stairs on the port side
    kw = dict(post=(0.055, VARNISH, BAM), top=(0.055, VARNISH, BAM), bars=2, every=0.85, bar_r=0.018)
    h.stairs((1.45, 1.72, Z), 180, 1.14, UP - Z, 3.20, DECK, lin("#C99868", 1.3), (VARNISH, BAM2), rail_kw=kw)
    for i in range(1, 14):
        h.box((1.45 - 3.2 / 13 * (i - 1) + 0.020, 1.72, Z + (UP - Z) / 13 * i - 0.05), (0.02, 1.10, 0.075), PAINT, RAINBOW[i % 7], bevel=0)
    rp = [(-1.83, 1.08, UP), (-1.83, -2.55, UP), (-4.3, -2.48, UP), (-6.84, -2.16, UP), (-6.84, 2.16, UP), (-4.3, 2.48, UP), (-1.83, 2.55, UP), (-1.83, 2.36, UP)]
    h.rail(rp, 1.02, **kw)
    r = random.Random(2)
    for a, b in zip(rp, rp[1:]):                                 # rags and netting on the railing
        a, b = V(a), V(b)
        if (b - a).length > 1:
            m = round((b - a).length / 0.8)
            for i in range(m):
                if r.random() < 0.55:
                    p, q = a.lerp(b, (i + 0.12) / m) + V((0, 0, 1.0)), a.lerp(b, (i + 0.88) / m) + V((0, 0, 1.0))
                    dyed(h, p, q, q - V((0, 0, 0.62)) + V((0.02, 0.03, 0)), p - V((0, 0, 0.55)), 7, 5, 0.0, r.uniform(1.0, 1.8))


def counter(h):
    """Bamboo bar with its awning; part of the hull mesh so that the shop never disappears."""
    a = At(h, (4.475, 0, Z), 180)                                  # +x of a = towards the customer
    for i in range(26):
        y = -1.12 + 2.24 * i / 25
        bamboo(h, a.p((0.27, y, 0.03)), a.p((0.27, y, 0.90)), 0.043, shade(BAM, h.r.uniform(0.8, 1.1)), 0.33, 6)
    for z in (0.18, 0.76):
        a.rod([(0.325, -1.16, z), (0.325, 1.16, z)], 0.020, FABRIC, lin("#B49F79", 1.1), 6)
    a.box((-0.02, 0, 0.45), (0.50, 2.22, 0.86), DECK, OAK, bevel=0)
    a.box((0.02, 0, 0.935), (0.70, 2.40, 0.07), VARNISH, lin("#C98A4A", 1.3), bevel=0.025)
    a.box((0.02, 0, 0.90), (0.74, 2.44, 0.03), VARNISH, BAM2, bevel=0.01)
    b = At(h, a.p((0.345, 0, 0.48)), 90 + 90)
    b = At(h, a.p((0.34, 0, 0.48)), rot=Matrix((a.R @ V((0, 1, 0)), V((0, 0, 1)), a.R @ V((1, 0, 0)))).transposed())
    flower(b.at((-0.72, 0, 0)), 0.22, PINK, YELLOW, 8)
    flower(b.at((0.72, 0, 0)), 0.22, SKY, ORANGE, 8)
    flower(b, 0.26, WHITE, YELLOW, 9)
    h.solid((4.475, 0, Z + 0.48), (0.70, 2.40, 0.97))
    # planters that close the sides
    for s in (-1, 1):
        for x, w in ((4.35, 0.52), (4.90, 0.40)):
            y1 = 2.24 if x < 4.5 else 2.06
            c = V((x, s * (1.22 + y1) / 2, Z))
            h.box(c + V((0, 0, 0.27)), (w, y1 - 1.24, 0.54), DECK, [lin("#8A5A34", 1.3), lin("#5F8A7A", 1.3)][x > 4.5], bevel=0.015)
            for z in (0.12, 0.42):
                h.box(c + V((0, 0, z)), (w + 0.02, y1 - 1.22, 0.05), BRASS, shade(GOLD, 0.7), bevel=0)
            h.box(c + V((0, 0, 0.53)), (w - 0.08, y1 - 1.32, 0.03), FABRIC, lin("#3A2A1C", 1.2), bevel=0)
            r = random.Random(int(x * 10) + s)
            for i in range(16):
                p = c + V((r.uniform(-w * 0.36, w * 0.36), r.uniform(-0.40, 0.40), 0.53))
                e = (r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), 1.0)
                leaf(h, p, e, r.uniform(0.5, 1.0), r.uniform(0.07, 0.15), shade(LEAF if i % 4 else lin("#6F8A2E", 1.2), r.uniform(0.6, 1.25)), r.uniform(0.8, 1.6), 4)
            for i in range(4):                                   # G-299: flowers between the leaves
                p = c + V((w * 0.26 * (-1) ** i, -0.30 + 0.20 * i, 0.53))
                t = p + V((r.uniform(-0.12, 0.05), r.uniform(-0.05, 0.05), r.uniform(0.40, 0.68)))
                h.pipe([p, p.lerp(t, 0.5) + V((0.02, 0, 0)), t], 0.008, FABRIC, LEAF, 4)
                bloom(h, t, (-0.8, r.uniform(-0.4, 0.4), 0.8), r.uniform(0.075, 0.10), [PINK, WHITE, ORANGE, YELLOW, PURPLE][(i + int(x * 10) + s) % 5], RUST if i == 3 else YELLOW)
            h.solid(c + V((0, 0, 0.55)), (w + 0.04, y1 - 1.20, 1.10))
    # awning on bamboo posts
    P = {(x, s): V((x, s * y, z)) for x, y, z in ((3.32, 2.42, 3.62), (6.15, 1.62, 3.18)) for s in (-1, 1)}
    for (x, s), p in P.items():
        bamboo(h, (x, p.y, Z), p + V((0, 0, 0.12)), 0.055, node=0.55, seg=8)
        lash(h, p - V((0, 0, 0.05)), 0.07)
        h.solid((x, p.y, Z + 1.2), (0.13, 0.13, 2.4))
    for a_, b_ in (((3.32, -1), (3.32, 1)), ((6.15, -1), (6.15, 1)), ((3.32, -1), (6.15, -1)), ((3.32, 1), (6.15, 1))):
        d = (P[b_] - P[a_]).normalized() * 0.25
        bamboo(h, P[a_] - d, P[b_] + d, 0.045, node=0.5)
    q = lambda x, s, z=0.07: V((x, s * lerp(2.62, 1.74, (x - 3.0) / 3.45), lerp(3.67, 3.13, (x - 3.0) / 3.45) + z))
    dyed(h, q(3.0, -1), q(3.0, 1), q(6.45, 1), q(6.45, -1), 22, 18, 0.16, 1.7)
    fringe(h, q(3.0, -1, 0.06), q(3.0, 1, 0.06), 17, 0.24, RAINBOW)
    for s in (-1, 1):
        fringe(h, q(3.0, s, 0.06), q(6.45, s, 0.06), 12, 0.20, RAINBOW, 0.13)


def outside(h):
    """Fixed things on deck and terrace."""
    # anchor winch and rope at the bow, chest behind the trader
    a = At(h, (6.65, 0, Z))
    a.lathe([(0.14, 0), (0.14, 0.05), (0.08, 0.09), (0.07, 0.25), (0.12, 0.32), (0.12, 0.36), (0, 0.38)], (0, 0, 0), STEEL, RUST, 12)
    coil(h, (6.25, 0.55, Z), 0.18)
    # pergola on the terrace
    C = {(x, s): V((x, s * y, UP + 2.30)) for x, y in ((-6.55, 1.95), (-4.45, 2.28)) for s in (-1, 1)}
    for (x, s), p in C.items():
        bamboo(h, (x, p.y, UP), p + V((0, 0, 0.12)), 0.055, node=0.5, seg=8)
        lash(h, p, 0.07)
        h.solid((x, p.y, UP + 1.15), (0.13, 0.13, 2.3))
    for a_, b_ in (((-6.55, -1), (-6.55, 1)), ((-4.45, -1), (-4.45, 1)), ((-6.55, -1), (-4.45, -1)), ((-6.55, 1), (-4.45, 1))):
        d = (C[b_] - C[a_]).normalized() * 0.28
        bamboo(h, C[a_] - d, C[b_] + d, 0.042, node=0.5)
    dyed(h, (-4.25, -2.40, UP + 2.36), (-4.25, 2.40, UP + 2.36), (-6.78, 2.05, UP + 2.36), (-6.78, -2.05, UP + 2.36), 22, 16, 0.20, 2.1)
    fringe(h, (-4.25, -2.40, UP + 2.35), (-4.25, 2.40, UP + 2.35), 15, 0.22, RAINBOW)
    # rain barrel and solar panel by the cabin wall
    h.barrel((-1.45, -2.22, Z), 0.26, 0.72, TEAL, GOLD, slot=PAINT)
    h.solid((-1.45, -2.22, Z + 0.4), (0.52, 0.52, 0.8))


def cabin(i):
    r = random.Random(5)
    c0 = CEIL
    # rugs with stripes
    for x, y, L, w, yaw, ts in ((-3.35, -0.30, 2.3, 1.5, 0, [RUST, WHITE, TEAL, YELLOW, PURPLE, WHITE, ORANGE]), (-5.35, -0.55, 1.5, 1.7, 90, [PINK, YELLOW, SKY, WHITE, LIME])):
        a = At(i, (x, y, Z + 0.016), yaw)
        n = len(ts)
        for q, t in enumerate(ts):
            a.flat([(-L / 2 + L * q / n, -w / 2, 0), (-L / 2 + L * (q + 1) / n, -w / 2, 0), (-L / 2 + L * (q + 1) / n, w / 2, 0), (-L / 2 + L * q / n, w / 2, 0)], FABRIC, t)
            if q % 2:
                for m in range(5):
                    y0, xm = -w / 2 + w * (m + 0.5) / 5, -L / 2 + L * (q + 0.5) / n
                    a.flat([(xm - 0.08, y0, 0.002), (xm, y0 - 0.10, 0.002), (xm + 0.08, y0, 0.002), (xm, y0 + 0.10, 0.002)], FABRIC, ts[(q + 2) % n])
        for m in range(14):
            for s in (-1, 1):
                a.box((s * (L / 2 + 0.04), -w / 2 + w * (m + 0.5) / 14, -0.003), (0.08, 0.02, 0.008), FABRIC, WHITE, bevel=0)
    # bed nest in the port corner: patchwork quilt and pillows
    b = At(i, (-5.72, 1.08, Z))
    for x in range(5):
        for y in range(2):
            b.box((-0.72 + 0.36 * x, -0.42 + 0.84 * y, 0.07), (0.34, 0.80, 0.14), DECK, shade(OAK, r.uniform(0.7, 1.0)), bevel=0.008)
    b.cushion((0, 0, 0.26), (1.80, 1.66, 0.26), FABRIC, WHITE, r=0.05, puff=0.01)
    n = 7
    zz = lambda x, y: 0.395 + 0.020 * math.sin(x * 9 + y * 4) + 0.018 * math.sin(y * 11) - 0.16 * max(0, abs(y) - 0.80) * 5 - 0.10 * max(0, x - 0.86) * 8
    for x in range(n):
        for y in range(n):
            f = lambda q, w: (-0.46 + 1.40 * q / n, -0.88 + 1.76 * w / n)
            P = [f(x, y), f(x + 1, y), f(x + 1, y + 1), f(x, y + 1)]
            i.poly([b.p((*p, zz(*p))) for p in P], FABRIC, shade(RAINBOW[(x * 3 + y * 5 + x * y) % 7] if (x + y) % 3 else WHITE, r.uniform(0.8, 1.1)), (0, 0, 1), off=i.some())
    for q, (x, y, t) in enumerate(((-0.72, -0.45, PURPLE), (-0.72, 0.42, ORANGE), (-0.50, -0.05, YELLOW), (-0.52, 0.62, TEAL))):
        b.cushion((x, y, 0.50), (0.18, 0.56, 0.38), FABRIC, t, rot=(0, -0.5, 0.15 * (q - 1)), r=0.05, seg=5)
    fur, dark = lin("#D98A3A", 1.25), lin("#9A5520", 1.2)                    # cat rolled up asleep
    for q in range(8):
        w_ = 0.5 + q * 0.52
        rr = 0.085 - 0.004 * abs(q - 4)
        b.ball((0.32 + 0.105 * math.cos(w_), 0.28 + 0.105 * math.sin(w_), 0.455), rr, FABRIC, dark if q % 2 else fur, 8, 0.85)
    c_ = b.at((0.45, 0.245, 0.50), 20)
    c_.ball((0, 0, 0), 0.078, FABRIC, fur, 10, 0.85)
    for s in (-1, 1):
        c_.lathe([(0.036, 0), (0.026, 0.035), (0, 0.075)], (0.0, s * 0.045, 0.045), FABRIC, dark, 5)
        c_.pipe([(0.066, s * 0.045, 0.012), (0.074, s * 0.030, 0.004), (0.074, s * 0.015, 0.012)], 0.005, PAINT, LACQ, 4)
    c_.ball((0.076, 0, -0.010), 0.013, PAINT, PINK, 5)
    b.pipe([(0.20, 0.22, 0.42), (0.20, 0.10, 0.42), (0.32, 0.08, 0.42), (0.46, 0.13, 0.43)], 0.026, FABRIC, dark, 6, caps=True)
    i.solid(b.p((0, 0, 0.25)), (1.85, 1.75, 0.5))
    # shelf of treasures: records, player and loudspeaker below, the toy bus and lava lamps above, cloth rolls on top (G-299)
    a = At(i, (-6.36, -1.02, Z))
    for x in (-0.20, 0.20):
        for y in (-0.80, 0.80):
            a.box((x, y, 0.92), (0.05, 0.05, 1.84), DECK, OAK, bevel=0.006)
    for z in (0.12, 0.98, 1.78):
        for q in range(3):
            a.box((-0.15 + 0.15 * q, 0, z), (0.14, 1.70, 0.03), DECK, shade(OAK, r.uniform(0.75, 1.1)), bevel=0.005)
    loudspeaker(a.at((0.05, -0.60, 0.135), 8), 0.56, TEAL)
    a.box((0.01, -0.165, 0.225), (0.36, 0.44, 0.18), PAINT, PURPLE, bevel=0.012)                    # the player stands on a painted chest
    a.box((0.01, -0.165, 0.268), (0.372, 0.452, 0.012), BRASS, GOLD, bevel=0)
    a.box((0.195, -0.165, 0.255), (0.012, 0.045, 0.055), BRASS, GOLD, bevel=0.003)
    record_player(a.at((0.0, -0.165, 0.315)), PINK)
    record_box(a.at((0.02, 0.44, 0.135), -6), r)
    lava(a, (0.02, -0.66, 0.995), "#FF7A3A", 1.45, GOLD)
    toy_bus(a.at((0.01, -0.235, 0.995), 72))
    flowerpot(i, a.p((0.03, 0.235, 0.995)), 0.27, 3, [WHITE, PINK, WHITE, YELLOW], SKY, YELLOW, 0.075, 7, (0.35, 0, 0))
    peace_stand(i, a.p((0.05, 0.475, 0.995)), 0.115, 78, YELLOW)
    lava(a, (0.0, 0.69, 0.995), "#50D8C8", 1.20)
    for q, (x, z, t) in enumerate(((-0.085, 0.080, [RUST, ORANGE, YELLOW, WHITE, TEAL]), (0.085, 0.080, [PURPLE, PINK, WHITE, SKY, PURPLE]), (0.0, 0.222, [TEAL, WHITE, YELLOW, PINK, RUST]))):
        cloth_roll(i, a.p((x, -0.72 + 0.03 * q, 1.795 + z)), (0, 1, 0), 0.080, 0.74, t)
    mushroom(i, a.p((0.02, 0.30, 1.795)), 0.21, glow="#FFA850")
    mushroom(i, a.p((0.05, 0.56, 1.795)), 0.14, glow="#FF7A90")
    bamboo(i, a.p((0.235, -0.83, 1.755)), a.p((0.235, 0.83, 1.755)), 0.013, seg=5)
    macrame(i, a.p((0.238, -0.80, 1.750)), a.p((0.238, 0.80, 1.750)), 0.20, 15)
    i.solid(a.p((0, 0, 0.92)), (0.46, 1.70, 1.84))
    # kitchen along the starboard wall
    a = At(i, (-4.25, -2.13, Z), 0)
    a.box((0, 0, 0.42), (1.60, 0.46, 0.80), PAINT, TEAL)
    a.box((0, 0.02, 0.86), (1.68, 0.54, 0.05), DECK, lin("#C98A4A", 1.3), bevel=0.012)
    for q, t in enumerate((YELLOW, PINK, ORANGE)):
        a.box((-0.52 + 0.52 * q, 0.235, 0.42), (0.47, 0.02, 0.68), PAINT, t, bevel=0.008)
        a.ball((-0.35 + 0.52 * q, 0.26, 0.55), 0.022, BRASS, GOLD, 7)
        flower(At(i, a.p((-0.52 + 0.52 * q, 0.246, 0.36)), rot=a.R @ Matrix((V((-1, 0, 0)), V((0, 0, 1)), V((0, 1, 0)))).transposed()), 0.13, WHITE, RUST, 7)
    k = a.at((-0.48, 0.04, 0.885))                                # camping stove, kettle
    k.box((0, 0, 0.04), (0.34, 0.30, 0.08), STEEL, RUST)
    k.lathe([(0.085, 0.09), (0.10, 0.13), (0.085, 0.21), (0.03, 0.24), (0.02, 0.27), (0, 0.27)], (0, 0, 0), BRASS, lin("#C77848", 1.3), 12)
    k.pipe([(0.08, 0, 0.14), (0.15, 0, 0.18), (0.17, 0, 0.23)], 0.014, BRASS, lin("#C77848", 1.3), 6)
    k.ring((0, 0, 0.23), 0.085, 0.009, VARNISH, DARKW, 8, 5, axis="y", arc=(0, math.pi))
    k = a.at((0.18, 0.04, 0.885))
    k.lathe([(0.04, 0.0), (0.12, 0.03), (0.17, 0.10), (0.155, 0.10), (0.10, 0.04), (0, 0.035)], (0, 0, 0), VARNISH, OAK, 14)          # bowl of mushrooms
    for q in range(6):
        mushroom(i, k.p((0.08 * math.cos(q * 1.1), 0.08 * math.sin(q * 1.1), 0.05)), 0.07, [RUST, ORANGE, PINK][q % 3], seg=8)
    for q in range(4):
        a.lathe([(0.032, 0), (0.036, 0.08), (0.030, 0.08), (0, 0.02)], (0.48 + 0.07 * (q % 2), -0.05 + 0.09 * (q // 2), 0.885), PAINT, RAINBOW[q + 1], 9)
    a.box((0, -0.12, 1.98), (1.50, 0.20, 0.035), DECK, OAK, bevel=0.006)
    x = -0.68
    q = 0
    while x < 0.7:
        t = [RAINBOW[(q * 2 + m * (1 + q % 2)) % 7] if (q + m) % 4 else WHITE for m in range(5)]
        sand_jar(a, (x, -0.11, 1.9975), r.uniform(0.045, 0.056), r.uniform(0.13, 0.19), t, OAK, q, False)
        x += 0.148
        q += 1
    # dyed cloth with a peace sign on the wall, strings of beads at the shelf
    bamboo(i, a.p((-0.53, -0.150, 1.915)), a.p((0.53, -0.150, 1.915)), 0.013, seg=6)
    nu, nv = 16, 12
    rows = [[a.p((lerp(-0.47, 0.47, u / nu), -0.158 + 0.012 * (v / nv) ** 2, 1.915 - 0.60 * v / nv - 0.02 * math.sin(math.pi * u / nu) * v / nv)) for u in range(nu + 1)] for v in range(nv + 1)]
    i.sheet_of(rows, FABRIC, W1, n=(0, 1, 0), tints=lambda v, u: tiedye(2 * u / nu - 1, 1.28 * v / nv - 0.64, 1.5))
    fringe(i, rows[-1][0], rows[-1][-1], 9, 0.075, [WHITE, YELLOW, PINK], 0.0)
    peace(a.at((0, -0.146, 1.61)), 0.185, 0.013, FABRIC, WHITE)
    for s in (-1, 1):
        for q in range(3):
            beads(i, a.p((s * (0.575 + 0.055 * q), -0.035, 1.963)), (0.34, 0.25, 0.17)[q], q + 1, gap=0.048)
    i.solid(a.p((0, 0.0, 0.44)), (1.68, 0.52, 0.88))
    # low table from a cable drum, water pipe with hoses, beanbags round it
    t = V((-3.45, 1.35, Z))
    spool(i, t, 0.42, 0.36, lin("#C98A4A", 1.3))
    i.solid(t + V((0, 0, 0.2)), (0.75, 0.75, 0.4))
    a = At(i, t + V((0.02, 0.05, 0.36)))
    a.lathe([(0.075, 0), (0.095, 0.05), (0.085, 0.11), (0.03, 0.18), (0.03, 0.22)], (0, 0, 0), GLASS, lin("#3A8FB0", 1.4), 12)
    a.lathe([(0.022, 0.2), (0.035, 0.25), (0.016, 0.30), (0.03, 0.36), (0.015, 0.42), (0.02, 0.47), (0.055, 0.49), (0.05, 0.53), (0, 0.52)], (0, 0, 0), BRASS, GOLD, 10)
    a.ball((0, 0, 0.545), 0.025, GLOW, lin("#FF7A30"), 7)
    a.pipe([(0.02, 0.02, 0.24), (0.16, 0.05, 0.22), (0.26, -0.06, 0.06), (0.20, -0.22, 0.02), (0.02, -0.28, 0.02), (-0.10, -0.24, 0.04)], 0.011, FABRIC, RUST, 6, caps=True)
    a.lathe([(0.10, 0), (0.115, 0.015), (0, 0.012)], (-0.24, 0.10, 0), BRASS, GOLD, 12)
    for q in range(4):
        a.lathe([(0.032, 0), (0.030, 0.012), (0, 0.016)], (-0.24 + 0.05 * math.cos(q * 1.6), 0.10 + 0.05 * math.sin(q * 1.6), 0.012), FABRIC, lin("#A86A30", 1.3), 8)
    lava(a, (0.20, 0.24, 0), "#FF5AA0")
    for x, y, rr, yaw, t1, t2 in ((-2.55, 1.75, 0.46, 200, ORANGE, YELLOW), (-4.32, 1.95, 0.40, -40, PURPLE, PINK), (-2.55, -1.75, 0.50, 135, TEAL, LIME)):
        beanbag(i, (x, y, Z), rr, t1, yaw, t2)
        i.solid((x, y, Z + 0.2), (rr * 1.7, rr * 1.7, 0.4))
    # records, player and loudspeaker along the port wall behind the table... low shelf
    a = At(i, (-3.12, -2.22, Z), 0)
    a = At(i, (-2.20, 1.05 - 0.2, Z), 180)
    # guitar, drum by the front wall
    g = At(i, (-2.02, -1.15, Z), 90)
    g = At(i, (-2.06, -1.20, Z + 0.02), rot=Matrix.Rotation(math.radians(90), 3, "Z") @ Matrix.Rotation(0.14, 3, "X"))
    guitar(g, ORANGE)
    d = At(i, (-2.28, 0.72, Z))
    d.lathe([(0.11, 0), (0.08, 0.14), (0.10, 0.28), (0.17, 0.46), (0.17, 0.50), (0.15, 0.51), (0, 0.51)], (0, 0, 0), VARNISH, RUST, 14)
    d.pipe([(0.172 * math.cos(TAU * q / 16), 0.172 * math.sin(TAU * q / 16), 0.44 if q % 2 else 0.30 + 0.0) for q in range(16)], 0.006, FABRIC, WHITE, 4, closed=True) if False else None
    d.ring((0, 0, 0.47), 0.176, 0.012, FABRIC, YELLOW, 14, 5)
    i.solid(d.p((0, 0, 0.25)), (0.34, 0.34, 0.5))
    # cloth under the ceiling, lamps, posters, dream catcher
    for q, x in enumerate((-6.65, -5.6, -4.3, -3.0)):
        x1 = (-5.6, -4.3, -3.0, -1.95)[q]
        w = min(half_w(x), half_w(x1)) - 0.08
        dyed(i, (x, -w, c0 - 0.02), (x, w, c0 - 0.02), (x1, w, c0 - 0.02), (x1, -w, c0 - 0.02), 14, 6, 0.12, 1.2 + 0.2 * q, two=False)
        # it is seen from below only
        k = len(i.f) - 14 * 6
        for m in range(k, len(i.f)):
            i.f[m] = tuple(reversed(i.f[m]))
    paper_lamp(i, (-3.65, 0.15, c0 - 0.12), 0.15, "#FFB860", 0.06)
    paper_lamp(i, (-5.05, -0.35, c0 - 0.12), 0.13, "#FF8A70", 0.08)
    paper_lamp(i, (-2.60, 0.85, c0 - 0.12), 0.12, "#FFD890", 0.10)
    catcher(i, (-6.57, 1.05, Z + 2.06), 0.20, -90, RUST, (PINK, YELLOW, TEAL))                    # dream catcher over the bed
    # curtain of beads in the door, short where one walks through
    bamboo(i, (-2.01, -0.93, 2.985), (-2.01, 0.33, 2.985), 0.016, seg=6)
    for q in range(21):
        y = lerp(-0.90, 0.30, q / 20)
        beads(i, (-2.01, y, 2.975), 0.15 + 1.45 * abs(q / 10 - 1) ** 4.5, q)
    for x, y, z, yaw, w, h_, t, kind in ((-1.96, 1.28, Z + 1.55, 90, 0.62, 0.84, PURPLE, 0), (-6.63, -0.02, Z + 1.35, -90, 0.40, 0.56, YELLOW, 1), (-1.96, 2.02, Z + 1.60, 90, 0.44, 0.60, ORANGE, 2)):
        a = At(i, (x, y, z), yaw)
        a.box((0, 0.006, 0), (w, 0.008, h_), FABRIC, t, bevel=0)
        k = At(i, a.p((0, 0.012, 0.05)), rot=a.R @ Matrix((V((-1, 0, 0)), V((0, 0, 1)), V((0, 1, 0)))).transposed())
        if kind == 0:
            for q in range(6):
                k.disc((0, 0, 0.001 * q), 0.27 - 0.042 * q, 0.27 - 0.042 * q, FABRIC, RAINBOW[q], seg=16)
            k.text("SEVGİ", 0.13, (0, -0.35, 0.004), FABRIC, YELLOW, right=(1, 0, 0), up=(0, 1, 0), deep=0.003, thick=0.006)
        elif kind == 1:
            flower(k, 0.17, WHITE, RUST, 9, FABRIC)
        else:
            k.disc((0, 0.03, 0), 0.15, 0.10, FABRIC, WHITE, seg=14)
            k.disc((0, 0.03, 0.002), 0.055, 0.075, FABRIC, TEAL, seg=12)
            k.disc((0, 0.03, 0.004), 0.025, 0.040, FABRIC, LACQ, seg=9)
            for q in range(7):
                w_ = 0.5 + 0.36 * q
                k.pipe([(0.16 * math.cos(w_), 0.03 + 0.12 * math.sin(w_), 0.002), (0.21 * math.cos(w_), 0.03 + 0.17 * math.sin(w_), 0.002)], 0.006, FABRIC, WHITE, 4)
    hanging_pot(i, (-6.30, 0.05, c0 - 0.06), 0.42, 1, LEAF, YELLOW)
    hanging_pot(i, (-2.20, -2.15, c0 - 0.06), 0.42, 2, lin("#5A8A4A", 1.2), PINK)
    hanging_pot(i, (-4.35, 2.12, c0 - 0.06), 0.45, 3, LEAF, TEAL)


def shop(i):
    """What stands on and behind the counter, and the open deck."""
    r = random.Random(12)
    a = At(i, (4.475, 0, Z), 180)
    top = 0.970
    for q, (x, y, h_) in enumerate(((-0.17, -0.86, 0.20), (-0.02, -0.89, 0.17), (-0.18, -0.71, 0.17), (-0.03, -0.735, 0.19))):
        sand_jar(a, (x, y, top), 0.060, h_, [[PINK, WHITE, PURPLE, SKY, WHITE, TEAL], [YELLOW, ORANGE, RUST, PINK, WHITE], [SKY, WHITE, TEAL, YELLOW, ORANGE], [RUST, YELLOW, WHITE, PINK, PURPLE, SKY]][q], OAK, q)
    b = a.at((-0.10, -1.055, top))                                 # flowers in a painted jug
    b.lathe([(0, 0), (0.050, 0), (0.068, 0.045), (0.062, 0.095), (0.040, 0.135), (0.050, 0.165), (0.042, 0.165), (0, 0.13)], (0, 0, 0), PAINT, SKY, 12)
    b.lathe([(0.0675, 0.035), (0.0700, 0.045), (0.0665, 0.072), (0.0645, 0.075)], (0, 0, 0), PAINT, WHITE, 12)
    blooms(i, b.p((0, 0, 0.14)), 0.25, 8, [WHITE, PINK, YELLOW, WHITE, ORANGE], 8, 0.115, 0.050, (-0.45, 0, 0))
    s = a.at((0.02, -0.32, top), 0)                                # scales
    s.lathe([(0.09, 0), (0.09, 0.02), (0.02, 0.035), (0.014, 0.30), (0, 0.33)], (0, 0, 0), BRASS, GOLD, 10)
    s.pipe([(0, -0.17, 0.27), (0, 0, 0.30), (0, 0.17, 0.31)], 0.009, BRASS, GOLD, 6)
    for y, z in ((-0.17, 0.27), (0.17, 0.31)):
        for w in range(3):
            s.pipe([(0, y, z), (0.07 * math.cos(w * 2.1), y + 0.07 * math.sin(w * 2.1), z - 0.17)], 0.002, BRASS, GOLD, 3)
        s.lathe([(0, -0.19), (0.05, -0.185), (0.08, -0.165), (0.075, -0.165), (0, -0.18)], (0, y, z), BRASS, GOLD, 12)
    for w, t in enumerate((PINK, PURPLE, SKY)):                    # crystals weigh as much as a flower
        s.lathe([(0.013, 0.0), (0.016, 0.012), (0.014, 0.040 + 0.010 * w), (0, 0.058 + 0.012 * w)], (0.026 * math.cos(w * 2.1), -0.17 + 0.026 * math.sin(w * 2.1), 0.092), VARNISH, t, 6, rot=(0.25 * math.sin(w * 2.1), -0.25 * math.cos(w * 2.1), 0))
    bloom(i, s.p((0, 0.17, 0.142)), (-0.5, 0, 1), 0.058, WHITE)
    c = a.at((0.12, 0.22, top), 0)                                 # tray of cakes
    c.box((0, 0, 0.012), (0.34, 0.46, 0.022), VARNISH, DARKW, bevel=0.005)
    for x in range(3):
        for y in range(4):
            if (x, y) != (2, 1):
                c.box((-0.10 + 0.10 * x, -0.155 + 0.104 * y, 0.048), (0.075, 0.08, 0.05), FABRIC, shade(lin("#5A3018", 1.2), r.uniform(0.8, 1.3)), rot=(0, 0, r.uniform(-0.1, 0.1)), bevel=0.01)
                c.box((-0.10 + 0.10 * x, -0.155 + 0.104 * y, 0.076), (0.05, 0.03, 0.008), PAINT, RAINBOW[(x + y) % 7], rot=(0, 0, r.random() * 3), bevel=0)
    lava(a, (-0.12, 0.62, top), "#A860FF", 1.1)
    a.k.lathe([(0.06, 0), (0.075, 0.10), (0.085, 0.10), (0.085, 0.13), (0, 0.11)], a.p((0.12, 0.72, top)), STEEL, ORANGE, 10)                         # cactus with a hat
    a.cushion((0.12, 0.72, top + 0.21), (0.11, 0.11, 0.24), FABRIC, LEAF, r=0.05, seg=4)
    a.pipe([(0.12, 0.76, top + 0.18), (0.12, 0.83, top + 0.19), (0.12, 0.83, top + 0.27)], 0.022, FABRIC, LEAF, 7, caps=True)
    a.lathe([(0.10, 0), (0.105, 0.01), (0.045, 0.015), (0.035, 0.07), (0, 0.075)], (0.12, 0.72, top + 0.315), FABRIC, YELLOW, 12)
    b = a.at((0.02, 1.0, top))                                     # tip jar
    b.lathe([(0.06, 0), (0.065, 0.14), (0.05, 0.17)], (0, 0, 0), GLASS, (0.60, 0.72, 0.70), 10)
    cash(b, (0, 0, 0.15), 40, 1)
    # blackboard on the counter front corner post, prices
    k = At(i, (3.45, -2.28 + 0.02, Z + 1.50), rot=Matrix.Rotation(math.radians(140), 3, "Z"))
    k = At(i, (4.20, -1.62, Z + 1.34), rot=Matrix((V((0, -1, 0)), V((0, 0, 1)), V((-1, 0, 0)))).transposed())
    k.box((0, 0, 0), (0.74, 0.92, 0.03), PAINT, lin("#26302C", 1.1), bevel=0)
    for sx in (-1, 1):
        k.box((sx * 0.38, 0, 0.006), (0.045, 1.0, 0.045), VARNISH, BAM2)
        k.box((0, sx * 0.47, 0.006), (0.80, 0.045, 0.045), VARNISH, BAM2)
    k.text("MENÜ", 0.17, (0, 0.33, 0.016), PAINT, YELLOW, right=(1, 0, 0), up=(0, 1, 0), thick=0.004)
    for q, (tx, t) in enumerate((("ÇAY", WHITE), ("KEK", PINK), ("ÇİÇEK", LIME), ("HUZUR: BEDAVA", SKY))):
        k.text(tx, 0.105 if q < 3 else 0.072, (0, 0.14 - 0.155 * q, 0.016), PAINT, t, right=(1, 0, 0), up=(0, 1, 0), thick=0.002)
    # behind the trader: a peace sign wound with flowers and a pot of flowers on crates
    for y in (-0.95, 0.95):
        i.crate((5.85, y, Z), (0.50, 0.44, 0.38), shade([PINK, SKY][y > 0], 0.9), 0.1 * y)
    b = peace_stand(i, (5.85, 0.95, Z + 0.385), 0.27, 80, WHITE, YELLOW)
    for q in range(11):
        w = TAU * (q + 0.5) / 11 - math.pi / 2
        for s in (-1, 1) if q % 3 == 1 else (1,):
            bloom(i, b.p((0.27 * math.cos(w), 0.022 * s, 0.27 * math.sin(w))), b.R @ V((0.25 * math.cos(w), s, 0.25 * math.sin(w))), 0.062 if q % 2 else 0.080, [PINK, YELLOW, ORANGE, SKY][q % 4], RUST if q % 4 == 1 else YELLOW, 7)
        leaf(i, b.p((0.27 * math.cos(w), 0, 0.27 * math.sin(w))), b.R @ V((math.cos(w) - 0.8 * math.sin(w), 0.3, math.sin(w) + 0.8 * math.cos(w))), 0.11, 0.05, shade(LEAF, 0.8 + 0.05 * q), 0.3, 2)
    flowerpot(i, (5.85, -0.95, Z + 0.385), 0.46, 21, [PINK, WHITE, YELLOW, ORANGE, PURPLE], TEAL, YELLOW, 0.135, 11, (-0.5, 0, 0))
    beanbag(i, (6.05, 0.0, Z), 0.36, PINK, 0, ORANGE)
    # open deck: carpet, beanbags, drum table, tea
    a = At(i, (0.05, -1.35, Z + 0.012), 0)
    for q in range(6):
        a.disc((0, 0, 0.0015 * q), 1.12 - 0.17 * q, 1.12 - 0.17 * q, FABRIC, [RUST, YELLOW, TEAL, WHITE, PURPLE, ORANGE][q], seg=26)
    for q in range(12):
        w = TAU * q / 12
        a.flat([(0.62 * math.cos(w - 0.10), 0.62 * math.sin(w - 0.10), 0.011), (0.95 * math.cos(w), 0.95 * math.sin(w), 0.011), (0.62 * math.cos(w + 0.10), 0.62 * math.sin(w + 0.10), 0.011)], FABRIC, PINK if q % 2 else WHITE)
    spool(i, (0.05, -1.55, Z), 0.34, 0.36, lin("#B8683A", 1.3))
    i.solid((0.05, -1.55, Z + 0.2), (0.6, 0.6, 0.4))
    for x, y, rr, yaw, t1, t2 in ((-0.80, -1.75, 0.46, 20, PINK, PURPLE), (0.88, -1.88, 0.46, 160, LIME, YELLOW)):
        beanbag(i, (x, y, Z), rr, t1, yaw, t2)
        i.solid((x, y, Z + 0.2), (rr * 1.7, rr * 1.7, 0.4))
    t = At(i, (0.05, -1.55, Z + 0.36))
    t.lathe([(0.05, 0), (0.085, 0.03), (0.09, 0.08), (0.05, 0.13), (0.015, 0.14), (0.02, 0.165), (0, 0.17)], (0, 0.03, 0), PAINT, SKY, 12)
    t.pipe([(0.08, 0.03, 0.06), (0.13, 0.03, 0.09), (0.15, 0.03, 0.13)], 0.013, PAINT, SKY, 6)
    for q in ((-0.16, 0.12), (-0.12, -0.14), (0.16, -0.12)):
        t.lathe([(0.024, 0), (0.034, 0.05), (0.028, 0.05), (0, 0.03)], (*q, 0), PAINT, [YELLOW, PINK, ORANGE][int(q[0] * 10) % 3], 8)
    # under the stairs: crates, a basket of dyed cloth, a palm
    i.crate((-1.32, 1.95, Z), (0.62, 0.62, 0.55), YELLOW, 0.05)
    i.crate((-1.36, 1.98, Z + 0.56), (0.50, 0.50, 0.42), TEAL, 0.35)
    b = V((-1.36, 1.98, Z + 0.985))
    i.lathe([(0, 0.0), (0.135, 0.0)] + [(0.150 + 0.004 * q + (0.010 if q % 2 else 0.0), 0.012 + 0.022 * q) for q in range(10)] + [(0.200, 0.222), (0.188, 0.236), (0.172, 0.222), (0.165, 0.10), (0, 0.10)], b, FABRIC, W1, 12, tints=lambda j: shade(BAM, 0.72 if j % 2 else 1.0))
    for q, (w, L, t) in enumerate(((0.4, 0.44, [RUST, ORANGE, YELLOW, ORANGE, RUST]), (1.9, 0.52, [TEAL, SKY, WHITE, PURPLE, PINK]), (3.3, 0.40, [YELLOW, WHITE, PINK, WHITE, YELLOW]), (4.8, 0.48, [PURPLE, PINK, ORANGE, YELLOW, TEAL]))):
        e = V((math.cos(w), math.sin(w), 0))
        cloth_roll(i, b + e * 0.062 + V((0, 0, 0.05)), e * 0.20 + V((0, 0, 1)), 0.050, L, t)
    palm(i, (-0.55, 2.10, Z), 0.75, 9, 0.60, 0.13, RUST, LEAF, 0.19, seed=6)
    i.solid((-1.0, 1.98, Z + 0.5), (1.35, 0.70, 1.0))
    guitar(At(i, (-1.78, 0.72, Z + 0.02), rot=Matrix.Rotation(math.radians(-90), 3, "Z") @ Matrix.Rotation(0.14, 3, "X")), TEAL)
    palm(i, (-1.42, -1.62, Z), 0.95, 10, 0.44, 0.12, PURPLE, LEAF, 0.18, seed=9)
    i.solid((-1.45, -1.62, Z + 0.4), (0.40, 0.40, 0.8))


def terrace(i):
    r = random.Random(31)
    # hammock under the pergola
    a, b = V((-6.50, -1.10, UP + 1.45)), V((-4.50, -1.45, UP + 1.45))
    m = lambda t: a.lerp(b, t) - V((0, 0, 0.98 * 4 * t * (1 - t) * 0.92))
    w = V((0.17, 1, 0)).normalized()
    rows = [[m(0.12 + 0.76 * j / 12) + w * (0.36 * math.sin(math.pi * (0.12 + 0.76 * j / 12)) ** 0.6 * (2 * q / 6 - 1)) + V((0, 0, 0.16 * (2 * q / 6 - 1) ** 2)) for q in range(7)] for j in range(13)]
    i.sheet_of(rows, FABRIC, W1, n=(0, 0, 1), two=True, tints=lambda j, q: RAINBOW[q % 7])
    for e, o in ((a, rows[0]), (b, rows[-1])):
        for q in range(0, 7, 2):
            i.pipe([e, o[q]], 0.007, FABRIC, WHITE, 4)
    bamboo(i, (-6.50, -1.10, UP), a + V((0, 0, 0.1)), 0.05)
    bamboo(i, (-4.50, -1.45, UP), b + V((0, 0, 0.1)), 0.05)
    i.cushion(m(0.22) + V((0, 0, 0.12)), (0.24, 0.42, 0.12), FABRIC, PINK, rot=(0, 0.7, 0))
    i.solid((-5.5, -1.28, UP + 0.45), (2.05, 0.75, 0.9))
    a = At(i, (-3.95, 0.25, UP + 0.012), 0)                          # round carpet
    for q in range(5):
        a.disc((0, 0, 0.0015 * q), 1.05 - 0.19 * q, 1.05 - 0.19 * q, FABRIC, [PURPLE, WHITE, ORANGE, YELLOW, PINK][q], seg=24)
    for q in range(10):
        w0 = TAU * q / 10
        a.flat([(0.30 * math.cos(w0 - 0.2), 0.30 * math.sin(w0 - 0.2), 0.009), (0.84 * math.cos(w0), 0.84 * math.sin(w0), 0.009), (0.30 * math.cos(w0 + 0.2), 0.30 * math.sin(w0 + 0.2), 0.009)], FABRIC, TEAL if q % 2 else LIME)
    # palms along the port rail; between them a tub of paper windmills and a big pot of flowers
    for q, (x, y, h, kind) in enumerate(((-6.45, 1.55, 0.7, 0), (-5.85, 1.95, 0.6, 1), (-5.25, 2.02, 0.8, 0), (-3.95, 2.12, 0.6, 1), (-3.35, 2.18, 0.75, 0))):
        if q == 1:
            i.lathe([(0, 0), (0.135, 0), (0.165, 0.27), (0.178, 0.28), (0.178, 0.30), (0.150, 0.30), (0.145, 0.24), (0, 0.24)], (x, y, UP), PAINT, YELLOW, 14)
            for z in (0.07, 0.20):
                i.lathe([(0.143 + 0.11 * (z - 0.07), z - 0.012), (0.149 + 0.11 * (z - 0.07), z), (0.146 + 0.11 * (z - 0.07), z + 0.012)], (x, y, UP), BRASS, GOLD, 14)
            for m, (dx, dy, z, rr, t1, t2) in enumerate(((-0.09, 0.02, 0.80, 0.155, PINK, WHITE), (0.10, 0.04, 1.02, 0.170, ORANGE, SKY), (0.03, -0.09, 0.62, 0.135, PURPLE, YELLOW))):
                t = V((x + dx * 1.5, y + dy, UP + z))
                i.pipe([(x + dx * 0.6, y + dy * 0.6, UP + 0.24), t], 0.009, VARNISH, BAM, 5)
                pinwheel(i, t + V((0.02, -0.03, 0)), (0.35 + 0.25 * m, -1, 0.15), rr, t1, t2)
            for m in range(7):                                   # pebbles hold the sticks
                nub(i, (x + 0.085 * math.cos(m * 0.9), y + 0.085 * math.sin(m * 0.9), UP + 0.245), 0.046, FABRIC, [WHITE, SKY, PINK][m % 3], 6, 0.7)
        elif kind:
            flowerpot(i, (x, y, UP), 0.52, 40 + q, [ORANGE, WHITE, PINK, YELLOW, PURPLE], PURPLE, YELLOW, 0.165, 11, (0, -0.3, 0))
        else:
            palm(i, (x, y, UP), h, 10, 0.58, 0.13, RAINBOW[(q + 2) % 7], shade(LEAF, r.uniform(0.8, 1.2)), 0.18, seed=q)
        i.solid((x, y, UP + 0.4), (0.38, 0.38, 0.8))
    # dream catcher and wind chime at the stern beam of the pergola
    catcher(i, (-6.55, 0.15, UP + 1.86), 0.27, 90, PURPLE, (ORANGE, SKY, PINK))
    chimes(i, (-6.55, 1.10, UP + 2.06))
    # sun flowers in a tub by the front rail
    c = V((-2.20, -2.18, UP))
    i.barrel(c, 0.24, 0.42, PINK, GOLD, slot=PAINT)
    for q in range(4):
        w0 = q * 1.6
        p = c + V((0.12 * math.cos(w0), 0.12 * math.sin(w0), 0.38))
        t = p + V((0.10 * math.cos(w0), 0.10 * math.sin(w0), 0.75 + 0.18 * (q % 3)))
        i.pipe([p, p.lerp(t, 0.5) + V((0.03, 0, 0)), t], 0.014, FABRIC, LEAF, 5)
        d = V((0.8 * math.cos(w0) + 0.4, 0.8 * math.sin(w0), 0.45)).normalized()
        k = At(i, t, rot=d.to_track_quat("Z", "Y").to_matrix())
        flower(k, 0.19, YELLOW, lin("#5A3018", 1.2), 11, FABRIC, 0.0)
        k2 = At(i, t, rot=(-d).to_track_quat("Z", "Y").to_matrix())
        flower(k2, 0.19, shade(YELLOW, 0.7), LEAF, 11, FABRIC, 0.0)
        for s in (-1, 1):
            leaf(i, p.lerp(t, 0.45), (s * math.sin(w0), -s * math.cos(w0), 0.5), 0.22, 0.11, LEAF, 1.2, 3)
    i.solid(c + V((0, 0, 0.4)), (0.46, 0.46, 0.8))
    # mushroom seats, low table with bubbles, surf board against the pergola, telescope
    for x, y, s, t in ((-3.10, -1.55, 0.40, RUST), (-3.75, -1.95, 0.34, ORANGE), (-2.95, -2.15, 0.28, PINK)):
        mushroom(i, (x, y, UP), s, t)
        i.solid((x, y, UP + s * 0.55), (s * 1.2, s * 1.2, s * 1.1))
    a = At(i, (-4.40, 1.72, UP + 0.02), rot=Matrix.Rotation(math.radians(80), 3, "Z") @ Matrix.Rotation(-0.10, 3, "X"))
    P = [(0.26 * math.sin(math.pi * min(1, t * 0.92 + 0.06)) ** 0.55, 2.0 * t) for t in [q / 12 for q in range(13)]]
    for y, n in ((0.035, 1), (-0.035, -1)):
        for (x0, z0), (x1, z1) in zip(P, P[1:]):
            for xa, xb, xc, xd, t in ((-1, -0.25, -0.25, -1, SKY), (-0.25, 0.25, 0.25, -0.25, YELLOW), (0.25, 1, 1, 0.25, PINK)):
                a.flat([(xa * x0, y, z0), (xb * x0, y, z0), (xc * x1, y, z1), (xd * x1, y, z1)], VARNISH, t, (0, n, 0))
    for s in (-1, 1):
        a.k.sheet_of([[a.p((s * x, y, z)) for y in (-0.035, 0.035)] for x, z in P], VARNISH, WHITE, n=a.R @ V((s, 0, 0)))
    a = At(i, (-2.25, -0.85, UP))
    for w in range(3):
        q = TAU * w / 3
        a.pipe([(0, 0, 0.95), (0.30 * math.cos(q), 0.30 * math.sin(q), 0)], 0.016, VARNISH, DARKW, 6)
    a.lathe([(0.045, -0.35), (0.05, -0.1), (0.05, 0.1), (0.065, 0.12), (0.065, 0.42), (0.055, 0.42), (0, 0.38)], (0, 0, 1.0), BRASS, GOLD, 12, rot=(0, 0.95, 0))
    i.solid((-2.25, -0.85, UP + 0.6), (0.42, 0.42, 1.2))


def night(n):
    # bamboo mast on the terrace corner with a glowing peace sign
    m = V((-1.98, -2.42, UP))
    bamboo(n, m, m + V((0, 0, 3.0)), 0.05, node=0.5)
    peace(At(n, m + V((0, 0, 3.32)), 60), 0.30, 0.030, GLOW, lin("#FFB040"))
    L = ["#FF7A50", "#FFD060", "#80E070", "#50C8E0", "#C080FF", "#FF70B0"]

    def string(a, b, k, sag, r=0.045, lamps=True):
        a, b = V(a), V(b)
        at = lambda t: a.lerp(b, t) - V((0, 0, sag * 4 * t * (1 - t)))
        n.pipe([at(i / (k * 2)) for i in range(k * 2 + 1)], 0.006, STEEL, (0.05, 0.05, 0.05), 4)
        for i in range(k):
            p = at((i + 0.5) / k)
            n.ball(p - V((0, 0, r)), r, GLOW, lin(L[i % 6], 0.8), 6)
    top = m + V((0, 0, 2.9))
    string(top, (-6.75, -2.1, UP + 2.42), 12, 0.35)
    string(top, (-4.45, 2.35, UP + 2.42), 10, 0.45)
    string(top, (3.1, -2.45, 3.72), 12, 0.7)
    string((-1.83, 2.55, UP + 1.02), (3.1, 2.45, 3.72), 12, 0.25)
    for s in (-1, 1):
        string((3.1, s * 2.55, 3.60), (6.4, s * 1.72, 3.10), 8, 0.12, 0.035)
    # big paper lanterns: under the awning, under the pergola, at the door
    for p, r, t, c in (((3.75, -0.75, 3.45), 0.17, "#FFB050", 0.05), ((3.75, 0.75, 3.45), 0.17, "#FF7A60", 0.05), ((5.55, 0.0, 3.20), 0.15, "#FFD890", 0.05), ((-5.5, 0.6, UP + 2.15), 0.18, "#C080FF", 0.02), ((-4.9, -0.1, UP + 2.15), 0.14, "#60D0E0", 0.02)):
        paper_lamp(n, p, r, t, c)
    n.lantern((-1.62, -1.10, 3.10), BAM, "#FFC46B", 1.1)
    n.lantern((-1.62, 0.55, 3.10), BAM, "#FFC46B", 1.1)
    for s in (1, -1):
        for x in GAP:
            y = s * (2.80 if x < 2 else 2.70)
            bamboo(n, (x + (-0.05 if x < 2 else 0.05), y, Z), (x + (-0.05 if x < 2 else 0.05), y, Z + 1.75), 0.045)
            n.lathe([(0.03, 1.72), (0.085, 1.80), (0.10, 1.92), (0.07, 2.04), (0.03, 2.08)], (x + (-0.05 if x < 2 else 0.05), y, Z), GLOW, lin("#FFB860" if x < 2 else "#FF8AB0"), 10)
            n.lathe([(0.12, 2.05), (0.03, 2.13), (0, 2.14)], (x + (-0.05 if x < 2 else 0.05), y, Z), VARNISH, BAM2, 8)
        n.lantern((-0.9, s * 2.72, Z + 1.0) if s < 0 else (6.9, 1.0, Z + 1.05), BAM, "#FFC46B", 0.9) if False else None
    # flag of the ship at the stern
    f = flag(n, (-7.02, 1.9, UP + 0.0 if False else 1.35), 2.6 if False else 1.55, (0.95, 0.70), WHITE, RAINBOW, (-0.8, 0.6))


def boarding(s):
    k = gangplank(s, "SM_Ship_Weed_Boarding", 2.35, -2.50, Z + 0.005, -5.80, 1.165, 1.26, PAINT, OAK, (VARNISH, BAM2), (VARNISH, BAM, ORANGE), lin("#B49F79", 1.1), light="#FFB860", planks=RAINBOW)
    y = 2.74
    for z, sag in ((0.95, 0.12), (0.55, 0.10)):
        k.rope([(GAP[0], y, Z + z), (GAP[1], y - 0.05, Z + z)], 0.022, sag=sag)
    fringe(k, (GAP[0], y, Z + 0.94), (GAP[1], y - 0.05, Z + 0.94), 8, 0.26, RAINBOW, 0.12, False)
    a = At(k, (2.35, y, Z + 0.52))
    a.box((0, 0, 0), (0.70, 0.03, 0.22), DECK, OAK, rot=(0, 0.05, 0), bevel=0.01)
    a.text("KAPALI", 0.15, (0, 0.017, 0), PAINT, RUST, right=(-1, 0, 0.05), thick=0.004)
    a.text("KAPALI", 0.15, (0, -0.017, 0), PAINT, RUST, right=(1, 0, -0.05), thick=0.004)
    k.solid((2.35, y, Z + 0.55), (1.60, 0.14, 1.30))


def squeeze(s, names):
    """Bow, stern and fenders pulled in a little: the footprint may be 14.85 x 5.90 m at most."""
    g = lambda q, lim, k: q if abs(q) <= lim else math.copysign(lim + (abs(q) - lim) * k, q)
    for k in s.kits:
        if k.name in names:
            k.v[:] = [V((g(v[0], 6.5, 0.88), g(v[1], 2.8, 0.84), v[2])) for v in k.v]
            for b in s.boxes.get(k.name, []):
                b[0][0] = round(g(b[0][0] / 100, 6.5, 0.88) * 100, 1)


def main():
    s = Ship("Stoner", 1.8)
    h = s.mesh("SM_Boat_Weed")
    hull(h)
    house(h)
    counter(h)
    outside(h)
    dark_glass(h)
    i = s.mesh("SM_Ship_Weed_Interior", 7000)
    cabin(i)
    shop(i)
    terrace(i)
    n = s.mesh("SM_Ship_Weed_NightKit")
    night(n)
    squeeze(s, ("SM_Boat_Weed", "SM_Ship_Weed_Interior", "SM_Ship_Weed_NightKit"))
    boarding(s)
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("counter", (4.0, 0, 3.05), "#FFC070", 1100, 440, cone=76, shadow=True)
    s.light("cabin", (-4.3, 0.0, 3.0), "#FFB070", 1200, 440, cone=86)
    s.light("glow", (-4.3, 0.0, 2.68), "#FFB070", 160, 150)                                 # the cloth under the ceiling
    s.light("terrace", (-4.3, 0.0, 5.20), "#D090FF", 1050, 380)
    s.trader((5.28, 0.0, Z), 180, (4.95, 0.0, Z + 0.92), (1.55, 1.90, 1.84))
    pier = [(2.35, -6.0), (2.35, -3.2), (2.35, -0.6)]
    s.walk("customer", pier + [(2.9, 0.0), (3.65, 0.0)])
    s.walk("cabin", pier + [(1.2, 0.0), (-0.6, -0.15), (-1.9, -0.30), (-3.0, -0.35), (-4.9, -0.75)])
    s.walk("terrace", pier + [(2.2, 1.72), (1.45, 1.72), (-1.9, 1.72), (-2.9, 0.9), (-4.2, 0.35), (-5.8, 0.35)])
    s.walk("other_side", pier + [(2.35, 2.0), (2.35, 3.6)], must_fail=True)
    s.finish(8 if "fast" in sys.argv else 20)
    e = Z + 1.62
    shots(s, "stoner", [("out", (12.0, -12.0, 6.0), (0.2, 0, 2.2), 38), ("other", (-12.5, 11.0, 7.5), (-0.4, 0, 2.2), 38), ("side", (0, -23, 3.8), (0, 0, 2.6), 42), ("trader", (2.55, -0.1, e), (4.9, 0, Z + 1.05), 20),
                        ("cabin", (-2.1, -0.35, e), (-5.6, 0.2, Z + 0.95), 18), ("cabin2", (-6.0, -0.1, e + 0.1), (-2.4, 0.3, Z + 0.9), 18), ("deck", (3.0, -1.6, e + 0.2), (-1.6, 0.4, Z + 1.1), 19), ("terrace", (-2.2, 0.2, UP + 1.65), (-6.2, 0.1, UP + 0.9), 18),
                        ("night", (11.5, -10.5, 4.6), (0.2, 0, 2.2), 36), ("trader_n", (2.4, -0.3, e), (4.9, 0, Z + 1.05), 20), ("cabin_n", (-2.1, -0.35, e), (-5.6, 0.2, Z + 0.95), 18)],
          [(5.28, 0, Z), (2.2, 1.0, Z), (-1.0, -0.1, Z), (-3.3, 0.2, UP)], night=("night", "trader_n", "cabin_n"))


if __name__ == "__main__":
    main()
