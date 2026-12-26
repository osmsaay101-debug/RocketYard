"""
G-50: the club, a neon disco yacht (SM_Boat_StripClub_Hull, SM_Boat_StripClub_Interior; the old mesh names stay).

  blender -b --factory-startup -P build_ship_club_g50.py -- [fast] [pictures]

Frame in metres, x forward, y left (Unreal y = -y); the pier is on +y, pier edge y = 6.35, pier top z = 2.13, sea z = 1.23.
  main deck z 2.74, x -8.7..10.9 | saloon x -3.0..6.9, inside y +-3.40, ceiling 5.97 | door in its +y wall x 1.02..2.42 with a sill for the map's gangplank
  gangplank of the map: x 1.10..2.34, crest y 3.22..3.86 at z 3.37, one step 3.05 to y 2.86
  bar man's feet (-2.12, 0), bar x -1.85..-1.15 | podium (2.55, 0) r 1.35, top z 3.07 | the map's disco ball hangs at (1.15, 0), z 4.90..5.74
  G-100: soft drinks only; the dancer's stage has steps towards the curtain of the backstage corner x 5.60..6.85, y 1.95..3.2; Club.json also holds
  seats, stage, stage_path, drinks (their places on the counter) and stage_lights for AClubStage
  aft door x -3.0, y 1.72..2.96 | stairs on the aft deck, y -2.9..-1.7, x -7.3 up to -3.3 | front door x 6.9, y -2.95..-1.75
  upper deck z 6.15, x -3.3..7.9 | wheelhouse x 3.9..6.4, y +-1.5 | hard top x -2.9..2.6
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import at, bulb_row, half_at, out, rect, shade, sweep, transom, plant, sofa, life_ring  # noqa: E402

DZ, UZ, CE = 2.74, 6.15, 5.97
PLUM, PEARL, NIGHT, VIOLET, SILVER, BLK = lin("#33184A", 1.5), (1.0, 0.50, 0.56), lin("#1B1730", 1.5), lin("#6A3A9C", 1.4), lin("#D4D8E2", 1.2), lin("#1E1C24", 1.3)
PINK, CYAN, PURP, YEL, LIME, ORNG = "#FF2E96", "#20D8FF", "#9040FF", "#FFC830", "#60FF60", "#FF7A28"
NEON = [PINK, CYAN, PURP, YEL, LIME, ORNG]
CHR = (BRASS, SILVER)
SODA, SALGAM, LEMON, COPPER, FOAM, TEA, CUP = lin("#1F8A48", 1.3), lin("#5A0E3A", 1.35), lin("#F6D02A", 1.2), lin("#C8713C", 1.35), (0.93, 0.91, 0.86), lin("#9A3410", 1.4), lin("#C8622E", 1.25)


def neon(k, pts, tint, r=0.018, closed=False, seg=5, power=0.55):
    k.pipe(pts, r, GLOW, shade(lin(tint), power), seg, caps=not closed, closed=closed)


def on_wall(c, n):
    """Maps (right, up) seen by somebody who looks at the wall to points 3 cm before it."""
    N, c = V((*n, 0)), V(c)
    e = V((0, 0, 1)).cross(N)
    return lambda a, b, d=0.03: c + e * a + V((0, 0, b)) + N * d


def neon_sign(k, kind, c, n, s=1.0):
    p = on_wall(c, n)
    arc = lambda cx, cy, r, a0, a1, m=10: [p(cx + r * math.cos(a0 + (a1 - a0) * q / m), cy + r * math.sin(a0 + (a1 - a0) * q / m)) for q in range(m + 1)]
    if kind == "soda":                                                  # a bottle with bubbles
        neon(k, [p(q[0] * s, q[1] * s) for q in ((-0.14, -0.40), (0.14, -0.40), (0.14, 0.06), (0.05, 0.22), (0.05, 0.38), (-0.05, 0.38), (-0.05, 0.22), (-0.14, 0.06))], LIME, closed=True)
        neon(k, [p(-0.14 * s, -0.24 * s), p(0.14 * s, -0.24 * s)], CYAN)
        neon(k, [p(-0.14 * s, -0.04 * s), p(0.14 * s, -0.04 * s)], CYAN)
        for x, y, r in ((0.20, 0.36, 0.05), (0.30, 0.18, 0.035), (0.26, 0.52, 0.03)):
            neon(k, arc(x * s, y * s, r * s, 0, 2 * PI, 7)[:-1], CYAN, 0.013, closed=True, seg=4)
    elif kind == "lemon":                                               # a slice of lemon
        neon(k, arc(0, 0, 0.36 * s, 0, 2 * PI, 18)[:-1], YEL, closed=True)
        for q in range(6):
            a, g = q * PI / 3 + 0.26, 0.40
            neon(k, [p((0.07 * math.cos(a)) * s, (0.07 * math.sin(a)) * s), p(0.28 * math.cos(a - g) * s, 0.28 * math.sin(a - g) * s), p(0.28 * math.cos(a + g) * s, 0.28 * math.sin(a + g) * s)], LIME if q % 2 else YEL, 0.013, closed=True, seg=4)
    elif kind == "note":
        neon(k, [p(-0.18 * s, -0.22 * s), p(-0.18 * s, 0.32 * s), p(0.24 * s, 0.40 * s), p(0.24 * s, -0.14 * s)], PINK)
        for x, y in ((-0.26, -0.24), (0.16, -0.16)):
            neon(k, arc(x * s, y * s, 0.08 * s, 0, 2 * PI, 9)[:-1], PINK, 0.022, closed=True)
        neon(k, [p(-0.18 * s, 0.20 * s), p(0.24 * s, 0.28 * s)], PINK)
    elif kind == "shades":
        for sg in (-1, 1):
            neon(k, [p(sg * 0.05 * s, 0.10 * s), p(sg * 0.42 * s, 0.14 * s), p(sg * 0.38 * s, -0.10 * s), p(sg * 0.22 * s, -0.17 * s), p(sg * 0.09 * s, -0.08 * s)], (PINK, CYAN)[sg > 0], closed=True)
        neon(k, [p(-0.05 * s, 0.07 * s), p(0.05 * s, 0.07 * s)], YEL)
    elif kind == "bolt":
        neon(k, [p(q[0] * s, q[1] * s) for q in ((0.06, 0.42), (-0.18, -0.02), (0.0, 0.0), (-0.08, -0.42), (0.20, 0.08), (0.02, 0.06))], YEL, closed=True)
    elif kind == "star":
        for m, t in ((1.0, YEL), (0.72, PINK)):
            neon(k, [p(m * (0.40 if q % 2 == 0 else 0.17) * s * math.sin(q * PI / 5), m * (0.40 if q % 2 == 0 else 0.17) * s * math.cos(q * PI / 5)) for q in range(10)], t, closed=True)
    elif kind == "palm":
        neon(k, [p(-0.06 * s, -0.45 * s), p(0.0, -0.1 * s), p(0.06 * s, 0.18 * s)], ORNG)
        for a, L in ((0.3, 0.34), (1.0, 0.30), (1.9, 0.30), (2.6, 0.34), (3.3, 0.30), (-0.3, 0.30)):
            neon(k, [p(0.06 * s, 0.18 * s), p((0.06 + L * 0.6 * math.cos(a)) * s, (0.18 + L * 0.6 * math.sin(a) + 0.05) * s), p((0.06 + L * math.cos(a)) * s, (0.18 + L * math.sin(a) - 0.04) * s)], LIME)


def speaker(k, x, y, z, yaw, w=0.62, h=1.35, solid=True):
    """Looks to +x."""
    with at(k, x, y, z, yaw):
        k.box((0, 0, h / 2), (0.52, w, h), VARNISH, BLK, bevel=0.025)
        k.box((0.262, 0, h / 2), (0.01, w - 0.07, h - 0.08), FABRIC, shade(BLK, 1.6), bevel=0)
        R = (0, PI / 2, 0)
        for zz, r in ((0.36, min(0.24, w * 0.4)), (h - 0.52, min(0.20, w * 0.34)), (h - 0.19, 0.08)):
            if h < 1.0 and zz == h - 0.52:
                continue                                                # no room for it in the small box
            k.lathe([(r, 0), (r + 0.025, 0.0), (r + 0.025, 0.02), (r, 0.024)], (0.268, 0, zz), BRASS, SILVER, 13, rot=R)
            k.lathe([(0, 0.018), (r * 0.35, 0.006), (r * 0.36, -0.03 + 0.032), (r, 0.018)], (0.268, 0, zz), FABRIC, shade(BLK, 0.8), 13, rot=R)
            k.lathe([(r * 0.62, 0.012), (r * 0.70, 0.016)], (0.272, 0, zz), GLOW, shade(lin(PINK if zz < 0.5 else CYAN), 0.35), 13, rot=R)
        if solid:
            k.solid((0, 0, h / 2), (0.52, w, h))


def moving_head(k, c, aim, light):
    """Stage lamp hanging under c, turned towards aim."""
    c = V(c)
    k.box(c - V((0, 0, 0.05)), (0.20, 0.16, 0.08), VARNISH, BLK, bevel=0.012)
    h = c - V((0, 0, 0.24))
    d = (V(aim) - h).normalized()
    R = d.to_track_quat("Z", "Y").to_matrix()
    for s in (-1, 1):
        k.box(c + V((0, s * 0.12, -0.17)), (0.07, 0.025, 0.20), VARNISH, BLK, bevel=0)
    k.lathe([(0, -0.16), (0.07, -0.15), (0.10, -0.05), (0.10, 0.13), (0.085, 0.14)], h, VARNISH, BLK, 10, rot=R)
    k.lathe([(0.0, 0.135), (0.085, 0.135)], h, GLOW, shade(lin(light), 0.9), 10, rot=R)


# ---------------------------------------------------------------- soft drinks. The ships' glass is opaque in the game: the colour is what is inside
def soda_bottle(k, c, h=0.20, r=0.030):
    k.lathe([(r, 0), (r, h * 0.52), (r * 0.42, h * 0.80), (r * 0.42, h * 0.94)], c, GLASS, SODA, 6)
    k.lathe([(r + 0.002, h * 0.12), (r + 0.002, h * 0.42)], c, FABRIC, IVORY, 6)
    k.lathe([(r * 0.58, h * 0.92), (r * 0.52, h), (0, h * 1.005)], c, BRASS, SILVER, 5)


def salgam_bottle(k, c, h=0.165, r=0.052):
    """Short and flat-shouldered with a wide mouth, a metal lid and a carrot stick inside: nobody takes it for wine."""
    k.lathe([(r, 0), (r, h * 0.70), (r * 0.70, h * 0.78), (r * 0.70, h * 0.86)], c, GLASS, SALGAM, 7)
    k.lathe([(r * 0.80, h * 0.84), (r * 0.80, h), (0, h * 1.01)], c, STEEL, lin("#D8DCE2", 1.1), 7)
    for a, b in ((-PI / 2 - 0.42, 0.30), (-PI / 2 + 0.52, -0.22)):
        k.pipe([V(c) + V((r * 0.93 * math.cos(a), r * 0.93 * math.sin(a), h * 0.08)), V(c) + V((r * 0.93 * math.cos(a + b), r * 0.93 * math.sin(a + b), h * 0.62))], 0.009, FABRIC, lin("#E0701E", 1.3), 3)


def lemonade_jar(k, c, h=0.17, r=0.056, yaw=0.0):
    """Short and plump with a wide mouth, a domed glass lid and a slice of lemon on it: nobody takes it for champagne."""
    k.lathe([(r * 0.80, 0), (r, h * 0.20), (r, h * 0.55), (r * 0.74, h * 0.76)], c, GLASS, LEMON, 7)
    k.lathe([(r * 0.88, h * 0.76), (r * 0.74, h * 0.87), (0, h * 0.95)], c, GLASS, lin("#E0F0FF"), 7)
    k.lathe([(r * 0.24, h * 0.92), (0, h * 1.07)], c, BRASS, GOLD, 4)
    k.lathe([(0.036, -0.002), (0.029, 0.004), (0, 0.0045)], V(c) + V((r * 0.20 * math.sin(yaw), -r * 1.0, h * 0.38)), GLASS, W1, 8, rot=(PI / 2, 0, yaw * 0.3), tints=lambda j: (lin("#7FA81E", 1.2), (1.0, 0.95, 0.45), (1.0, 0.98, 0.70))[j])


def salgam_jar(k, c, h=0.19, r=0.062):
    """Pickling jar: purple turnip juice with carrot sticks at the glass."""
    k.lathe([(r, 0), (r, h * 0.74), (r * 0.78, h * 0.86)], c, GLASS, SALGAM, 9)
    k.lathe([(r * 0.86, h * 0.85), (r * 0.86, h), (0, h * 1.01)], c, BRASS, GOLD, 8)
    for q in range(3):                                                  # only where somebody looks: the front half
        a = -PI / 2 + (q - 1) * 0.85
        k.pipe([V(c) + V((r * 0.955 * math.cos(a), r * 0.955 * math.sin(a), h * 0.16)), V(c) + V((r * 0.955 * math.cos(a + 0.35), r * 0.955 * math.sin(a + 0.35), h * 0.66))], 0.010, FABRIC, lin("#E0701E", 1.3), 3)


def lemonade(k, c, h=0.14, r=0.033):
    k.lathe([(r * 0.82, 0), (r, h * 0.86)], c, GLASS, LEMON, 7)
    k.lathe([(r * 1.01, h * 0.86), (r * 1.05, h), (0, h * 0.93)], c, GLASS, lin("#E8EFE2"), 7)
    lemon_slice(k, V(c) + V((r * 0.9, 0, h * 1.02)), 0.026, (0, PI / 2, 0.6))
    k.pipe([V(c) + V((0, 0, h * 0.8)), V(c) + V((-r * 0.9, 0.01, h * 1.55))], 0.004, PAINT, RED, 3)


def lemon_slice(k, c, r, rot):
    k.lathe([(r, -0.002), (r * 0.98, 0.003), (r * 0.80, 0.003), (0, 0.0035)], c, FABRIC, LEMON, 8, rot=rot, tints=lambda j: (LEMON, LEMON, (1.0, 0.92, 0.50), LEMON)[j])


def lemon_fruit(k, c, r=0.034, yaw=0.0):
    k.lathe([(0, -r * 1.35), (r * 0.62, -r * 0.9), (r, 0), (r * 0.62, r * 0.9), (0, r * 1.35)], V(c) + V((0, 0, r)), FABRIC, LEMON, 7, rot=(PI / 2, 0, yaw))


def tea_glass(k, c, h=0.085):
    """Slim-waisted tea glass on its saucer."""
    k.lathe([(0.030, 0), (0.048, 0.010), (0, 0.006)], c, PAINT, IVORY, 7)
    b = V(c) + V((0, 0, 0.008))
    k.lathe([(0.021, 0), (0.024, h * 0.18), (0.016, h * 0.52), (0.0235, h)], b, GLASS, TEA, 6)
    k.lathe([(0.0245, h * 0.86), (0.0245, h), (0, h * 0.90)], b, GLASS, lin("#E6E2D8"), 6)


def ayran_mug(k, c, h=0.085, r=0.042):
    """Flared copper cup, the foam low and level with the rim."""
    k.lathe([(r * 0.62, 0), (r * 0.94, h * 0.38), (r * 0.94, h * 0.78), (r * 1.10, h)], c, STEEL, CUP, 8)
    k.lathe([(r * 1.05, h * 0.99), (r * 0.62, h * 1.10), (0, h * 1.13)], c, FABRIC, FOAM, 8)
    k.pipe([V(c) + V((0, r * 0.92 + d, z * h)) for d, z in ((0, 0.80), (0.028, 0.76), (0.028, 0.36), (0, 0.26))], 0.006, STEEL, CUP, 3)


def copper_jug(k, c, h=0.26, yaw=0.0):
    r = h * 0.32
    k.lathe([(r * 0.72, 0), (r, h * 0.20), (r * 0.98, h * 0.42), (r * 0.50, h * 0.74), (r * 0.56, h * 0.94), (r * 0.66, h)], c, BRASS, COPPER, 11)
    k.lathe([(r * 0.60, h * 0.93), (r * 0.40, h * 1.02), (0, h * 1.04)], c, FABRIC, FOAM, 9)
    e = V((math.cos(yaw), math.sin(yaw), 0))
    k.pipe([V(c) + e * r * a + V((0, 0, h * z)) for a, z in ((0.55, 0.90), (1.15, 0.86), (1.30, 0.55), (0.95, 0.30))], 0.009, BRASS, COPPER, 4)


def ayran_fountain(k, c):
    """Copper basin in which the ayran foams: a spout in the middle throws it up."""
    c = V(c)
    k.lathe([(0.115, 0), (0.125, 0.02), (0.085, 0.05), (0.075, 0.13), (0.150, 0.18), (0.172, 0.24), (0.172, 0.33), (0.182, 0.345), (0.160, 0.335)], c, BRASS, COPPER, 14)
    k.lathe([(0.174, 0.255), (0.183, 0.27), (0.174, 0.285)], c, BRASS, GOLD, 14)
    k.lathe([(0.165, 0.310), (0.13, 0.325), (0.10, 0.330)], c, FABRIC, FOAM, 14)
    for q in range(6):                                                  # foam bubbles
        a, d = q * 1.05 + 0.3, 0.125 + 0.014 * (q % 2)
        k.lathe([(0.026 - 0.002 * q, 0), (0.019 - 0.0015 * q, 0.016), (0, 0.024)], c + V((d * math.cos(a), d * math.sin(a), 0.322)), FABRIC, FOAM, 6)
    k.lathe([(0.112, 0.325), (0.106, 0.40), (0.080, 0.462), (0.045, 0.482), (0.020, 0.470)], c, FABRIC, FOAM, 12)
    k.lathe([(0.020, 0.462), (0.024, 0.490), (0, 0.505)], c, BRASS, COPPER, 7)
    k.pipe([c + V((0.07, 0, 0.10)), c + V((0.135, 0, 0.10)), c + V((0.145, 0, 0.065))], 0.010, BRASS, GOLD, 5)
    k.pipe([c + V((0.115, 0, 0.10)), c + V((0.115, 0, 0.135))], 0.006, BRASS, GOLD, 4)


def lemonade_tank(k, c):
    """Drinks dispenser; +x is its front."""
    c = V(c)
    k.lathe([(0.105, 0), (0.115, 0.015), (0.070, 0.035), (0.060, 0.115), (0.124, 0.135), (0.128, 0.15)], c, *CHR, 13)
    k.lathe([(0.122, 0.15), (0.122, 0.41)], c, GLASS, LEMON, 16)
    k.lathe([(0.1225, 0.405), (0.1225, 0.440)], c, GLASS, lin("#E8EFE2"), 16)
    k.lathe([(0.130, 0.438), (0.130, 0.458), (0.075, 0.480), (0, 0.486)], c, *CHR, 13)
    k.lathe([(0.012, 0.48), (0.020, 0.505), (0, 0.512)], c, *CHR, 6)
    for q in range(7):                                                  # slices pressed against the glass, on the front half
        a, z = (q - 3) * 0.44, (0.21, 0.33, 0.25, 0.36, 0.20, 0.31, 0.24)[q]
        lemon_slice(k, c + V((0.1215 * math.cos(a), 0.1215 * math.sin(a), z)), 0.036, (0, PI / 2, a))
    for a, z in ((-0.22, 0.285), (0.66, 0.27), (-1.05, 0.29)):          # mint
        k.poly([c + V((0.1275 * math.cos(a + u), 0.1275 * math.sin(a + u), z + w)) for u, w in ((-0.12, 0), (0.03, 0.022), (0.16, 0.0), (0.03, -0.018))], FABRIC, lin("#3F8F3A", 1.3), (math.cos(a), math.sin(a), 0))
    k.pipe([c + V((0.055, 0, 0.085)), c + V((0.135, 0, 0.085)), c + V((0.145, 0, 0.05))], 0.010, *CHR, 6)
    k.box(c + V((0.125, 0, 0.108)), (0.014, 0.045, 0.012), PAINT, RED, bevel=0)


def velvet(k, side, mid, z0, z1, tie, x, tint, slot=FABRIC, pleats=5, rows=8):
    """One half of a stage curtain in the plane x = const: hangs from side to mid at the top and is gathered to the side at height tie (None: hangs straight)."""
    w, n, R = mid - side, pleats * (4 if tie else 2), []
    for j in range(rows + 1):
        v = j / rows
        z = lerp(z1, z0, v)
        if tie is None:
            g = 1.0
        elif z >= tie:
            g = lerp(0.17, 1.0, ((z - tie) / (z1 - tie)) ** 1.25)
        else:
            g = lerp(0.17, 0.30, ((tie - z) / (tie - z0)) ** 0.7)
        d = 0.030 + 0.030 * (1 - g)
        R.append([V((x + d * (math.sin(2 * PI * pleats * i / n) if tie else (-1) ** i), side + w * g * i / n, z + (0.05 * (i / n) * (1 - g) if tie and z > tie else 0))) for i in range(n + 1)])
    k.sheet_of(R, slot, tint, n=(-1, 0, 0), two=False)


def bar_stool(k, x, y, z, top, seat):
    """Measured by the clip Sit_Bar: the seat ends exactly `top` over z, the soles hang at 39 cm, just over the foot ring."""
    h = top - 0.05
    k.lathe([(0.17, 0), (0.17, 0.02), (0.05, 0.045), (0.028, 0.09), (0.028, h - 0.05)], (x, y, z), *CHR, 8)
    k.pipe([(x + 0.14 * math.cos(q * PI / 4), y + 0.14 * math.sin(q * PI / 4), z + 0.36) for q in range(8)], 0.011, *CHR, 4, closed=True)
    for a, b in ((0.14, 0), (0, 0.14)):
        k.pipe([(x - a, y - b, z + 0.36), (x + a, y + b, z + 0.36)], 0.008, *CHR, 3)
    k.lathe([(0.0, h - 0.06), (0.17, h - 0.06), (0.19, h - 0.03), (0.18, h + 0.025), (0.12, h + 0.046), (0, h + 0.05)], (x, y, z), FABRIC, seat, 10)


def booth(k, w, d, tint, glow):
    """U-shaped seat round a table: opening to -y, back at y = 0, w along x."""
    t2 = shade(tint, 1.25)
    k.box((0, -0.36, 0.09), (w, 0.60, 0.16), VARNISH, BLK, bevel=0.01, skip="z")          # the plinth is only under the seats: the feet stand on the floor
    for s in (-1, 1):
        k.box((s * (w / 2 - 0.23), -(0.66 + d - 0.03) / 2, 0.09), (0.46, d - 0.69, 0.16), VARNISH, BLK, bevel=0.01, skip="zY")
    n = max(2, round(w / 0.55))
    for q in range(n):
        x = (q + 0.5) * w / n - w / 2
        k.cushion((x, -0.42, 0.32), (w / n - 0.012, 0.52, 0.26), tint=shade(tint, k.r.uniform(0.9, 1.15)), seg=3)
        k.cushion((x, -0.12, 0.78), (w / n - 0.012, 0.22, 0.74), tint=t2, seg=3)
    for s in (-1, 1):
        k.cushion((s * (w / 2 - 0.27), -d / 2 - 0.18, 0.32), (0.54, d - 0.55, 0.26), tint=tint, seg=3)
        k.cushion((s * (w / 2 - 0.05), -d / 2 - 0.05, 0.66), (0.17, d - 0.1, 0.52), tint=t2, seg=3)
        k.solid((s * (w / 2 - 0.22), -d / 2, 0.45), (0.46, d, 0.9))
    neon(k, [(-w / 2, -d, 0.16), (-w / 2 + 0.47, -d, 0.16)], glow, 0.012)
    neon(k, [(w / 2 - 0.47, -d, 0.16), (w / 2, -d, 0.16)], glow, 0.012)
    k.solid((0, -0.33, 0.45), (w, 0.66, 0.9))


def club_table(k, x, y, z, r, glow, h=0.62):
    k.lathe([(r * 0.62, 0), (r * 0.62, 0.02), (0.05, 0.05), (0.045, h - 0.05)], (x, y, z), BRASS, SILVER, 14)
    k.lathe([(0.06, h - 0.05), (r, h - 0.05), (r, h), (0, h)], (x, y, z), VARNISH, BLK, 20)
    k.pipe([(x + (r + 0.004) * math.cos(a), y + (r + 0.004) * math.sin(a), z + h - 0.025) for a in [q * PI / 10 for q in range(20)]], 0.014, GLOW, shade(lin(glow), 0.55), 4, closed=True)
    for q in range(2):
        a = q * 2.6 + x
        c = (x + r * 0.58 * math.cos(a), y + r * 0.58 * math.sin(a), z + h)
        (tea_glass, soda_bottle, lemonade)[(q + int(abs(x) * 7)) % 3](k, c)
    k.lathe([(0.05, 0), (0.06, 0.05), (0, 0.02)], (x + 0.03, y, z + h), GLASS, lin(glow), 8)
    k.lathe([(0, 0.02), (0.03, 0.03), (0, 0.06)], (x + 0.03, y, z + h), GLOW, lin("#FFB050"), 6)


def truss(k, a, b, s=0.24, slot=BRASS, tint=SILVER, every=0.42):
    """Square lattice girder from a to b."""
    a, b = V(a), V(b)
    d = (b - a).normalized()
    w = V((0, 0, 1)).cross(d).normalized() * s / 2
    u = V((0, 0, s / 2))
    C = [w + u, -w + u, -w - u, w - u]
    for o in C:
        k.pipe([a + o, b + o], 0.020, slot, tint, 5, caps=True)
    n = max(1, round((b - a).length / every))
    for i in range(n):
        p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
        for m in range(4):
            o, e = C[m], C[(m + 1) % 4]
            k.pipe([p + (o if i % 2 else e), q + (e if i % 2 else o)], 0.010, slot, tint, 3)


def club():
    s = Ship("Club", 1.0)
    h = s.mesh("SM_Boat_StripClub_Hull")
    i = s.mesh("SM_Boat_StripClub_Interior", cull=9000)

    # ------------------------------------------------ hull
    mid = [(0, 0), (2.7, .10), (3.35, .75), (3.60, 1.6), (3.70, 2.3), (3.74, 2.92)]
    st = [(-8.75, [(0, .55), (2.2, .6), (2.95, 1.0), (3.25, 1.6), (3.38, 2.3), (3.42, 2.92)]), (-7.0, [(0, .1), (2.6, .18), (3.25, .8), (3.50, 1.6), (3.60, 2.3), (3.64, 2.92)]), (-3, mid), (0, mid), (3, mid),
          (5.6, [(0, .02), (2.2, .16), (3.0, .85), (3.42, 1.7), (3.62, 2.35), (3.70, 2.96)]), (8.0, [(0, .25), (1.1, .42), (1.95, 1.0), (2.60, 1.8), (2.95, 2.45), (3.14, 3.12)]),
          (9.9, [(0, .75), (.25, .9), (.75, 1.4), (1.30, 2.05), (1.68, 2.65), (1.92, 3.36)]), (11.3, [(0, 1.5), (.03, 1.65), (.06, 1.95), (.09, 2.4), (.13, 2.9), (.18, 3.62)])]
    rows = h.hull(st, [(1.32, PAINT, lin("#7A1F4A", 1.3)), (1.42, PAINT, PEARL), (9, PAINT, PLUM)], cols=5, inside=(0.07, DZ - 0.04, PAINT, PEARL))
    transom(h, st[0][1], -8.75, -1, PAINT, PLUM)
    half = half_at(rows, DZ, 0.03)
    hf = table(half)
    top = [(r[0].x, r[-1].y, r[-1].z) for r in rows]
    ty, tz = table([(a, b) for a, b, c in top]), table([(a, c) for a, b, c in top])
    side = {z: table(half_at(rows, z)) for z in (1.75, 1.9, 2.0, 2.1, 2.2, 2.3, 2.5, 2.6)}
    hy = lambda x, z: side[min(side, key=lambda q: abs(q - z))](x)
    X = [r[0].x for r in rows]
    for sg in (1, -1):
        sweep(h, [(x, sg * (y - 0.04), z) for x, y, z in top], rect(0.16, 0.05), *CHR)
        sweep(h, [(x, sg * (hy(x, 2.6) + 0.02), 2.56) for x in X if x < 10.9], rect(0.06, 0.07), *CHR)
        for z, t, x0, x1 in ((2.46, PINK, -8.7, 10.6), (1.60, CYAN, -8.7, 9.6)):              # neon along the whole ship
            f = table(half_at(rows, z))
            neon(h, [(x, sg * (f(x) + 0.03), z) for x in X if x0 < x < x1], t, 0.024, power=0.6)
        for q in range(4):                                                                     # the swoosh towards the bow
            P = [(lerp(1.0 + q * 0.55, 8.7 - q * 0.25, w / 10), 1.80 + q * 0.09 + 0.36 * (w / 10) ** 2.2) for w in range(11)]
            h.pipe([(x, sg * (hy(x, z) + 0.012), z) for x, z in P], 0.022, BRASS, (lin("#E05AA8", 1.2), lin("#8A5AE0", 1.2), lin("#4AB8E0", 1.2), SILVER)[q], 4, r2=0.010)
        for x in (-7.4, -6.4, -5.4, -4.4):                                                     # portholes
            y = sg * (hy(x, 2.0) + 0.0)
            R = (-sg * PI / 2, 0, 0)
            h.lathe([(0.16, 0.0), (0.21, 0.0), (0.21, 0.04), (0.17, 0.05)], (x, y, 2.05), *CHR, 14, rot=R)
            h.lathe([(0, 0.02), (0.17, 0.02)], (x, y, 2.05), GLOW, shade(lin(PURP), 0.18), 14, rot=R)
        n = V((0.40, sg, 0)).normalized()
        h.text("GECE KUŞU", 0.38, (8.05, sg * (hy(8.05, 2.1) + 0.10), 2.12), V((0, 0, 1)).cross(n), (0, 0, 1), n, 0.02, GLOW, shade(lin(PINK), 0.45), 0.006)
    h.text("GECE KUŞU", 0.42, (-8.77, 0, 2.05), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.02, GLOW, shade(lin(PINK), 0.6), 0.006)
    # ------------------------------------------------ main deck
    h.deck(half, -8.72, 10.95, DZ, DECK, lin("#C49A6C", 1.25), step=0.5)
    h.deck_solid(half, -8.72, 10.6, DZ)
    S0, S1, SW = -3.0, 6.9, 3.45
    out_, in_, fr = (PAINT, PEARL), (FABRIC, lin("#3A2458", 1.5)), (BRASS, SILVER)
    zw = (DZ + 1.05, DZ + 2.25)
    kw = dict(inner=in_, frame=fr, step=0.7)
    TXW, YF = 4.6, 3.02                                                 # the walls draw in towards the bow
    h.wall_panel((S0, SW), (TXW, SW), DZ, CE, 0.10, *out_, doors=[(1.02 - S0, 2.42 - S0, 5.60)], windows=[(0.55, 1.75, *zw), (2.35, 3.55, *zw), (5.75, 7.15, *zw)], **kw)
    h.wall_panel((TXW, SW), (S1, YF), DZ, CE, 0.10, *out_, windows=[(0.22, 0.88, *zw)], **kw)      # the rest is the backstage corner
    h.wall_panel((TXW, -SW), (S0, -SW), DZ, CE, 0.10, *out_, windows=[(0.45, 1.85, *zw), (2.6, 4.0, *zw), (4.7, 5.9, *zw), (6.2, 7.2, *zw)], **kw)
    h.wall_panel((S1, -YF), (TXW, -SW), DZ, CE, 0.10, *out_, windows=[(0.45, 1.85, *zw)], **kw)
    h.wall_panel((S0, -SW), (S0, SW), DZ, CE, 0.10, *out_, doors=[(SW + 1.72, SW + 2.96, DZ + 2.25)], windows=[(0.35, 1.45, *zw)], **kw)
    h.wall_panel((S1, YF), (S1, -YF), DZ, CE, 0.10, *out_, doors=[(YF + 1.75, YF + 2.95, DZ + 2.25)], windows=[(0.35, 1.75, *zw)], **kw)
    # sill of the entrance, the gangplank lies on it; portal with bulbs
    h.box((1.72, 3.49, DZ + 0.22), (1.38, 0.44, 0.46), PAINT, PLUM, bevel=0.03)
    h.solid((1.72, 3.49, DZ + 0.22), (1.38, 0.44, 0.46))
    P = [(0.93, 3.56, DZ + 0.2), (0.93, 3.56, 5.62), (1.10, 3.56, 5.76), (2.34, 3.56, 5.76), (2.51, 3.56, 5.62), (2.51, 3.56, DZ + 0.2)]
    h.pipe(P, 0.075, *CHR, 7)
    neon(h, [(x, 3.65, z) for x, y, z in P], PINK, 0.022, power=0.7)
    # outside: neon round the windows, pillars, stripes
    for x0, x1 in ((-2.45, -1.25), (-0.65, 0.55), (2.75, 4.15)):
        q = 0.10
        neon(h, [(x0 - q, 3.53, zw[0] - q), (x1 + q, 3.53, zw[0] - q), (x1 + q, 3.53, zw[1] + q), (x0 - q, 3.53, zw[1] + q)], CYAN, 0.014, closed=True)
    for x0, x1 in ((2.75, 4.15), (0.6, 2.0), (-1.3, -0.1), (-2.6, -1.6)):
        q = 0.10
        neon(h, [(x0 - q, -3.53, zw[0] - q), (x1 + q, -3.53, zw[0] - q), (x1 + q, -3.53, zw[1] + q), (x0 - q, -3.53, zw[1] + q)], CYAN, 0.014, closed=True)
    for sg in (1, -1):
        for a, b in (((S0, SW), (TXW, SW)), ((TXW, SW), (S1, YF))):
            runs = [(0.0, 1.0)]
            if sg > 0 and a[0] == S0:
                runs = [(0.0, (0.80 - S0) / (TXW - S0)), ((2.64 - S0) / (TXW - S0), 1.0)]
            for r0, r1 in runs:
                p, q = [V((lerp(a[0], b[0], t), sg * (lerp(a[1], b[1], t) + 0.07), 0)) for t in (r0, r1)]
                for z, hh, t in ((DZ + 0.10, 0.10, PLUM), (DZ + 0.62, 0.05, lin("#E05AA8", 1.2)), (DZ + 0.72, 0.03, lin("#8A5AE0", 1.2)), (CE - 0.22, 0.12, PLUM)):
                    sweep(h, [p + V((0, 0, z)), q + V((0, 0, z))], rect(0.03, hh), BRASS if hh < 0.1 else PAINT, t)
    # ------------------------------------------------ upper deck
    U0, U1 = -3.3, 7.9
    uh = [(U0, 3.66), (5.0, 3.66), (6.4, 3.40), (U1, 2.45)]
    h.deck(uh, U0, U1, UZ, DECK, lin("#B98F66", 1.25), thick=0.18, step=0.6, under=(PAINT, NIGHT))
    h.deck_solid(uh, U0, U1 - 0.02, UZ, 0.18, 1.2)
    rim = [(U0, 3.66), (5.0, 3.66), (6.4, 3.40), (U1, 2.45)]
    for sg in (1, -1):
        P = [(x, sg * (y + 0.02), UZ - 0.20) for x, y in rim]
        sweep(h, P, rect(0.06, 0.24), PAINT, PLUM)
        sweep(h, [(x, y + sg * 0.05, z + 0.20) for x, y, z in P], rect(0.05, 0.05), *CHR)
        neon(h, [(x, y + sg * 0.055, z + 0.07) for x, y, z in P], PINK, 0.024, power=0.6)
    h.box((U1 + 0.03, 0, UZ - 0.08), (0.06, 4.9, 0.24), PAINT, PLUM, bevel=0.01)
    neon(h, [(U1 + 0.085, -2.42, UZ - 0.12), (U1 + 0.085, 2.42, UZ - 0.12)], PINK, 0.024, power=0.6)
    h.box((U0 - 0.03, 0, UZ - 0.08), (0.06, 7.3, 0.24), PAINT, PLUM, bevel=0.01)
    rk = dict(post=(0.04, BRASS, SILVER), top=(0.05, BRASS, SILVER), bars=3, bar_r=0.010, every=1.2)
    SY, SWD, RUN = -2.3, 1.2, 4.0
    E = lambda d: [(x, y - d) for x, y in rim]
    h.rail([(U0 + 0.08, 3.56, UZ)] + [(x, y - 0.10, UZ) for x, y in rim[1:3]] + [(U1 - 0.10, 2.38, UZ), (U1 - 0.10, -2.38, UZ)] + [(x, -(y - 0.10), UZ) for x, y in rim[1:3]][::-1] + [(U0 + 0.08, -3.56, UZ), (U0 + 0.08, SY - SWD / 2 - 0.04, UZ)], 1.02, **rk)
    h.rail([(U0 + 0.08, SY + SWD / 2 + 0.04, UZ), (U0 + 0.08, 3.56, UZ)], 1.02, **rk)
    h.stairs((U0 - RUN, SY, DZ), 0, SWD, UZ - DZ, RUN, DECK, lin("#B98F66", 1.25), side=(PAINT, PEARL), rail_kw=rk)
    n = math.ceil((UZ - DZ) / 0.21)
    for q in range(n):                                                  # lit edges of the steps
        x, z = U0 - RUN + RUN / n * q - 0.02, DZ + (UZ - DZ) / n * (q + 1)
        h.box((x, SY, z - 0.03), (0.016, SWD - 0.12, 0.022), GLOW, shade(lin((PINK, PURP, CYAN)[q % 3]), 0.45), bevel=0)
    # rails of the main deck: aft and fore, on the hull's edge
    for sg in (1, -1):
        A = [-8.62, -7.0, -5.0, S0 - 0.02]
        F = [S1, 8.0, 9.0, 9.9, 10.55]
        for Q in (A, F):
            h.rail([(x, sg * (ty(x) - 0.06), tz(x) + 0.03) for x in Q], 0.88, col=False, **rk)
            for a, b in zip(Q, Q[1:]):
                p, q = V((a, sg * (hf(a) - 0.05), 0)), V((b, sg * (hf(b) - 0.05), 0))
                h.solid(((a + b) / 2, (p.y + q.y) / 2, DZ + 0.58), ((q - p).length + 0.05, 0.14, 1.16), math.atan2(q.y - p.y, b - a))
        h.solid((S0 + 0.3, sg * 3.6, DZ + 0.9), (0.7, 0.3, 1.8))         # nobody walks along the narrow edge outside the saloon
        h.solid((S1 - 0.25, sg * (YF + 0.30), DZ + 0.9), (0.5, 0.45, 1.8))
    y = ty(-8.62) - 0.06
    h.rail([(-8.62, -y, tz(-8.62) + 0.03), (-8.62, y, tz(-8.62) + 0.03)], 0.88, col=False, **rk)
    h.solid((-8.66, 0, DZ + 0.58), (0.14, 2 * y, 1.16))
    y = ty(10.55) - 0.06
    h.rail([(10.55, -y, tz(10.55) + 0.03), (10.55, y, tz(10.55) + 0.03)], 0.88, col=False, **rk)
    h.solid((10.5, 0, DZ + 0.6), (0.14, 2 * y + 0.1, 1.2))
    # ------------------------------------------------ wheelhouse with raked front
    W0, W1_, WY, WT = 3.9, 6.4, 1.5, UZ + 2.42
    zz = (UZ + 0.95, UZ + 2.0)
    kw = dict(inner=(PAINT, lin("#8A7AA8", 1.4)), frame=(BRASS, SILVER), step=0.7)
    h.wall_panel((W0, WY), (W1_, WY), UZ, WT, 0.08, PAINT, PEARL, windows=[(0.4, 2.1, *zz)], **kw)
    h.wall_panel((W1_, -WY), (W0, -WY), UZ, WT, 0.08, PAINT, PEARL, windows=[(0.4, 2.1, *zz)], **kw)
    h.wall_panel((W1_, WY), (W1_, -WY), UZ, WT, 0.08, PAINT, PEARL, windows=[(0.22, 1.42, *zz), (1.58, 2.78, *zz)], **kw)
    h.wall_panel((W0, -WY), (W0, WY), UZ, WT, 0.08, PAINT, PEARL, doors=[(0.88, 2.12, UZ + 2.18)], **kw)
    RF = [(W0 - 0.35, -1.75), (W1_ + 0.25, -1.65), (W1_ + 0.65, -1.0), (W1_ + 0.65, 1.0), (W1_ + 0.25, 1.65), (W0 - 0.35, 1.75)]
    h.poly([(x, y, WT + 0.16) for x, y in RF], PAINT, PLUM, (0, 0, 1))
    h.poly([(x, y, WT) for x, y in RF], PAINT, NIGHT, (0, 0, -1))
    sweep(h, [(x, y, WT) for x, y in RF], rect(0.05, 0.16), PAINT, PLUM, closed=True)
    neon(h, [(x * 1.0 + (0.035 if x > 5 else -0.035), y * 1.02, WT + 0.08) for x, y in RF], CYAN, 0.020, closed=True, power=0.6)
    # ------------------------------------------------ hard top over the upper lounge, truss legs
    T0, T1, TY, TZ = -2.9, 2.6, 3.0, UZ + 2.42
    h.box(((T0 + T1) / 2, 0, TZ + 0.08), (T1 - T0, 2 * TY, 0.16), PAINT, PEARL, bevel=0.05)
    h.box(((T0 + T1) / 2, 0, TZ - 0.012), (T1 - T0 - 0.4, 2 * TY - 0.4, 0.02), PAINT, NIGHT, bevel=0)
    for x in (T0 + 0.18, T1 - 0.18):
        for sg in (1, -1):
            for dx, dy in ((-0.08, -0.08), (0.08, -0.08), (0, 0.08)):
                h.pipe([(x + dx, sg * (TY - 0.05) + dy, UZ), (x + dx, sg * (TY - 0.05) + dy, TZ)], 0.022, *CHR, 5)
            for q in range(7):
                z0, z1 = UZ + 0.05 + q * 0.335, UZ + 0.05 + (q + 1) * 0.335
                o = [(-0.08, -0.08), (0.08, -0.08), (0, 0.08)]
                for m in range(3):
                    a, b = o[m], o[(m + 1) % 3]
                    h.pipe([(x + a[0], sg * (TY - 0.05) + a[1], z0), (x + b[0], sg * (TY - 0.05) + b[1], z1)], 0.009, *CHR, 3)
            h.solid((x, sg * (TY - 0.05), UZ + 1.2), (0.24, 0.24, 2.4))
    B = [(T0, -TY), (T1, -TY), (T1, TY), (T0, TY)]
    neon(h, [(x * 1.0 + (0.03 if x > 0 else -0.03), y * 1.01, TZ + 0.08) for x, y in B], PURP, 0.026, closed=True, power=0.7)
    for t, q in ((PINK, 0.55), (CYAN, 1.05), (PURP, 1.55)):              # neon rings under the roof
        neon(i, [((T0 + T1) / 2 + (2.75 - q) * math.cos(a), (TY - q) * math.sin(a), TZ - 0.045) for a in [w * PI / 14 for w in range(28)]], t, 0.018, closed=True, seg=4)
    # sign on the roof, read from both sides
    for sg in (1, -1):
        h.box((-0.15, sg * 0.06, TZ + 0.86), (4.7, 0.12, 1.25), PAINT, BLK, bevel=0.03)
        h.text("DİSKO", 1.02, (-0.15, sg * 0.13, TZ + 0.80), (-sg, 0, 0), (0, 0, 1), (0, sg, 0), 0.05, GLOW, shade(lin(PINK), 0.75), 0.015)
        neon(h, [(-2.42, sg * 0.14, TZ + 0.30), (2.12, sg * 0.14, TZ + 0.30), (2.12, sg * 0.14, TZ + 1.42), (-2.42, sg * 0.14, TZ + 1.42)], CYAN, 0.022, closed=True)
        neon_sign(h, "star", (-3.05 + 5.9 * (sg < 0), sg * 0.08, TZ + 1.0), (0, sg), 1.35)
        for x in (-2.38, 2.08):
            h.pipe([(x, sg * 0.9, TZ + 0.1), (x, sg * 0.1, TZ + 1.2)], 0.025, *CHR, 5)
    h.pipe([(5.1, 0, WT + 0.16), (4.8, 0, WT + 1.9)], 0.05, *CHR, 7, r2=0.03)
    h.lathe([(0.30, 0), (0.33, 0.08), (0.28, 0.20), (0, 0.24)], (4.95, 0, WT + 1.0), PAINT, PEARL, 14)
    h.ball((4.79, 0, WT + 1.96), 0.06, GLOW, lin("#FFE0C0"), 8)
    for sg in (1, -1):
        h.pipe([(4.4, sg * 1.2, WT + 0.16), (4.2, sg * 1.25, WT + 1.6)], 0.012, STEEL, BLK, 4, r2=0.005)

    # ================================================ saloon: floor, stage
    F = DZ + 0.004
    pal = [lin(q) for q in (PINK, CYAN, PURP, YEL, LIME, ORNG, "#3060FF")]
    N0, N1, NY, ce = 0.0, 4.8, 1.95, 0.6
    nx, ny = round((N1 - N0) / ce), round(2 * NY / 0.65)
    cy = 2 * NY / ny
    for a in range(nx):                                                 # dance floor of lit tiles
        for b in range(ny):
            x, y = N0 + (a + 0.5) * ce, -NY + (b + 0.5) * cy
            if math.hypot(x - 2.55, y) < 1.12:
                continue
            k_ = h.r.uniform(0.05, 0.16)
            t = shade(pal[(a * 3 + b * 5 + h.r.randint(0, 1)) % 7], k_)
            h.grid((x - ce / 2 + 0.02, y - cy / 2 + 0.02, F + 0.006), (ce - 0.04, 0, 0), (0, cy - 0.04, 0), GLOW, t, (0, 0, 1), 1)
    h.box(((N0 + N1) / 2, 0, F), (N1 - N0 + 0.12, 2 * NY + 0.12, 0.010), VARNISH, BLK, bevel=0, skip="z")
    neon(h, [(N0 - 0.08, -NY - 0.08, F + 0.006), (N1 + 0.08, -NY - 0.08, F + 0.006), (N1 + 0.08, NY + 0.08, F + 0.006), (N0 - 0.08, NY + 0.08, F + 0.006)], CYAN, 0.012, closed=True, seg=4)
    for x0, x1, y0, y1 in ((S0 + 0.05, N0 - 0.12, -3.4, 3.4), (N0 - 0.12, TXW, NY + 0.12, 3.4), (N0 - 0.12, TXW, -3.4, -NY - 0.12), (N1 + 0.12, S1 - 0.05, -3.0, 3.0)):      # carpet round it
        h.grid((x0, y0, F), (x1 - x0, 0, 0), (0, y1 - y0, 0), FABRIC, lin("#4A2C70", 1.4), (0, 0, 1), 0.6)
    pc = (2.55, 0, DZ)
    h.lathe([(1.35, 0), (1.35, 0.05), (1.30, 0.07), (1.30, 0.25), (1.35, 0.27), (1.35, 0.33), (0, 0.33)], pc, VARNISH, BLK, 36)
    h.lathe([(1.352, 0.262), (1.385, 0.272), (1.392, 0.30), (1.385, 0.330), (1.352, 0.338), (1.20, 0.334)], pc, BRASS, GOLD, 40)
    for r_, tt in ((1.08, PURP), (0.72, PINK)):
        P = [(pc[0] + r_ * math.cos(a), r_ * math.sin(a), DZ + 0.330) for a in [w * PI / 16 for w in range(32)]]
        neon(h, P, tt, 0.012, closed=True, seg=4)
    star = lambda r0, r1, z: [(pc[0] + (r0 if q % 2 == 0 else r1) * math.cos(PI + q * PI / 5), (r0 if q % 2 == 0 else r1) * math.sin(PI + q * PI / 5), DZ + z) for q in range(10)]
    for r0, r1, z, tt in ((0.66, 0.27, 0.334, GOLD), (0.54, 0.22, 0.337, lin("#8A1F5A", 1.3))):
        P = star(r0, r1, z)
        for q in range(10):
            h.poly([(pc[0], 0, DZ + z), P[q], P[(q + 1) % 10]], BRASS if tt is GOLD else VARNISH, tt, (0, 0, 1))
    # the way to the curtain: two lit steps on the podium's edge
    SA = math.radians(39.0)
    ca, sa = math.cos(SA), math.sin(SA)
    SR = Matrix.Rotation(SA, 3, "Z")
    gap = 0.36                                                          # half the angle the steps take from the podium's edge
    ring = lambda r, z, m=34: [(pc[0] + r * math.cos(a), r * math.sin(a), DZ + z) for a in [SA + gap + (2 * PI - 2 * gap) * w / m for w in range(m + 1)]]
    neon(h, ring(1.325, 0.16), PINK, 0.030, power=0.7)
    bulb_row(h, ring(1.395, 0.301), every=0.20, r=0.024, tints=["#FFE8C0", "#FFB860"])
    for q, (r0, r1, z) in enumerate(((1.28, 1.60, 0.22), (1.58, 1.86, 0.11))):
        h.box((pc[0] + (r0 + r1) / 2 * ca, (r0 + r1) / 2 * sa, DZ + z / 2), (r1 - r0, 0.86, z), VARNISH, BLK, rot=SR, bevel=0.012, skip="z")
        h.box((pc[0] + (r1 - 0.02) * ca, (r1 - 0.02) * sa, DZ + z + 0.002), (0.05, 0.87, 0.016), BRASS, GOLD, rot=SR, bevel=0.004)
        h.box((pc[0] + (r1 + 0.004) * ca, (r1 + 0.004) * sa, DZ + z - 0.045), (0.010, 0.78, 0.022), GLOW, shade(lin("#FFD890"), 0.55), rot=SR, bevel=0)
        h.solid((pc[0] + (r0 + r1) / 2 * ca, (r0 + r1) / 2 * sa, DZ + z / 2), (r1 - r0, 0.86, z), SA)
    for a in (150, 180, 210):                                           # shell footlights on the bar's side
        w = math.radians(a)
        c, N = V((pc[0] + 1.23 * math.cos(w), 1.23 * math.sin(w), DZ + 0.336)), V((math.cos(w), math.sin(w), 0))
        e = V((-N.y, N.x, 0))
        h.sheet_of([[c + N * (0.055 - 0.05 * u) + e * 0.075 * u * math.cos(PI * q / 6) + V((0, 0, 0.085 * u * math.sin(PI * q / 6))) for q in range(7)] for u in (0.02, 0.6, 1.0)], BRASS, GOLD, n=N, two=True)
        h.box(c - N * 0.012 + V((0, 0, 0.018)), (0.04, 0.07, 0.03), GLOW, shade(lin("#FFE0A0"), 0.9), rot=(0, 0, w), bevel=0)
    for yaw in (0, 30, 60):
        h.solid((pc[0], 0, DZ + 0.165), (1.35 * 2 * 0.966, 1.35 * 2 * 0.259 * 1.95, 0.33), math.radians(yaw))
        h.solid((pc[0], 0, DZ + 0.165), (1.35 * 2 * 0.966, 1.35 * 2 * 0.259 * 1.95, 0.33), math.radians(yaw + 90))

    # ================================================ truss with lamps, hook for the ball
    ZT = 5.78
    for y in (-1.7, 1.7):
        truss(i, (0.2, y, ZT), (4.9, y, ZT))
    for x in (0.45, 2.55, 4.65):
        truss(i, (x, -1.58, ZT), (x, 1.58, ZT))
    truss(i, (0.57, 0, ZT + 0.07), (2.43, 0, ZT + 0.07), 0.14)
    i.box((1.15, 0, ZT + 0.07), (0.16, 0.22, 0.05), STEEL, BLK, bevel=0.01)
    i.pipe([(1.15, 0, CE - 0.01), (1.15, 0, ZT - 0.02)], 0.022, BRASS, SILVER, 8, caps=True)
    i.lathe([(0.045, -0.02), (0.05, 0.0), (0.03, 0.03), (0, 0.03)], (1.15, 0, ZT - 0.03), BRASS, SILVER, 10)
    spots = []
    for q, (x, y, ax, ay, az) in enumerate(((0.9, 1.7, 2.55, 0, 1.35), (3.6, 1.7, 2.0, 0.3, 0), (0.9, -1.7, 2.55, 0, 1.35), (3.6, -1.7, 1.4, 0.2, 0), (4.65, 0.8, 2.55, 0, 1.35), (0.45, -0.8, -0.8, 0.0, 0))):
        moving_head(i, (x, y, ZT - 0.13), (ax, ay, DZ + az), (PINK, CYAN, "#FFE6B0", PURP, CYAN, ORNG)[q])
        if az:                                                          # the lens, a hand's breadth before it
            o, g = V((x, y, ZT - 0.37)), V((ax, ay, DZ + az))
            spots.append((o + (g - o).normalized() * 0.20, g))
    for q in range(6):                                                  # coloured tubes on the ceiling
        x = -2.4 + q * 0.42
        neon(i, [(x, -3.2, CE - 0.04), (x, 3.2, CE - 0.04)], (PURP, PINK, CYAN)[q % 3], 0.014)
    for x in (5.35, 5.85, 6.35):
        neon(i, [(x, -2.8, CE - 0.04), (x, 2.8 if x < 5.5 else 1.90, CE - 0.04)], (CYAN, PINK, PURP)[round(x * 2) % 3], 0.014)
    for sg in (1, -1):                                                  # tubes along the walls, top and bottom
        for z, t in ((CE - 0.14, PINK), (DZ + 0.12, PURP)):
            if sg > 0 and z < 4:
                neon(i, [(S0 + 0.1, 3.36, z), (0.92, 3.36, z)], t, 0.016)
                neon(i, [(2.52, 3.36, z), (TXW, 3.36, z), (5.56, 3.19, z)], t, 0.016)
            elif sg > 0:
                neon(i, [(S0 + 0.1, 3.36, z), (TXW, 3.36, z), (5.56, 3.19, z)], t, 0.016)
            else:
                neon(i, [(S0 + 0.1, sg * 3.36, z), (TXW, sg * 3.36, z), (S1 - 0.1, sg * (YF - 0.09), z)], t, 0.016)

    # ================================================ bar
    with at(i, -1.15, 0, DZ, 90):                                       # its front looks to +x; depth 0.70 -> x -1.85..-1.15
        L = 2.56
        i.box((0, 0.33, 0.46), (L, 0.60, 0.92), VARNISH, BLK, bevel=0.02, skip="z")
        for q in range(8):                                              # padded front
            i.cushion((-L / 2 + (q + 0.5) * L / 8, 0.03, 0.50), (L / 8 - 0.01, 0.10, 0.62), tint=shade(lin("#8A2A9C", 1.4), i.r.uniform(0.85, 1.15)), seg=3)
        neon(i, [(-L / 2, -0.03, 0.12), (L / 2, -0.03, 0.12)], PINK, 0.022, power=0.7)
        neon(i, [(-L / 2, -0.03, 0.87), (L / 2, -0.03, 0.87)], CYAN, 0.022, power=0.7)
        i.box((0, 0.34, 0.945), (L + 0.08, 0.72, 0.05), VARNISH, lin("#3A2050", 1.4), bevel=0.016)
        i.pipe([(-L / 2, -0.09, 0.22), (L / 2, -0.09, 0.22)], 0.022, *CHR, 7, caps=True)
        T = 0.97                                                        # the counter; guests look along +y here, x = the ship's y
        for q, x in enumerate(DRINK_Y):                                 # the four drinks for sale stand on these mats, each with its name
            i.lathe([(0.066, T), (0.066, T + 0.006), (0.056, T + 0.007), (0, T + 0.006)], (x, 0.18, 0), BRASS, GOLD, 16)
            i.box((x, 0.045, T + 0.026), (0.21 if q > 0 else 0.15, 0.010, 0.056), GLOW, shade(NIGHT, 0.5), rot=(-0.30, 0, 0), bevel=0)  # the paint has scratches, they ran through the names
            i.text(DRINKS[q][1], 0.036, (x, 0.038, T + 0.027), (1, 0, 0), (0, 0.2955, 0.9553), (0, -0.9553, 0.2955), 0.002, GLOW, shade(lin(DRINKS[q][2]), 0.75), 0.0)
        with at(i, 0.74, 0.50, T, -90):
            ayran_fountain(i, (0, 0, 0))
        with at(i, -0.74, 0.50, T, -90):
            lemonade_tank(i, (0, 0, 0))
        salgam_jar(i, (-1.08, 0.46, T), 0.30, 0.095)                    # the big jar on the counter
        for q, (x, y) in enumerate(((-1.02, 0.63), (-0.94, 0.645), (-0.98, 0.56))):
            lemon_fruit(i, (x + 0.02, y - 0.02, T), 0.033, q * 1.1)
        i.box((1.10, 0.47, T + 0.008), (0.24, 0.30, 0.014), BRASS, SILVER, bevel=0)                                    # tray of tea
        for x, y in ((1.05, 0.40), (1.15, 0.42), (1.05, 0.53), (1.15, 0.55)):
            tea_glass(i, (x, y, T + 0.015))
        i.solid((0, 0.35, 0.48), (L, 0.70, 0.97))
        for sg in (1, -1):                                              # its short sides, a flap closes the way to the bar man
            i.box((sg * (L / 2 - 0.03), 1.10, 0.46), (0.06, 0.86, 0.92), VARNISH, BLK, bevel=0.01)
            i.box((sg * (L / 2 - 0.05), 1.10, 0.945), (0.20, 0.90, 0.05), VARNISH, lin("#3A2050", 1.4), bevel=0.012)
            i.solid((sg * (L / 2 - 0.05), 1.15, 0.5), (0.16, 0.95, 1.0))
        # back bar: mirror, lit glass shelves
        i.box((0, 1.64, 0.45), (2.9, 0.28, 0.90), VARNISH, BLK, bevel=0.012)
        i.box((0, 1.63, 0.92), (3.0, 0.32, 0.04), VARNISH, lin("#3A2050", 1.4), bevel=0.01)
        i.box((0, 1.775, 1.86), (2.9, 0.02, 1.80), GLASS, lin("#9A80D0"), bevel=0)
        for q, z in enumerate((1.22, 1.62, 2.02, 2.42)):
            i.box((0, 1.68, z), (2.8, 0.22, 0.02), GLASS, lin("#E0F0FF"), bevel=0)
            neon(i, [(-1.4, 1.575, z), (1.4, 1.575, z)], (PINK, CYAN, PURP, YEL)[q], 0.010, seg=4)
        z = 1.232                                                       # the lowest shelf: soda, then turnip juice, then lemonade and ayran
        for q in range(18):
            soda_bottle(i, (-1.32 + q * 0.155, 1.68 + 0.02 * (q % 2), z), i.r.uniform(0.215, 0.225), 0.036)
        z = 1.632
        for q in range(8):
            salgam_jar(i, (-1.29 + q * 0.17, 1.68, z), 0.21, 0.068)
        for q, tall in enumerate([i.r.uniform(0.165, 0.175) for _ in range(9)][:8]):
            salgam_bottle(i, (0.17 + q * 0.160, 1.68 + 0.02 * (q % 2), z), tall, 0.052)
        z = 2.032
        for q in range(4):
            copper_jug(i, (-1.24 + q * 0.23, 1.68, z), 0.27, PI if q < 2 else 0)
        for q in range(6):
            ayran_mug(i, (-0.36 + q * 0.105, 1.66 + 0.02 * (q % 2), z))
        for q in range(6):                                              # lemonade in lidded jars
            lemonade_jar(i, (0.40 + q * 0.172, 1.68, z), 0.20, 0.064, (-1) ** q * 0.8)
        for q in range(9):                                              # a pyramid of lemons beside the till
            lemon_fruit(i, (-1.12 + 0.075 * (q % 3) + 0.03 * (q // 6), 1.60 + 0.06 * ((q // 3) % 2), 0.942 + 0.055 * (q // 6)), 0.034, q * 0.8)
        for q in range(5):
            tea_glass(i, (0.62 + 0.11 * (q % 3) + 0.05 * (q // 3), 1.57 + 0.10 * (q // 3), 0.942))
        for x in (-1.45, 1.45):
            i.box((x, 1.64, 1.45), (0.10, 0.28, 2.9), VARNISH, BLK, bevel=0.015)
            neon(i, [(x, 1.48, 0.1), (x, 1.48, 2.85)], PINK, 0.020, power=0.7)
        i.box((0, 1.64, 2.82), (2.9, 0.28, 0.30), VARNISH, BLK, bevel=0.015)
        i.text("MEŞRUBAT", 0.24, (0, 1.49, 2.80), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0.02, GLOW, shade(lin(YEL), 0.8), 0.008)
        i.solid((0, 1.65, 1.45), (3.0, 0.32, 2.9))
        for x in (-0.95, 0.95):
            bar_stool(i, x, -0.52, 0, 0.72 + RUG, lin("#C02A7A", 1.3))
    # ================================================ booths, tables, neon pictures
    with at(i, -0.12, 3.38, DZ, 0):
        sofa(i, 1.72, lin("#5A2A8C", 1.5), BLK, 0.72)
    with at(i, -0.12, -3.38, DZ, 180):
        booth(i, 1.72, 1.35, lin("#A0246A", 1.4), CYAN)
    club_table(i, -0.12, -2.42, DZ, 0.30, PINK, 0.66)
    i.solid((-0.12, -2.42, DZ + 0.3), (0.42, 0.42, 0.6))
    with at(i, 3.75, 3.38, DZ, 0):
        sofa(i, 1.45, lin("#1F7A8C", 1.4), BLK, 0.72)
    with at(i, 2.0, -3.38, DZ, 180):
        sofa(i, 1.8, lin("#5A2A8C", 1.5), BLK, 0.72)
    with at(i, 4.0, -3.38, DZ, 180):
        sofa(i, 1.45, lin("#1F7A8C", 1.4), BLK, 0.72)
    WN = CE - 0.62
    neon_sign(i, "soda", (-2.15, 3.39, WN - 0.02), (0, -1), 0.8)
    neon_sign(i, "note", (-0.1, 3.39, WN), (0, -1), 0.9)
    neon_sign(i, "shades", (3.45, 3.39, WN), (0, -1), 1.0)
    neon_sign(i, "bolt", (-0.9, -3.39, WN), (0, 1), 0.9)
    neon_sign(i, "palm", (1.3, -3.39, WN), (0, 1), 0.95)
    neon_sign(i, "lemon", (3.45, -3.39, WN), (0, 1), 0.85)
    # ================================================ DJ booth on +x, screen of light behind him
    with at(i, 5.35, 0, DZ, 180):                                       # local +x looks to the dancers
        i.box((0, 0, 0.55), (0.5, 2.1, 1.10), VARNISH, BLK, bevel=0.04)
        for q in range(16):                                             # equaliser
            hh = 0.12 + 0.62 * abs(math.sin(q * 1.3) * math.cos(q * 0.45))
            for z in range(int(hh / 0.09) + 1):
                i.box((0.256, -0.93 + q * 0.124, 0.20 + z * 0.09), (0.012, 0.095, 0.065), GLOW, shade(lin((LIME, LIME, LIME, YEL, YEL, ORNG, PINK, PINK, PINK)[min(z, 8)]), 0.5), bevel=0, skip="xz")
        neon(i, [(0.27, -1.05, 0.08), (0.27, 1.05, 0.08), (0.27, 1.05, 1.06), (0.27, -1.05, 1.06)], PINK, 0.018, closed=True, power=0.7)
        i.box((-0.18, 0, 1.12), (0.75, 2.2, 0.05), VARNISH, lin("#3A2050", 1.4), bevel=0.012)
        for sg in (1, -1):                                              # two turntables
            i.box((-0.20, sg * 0.62, 1.185), (0.42, 0.50, 0.09), *CHR, bevel=0.012)
            i.lathe([(0.19, 0), (0.19, 0.015), (0, 0.017)], (-0.20, sg * 0.64, 1.23), FABRIC, BLK, 20)
            i.lathe([(0.065, 0.018), (0, 0.019)], (-0.20, sg * 0.64, 1.23), FABRIC, lin((PINK, YEL)[sg > 0]), 12)
            i.pipe([(-0.05, sg * 0.42, 1.27), (-0.22, sg * 0.45, 1.26), (-0.27, sg * 0.52, 1.25)], 0.007, *CHR, 4)
        i.box((-0.20, 0, 1.19), (0.40, 0.52, 0.10), VARNISH, BLK, bevel=0.01)
        for q in range(5):
            for w in range(4):
                i.box((-0.33 + w * 0.085, -0.19 + q * 0.095, 1.245), (0.03, 0.03, 0.015), GLOW, shade(lin(NEON[(q + w * 2) % 6]), 0.4), bevel=0, skip="z")
        P = [(-0.45, 0.08 + 0.10 * math.cos(a), 1.32 + 0.10 * math.sin(a)) for a in [w * PI / 8 for w in range(9)]]
        i.pipe(P, 0.012, VARNISH, BLK, 5)
        for sg in (1, -1):
            i.lathe([(0, -0.02), (0.045, -0.02), (0.045, 0.02), (0, 0.02)], (-0.45, 0.08 + sg * 0.10, 1.31), FABRIC, lin(PINK), 9, rot=(PI / 2, 0, 0))
        i.solid((-0.12, 0, 0.58), (0.75, 2.2, 1.16))
    for a in range(5):                                                  # wall of light panels
        for b in range(14):
            v = 0.5 + 0.5 * math.sin(b * 0.9 + a * 0.7)
            i.box((6.83, -1.62 + b * 0.25, DZ + 1.05 + a * 0.34), (0.03, 0.225, 0.31), GLOW, shade(lin((PURP, PINK, CYAN)[(a + b // 2) % 3]), 0.04 + 0.22 * v), bevel=0, skip="XZ") if -1.7 + b * 0.25 < 1.3 else None
    i.box((6.84, -0.12, DZ + 1.75), (0.02, 3.2, 1.85), VARNISH, BLK, bevel=0)
    i.text("DANS!", 0.36, (6.80, -0.12, CE - 0.36), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.02, GLOW, shade(lin(YEL), 0.8), 0.010)
    speaker(i, 5.45, 1.62, DZ, 180, 0.66, 1.55)
    speaker(i, 5.45, 1.62, DZ + 1.55, 180, 0.60, 0.80, False)
    speaker(i, 5.45, -1.42, DZ, 180, 0.5, 1.55)
    speaker(i, 5.45, -1.42, DZ + 1.55, 180, 0.48, 0.80, False)
    speaker(i, -2.6, -3.0, DZ, 40, 0.6, 1.4)
    i.box((-2.72, -2.15, DZ + 0.55), (0.42, 0.85, 1.1), VARNISH, BLK, bevel=0.02)                                    # cloakroom rail and record chest
    for q in range(12):
        i.box((-2.72, -2.50 + q * 0.062, DZ + 1.20), (0.30, 0.012, 0.31), FABRIC, i.r.choice([lin(w) for w in NEON] + [IVORY, BLK]), rot=(i.r.uniform(-0.08, 0.08), 0, 0), bevel=0)
    i.solid((-2.72, -2.15, DZ + 0.6), (0.42, 0.85, 1.2))

    # ================================================ backstage corner: tied velvet in front, a dark curtain behind it
    KX, KY0, KY1, KZ = 5.60, 1.95, 3.215, DZ + 2.38
    km = (KY0 + KY1) / 2
    RUBY, RUBY2 = lin("#A0123A", 1.35), lin("#C22A50", 1.35)
    i.box((KX + 0.62, KY0 + 0.02, (DZ + CE) / 2), (1.28, 0.04, CE - DZ), FABRIC, lin("#3A2458", 1.5), bevel=0, skip="zZ")                              # the side towards the DJ
    i.box((KX, km, (KZ + CE) / 2), (0.08, KY1 - KY0 + 0.02, CE - KZ), VARNISH, BLK, bevel=0, skip="Z")
    for z in (KZ + 0.02, CE - 0.03):
        i.box((KX - 0.045, km, z), (0.03, KY1 - KY0 + 0.02, 0.045), BRASS, GOLD, bevel=0.008)
    for y in (KY0 + 0.035, KY1 - 0.045):
        i.box((KX - 0.01, y, (DZ + KZ) / 2), (0.10, 0.07, KZ - DZ), VARNISH, BLK, bevel=0.012, skip="zZ")
        i.pipe([(KX - 0.066, y, DZ + 0.02), (KX - 0.066, y, KZ)], 0.010, BRASS, GOLD, 5)
    for sd, y in ((1, KY0 + 0.05), (-1, KY1 - 0.06)):
        velvet(i, y, km + sd * 0.01, DZ + 0.015, KZ + 0.02, DZ + 1.12, KX + 0.075, RUBY)
        velvet(i, y - sd * 0.03, km - sd * 0.45, DZ + 0.01, KZ + 0.02, None, KX + 0.30, lin("#2A1238", 1.4), pleats=2, rows=2)          # 90 cm between the two wings: the dancer's way
        i.pipe([(KX + 0.075 - 0.095 * math.sin(PI * q / 6), y + sd * (0.115 - 0.115 * math.cos(PI * q / 6)), DZ + 1.13 - 0.05 * math.sin(PI * q / 6)) for q in range(7)], 0.014, FABRIC, GOLD, 6)
        i.lathe([(0.012, 0), (0.030, -0.03), (0.034, -0.16), (0, -0.165)], (KX - 0.03, y + sd * 0.12, DZ + 1.07), FABRIC, GOLD, 7)
    dark, y0, y1, zc = lin("#07050A"), KY0 + 0.045, KY1 - 0.01, KZ + 0.03                    # behind the way: black on all sides
    velvet(i, y0, y1, DZ + 0.006, zc, None, 6.76, dark, pleats=4, rows=1)
    for a, b, n in (((KX + 0.32, y0), (6.80, y0), (0, 1, 0)), ((KX + 0.32, y1), (6.80, y1), (0, -1, 0))):
        i.sheet_of([[V((*a, z)), V((*b, z))] for z in (DZ + 0.006, zc)], FABRIC, dark, n=n)
    for z, n in ((DZ + 0.006, (0, 0, 1)), (zc, (0, 0, -1))):
        i.sheet_of([[V((x, y0, z)), V((x, y1, z))] for x in (KX + 0.32 if n[2] > 0 else KX + 0.03, 6.80)], FABRIC, dark, n=n)
    n = 4                                                               # swags above, with a gold edge
    for q in range(n):
        y0, y1 = lerp(KY0 + 0.03, KY1 - 0.03, q / n), lerp(KY0 + 0.03, KY1 - 0.03, (q + 1) / n)
        low = lambda u, v: V((KX - 0.05 - 0.05 * math.sin(PI * v) * math.sin(PI * u) - 0.008 * (v > 0.9), lerp(y0, y1, u), KZ + 0.03 - v * (0.11 + 0.15 * math.sin(PI * u))))
        i.sheet_of([[low(u / 6, v / 3) for u in range(7)] for v in range(4)], FABRIC, RUBY2 if q % 2 else RUBY, n=(-1, 0, 0), two=False)
        i.pipe([low(u / 6, 1.0) for u in range(7)], 0.013, FABRIC, GOLD, 3)
        i.lathe([(0.010, 0), (0.024, -0.02), (0.026, -0.09), (0, -0.095)], (KX - 0.06, y0, KZ - 0.07), FABRIC, GOLD, 6)
    neon_sign(i, "star", (KX - 0.042, km, (KZ + CE) / 2 + 0.01), (-1, 0), 0.72)
    P = [(KX - 0.07, KY0 + 0.035, DZ + 0.12), (KX - 0.07, KY0 + 0.035, KZ + 0.075), (KX - 0.07, KY1 - 0.045, KZ + 0.075), (KX - 0.07, KY1 - 0.045, DZ + 0.12)]
    bulb_row(i, P, every=0.19, r=0.022, tints=["#FFE8C0", "#FFB860"])
    i.solid(((KX + 6.88) / 2, (KY0 + 3.3) / 2, (DZ + CE) / 2), (6.88 - KX, 3.3 - KY0, CE - DZ))          # nobody but the dancers gets in, so nobody gets stuck

    # ================================================ aft deck: curved seat, table, crates of drinks
    AX = -8.45
    with at(i, AX, 1.25, DZ, 90):
        sofa(i, 3.4, lin("#C02A7A", 1.3), BLK, 0.74)
    with at(i, -7.05, 3.40, DZ, 0):
        sofa(i, 1.25, lin("#C02A7A", 1.3), BLK, 0.72)
    club_table(i, -6.98, 1.10, DZ, 0.42, YEL, 0.5)
    i.solid((-6.98, 1.10, DZ + 0.28), (0.66, 0.66, 0.56))
    plant(i, -3.88, 1.12, DZ, 1.6, pot=lin("#C02A7A", 1.3))                 # its leaves stay clear of the bar behind the wall
    plant(i, -8.3, -2.95, DZ, 1.3, pot=lin("#1F7A8C", 1.4))
    h.text("GİRİŞ", 0.22, (S0 - 0.07, 2.34, DZ + 2.52), (0, -1, 0), (0, 0, 1), (-1, 0, 0), 0.02, GLOW, shade(lin(CYAN), 0.7), 0.006)
    neon(h, [(S0 - 0.09, 1.60, DZ + 0.05), (S0 - 0.09, 1.60, DZ + 2.36), (S0 - 0.09, 3.08, DZ + 2.36), (S0 - 0.09, 3.08, DZ + 0.05)], CYAN, 0.018)
    neon_sign(h, "palm", (S0 - 0.06, 0.62, DZ + 2.25), (-1, 0), 1.5)
    neon_sign(h, "shades", (S0 - 0.06, -0.62, DZ + 2.45), (-1, 0), 0.9)
    for q, (x, y, w) in enumerate(((-4.0, -2.55, 0.05), (-4.0, -2.0, -0.1), (-4.65, -2.3, 0.1))):                                  # crates under the stairs
        t = shade((SODA, SALGAM, OCHRE_)[q], 1.0)                       # soda, turnip juice, lemonade
        i.box((x, y, DZ + 0.15), (0.50, 0.42, 0.28), PAINT, t, rot=(0, 0, w), bevel=0.02)
        for a in range(3):
            for b in range(2):
                c = (x - 0.15 + a * 0.15, y - 0.09 + b * 0.18, DZ)
                i.lathe([(0.036, 0.28), (0.036, 0.33), (0.015, 0.39), (0.015, 0.44)], c, GLASS, (SODA, SALGAM, LEMON)[q], 5)
                i.lathe([(0.021, 0.435), (0.019, 0.458), (0, 0.459)], c, BRASS, SILVER, 5)
    i.solid((-4.3, -2.3, DZ + 0.25), (1.2, 1.0, 0.5))
    # ================================================ foredeck: sun beds, a big neon star, capstan
    for sg in (1, -1):
        with at(i, 9.05, sg * 1.02, DZ, 0):
            i.box((0, 0, 0.13), (1.9, 0.80, 0.14), VARNISH, OAK, bevel=0.02)
            i.cushion((-0.12, 0, 0.27), (1.55, 0.74, 0.14), tint=(lin("#C02A7A", 1.3), lin("#1F7A8C", 1.4))[sg > 0], seg=3)
            i.cushion((0.72, 0, 0.44), (0.55, 0.74, 0.14), tint=(lin("#C02A7A", 1.3), lin("#1F7A8C", 1.4))[sg > 0], rot=(0, -0.75, 0), seg=3)
            i.cushion((0.60, 0, 0.50), (0.18, 0.44, 0.12), tint=IVORY, rot=(0, -0.75, 0), seg=3)
            for x in (-0.85, 0.85):
                for y in (-0.32, 0.32):
                    i.box((x, y, 0.04), (0.06, 0.06, 0.08), VARNISH, OAK, bevel=0)
            i.solid((0, 0, 0.25), (1.9, 0.80, 0.5))
    i.lathe([(0.20, 0), (0.20, 0.05), (0.12, 0.09), (0.10, 0.28), (0.18, 0.36), (0.18, 0.44), (0, 0.47)], (10.05, 0, DZ), *CHR, 14)
    i.solid((10.05, 0, DZ + 0.25), (0.36, 0.36, 0.5))
    plant(i, 7.35, 2.35, DZ, 1.5, pot=lin("#C02A7A", 1.3))
    neon_sign(h, "note", (S1 + 0.06, 0.08, DZ + 1.75), (1, 0), 1.3)
    neon(h, [(S1 + 0.09, -3.07, DZ + 0.05), (S1 + 0.09, -3.07, DZ + 2.36), (S1 + 0.09, -1.63, DZ + 2.36), (S1 + 0.09, -1.63, DZ + 0.05)], PINK, 0.018)
    # ================================================ small things
    for sg in (1, -1):                                                  # fenders and life rings on the rails
        for x in (-7.9, -5.9, -3.9, 4.4, 6.6):
            if sg > 0 and 0 < x < 3:
                continue
            y = sg * (hy(x, 2.3) + 0.15)
            h.lathe([(0, -0.34), (0.08, -0.31), (0.12, -0.22), (0.12, 0.22), (0.08, 0.31), (0.03, 0.36)], (x, y, 2.02), PAINT, IVORY, 10)
            for z in (-0.16, 0.12):
                h.lathe([(0.122, z), (0.122, z + 0.06)], (x, y, 2.02), PAINT, lin("#C02A7A", 1.3), 10)
            h.pipe([(x, y, 2.37), (x, sg * (ty(x) - 0.02), tz(x) + 0.03)], 0.012, FABRIC, IVORY, 4)
        life_ring(i, (-6.2, sg * (ty(-6.2) - 0.13), tz(-6.2) + 0.50), (0, -sg, 0), 0.28)
        c = V((10.35, sg * (hy(10.35, 2.6) + 0.09), 2.52))                # anchors
        n = V((0.55, sg * 0.83, 0)).normalized()
        w = V((0, 0, 1)).cross(n)
        h.pipe([c + V((0, 0, 0.28)), c - V((0, 0, 0.30))], 0.030, *CHR, 7, caps=True)
        h.pipe([c + w * m * 0.24 + V((0, 0, -0.10 - 0.22 * (1 - m * m))) for m in (-1, -0.6, -0.3, 0, 0.3, 0.6, 1)], 0.028, *CHR, 6, caps=True)
        h.pipe([c - w * 0.13 + V((0, 0, 0.20)), c + w * 0.13 + V((0, 0, 0.20))], 0.02, *CHR, 5, caps=True)
        for x in (4.4, 6.0):                                            # search lights on the wheelhouse
            h.lathe([(0, -0.14), (0.10, -0.12), (0.13, 0.08), (0.12, 0.10)], (x, sg * 1.35, WT + 0.36), *CHR, 12, rot=(-sg * 1.1, 0, 0))
            h.lathe([(0, 0.09), (0.12, 0.09)], (x, sg * 1.35, WT + 0.36), GLOW, shade(lin((PINK, CYAN)[x > 5]), 0.7), 12, rot=(-sg * 1.1, 0, 0))
            h.pipe([(x, sg * 1.35, WT + 0.15), (x, sg * 1.35, WT + 0.27)], 0.025, *CHR, 5)
    # strings of bulbs over the aft deck and to the bow
    A = [V((-8.55, sg * 3.05, DZ + 1.05)) for sg in (1, -1)]
    for q, sg in enumerate((1, -1)):
        h.pipe([A[q], A[q] + V((0, 0, 1.75))], 0.028, *CHR, 6, caps=True)
        a, b = A[q] + V((0, 0, 1.72)), V((T0, sg * 2.95, TZ + 0.05))
        P = [a.lerp(b, m / 12) - V((0, 0, 0.55 * math.sin(PI * m / 12))) for m in range(13)]
        h.pipe(P, 0.008, STEEL, BLK, 3)
        bulb_row(h, P, every=0.42, r=0.040, tints=[PINK, "#FFE0A0", CYAN, "#FFE0A0"])
    P = [A[0] + V((0, 0, 1.72)) + V((0, -6.1 * m / 10, -0.35 * math.sin(PI * m / 10))) for m in range(11)]
    h.pipe(P, 0.008, STEEL, BLK, 3)
    bulb_row(h, P, every=0.42, r=0.040, tints=[PINK, "#FFE0A0", CYAN, "#FFE0A0"])
    a, b = V((4.85, 0, WT + 1.6)), V((10.95, 0, tz(10.95) + 0.95))
    P = [a.lerp(b, m / 14) - V((0, 0, 0.5 * math.sin(PI * m / 14))) for m in range(15)]
    h.pipe(P, 0.008, STEEL, BLK, 3)
    for m in range(1, 14):                                              # pennants
        c = P[m]
        for s_ in (1, -1):
            h.poly([c + V((-0.13, 0.002 * s_, 0.02)), c + V((0.13, 0.002 * s_, -0.03)), c + V((0.02, 0.002 * s_, -0.34))], FABRIC, lin(NEON[m % 6], 0.9), (0, s_, 0))
    h.pipe([(10.62, 0, DZ + 0.4), b + V((0, 0, 0.05))], 0.025, *CHR, 5)
    # posters outside and in, gold records
    def poster(k, c, n, w, hh, back, lines, disc=None):
        c, N = V(c), V((*n, 0))
        e = V((0, 0, 1)).cross(N)
        yaw = math.atan2(N.y, N.x)
        k.box(c, (0.03, w + 0.08, hh + 0.08), VARNISH, BLK, rot=(0, 0, yaw), bevel=0)
        k.box(c + N * 0.012, (0.02, w, hh), FABRIC, back, rot=(0, 0, yaw), bevel=0)
        if disc:
            R = N.to_track_quat("Z", "Y").to_matrix()
            for r0, tt, d in ((0.36 * w, BLK if disc != GOLD else GOLD, 0.026), (0.13 * w, lin(PINK), 0.030), (0.02 * w, BLK, 0.034)):
                k.lathe([(0, d), (r0, d)], c + V((0, 0, hh * 0.10)), BRASS if disc == GOLD and r0 > 0.2 * w else FABRIC, tt, 18, rot=R)
        for z, s_, tx, tt in lines:
            k.text(tx, s_, c + N * 0.024 + V((0, 0, z)), e, (0, 0, 1), N, 0.003, FABRIC, tt, 0.001)
    poster(i, (S1 + 0.08, 0.86, DZ + 1.55), (1, 0), 0.62, 0.95, lin(YEL, 0.9), [(-0.30, 0.11, "DJ MARTI", BLK), (0.40, 0.08, "BU GECE", lin(PINK))], BLK)
    poster(i, (S1 + 0.08, -0.75, DZ + 1.55), (1, 0), 0.62, 0.95, lin("#20A0C0"), [(-0.30, 0.10, "RETRO 80", IVORY), (0.40, 0.08, "CUMA", lin(YEL))], BLK)
    for x, y, n in ((-0.95, 3.365, -1), (0.78, 3.365, -1), (0.25, -3.365, 1), (2.375, -3.365, 1), (4.41, -3.365, 1)):
        poster(i, (x, y, DZ + 1.62), (0, n), 0.36, 0.46, lin("#2A1438"), [], GOLD)
    # soda fridge with a lit door and the board with today's drinks on the aft deck
    with at(i, -3.40, -0.62, DZ, 180):
        i.box((0, 0, 1.0), (0.62, 0.80, 2.0), PAINT, lin("#C02A7A", 1.3), bevel=0.04)
        i.box((0.315, 0, 0.92), (0.02, 0.68, 1.42), GLOW, shade(lin("#BFE8FF"), 0.20), bevel=0)
        for q in range(4):
            i.box((0.33, 0, 0.30 + q * 0.34), (0.03, 0.68, 0.02), *CHR, bevel=0)
            for w in range(6):
                c = (0.345, -0.27 + w * 0.108, 0.31 + q * 0.34)
                i.lathe([(0.036, 0), (0.036, 0.13), (0.014, 0.20), (0.014, 0.24), (0, 0.24)], c, PAINT, (LEMON, SODA, SALGAM, SODA)[q], 5)
                i.lathe([(0.0385, 0.03), (0.0385, 0.095)], c, FABRIC, IVORY, 5)
        i.text("SODA", 0.20, (0.325, 0, 1.80), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.02, GLOW, shade(lin(CYAN), 0.7), 0.006)
        i.pipe([(0.33, 0.37, 0.6), (0.40, 0.37, 0.66), (0.40, 0.37, 1.2), (0.33, 0.37, 1.26)], 0.014, *CHR, 5)
        i.solid((0, 0, 1.0), (0.66, 0.82, 2.0))
    poster(i, (S0 - 0.08, 0.30, DZ + 1.05), (-1, 0), 0.62, 0.86, lin("#20302A"), [(0.30, 0.10, "BUGÜN", lin(YEL)), (0.10, 0.075, "LİMONATA", IVORY), (-0.06, 0.075, "ŞALGAM", lin(PINK)), (-0.22, 0.075, "AYRAN", lin(CYAN))])
    # fog machine before the loudspeaker, blows over the dance floor
    i.box((5.00, 1.47, DZ + 0.13), (0.30, 0.40, 0.22), VARNISH, BLK, bevel=0.02)
    i.lathe([(0.03, 0), (0.045, 0.10)], (4.85, 1.47, DZ + 0.14), *CHR, 8, rot=(0, -PI / 2, 0))
    i.pipe([(5.00, 1.38, DZ + 0.245), (5.00, 1.38, DZ + 0.29), (5.00, 1.56, DZ + 0.29), (5.00, 1.56, DZ + 0.245)], 0.012, *CHR, 5)
    i.pipe([(5.14, 1.40, DZ + 0.05), (5.24, 1.27, DZ + 0.02), (5.60, 1.24, DZ + 0.02), (5.9, 1.35, DZ + 0.02)], 0.010, FABRIC, BLK, 4)

    # ================================================ upper lounge
    with at(i, -0.75, 3.36, UZ, 0):
        sofa(i, 3.2, VIOLET, BLK, 0.74)
    with at(i, 1.65, 3.36, UZ, 0):                                      # clear of the roof's leg
        sofa(i, 0.9, lin("#C02A7A", 1.3), BLK, 0.74)
    with at(i, -0.6, -3.36, UZ, 180):
        sofa(i, 2.4, lin("#1F7A8C", 1.4), BLK, 0.74)
    for x, y, t in ((-1.05, 1.95, PINK), (0.55, 1.95, CYAN), (-0.6, -1.95, PURP)):
        club_table(i, x, y, UZ, 0.36, t, 0.45)
        i.solid((x, y, UZ + 0.25), (0.56, 0.56, 0.5))
    for x, y, t in ((-0.25, 1.35, YEL), (1.35, 1.75, PINK), (0.4, -1.7, LIME)):                                     # pouffes
        i.lathe([(0.20, 0.02), (0.235, 0.10), (0.235, 0.32), (0.20, 0.38), (0, 0.40)], (x, y, UZ), FABRIC, lin(t, 0.8), 14)
    with at(i, 2.15, -2.55, UZ, 180):                                    # small bar
        i.box((0, 0, 0.50), (1.3, 0.45, 1.0), VARNISH, BLK, bevel=0.02)
        for q in range(4):
            i.cushion((-0.49 + q * 0.325, -0.235, 0.52), (0.31, 0.07, 0.68), tint=shade(lin("#8A2A9C", 1.4), i.r.uniform(0.85, 1.15)), seg=3)
        neon(i, [(-0.65, -0.26, 0.08), (0.65, -0.26, 0.08)], CYAN, 0.018)
        i.box((0, -0.02, 1.02), (1.42, 0.58, 0.05), VARNISH, lin("#3A2050", 1.4), bevel=0.012)
        for q in range(4):
            soda_bottle(i, (-0.58 + q * 0.085, 0.06 + 0.05 * (q % 2), 1.045), 0.21, 0.032)
        lemonade_tank(i, (0.0, 0.02, 1.045))
        salgam_jar(i, (0.27, 0.05, 1.045), 0.24, 0.075)
        for q in range(3):
            ayran_mug(i, (0.42 + q * 0.09, -0.04 + 0.07 * (q % 2), 1.045))
        i.solid((0, 0, 0.52), (1.35, 0.55, 1.05))
    for x, sg in ((-2.9, 1), (3.2, -1), (3.2, 1)):
        plant(i, x, sg * 3.0, UZ, 1.5, pot=(lin("#C02A7A", 1.3), lin("#1F7A8C", 1.4), VIOLET)[round(x + sg) % 3])
    speaker(i, -2.75, 2.05, UZ, 0, 0.5, 1.1)
    truss(i, (T0 + 0.4, 0, TZ - 0.16), (T1 - 0.3, 0, TZ - 0.16), 0.18)
    for q, x in enumerate((-1.9, 0.0, 1.7)):
        moving_head(i, (x, 0, TZ - 0.25), (x + 0.5, (0.8, -0.8, 0.6)[q], UZ), (PINK, CYAN, PURP)[q])
    # ================================================ wheelhouse inside
    i.box((6.02, 0, UZ + 0.46), (0.62, 2.7, 0.92), VARNISH, NIGHT, bevel=0.03)
    i.solid((6.02, 0, UZ + 0.46), (0.62, 2.7, 0.92))
    i.box((5.92, 0, UZ + 0.96), (0.60, 2.7, 0.05), VARNISH, BLK, rot=(0, -0.25, 0), bevel=0.01)
    for y, w, t in ((0.95, 0.5, CYAN), (0.35, 0.45, LIME), (-0.95, 0.5, PINK)):
        i.box((6.08, y, UZ + 1.10), (0.05, w, 0.30), VARNISH, BLK, rot=(0, -0.2, 0), bevel=0.01)
        i.box((6.05, y, UZ + 1.10), (0.006, w - 0.06, 0.24), GLOW, shade(lin(t), 0.12), rot=(0, -0.2, 0), bevel=0)
        i.pipe([(6.035, y - w * 0.4 + w * 0.8 * q / 8, UZ + 1.08 + 0.07 * math.sin(q * 1.7)) for q in range(9)], 0.005, GLOW, shade(lin(t), 0.6), 3)
    c = V((5.55, -0.3, UZ + 1.02))
    d = V((-0.92, 0, 0.38))
    e1, e2 = V((0, 1, 0)), V((0.38, 0, 0.92))
    i.pipe([c + (e1 * math.cos(a) + e2 * math.sin(a)) * 0.20 for a in [q * PI / 8 for q in range(16)]], 0.018, FABRIC, BLK, 6, closed=True)
    for q in range(3):
        a = q * 2 * PI / 3 + PI / 2
        i.pipe([c - d * 0.04, c + (e1 * math.cos(a) + e2 * math.sin(a)) * 0.19], 0.012, *CHR, 5)
    i.pipe([c - d * 0.02, c - d * 0.22], 0.03, *CHR, 7)
    for y in (0.15, 0.27):
        i.pipe([(5.75, y - 0.02, UZ + 0.94), (5.70, y, UZ + 1.12)], 0.010, *CHR, 5)
        i.ball((5.70, y, UZ + 1.14), 0.028, VARNISH, RED, 7)
    i.lathe([(0.22, 0), (0.22, 0.03), (0.04, 0.05), (0.04, 0.45)], (4.95, -0.3, UZ), *CHR, 10)
    i.cushion((4.95, -0.3, UZ + 0.52), (0.5, 0.52, 0.16), tint=IVORY, seg=3)
    i.cushion((4.74, -0.3, UZ + 0.90), (0.14, 0.50, 0.66), tint=IVORY, seg=3)
    neon(i, [(4.1, -1.44, WT - 0.05), (6.3, -1.44, WT - 0.05), (6.3, 1.44, WT - 0.05), (4.1, 1.44, WT - 0.05)], PURP, 0.014)

    # ================================================ data
    s.trader((-2.12, 0, DZ), 0, (-2.12, 0, DZ + 0.95), (0.90, 0.90, 1.90))      # the man only: the drinks on the counter have their own [E]
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("dance", (1.2, 0.0, 5.85), "#FF4FB0", 1400, 590, cone=75, shadow=True)          # not over the podium: it burned the dancer's face
    s.light("dance_fore", (5.2, 0.0, 5.60), "#FF4FB0", 950, 500, cone=86)
    s.light("bar", (-1.0, 0, 5.40), "#B070FF", 1150, 480, cone=86)
    for n, x in (("lounge", 1.2), ("lounge_aft", -1.6)):
        s.light(n, (x, 0, 8.0), "#70A0FF", 850, 400)
    g = [(1.72, 6.8), (1.72, 2.35)]
    s.walk("trader", g + [(1.05, 1.75), (0.0, 0.9), (-0.72, 0.0)])
    s.walk("dance", g + [(1.05, 1.75), (0.75, 0.0), (1.05, -1.75), (3.0, -1.95), (4.45, -0.9), (4.45, 0.9), (3.4, 2.05), (2.55, 1.2), (2.55, 0.55)])
    s.walk("bow", g + [(1.05, 1.75), (0.75, 0.0), (1.05, -1.75), (4.2, -2.2), (5.2, -2.35), (7.35, -2.35), (7.35, 0.0), (9.45, 0.0)])
    s.walk("aft", g + [(1.05, 1.75), (0.5, 1.4), (-1.0, 1.95), (-2.0, 2.32), (-4.0, 2.32), (-6.0, 1.2), (-6.0, -0.5)])
    s.walk("upper", g + [(1.05, 1.75), (0.5, 1.4), (-1.0, 1.95), (-2.0, 2.32), (-4.0, 2.32), (-6.0, 1.2), (-6.4, -0.8), (-7.85, -1.2), (-7.85, SY), (-7.2, SY), (-2.6, SY), (-2.45, 0.0), (3.3, 0.0), (4.9, 0.5)])
    s.walk("upper_bow", g + [(1.05, 1.75), (0.5, 1.4), (-1.0, 1.95), (-2.0, 2.32), (-4.0, 2.32), (-6.0, 1.2), (-6.4, -0.8), (-7.85, -1.2), (-7.85, SY), (-7.2, SY), (-2.6, SY), (-2.45, 0.0), (3.3, 0.0), (3.4, 2.3), (6.0, 2.45), (7.1, 1.75), (7.15, 0.0)])
    s.walk("shut_side", [(3.2, -2.0), (3.2, -5.0)], must_fail=True)
    s.walk("shut_aft", [(-5.0, 1.0), (-5.0, 5.0)], must_fail=True)
    # ---- G-100, all in the hull's space of the game (cm, y to the right)
    ue = lambda p: [round(p[0] * 100, 1), round(-p[1] * 100, 1) + 0.0, round(p[2] * 100, 1)]
    seats = []

    def seat(x, y, z, yaw, surface, pose):
        """surface: height of the real cushion over the floor z; the clips sit 42 / 72 cm high. yaw: where he looks, in this frame."""
        w = -yaw % 360
        seats.append(dict(at=ue((x, y, z + surface - (0.72 if pose == "Bar" else 0.42))), yaw=w if w <= 180 else w - 360, pose=pose))

    def on_sofa(x, y, z, yaw, places, back=0.50, surface=0.44):
        c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for q in places:
            seat(x + q * c_ + back * s_, y + q * s_ - back * c_, z, yaw - 90, surface, "Sofa")
    for y in (-0.95, 0.95):
        seat(-1.15 + 0.52, y, DZ, 180, 0.72 + RUG, "Bar")
    on_sofa(-0.12, 3.38, DZ, 0, (-0.42, 0.42))
    on_sofa(3.75, 3.38, DZ, 0, (-0.36, 0.36))
    on_sofa(2.0, -3.38, DZ, 180, (0.6, 0, -0.6))
    on_sofa(4.0, -3.38, DZ, 180, (0.36, -0.36))
    seat(-0.12, -3.38 + 0.50, DZ, 90, 0.45, "Sofa")                     # the booth: one at the back, one on each side
    seat(-0.12 - 0.455, -2.45, DZ, 0, 0.45, "Sofa")
    seat(-0.12 + 0.455, -2.45, DZ, 180, 0.45, "Sofa")
    on_sofa(-8.45, 1.25, DZ, 90, (-1.36, -0.68, 0, 0.68))               # not in the corner: there the legs would meet the next sofa
    on_sofa(-7.05, 3.40, DZ, 0, (-0.3125, 0.3125))
    on_sofa(-0.75, 3.36, UZ, 0, (-1.28, -0.64, 0, 0.64, 1.28))
    on_sofa(1.65, 3.36, UZ, 0, (0,))
    on_sofa(-0.6, -3.36, UZ, 180, (0.9, 0.3, -0.3, -0.9))
    for x, y, yaw in ((-0.25, 1.35, 90), (1.35, 1.75, 180), (0.4, -1.7, 180)):                                                                  # pouffes
        seat(x, y, UZ, yaw, 0.40, "Sofa")
    for q, a in enumerate(seats):
        for b in seats[:q]:
            if (V(a["at"]) - V(b["at"])).length < 59.9:
                print("[SEAT] FAIL closer than 60 cm:", a, b)
    way = [(pc[0], 0, DZ + 0.33)] + [(pc[0] + r * ca, r * sa, DZ + z) for r, z in ((1.26, 0.33), (1.46, 0.22), (1.72, 0.11), (2.02, 0.01))]
    way += [(4.72, 1.98, DZ + 0.01), (5.12, 2.42, DZ), (5.60, km, DZ), (6.32, km, DZ)]
    s.extra(deck_z=274, opening=dict(x=172, side=-1, width=140), decks=[274, 615], stage=dict(at=[255, 0, 307], radius=135, yaw=180), ball_hook=[115, 0, 574],
            seats=seats, stage_path=[ue(p) for p in way], drinks=[dict(kind=DRINKS[q][0], at=ue((-1.15 - 0.18, y, DZ + 0.976)), yaw=0) for q, y in enumerate(DRINK_Y)],
            stage_lights=[dict(at=ue(a), aim=ue(b)) for a, b in spots])
    s.walk("steps", g + [(3.4, 2.1), (4.72, 1.98), (pc[0] + 2.02 * ca, 2.02 * sa), (pc[0], 0)])
    s.walk("shut_backstage", g + [(3.4, 2.1), (4.8, 2.2), (5.2, km), (6.3, km)], must_fail=True)
    s.boxes["_plank"] = [[[172, -354, 332], [124, 64, 10], 0, 0], [[172, -304, 300], [124, 36, 10], 0, 0], [[172, -538, 271.5], [329, 124, 10], 90, 21.5]]
    return s


OCHRE_ = lin("#C98A2A", 1.3)
DRINKS = (("Soda", "SODA", LIME), ("Salgam", "ŞALGAM", PINK), ("Ayran", "AYRAN", CYAN), ("Limonata", "LİMONATA", YEL))
RUG = 0.004                                                             # the saloon's floor lies this much over DZ
DRINK_Y = (-0.95, -0.55, 0.55, 0.95)                                    # the ship's y; on the counter 18 cm behind its front edge
VIEWS = [("out", (15, 15, 9.0), (0.6, 0, 4.4), 36), ("out2", (-17, -12, 9.5), (-0.5, 0, 4.6), 36), ("side", (1, 24, 5.2), (1, 0, 4.9), 36), ("hall", (1.72, 3.0, DZ + 1.95), (2.9, -3, DZ + 1.0), 17), ("dance", (-0.6, 1.5, DZ + 1.62), (4.6, -0.5, DZ + 1.35), 18),
         ("bar", (0.1, 0.35, DZ + 1.62), (-2.6, 0, DZ + 1.25), 19), ("lounge", (-2.8, -1.5, UZ + 1.62), (2.5, 1.0, UZ + 0.8), 18), ("stage", (0.2, -1.9, DZ + 1.62), (4.4, 1.5, DZ + 0.9), 18), ("kulis", (3.3, 2.05, DZ + 1.62), (5.8, 2.60, DZ + 1.22), 20), ("counter", (-0.35, 0.55, DZ + 1.55), (-1.6, -0.35, DZ + 1.0), 24), ("shelf", (-1.2, 0.0, DZ + 1.7), (-2.9, 0.0, DZ + 1.65), 20),
         ("upbar", (1.4, -1.2, UZ + 1.6), (2.2, -2.6, UZ + 1.0), 24), ("fridge", (-5.6, 0.9, DZ + 1.62), (-3.4, -0.6, DZ + 1.0), 20), ("crates", (-5.7, -1.2, DZ + 1.3), (-4.2, -2.4, DZ + 0.3), 22), ("aft", (-8.2, 3.2, DZ + 1.62), (-3.4, -1.6, DZ + 1.6), 18), ("wheel", (4.05, 0.3, UZ + 1.62), (6.2, -0.1, UZ + 1.05), 17), ("fore", (10.2, 1.0, DZ + 2.0), (6.5, -0.6, DZ + 1.3), 20)]
MAN = [(-2.12, 0, DZ), (0.75, -1.2, DZ), (4.4, 1.3, DZ), (6.15, 0.0, DZ), (3.2, 0.7, UZ)]
if "alone" in sys.argv:                                                 # pictures without the dummies
    MAN = []


def as_in_game(m):
    """The ships' glass is opaque in the game, only white panes turn dark: the pictures shall not flatter."""
    look(m)
    if m.name == GLASS:
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Alpha"].default_value = 1.0


look, kit._look = kit._look, as_in_game


if __name__ == "__main__":
    ship = club()
    fin = ship.finish

    def finish(*a, **k):                                                # the map's own gangplank is only for the check
        ship.boxes.pop("_plank", None)
        return fin(*a, **k)
    ship.finish = finish
    prev = ship.preview

    def preview(*a, **k):                                               # the ball is an actor of the map: here only for the pictures
        if not any(q.name == "ball" for q in ship.kits):
            b = ship.mesh("ball")
            for j in range(8):
                for q in range(16):
                    f = lambda u, w: V((1.15 + 0.42 * math.cos(u) * math.cos(w), 0.42 * math.sin(u) * math.cos(w), 5.32 + 0.42 * math.sin(w)))
                    u0, u1, w0, w1 = q * PI / 8, (q + 1) * PI / 8, -PI / 2 + j * PI / 8, -PI / 2 + (j + 1) * PI / 8
                    P = [f(u0, w0), f(u1, w0), f(u1, w1), f(u0, w1)]
                    b.poly(P, BRASS, SILVER, sum(P, V((0, 0, 0))) / 4 - V((1.15, 0, 5.32)))
            tidy(b)
        prev(*a, **k)
    ship.preview = preview
    out(ship, "club", VIEWS, MAN, 2.13, night=("out", "dance", "hall"))
