"""
G-50: the black market, a patched up smuggler trawler with an outrigger of oil drums and a shop in a freight container.
SM_Boat_BlackMarket, SM_Ship_BlackMarket_Interior, _NightKit, _Boarding (pier on kit -y), _BoardingLeft (pier on kit +y)

  blender -b --factory-startup -P build_ship_blackmarket_g50.py -- [fast] [pictures]

Frame in metres, x forward, y left (Unreal y = -y); pier edge |y| = 6.85, pier top z = 1.17, sea z = 0.27.
  hull middle y = 1.95, half width 2.92 (y -0.97..4.87) | deck z 1.35 | drums at y -4.6 | platform x 2.95..4.65, y -5.05..-0.9, z 1.35
  container x -3.4..2.8, y 2.10..4.70, inside 2.46 high, open at x 2.8 | stairs x 0..-3.6, y 0.90..2.00 | passage y -0.75..0.85
  deck house x -7.05..-3.6, inside z 1.35..3.88, door y -0.62..0.62 | roof deck z 4.10 | wheelhouse x -6.95..-4.95, y 0.6..3.3
  the bow is +x. G-330: the wheelhouse looks there: windows, console and wheel at its front wall (x -4.95), its door in the side wall y 0.6 (x -6.8..-5.8)
  openings in the bulwark x 3.10..4.50 on both sides
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import at, bulb_row, card, chips, fence, half_at, out, rect, shade, sweep, transom, frame, rug, glass_cup, bottles, life_ring, stool  # noqa: E402

YC, DZ, RZ = 1.95, 1.35, 4.10
RUST, TEALR, MUD, OLIVE, BOOT, ASH, OCHRE = (lin(h, 1.35) for h in ("#7A4128", "#2C5B62", "#4E463C", "#4F5637", "#5B2420", "#6A6E6C", "#A97B35"))
PATCH = [RUST, lin("#31505E", 1.35), ASH, OLIVE, lin("#86602F", 1.3), lin("#5C3A30", 1.35), lin("#8A8B82", 1.2)]
WOOD, OLDW, BLK = lin("#8A6C4C", 1.25), lin("#6E6A62", 1.3), lin("#26262A", 1.3)
G0, G1 = 3.10, 4.50
C0, C1, CY0, CY1 = -3.4, 2.8, 2.10, 4.70                                 # container
BINO = (2.2, 2.95, RZ, -20)                                              # the binoculars on the roof: where their tripod stands, the way they look


def drum(k, c, L=0.88, r=0.42, tint=RUST, axis="x", seg=14):
    """Oil drum lying along x, or standing."""
    P = [(0, 0.02), (r * 0.94, 0.02), (r * 0.96, 0), (r, 0.01), (r, L * 0.31), (r + 0.016, L * 0.33), (r, L * 0.35), (r, L * 0.65), (r + 0.016, L * 0.67), (r, L * 0.69), (r, L - 0.01), (r * 0.96, L), (r * 0.94, L - 0.02), (0, L - 0.02)]
    k.lathe(P, c, SHEET, tint, seg, rot=(0, PI / 2, 0) if axis == "x" else None)


def tyre(k, c, n, r=0.30, w=0.10):
    N = V(n).normalized()
    a = N.cross(V((0, 0, 1))).normalized()
    b = N.cross(a)
    k.pipe([V(c) + (a * math.cos(2 * PI * i / 14) + b * math.sin(2 * PI * i / 14)) * r for i in range(14)], w, FABRIC, lin("#1E1E20", 1.2), 7, closed=True)


def hanging_bulb(k, c, drop=0.35, light="#FFC46B", cage=True):
    c = V(c)
    e = c - V((0, 0, drop))
    k.pipe([c, e], 0.006, FABRIC, BLK, 4)
    k.lathe([(0.018, 0), (0.024, -0.05), (0.024, -0.06)], e, STEEL, BLK, 6)
    k.lathe([(0.0, -0.17), (0.035, -0.145), (0.042, -0.11), (0.018, -0.06)], e, GLOW, lin(light), 7)
    if cage:
        for i in range(4):
            d = V((math.cos(i * PI / 2), math.sin(i * PI / 2), 0))
            k.pipe([e + d * 0.026 - V((0, 0, 0.05)), e + d * 0.065 - V((0, 0, 0.11)), e - V((0, 0, 0.20))], 0.0045, STEEL, BLK, 4)


def carton(k, c, s, yaw=0.0, tint=None, tape=True, word=None):
    tint = tint or shade(lin("#B08A58", 1.2), k.r.uniform(0.75, 1.1))
    R = Matrix.Rotation(yaw, 3, "Z")
    c = V(c) + V((0, 0, s[2] / 2))
    k.box(c, s, FABRIC, tint, rot=R, bevel=0.006, skip="z")
    if tape:
        k.box(c + V((0, 0, s[2] / 2 + 0.001)), (s[0] + 0.004, 0.05, 0.004), FABRIC, lin("#C9B48A", 1.2), rot=R, bevel=0, skip="z")
    if word:
        k.text(word, min(0.16, s[2] * 0.4), c + R @ V((0, -s[1] / 2 - 0.001, 0)), R @ V((1, 0, 0)), (0, 0, 1), R @ V((0, -1, 0)), 0.003, FABRIC, k.r.choice([BLK, RED]), 0.002)


def sack(k, c, s=0.5, yaw=0.0, tint=lin("#A6905F", 1.2)):
    k.cushion(V(c) + V((0, 0, s * 0.23)), (s, s * 0.66, s * 0.46), tint=shade(tint, k.r.uniform(0.8, 1.1)), rot=(k.r.uniform(-.08, .08), k.r.uniform(-.08, .08), yaw), seg=3, r=s * 0.16)


def radio(k, c, yaw, tint):
    with at(k, *c, yaw):
        k.box((0, 0, 0.12), (0.34, 0.14, 0.24), VARNISH, tint, bevel=0.02)
        k.lathe([(0, 0), (0.075, 0.001), (0.075, 0.008), (0, 0.010)], (-0.075, -0.07, 0.12), FABRIC, BLK, 12, rot=(PI / 2, 0, 0))
        k.box((0.085, -0.072, 0.16), (0.12, 0.008, 0.06), GLOW, shade(lin("#FFB050"), 0.35), bevel=0)
        for x in (0.05, 0.12):
            k.lathe([(0.018, 0), (0.016, 0.02), (0, 0.022)], (x, -0.07, 0.07), BRASS, GOLD, 7, rot=(PI / 2, 0, 0))
        k.pipe([(0.14, 0.02, 0.24), (0.30, 0.02, 0.52)], 0.004, BRASS, CHROME, 4)


def shelf_goods(k, x0, x1, y, z, h, face):
    """What stands on one board of the shop shelf. face: +1 looks to +y."""
    x = x0 + 0.05
    while x < x1 - 0.12:
        w = k.r.uniform(0.16, 0.36)
        if x + w > x1:
            break
        kind = k.r.choice(["bottles", "cartons", "radio", "boxes", "watch", "jars", "books", "clock", "mask"])
        m = x + w / 2
        if kind == "bottles":
            bottles(k, x, x + w, y, z, every=0.085)
        elif kind == "cartons":
            t = k.r.choice([RED, NAVY, IVORY, GREEN, GOLD])
            for i in range(int(w / 0.065)):
                for j in range(k.r.randint(1, 3)):
                    k.box((x + 0.035 + i * 0.065, y, z + 0.045 + j * 0.092), (0.058, 0.22, 0.088), FABRIC, shade(t, k.r.uniform(0.85, 1.1)), bevel=0, skip="z")
                    k.box((x + 0.035 + i * 0.065, y + face * 0.001, z + 0.062 + j * 0.092), (0.060, 0.221, 0.022), FABRIC, IVORY if t != IVORY else RED, bevel=0, skip="zZ")
        elif kind == "radio" and w > 0.2 and h > 0.33:
            radio(k, (m, y, z), 180 if face > 0 else 0, k.r.choice([MAHOG, TEALR, OCHRE]))
            w = max(w, 0.38)
        elif kind == "watch":
            k.box((m, y, z + 0.05), (w - 0.02, 0.26, 0.10), VARNISH, WALNUT, bevel=0.008)
            k.box((m, y + face * 0.01, z + 0.108), (w - 0.06, 0.22, 0.012), FABRIC, WINE, bevel=0)
            for i in range(2):
                k.lathe([(0.0, 0.0), (0.024, 0.002), (0.024, 0.010), (0, 0.012)], (m - 0.05 + i * 0.1, y + face * 0.03, z + 0.115), BRASS, GOLD, 9)
                k.box((m - 0.05 + i * 0.1, y + face * 0.03, z + 0.116), (0.02, 0.18, 0.004), FABRIC, BLK, bevel=0)
        elif kind == "jars":
            for i in range(max(1, int(w / 0.12))):
                k.lathe([(0.05, 0), (0.052, 0.13), (0.04, 0.15)], (x + 0.06 + i * 0.12, y, z), GLASS, lin("#C8D8D0"), 8)
                k.lathe([(0, 0.10), (0.047, 0.10), (0.046, 0.005)], (x + 0.06 + i * 0.12, y, z), FABRIC, k.r.choice(COLS), 7)
                k.lathe([(0.045, 0.148), (0.045, 0.175), (0, 0.178)], (x + 0.06 + i * 0.12, y, z), BRASS, k.r.choice([GOLD, RED, CHROME]), 8)
        elif kind == "books":
            q = x + 0.02
            while q < x + w - 0.03:
                t = k.r.uniform(0.02, 0.045)
                hh = k.r.uniform(0.16, 0.24)
                k.box((q + t / 2, y, z + hh / 2), (t - 0.003, 0.16, hh), FABRIC, k.r.choice(COLS), bevel=0, skip="z")
                q += t
        elif kind == "clock":
            k.lathe([(0, 0), (0.10, 0.0), (0.10, 0.05), (0.085, 0.055)], (m, y, z + 0.115), BRASS, GOLD, 14, rot=(-face * PI / 2, 0, 0))
            k.lathe([(0, 0.052), (0.086, 0.052)], (m, y, z + 0.115), FABRIC, IVORY, 14, rot=(-face * PI / 2, 0, 0))
            for a, L in ((0.7, 0.045), (2.4, 0.07)):
                k.pipe([(m, y + face * 0.056, z + 0.115), (m + L * math.cos(a), y + face * 0.056, z + 0.115 + L * math.sin(a))], 0.004, STEEL, BLK, 3)
        elif kind == "mask":                                            # a wooden mask
            t = k.r.choice([MAHOG, OAK, RED])
            k.cushion((m, y + face * 0.04, z + 0.16), (0.20, 0.13, 0.30), VARNISH, t, r=1, seg=3, puff=0)
            for s in (-1, 1):
                k.lathe([(0, 0), (0.024, 0.002), (0, 0.012)], (m + s * 0.04, y + face * 0.092, z + 0.19), PAINT, IVORY, 7, rot=(-face * PI / 2, 0, 0))
            k.box((m, y + face * 0.10, z + 0.09), (0.09, 0.02, 0.022), PAINT, RED, bevel=0)
            k.box((m, y + face * 0.11, z + 0.15), (0.022, 0.03, 0.08), VARNISH, shade(t, 1.3), bevel=0)
        else:
            carton(k, (m, y, z), (w - 0.02, 0.26, min(h - 0.06, k.r.uniform(0.14, 0.28))), k.r.uniform(-0.05, 0.05))
        x += w + 0.02


def blackmarket():
    s = Ship("BlackMarket", 1.55)
    h = s.mesh("SM_Boat_BlackMarket")
    i = s.mesh("SM_Ship_BlackMarket_Interior", cull=7000)
    nk = s.mesh("SM_Ship_BlackMarket_NightKit", cull=15000)
    b0 = s.mesh("SM_Ship_BlackMarket_Boarding", cull=9000)
    b1 = s.mesh("SM_Ship_BlackMarket_BoardingLeft", cull=9000)

    # ------------------------------------------------ hull (built round y = 0, set down at YC)
    mid = [(0, 0), (2.0, .05), (2.65, .4), (2.88, .9), (2.92, 1.2), (2.92, 1.40)]
    st = [(-7.5, [(0, .2), (1.8, .26), (2.4, .6), (2.68, 1.0), (2.76, 1.25), (2.78, 1.42)]), (-5.5, mid), (-2, mid), (1.5, mid),
          (4.3, [(0, 0), (1.55, .06), (2.25, .42), (2.58, .92), (2.70, 1.22), (2.74, 1.40)]), (6.0, [(0, .05), (.7, .14), (1.3, .5), (1.72, 1.0), (1.96, 1.32), (2.08, 1.52)]),
          (7.0, [(0, .25), (.2, .35), (.55, .7), (.85, 1.1), (1.05, 1.45), (1.18, 1.72)]), (7.75, [(0, .7), (.03, .9), (.05, 1.2), (.07, 1.5), (.09, 1.75), (.11, 1.95)])]
    with at(h, 0, YC):
        rows = h.hull(st, [(0.42, SHEET, BOOT), (0.46, SHEET, lin("#9A9A8C", 1.2)), (9, SHEET, lin("#37474A", 1.4))], cols=5, inside=(0.05, DZ - 0.03, SHEET, lin("#5D6660", 1.3)))
        transom(h, st[0][1], -7.5, -1, SHEET, lin("#37474A", 1.4))
        half = half_at(rows, DZ, 0.02)
        hf = table(half)
        side = {z: table(half_at(rows, z)) for z in (0.55, 0.7, 0.85, 1.0, 1.1, 1.2, 1.3)}
        hy = lambda x, z: side[min(side, key=lambda q: abs(q - z))](x)
        # welded patches with rivets
        for sg in (1, -1):
            for q in range(13):
                x0 = -7.2 + q * 1.02 + h.r.uniform(-0.2, 0.2)
                w, z0, z1 = h.r.uniform(0.5, 1.0), h.r.choice([0.55, 0.7]), h.r.choice([1.0, 1.2, 1.3])
                x1 = min(x0 + w, 6.2)
                n, t = 3, h.r.choice(PATCH)
                P = [[V((lerp(x0, x1, u / n), sg * (hy(lerp(x0, x1, u / n), z) + 0.014), z)) for u in range(n + 1)] for z in (z0, (z0 + z1) / 2 if (z0 + z1) / 2 in side else 0.85, z1)]
                h.sheet_of(P, SHEET, t, n=(0, sg, 0), smooth=False)
                for u in range(5):
                    for z in (z0 + 0.03, z1 - 0.03):
                        x = lerp(x0 + 0.04, x1 - 0.04, u / 4)
                        h.bolt((x, sg * (hy(x, z) + 0.014), z), (0, sg, 0), 0.016, shade(t, 0.8), 5)
            sweep(h, [(r[0].x, sg * (r[-1].y + 0.01), r[-1].z - 0.12) for r in rows], rect(0.10, 0.10), STEEL, RUST)
            lo, hi = table(half_at(rows, 0.92)), table(half_at(rows, 1.16))      # the name lies on the hull: tangent along x and up, pushed out where the side bulges
            xs = [4.6 + 0.15 * q for q in range(11)]
            g = (hi(xs[-1]) - hi(xs[0])) / 1.5
            up = V((0, sg * (hi(5.35) - lo(5.35)) / 0.24, 1)).normalized()
            e = V((1, sg * g, 0)).normalized() * -sg
            n = e.cross(up).normalized()
            bulge = max(hi(x) - hi(5.35) - g * (x - 5.35) for x in xs)
            h.text("KISMET 34", 0.26, V((5.35, sg * ((hi(5.35) + lo(5.35)) / 2 + bulge), 1.04)) + n * 0.025, e, up, n, 0.008, PAINT, IVORY, 0.004)
        # deck and bulwark; every plate has its own colour
        h.deck(half, -7.48, 7.6, DZ, DECK, OLDW, step=0.5)
        h.deck_solid(half, -7.48, 7.2, DZ)
        BH = 0.86
        zt = lambda x: DZ + BH + max(0.0, x - 4.5) * 0.16
        X = [-7.45, -6.6, -5.7, -4.8, -3.9, -3.0, -2.1, -1.2, -0.3, 0.6, 1.5, 2.3, G0, G1, 5.2, 5.8, 6.4, 6.95, 7.4, 7.74]
        top = table([(q[0].x, q[-1].y) for q in rows])
        z0 = table([(q[0].x, q[-1].z - 0.08) for q in rows])
        for sg in (1, -1):
            for a, b in zip(X, X[1:]):
                if a == G0:
                    continue
                ya, yb = sg * max(0.03, top(a) - 0.03), sg * max(0.03, top(b) - 0.03)
                t = h.r.choice(PATCH + [lin("#37474A", 1.4)] * 5)
                for m, o in ((1, 0.03), (-1, -0.03)):
                    P = [(a, ya + sg * o, z0(a)), (b, yb + sg * o, z0(b)), (b, yb + sg * o, zt(b)), (a, ya + sg * o, zt(a))]
                    h.poly(P, SHEET, t if m > 0 else shade(lin("#5D6660", 1.3), h.r.uniform(0.8, 1.1)), (0, m * sg, 0), [(p[0], p[2]) for p in P], off=h.some())
                h.pipe([(a, ya, zt(a)), (b, yb, zt(b))], 0.045, STEEL, shade(RUST, h.r.uniform(0.8, 1.1)), 7, caps=True)
                h.box((a, ya - sg * 0.09, DZ + BH / 2), (0.05, 0.14, BH), STEEL, shade(RUST, 0.9), bevel=0)
                m = V(((a + b) / 2, (ya + yb) / 2, 0))
                h.solid((m.x, m.y, DZ + 0.55), (math.hypot(b - a, yb - ya) + 0.04, 0.14, 1.1), math.atan2(yb - ya, b - a))
            for x in (G0, G1):
                y = sg * (hf(x) - 0.03)
                h.box((x, y, DZ + 0.56), (0.10, 0.12, 1.12), STEEL, OCHRE, bevel=0.012)
                h.ball((x, y, DZ + 1.16), 0.055, STEEL, OCHRE, 6)
        y = hf(-7.45) - 0.03
        for m, o in ((-1, -0.03), (1, 0.03)):
            h.grid((-7.45 + o, -y, DZ - 0.1), (0, 2 * y, 0), (0, 0, BH + 0.1), SHEET, RUST if m < 0 else ASH, (m, 0, 0), 0.9)
        h.pipe([(-7.45, -y, DZ + BH), (-7.45, y, DZ + BH)], 0.045, STEEL, RUST, 7)
        h.solid((-7.45, 0, DZ + 0.55), (0.14, 2 * y, 1.1))
        h.box((7.76, 0, (z0(7.7) + zt(7.7)) / 2 + 0.05), (0.12, 0.16, zt(7.7) - z0(7.7) + 0.22), STEEL, RUST, bevel=0.03)
        h.text("KISMET", 0.30, (-7.49 - 0.02, 0, 0.98), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.012, PAINT, IVORY, 0.006)
        for x, sg in ((-6.0, 1), (-3.5, 1), (-0.6, 1), (1.9, 1), (5.4, 1), (-6.2, -1), (0.4, -1)):   # old tyres as fenders
            c = (x, sg * (hf(x) + 0.13), 1.05)
            tyre(h, c, (0.0, sg, 0), 0.24, 0.085)
            h.pipe([(x - 0.06, c[1], 1.26), (x, sg * (hf(x) - 0.02), zt(x)), (x + 0.06, c[1], 1.26)], 0.014, FABRIC, STRAW, 5)

    # ------------------------------------------------ outrigger: beams, drums in a cage, platform, net with loot
    FY = -4.6
    for q in range(8):
        drum(h, (-3.3 + q * 1.03, FY, 0.42), tint=h.r.choice([RUST, TEALR, OCHRE, lin("#8E2F26", 1.3), ASH, OLIVE]))
    h.lathe([(0, -0.75), (0.13, -0.7), (0.30, -0.42), (0.42, 0)], (-3.32, FY, 0.42), SHEET, RUST, 12, rot=(0, PI / 2, 0))
    h.lathe([(0.42, 0), (0.32, 0.45), (0.14, 0.80), (0, 0.86)], (4.82, FY, 0.42), SHEET, OCHRE, 12, rot=(0, PI / 2, 0))
    for y, z in ((FY - 0.34, 0.76), (FY + 0.34, 0.76), (FY - 0.40, 0.25), (FY + 0.40, 0.25)):
        h.pipe([(-3.7, y, z), (5.2, y, z)], 0.035, STEEL, RUST, 6, caps=True)
    for q in range(9):
        x = -3.34 + q * 1.03
        h.pipe([(x, FY + 0.46 * math.cos(a), 0.42 + 0.46 * math.sin(a)) for a in [w * PI / 6 for w in range(12)]], 0.022, STEEL, shade(RUST, 0.8), 4, closed=True)
    for x in (-2.7, 1.9):                                             # bent spars, lashed
        P = [(x, -0.5, 1.75), (x, -1.4, 2.02), (x, -2.5, 1.95), (x, -3.6, 1.45), (x, FY, 0.86)]
        h.pipe(P, 0.115, DECK, WOOD, 9, r2=0.085)
        for y, z in ((-1.05, 1.93), (-2.5, 1.95), (-4.3, 1.06)):
            for w in range(5):
                h.pipe([(x + 0.135 * math.cos(a), y + (w - 2) * 0.045, z + 0.135 * math.sin(a)) for a in [g * PI / 4 for g in range(8)]], 0.02, FABRIC, shade(STRAW, h.r.uniform(0.7, 1)), 4, closed=True)
        h.box((x, FY, 0.92), (0.30, 0.55, 0.08), STEEL, RUST)
        h.box((x, -0.86, 1.62), (0.34, 0.30, 0.42), STEEL, ASH, bevel=0.02)
    net = lambda u, v: V((lerp(-2.7, 1.9, u), lerp(-1.2, -4.2, v), 1.62 - 0.35 * math.sin(PI * v) - 0.40 * math.sin(PI * u) * math.sin(PI * v) - 0.45 * v))
    for q in range(15):
        h.pipe([net(q / 14, w / 7) for w in range(8)], 0.011, FABRIC, STRAW, 3)
    for q in range(10):
        h.pipe([net(w / 9, q / 9) for w in range(10)], 0.011, FABRIC, STRAW, 3)
    for x, y, d, w in ((-1.4, -2.3, .55, 0.3), (-0.5, -2.9, .6, -0.2), (0.5, -2.2, .5, 0.5), (0.7, -3.1, .42, 0.1)):
        u, v = (x + 2.7) / 4.6, (y + 1.2) / -3.0
        h.crate((x, y, net(u, v).z + 0.02), (d, d * 0.8, d * 0.75), shade(WOOD, h.r.uniform(0.8, 1.1)), w)
    PX0, PX1 = 2.95, 4.65
    y0, y1 = -5.05, YC - hf(3.8) + 0.02
    for x in (PX0 + 0.12, 3.8, PX1 - 0.12):
        h.box((x, (y0 + y1) / 2, DZ - 0.16), (0.10, y1 - y0, 0.16), STEEL, RUST, bevel=0.01)
        h.pipe([(x, -1.05, 0.75), (x, -2.3, DZ - 0.22)], 0.04, STEEL, RUST, 6)
        h.pipe([(x, FY, 0.80), (x, FY, DZ - 0.1)], 0.05, STEEL, RUST, 6)
    n = 30
    for q in range(n):
        w = (y1 + 0.05 - y0) / n
        h.box(((PX0 + PX1) / 2 + h.r.uniform(-0.03, 0.03), y0 + (q + 0.5) * w, DZ - 0.03), (PX1 - PX0 + h.r.uniform(-0.03, 0.05), w - 0.012, 0.055), DECK, shade(h.r.choice([WOOD, OLDW, OLDW, lin("#9A7A52", 1.2), TEALR if q % 9 == 4 else OLDW]), h.r.uniform(0.75, 1.1)), bevel=0)
    h.floor_solid(PX0, PX1, y0, y1 + 0.4, DZ)
    for x in (PX0 + 0.03, PX1 - 0.03):
        h.rail([(x, y0 + 0.06, DZ), (x, y1 - 0.02, DZ)], 1.0, post=(0.05, STEEL, RUST), top=(0.05, STEEL, OCHRE), bars=2, every=1.0)
    for x in (PX0 + 0.03, PX1 - 0.03):
        h.ball((x, y0 + 0.06, DZ + 1.06), 0.06, STEEL, OCHRE, 6)

    # ------------------------------------------------ the container
    CT, FL = RZ - 0.02, DZ + 0.012
    blue = lin("#2F6E86", 1.35)
    zc0, zc1 = DZ + 0.14, RZ - 0.18
    corr = lambda x0, x1, y, z0, z1, n, t: h.corrugated((x0, y, z0), (1, 0, 0), (0, 0, 1), (0, n, 0), x1 - x0, z1 - z0, max(1, round((x1 - x0) / 0.24)), 0.018, t, 2)
    corr(C0, C1, CY1 - 0.03, zc0, zc1, 1, blue)
    HX0, HX1, HZ0, HZ1 = 0.55, 1.65, DZ + 1.02, DZ + 1.95                # hatch to the passage
    corr(C0, HX0, CY0 + 0.03, zc0, zc1, -1, blue)
    corr(HX1, C1, CY0 + 0.03, zc0, zc1, -1, blue)
    corr(HX0, HX1, CY0 + 0.03, zc0, HZ0, -1, blue)
    corr(HX0, HX1, CY0 + 0.03, HZ1, zc1, -1, blue)
    for x, zz in ((HX0, None), (HX1, None)):
        h.box((x, CY0 + 0.03, (HZ0 + HZ1) / 2), (0.05, 0.10, HZ1 - HZ0 + 0.05), STEEL, RUST, bevel=0.008)
    h.box(((HX0 + HX1) / 2, CY0 + 0.03, HZ0), (HX1 - HX0, 0.22, 0.05), DECK, WOOD, bevel=0.01)
    h.box(((HX0 + HX1) / 2, CY0 + 0.03, HZ1), (HX1 - HX0, 0.10, 0.05), STEEL, RUST, bevel=0.008)
    h.box(((HX0 + HX1) / 2, CY0 - 0.36, HZ1 + 0.16), (HX1 - HX0, 0.86, 0.03), SHEET, blue, rot=(0.42, 0, 0), bevel=0)
    for x in (HX0 + 0.05, HX1 - 0.05):
        h.pipe([(x, CY0, HZ1 - 0.35), (x, CY0 - 0.55, HZ1 + 0.06)], 0.012, STEEL, BLK, 5)
    h.corrugated((C0 + 0.03, CY0, zc0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), CY1 - CY0, zc1 - zc0, 11, 0.018, blue, 2)
    for x in (C0 + 0.06, C1 - 0.06):
        for y in (CY0 + 0.06, CY1 - 0.06):
            h.box((x, y, (DZ + RZ) / 2 - 0.02), (0.15, 0.15, RZ - DZ - 0.04), STEEL, shade(blue, 0.8), bevel=0.015)
            for z in (DZ + 0.07, RZ - 0.12):
                h.box((x, y, z), (0.18, 0.18, 0.14), STEEL, ASH, bevel=0.02)
    for y in (CY0 + 0.05, CY1 - 0.05):
        for z in (DZ + 0.08, RZ - 0.13):
            h.box(((C0 + C1) / 2, y, z), (C1 - C0 - 0.2, 0.12, 0.15), STEEL, shade(blue, 0.85), bevel=0.012)
    for x in (C0 + 0.06, C1 - 0.06):
        h.box((x, (CY0 + CY1) / 2, RZ - 0.13), (0.12, CY1 - CY0 - 0.2, 0.17), STEEL, shade(blue, 0.85), bevel=0.012)
    h.box((C0 + 0.06, (CY0 + CY1) / 2, DZ + 0.08), (0.12, CY1 - CY0 - 0.2, 0.15), STEEL, shade(blue, 0.85), bevel=0.012)
    h.text("KARADENİZ", 0.62, (-0.6, CY1 + 0.002, DZ + 1.7), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.012, PAINT, IVORY, 0.014)
    h.text("LOJİSTİK", 0.40, (-0.2, CY1 + 0.002, DZ + 1.12), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.012, PAINT, IVORY, 0.010)
    h.grid((C0 + 0.05, CY0 + 0.07, FL), (C1 - C0 - 0.05, 0, 0), (0, CY1 - CY0 - 0.14, 0), DECK, WOOD, (0, 0, 1), 0.5)
    h.solid(((C0 + C1) / 2, CY1 - 0.05, (DZ + RZ) / 2), (C1 - C0, 0.14, RZ - DZ - 0.1))
    h.solid(((C0 + C1) / 2, CY0 + 0.05, (DZ + RZ) / 2), (C1 - C0, 0.14, RZ - DZ - 0.1))
    h.solid((C0 + 0.05, (CY0 + CY1) / 2, (DZ + RZ) / 2), (0.14, CY1 - CY0, RZ - DZ - 0.1))
    # its one door leaf, turned back along the passage wall
    h.corrugated((C1 - 1.05, CY0 - 0.06, zc0), (1, 0, 0), (0, 0, 1), (0, -1, 0), 1.05, zc1 - zc0, 3, 0.02, shade(blue, 1.1), 2)
    for z in (zc0 + 0.02, zc1 - 0.02, (zc0 + zc1) / 2):
        h.box((C1 - 0.52, CY0 - 0.07, z), (1.05, 0.06, 0.07), STEEL, shade(blue, 0.8), bevel=0.008)
    for x in (C1 - 0.35, C1 - 0.75):
        h.pipe([(x, CY0 - 0.125, zc0), (x, CY0 - 0.125, zc1)], 0.022, STEEL, ASH, 6)
        h.box((x + 0.08, CY0 - 0.14, DZ + 1.1), (0.22, 0.03, 0.05), STEEL, RUST, bevel=0.008)

    # ------------------------------------------------ aft house with the wheelhouse on it
    A0, A1, AY0, AY1, AT = -7.05, -3.6, YC - 2.6, YC + 2.6, RZ - 0.18
    T = lambda k_=1.0: shade(lin("#8B8F80", 1.3), k_)
    kw = dict(inner=(PAINT, lin("#7E8E78", 1.4)), frame=(STEEL, RUST), step=0.7)
    zw = (DZ + 1.15, DZ + 1.85)
    h.wall_panel((A0, AY1), (A1, AY1), DZ, AT, 0.08, SHEET, T(), windows=[(0.7, 1.4, *zw), (2.1, 2.8, *zw)], **kw)
    h.wall_panel((A1, AY0), (A0, AY0), DZ, AT, 0.08, SHEET, T(0.95), windows=[(1.9, 2.6, *zw)], **kw)
    h.wall_panel((A0, AY0), (A0, AY1), DZ, AT, 0.08, SHEET, T(0.9), windows=[(1.4, 2.1, *zw), (3.2, 3.9, *zw)], **kw)
    DY0, DY1 = -0.60, 0.68
    h.wall_panel((A1, AY1), (A1, AY0), DZ, AT, 0.08, SHEET, T(1.05), doors=[(AY1 - DY1, AY1 - DY0, DZ + 2.2)], **kw)
    h.box((A1 + 0.06, DY1 + 0.65, DZ + 1.1), (0.05, 1.18, 2.12), STEEL, lin("#7A3327", 1.35), bevel=0.02)            # ship's door, open against the wall
    h.lathe([(0.16, 0), (0.20, 0), (0.20, 0.03), (0.16, 0.03)], (A1 + 0.085, DY1 + 0.65, DZ + 1.62), BRASS, BRASSY, 14, rot=(0, PI / 2, 0))
    h.lathe([(0, 0.012), (0.17, 0.012)], (A1 + 0.085, DY1 + 0.65, DZ + 1.62), GLASS, W1, 14, rot=(0, PI / 2, 0))
    h.pipe([(A1 + 0.14, DY1 + 0.65 + 0.16 * math.cos(a), DZ + 1.0 + 0.16 * math.sin(a)) for a in [q * PI / 5 for q in range(10)]], 0.014, STEEL, OCHRE, 5, closed=True)
    # roof deck over house and container
    for x0, x1, a, b, t in ((A0 - 0.1, A1 + 0.12, AY0 - 0.08, AY1 + 0.08, lin("#7D776A", 1.3)), (A1 + 0.12, C1 + 0.02, CY0 - 0.02, AY1 + 0.08 + 0.12, lin("#6E6A60", 1.3))):
        h.grid((x0, a, RZ), (x1 - x0, 0, 0), (0, b - a, 0), DECK if x0 < -5 else SHEET, t, (0, 0, 1), 0.6)
        h.grid((x0, a, RZ - 0.17), (x1 - x0, 0, 0), (0, b - a, 0), PAINT, lin("#9A9A88", 1.3), (0, 0, -1), 0.7)
        for p, q, nn in (((x0, a), (x1, a), (0, -1, 0)), ((x0, b), (x1, b), (0, 1, 0)), ((x0, a), (x0, b), (-1, 0, 0)), ((x1, a), (x1, b), (1, 0, 0))):
            h.grid((*p, RZ - 0.17), (q[0] - p[0], q[1] - p[1], 0), (0, 0, 0.17), STEEL, RUST, nn, 1.5)
        h.floor_solid(x0 - 0.02, x1 + 0.02, a, b, RZ, 0.17)
    UX0, UX1, UY0, UY1 = A0 - 0.02, C1 - 0.06, AY0, AY1 + 0.12
    SW, SY = 1.1, 1.45                                                 # stairs
    h.stairs((0.0, SY, DZ), 180, SW, RZ - DZ, 3.6 - 0.12, STEEL, shade(RUST, 1.1), side=(STEEL, OCHRE), rails=(1,), rail_kw=dict(post=(0.045, STEEL, RUST), top=(0.05, STEEL, OCHRE), bars=1, every=0.9))
    ur = dict(post=(0.045, STEEL, RUST), top=(0.05, STEEL, OCHRE), bars=2, every=1.1)
    h.rail([(UX1, CY0 + 0.06, RZ), (UX1, UY1, RZ), (UX0, UY1, RZ), (UX0, UY0, RZ), (A1 + 0.06, UY0, RZ), (A1 + 0.06, SY - SW / 2 - 0.04, RZ)], 1.0, **ur)
    h.rail([(A1 + 0.14, CY0 + 0.06, RZ), (UX1, CY0 + 0.06, RZ)], 1.0, **ur)
    # wheelhouse
    B0, B1, BY0, BY1, BT = -6.90, -4.95, 0.60, 3.30, RZ + 2.40
    WD0, WD1 = 0.85, 1.85                                               # its door: metres from the front corner along the side wall
    kw = dict(inner=(PAINT, lin("#8A9480", 1.35)), frame=(STEEL, RUST), step=0.7)
    zw = (RZ + 1.0, RZ + 1.95)
    grn = lin("#3F6B5C", 1.35)
    h.wall_panel((B0, BY1), (B1, BY1), RZ, BT, 0.07, SHEET, grn, windows=[(0.35, 1.6, *zw)], **kw)
    h.wall_panel((B1, BY0), (B0, BY0), RZ, BT, 0.07, SHEET, grn, doors=[(WD0, WD1, RZ + 2.17)], windows=[(0.14, 0.70, *zw)], **kw)      # G-330: the door, on the side of the stairs
    h.wall_panel((B0, BY0), (B0, BY1), RZ, BT, 0.07, SHEET, grn, windows=[(0.8, 1.9, *zw)], **kw)
    h.wall_panel((B1, BY1), (B1, BY0), RZ, BT, 0.07, SHEET, grn, windows=[(0.15, 1.29, *zw), (1.41, 2.55, *zw)], **kw)                 # the front: all windows
    h.box(((B0 + B1) / 2, (BY0 + BY1) / 2, BT + 0.05), (B1 - B0 + 0.5, BY1 - BY0 + 0.4, 0.10), SHEET, RUST, bevel=0.02)
    h.box((B1 + 0.06, BY0 - 0.0 - 0.52, RZ + 1.06), (0.05, 1.05, 2.06), STEEL, grn, bevel=0.02) if False else None
    # exhaust stack, mast with radar and antennas
    h.lathe([(0.24, 0), (0.24, 0.1), (0.17, 0.14), (0.17, 1.9), (0.21, 1.92), (0.21, 2.1), (0.15, 2.1), (0.15, 1.7), (0, 1.7)], (-6.55, 4.02, RZ), SHEET, RUST, 12)
    h.solid((-6.55, 4.02, RZ + 0.9), (0.42, 0.42, 1.8))
    m = (-5.9, 1.95)
    h.pipe([(*m, BT + 0.1), (*m, BT + 2.3)], 0.06, STEEL, ASH, 8, r2=0.035)
    h.pipe([(m[0], m[1] - 0.75, BT + 1.3), (m[0], m[1] + 0.75, BT + 1.3)], 0.025, STEEL, ASH, 5)
    h.box((m[0], m[1], BT + 1.75), (0.14, 1.0, 0.10), PAINT, IVORY, rot=(0, 0, 0.5), bevel=0.03)
    h.lathe([(0.02, 0.0), (0.18, 0.05), (0.32, 0.16)], (-6.55, 1.1, BT + 0.42), SHEET, ASH, 14, rot=(0.7, 0.5, 0))
    h.pipe([(-6.55, 1.1, BT + 0.08), (-6.55, 1.1, BT + 0.45)], 0.03, STEEL, RUST, 6)
    for x, y, q in ((-6.7, 3.0, 1.8), (-5.2, 3.0, 1.2), (-5.2, 0.9, 1.5)):
        h.pipe([(x, y, BT + 0.1), (x + 0.05, y, BT + 0.1 + q)], 0.012, STEEL, BLK, 4, r2=0.005)

    # ------------------------------------------------ crane and hold on the foredeck
    cx, cy = 6.15, YC - 0.0
    h.lathe([(0.24, 0), (0.24, 0.08), (0.13, 0.14), (0.11, 2.6), (0.14, 2.62), (0.14, 2.8), (0, 2.85)], (cx, cy, DZ), STEEL, OCHRE, 10)
    h.solid((cx, cy, DZ + 1.0), (0.34, 0.34, 2.0))
    tip = V((5.42, 3.68, DZ + 3.9))
    base_ = V((cx, cy, DZ + 0.95))
    h.pipe([base_, tip], 0.07, STEEL, OCHRE, 8, r2=0.045)
    h.pipe([(cx, cy, DZ + 2.78), tip], 0.012, STEEL, BLK, 4)
    d = (tip - base_)
    for q in range(8):
        a = base_ + d * (q + 0.5) / 8
        h.pipe([a + V((0, 0, 0.05)), base_ + d * (q + 1) / 8 + V((0, 0, 0.22 * math.sin(PI * (q + 1) / 8) + 0.05))], 0.014, STEEL, RUST, 4)
    h.pipe([base_ + d * 0.02] + [base_ + d * q / 8 + V((0, 0, 0.22 * math.sin(PI * q / 8) + 0.05)) for q in range(1, 8)] + [tip], 0.018, STEEL, RUST, 4)
    h.pipe([tip, tip - V((0, 0, 1.05))], 0.010, STEEL, BLK, 4)
    c = tip - V((0, 0, 1.45))                                           # crate in a sling, 2.0 m over the deck
    h.crate(c - V((0, 0, 0.30)), (0.62, 0.55, 0.5), WOOD, 0.4)
    for a in (0.7, 2.3, 3.8, 5.4):
        h.pipe([tip - V((0, 0, 1.05)), c + V((0.36 * math.cos(a), 0.33 * math.sin(a), 0.22)), c + V((0.30 * math.cos(a), 0.28 * math.sin(a), -0.32))], 0.012, FABRIC, STRAW, 4)
    h.lathe([(0.12, -0.2), (0.12, 0.2)], (cx - 0.22, cy, DZ + 0.55), STEEL, RUST, 10, rot=(PI / 2, 0, 0))

    top_y = table([(q[0].x, q[-1].y) for q in rows])
    # ================================================ interior and props
    # shop: shelves on both sides, counter across, the trader behind it
    TX, KX = -2.42, -1.72
    y0, y1 = CY0 + 0.12, CY1 - 0.12
    for y, f, x0, x1 in ((y0 + 0.16, 1, -1.25, 0.45), (y1 - 0.16, -1, -1.25, 2.45)):
        i.solid(((x0 + x1) / 2, y, DZ + 1.05), (x1 - x0, 0.34, 2.1))
        for x in [lerp(x0, x1, q / 3) for q in range(4)]:
            i.box((x, y, DZ + 1.08), (0.05, 0.32, 2.14), DECK, shade(WOOD, 0.8), bevel=0)
        for z in (0.12, 0.60, 1.08, 1.56, 2.02):
            i.box(((x0 + x1) / 2, y, DZ + z), (x1 - x0, 0.33, 0.035), DECK, shade(WOOD, i.r.uniform(0.85, 1.1)), bevel=0)
            for q in range(3):
                a, b = lerp(x0, x1, q / 3) + 0.03, lerp(x0, x1, (q + 1) / 3) - 0.03
                if z > 1.9:
                    carton(i, ((a + b) / 2, y, DZ + z + 0.02), (0.4, 0.28, 0.26), 0.05)
                    continue
                shelf_goods(i, a, b, y, DZ + z + 0.018, 0.44, f)
    i.solid((KX, (CY0 + CY1) / 2, DZ + 0.5), (0.62, y1 - y0, 1.0))
    with at(i, KX, (CY0 + CY1) / 2, DZ, 0):                             # counter of crates, a door for a top
        L = y1 - y0
        for q, (y, t) in enumerate(((-0.78, WOOD), (0.0, lin("#7A8458", 1.25)), (0.78, WOOD))):
            i.crate((0, y, 0), (0.52, 0.72, 0.88), shade(t, 1.0), 0)
            i.text(("KIRILIR", "MUZ", "OYUNCAK")[q], 0.11, (0.30, y, 0.45), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.004, PAINT, (RED, BLK, NAVY)[q], 0.003)
        i.box((0, 0, 0.94), (0.66, L, 0.07), PAINT, TEALR, bevel=0.015)
        i.box((0.0, 0, 0.978), (0.40, 1.1, 0.008), FABRIC, WINE, bevel=0)
        for q in range(4):                                              # watches laid out
            i.lathe([(0, 0), (0.024, 0.002), (0.024, 0.010), (0, 0.012)], (0.02, -0.42 + q * 0.11, 0.982), BRASS, (GOLD, CHROME)[q % 2], 9)
            i.box((0.02, -0.42 + q * 0.11, 0.984), (0.19, 0.02, 0.005), FABRIC, (BLK, MAHOG)[q % 2], bevel=0)
        i.box((-0.1, 0.32, 1.0), (0.26, 0.30, 0.04), STEEL, ASH, bevel=0.01)       # scales
        i.lathe([(0.02, 0), (0.02, 0.10), (0.13, 0.13), (0.14, 0.145)], (-0.1, 0.32, 1.02), BRASS, BRASSY, 12)
        i.lathe([(0, 0), (0.085, 0.0), (0.085, 0.02), (0, 0.022)], (0.035, 0.32, 1.10), FABRIC, IVORY, 12, rot=(0, PI / 2, 0))
        i.box((-0.05, 0.86, 1.10), (0.34, 0.40, 0.24), STEEL, OLIVE, bevel=0.03)    # cash register
        i.box((0.06, 0.86, 1.25), (0.16, 0.36, 0.14), GLASS, lin("#26302A"), bevel=0.02)
        i.text("42", 0.09, (0.145, 0.86, 1.25), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.003, GLOW, lin("#60FF80"), 0.002)
        for q in range(4):
            i.box((0.05, -0.90 + (q % 2) * 0.16, 1.0 + (q // 2) * 0.05), (0.18, 0.13, 0.045), FABRIC, lin("#7FA070", 1.15), bevel=0.004, rot=(0, 0, 0.12 * q))
        i.lathe([(0.05, 0), (0.05, 0.02), (0.012, 0.03), (0.012, 0.28)], (-0.12, -0.72, 0.975), BRASS, BRASSY, 8)          # desk lamp
        i.lathe([(0.03, 0.13), (0.10, 0.02), (0.105, 0.0)], (-0.08, -0.72, 1.18), PAINT, GREEN, 12)
        i.ball((-0.08, -0.72, 1.21), 0.035, GLOW, lin("#FFD890"), 7)
    for q in range(5):                                                  # behind him: cage with the good things
        i.pipe([(-3.16, y0 + 0.1 + q * 0.54, DZ), (-3.16, y0 + 0.1 + q * 0.54, DZ + 2.3)], 0.014, STEEL, BLK, 5)
    for z in (0.5, 1.0, 1.5):
        i.box((-3.14, (y0 + y1) / 2, DZ + z), (0.28, y1 - y0, 0.03), DECK, WOOD, bevel=0)
    for z in range(3):
        for q in range(4 - z):
            i.box((-3.14, y0 + 0.35 + (q + z * 0.5) * 0.15, DZ + 1.05 + z * 0.06), (0.20, 0.12, 0.055), BRASS, GOLD, bevel=0.012)
    bottles(i, y1 - 1.15, y1 - 0.1, -3.14, DZ + 1.52, "y")
    radio(i, (-3.14, y0 + 0.5, DZ + 1.52), 90, MAHOG)
    for q in range(3):
        carton(i, (-3.14, y1 - 0.3 - q * 0.42, DZ + 0.52), (0.26, 0.36, 0.34), 0.05, word=None)
        carton(i, (-3.14, y1 - 0.35 - q * 0.45, DZ + 1.02), (0.24, 0.34, 0.22), -0.05)
    with at(i, 1.95, y0 + 0.24, DZ, 0):                                 # mannequin with a stolen coat and price tag
        i.lathe([(0.20, 0), (0.20, 0.03), (0.03, 0.05), (0.025, 0.85)], (0, 0, 0), STEEL, BLK, 10)
        coat = lin("#7A3E2A", 1.3)
        el = lambda rx, ry, z, n=14: [V((rx * math.cos(2 * PI * q / n), ry * math.sin(2 * PI * q / n), z)) for q in range(n + 1)]
        i.sheet_of([el(0.215, 0.165, 0.60), el(0.20, 0.15, 0.80), el(0.165, 0.12, 1.05), el(0.205, 0.14, 1.28), el(0.20, 0.12, 1.40), el(0.10, 0.08, 1.48), el(0.055, 0.055, 1.50)], FABRIC, coat, outward=(0, 0, 1.0))
        for sg in (-1, 1):
            i.pipe([(sg * 0.18, 0, 1.38), (sg * 0.245, 0.0, 1.26), (sg * 0.27, 0.02, 1.02), (sg * 0.26, 0.06, 0.82)], 0.062, FABRIC, coat, 8, r2=0.048, caps=True)
            i.poly([(sg * 0.02, 0.128, 1.02), (sg * 0.10, 0.137, 1.30), (sg * 0.06, 0.095, 1.46), (sg * 0.012, 0.13, 1.20)], FABRIC, shade(coat, 1.5), (0, 1, 0))
            i.box((sg * 0.11, 0.150, 0.82), (0.10, 0.012, 0.03), FABRIC, shade(coat, 0.7), bevel=0)
        for q in range(4):
            i.lathe([(0, 0), (0.014, 0.002), (0, 0.008)], (0.02, 0.128 + 0.010 * abs(q - 1), 1.10 - q * 0.10), BRASS, GOLD, 7, rot=(-PI / 2, 0, 0))
        i.lathe([(0.04, 1.49), (0.045, 1.56), (0.085, 1.62), (0.098, 1.72), (0.08, 1.82), (0, 1.87)], (0, 0, 0), VARNISH, OAK, 12)
        i.lathe([(0.16, 1.775), (0.165, 1.785), (0.105, 1.80), (0.095, 1.90), (0.05, 1.925), (0, 1.90)], (0, 0, 0), FABRIC, BLK, 14)
        i.lathe([(0.108, 1.80), (0.106, 1.825)], (0, 0, 0), FABRIC, WINE, 14)
        i.box((0.12, 0.165, 1.0), (0.08, 0.006, 0.05), FABRIC, GOLD, bevel=0)
    i.solid((1.95, y0 + 0.24, DZ + 0.95), (0.4, 0.4, 1.9))
    rug(i, -1.2, 2.5, y0 + 0.55, y1 - 0.55, FL, lin("#5A2A3A", 1.3), OCHRE, 0.36)
    for x in (-2.0, 0.0, 1.9):
        hanging_bulb(i, (x, 3.4, AT), 0.28)
    i.pipe([(-2.4, 3.4, AT - 0.02), (2.6, 3.4, AT - 0.02)], 0.012, FABRIC, BLK, 4)
    for q in range(5):                                                  # hanging goods
        x = -1.0 + q * 0.36
        i.pipe([(x, 2.72, AT), (x, 2.72, AT - 0.12)], 0.004, FABRIC, STRAW, 3)
        i.lathe([(0, -0.34), (0.05, -0.30), (0.055, -0.20), (0.02, -0.12)], (x, 2.72, AT), BRASS, (GOLD, CHROME, lin("#B8683A", 1.3))[q % 3], 8)
    i.text("VERESİYE YOK", 0.15, (-3.0, 3.4, DZ + 2.16), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.012, GLOW, lin("#FF6040"), 0.008)
    # neon over the container's mouth
    i.box((C1 + 0.05, 3.4, RZ + 0.18), (0.06, 2.3, 0.52), SHEET, BLK, bevel=0.012)
    i.text("KARA BORSA", 0.34, (C1 + 0.085, 3.4, RZ + 0.18), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.02, GLOW, lin("#FF3A5A"), 0.008)
    # plastic strips pushed aside at the mouth
    for q in range(5):
        i.sheet_of([[(C1 - 0.05 + 0.02 * math.sin(3 * z + q), y1 - 0.02 - q * 0.05 - w * 0.10, RZ - 0.24 - z) for w in (0, 1)] for z in (0, 0.6, 1.2, 1.8, 2.3)], GLASS, lin("#A8B8A0"), n=(1, 0, 0), two=True)
    # awning of patched tarps before it
    pz = DZ + 2.62
    for y in (CY0 + 0.0, CY1 - 0.12):
        h.pipe([(4.62, y, DZ), (4.62, y, pz)], 0.035, DECK, WOOD, 7)
        h.solid((4.62, y, DZ + 1.2), (0.12, 0.12, 2.4))
    i.cloth((C1, CY0 - 0.05, RZ - 0.08), (C1, CY1 + 0.05, RZ - 0.08), (4.75, CY1 - 0.02, pz), (4.75, CY0 - 0.15, pz), sag=0.10, n=8, stripes=[lin("#6E3B2C", 1.3), OLIVE, lin("#8A7440", 1.2), lin("#6E3B2C", 1.3), TEALR])
    # ---- the store in the aft house
    f = DZ
    kx = lambda x, y: (x, y, f)
    with at(i, -6.98, YC + 1.35, f, 90):                                # bunk along the back wall (local x = ship y)
        for z in (0.35, 1.35):
            i.box((0, -0.36, z), (1.9, 0.74, 0.07), DECK, WOOD, bevel=0.01)
            i.cushion((0, -0.36, z + 0.10), (1.82, 0.68, 0.14), tint=lin("#6B7A86", 1.25), seg=3)
            i.cushion((0.72, -0.36, z + 0.20), (0.34, 0.5, 0.12), tint=IVORY, seg=3)
            i.cushion((-0.35, -0.38, z + 0.17), (1.1, 0.74, 0.10), tint=(RED, OLIVE)[z > 1], seg=3)
        for x in (-0.95, 0.95):
            for y in (-0.03, -0.70):
                i.box((x, y, 0.95), (0.07, 0.07, 1.9), DECK, shade(WOOD, 0.8), bevel=0.01)
        i.solid((0, -0.36, 0.9), (2.0, 0.76, 1.8))
    i.box((-4.75, AY1 - 0.38, f + 0.86), (1.7, 0.62, 0.06), DECK, WOOD, bevel=0.012)                                # radio bench
    i.solid((-4.75, AY1 - 0.38, f + 0.45), (1.7, 0.62, 0.9))
    for x in (-5.5, -4.0):
        for y in (AY1 - 0.62, AY1 - 0.12):
            i.box((x, y, f + 0.42), (0.07, 0.07, 0.84), DECK, shade(WOOD, 0.8), bevel=0)
    for q, (x, w, t) in enumerate(((-5.25, 0.46, OLIVE), (-4.72, 0.5, ASH), (-4.2, 0.4, OLIVE))):
        i.box((x, AY1 - 0.30, f + 1.06), (w, 0.34, 0.34), STEEL, t, bevel=0.015)
        i.box((x - 0.06, AY1 - 0.475, f + 1.12), (w * 0.5, 0.01, 0.10), GLOW, shade(lin(("#60FF90", "#FFB050", "#60FF90")[q]), 0.35), bevel=0)
        for w_ in range(4):
            i.lathe([(0.022, 0), (0.018, 0.022), (0, 0.024)], (x - 0.13 + w_ * 0.085, AY1 - 0.47, f + 0.97), STEEL, BLK, 7, rot=(PI / 2, 0, 0))
        i.lathe([(0, 0), (0.045, 0.002), (0, 0.01)], (x + w * 0.32, AY1 - 0.47, f + 1.12), FABRIC, BLK, 9, rot=(PI / 2, 0, 0))
    i.pipe([(-4.95, AY1 - 0.62, f + 0.89), (-4.95, AY1 - 0.62, f + 1.06), (-4.95, AY1 - 0.68, f + 1.12)], 0.012, STEEL, BLK, 5)
    i.ball((-4.95, AY1 - 0.70, f + 1.13), 0.035, STEEL, ASH, 7)
    stool(i, -4.75, AY1 - 1.0, f, 0.46, OLIVE, ASH)
    # the false wall: a panel swung open, gold and boxes behind it
    with at(i, -5.35, AY0 + 0.05, f, 0):
        i.box((0, 0.10, 1.0), (1.3, 0.16, 1.6), DECK, shade(BLK, 1.0), bevel=0, skip="y")
        for z in (0.24, 0.78, 1.30):
            i.box((0, 0.24, z), (1.3, 0.30, 0.03), DECK, WOOD, bevel=0)
        for x in (-0.67, 0.67):
            i.box((x, 0.22, 1.0), (0.05, 0.36, 1.66), DECK, WOOD, bevel=0.008)
        i.box((0, 0.22, 1.82), (1.4, 0.36, 0.05), DECK, WOOD, bevel=0.008)
        for q in range(5):
            for z in range(2 if q < 4 else 1):
                i.box((-0.45 + q * 0.13, 0.26, 0.82 + z * 0.06), (0.11, 0.20, 0.055), BRASS, GOLD, bevel=0.01)
        i.lathe([(0.0, 0.0), (0.09, 0.02), (0.10, 0.14), (0.04, 0.2), (0.055, 0.28), (0.05, 0.28)], (0.42, 0.26, 0.80), BRASS, GOLD, 12)
        bottles(i, -0.6, 0.6, 0.25, 1.315)
        for q in range(3):
            carton(i, (-0.4 + q * 0.4, 0.25, 0.255), (0.34, 0.26, 0.32), 0.03 * q, word=("GİZLİ", None, None)[q])
        R = Matrix.Rotation(-1.9, 3, "Z")                               # the panel, painted like the wall
        i.box(V((0.70, 0.42, 1.0)) + R @ V((-0.62, 0, 0)) * -1.0, (1.24, 0.05, 1.6), PAINT, lin("#7E8E78", 1.4), rot=R, bevel=0.008) if False else None
        i.box((1.36, 0.10, 1.0), (1.26, 0.05, 1.62), PAINT, lin("#8A9A82", 1.4), rot=(0, 0, 0.05), bevel=0.008)
        for z in (0.4, 1.6):
            i.box((0.72, 0.13, z), (0.12, 0.03, 0.06), BRASS, BRASSY, bevel=0.004)
        i.solid((0, 0.22, 0.95), (1.45, 0.4, 1.9))
    i.solid((-4.0, AY0 + 0.15, f + 0.95), (1.2, 0.12, 1.9)) if False else None
    i.crate((-6.55, AY0 + 0.45, f), (0.7, 0.6, 0.6), WOOD, 0.05)
    i.crate((-6.55, AY0 + 0.45, f + 0.63), (0.55, 0.5, 0.45), lin("#7A8458", 1.2), 0.3)
    i.solid((-6.55, AY0 + 0.45, f + 0.55), (0.75, 0.65, 1.1))
    for q, (x, y) in enumerate(((-3.95, 2.3), (-3.95, 2.95))):
        i.barrel((x, y, f), 0.27, 0.78, (OAK, WOOD)[q])
        i.solid((x, y, f + 0.4), (0.5, 0.5, 0.8))
    i.lathe([(0, 0), (0.05, 0.002), (0.04, 0.12)], (-3.95, 2.3, f + 0.78), GLASS, lin("#7A4A1E"), 8)
    sack(i, (-6.6, 0.55, f), 0.6, 0.5)
    sack(i, (-6.55, 0.95, f), 0.55, -0.3)
    sack(i, (-6.6, 0.75, f + 0.25), 0.55, 0.1)
    i.box((-5.35, YC + 0.1, f + 0.36), (0.95, 0.75, 0.05), VARNISH, OAK, bevel=0.012)                                # low table with a map
    for x in (-0.4, 0.4):
        i.box((-5.35 + x, YC + 0.1, f + 0.17), (0.06, 0.6, 0.34), VARNISH, OAK, bevel=0)
    i.solid((-5.35, YC + 0.1, f + 0.2), (0.95, 0.75, 0.4))
    i.grid((-5.75, YC - 0.2, f + 0.388), (0.75, 0.05, 0), (-0.04, 0.55, 0), FABRIC, STRAW, (0, 0, 1))
    P = [(-5.65 + 0.1 * q, YC - 0.05 + 0.22 * math.sin(q * 1.1), f + 0.392) for q in range(7)]
    i.pipe(P, 0.004, FABRIC, RED, 3)
    i.lathe([(0.04, 0), (0.045, 0.09)], (-5.05, YC + 0.32, f + 0.385), PAINT, TEALR, 8)
    chips(i, (-5.1, YC, f + 0.387), 4)
    hanging_bulb(i, (-5.35, YC, AT - 0.0), 0.35)
    frame(i, (-3.66, 3.7, f + 1.6), 0.7, 0.5, (-1, 0), rim=(DECK, WOOD))
    # ---- foredeck: hidden compartment under a hatch, crates, drums, net
    with at(i, 5.35, YC - 1.05, DZ, 0):
        for x, y, a, b in ((0, 0.42, 1.0, 0.08), (0, -0.42, 1.0, 0.08), (0.5, 0, 0.08, 0.9), (-0.5, 0, 0.08, 0.9)):
            i.box((x, y, 0.11), (a, b, 0.24), DECK, WOOD, bevel=0.012)
        i.grid((-0.46, -0.38, 0.02), (0.92, 0, 0), (0, 0.76, 0), FABRIC, BLK, (0, 0, 1), 9)
        for q in range(6):
            i.bottle((-0.34 + q * 0.13, 0.22, 0.10), 0.26, lin("#6A3A1A", 1.4), 0.04, rot=(PI / 2, 0, 0), label=IVORY)
        for q in range(4):
            i.box((-0.25 + q * 0.17, -0.22, 0.06), (0.15, 0.24, 0.10), FABRIC, (RED, GOLD, NAVY, RED)[q], bevel=0.004)
        i.box((0, 0.62, 0.50), (0.98, 0.05, 0.82), DECK, OLDW, rot=(-0.35, 0, 0), bevel=0.01)
        i.pipe([(0.42, 0.40, 0.2), (0.42, 0.66, 0.62)], 0.012, STEEL, RUST, 5)
        i.solid((0, 0.1, 0.25), (1.08, 1.05, 0.5))
    CR = [(5.38, 3.68, .72, .6, .62, 0.1, 0), (5.38, 3.68, .5, .45, .42, 0.5, .65), (5.98, 3.35, .5, .5, .5, -0.2, 0)]
    for x, y, a, b, c_, w, z in CR:
        i.crate((x, y, DZ + z), (a, b, c_), shade(i.r.choice([WOOD, lin("#7A8458", 1.2), OLDW]), i.r.uniform(0.85, 1.1)), w)
    i.solid((5.38, 3.68, DZ + 0.55), (0.8, 0.68, 1.1))
    i.solid((5.98, 3.35, DZ + 0.25), (0.55, 0.55, 0.5))
    for q in range(5):
        i.pipe([(6.65 + 0.24 * math.cos(a), 1.95 + 0.24 * math.sin(a), DZ + 0.03 + q * 0.045) for a in [w * PI / 6 for w in range(12)]], 0.026, FABRIC, shade(STRAW, 0.9), 5, closed=True)
    # passage
    i.lathe([(0.0, 0.0), (0.14, 0.0), (0.14, 0.42), (0.10, 0.50), (0.04, 0.54), (0.04, 0.60)], (4.72, 4.20, DZ), SHEET, OCHRE, 10)
    i.lathe([(0.0, 0.0), (0.14, 0.0), (0.14, 0.42), (0.10, 0.50), (0.04, 0.54), (0.04, 0.60)], (5.0, 4.24, DZ), SHEET, RED, 10)
    i.solid((4.86, 4.22, DZ + 0.3), (0.58, 0.3, 0.6))
    # hung on the bulwark: buoys, nets, a ring; nobody trips over them
    for q in range(9):
        x = -3.1 + q * 0.16 + i.r.uniform(-0.03, 0.03)
        y = YC - top_y(x) + 0.17
        t = i.r.choice([RED, OCHRE, IVORY, TEALR])
        i.lathe([(0, -0.12), (0.06, -0.09), (0.075, 0), (0.06, 0.09), (0.02, 0.12)], (x, y, DZ + 0.45 + 0.14 * (q % 3)), PAINT, t, 8)
        i.lathe([(0.077, -0.02), (0.077, 0.02)], (x, y, DZ + 0.45 + 0.14 * (q % 3)), PAINT, IVORY if t != IVORY else RED, 8)
        i.pipe([(x, y, DZ + 0.57 + 0.14 * (q % 3)), (x, y - 0.08, DZ + 0.88)], 0.008, FABRIC, STRAW, 4)
    life_ring(i, (-1.1, YC - top_y(-1.1) + 0.13, DZ + 0.45), (0, 1, 0), 0.27)
    for q in range(4):
        x0 = 0.1 + q * 0.42
        y = YC - top_y(1.0) + 0.10
        i.sheet_of([[(x0 - 0.10 + 0.62 * u, y + 0.05 * math.sin(9 * u + q) + 0.05, DZ + 0.92 - (0.50 + 0.2 * math.sin(4 * u + q)) * v) for u in [w / 6 for w in range(7)]] for v in (0, .5, 1)], FABRIC, shade((TEALR, STRAW, OLIVE, STRAW)[q], 0.8), n=(0, 1, 0), two=True)
    # windlass with its chain and anchors at the bow
    i.box((6.95, YC, DZ + 0.12), (0.5, 0.62, 0.24), STEEL, RUST, bevel=0.03)
    i.lathe([(0.17, -0.26), (0.17, -0.22), (0.10, -0.20), (0.10, 0.20), (0.17, 0.22), (0.17, 0.26), (0, 0.26)], (6.95, YC, DZ + 0.42), STEEL, OLIVE, 12, rot=(PI / 2, 0, 0))
    for q in range(12):
        a = q * PI / 6
        i.pipe([(6.95 + 0.115 * math.cos(a), YC - 0.18 + q * 0.03, DZ + 0.42 + 0.115 * math.sin(a)), (6.95 + 0.115 * math.cos(a + 0.6), YC - 0.18 + q * 0.03, DZ + 0.42 + 0.115 * math.sin(a + 0.6))], 0.02, STEEL, ASH, 4)
    i.solid((6.95, YC, DZ + 0.3), (0.5, 0.62, 0.6))
    for sg in (1, -1):
        c = V((6.62, YC + sg * 1.86, 1.62))
        n = V((0.55, sg * 0.83, 0)).normalized()
        w = V((0, 0, 1)).cross(n)
        h.pipe([c + V((0, 0, 0.30)), c - V((0, 0, 0.35))], 0.032, STEEL, BLK, 7, caps=True)
        h.pipe([c + w * m_ * 0.27 + V((0, 0, -0.12 - 0.26 * (1 - (abs(m_)) ** 2))) for m_ in (-1, -0.7, -0.35, 0, 0.35, 0.7, 1)], 0.03, STEEL, BLK, 6, caps=True)
        h.pipe([c - w * 0.15 + V((0, 0, 0.22)), c + w * 0.15 + V((0, 0, 0.22))], 0.022, STEEL, BLK, 6, caps=True)
        h.pipe([c + V((0, 0, 0.30)), c + V((0, 0, 0.62)) - n * 0.12], 0.02, STEEL, ASH, 5)
    # store: fridge, oilskins on hooks, posters
    i.box((-4.02, 3.62, f + 0.72), (0.58, 0.56, 1.44), STEEL, lin("#C8CEC0", 1.3), bevel=0.05)
    i.box((-4.32, 3.62, f + 1.05), (0.02, 0.50, 0.03), STEEL, ASH, bevel=0)
    i.pipe([(-4.34, 3.42, f + 0.65), (-4.37, 3.42, f + 0.70), (-4.37, 3.42, f + 0.95), (-4.34, 3.42, f + 1.0)], 0.012, BRASS, CHROME, 5)
    i.solid((-4.02, 3.62, f + 0.72), (0.58, 0.56, 1.44))
    for q, w in enumerate((RED, GOLD, NAVY, GREEN)):
        i.box((-4.316, 3.50 + 0.09 * q, f + 1.22 + 0.05 * (q % 2)), (0.006, 0.05, 0.05), FABRIC, w, bevel=0)
    for q, t in enumerate((OCHRE, OLIVE)):                              # oilskins
        y = 1.05 + q * 0.42
        i.sheet_of([[(-3.70 - 0.05 * math.sin(PI * u) - 0.03 * math.sin(9 * u), y - w_ + 2 * w_ * u, f + z) for u in [g / 7 for g in range(8)]] for z, w_ in ((1.78, 0.05), (1.70, 0.15), (1.2, 0.17), (0.85, 0.21))], FABRIC, t, n=(-1, 0, 0), two=True)
        i.lathe([(0, 0.09), (0.07, 0.08), (0.10, 0.02), (0.17, -0.02)], (-3.76, y, f + 1.84), FABRIC, t, 10)
        i.pipe([(-3.64, y, f + 1.80), (-3.74, y, f + 1.82)], 0.012, BRASS, BRASSY, 5)
    for y, z, t, w in ((YC - 0.05, 1.62, IVORY, "ARANIYOR"), (0.42, 1.55, OCHRE, "TAKVİM")):
        i.box((-6.995, y, f + z), (0.006, 0.42, 0.58), FABRIC, t, bevel=0, rot=(0.04 if y > 1 else -0.05, 0, 0))
        i.text(w, 0.075, (-6.988, y, f + z + 0.21), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.002, FABRIC, BLK, 0.001)
        i.lathe([(0, 0), (0.10, 0.001)], (-6.99, y, f + z - 0.0), FABRIC, shade(MAHOG, 1.2) if y > 1 else RED, 12, rot=(0, PI / 2, 0))
    h.text("AKŞAM GEL", 0.30, (-0.75, CY0 - 0.01, DZ + 2.12), (1, 0, 0), (0.05, 0, 1), (0, -1, 0), 0.006, PAINT, lin("#E0568A", 1.3), 0.010)
    # under the stairs
    i.crate((-2.55, 1.5, DZ), (0.6, 0.7, 0.55), WOOD, 0.0)
    drum(i, (-3.15, 1.5, DZ), 0.85, 0.28, OCHRE, "z", 12)
    i.solid((-2.85, 1.5, DZ + 0.4), (1.2, 0.8, 0.8))
    # ---- roof: lookout
    with at(i, 0.9, 3.75, RZ, 200):                                    # deck chair
        for sg in (-1, 1):
            i.pipe([(0.55, sg * 0.28, 0), (-0.45, sg * 0.28, 0.75)], 0.018, DECK, WOOD, 5)
            i.pipe([(-0.40, sg * 0.25, 0), (0.45, sg * 0.25, 0.42)], 0.018, DECK, WOOD, 5)
        i.sheet_of([[(lerp(0.45, -0.45, t), y, lerp(0.42, 0.75, t) - 0.30 * math.sin(PI * t) + 0.05) for y in (-0.26, 0, 0.26)] for t in [q / 6 for q in range(7)]], FABRIC, RED, n=(0, 0, 1), two=True)
    with at(i, *BINO):                                                  # big binoculars on a tripod; the eyepieces are 18 cm behind its middle
        for a in (0.3, 2.4, 4.5):
            i.pipe([(0.05 * math.cos(a), 0.05 * math.sin(a), 1.1), (0.36 * math.cos(a), 0.36 * math.sin(a), 0)], 0.016, STEEL, BLK, 5)
        for sg in (-1, 1):
            i.lathe([(0, -0.18), (0.035, -0.18), (0.04, 0.02), (0.065, 0.08), (0.065, 0.24), (0.05, 0.24), (0.05, 0.22), (0, 0.22)], (0, sg * 0.08, 1.20), STEEL, OLIVE, 9, rot=(0, PI / 2, 0))
        i.box((0, 0, 1.18), (0.16, 0.12, 0.05), STEEL, BLK, bevel=0.008)
    i.crate((0.15, 4.25, RZ), (0.5, 0.42, 0.42), WOOD, 0.2)
    i.bottle((0.10, 4.25, RZ + 0.45), 0.26, lin("#6A3A1A", 1.4), label=IVORY)
    glass_cup(i, (0.26, 4.2, RZ + 0.45))
    for q, (x, y, w) in enumerate(((-2.6, 4.3, 0.2), (-2.0, 4.25, -0.1), (-2.3, 4.3, 0.05))):
        carton(i, (x, y, RZ + (0.38 if q == 2 else 0)), (0.5, 0.42, 0.36), w, word=("TV", "KAHVE", None)[q])
    i.solid((-2.3, 4.28, RZ + 0.4), (1.2, 0.5, 0.8))
    i.cloth((-1.6, 4.62, RZ + 0.95), (-0.4, 4.62, RZ + 0.95), (-0.4, 4.66, RZ + 0.3), (-1.6, 4.66, RZ + 0.3), sag=0.0, tint=lin("#8A7440", 1.2), n=4) if False else None
    P = [(-3.2, 2.25, RZ + 1.9), (2.6, 2.25, RZ + 1.9)]                  # washing line
    for x in (-3.3, 2.7):
        h.pipe([(x, 4.45, RZ), (x, 4.45, RZ + 2.15)], 0.022, DECK, WOOD, 6)
    LZ = RZ + 2.1
    i.rope([(-3.3, 4.45, LZ), (2.7, 4.45, LZ)], 0.007, STRAW, 0.10, 4)
    for x, t, w, hh in ((-1.5, IVORY, 0.5, 0.6), (-0.8, RED, 0.45, 0.55), (-0.15, TEALR, 0.40, 0.75), (1.55, OCHRE, 0.6, 0.5)):
        i.sheet_of([[(x + w * u, 4.45 + 0.03 * math.sin(6 * u + 4 * v), LZ - 0.09 - hh * v) for u in (0, .25, .5, .75, 1)] for v in (0, .5, 1)], FABRIC, t, n=(0, 1, 0), two=True)
    # ---- wheelhouse inside
    # G-330: console, wheel and radar stand at the front wall (they stood at the aft one: x -> B0 + B1 - x), the helmsman looks over them to the bow
    fx = lambda x: B0 + B1 - x
    i.box((fx(-6.6), 1.95, RZ + 0.45), (0.42, 2.4, 0.9), PAINT, OLIVE, bevel=0.02)
    i.solid((fx(-6.6), 1.95, RZ + 0.45), (0.42, 2.4, 0.9))
    i.box((fx(-6.58), 1.95, RZ + 0.92), (0.50, 2.45, 0.05), VARNISH, WALNUT, bevel=0.012)
    R = (0, -PI / 2, 0)                                                 # what is on the console looks aft, to him
    i.pipe([(fx(-6.33), 2.45 + 0.26 * math.cos(a), RZ + 0.98 + 0.26 * math.sin(a)) for a in [q * PI / 7 for q in range(14)]], 0.018, VARNISH, MAHOG, 6, closed=True)
    for q in range(3):
        a = q * PI / 3 + 0.4
        i.pipe([(fx(-6.33), 2.45 - 0.33 * math.cos(a), RZ + 0.98 - 0.33 * math.sin(a)), (fx(-6.33), 2.45 + 0.33 * math.cos(a), RZ + 0.98 + 0.33 * math.sin(a))], 0.012, VARNISH, MAHOG, 5)
    i.pipe([(fx(-6.5), 2.45, RZ + 0.98), (fx(-6.3), 2.45, RZ + 0.98)], 0.03, BRASS, BRASSY, 7, caps=True)
    i.box((fx(-6.62), 1.5, RZ + 1.10), (0.30, 0.42, 0.32), STEEL, BLK, bevel=0.02)                                   # radar
    i.lathe([(0, 0), (0.13, 0.001)], (fx(-6.465), 1.5, RZ + 1.12), GLOW, shade(lin("#40FF70"), 0.10), 14, rot=R)
    for a in (0.5, 1.9):
        i.box((fx(-6.462), 1.5 + 0.055 * math.cos(a), RZ + 1.12 + 0.055 * math.sin(a)), (0.004, 0.11, 0.005), GLOW, lin("#40FF70"), rot=(a, 0, 0), bevel=0)
    i.lathe([(0.13, 0), (0.15, 0.01), (0.15, 0.0)], (fx(-6.468), 1.5, RZ + 1.12), STEEL, ASH, 14, rot=R)
    for q in range(3):
        i.lathe([(0.05, 0), (0.05, 0.02), (0, 0.022)], (fx(-6.375), 1.05 + q * 0.13 - 0.05, RZ + 0.70), FABRIC, IVORY, 9, rot=R)
    i.box((fx(-6.55), 1.0, RZ + 0.955), (0.32, 0.36, 0.012), FABRIC, STRAW, rot=(0, 0, -0.2), bevel=0)
    stool(i, fx(-5.95), 2.45, RZ, 0.62, OLIVE, ASH)
    hanging_bulb(i, (-5.8, 1.95, BT), 0.25)
    # ================================================ night kit: bulbs from mast to bow, lanterns, flag
    L = [(m[0], m[1], BT + 1.3), (C1, CY0 + 0.1, RZ + 1.75), (cx, cy, DZ + 2.9), (7.7, YC, DZ + 1.7)]
    nk.bulbs(L[:2], every=0.75, sag=0.35, r=0.045, light="#FFC46B")
    nk.bulbs(L[1:3], every=0.7, sag=0.25, r=0.045, light="#FFC46B")
    nk.bulbs(L[2:], every=0.6, sag=0.15, r=0.045, light="#FFC46B")
    nk.bulbs([(C1, CY0 + 0.1, RZ + 1.75), (C1, CY1 - 0.1, RZ + 1.75), (-3.3, CY1 - 0.1, RZ + 1.75), (B1, BY1, BT)], every=0.8, sag=0.22, r=0.045, light="#FFB45A")
    for x, y in ((C1, CY0 + 0.1), (C1, CY1 - 0.1), (-3.3, CY1 - 0.1)):
        nk.pipe([(x, y, RZ), (x, y, RZ + 1.8)], 0.022, STEEL, RUST, 5)
    for p in ((4.62, CY0, pz - 0.05), (4.62, CY1 - 0.12, pz - 0.05)):
        nk.lantern(p, RUST, "#FFB45A", 1.2, STEEL)
    for x in (PX0 + 0.03, PX1 - 0.03):                                  # red and green lamp at the end of the outrigger
        nk.pipe([(x, -5.0, DZ + 1.05), (x, -5.0, DZ + 1.25)], 0.018, STEEL, BLK, 5)
        nk.ball((x, -5.0, DZ + 1.32), 0.07, GLOW, lin("#FF5030" if x < 3.5 else "#40FF80"), 8)
    P = [[(m[0] - 0.05 - u * 1.25, m[1] + 0.10 * math.sin(5 * u) * u, BT + 2.25 - v * 0.8 - 0.12 * u) for u in [q / 6 for q in range(7)]] for v in (0, 0.5, 1)]
    nk.sheet_of(P, FABRIC, BLK, n=(0, 1, 0), two=True)
    for sg in (1, -1):                                                  # an eye with a wink: the house's mark
        q = V((m[0] - 0.62, m[1] + 0.02 + sg * 0.05, BT + 1.80))
        nk.lathe([(0, 0), (0.20, 0.002)], q, FABRIC, IVORY, 12, rot=(-sg * PI / 2, 0, 0))
        nk.lathe([(0, 0.006), (0.09, 0.007)], q, FABRIC, RED, 10, rot=(-sg * PI / 2, 0, 0))
        nk.lathe([(0, 0.010), (0.04, 0.011)], q, FABRIC, BLK, 8, rot=(-sg * PI / 2, 0, 0))
    nk.lathe([(0, 0), (0.05, 0.02), (0.05, 0.09), (0, 0.12)], (m[0], m[1], BT + 2.3), GLOW, lin("#FFE0A0"), 8)

    # ================================================ gangplanks
    PEDGE, PTOP = 6.85, 1.17

    def plank(k, sg, y_in, y_out, z_in):
        """From the hull (y_in) to the pier (y_out); sg: side of the pier."""
        W, xm = 1.30, 3.8
        L, n = y_out - y_in, 13
        zo = PTOP + 0.05
        z = lambda q: lerp(z_in, zo, q)
        a = math.atan2(z_in - zo, L)
        for q in range(n):
            t = (q + 0.5) / n
            k.box((xm + k.r.uniform(-0.02, 0.02), sg * lerp(y_in, y_out, t), z(t) - 0.02), (W + k.r.uniform(-0.05, 0.05), L / n - 0.012, 0.045), DECK, shade(k.r.choice([WOOD, OLDW, OLDW]), k.r.uniform(0.75, 1.1)), rot=(-sg * a, 0, 0), bevel=0.006)
        for q in (0.1, 0.35, 0.6, 0.85):
            k.box((xm, sg * lerp(y_in, y_out, q), z(q) + 0.012), (W * 0.8, 0.035, 0.022), DECK, shade(WOOD, 0.7), rot=(-sg * a, 0, 0), bevel=0)
        for x in (xm - W / 2 + 0.07, xm + W / 2 - 0.07):
            k.box((x, sg * (y_in + y_out) / 2, (z_in + zo) / 2 - 0.09), (0.07, L - 0.5, 0.09), STEEL, RUST, rot=(-sg * a, 0, 0), bevel=0.01)
            tops = []
            for q in (0.06, 0.5, 0.94):
                p = V((x, sg * lerp(y_in, y_out, q), z(q)))
                k.pipe([p, p + V((0, 0, 0.95))], 0.02, STEEL, RUST, 6, caps=True)
                tops.append(p + V((0, 0, 0.92)))
            for dz in (0, -0.42):
                k.rope([p + V((0, 0, dz)) for p in tops], 0.014, STRAW, 0.07, 5)
            k.solid((x, sg * (y_in + y_out) / 2, (z_in + zo) / 2 + 0.5), (L, 0.08, 1.1 + abs(z_in - zo)), math.radians(90))
        # one ramp from the pier's top to the deck
        ln = math.hypot(L, z_in - PTOP - 0.02)
        p = math.atan2(z_in - PTOP - 0.02, L)
        yaw = -sg * PI / 2                                                # its +x end is the ship's
        k.solid((xm, sg * (y_in + y_out) / 2, (z_in + PTOP + 0.02) / 2 - 0.06), (ln, W, 0.12), yaw, p)

    def gate(k, y, z):
        """Chains with a sign across an opening, with collision."""
        for dz in (0.45, 0.92):
            q = [V((G0 + (G1 - G0) * u, y, z + dz - 0.12 * 4 * u * (1 - u))) for u in [w / 16 for w in range(17)]]
            for a, b in zip(q, q[1:]):
                k.pipe([a, b], 0.017 if int(a.x * 100) % 2 else 0.013, STEEL, ASH, 5)
        k.box(((G0 + G1) / 2, y, z + 0.62), (0.62, 0.03, 0.30), PAINT, OCHRE, bevel=0.008)
        for sg in (1, -1):
            k.text("KAPALI", 0.13, ((G0 + G1) / 2, y + sg * 0.016, z + 0.62), (-sg, 0, 0), (0, 0, 1), (0, sg, 0), 0.004, PAINT, BLK, 0.004)
        k.solid(((G0 + G1) / 2, y, z + 0.6), (G1 - G0 + 0.1, 0.12, 1.2))
    edge = YC + hf(3.8)
    plank(b0, -1, 4.80, 7.30, DZ + 0.03)
    gate(b0, edge - 0.05, DZ)
    plank(b1, 1, edge - 0.20, 7.30, DZ + 0.05)
    gate(b1, -4.98, DZ)

    # ================================================ data
    s.trader((TX, 3.4, DZ), 0, (-1.95, 3.4, DZ + 0.95), (1.9, 1.8, 1.84))
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("shop", (0.3, 3.4, 3.85), "#FFC070", 1700, 400, cone=76, shadow=True)
    s.light("store", (-5.3, 1.95, 3.75), "#FFB860", 950, 420, cone=86)
    s.light("foredeck", (4.3, 2.25, 3.80), "#FFB45A", 800, 430, cone=76)
    P = [(3.8, -6.9), (3.8, -1.2)]
    s.walk("trader", P + [(3.8, 2.2), (3.4, 3.4), (-0.9, 3.4)])
    s.walk("store", P + [(3.8, 0.6), (2.6, 0.1), (-3.2, 0.05), (-4.1, 0.10), (-4.5, 0.75), (-6.0, 1.05)])
    wd = B1 - (WD0 + WD1) / 2                                          # middle of the wheelhouse door
    s.walk("roof", P + [(3.8, 0.6), (1.3, 0.2), (0.85, 1.0), (0.6, SY), (0.0, SY), (-4.2, SY), (-4.2, 0.0), (wd, 0.0), (wd, 1.4)])      # round the front corner, in by the side door
    s.walk("lookout", P + [(3.8, 0.6), (1.3, 0.2), (0.85, 1.0), (0.6, SY), (0.0, SY), (-4.2, SY), (-4.2, 3.2), (1.4, 3.1)])
    s.walk("bow", P + [(4.0, 0.8), (4.0, 2.75), (5.4, 2.75), (5.6, 2.4)])
    s.walk("shut_side", [(3.8, 0.0), (3.8, 1.6), (3.9, 6.0)], must_fail=True)
    # G-330: where one can sit, and the binoculars
    seats = Seats()
    seats.add(fx(-5.95), 2.45, RZ, 0, 0.67, "Bar")                      # the helmsman's stool: he looks to the bow
    seats.add(-4.75, AY1 - 1.0, f, 90, 0.51)                           # stool at the radio bench
    seats.on((0.9, 3.75, RZ), 200, -0.10, 0, 0, 0.40)                  # deck chair of the lookout: where its cloth is 40 cm high
    c_, s_ = math.cos(math.radians(BINO[3])), math.sin(math.radians(BINO[3]))
    s.extra(deck_z=135, opening=dict(x=380, side=0, width=130), decks=[135, 410], pier_minus_y="SM_Ship_BlackMarket_BoardingLeft", pier_plus_y="SM_Ship_BlackMarket_Boarding",
            seats=seats.check(), scopes=[scope(BINO[0] - 0.21 * c_, BINO[1] - 0.21 * s_, BINO[2] + 1.20, BINO[3])])
    return s


VIEWS = [("out", (13.5, -13.5, 7.5), (0.2, 0.6, 2.4), 36), ("out2", (-13, 14, 7.0), (0, 1.0, 2.4), 36), ("shop", (3.6, 3.3, DZ + 1.62), (-2.4, 3.42, DZ + 1.05), 20), ("trader", (-0.75, 3.5, DZ + 1.62), (-2.6, 3.4, DZ + 1.1), 20),
         ("store", (-3.75, 0.1, DZ + 1.62), (-6.6, 2.4, DZ + 0.9), 17), ("roof", (-4.7, 4.1, RZ + 1.62), (3.5, 2.4, RZ + 0.7), 20), ("fore", (4.1, -4.6, DZ + 1.62), (4.0, 3.0, DZ + 1.3), 20), ("wheel", (-6.7, 1.3, RZ + 1.62), (-4.95, 2.15, RZ + 1.05), 17), ("wheel_out", (10.5, -8.0, 9.0), (-3.5, 1.9, 4.3), 42),
         ("back", (-3.7, 3.2, DZ + 1.62), (-5.9, -0.8, DZ + 0.9), 17), ("top", (0, 1, 22), (0, 1.01, 0), 34)]
MAN = [(TX_, 3.4, DZ) for TX_ in (-2.42,)] + [(4.3, 0.9, DZ), (-4.3, 3.6, RZ)]


if __name__ == "__main__":
    ship = blackmarket()
    left = ship.boxes.pop("SM_Ship_BlackMarket_BoardingLeft")                                      # the check walks from the pier on -y
    import build_ship_casino_g50 as c50
    c50.check_walks(ship, 1.17)
    ship.data["walks"], keep = {"trader_left": dict(pts=[[380, -690], [380, -220], [340, -340], [-90, -340]], must_fail=False), "shut_left": dict(pts=[[380, 0], [380, 650]], must_fail=True)}, ship.data["walks"]
    right = ship.boxes.pop("SM_Ship_BlackMarket_Boarding")
    ship.boxes["SM_Ship_BlackMarket_BoardingLeft"] = left
    c50.check_walks(ship, {"": 1.17, "shut_left": 1.35})
    ship.boxes["SM_Ship_BlackMarket_Boarding"], ship.data["walks"] = right, keep
    c50.check_walks = lambda *a, **k: None
    if "left" not in sys.argv:                                                                     # one gangplank in the pictures
        hide = next(k for k in ship.kits if k.name.endswith("BoardingLeft"))
        prev = ship.preview

        def preview(*a, **k):
            ship.kits = [q for q in ship.kits if q is not hide]
            prev(*a, **k)
        ship.preview = preview
    out(ship, "blackmarket", VIEWS, MAN, 1.17, night=("out", "shop", "fore"))
