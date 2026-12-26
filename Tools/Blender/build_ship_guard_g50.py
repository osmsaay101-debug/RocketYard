"""
G-50: the prison administration's patrol and supply ship ADALET-1.
SM_Boat_GuardShip, SM_Ship_Guard_Interior, SM_Ship_Guard_Boarding, GuardShip.json

  blender -b --factory-startup -P build_ship_guard_g50.py -- [fast] [pictures]

Frame in metres, x forward, y left (Unreal y = -y); the ship lies free in the water, sea z = 0.41.
  waist deck z 1.75, x -11.15..5.0 | foredeck z 2.95, x 5.0..10.9, steps x 3.3..5.0 at y -1.4
  boarding on -y (Unreal +y): ramp y -9.1..-5.9 from z -0.90 to 0.56 (24.5 degrees), x 3.2..4.6 | pontoon x 2.4..5.4, y -6.0..-3.35, top 0.56
     stair x 2.6 -> 0.6, y -4.42..-3.28, to 1.75 (30.8 degrees) | landing x -0.7..0.6 | opening x -0.65..0.55
  ground house x -8.6..-3.0, y -1.80..2.90, ceiling 4.24, door in the front y -1.45..-0.20 | covered passage y -3.0..-1.85 to the aft deck
     counter x -5.66..-5.04, y -0.5..2.8, trader's feet (-6.05, 1.25) | cell x -8.5..-6.4, y -1.7..0.45, open door
  bridge deck z 4.45, x -9.2..-2.9 | stairs x 0.6 -> -2.9, y 1.85..2.95 | bridge x -7.5..-4.15, y +-1.72, door in its +y side x -5.7..-4.5 | roof 6.92
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import at, half_at, out, rect, shade, sweep, transom, glass_cup, bottles, life_ring, stool, card  # noqa: E402
from ship_kit_g50 import SLOTS  # noqa: E402
from build_ship_blackmarket_g50 import carton, sack, radio, hanging_bulb, tyre, drum  # noqa: E402

SEA, DZ, FZ, BZ, HC = 0.41, 1.75, 2.95, 4.45, 4.24
NAVYG, HOUSE, PALE, RUST, BOOT, DECKG, ORANGE, YEL, WHITE, BLK, ASH, OLIVE, TARP = (lin("#36424E", 1.45), lin("#9DABB4", 1.45), lin("#93A48E", 1.35), lin("#7A4128", 1.35), lin("#8E2A20", 1.4), lin("#4C5550", 1.35),
                                                                                    lin("#E2601C", 1.25), lin("#D9A21E", 1.25), lin("#D8D8CC", 1.2), lin("#1F2226", 1.3), lin("#7A8086", 1.25), lin("#5A6040", 1.35), lin("#6A6A4A", 1.3))
HOUSE2 = lin("#5E6C78", 1.4)
KHAKI, UNI, WOOD = lin("#8A7A52", 1.25), lin("#2E4668", 1.35), lin("#8A6C4C", 1.25)
G0, G1 = -0.65, 0.55
HX0, HX1, HY0, HY1 = -8.6, -3.0, -1.80, 2.90
BX0, BX1, BY, BT = -7.5, -4.15, 1.72, 6.90
Z = V((0, 0, 1))


def grille(k, a, b, z0, z1, every=0.11, r=0.009, tint=BLK, hoops=3, solid=False):
    """Upright bars between a and b (x, y)."""
    a, b = V((*a, 0)), V((*b, 0))
    n = max(1, round((b - a).length / every))
    for q in range(n + 1):
        p = a.lerp(b, q / n)
        k.pipe([p + Z * z0, p + Z * z1], r, STEEL, tint, 4)
    for q in range(hoops):
        z = lerp(z0, z1, q / max(1, hoops - 1))
        k.pipe([a + Z * z, b + Z * z], r * 1.7, STEEL, tint, 4, caps=True)
    if solid:
        m = (a + b) / 2
        k.solid((m.x, m.y, (z0 + z1) / 2), ((b - a).length, 0.10, z1 - z0), math.atan2(b.y - a.y, b.x - a.x))


def port(k, c, n, r=0.17, lit=None):
    """Round window with a bolted ring."""
    N, c = V(n).normalized(), V(c)
    R = N.to_track_quat("Z", "Y").to_matrix()
    k.lathe([(r * 0.86, 0.0), (r * 1.22, 0.0), (r * 1.22, 0.03), (r * 0.94, 0.045), (r * 0.86, 0.02)], c, STEEL, ASH, 14, rot=R)
    k.lathe([(0, 0.012), (r * 0.9, 0.012)], c, GLOW if lit else GLASS, shade(lin(lit), 0.35) if lit else lin("#5C6E78"), 14, rot=R)
    for q in range(6):
        k.bolt(c + R @ V((r * 1.08 * math.cos(q * PI / 3), r * 1.08 * math.sin(q * PI / 3), 0.034)), N, 0.014, RUST, 5)


def hatch_wheel(k, c, n, r=0.16, tint=ORANGE):
    N, c = V(n).normalized(), V(c)
    R = N.to_track_quat("Z", "Y").to_matrix()
    P = [c + R @ V((r * math.cos(q * PI / 6), r * math.sin(q * PI / 6), 0.08)) for q in range(12)]
    k.pipe(P, 0.016, STEEL, tint, 5, closed=True)
    for q in (0, 4, 8):
        k.pipe([c + N * 0.08, P[q]], 0.012, STEEL, tint, 4)
    k.lathe([(0.03, 0), (0.03, 0.09), (0, 0.10)], c, STEEL, ASH, 7, rot=R)


def ship_door(k, c, n, w=1.0, h=1.9, tint=HOUSE, wheel=True):
    """Shut or leaning watertight door: plate with rounded frame, dogs, a wheel. c: middle of the lower edge."""
    N = V((*n, 0))
    R = Matrix((Z.cross(N), N, Z)).transposed()
    c = V(c) + Z * h / 2
    k.box(c + N * 0.02, (w + 0.10, 0.04, h + 0.10), STEEL, shade(tint, 0.75), rot=R, bevel=0.015)
    k.box(c + N * 0.05, (w, 0.05, h), SHEET, tint, rot=R, bevel=0.03)
    for z in (-0.32, 0.32):
        k.box(c + N * 0.078 + Z * z * h, (w - 0.18, 0.012, 0.10), STEEL, shade(tint, 0.85), rot=R, bevel=0)
    for s in (-1, 1):
        for z in (-0.36, 0.0, 0.36):
            k.box(c + R @ V((s * (w / 2 - 0.02), 0.09, z * h)), (0.13, 0.03, 0.045), STEEL, RUST, rot=R @ Matrix.Rotation(0.4 * s, 3, "Y"), bevel=0.006)
    if wheel:
        hatch_wheel(k, c + N * 0.07, N)


def hazard(k, a, b, up, n, every=0.16, slot=PAINT):
    """Yellow and black slanted stripes on a strip from a to b, `up` wide."""
    a, b, up = V(a), V(b), V(up)
    m = max(2, round((b - a).length / every))
    s = (b - a) / m
    off = k.some()
    for q in range(m):
        p = a + s * q
        P = [p, p + s, p + s + up, p + up]
        k.poly(P, slot, YEL if q % 2 else BLK, n, off=off)


def horn(k, c, d, s=1.0, tint=ASH):
    """Loudspeaker."""
    R = V(d).normalized().to_track_quat("Z", "Y").to_matrix()
    k.lathe([(0, -0.16 * s), (0.055 * s, -0.14 * s), (0.055 * s, -0.02 * s), (0.04 * s, 0.0), (0.075 * s, 0.10 * s), (0.17 * s, 0.22 * s), (0.18 * s, 0.22 * s), (0.08 * s, 0.09 * s), (0, 0.04 * s)], c, PAINT, tint, 12, rot=R)


def searchlight(k, c, d, s=1.0):
    """On a fork; c: foot."""
    c = V(c)
    D = V(d).normalized()
    R = D.to_track_quat("Z", "Y").to_matrix()
    h = c + Z * 0.42 * s
    k.lathe([(0.12 * s, 0), (0.12 * s, 0.03), (0.04 * s, 0.05), (0.04 * s, 0.16 * s)], c, STEEL, ASH, 10)
    w = Z.cross(D).normalized()
    k.pipe([h + w * 0.25 * s, h + w * 0.25 * s - Z * 0.22 * s, h - w * 0.25 * s - Z * 0.22 * s, h - w * 0.25 * s], 0.018 * s, STEEL, ASH, 5, caps=True)
    k.lathe([(0, -0.20 * s), (0.12 * s, -0.18 * s), (0.21 * s, -0.05 * s), (0.22 * s, 0.12 * s), (0.235 * s, 0.13 * s), (0.235 * s, 0.17 * s), (0.20 * s, 0.17 * s)], h, PAINT, NAVYG, 14, rot=R)
    k.lathe([(0, 0.15 * s), (0.205 * s, 0.15 * s)], h, GLOW, lin("#FFF2D0"), 14, rot=R)


def folded(k, c, n, tint, w=0.30, d=0.26):
    """Pile of folded cloth."""
    for q in range(n):
        k.box(V(c) + V((k.r.uniform(-.01, .01), k.r.uniform(-.01, .01), 0.028 + q * 0.055)), (w, d, 0.052), FABRIC, shade(tint, k.r.uniform(0.85, 1.15)), bevel=0.016, skip="z")


def jacket(k, c, n, tint, stripe=None, w=0.23):
    """Coat on a hook; c: hook, n: (x, y) out of the wall."""
    N, c = V((*n, 0)), V(c)
    e = Z.cross(N)
    rows = []
    for z, g, o in ((-0.05, 0.05, 0.05), (-0.13, w * 0.85, 0.07), (-0.45, w, 0.10), (-0.92, w * 1.12, 0.09)):
        rows.append([c + e * g * u + N * (o * (1 - 0.55 * u * u) + 0.012 * math.sin(9 * u + z * 7)) + Z * (z - 0.05 * abs(u) * (z > -0.2)) for u in (-1, -.7, -.35, 0, .35, .7, 1)])
    k.sheet_of(rows, FABRIC, tint, n=N, two=True)
    for s in (-1, 1):
        k.pipe([c + e * s * w * 0.8 + N * 0.05 - Z * 0.16, c + e * s * w * 1.18 + N * 0.06 - Z * 0.42, c + e * s * w * 1.15 + N * 0.09 - Z * 0.70], 0.052, FABRIC, tint, 6, r2=0.04, caps=True)
    if stripe:
        k.sheet_of([[p + N * 0.006 + Z * d for p in rows[2]] for d in (0.03, -0.04)], FABRIC, stripe, n=N)
    k.lathe([(0, 0), (0.02, 0.002), (0.012, 0.05), (0, 0.05)], c, BRASS, BRASSY, 6, rot=N.to_track_quat("Z", "Y").to_matrix())


def cap(k, c, tint=UNI, yaw=0.0):
    with at(k, *c, yaw):
        k.lathe([(0.095, 0), (0.10, 0.05), (0.135, 0.085), (0.12, 0.11), (0, 0.115)], (0, 0, 0), FABRIC, tint, 14)
        k.lathe([(0.103, 0.008), (0.104, 0.042)], (0, 0, 0), FABRIC, BLK, 14)
        k.poly([(0.08, -0.07, 0.012), (0.155, -0.04, 0.0), (0.165, 0, -0.002), (0.155, 0.04, 0.0), (0.08, 0.07, 0.012)], FABRIC, BLK, (0, 0, 1))
        k.lathe([(0, 0), (0.02, 0.003), (0, 0.01)], (0.112, 0, 0.055), BRASS, GOLD, 6, rot=(0, 1.2, 0))


def boots(k, c, yaw=0.0, tint=BLK):
    with at(k, *c, yaw):
        for y in (-0.055, 0.055):
            k.cushion((0.04, y, 0.045), (0.25, 0.09, 0.09), VARNISH, tint, seg=2)
            k.lathe([(0.045, 0.05), (0.048, 0.24), (0.040, 0.24)], (-0.04, y, 0), VARNISH, tint, 8)


def tea(k, c):
    c = V(c)
    k.lathe([(0, 0.002), (0.045, 0.004), (0.05, 0.010)], c, PAINT, WHITE, 10)
    k.lathe([(0.020, 0.008), (0.027, 0.03), (0.020, 0.055), (0.028, 0.09)], c, GLASS, lin("#F0E8E0"), 9)
    k.lathe([(0, 0.075), (0.022, 0.075), (0.018, 0.055), (0.024, 0.03), (0.017, 0.010)], c, FABRIC, lin("#A83A12", 1.2), 9)


def paper(k, c, w, h, n, tint, lines=(), up=(0, 0, 1)):
    """Sheet on a wall with lines [(z, size, words, tint)]."""
    N, c, U = V(n).normalized(), V(c), V(up)
    e = U.cross(N)
    k.poly([c + e * a * w / 2 + U * b * h / 2 + N * 0.004 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], FABRIC, tint, N)
    for z, s, words, t in lines:
        k.text(words, s, c + U * z + N * 0.006, e, U, N, 0.002, FABRIC, t, 0.001)


def island_map(k, c, w, h, n):
    """Framed map of the island: sea, coast, rings, paths, pins."""
    N, c = V((*n, 0)), V(c)
    e = Z.cross(N)
    R = Matrix((e, N, Z)).transposed()
    p = lambda a, b, d: c + e * a * w / 2 + Z * b * h / 2 + N * d
    k.box(c + N * 0.01, (w + 0.08, 0.03, h + 0.08), VARNISH, OAK, rot=R, bevel=0.008)
    k.poly([p(a, b, 0.027) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], FABRIC, lin("#7FA8B0", 1.2), N)
    blob = lambda s, cx, cy, m=22: [p(cx + s * (0.72 + 0.10 * math.sin(3 * q * 2 * PI / m + 1) + 0.07 * math.sin(5 * q * 2 * PI / m)) * math.cos(q * 2 * PI / m), cy + s * 1.05 * (0.66 + 0.09 * math.sin(4 * q * 2 * PI / m)) * math.sin(q * 2 * PI / m), 0) for q in range(m)]
    for s, t, d in ((0.98, lin("#A9CCD0", 1.2), 0.029), (0.88, lin("#D9C68E", 1.2), 0.031), (0.76, lin("#8FA864", 1.2), 0.033)):
        k.poly([q + N * d for q in blob(s, -0.12, 0.02)], FABRIC, t, N)
    k.poly([q + N * 0.035 for q in blob(0.24, -0.38, 0.26, 10)], FABRIC, lin("#8A7A64", 1.2), N)
    k.poly([q + N * 0.031 for q in blob(0.22, 0.78, -0.52, 12)], FABRIC, lin("#D9C68E", 1.2), N)
    for a, b, s in ((0.1, 0.05, 0.10), (0.24, -0.16, 0.07), (-0.10, -0.24, 0.06)):
        k.poly([p(a + x * s, b + y * s, 0.036) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], FABRIC, lin("#7A3A2C", 1.2), N)
    k.pipe([p(a, b, 0.036) for a, b in ((0.1, 0.05), (0.24, -0.16), (0.40, -0.30), (0.68, -0.48))], 0.004, FABRIC, RED, 3)
    for a, b, t in ((0.1, 0.12, RED), (0.72, -0.5, YEL), (-0.38, 0.28, NAVY), (-0.55, -0.6, RED)):
        k.ball(p(a, b, 0.045), 0.013, PAINT, t, 6)
    k.text("ADA", 0.13 * h, p(0.72, 0.80, 0.03), e, Z, N, 0.002, FABRIC, BLK, 0.001)


def rack(k, x0, x1, y, z, levels, depth=0.36, top=2.0, bays=2, tint=ASH):
    """Steel shelving along x, back at y, looks to -y."""
    for q in range(bays + 1):
        for d in (0.02, depth - 0.02):
            k.box((lerp(x0, x1, q / bays), y - d, z + top / 2), (0.035, 0.035, top), STEEL, tint, bevel=0)
    for l in levels:
        k.box(((x0 + x1) / 2, y - depth / 2, z + l - 0.012), (x1 - x0, depth, 0.025), STEEL, tint, bevel=0)
    k.solid(((x0 + x1) / 2, y - depth / 2, z + top / 2), (x1 - x0, depth, top))


def guard():
    s = Ship("GuardShip", 1.25)
    h = s.mesh("SM_Boat_GuardShip")
    i = s.mesh("SM_Ship_Guard_Interior", cull=7000)
    b0 = s.mesh("SM_Ship_Guard_Boarding")

    # ------------------------------------------------ hull
    mid = [(0, -.70), (2.1, -.60), (2.80, -.10), (3.02, .60), (3.10, 1.30), (3.13, 1.86)]
    st = [(-11.2, [(0, -.10), (1.7, 0), (2.45, .35), (2.76, .85), (2.90, 1.40), (2.96, 1.95)]), (-9.2, [(0, -.45), (2.0, -.38), (2.72, .05), (2.98, .65), (3.07, 1.30), (3.10, 1.90)]), (-5, mid), (-1, mid), (3.0, mid),
          (5.4, [(0, -.66), (1.55, -.52), (2.28, .05), (2.68, .85), (2.92, 1.80), (3.03, 2.75)]), (7.6, [(0, -.5), (.85, -.3), (1.5, .35), (1.98, 1.15), (2.34, 2.1), (2.56, 3.02)]),
          (9.6, [(0, -.1), (.18, .1), (.55, .75), (.98, 1.55), (1.38, 2.4), (1.66, 3.18)]), (11.15, [(0, .9), (.02, 1.3), (.04, 1.9), (.06, 2.5), (.08, 3.0), (.10, 3.5)])]
    rows = h.hull(st, [(0.62, SHEET, BOOT), (0.68, SHEET, WHITE), (9, SHEET, NAVYG)], cols=5, inside=(0.05, DZ - 0.05, SHEET, HOUSE))
    transom(h, st[0][1], -11.2, -1, SHEET, NAVYG)
    ty, tz = table([(r[0].x, r[-1].y) for r in rows]), table([(r[0].x, r[-1].z) for r in rows])
    cache = {}

    def hy(x, z):
        q = round(z * 10)
        if q not in cache:
            cache[q] = table(half_at(rows, q / 10))
        return cache[q](x) if q / 10 < tz(x) else ty(x)
    half = half_at(rows, DZ, 0.03)
    hf = table(half)
    fore = [(x, max(0.05, y - 0.03)) for x, y in half_at(rows, FZ)]
    ff = table(fore)
    zt = table([(-11.2, 3.0), (-3.4, 3.0), (-2.6, 2.70), (4.0, 2.70), (5.4, 3.92), (8.0, 4.02), (11.2, 4.50)])
    X = [-11.15, -10.2, -9.2, -8.2, -7.2, -6.2, -5.2, -4.2, -3.4, -2.6, -1.6, G0, G1, 1.5, 2.4, 3.2, 4.0, 4.7, 5.4, 6.3, 7.2, 8.1, 9.0, 9.8, 10.5, 11.15]
    # bulwark, plate by plate
    for sg in (1, -1):
        for a, b in zip(X, X[1:]):
            if sg < 0 and a == G0:
                continue
            ya, yb = sg * max(0.03, ty(a) - 0.03), sg * max(0.03, ty(b) - 0.03)
            t = shade(NAVYG, h.r.uniform(0.88, 1.12))
            for m, o in ((1, 0.03), (-1, -0.03)):
                P = [(a, ya + sg * m * 0.03, tz(a) - 0.08), (b, yb + sg * m * 0.03, tz(b) - 0.08), (b, yb + sg * m * 0.03, zt(b)), (a, ya + sg * m * 0.03, zt(a))]
                h.poly(P, SHEET, t if m > 0 else shade(HOUSE, h.r.uniform(0.85, 1.05)), (0, m * sg, 0), [(p[0], p[2]) for p in P], off=h.some())
            h.pipe([(a, ya, zt(a)), (b, yb, zt(b))], 0.05, STEEL, HOUSE, 7, caps=True)
            fl = FZ if a > 4.9 else DZ
            h.box((a, ya - sg * 0.10, (fl + zt(a)) / 2), (0.045, 0.16, zt(a) - fl), STEEL, HOUSE, bevel=0)
            m = V(((a + b) / 2, (ya + yb) / 2, 0))
            h.solid((m.x, m.y, (DZ + max(zt(a), zt(b), fl + 1.1)) / 2 - 0.1), (math.hypot(b - a, yb - ya) + 0.05, 0.16, max(zt(a), zt(b), fl + 1.1) - DZ + 0.2), math.atan2(yb - ya, b - a))
        R_ = [(r[0].x, sg * (r[-1].y + 0.02), r[-1].z - 0.10) for r in rows if r[0].x < 11.1]
        sweep(h, R_, rect(0.12, 0.12), STEEL, shade(NAVYG, 0.8))                                  # rubbing strake
        for x in (-10.0, -8.8, -7.0, -5.6, -4.0, -2.4, -1.0, 1.0, 2.6, 4.0, 6.0, 7.4, 8.6):        # seams of the plating with bolts
            ZZ = [q for q in (0.72, 1.0, 1.3, 1.6, 1.9, 2.2, 2.5, 2.8) if q < tz(x) - 0.12]
            h.sheet_of([[(x + d, sg * (hy(x + d, z) + 0.012), z) for d in (-0.035, 0.035)] for z in ZZ], SHEET, shade(NAVYG, 0.72), n=(0, sg, 0), smooth=False)
            for z in ZZ[::1]:
                h.bolt((x, sg * (hy(x, z) + 0.012), z), (0, sg, 0), 0.014, ASH, 5)
        for q in range(17):                                                                       # rust running down from the strake
            x, w, L = h.r.uniform(-10.8, 8.4), h.r.uniform(0.03, 0.09), h.r.uniform(0.35, 0.95)
            z1 = tz(x) - 0.12
            h.sheet_of([[(x + d * w * g, sg * (hy(x, z) + 0.017), z) for d in (-1, 1)] for z, g in ((z1, 1.0), (z1 - L * 0.4, 0.7), (z1 - L, 0.12))], SHEET, shade(RUST, h.r.uniform(0.7, 1.05)), n=(0, sg, 0), smooth=False)
        for q in range(8):                                                                        # patches in another grey
            x0, w = -10.6 + q * 2.15 + h.r.uniform(-0.3, 0.3), h.r.uniform(0.5, 0.95)
            z0, z1 = h.r.choice([(0.8, 1.3), (1.0, 1.5), (0.9, 1.6)])
            P = [[V((x0 + w * u / 2, sg * (hy(x0 + w * u / 2, z) + 0.010), z)) for u in range(3)] for z in (z0, (z0 + z1) / 2, z1)]
            h.sheet_of(P, SHEET, h.r.choice([shade(NAVYG, 1.35), shade(HOUSE, 0.8), shade(RUST, 0.75)]), n=(0, sg, 0), smooth=False)
        for q, (t, w) in enumerate(((ORANGE, 0.62), (WHITE, 0.20), (lin("#3F78C8", 1.3), 0.20))):                 # slanted coast guard band
            x0 = 5.15 - (0, 0.72, 1.02)[q]
            P = [[V((x0 + 0.42 * (z - 0.7) + w * u / 2, sg * (hy(x0 + 0.42 * (z - 0.7) + w * u / 2, z) + 0.016), z)) for u in range(3)] for z in (0.70, 1.0, 1.3, 1.6, 1.9, 2.2)]
            h.sheet_of(P, SHEET, t, n=(0, sg, 0), smooth=False)
        # name on the bow, lies on the flare
        nx, z_ = 7.35, 1.98
        lo, hi = z_ - 0.18, z_ + 0.18
        g = (hy(8.35, hi) - hy(6.35, hi)) / 2.0
        up = V((0, sg * (hy(nx, hi) - hy(nx, lo)) / 0.36, 1)).normalized()
        e = V((1, sg * g, 0)).normalized() * -sg
        n = e.cross(up).normalized()
        bulge = max(hy(x, hi) - hy(nx, hi) - g * (x - nx) for x in [6.35 + 0.2 * q for q in range(11)])
        h.text("ADALET-1", 0.40, V((nx, sg * ((hy(nx, hi) + hy(nx, lo)) / 2 + bulge), z_)) + n * 0.03, e, up, n, 0.010, PAINT, WHITE, 0.006)
        # big side port with a wheel, as before
        y = sg * (hy(-7.9, 1.2) + 0.02)
        with at(h, -7.9, y, 0.86, 0):
            ship_door(h, (0, 0, 0), (0, sg), 0.92, 0.92, shade(NAVYG, 1.2))
        for x in (-10.4, -9.4, 1.9, 3.4):
            port(h, (x, sg * (hy(x, 1.4) + 0.005), 1.36), (0, sg, 0.05), 0.13)
        for x in (-6.0, -3.2, 2.2, 4.4):                                                          # scuppers
            h.box((x, sg * (ty(x) + 0.0), DZ + 0.13), (0.32, 0.09, 0.08), STEEL, BLK, bevel=0)
        for x in (-10.6, -4.6, -1.7):                                                              # tyres as fenders
            tyre(h, (x, sg * (hy(x, 1.3) + 0.14), 1.20), (0, sg, 0), 0.27, 0.09)
            h.pipe([(x - 0.06, sg * (hy(x, 1.3) + 0.14), 1.44), (x, sg * (ty(x) + 0.04), tz(x)), (x + 0.06, sg * (hy(x, 1.3) + 0.14), 1.44)], 0.014, FABRIC, STRAW, 4)
        # anchor in its pocket
        ax = 9.35
        c = V((ax, sg * (hy(ax, 2.4) + 0.06), 2.42))
        N = V((0.42, sg * 0.9, -0.25)).normalized()
        w = Z.cross(N).normalized()
        U = N.cross(w)
        R = Matrix((w, N, U)).transposed()
        h.box(c, (0.66, 0.05, 0.66), STEEL, shade(RUST, 0.8), rot=R, bevel=0.03)
        h.pipe([c + N * 0.07 + U * 0.24, c + N * 0.07 - U * 0.20], 0.035, STEEL, ASH, 7, caps=True)
        h.pipe([c + N * 0.07 + w * m * 0.22 + U * (-0.02 - 0.20 * (1 - m * m)) for m in (-1, -0.6, -0.3, 0, 0.3, 0.6, 1)], 0.032, STEEL, ASH, 6, caps=True)
        h.pipe([c + N * 0.07 + U * 0.24, c + N * 0.02 + U * 0.55], 0.022, STEEL, ASH, 5)
    y = hf(-11.12) - 0.03
    for m in (-1, 1):
        h.grid((-11.15 + 0.03 * m, -y, DZ - 0.1), (0, 2 * y, 0), (0, 0, zt(-11) - DZ + 0.1), SHEET, NAVYG if m < 0 else HOUSE, (m, 0, 0), 0.9)
    h.pipe([(-11.15, -y, zt(-11)), (-11.15, y, zt(-11))], 0.05, STEEL, HOUSE, 7)
    h.solid((-11.15, 0, DZ + 0.6), (0.16, 2 * y + 0.1, 1.4))
    h.box((11.18, 0, (3.4 + zt(11.1)) / 2 + 0.02), (0.13, 0.18, zt(11.1) - 3.4 + 0.12), STEEL, HOUSE, bevel=0.03)
    h.text("ADALET-1", 0.42, (-11.215, 0, 1.42), (0, -1, 0), Z, (-1, 0, 0), 0.012, PAINT, WHITE, 0.008)
    h.text("CEZAEVİ İDARESİ", 0.22, (-11.215, 0, 1.02), (0, -1, 0), Z, (-1, 0, 0), 0.012, PAINT, WHITE, 0.004)
    hazard(h, (-11.21, -2.4, 2.72), (-11.21, 2.4, 2.72), (0, 0, 0.16), (-1, 0, 0), 0.24)
    # ------------------------------------------------ decks
    h.deck(half, -11.15, 5.0, DZ, SHEET, DECKG, step=0.6)
    h.deck_solid(half, -11.1, 5.0, DZ)
    h.deck(fore, 5.0, 11.0, FZ, SHEET, DECKG, step=0.5)
    h.deck_solid(fore, 5.0, 10.8, FZ, 0.4)
    yb = hf(5.0)
    h.grid((5.0, -yb, DZ), (0, 2 * yb, 0), (0, 0, FZ - DZ), SHEET, HOUSE, (-1, 0, 0), 0.6)
    h.solid((5.06, 0, (DZ + FZ) / 2 - 0.02), (0.12, 2 * yb, FZ - DZ - 0.04))
    hazard(h, (4.99, -yb, FZ - 0.13), (4.99, yb, FZ - 0.13), (0, 0, 0.11), (-1, 0, 0), 0.2)
    ship_door(h, (4.98, 1.55, DZ + 0.10), (-1, 0), 0.72, 0.86, HOUSE)
    port(h, (4.98, 0.35, DZ + 0.62), (-1, 0, 0), 0.13)
    rk = dict(post=(0.045, STEEL, HOUSE), top=(0.05, STEEL, YEL), bars=2, every=1.1)
    wr = dict(post=(0.045, STEEL, HOUSE), top=(0.05, STEEL, WHITE), bars=2, every=1.15)
    SY = -1.40
    h.stairs((3.3, SY, DZ), 0, 1.15, FZ - DZ, 1.7, STEEL, DECKG, side=(STEEL, YEL), rail_kw=rk)
    h.rail([(5.04, SY + 0.62, FZ), (5.04, yb - 0.08, FZ)], 0.98, **wr)
    h.rail([(5.04, -yb + 0.08, FZ), (5.04, SY - 0.62, FZ)], 0.98, **wr)
    # opening in the bulwark
    for x in (G0, G1):
        y = -(hf(x) - 0.0)
        h.box((x, y, DZ + 0.55), (0.12, 0.14, 1.10), STEEL, YEL, bevel=0.012)
        for q in range(3):
            h.box((x, y, DZ + 0.22 + q * 0.32), (0.125, 0.145, 0.12), STEEL, BLK, bevel=0)
    hazard(h, (G0 + 0.06, -(hf(0) - 0.01), DZ + 0.006), (G1 - 0.06, -(hf(0) - 0.01), DZ + 0.006), (0, 0.13, 0), (0, 0, 1), 0.14)

    # ------------------------------------------------ ground house
    inn = (PAINT, PALE)
    kw = dict(inner=inn, frame=(STEEL, shade(HOUSE, 0.7)), step=0.7)
    zw = (DZ + 1.12, DZ + 1.92)
    h.wall_panel((HX1, HY1), (HX1, HY0), DZ, BZ - 0.18, 0.10, SHEET, HOUSE, doors=[(HY1 + 0.20, HY1 + 1.45, DZ + 2.18)], windows=[(HY1 - 1.62, HY1 - 0.42, *zw)], **kw)
    h.wall_panel((HX1, HY0), (HX0, HY0), DZ, BZ - 0.18, 0.10, SHEET, shade(HOUSE, 0.95), windows=[(2.05, 2.95, *zw), (4.15, 4.85, DZ + 1.65, DZ + 2.05)], **kw)
    h.wall_panel((HX0, HY0), (HX0, HY1), DZ, BZ - 0.18, 0.10, SHEET, shade(HOUSE, 0.9), **kw)
    h.wall_panel((HX0, HY1), (HX1, HY1), DZ, BZ - 0.18, 0.10, SHEET, HOUSE, windows=[(1.0, 1.6, DZ + 1.75, DZ + 2.1)], **kw)
    for a, b, n in (((HX1 + 0.055, 0.42), (HX1 + 0.055, 1.62), 8),):
        grille(h, a, b, zw[0], zw[1], 0.15, 0.010, ASH, 2)
    for x in (-3.5, -4.35, -6.6, -8.0):
        port(h, (x, HY1 + 0.05, DZ + 1.55), (0, 1, 0), 0.15, "#FFC070" if x > -5 else None)
    grille(h, (-7.85, HY0 - 0.06), (-7.15, HY0 - 0.06), DZ + 1.63, DZ + 2.07, 0.11, 0.010, BLK, 2)
    h.box((HX1 + 0.07, -0.82, DZ + 2.36), (0.05, 1.95, 0.28), SHEET, NAVYG, bevel=0.015)
    h.text("MALZEME AMBARI", 0.17, (HX1 + 0.10, -0.82, DZ + 2.36), (0, 1, 0), Z, (1, 0, 0), 0.010, PAINT, WHITE, 0.004)
    ship_door(h, (HX0 - 0.05, 0.6, DZ + 0.05), (-1, 0), 0.9, 1.85, HOUSE)
    h.box(((HX0 + HX1) / 2, (HY0 + HY1) / 2, DZ + 0.004), (HX1 - HX0 - 0.1, HY1 - HY0 - 0.1, 0.010), DECK, lin("#7A7468", 1.2), bevel=0, skip="z")
    h.grid((HX0 + 0.05, HY0 + 0.05, HC), (HX1 - HX0 - 0.1, 0, 0), (0, HY1 - HY0 - 0.1, 0), PAINT, lin("#A8AE9C", 1.3), (0, 0, -1), 0.7)
    for x in (-7.5, -6.2, -4.9, -3.7):                                  # deck beams
        h.box((x, (HY0 + HY1) / 2, HC - 0.05), (0.08, HY1 - HY0 - 0.12, 0.10), STEEL, lin("#8A9484", 1.3), bevel=0)
    for y, t in ((2.55, ASH), (2.42, RUST), (-1.62, ASH)):
        h.pipe([(HX0 + 0.1, y, HC - 0.14), (HX1 - 0.1, y, HC - 0.14)], 0.032, STEEL, t, 6)
    # ------------------------------------------------ bridge deck, its stairs and rails
    U0, U1, UY = -9.2, -2.9, 3.05
    h.grid((U0, -UY, BZ), (U1 - U0, 0, 0), (0, 2 * UY, 0), SHEET, DECKG, (0, 0, 1), 0.6)
    h.grid((U0, -UY, BZ - 0.18), (U1 - U0, 0, 0), (0, 2 * UY, 0), SHEET, shade(HOUSE, 1.1), (0, 0, -1), 0.7)
    for p, q, n in (((U0, -UY), (U1, -UY), (0, -1, 0)), ((U0, UY), (U1, UY), (0, 1, 0)), ((U0, -UY), (U0, UY), (-1, 0, 0)), ((U1, -UY), (U1, UY), (1, 0, 0))):
        h.grid((*p, BZ - 0.18), (q[0] - p[0], q[1] - p[1], 0), (0, 0, 0.18), SHEET, NAVYG, n, 1.5)
        a = V((*p, BZ - 0.09)) + V(n) * 0.012
        h.box((a + V((*q, BZ - 0.09)) + V(n) * 0.012) / 2, (abs(q[0] - p[0]) + 0.05, abs(q[1] - p[1]) + 0.05, 0.05), PAINT, WHITE, bevel=0)
    h.floor_solid(U0, U1, -UY, UY, BZ, 0.18)
    for x in (-9.0, -7.0, -5.0, -3.05):
        h.pipe([(x, -2.93, DZ), (x, -2.93, BZ - 0.18)], 0.045, STEEL, HOUSE, 7)
        h.pipe([(x, -2.93, BZ - 0.62), (x, -2.45, BZ - 0.20)], 0.022, STEEL, HOUSE, 5)
        h.solid((x, -2.95, DZ + 1.2), (0.12, 0.12, 2.4))
    h.pipe([(-9.0, 2.85, DZ), (-9.0, 2.85, BZ - 0.18)], 0.045, STEEL, HOUSE, 7)
    TY = 2.40
    h.stairs((0.6, TY, DZ), 180, 1.10, BZ - DZ, 3.5, STEEL, DECKG, side=(STEEL, YEL), rails=(1, -1), rail_kw=rk)
    h.rail([(U1 - 0.06, TY - 0.59, BZ), (U1 - 0.06, -UY + 0.07, BZ), (U0 + 0.07, -UY + 0.07, BZ), (U0 + 0.07, UY - 0.07, BZ), (U1 - 0.06, UY - 0.07, BZ)], 1.0, **wr)
    for x, y, n in ((U1 + 0.0, 1.35, (1, 0, 0)), (U1 + 0.0, -1.30, (1, 0, 0)), (-4.6, -UY + 0.0, (0, -1, 0)), (-7.4, -UY + 0.0, (0, -1, 0)), (-6.0, UY, (0, 1, 0)), (-8.2, UY, (0, 1, 0)), (U0, 1.5, (-1, 0, 0)), (U0, -1.5, (-1, 0, 0))):
        life_ring(h, (x, y, BZ + 0.52), n, 0.30, ORANGE)
    h.box((U1 + 0.02, -2.15, BZ + 0.50), (0.03, 0.62, 0.62), PAINT, UNI, bevel=0)                # crest
    h.lathe([(0, 0.02), (0.24, 0.02), (0.25, 0.0)], (U1 + 0.03, -2.15, BZ + 0.50), BRASS, GOLD, 18, rot=(0, PI / 2, 0))
    h.lathe([(0, 0.024), (0.19, 0.024)], (U1 + 0.03, -2.15, BZ + 0.50), PAINT, WHITE, 18, rot=(0, PI / 2, 0))
    h.pipe([(U1 + 0.06, -2.27, BZ + 0.56), (U1 + 0.06, -2.03, BZ + 0.56)], 0.012, BRASS, GOLD, 5)      # scales of justice
    h.pipe([(U1 + 0.06, -2.15, BZ + 0.38), (U1 + 0.06, -2.15, BZ + 0.62)], 0.012, BRASS, GOLD, 5)
    for y in (-2.27, -2.03):
        h.poly([(U1 + 0.06, y - 0.05, BZ + 0.47), (U1 + 0.06, y + 0.05, BZ + 0.47), (U1 + 0.06, y, BZ + 0.55)], BRASS, GOLD, (1, 0, 0))
    h.box((U1 + 0.02, 0.05, BZ + 0.52), (0.03, 1.75, 0.46), SHEET, NAVYG, bevel=0.01)
    h.text("ADALET-1", 0.34, (U1 + 0.037, 0.05, BZ + 0.52), (0, 1, 0), Z, (1, 0, 0), 0.010, PAINT, WHITE, 0.006)
    # ------------------------------------------------ bridge
    zw = (BZ + 1.02, BZ + 1.98)
    kw = dict(inner=(PAINT, lin("#8FA0A0", 1.35)), frame=(STEEL, BLK), step=0.7)
    LB = BX1 - BX0
    h.wall_panel((BX0, BY), (BX1, BY), BZ, BT, 0.10, SHEET, HOUSE, doors=[(1.80, 3.02, BZ + 2.12)], windows=[(0.35, 1.45, *zw)], **kw)
    h.wall_panel((BX1, -BY), (BX0, -BY), BZ, BT, 0.10, SHEET, HOUSE, windows=[(0.25, 1.25, *zw), (1.5, 2.5, *zw)], **kw)
    h.wall_panel((BX1, BY), (BX1, -BY), BZ, BT, 0.10, SHEET, HOUSE, windows=[(0.16, 1.08, *zw), (1.24, 2.20, *zw), (2.36, 3.28, *zw)], **kw)
    h.wall_panel((BX0, -BY), (BX0, BY), BZ, BT, 0.10, SHEET, shade(HOUSE, 0.95), windows=[(1.3, 2.1, *zw)], **kw)
    c = ((BX0 + BX1) / 2 + 0.12, 0, BT + 0.07)
    h.box(c, (LB + 0.75, 2 * BY + 0.55, 0.14), SHEET, NAVYG, bevel=0.03)
    h.box((BX1 + 0.42, 0, BT - 0.06), (0.10, 2 * BY + 0.5, 0.22), SHEET, NAVYG, bevel=0.02)            # visor
    h.grid((BX0 + 0.05, -BY + 0.05, BT - 0.01), (LB - 0.1, 0, 0), (0, 2 * BY - 0.1, 0), PAINT, lin("#A8AE9C", 1.3), (0, 0, -1), 0.7)
    h.box(((BX0 + BX1) / 2, 0, BZ + 0.004), (LB - 0.1, 2 * BY - 0.1, 0.010), DECK, lin("#6E6456", 1.25), bevel=0, skip="z")
    h.box((BX1 + 0.056, 0, BZ + 0.62), (0.012, 2 * BY, 0.16), SHEET, ORANGE, bevel=0)
    for sg in (1, -1):                                                  # orange band and lamps of the watch
        h.box(((BX0 + BX1) / 2 if sg < 0 else BX0 + 0.86, sg * (BY + 0.056), BZ + 0.62), (LB if sg < 0 else 1.7, 0.012, 0.16), SHEET, ORANGE, bevel=0)
        h.lathe([(0.0, 0), (0.07, 0.0), (0.07, 0.12), (0, 0.14)], (BX1 + 0.18, sg * (BY + 0.16), BT + 0.14), GLOW, shade(lin("#30FF60" if sg < 0 else "#FF3020"), 0.8), 8)
    RT = BT + 0.14
    searchlight(h, (BX1 + 0.05, 1.15, RT), (1, 0.25, -0.12), 1.15)
    searchlight(h, (BX1 + 0.05, -1.15, RT), (0.8, -0.7, -0.22), 1.15)
    for y in (-0.35, 0.35):
        h.pipe([(BX1 + 0.05, y, RT), (BX1 + 0.05, y, RT + 0.22)], 0.02, STEEL, ASH, 5)
        horn(h, (BX1 + 0.05, y, RT + 0.28), (1, y * 0.5, 0), 1.1, WHITE)
    for q, t in enumerate(("#2A60FF", "#FF3020", "#2A60FF")):          # beacons
        h.lathe([(0.10, 0), (0.10, 0.04), (0.085, 0.05)], (-5.1, (q - 1) * 0.55, RT), STEEL, BLK, 10)
        h.lathe([(0.085, 0.05), (0.085, 0.15), (0.05, 0.20), (0, 0.21)], (-5.1, (q - 1) * 0.55, RT), GLOW, shade(lin(t), 0.7), 10)
    h.box((U1 + 0.12, -UY - 0.12, BZ + 1.06), (0.46, 0.46, 0.05), STEEL, HOUSE, bevel=0.01)      # floodlight of the boarding stair, on the corner of the rail
    h.pipe([(U1 + 0.12, -UY - 0.12, BZ + 1.05), (U1 - 0.03, -UY + 0.03, BZ + 0.55)], 0.03, STEEL, HOUSE, 6)
    searchlight(h, (U1 + 0.12, -UY - 0.12, BZ + 1.08), (1, -0.22, -0.62), 0.95)
    # mast: tripod, platform, radar bars, whips, crow's lamp
    M = V((-6.25, 0, RT))
    h.pipe([M, M + Z * 3.05], 0.085, STEEL, HOUSE, 9, r2=0.06)
    for sg in (1, -1):
        h.pipe([M + V((-0.85, sg * 0.75, 0)), M + Z * 2.0], 0.045, STEEL, HOUSE, 6)
        for q in range(4):
            a = V((-0.85, sg * 0.75, 0)) * (1 - (q + 0.6) / 4.6) + Z * 2.0 * (q + 0.6) / 4.6
            h.pipe([M + a, M + Z * a.z], 0.016, STEEL, HOUSE, 4)
    h.lathe([(0, 0), (0.42, 0.0), (0.44, 0.04), (0, 0.045)], M + Z * 2.05, STEEL, NAVYG, 12)
    h.pipe([M + Z * 2.35 + V((0.38 * math.cos(q * PI / 6), 0.38 * math.sin(q * PI / 6), 0)) for q in range(12)], 0.014, STEEL, HOUSE, 4, closed=True)
    h.lathe([(0.10, 0), (0.12, 0.10), (0.08, 0.20), (0, 0.21)], M + V((0.40, 0, 1.45)), PAINT, WHITE, 10)
    h.box(M + V((0.40, 0, 1.72)), (0.14, 1.55, 0.13), PAINT, WHITE, rot=(0, 0, 0.35), bevel=0.03)
    h.box(M + V((0.30, 0, 1.42)), (0.5, 0.12, 0.05), STEEL, HOUSE, bevel=0)
    h.box(M + Z * 2.72, (0.10, 1.05, 0.10), PAINT, WHITE, rot=(0, 0, -0.6), bevel=0.025)
    h.pipe([M + V((0, -1.0, 2.55)), M + V((0, 1.0, 2.55))], 0.028, STEEL, HOUSE, 5, caps=True)
    for y, L in ((-0.98, 1.1), (0.98, 0.9), (-0.55, 0.6)):
        h.pipe([M + V((0, y, 2.55)), M + V((0.02, y, 2.55 + L))], 0.014, STEEL, BLK, 4, r2=0.006)
    h.pipe([M + Z * 3.05, M + Z * 4.30], 0.025, STEEL, BLK, 5, r2=0.008)
    h.lathe([(0.05, 0), (0.05, 0.10), (0, 0.13)], M + Z * 3.02, GLOW, shade(lin("#FF3020"), 0.8), 7)
    for y, z in ((0.98, 2.5), (-0.98, 2.5)):
        h.pipe([M + V((0, y, z)), V((U0 + 0.1, y * 2.6, BZ + 1.0))], 0.006, STEEL, BLK, 3)
    for n_ in (1, -1):                                                  # pennant with stripes, from the yard
        for q, t in enumerate((ORANGE, UNI, ORANGE)):
            P = lambda a, b: M + V((-0.10 - 0.95 * a, 0.62 + 0.05 * math.sin(5 * a) + 0.003 * n_, 2.50 - 0.18 * (q + b) - 0.10 * a))
            h.sheet_of([[P(a / 5, b) for a in range(6)] for b in (0, 1)], FABRIC, t, n=(0, n_, 0))
    horn(h, M + V((0.12, 0.16, 1.05)), (0.7, 0.7, -0.1), 1.2, ASH)
    horn(h, M + V((0.12, -0.16, 1.05)), (0.7, -0.7, -0.1), 1.2, ASH)
    # funnel, vents, raft drums, bench
    with at(h, -8.35, 0.15, BZ, 0):
        P = lambda z, a, b, o: [(o - a, -b, z), (o + a, -b, z), (o + a, b, z), (o - a, b, z)]
        lv = [P(0, .42, .62, 0), P(1.35, .36, .56, -.12), P(1.62, .35, .55, -.145), P(1.90, .34, .54, -.17), P(2.45, .32, .52, -.22)]
        for q, t in enumerate((HOUSE, ORANGE, WHITE, NAVYG)):
            for w in range(4):
                a, b = lv[q][w], lv[q][(w + 1) % 4]
                c_, d_ = lv[q + 1][(w + 1) % 4], lv[q + 1][w]
                h.poly([a, b, c_, d_], SHEET, t, ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0))[w])
        h.poly(lv[4], SHEET, BLK, (0, 0, 1))
        for y in (-0.25, 0.0, 0.25):
            h.lathe([(0.085, 0), (0.085, 0.32), (0.065, 0.32), (0.065, 0.1), (0, 0.1)], (-0.22, y, 2.43), SHEET, RUST, 9)
        for q in range(5):
            h.box((0.45 - q * 0.012, 0, 0.35 + q * 0.13), (0.04, 0.8, 0.03), STEEL, BLK, rot=(0, 0.5, 0), bevel=0)
        h.solid((-0.05, 0, 1.2), (0.90, 1.24, 2.4))
    for sg in (1, -1):                                                  # inflatable rafts in white drums
        x, y = -8.35, sg * 2.45
        if sg > 0:
            x = -8.2
        h.lathe([(0, -0.55), (0.24, -0.52), (0.28, -0.46), (0.28, -0.02), (0.295, -0.01), (0.295, 0.01), (0.28, 0.02), (0.28, 0.46), (0.24, 0.52), (0, 0.55)], (x, y, BZ + 0.42), PAINT, WHITE, 14, rot=(0, PI / 2, 0))
        for d in (-0.32, 0.32):
            h.box((x + d, y, BZ + 0.10), (0.07, 0.56, 0.20), STEEL, HOUSE, bevel=0.01)
            h.pipe([(x + d, y + 0.298 * math.cos(a), BZ + 0.42 + 0.298 * math.sin(a)) for a in [q * PI / 6 for q in range(12)]], 0.012, FABRIC, ORANGE, 4, closed=True)
        h.solid((x, y, BZ + 0.36), (1.1, 0.58, 0.72))
    for x, y in ((-7.85, -1.2),):
        h.lathe([(0.17, 0), (0.17, 0.75), (0.17, 0.9)], (x, y, BZ), PAINT, HOUSE, 10)
        h.pipe([(x, y, BZ + 0.85), (x + 0.02, y, BZ + 1.05), (x + 0.16, y, BZ + 1.18), (x + 0.34, y, BZ + 1.18)], 0.17, PAINT, HOUSE, 10, r2=0.22)
        h.lathe([(0, 0), (0.2, 0.0)], (x + 0.335, y, BZ + 1.18), FABRIC, RED, 10, rot=(0, PI / 2, 0))
        h.solid((x + 0.1, y, BZ + 0.7), (0.5, 0.42, 1.4))

    # ------------------------------------------------ foredeck: covered water cannon, windlass, bitts, hatch, bell, flagstaff
    with at(h, 7.15, 0.75, FZ, 0):
        h.lathe([(0.42, 0), (0.42, 0.06), (0.30, 0.10), (0.28, 0.42), (0.36, 0.48)], (0, 0, 0), SHEET, HOUSE, 14)
        ring = lambda rx, ry, z, o=0.0, m=16: [V((o + rx * math.cos(2 * PI * q / m) * (1 + 0.03 * (q % 2)), ry * math.sin(2 * PI * q / m) * (1 + 0.03 * (q % 2)), z)) for q in range(m + 1)]
        h.sheet_of([ring(.50, .46, .40), ring(.46, .42, .62), ring(.50, .36, .85, .04), ring(.42, .30, 1.05, .06), ring(.16, .14, 1.17, .02), ring(.01, .01, 1.19)], FABRIC, TARP, outward=(0, 0, 0.7))
        h.pipe([(0.35, 0, 0.86), (0.75, 0, 0.96), (1.25, 0, 1.08)], 0.17, FABRIC, shade(TARP, 0.92), 10, r2=0.10, caps=True)
        for x, r in ((0.62, 0.165), (0.95, 0.14)):
            h.pipe([(x + 0.03 * math.sin(a), r * math.cos(a), 0.93 + (x - 0.62) * 0.33 + r * math.sin(a)) for a in [q * PI / 6 for q in range(12)]], 0.014, FABRIC, STRAW, 4, closed=True)
        h.pipe([(0.49 * math.cos(a), 0.45 * math.sin(a), 0.50) for a in [q * PI / 8 for q in range(16)]], 0.016, FABRIC, STRAW, 4, closed=True)
        h.text("SU TOPU", 0.09, (0.04, -0.415, 0.70), (1, 0, 0), Z, (0, -1, 0), 0.02, FABRIC, WHITE, 0.004)
        h.solid((0, 0, 0.6), (0.95, 0.9, 1.2))
        h.solid((0.85, 0, 0.98), (0.8, 0.3, 0.32))
    with at(h, 9.55, 0, FZ, 0):                                          # windlass
        h.box((0, 0, 0.09), (0.62, 0.95, 0.18), STEEL, BLK, bevel=0.02)
        h.lathe([(0.20, -0.42), (0.20, -0.37), (0.11, -0.34), (0.11, -0.12), (0.17, -0.10), (0.17, 0.10), (0.11, 0.12), (0.11, 0.34), (0.20, 0.37), (0.20, 0.42), (0, 0.42)], (0, 0, 0.40), STEEL, OLIVE, 12, rot=(PI / 2, 0, 0))
        for s_ in (-1, 1):
            h.box((0, s_ * 0.22, 0.28), (0.28, 0.07, 0.40), STEEL, OLIVE, bevel=0.02)
            h.pipe([(0.12, s_ * 0.28, 0.46), (0.6, s_ * 0.45, 0.10), (0.85, s_ * 0.52, 0.03)], 0.026, STEEL, RUST, 5)
        h.solid((0, 0, 0.32), (0.65, 0.98, 0.64))
    for x, sg in ((8.35, 1), (8.35, -1), (5.75, 1), (5.75, -1)):         # bitts
        y = sg * (ff(x) - 0.42)
        for d in (-0.16, 0.16):
            h.lathe([(0.075, 0), (0.07, 0.30), (0.095, 0.32), (0.095, 0.36), (0, 0.37)], (x + d, y, FZ), STEEL, ASH, 9)
        h.box((x, y, FZ + 0.02), (0.60, 0.24, 0.04), STEEL, BLK, bevel=0)
        h.solid((x, y, FZ + 0.18), (0.55, 0.2, 0.36))
    with at(h, 6.05, -0.0, FZ, 0):                                       # hatch, 12 cm high: walked over
        h.box((-0.1, 1.35, 0.16), (0.8, 0.8, 0.32), SHEET, HOUSE, bevel=0.03)
        hatch_wheel(h, (-0.1, 1.35, 0.32), (0, 0, 1), 0.15)
        h.solid((-0.1, 1.35, 0.17), (0.8, 0.8, 0.34))
    h.pipe([(10.75, 0, FZ), (10.75, 0, FZ + 2.35)], 0.03, STEEL, WHITE, 6, r2=0.02)
    for n_ in (1, -1):
        P = lambda a, b: V((10.72 - 0.80 * a, 0.06 * math.sin(5 * a) + 0.003 * n_, FZ + 2.30 - 0.50 * b - 0.06 * a))
        h.sheet_of([[P(a / 6, b / 2) for a in range(7)] for b in range(3)], FABRIC, UNI, n=(0, n_, 0))
        h.lathe([(0, 0), (0.13, 0.0)], P(0.5, 0.5) + V((0, 0.012 * n_, 0)), FABRIC, GOLD, 12, rot=(-n_ * PI / 2, 0, 0))

    # ------------------------------------------------ waist: hold, winch crane, crates
    hx0, hx1, hy0, hy1 = 2.0, 3.8, -0.10, 1.60
    for p, q in (((hx0, hy0), (hx1, hy0)), ((hx1, hy0), (hx1, hy1)), ((hx1, hy1), (hx0, hy1)), ((hx0, hy1), (hx0, hy0))):
        m = V(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, DZ + 0.22))
        h.box(m, (abs(q[0] - p[0]) + 0.08, abs(q[1] - p[1]) + 0.08, 0.44), SHEET, HOUSE, bevel=0.012)
    h.solid(((hx0 + hx1) / 2, (hy0 + hy1) / 2, DZ + 0.25), (hx1 - hx0 + 0.1, hy1 - hy0 + 0.1, 0.5))
    for q in range(3):                                                  # lids with yellow edge
        x = hx0 + (q + 0.5) * (hx1 - hx0) / 3
        h.box((x, (hy0 + hy1) / 2, DZ + 0.475), ((hx1 - hx0) / 3 - 0.02, hy1 - hy0 + 0.16, 0.07), SHEET, shade(DECKG, h.r.uniform(1.0, 1.25)), bevel=0.012)
        for y in (0.35, 1.15):
            h.pipe([(x - 0.08, y, DZ + 0.51), (x - 0.08, y, DZ + 0.55), (x + 0.08, y, DZ + 0.55), (x + 0.08, y, DZ + 0.51)], 0.010, STEEL, YEL, 4)
    hazard(h, (hx0 - 0.045, hy1, DZ + 0.30), (hx0 - 0.045, hy0, DZ + 0.30), (0, 0, 0.13), (-1, 0, 0), 0.17)
    hazard(h, (hx0, hy0 - 0.045, DZ + 0.30), (hx1, hy0 - 0.045, DZ + 0.30), (0, 0, 0.13), (0, -1, 0), 0.18)
    with at(h, 4.35, 2.35, DZ, 0):                                       # deck crane beside the steps' other side
        h.lathe([(0.36, 0), (0.36, 0.08), (0.24, 0.12), (0.22, 1.35), (0.28, 1.38), (0.28, 1.55)], (0, 0, 0), STEEL, YEL, 12)
        h.box((0, -0.05, 1.80), (0.55, 0.52, 0.55), SHEET, YEL, bevel=0.05)
        h.box((-0.02, -0.33, 1.84), (0.32, 0.04, 0.26), STEEL, BLK, bevel=0.01)
        a, b = V((-0.15, -0.05, 2.0)), V((-2.75, -0.85, 3.55))
        d = (b - a).normalized()
        h.pipe([a, a.lerp(b, 0.55)], 0.12, STEEL, YEL, 8, caps=True)
        h.pipe([a.lerp(b, 0.5), b], 0.085, STEEL, YEL, 8, caps=True)
        h.pipe([V((-0.2, -0.08, 1.62)), a.lerp(b, 0.38) - Z * 0.10], 0.05, BRASS, CHROME, 7)
        h.pipe([V((-0.2, -0.08, 1.62)), a.lerp(b, 0.22) - Z * 0.16], 0.075, STEEL, BLK, 7)
        h.pipe([b, b - Z * 0.75], 0.010, STEEL, BLK, 4)
        h.lathe([(0.0, -0.10), (0.07, -0.08), (0.07, 0.08), (0, 0.10)], b - Z * 0.80, STEEL, ORANGE, 8)
        h.pipe([b - Z * 0.88, b - Z * 1.0 + V((0.05, 0, 0)), b - Z * 1.06, b - Z * 1.0 - V((0.06, 0, 0))], 0.016, STEEL, ASH, 5)
        h.solid((0, 0, 1.0), (0.6, 0.6, 2.1))
    # ------------------------------------------------ aft deck: davit with a grey dinghy, reels, drums
    with at(h, -10.05, 0.95, DZ + 0.42, 90):
        L, W = 2.9, 0.62
        tube = [(-L / 2, -W, 0.18), (L * 0.18, -W, 0.18), (L * 0.36, -W * 0.72, 0.24), (L * 0.48, 0, 0.33), (L * 0.36, W * 0.72, 0.24), (L * 0.18, W, 0.18), (-L / 2, W, 0.18)]
        h.pipe(tube, 0.19, FABRIC, lin("#6A7076", 1.35), 9, caps=True)
        for x in (-0.9, -0.2, 0.45):
            for s_ in (-1, 1):
                h.pipe([(x + 0.0, s_ * W + 0.195 * math.cos(a), 0.18 + 0.195 * math.sin(a)) for a in [q * PI / 5 for q in range(10)]], 0.012, FABRIC, ORANGE, 4, closed=True)
        h.sheet_of([[(-L / 2 + 0.05, y, -0.02 - 0.12 * (1 - abs(y) / 0.6)) for y in (-0.6, -0.3, 0, 0.3, 0.6)], [(L * 0.2, y, -0.02 - 0.12 * (1 - abs(y) / 0.6)) for y in (-0.6, -0.3, 0, 0.3, 0.6)], [(L * 0.46, y * 0.2, 0.2) for y in (-0.6, -0.3, 0, 0.3, 0.6)]], SHEET, ASH, n=(0, 0, 1), two=True)
        h.box((-L / 2 - 0.02, 0, 0.12), (0.06, 1.0, 0.42), VARNISH, OAK, bevel=0.01)
        h.box((-0.35, 0, 0.26), (0.24, 1.0, 0.05), VARNISH, OAK, bevel=0.01)
        h.box((-L / 2 - 0.12, 0, 0.42), (0.22, 0.30, 0.42), PAINT, BLK, bevel=0.05)
        h.pipe([(-L / 2 - 0.14, 0, 0.25), (-L / 2 - 0.14, 0, -0.25)], 0.05, PAINT, BLK, 6)
        for x in (-0.8, 0.6):
            h.box((x, 0, -0.28), (0.10, 1.2, 0.28), DECK, WOOD, bevel=0.01)
        h.solid((0, 0, 0.0), (3.1, 1.6, 0.85))
    h.pipe([(-10.75, 2.55, DZ), (-10.75, 2.55, DZ + 1.9), (-10.65, 2.2, DZ + 2.3), (-10.4, 1.5, DZ + 2.45)], 0.055, STEEL, YEL, 7, r2=0.04)
    h.pipe([(-10.4, 1.5, DZ + 2.43), (-10.2, 1.4, DZ + 0.9)], 0.010, STEEL, BLK, 4)
    h.solid((-10.75, 2.55, DZ + 1.0), (0.16, 0.16, 2.0))
    with at(h, -10.4, -1.55, DZ, 0):                                     # reel with hose
        for s_ in (-0.32, 0.32):
            h.lathe([(0.05, -0.02), (0.40, -0.02), (0.42, 0.0), (0.40, 0.02), (0.05, 0.02)], (0, s_, 0.46), STEEL, RED, 16, rot=(PI / 2, 0, 0))
            h.box((0, s_ * 1.12, 0.24), (0.42, 0.05, 0.48), STEEL, RED, bevel=0.01)
        for q in range(8):
            h.pipe([(0.27 * math.cos(a), -0.26 + q * 0.074, 0.46 + 0.27 * math.sin(a)) for a in [w * PI / 6 for w in range(12)]], 0.036, FABRIC, STRAW, 5, closed=True)
        h.solid((0, 0, 0.44), (0.85, 0.8, 0.88))

    # ================================================ boarding: ramp out of the water, pontoon, accommodation stair
    PX0, PX1, PY0, PY1, PZ = 2.4, 5.4, -6.0, -3.35, 0.56
    RX0, RX1, RY0, RZ0 = 3.2, 4.6, -9.1, -0.90
    a0, a1 = V((0, RY0, RZ0)), V((0, PY0 + 0.1, PZ))
    d = (a1 - a0)
    sl, LN = math.atan2(d.z, d.y), d.length
    nrm = V((0, -math.sin(sl), math.cos(sl)))
    R = Matrix.Rotation(sl, 3, "X")
    xm = (RX0 + RX1) / 2
    k = b0
    m = (a0 + a1) / 2
    k.box(V((xm, 0, 0)) + m - nrm * 0.03, (RX1 - RX0, LN, 0.06), SHEET, DECKG, rot=R, bevel=0.01)
    for x in (RX0 + 0.05, xm, RX1 - 0.05):
        k.box(V((x, 0, 0)) + m - nrm * 0.13, (0.09, LN - 0.05, 0.14), STEEL, YEL if x != xm else ASH, rot=R, bevel=0.012)
    for q in range(12):                                                 # flat grip bars, 1.5 cm
        k.box(V((xm, 0, 0)) + a0.lerp(a1, (q + 0.6) / 12.4) + nrm * 0.006, (RX1 - RX0 - 0.16, 0.05, 0.018), STEEL, YEL if q % 2 else ASH, rot=R, bevel=0)
    k.solid(V((xm, 0, 0)) + m - nrm * 0.11, (LN, RX1 - RX0, 0.22), PI / 2, sl)
    for x in (RX0 - 0.16, RX1 + 0.16):                                  # floats beside it, under the walking surface
        c = V((x, 0, 0)) + a0.lerp(a1, 0.80) - nrm * 0.20
        k.lathe([(0, -0.55), (0.10, -0.50), (0.14, -0.40), (0.14, 0.40), (0.10, 0.50), (0, 0.55)], c, PAINT, ORANGE, 10, rot=R @ Euler((PI / 2, 0, 0)).to_matrix())
    # pontoon
    k.box(((PX0 + PX1) / 2, (PY0 + PY1) / 2, PZ - 0.07), (PX1 - PX0, PY1 - PY0, 0.14), SHEET, HOUSE, bevel=0.02)
    n = 12
    for q in range(n):
        w = (PX1 - PX0 - 0.16) / n
        k.box((PX0 + 0.08 + (q + 0.5) * w, (PY0 + PY1) / 2, PZ - 0.004), (w - 0.014, PY1 - PY0 - 0.34, 0.03), DECK, shade(lin("#7E7362", 1.25), k.r.uniform(0.8, 1.12)), bevel=0)
    k.floor_solid(PX0, PX1, PY0, PY1, PZ + 0.008, 0.40)
    for y in (PY0 + 0.35, PY1 - 0.40):
        for q in range(3):
            drum(k, (PX0 + 0.10 + q * 0.95, y, 0.18), 0.88, 0.30, (UNI, RUST, ASH, ORANGE)[(q + (y > -5)) % 4], seg=10)
    for y, n_ in ((PY0 - 0.002, -1), (PY1 + 0.002, 1)):
        hazard(k, (PX0, y, PZ - 0.13), (PX1, y, PZ - 0.13), (0, 0, 0.12), (0, n_, 0), 0.2)
    for x, n_ in ((PX0 - 0.002, -1), (PX1 + 0.002, 1)):
        hazard(k, (x, PY0, PZ - 0.13), (x, PY1, PZ - 0.13), (0, 0, 0.12), (n_, 0, 0), 0.2)
    k.rail([(PX1 - 0.07, PY0 + 0.10, PZ), (PX1 - 0.07, PY1 - 0.08, PZ)], 1.0, **rk)
    k.rail([(PX0 + 0.07, PY0 + 0.10, PZ), (PX0 + 0.07, -4.62, PZ)], 1.0, **rk)
    life_ring(k, (PX1 - 0.02, -4.7, PZ + 0.55), (1, 0, 0), 0.28, ORANGE)
    for x in (PX0 + 0.07, PX1 - 0.07):                                   # lamp posts of the pontoon
        k.pipe([(x, PY0 + 0.10, PZ), (x, PY0 + 0.10, PZ + 1.30)], 0.035, STEEL, HOUSE, 6)
        k.lathe([(0.06, 0), (0.065, 0.12), (0.03, 0.16), (0, 0.16)], (x, PY0 + 0.10, PZ + 1.28), GLOW, shade(lin("#FFB040"), 0.9), 8)
        k.lathe([(0.08, 0.15), (0.06, 0.19), (0, 0.21)], (x, PY0 + 0.10, PZ + 1.28), STEEL, BLK, 8)
    for x in (PX0 + 0.3, PX1 - 0.3):
        k.rope([(x, PY1 - 0.1, PZ + 0.02), (x + 0.3, -3.12, 1.9)], 0.018, STRAW, 0.18)
    for x in (PX0 + 0.35, PX1 - 0.35):                                  # tyres between pontoon and hull
        tyre(k, (x, PY1 + 0.05, 0.50), (0, 1, 0), 0.20, 0.07)
    # stair and landing
    AY, AW = -3.85, 1.15
    k.stairs((2.6, AY, PZ), 180, AW, DZ - PZ, 2.0, STEEL, DECKG, side=(STEEL, YEL), rails=(1, -1), rail_kw=rk)
    LX0, LX1, LY0, LY1 = -0.72, 0.62, AY - AW / 2 - 0.05, -(hf(0) - 0.05)
    k.box(((LX0 + LX1) / 2, (LY0 + LY1) / 2, DZ - 0.05), (LX1 - LX0, LY1 - LY0, 0.09), SHEET, DECKG, bevel=0.012)
    k.floor_solid(LX0, LX1, LY0, LY1 + 0.10, DZ, 0.16)
    hazard(k, (LX0, LY0 - 0.004, DZ - 0.10), (LX1, LY0 - 0.004, DZ - 0.10), (0, 0, 0.10), (0, -1, 0), 0.16)
    k.rail([(LX1, LY0 + 0.05, DZ), (LX0 + 0.05, LY0 + 0.05, DZ), (LX0 + 0.05, LY1 - 0.10, DZ)], 1.0, **rk)
    for x in (LX0 + 0.12, LX1 - 0.12):
        k.pipe([(x, LY0 + 0.12, DZ - 0.10), (x, -3.10, 1.00)], 0.035, STEEL, HOUSE, 6)
        k.box((x, -3.09, 1.0), (0.18, 0.05, 0.22), STEEL, HOUSE, bevel=0.01)
    k.box((LX0 + 0.095, AY - 0.05, DZ + 0.62), (0.03, 0.85, 0.42), PAINT, WHITE, bevel=0.008)
    k.text("GEMİYE GİRİŞ", 0.105, (LX0 + 0.113, AY - 0.05, DZ + 0.70), (0, 1, 0), Z, (1, 0, 0), 0.003, PAINT, UNI, 0.002)
    k.text("ZİYARETÇİ", 0.085, (LX0 + 0.113, AY - 0.05, DZ + 0.54), (0, 1, 0), Z, (1, 0, 0), 0.003, PAINT, RED, 0.002)

    # ================================================ store: front room
    f = DZ + 0.01
    KY0, KY1, KX = -0.5, HY1 - 0.06, -5.35
    with at(i, KX, (KY0 + KY1) / 2, f, 0):                              # counter
        L = KY1 - KY0
        i.box((-0.02, 0, 0.45), (0.52, L, 0.90), PAINT, shade(HOUSE2, 0.95), bevel=0, skip="z")
        nb = 5
        for q in range(nb):
            y = -L / 2 + (q + 0.5) * L / nb
            i.box((0.245, y, 0.47), (0.03, L / nb - 0.09, 0.70), PAINT, shade(UNI, i.r.uniform(0.95, 1.15)), bevel=0.012)
        i.box((0.26, 0, 0.06), (0.03, L, 0.12), STEEL, BLK, bevel=0)
        i.box((0, 0, 0.925), (0.64, L, 0.05), VARNISH, OAK, bevel=0.014)
        i.pipe([(0.33, -L / 2 + 0.05, 0.90), (0.33, L / 2 - 0.05, 0.90)], 0.016, BRASS, BRASSY, 5)
        i.solid((0, 0, 0.475), (0.62, L, 0.95))
    # cage over it with the open window y 0.50..2.00
    gx, W0, W1 = KX + 0.10, 0.50, 2.00
    top = HC - 0.10
    grille(i, (gx, KY0), (gx, W0 - 0.04), f + 0.95, top)
    grille(i, (gx, W1 + 0.04), (gx, KY1 - 0.02), f + 0.95, top)
    grille(i, (gx, W0), (gx, W1), f + 2.22, top, hoops=2)
    for y in (W0 - 0.02, W1 + 0.02):
        i.box((gx, y, (f + 0.95 + top) / 2), (0.06, 0.05, top - f - 0.95), STEEL, YEL, bevel=0.006)
    i.box((gx, (W0 + W1) / 2, f + 2.20), (0.06, W1 - W0 + 0.09, 0.05), STEEL, YEL, bevel=0.006)
    i.lathe([(0.075, -(W1 - W0) / 2), (0.075, (W1 - W0) / 2)], (gx + 0.06, (W0 + W1) / 2, f + 2.31), STEEL, ASH, 10, rot=(PI / 2, 0, 0))      # rolled up shutter
    i.solid((gx, (KY0 + W0) / 2, f + 1.7), (0.10, W0 - KY0, 1.5))
    i.solid((gx, (KY1 + W1) / 2, f + 1.7), (0.10, KY1 - W1, 1.5))
    i.box((gx + 0.10, (W0 + W1) / 2, f + 2.13 + 0.40), (0.03, 1.30, 0.24), PAINT, UNI, bevel=0.008)
    i.text("LEVAZIM", 0.17, (gx + 0.12, (W0 + W1) / 2, f + 2.53), (0, 1, 0), Z, (1, 0, 0), 0.008, PAINT, WHITE, 0.004)
    # on the counter
    ct = f + 0.952
    for q, (x, y) in enumerate(((-5.22, 0.68), (-5.12, 0.84), (-5.50, 1.88))):
        tea(i, (x, y, ct))
    i.box((-5.42, 0.42, ct + 0.015), (0.32, 0.24, 0.03), FABRIC, UNI, rot=(0, 0, 0.1), bevel=0.004)                # ledger
    i.box((-5.42, 0.42, ct + 0.034), (0.30, 0.22, 0.008), FABRIC, IVORY, rot=(0, 0, 0.1), bevel=0)
    i.pipe([(-5.36, 0.34, ct + 0.045), (-5.28, 0.46, ct + 0.05)], 0.005, VARNISH, RED, 4)
    i.lathe([(0.034, 0), (0.036, 0.022), (0.014, 0.034), (0.012, 0.06), (0.022, 0.075), (0.020, 0.095), (0, 0.10)], (-5.14, 1.66, ct), VARNISH, MAHOG, 9)     # stamp and bell
    i.lathe([(0.055, 0), (0.055, 0.012), (0.045, 0.045), (0.012, 0.058), (0.012, 0.07), (0, 0.072)], (-5.14, 1.86, ct), BRASS, GOLD, 12)
    i.box((-5.25, 2.40, ct + 0.13), (0.34, 0.46, 0.26), PAINT, OLIVE, bevel=0.03)                                  # field telephone
    i.pipe([(-5.10, 2.22, ct + 0.29), (-5.10, 2.30, ct + 0.33), (-5.10, 2.50, ct + 0.33), (-5.10, 2.58, ct + 0.29)], 0.028, VARNISH, BLK, 7, caps=True)
    i.lathe([(0, 0), (0.06, 0.004), (0.06, 0.016), (0, 0.02)], (-5.078, 2.40, ct + 0.13), VARNISH, BLK, 12, rot=(0, PI / 2, 0))
    for q in range(3):
        cap(i, (-5.38, -0.28 + q * 0.27, ct), UNI if q != 1 else KHAKI, 20 * q)
    # front room: map, bench, tea corner, papers, notice board
    island_map(i, (-4.05, HY1 - 0.055, f + 1.60), 1.55, 1.10, (0, -1))
    with at(i, -4.05, HY1 - 0.08, f, 0):                                 # bench under it
        for q in range(3):
            i.box((0, -0.10 - q * 0.13, 0.45), (1.6, 0.115, 0.035), VARNISH, OAK, bevel=0.008)
        for x in (-0.65, 0.65):
            i.pipe([(x, -0.05, 0.43), (x, -0.05, 0.02), (x, -0.40, 0.02), (x, -0.40, 0.43)], 0.018, STEEL, BLK, 5)
        i.solid((0, -0.23, 0.24), (1.6, 0.42, 0.48))
    with at(i, -3.32, 1.02, f, 0):                                       # tea table at the front wall, under the window
        i.box((0, 0, 0.72), (0.46, 1.05, 0.04), VARNISH, OAK, bevel=0.01)
        for x in (-0.19, 0.19):
            for y in (-0.47, 0.47):
                i.box((x, y, 0.35), (0.045, 0.045, 0.70), VARNISH, OAK, bevel=0)
        i.lathe([(0.10, 0), (0.11, 0.03), (0.07, 0.06), (0.12, 0.14), (0.14, 0.24), (0.11, 0.34), (0.07, 0.37), (0.10, 0.39), (0.08, 0.50), (0.02, 0.54), (0.025, 0.57), (0, 0.58)], (0, 0.22, 0.74), BRASS, BRASSY, 14)  # samovar
        i.pipe([(-0.12, 0.22, 0.90), (-0.20, 0.22, 0.90), (-0.20, 0.22, 0.86)], 0.012, BRASS, GOLD, 5)
        for s_ in (-1, 1):
            i.pipe([(0.0, 0.22 + s_ * 0.13, 0.94), (0, 0.22 + s_ * 0.19, 0.98), (0, 0.22 + s_ * 0.13, 1.03)], 0.010, BRASS, GOLD, 5)
        i.lathe([(0, 0.004), (0.17, 0.004), (0.18, 0.018)], (0.0, -0.22, 0.74), BRASS, CHROME, 16)
        for q in range(5):
            tea(i, (0.10 * math.cos(q * 1.257), -0.22 + 0.10 * math.sin(q * 1.257), 0.75))
        i.lathe([(0.05, 0), (0.055, 0.06), (0.045, 0.06), (0, 0.045)], (0.12, -0.45, 0.74), GLASS, lin("#E8F0F0"), 9)
        for q in range(5):
            i.box((0.12 + 0.02 * math.cos(q * 2.2), -0.45 + 0.02 * math.sin(q * 2.2), 0.80), (0.02, 0.02, 0.02), FABRIC, WHITE, rot=(q, q, 0), bevel=0)
        i.solid((0, 0, 0.37), (0.46, 1.05, 0.74))
    ship_door(i, (-3.68, HY0 + 0.06, f), (0, 1), 1.15, 2.05, HOUSE2)      # the house's door, folded against the inner wall
    for q, (y, z, w, hh, t, words) in enumerate(((-0.0, 1.62, 0.30, 0.42, IVORY, [(0.13, 0.05, "KURALLAR", RED), (0.04, 0.03, "1 KOŞMA", BLK), (-0.02, 0.03, "2 BAĞIRMA", BLK), (-0.08, 0.03, "3 ÇAY ALMA", BLK)]),
                                                 (0.0, 1.10, 0.30, 0.36, lin("#E8C860"), [(0.10, 0.055, "ARANIYOR", BLK), (-0.13, 0.04, "ÖDÜL 500", RED)]))):
        paper(i, (HX1 - 0.055, 0.10 + 0.02 * q, f + z), w, hh, (-1, 0, 0), t, words)
    i.lathe([(0, 0), (0.07, 0.002)], (HX1 - 0.062, 0.12, f + 1.09), FABRIC, MAHOG, 12, rot=(0, -PI / 2, 0))
    i.lathe([(0.0, 0.03), (0.15, 0.03), (0.17, 0.02), (0.17, 0.0)], (HX1 - 0.055, 1.0, f + 2.12), PAINT, WHITE, 18, rot=(0, -PI / 2, 0))   # clock
    for a, L in ((0.5, 0.08), (2.2, 0.12)):
        i.pipe([(HX1 - 0.09, 1.0, f + 2.12), (HX1 - 0.09, 1.0 + L * math.sin(a), f + 2.12 + L * math.cos(a))], 0.005, STEEL, BLK, 3)
    i.lathe([(0.09, 0), (0.09, 0.42), (0.07, 0.47), (0.03, 0.50), (0.03, 0.55), (0, 0.55)], (-3.20, 0.32, f), PAINT, RED, 12)              # extinguisher
    # partition along the corridor: plate below, bars above
    P0, P1 = V((KX - 0.31, KY0, 0)), V((-6.4, KY0, 0))
    for sg in (1, -1):
        i.grid((P1.x, KY0 + sg * 0.025, f), (P0.x - P1.x + 0.55, 0, 0), (0, 0, 1.05), PAINT, shade(HOUSE2, 1.05), (0, sg, 0), 0.6)
    i.box(((P0.x + 0.55 + P1.x) / 2, KY0, f + 1.06), (P0.x - P1.x + 0.55, 0.08, 0.05), STEEL, YEL, bevel=0.006)
    grille(i, (P1.x, KY0), (P0.x + 0.5, KY0), f + 1.08, top)
    i.solid(((P0.x + 0.55 + P1.x) / 2, KY0, f + 1.15), (P0.x - P1.x + 0.55, 0.10, 2.3))
    # cell
    CX, CY = -6.4, 0.5
    i.grid((CX + 0.03, KY0, f), (0, CY - KY0, 0), (0, 0, 1.05), PAINT, PALE, (1, 0, 0), 0.6)
    i.grid((CX - 0.03, KY0, f), (0, CY - KY0, 0), (0, 0, 1.05), PAINT, shade(PALE, 0.9), (-1, 0, 0), 0.6)
    i.box((CX, (KY0 + CY) / 2, f + 1.06), (0.08, CY - KY0, 0.05), STEEL, YEL, bevel=0.006)
    grille(i, (CX, KY0 + 0.1), (CX, CY - 0.05), f + 1.08, HC - 0.02, 0.115, 0.012, BLK, 3)
    i.grid((HX0 + 0.05, CY + 0.03, f), (CX - HX0, 0, 0), (0, 0, HC - f), PAINT, PALE, (0, 1, 0), 0.6)
    i.grid((HX0 + 0.05, CY - 0.03, f), (CX - HX0, 0, 0), (0, 0, HC - f), PAINT, shade(PALE, 0.9), (0, -1, 0), 0.6)
    i.solid((CX, (KY0 + CY) / 2, f + 1.2), (0.12, CY - KY0, 2.4))
    i.solid(((HX0 + CX) / 2, CY, f + 1.2), (CX - HX0, 0.12, 2.4))
    grille(i, (CX, HY0 + 0.05), (CX, KY0), f + 2.18, HC - 0.02, 0.12, 0.012, BLK, 2)
    for y in (HY0 + 0.09, KY0 - 0.03):
        i.box((CX, y, f + 1.10), (0.06, 0.05, 2.2), STEEL, BLK, bevel=0.006)
    grille(i, (CX - 0.05, HY0 + 0.13), (CX - 1.12, HY0 + 0.17), f + 0.05, f + 2.12, 0.115, 0.012, BLK, 3)                                  # its door, open along the wall
    i.box((CX - 1.02, HY0 + 0.19, f + 1.05), (0.14, 0.06, 0.20), STEEL, YEL, bevel=0.01)
    i.box((CX + 0.045, -1.12, f + 2.31), (0.02, 0.96, 0.17), PAINT, UNI, bevel=0)
    i.text("NEZARETHANE", 0.105, (CX + 0.058, -1.12, f + 2.31), (0, 1, 0), Z, (1, 0, 0), 0.004, PAINT, WHITE, 0.002)
    with at(i, -7.52, CY - 0.06, f, 0):                                  # bunk
        i.box((0, -0.34, 0.42), (1.9, 0.66, 0.05), STEEL, ASH, bevel=0.01)
        i.cushion((0, -0.34, 0.51), (1.86, 0.62, 0.14), tint=lin("#8A8E92", 1.25), seg=3)
        i.cushion((-0.72, -0.34, 0.61), (0.34, 0.46, 0.11), tint=IVORY, seg=3)
        i.cushion((0.35, -0.36, 0.585), (1.0, 0.66, 0.07), tint=lin("#6E5A3A", 1.3), seg=3)
        for x in (-0.9, 0.9):
            i.pipe([(x, -0.64, 0.42), (x, -0.05, 1.05)], 0.010, STEEL, BLK, 4)
        i.solid((0, -0.34, 0.30), (1.9, 0.68, 0.6))
    i.lathe([(0.10, 0), (0.13, 0.26), (0.14, 0.27), (0.125, 0.26), (0.10, 0.03), (0, 0.03)], (-8.32, -1.45, f), STEEL, ASH, 12)
    for q in range(23):                                                 # somebody counted the days
        x = -8.0 + (q // 5) * 0.20 + (q % 5) * 0.032
        z = f + 1.45
        i.pipe([(x, CY - 0.036, z - 0.05), (x + 0.004, CY - 0.036, z + 0.05)] if q % 5 < 4 else [(x - 0.14, CY - 0.037, z - 0.04), (x - 0.01, CY - 0.037, z + 0.04)], 0.004, FABRIC, WHITE, 3)
    i.text("BEN MASUMUM", 0.09, (-7.2, CY - 0.036, f + 1.62), (-1, 0, 0), (0.06, 0, 1), (0, -1, 0), 0.003, FABRIC, WHITE, 0.002)
    i.lathe([(0.06, 0), (0.065, -0.03), (0.0, -0.09)], (-7.5, -0.7, HC - 0.02), GLOW, shade(lin("#FFE0B0"), 0.8), 10)
    # trader's room: racks with uniforms, confiscated goods, keys, radio
    lev = (0.10, 0.58, 1.06, 1.54)
    rack(i, -8.40, -6.35, HY1 - 0.06, f, lev, 0.38, 1.98, 3)
    for l in lev:
        for q in range(6):
            x = -8.40 + 0.20 + q * 0.33
            c = (x, HY1 - 0.24, f + l)
            if l == lev[0]:
                boots(i, c, -90)
            elif l == lev[3] and q % 2 == 0:
                cap(i, c, (UNI, KHAKI, BLK)[q // 2], -90)
            else:
                folded(i, c, i.r.randint(3, 6), {lev[1]: ORANGE, lev[2]: UNI, lev[3]: KHAKI}[l] if q < 4 else WHITE)
    for q, (w, t) in enumerate((("BEDEN S", WHITE), ("BEDEN M", WHITE), ("BEDEN XL", WHITE))):
        i.box((-8.06 + q * 0.68, HY1 - 0.452, f + 1.045), (0.30, 0.008, 0.07), FABRIC, t, bevel=0)
        i.text(w, 0.045, (-8.06 + q * 0.68, HY1 - 0.458, f + 1.045), (1, 0, 0), Z, (0, -1, 0), 0.002, FABRIC, BLK, 0.001)
    # confiscated goods on the back wall
    with at(i, HX0 + 0.06, 1.42, f, 90):                                  # local -y looks to +x
        rack(i, -0.82, 0.88, 0.0, 0.0, (0.10, 0.62, 1.14, 1.62), 0.40, 2.05, 2, shade(RUST, 1.1))
        i.box((0.03, -0.41, 2.12), (1.5, 0.03, 0.22), PAINT, RED, bevel=0.008)
        i.text("EL KONULANLAR", 0.14, (0.03, -0.43, 2.12), (1, 0, 0), Z, (0, -1, 0), 0.006, PAINT, WHITE, 0.003)
        radio(i, (-0.55, -0.20, 1.14), 0, MAHOG)
        radio(i, (0.15, -0.20, 1.62), 0, lin("#2C5B62", 1.35))
        bottles(i, 0.10, 0.82, -0.18, 1.14, every=0.10)
        i.ball((-0.60, -0.20, 0.75), 0.12, FABRIC, WHITE, 12)             # football
        for q in range(6):
            a = q * 1.05
            i.lathe([(0, 0), (0.035, 0.0)], V((-0.60, -0.20, 0.75)) + V((math.cos(a) * 0.09, -0.065, math.sin(a) * 0.09)) * 1.02, FABRIC, BLK, 5, rot=V((math.cos(a) * 0.09, -0.065, math.sin(a) * 0.09)).to_track_quat("Z", "Y").to_matrix())
        carton(i, (-0.12, -0.20, 0.62), (0.40, 0.30, 0.30), 0.06, word="KANIT")
        i.crate((0.55, -0.20, 0.62), (0.48, 0.32, 0.30), WOOD, 0.0)
        for q in range(4):
            card(i, (0.42 + q * 0.09, -0.20, 0.925 + 0.002 * q), 0.4 * q)
        carton(i, (-0.50, -0.20, 0.11), (0.52, 0.34, 0.36), -0.04)
        sack(i, (0.35, -0.20, 0.10), 0.50, 0.1)
        i.lathe([(0.10, 0.0), (0.12, 0.05), (0.115, 0.14), (0.03, 0.20), (0.028, 0.30)], (-0.50, -0.20, 1.63), VARNISH, OAK, 10)       # baglama, leaning body
        i.pipe([(-0.50, -0.20, 1.92), (-0.50, -0.12, 2.38)], 0.014, VARNISH, MAHOG, 5)
        i.pipe([(0.66, -0.22, 1.63), (0.66, -0.22, 1.86), (0.74, -0.22, 1.93)], 0.03, BRASS, BRASSY, 8)                                # telescope
    # key cabinet on the cell's wall
    with at(i, -7.55, CY + 0.045, f + 1.50, 180):                         # looks to -y in here = +y
        i.box((0, -0.03, 0), (0.92, 0.06, 0.72), PAINT, OLIVE, bevel=0.01)
        i.box((0, -0.062, 0), (0.84, 0.006, 0.64), FABRIC, lin("#3A3A34", 1.3), bevel=0)
        for r_ in range(4):
            for q in range(8):
                x, z = -0.36 + q * 0.103, 0.24 - r_ * 0.155
                i.pipe([(x, -0.065, z), (x, -0.085, z + 0.005)], 0.004, BRASS, GOLD, 3)
                if (q * 3 + r_) % 7:
                    i.pipe([(x + 0.016 * math.cos(a), -0.08, z - 0.018 + 0.016 * math.sin(a)) for a in (0, 1.26, 2.5, 3.8, 5.0)], 0.003, BRASS, BRASSY, 3, closed=True)
                    i.box((x, -0.08, z - 0.060), (0.008, 0.005, 0.055), BRASS, i.r.choice([GOLD, CHROME, BRASSY]), bevel=0)
                    i.box((x + 0.008, -0.08, z - 0.082), (0.014, 0.005, 0.012), BRASS, GOLD, bevel=0)
        i.box((0.0, -0.05, 0.43), (0.66, 0.03, 0.11), PAINT, UNI, bevel=0)
        i.text("ANAHTARLAR", 0.075, (0, -0.066, 0.43), (1, 0, 0), Z, (0, -1, 0), 0.003, PAINT, WHITE, 0.002)
    # radio desk along the partition, left of the trader
    with at(i, -6.02, KY0 + 0.05, f, 180):
        i.box((0, -0.24, 0.72), (0.70, 0.46, 0.04), VARNISH, OAK, bevel=0.01)
        for x in (-0.30, 0.30):
            i.box((x, -0.24, 0.35), (0.05, 0.42, 0.70), STEEL, ASH, bevel=0)
        i.box((0.02, -0.20, 0.90), (0.50, 0.32, 0.32), PAINT, OLIVE, bevel=0.02)
        i.box((-0.08, -0.364, 0.97), (0.20, 0.008, 0.10), GLOW, shade(lin("#FFB050"), 0.4), bevel=0)
        for q in range(4):
            i.lathe([(0.022, 0), (0.018, 0.022), (0, 0.024)], (-0.15 + q * 0.09, -0.36, 0.82), VARNISH, BLK, 7, rot=(PI / 2, 0, 0))
        i.lathe([(0, 0), (0.05, 0.003), (0, 0.01)], (0.17, -0.36, 0.95), FABRIC, BLK, 10, rot=(PI / 2, 0, 0))
        i.pipe([(0.20, -0.30, 1.06), (0.24, -0.30, 1.55)], 0.005, BRASS, CHROME, 4)
        i.lathe([(0.045, 0), (0.045, 0.015), (0.010, 0.02), (0.010, 0.16)], (-0.29, -0.38, 0.74), BRASS, CHROME, 8)
        i.lathe([(0.018, 0), (0.03, 0.03), (0.02, 0.07), (0, 0.08)], (-0.29, -0.38, 0.89), STEEL, BLK, 8)
        i.solid((0, -0.24, 0.52), (0.72, 0.48, 1.05))
    for q, (y, t, w) in enumerate(((-1.40 + 0.0, ORANGE, WHITE), )):
        jacket(i, (-5.75, HY0 + 0.055, f + 1.75), (0, 1), t, w)
    jacket(i, (-6.18, HY0 + 0.055, f + 1.75), (0, 1), UNI, None)
    for x, y in ((-4.1, 1.7), (-4.85, 0.30), (-6.9, 1.7)):
        hanging_bulb(i, (x, y, HC - 0.02), 0.22, "#FFE0A8")
    for q in range(4):                                                  # handcuffs on the cage
        y = 2.22 + q * 0.16
        for d_ in (0, 1):
            i.pipe([(gx + 0.03, y + 0.034 * math.cos(a) + d_ * 0.02, f + 1.72 - d_ * 0.13 + 0.040 * math.sin(a)) for a in [w * PI / 4 for w in range(8)]], 0.006, BRASS, CHROME, 4, closed=True)

    # ================================================ bridge
    b = BZ + 0.01
    with at(i, BX1 - 0.36, -0.30, b, 0):                                 # console: looks to -x
        i.box((0, 0, 0.42), (0.58, 2.5, 0.84), PAINT, shade(HOUSE2, 1.0), bevel=0.02, skip="z")
        i.box((-0.02, 0, 0.90), (0.66, 2.56, 0.05), PAINT, BLK, rot=(0, -0.16, 0), bevel=0.01)
        for q, (y, w, t) in enumerate(((0.92, 0.46, "#30FF70"), (-0.86, 0.52, "#30FF70"), (-0.30 + 0.0, 0.0, ""))):
            if not w:
                continue
            i.box((0.04, y, 1.10), (0.34, w, 0.40), PAINT, OLIVE if q else BLK, bevel=0.03)
            i.lathe([(0, 0.0), (0.155, 0.0)], (-0.135, y, 1.11), VARNISH, lin("#0C3A20"), 20, rot=(0, -PI / 2, 0))
            for r_ in (0.05, 0.10, 0.15):
                i.pipe([(-0.138, y + r_ * math.cos(a), 1.11 + r_ * math.sin(a)) for a in [w_ * PI / 8 for w_ in range(16)]], 0.002, GLOW, shade(lin(t), 0.35), 3, closed=True)
            i.poly([(-0.139, y, 1.11), (-0.139, y + 0.10, 1.21), (-0.139, y + 0.03, 1.255)], GLOW, shade(lin(t), 0.22), (-1, 0, 0))
            for a, r_ in ((2.4, 0.09), (3.6, 0.12), (5.1, 0.06)):
                i.lathe([(0, 0), (0.008, 0.001)], (-0.139, y + r_ * math.cos(a), 1.11 + r_ * math.sin(a)), GLOW, lin(t), 6, rot=(0, -PI / 2, 0))
        for q in range(9):
            i.lathe([(0.016, 0), (0.014, 0.018), (0, 0.02)], (-0.22, -0.48 + q * 0.07, 0.875), GLOW, shade(lin(("#FF4030", "#40FF60", "#FFC040")[q % 3]), 0.5), 6)
        for y in (0.42, 0.54):                                           # throttle
            i.pipe([(-0.12, y, 0.89), (-0.22, y, 1.08)], 0.012, BRASS, CHROME, 5)
            i.ball((-0.225, y, 1.09), 0.028, VARNISH, RED if y < 0.5 else BLK, 8)
        i.solid((0, 0, 0.55), (0.62, 2.5, 1.1))
        c = V((-0.46, 0.10, 0.98))                                       # wheel
        R = Euler((0, -PI / 2 + 0.25, 0)).to_matrix()
        i.pipe([c + R @ V((0.27 * math.cos(a), 0.27 * math.sin(a), 0)) for a in [q * PI / 9 for q in range(18)]], 0.020, VARNISH, MAHOG, 6, closed=True)
        for q in range(6):
            a = q * PI / 3
            i.pipe([c, c + R @ V((0.35 * math.cos(a), 0.35 * math.sin(a), 0))], 0.013, VARNISH, OAK, 5)
        i.lathe([(0, -0.03), (0.05, -0.03), (0.05, 0.03), (0, 0.035)], c, BRASS, GOLD, 10, rot=R)
        i.pipe([c, (-0.24, 0.10, 0.88)], 0.032, BRASS, BRASSY, 7)
        tea(i, (0.05, 0.60 - 0.02, 0.945))
    with at(i, -5.55, -0.20, b, 0):                                      # captain's seat
        i.lathe([(0.24, 0), (0.24, 0.03), (0.05, 0.06), (0.05, 0.52)], (0, 0, 0), STEEL, ASH, 12)
        i.cushion((0, 0, 0.58), (0.48, 0.50, 0.14), tint=UNI, seg=3)
        i.cushion((-0.24, 0, 0.98), (0.12, 0.48, 0.66), tint=UNI, seg=3)
        for y in (-0.27, 0.27):
            i.cushion((-0.02, y, 0.78), (0.36, 0.07, 0.07), tint=BLK, seg=2)
        i.solid((-0.02, 0, 0.55), (0.5, 0.5, 1.1))
    with at(i, BX0 + 0.42, -0.72, b, 0):                                 # chart table
        i.box((0, 0, 0.44), (0.70, 1.70, 0.86), VARNISH, OAK, bevel=0.012, skip="z")
        for q in range(4):
            i.box((0.355, 0, 0.16 + q * 0.19), (0.02, 1.55, 0.16), VARNISH, shade(OAK, i.r.uniform(1.0, 1.2)), bevel=0.006)
            for y in (-0.45, 0.45):
                i.box((0.375, y, 0.17 + q * 0.19), (0.02, 0.14, 0.02), BRASS, GOLD, bevel=0)
        i.box((0, 0, 0.885), (0.78, 1.78, 0.04), VARNISH, MAHOG, bevel=0.012)
        i.grid((-0.30, -0.66, 0.907), (0.62, 0.03, 0), (-0.02, 1.15, 0), FABRIC, lin("#A9CCD0", 1.2), (0, 0, 1), 9)
        bl = [V((0.02 + 0.17 * math.cos(a) * (1 + 0.15 * math.sin(3 * a)), -0.10 + 0.27 * math.sin(a) * (1 + 0.1 * math.cos(4 * a)), 0.909)) for a in [q * PI / 9 for q in range(18)]]
        i.poly(bl, FABRIC, lin("#D9C68E", 1.2), (0, 0, 1))
        i.pipe([(-0.22, -0.50, 0.912), (0.05, -0.38, 0.912), (0.22, -0.05, 0.912), (0.20, 0.30, 0.912)], 0.004, FABRIC, RED, 3)
        i.pipe([(0.10, 0.10, 0.915), (0.16, 0.20, 1.01), (0.22, 0.12, 0.915)], 0.005, BRASS, GOLD, 4)
        for q in range(4):
            i.pipe([(-0.28, 0.62 + 0.065 * q, 0.935), (0.24, 0.60 + 0.065 * q, 0.935)], 0.028, FABRIC, (IVORY, STRAW, lin("#A9CCD0", 1.2))[q % 3], 7, caps=True)
        i.solid((0, 0, 0.46), (0.72, 1.72, 0.92))
    for q, (t, u) in enumerate(((RED, WHITE), (YEL, UNI), (UNI, YEL), (WHITE, RED), (ORANGE, WHITE), (BLK, YEL))):                       # signal flags in pigeon holes
        y, z = 0.64 + (q % 3) * 0.32, 1.35 + (q // 3) * 0.30
        i.box((BX0 + 0.16, y, b + z), (0.22, 0.30, 0.28), VARNISH, OAK, bevel=0)
        i.box((BX0 + 0.272, y, b + z), (0.006, 0.25, 0.23), FABRIC, shade(BLK, 0.8), bevel=0)
        i.lathe([(0, 0.02), (0.085, 0.012), (0.09, 0.0)], (BX0 + 0.272, y, b + z - 0.02), FABRIC, t, 10, rot=(0, PI / 2, 0))
        i.lathe([(0, 0.022), (0.04, 0.020)], (BX0 + 0.272, y, b + z - 0.02), FABRIC, u, 8, rot=(0, PI / 2, 0))
    i.box((BX0 + 0.09, 1.0, b + 1.02), (0.04, 0.0 + 0.62, 0.20), PAINT, UNI, bevel=0.006)
    i.text("KAPTAN", 0.10, (BX0 + 0.115, 1.0, b + 1.02), (0, 1, 0), Z, (1, 0, 0), 0.004, PAINT, WHITE, 0.002)
    i.pipe([(BX1 - 0.32, 0.62, BT - 0.02), (BX1 - 0.32, 0.62, BT - 0.20)], 0.010, STEEL, BLK, 4)                                          # radio telephone from the ceiling
    i.box((BX1 - 0.32, 0.62, BT - 0.28), (0.20, 0.36, 0.16), PAINT, BLK, bevel=0.015)
    i.box((BX1 - 0.424, 0.66, BT - 0.27), (0.006, 0.16, 0.07), GLOW, shade(lin("#FFB050"), 0.4), bevel=0)
    i.pipe([(BX1 - 0.42, 0.50, BT - 0.32), (BX1 - 0.45, 0.50, BT - 0.52), (BX1 - 0.42, 0.56, BT - 0.60), (BX1 - 0.40, 0.58, BT - 0.36)], 0.006, FABRIC, BLK, 4)
    i.lathe([(0.10, 0), (0.10, -0.03), (0.0, -0.08)], (-5.9, 0.3, BT - 0.015), GLOW, shade(lin("#FFE0B0"), 0.9), 12)

    # ================================================ deck cargo
    cr = [(3.0, 2.55, .72, .62, .60, 0.05, 0), (2.25, 2.60, .60, .55, .52, -0.1, 0), (2.95, 2.55, .52, .46, .44, 0.3, .62)]
    for x, y, a, b_, c_, w, z in cr:
        i.crate((x, y, DZ + z), (a, b_, c_), (WOOD, lin("#7A8458", 1.25), lin("#A08050", 1.2))[int(x * 10) % 3], w)
    i.text("ADALET", 0.12, (3.0, 2.225, DZ + 0.30), (1, 0, 0), Z, (0, -1, 0), 0.004, PAINT, BLK, 0.003)
    i.solid((2.65, 2.58, DZ + 0.5), (1.45, 0.66, 1.0))
    for q, (x, y, t) in enumerate(((-2.45, 1.10, UNI), (-2.45, 0.42, ORANGE))):
        drum(i, (x, y, DZ), 0.88, 0.29, t, "z", 14)
        i.solid((x, y, DZ + 0.44), (0.52, 0.52, 0.88))
    i.lathe([(0, 0), (0.05, 0.0), (0.05, 0.02), (0, 0.03)], (-2.36, 1.10, DZ + 0.87), STEEL, BLK, 7)
    for q in range(4):                                                  # coil of rope
        i.pipe([(1.30 + (0.30 - q * 0.02) * math.cos(a), -2.55 + (0.30 - q * 0.02) * math.sin(a), DZ + 0.04 + q * 0.06) for a in [w * PI / 7 for w in range(14)]], 0.035, FABRIC, STRAW, 5, closed=True)
    i.solid((1.30, -2.55, DZ + 0.14), (0.55, 0.55, 0.28))
    for q in range(3):                                                  # gas bottles in a rack at the foredeck wall
        i.lathe([(0.10, 0), (0.10, 0.72), (0.06, 0.82), (0.03, 0.84), (0.03, 0.92), (0, 0.92)], (4.78, -2.35 - q * 0.215, DZ), PAINT, (ORANGE, WHITE, ORANGE)[q], 10)
    i.solid((4.78, -2.56, DZ + 0.46), (0.24, 0.66, 0.92))

    # the rust of the sheet metal repeats every 2 m: stretch it on the big outside plates
    big = {j for q, sl in zip(h.f, h.slot) if SLOTS[sl] == SHEET for j in q}
    for j in big:
        h.uv[j] = (h.uv[j][0] * 0.43 + 0.05 * h.uv[j][1], h.uv[j][1] * 0.43)

    # ================================================ data
    s.trader((-6.05, 1.25, DZ), 0, (-5.58, 1.25, DZ + 0.95), (1.9, 1.8, 1.84))
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("store", (-4.85, 0.30, 4.0), "#FFD9A0", 1700, 470, cone=76, shadow=True)
    s.light("cells", (-7.0, 0.5, 3.95), "#FFD9A0", 1100, 420, cone=86)
    s.light("bridge", (-5.75, 0.05, 6.80), "#FFD0A0", 1100, 370, cone=86)
    s.light("waist", (-2.55, -3.22, 5.40), "#FFDDB0", 1200, 900, cone=45, aim=(-31, 12))     # the floodlight of the boarding stair
    g = [(3.9, -8.9), (3.9, -5.4), (3.4, -4.3), (3.0, AY), (2.6, AY), (0.4, AY), (-0.05, -3.6), (-0.05, -2.0)]
    d_ = g + [(-1.8, -1.0), (-2.6, -0.83), (-3.6, -0.80)]
    s.walk("trader", d_ + [(-4.2, -0.2), (-4.55, 1.25)])
    s.walk("cell", d_ + [(-4.6, -1.1), (-6.0, -1.12), (-7.4, -1.0)])
    s.walk("bridge", g + [(0.6, -0.6), (1.2, 1.0), (1.2, TY), (0.6, TY), (-2.9, TY), (-3.5, 2.36), (-5.05, 2.36), (-5.12, 1.55), (-5.55, 1.3), (-5.6, 0.7), (-6.3, 0.6)])
    s.walk("bridge_deck", g + [(0.6, -0.6), (1.2, 1.0), (1.2, TY), (0.6, TY), (-2.9, TY), (-3.52, 2.36), (-3.52, -2.3), (-7.0, -2.36)])
    s.walk("foredeck", g + [(1.4, -1.6), (2.8, SY), (3.3, SY), (5.1, SY), (6.4, -0.75), (8.5, -0.5)])
    s.walk("aft_deck", g + [(-1.8, -2.0), (-3.0, -2.38), (-9.05, -2.38), (-9.4, -1.9), (-9.4, -1.4)])
    s.walk("shut_side", [(1.35, 0.6), (1.35, 6.0)], must_fail=True)
    s.walk("shut_aft", [(-9.2, -2.2), (-9.2, -6.0)], must_fail=True)
    s.extra(deck_z=175, opening=dict(x=-5, side=1, width=120), decks=[175, 295, 445], water=41, pontoon_z=56, ramp=dict(foot=[390, 910, -90], top=[390, 590, 56], width=140))
    return s


VIEWS = [("out", (13.5, -17, 7.0), (0.2, -0.8, 3.4), 34), ("out2", (-17, -13, 8.0), (-0.5, 0, 3.4), 36), ("other", (15, 15, 6.0), (0, 0, 3.6), 36), ("boarding", (6.4, -12.5, 2.6), (1.2, -3.4, 1.6), 26), ("water", (3.9, -10.6, 1.0), (1.6, -2, 2.2), 20),
         ("waist", (4.2, -2.3, DZ + 1.75), (-3.4, 0.6, DZ + 1.6), 18), ("store", (-3.2, -0.75, DZ + 1.66), (-6.6, 1.3, DZ + 1.15), 17), ("counter", (-4.35, 1.2, DZ + 1.64), (-6.6, 1.28, DZ + 1.25), 18), ("room", (-6.1, 2.0, DZ + 1.7), (-8.4, 0.9, DZ + 1.1), 16),
         ("front", (-4.85, -1.2, DZ + 1.66), (-3.1, 2.4, DZ + 1.1), 17), ("cell", (-5.2, -1.15, DZ + 1.62), (-8.4, -0.4, DZ + 0.9), 18), ("bridge", (-6.85, 1.1, BZ + 1.62), (-4.3, -0.55, BZ + 1.15), 17), ("chart", (-4.65, 0.95, BZ + 1.62), (-7.3, -0.3, BZ + 1.05), 17),
         ("fore", (3.2, -0.9, DZ + 2.9), (9.0, 0.3, FZ + 0.4), 20), ("aft", (-8.9, -2.5, DZ + 1.7), (-10.8, 1.5, DZ + 0.6), 17)]
MAN = [(-6.05, 1.25, DZ), (-0.9, -1.6, DZ), (4.6, -4.9, 0.56), (6.3, -0.9, FZ), (-3.5, -1.6, BZ)]


if __name__ == "__main__":
    ship = guard()

    def sea(*_):                                                        # the kit does not know this ship's water line
        o = bpy.data.objects.get("Plane")
        if o:
            o.location.z = SEA
    bpy.app.handlers.render_init.append(sea)
    out(ship, "guard", VIEWS, MAN, {"": -0.72, "shut_side": DZ, "shut_aft": DZ}, night=("out", "counter", "bridge", "boarding"))
