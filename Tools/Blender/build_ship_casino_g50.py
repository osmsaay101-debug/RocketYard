"""
G-50: the casino, a paddle steamer with two decks (SM_Boat_Casino, SM_Boat_Casino_Games). The furniture functions at the top are used by
build_ship_blackmarket_g50.py and build_ship_club_g50.py as well.

  blender -b --factory-startup -P build_ship_casino_g50.py -- [fast] [pictures: out,out2,hall,...]     fast: no fbx, coarse occlusion

Frame in metres, x forward, y left (Unreal y = -y); the pier is on +y (Unreal -Y), pier edge y = 5.45, pier top z = 1.17, sea z = 0.27.
  main deck z 1.63 from x -10.3 to 11.7 | hall x -5.5..5.6, inside y +-3.0, ceiling 4.12 | cash room x -9.9..-5.5
  upper deck z 4.30 from x -10.3 to 6.3 | pilot house x 2.2..4.9, y +-1.25 | awning x -9.9..-0.4 | stern wheel round (-11.75, 1.45) r 1.42
  gangplank of the map: x 7.68..8.92, lies on the gunwale at y 2.22..3.12, z 1.98, one step 1.80 at y 1.90
"""
import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ship_kit_g50 import *  # noqa: E402,F403
import ship_kit_g50 as kit  # noqa: E402

PI = math.pi
CREAM, IVORY, WINE, RED, GOLD, BRASSY, CHROME, IRON, DARK = ((1.0, 0.79, 0.52), (1.0, 0.89, 0.70), lin("#5A1420", 1.3), lin("#9C1F24", 1.3), lin("#E0AE4A", 1.3), lin("#C99A48", 1.25),
                                                             lin("#C9CED4", 1.2), lin("#3A3C40", 1.2), lin("#1C1A1C", 1.2))
MAHOG, OAK, TEAK, WALNUT, GREEN, NAVY, STRAW = (lin("#6E3520", 1.3), lin("#A97A48", 1.25), lin("#B98A58", 1.2), lin("#4B2F20", 1.3), lin("#1F5A3C", 1.3), lin("#1D2F52", 1.3), lin("#C9B27C", 1.2))
COLS = [lin(h, 1.25) for h in ("#B8352B", "#2C6E8F", "#D99A2B", "#3F7D4E", "#7A3F86", "#C9602C", "#2E3E70", "#A8294E", "#D9C99A", "#4B8E8A")]


def shade(t, k):
    return tuple(q * k for q in t)


def _word(self, *a, **k):
    """Letters with fewer points in their curves than the kit's."""
    self.L = 1
    try:
        return kit.base.Kit.text(self, *a, **k)
    finally:
        self.L = 0


def _box(self, c, s, slot=PAINT, tint=W1, rot=None, bevel=0.012, skip="", ao=1.0, segs=1):
    """Thin small things need no bevel."""
    return _box0(self, c, s, slot, tint, rot, 0.0 if min(s) < 0.026 and max(s) < 1.0 else bevel, skip, ao, segs)


def _lathe(self, prof, c, slot, tint=W1, seg=16, rot=None, tints=None, inside=False):
    """The kit's turned body, but with a hard edge where the outline bends sharply (the kit runs the light round every corner).
    inside: its inner face. A kit with true_sides also gets bodies right that are open at an end (else some of them are inside out)."""
    m = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) if rot else Matrix.Identity(3)
    c, off, SL = V(c), self.some(), SLOTS.index(slot)
    zs = [q[1] for q in prof]
    zc, score, parts = (min(zs) + max(zs)) / 2, 0.0, [[0]]
    for i in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[i], prof[i + 1]
        dr, dz = r1 - r0, z1 - z0
        score += (r0 + r1) * (dz * (r0 + r1) / 2 - dr * ((z0 + z1) / 2 - zc))
        parts[-1].append(i + 1)
        if i + 2 < len(prof):
            er, ez = prof[i + 2][0] - r1, prof[i + 2][1] - z1
            if (dr * er + dz * ez) < 0.6 * math.hypot(dr, dz) * math.hypot(er, ez):
                parts.append([i + 1])
    if self.true_sides:                                             # the lids that close the outline count too
        score += prof[-1][0] ** 2 * (zs[-1] - zc) - prof[0][0] ** 2 * (zs[0] - zc)
    score = -abs(score) if inside and score >= 0 else abs(score) if inside else score
    cs = [(math.cos(2 * PI * i / seg), math.sin(2 * PI * i / seg)) for i in range(seg + 1)]
    rm, run = max(q[0] for q in prof), 0.0
    for part in parts:
        b = len(self.v)
        for j, p in enumerate(part):
            if j:
                run += math.hypot(prof[p][0] - prof[part[j - 1]][0], prof[p][1] - prof[part[j - 1]][1])
            for i, (x, y) in enumerate(cs):
                self.v.append(m @ V((prof[p][0] * x, prof[p][0] * y, prof[p][1])) + c)
                self.uv.append((i / seg * 2 * PI * rm + off[0], run + off[1]))
                self.uv1.append((0.0, 0.0))
                self.col.append((*(tints(p) if tints else tint), 1.0))
        for j in range(len(part) - 1):
            r0, r1, n = prof[part[j]][0], prof[part[j + 1]][0], seg + 1
            for i in range(seg):
                q = [b + j * n + i, b + j * n + i + 1, b + (j + 1) * n + i + 1, b + (j + 1) * n + i]
                if r0 < 1e-6:
                    q.pop(1)
                elif r1 < 1e-6:
                    q.pop(2)
                if r0 < 1e-6 and r1 < 1e-6:
                    continue
                self.f.append(tuple(q) if score >= 0 else tuple(reversed(q)))
                self.slot.append(SL)
                self.smooth.append(True)


ShipKit.text = _word
ShipKit.lathe = _lathe
ShipKit.true_sides = False
_box0, ShipKit.box = ShipKit.box, _box


def tidy(k):
    """The kit leaves quads with two points on one spot (tips of turned bodies): make triangles of them."""
    F, S, M = [], [], []
    for f, s, m in zip(k.f, k.slot, k.smooth):
        q = []
        for i in f:
            if all((k.v[i] - k.v[j]).length > 1e-6 for j in q):
                q.append(i)
        if len(q) > 2:
            F.append(tuple(q))
            S.append(s)
            M.append(m)
    k.f, k.slot, k.smooth = F, S, M


def fence(k, pts, h=1.0, wood=None, top=None, every=0.36, col=True):
    """Railing with light turned balusters."""
    P = [V(p) for p in pts]
    wood, top = wood or (PAINT, IVORY), top or (VARNISH, MAHOG)
    for a, b in zip(P, P[1:]):
        d = b - a
        n = max(1, round(d.length / every))
        for i in range(n + 1):
            k.lathe([(0.042, 0), (0.042, h * 0.12), (0.016, h * 0.2), (0.042, h * 0.42), (0.018, h * 0.8), (0.036, h)], a.lerp(b, i / n), wood[0], wood[1], 5)
        k.pipe([a + V((0, 0, h)), b + V((0, 0, h))], 0.042, top[0], top[1], 7, caps=True)
        k.pipe([a + V((0, 0, h * 0.10)), b + V((0, 0, h * 0.10))], 0.022, wood[0], wood[1], 4)
        if col:
            k.solid((a + b) / 2 + V((0, 0, (h + 0.1) / 2)), (d.length + 0.06, 0.14, h + 0.1 + abs(d.z)), math.atan2(d.y, d.x))


@contextlib.contextmanager
def at(k, x, y, z=0.0, yaw=0.0):
    """What is built inside stands at (x, y, z), turned by yaw degrees; its collision too."""
    n, m = len(k.v), len(k.ship.boxes.get(k.name, []))
    yield
    a = math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    for i in range(n, len(k.v)):
        p = k.v[i]
        k.v[i] = V((x + p.x * c - p.y * s, y + p.x * s + p.y * c, z + p.z))
    for b in k.ship.boxes.get(k.name, [])[m:]:
        px, py, pz = b[0][0] / 100, -b[0][1] / 100, b[0][2] / 100
        b[0] = [round((x + px * c - py * s) * 100, 1), round(-(y + px * s + py * c) * 100, 1), round((z + pz) * 100, 1)]
        b[2] = round(b[2] - yaw, 2)


def sweep(k, pts, prof, slot, tint=W1, closed=False, up=V((0, 0, 1)), ends=True):
    """Moulding: the outline prof [(side, up)...] (closed) drawn along pts. side > 0 is to the left of the way."""
    P = [V(p) for p in pts]
    n, off, R, run = len(P), k.some(), [], [0.0]
    for i, p in enumerate(P):
        d = (P[(i + 1) % n] if closed or i < n - 1 else p) - (P[i - 1] if closed or i else p)
        d.normalize()
        w = up.cross(d).normalized()
        if i:
            run.append(run[-1] + (p - P[i - 1]).length)
        R.append([p + w * a + up * b for a, b in prof])
    run.append(run[-1] + (P[0] - P[-1]).length)
    m = len(prof)
    for i in range(n if closed else n - 1):
        j, mid = (i + 1) % n, sum(R[i] + R[(i + 1) % n], V((0, 0, 0))) / (2 * m)
        g = 0.0
        for a in range(m):
            b = (a + 1) % m
            q = [R[i][a], R[j][a], R[j][b], R[i][b]]
            L = (R[i][b] - R[i][a]).length
            e = (q[1] - q[0]).cross(q[3] - q[0])
            if e.length > 1e-9:
                k.poly(q, slot, tint, e if e.dot(sum(q, V((0, 0, 0))) / 4 - mid) > 0 else -e, [(run[i], g), (run[i + 1], g), (run[i + 1], g + L), (run[i], g + L)], off=off)
            g += L
    if ends and not closed:
        k.poly(R[0], slot, tint, P[0] - P[1], off=off)
        k.poly(R[-1], slot, tint, P[-1] - P[-2], off=off)


def rect(w, h, z=0.0):
    return [(-w / 2, z), (w / 2, z), (w / 2, z + h), (-w / 2, z + h)]


def half_at(rows, z, d=0.0):
    """Half width of the hull at height z as a table for deck(): from what hull() gave back."""
    T = []
    for row in rows:
        y = row[-1].y
        for a, b in zip(row, row[1:]):
            if min(a.z, b.z) <= z <= max(a.z, b.z) and abs(b.z - a.z) > 1e-6:
                y = a.lerp(b, (z - a.z) / (b.z - a.z)).y
        T.append((row[0].x, max(0.0, y - d)))
    return T


def transom(k, pts, x, n, slot, tint):
    for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
        k.poly([(x, -y0, z0), (x, y0, z0), (x, y1, z1), (x, -y1, z1)], slot, tint, (n, 0, 0), [(-y0, z0), (y0, z0), (y1, z1), (-y1, z1)])


def bulb_row(k, pts, light="#FFD9A0", every=0.3, r=0.03, tints=None, base=True):
    """Naked bulbs on a surface or cord: 12 triangles each."""
    P = [V(p) for p in pts]
    c, i = [lin(q) for q in (tints or [light])], 0
    for a, b in zip(P, P[1:]):
        n = max(1, round((b - a).length / every))
        for q in range(n):
            k.lathe([(0, -r), (r, 0), (0, r)], a.lerp(b, (q + 0.5) / n), GLOW, c[i % len(c)], 6)
            i += 1


def fret(k, a, b, z, drop=0.45, slot=PAINT, tint=IVORY, n=(0, 1, 0), spindles=6):
    """Gingerbread between two columns: a flat arch with turned rods. a, b: (x, y), hangs below z."""
    a, b, off = V((*a, z)), V((*b, z)), k.some()
    d, N = b - a, V(n)
    f = lambda t: drop * (0.22 + 0.78 * abs(2 * t - 1) ** 2.6)
    q = 12
    for i in range(q):
        t0, t1 = i / q, (i + 1) / q
        for s in (1, -1):
            P = [a.lerp(b, t0) - V((0, 0, f(t0))), a.lerp(b, t1) - V((0, 0, f(t1))), a.lerp(b, t1) - V((0, 0, f(t1) - 0.05)), a.lerp(b, t0) - V((0, 0, f(t0) - 0.05))]
            k.poly([p + N * s * 0.015 for p in P], slot, tint, N * s, off=off)
        P = [a.lerp(b, t0) - V((0, 0, f(t0))), a.lerp(b, t1) - V((0, 0, f(t1)))]
        k.poly([P[0] - N * 0.015, P[1] - N * 0.015, P[1] + N * 0.015, P[0] + N * 0.015], slot, tint, (0, 0, -1), off=off)
    k.pipe([a - V((0, 0, 0.03)), b - V((0, 0, 0.03))], 0.022, slot, tint, 4)
    for i in range(spindles):
        t = (i + 0.5) / spindles
        p = a.lerp(b, t)
        if f(t) > 0.13:
            k.pipe([p - V((0, 0, 0.03)), p - V((0, 0, f(t) - 0.03))], 0.012, slot, tint, 4)
            k.lathe([(0, -0.03), (0.026, 0), (0, 0.03)], p - V((0, 0, (f(t)) / 2)), BRASS, GOLD, 5)


def column(k, c, h, r=0.06, slot=PAINT, tint=IVORY, cap=(BRASS, GOLD), seg=8):
    k.lathe([(r * 1.7, 0), (r * 1.7, 0.10), (r * 1.25, 0.14), (r * 1.25, 0.5), (r * 0.95, 0.58), (r * 0.8, h - 0.2)], c, slot, tint, seg)
    k.lathe([(r * 0.8, h - 0.2), (r * 1.2, h - 0.19), (r * 0.95, h - 0.15), (r * 1.7, h - 0.04), (r * 1.7, h)], c, cap[0], cap[1], seg)


def wainscot(k, a, b, z0, h, face, slot=VARNISH, tint=MAHOG, every=0.62, doors=(), thick=0.02):
    """Panelling on the inside of a wall from a to b (x, y); face: the way it looks. doors: (t0, t1) left out."""
    a, b, N = V((*a, z0)), V((*b, z0)), V((*face, 0))
    L = (b - a).length
    e, Z = (b - a) / L, V((0, 0, 1))
    R = Matrix((e, N, Z)).transposed()
    runs, t = [], 0.0
    for d0, d1 in list(doors) + [(L, L)]:
        if d0 - t > 0.1:
            runs.append((t, d0))
        t = d1
    for t0, t1 in runs:
        w, m = t1 - t0, a + e * (t0 + t1) / 2
        k.grid(a + e * t0 + N * thick, e * w, Z * h, slot, shade(tint, 0.85), N, 0.6)
        k.box(m + N * (thick + 0.008) + Z * 0.07, (w, 0.03, 0.14), slot, shade(tint, 0.9), rot=R, bevel=0, skip="yz")
        k.box(m + N * (thick + 0.015) + Z * h, (w, 0.05, 0.05), slot, shade(tint, 1.15), rot=R, bevel=0.012, skip="y")
        n = max(1, round(w / every))
        for i in range(n + 1):
            k.box(a + e * (t0 + w * i / n) + N * (thick + 0.004) + Z * (h / 2 + 0.05), (0.07, 0.022, h - 0.16), slot, tint, rot=R, bevel=0, skip="yzZ")
        for i in range(n):
            k.box(a + e * (t0 + w * (i + 0.5) / n) + N * (thick + 0.002) + Z * (h / 2 + 0.05), (w / n - 0.17, 0.016, h - 0.34), slot, shade(tint, k.r.uniform(0.95, 1.2)), rot=R, bevel=0.007, skip="y")


def rug(k, x0, x1, y0, y1, z, main=WINE, border=GOLD, cell=0.3, spot=lin("#C98B3A", 1.2)):
    """Carpet: border, field, a pattern of lozenges woven in."""
    k.box(((x0 + x1) / 2, (y0 + y1) / 2, z + 0.004), (x1 - x0, y1 - y0, 0.010), FABRIC, shade(main, 0.7), bevel=0.004, skip="z")
    q, zz = 0.09, z + 0.0105
    k.grid((x0 + q, y0 + q, zz), (x1 - x0 - 2 * q, 0, 0), (0, y1 - y0 - 2 * q, 0), FABRIC, border, (0, 0, 1), 0.6)
    q += 0.05
    k.grid((x0 + q, y0 + q, zz + 0.0015), (x1 - x0 - 2 * q, 0, 0), (0, y1 - y0 - 2 * q, 0), FABRIC, main, (0, 0, 1), 0.5)
    nx, ny = max(1, round((x1 - x0 - 2 * q) / cell)), max(1, round((y1 - y0 - 2 * q) / cell))
    dx, dy = (x1 - x0 - 2 * q) / nx, (y1 - y0 - 2 * q) / ny
    for i in range(nx):
        for j in range(ny):
            c = V((x0 + q + (i + 0.5) * dx, y0 + q + (j + 0.5) * dy, zz + 0.003))
            g = 0.36 if (i + j) % 2 else 0.18
            k.poly([c + V((dx * g, 0, 0)), c + V((0, dy * g, 0)), c - V((dx * g, 0, 0)), c - V((0, dy * g, 0))], FABRIC, shade(spot, k.r.uniform(0.75, 1.1)) if (i + j) % 2 else shade(main, 1.7), (0, 0, 1))


def chair(k, x, y, z, yaw, wood=MAHOG, seat=RED, arms=False):
    """Bentwood chair, looks to +x."""
    with at(k, x, y, z, yaw):
        k.cushion((0, 0, 0.45), (0.42, 0.42, 0.09), tint=seat, seg=3)
        k.box((0, 0, 0.405), (0.43, 0.43, 0.04), VARNISH, wood, bevel=0.012)
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.pipe([(sx * 0.19, sy * 0.19, 0.4), (sx * 0.22, sy * 0.21, 0)], 0.02, VARNISH, wood, 5, r2=0.013)
        P = [(-0.20, -0.19, 0.4), (-0.24, -0.20, 0.72), (-0.27, -0.14, 0.93), (-0.28, 0, 0.98), (-0.27, 0.14, 0.93), (-0.24, 0.20, 0.72), (-0.20, 0.19, 0.4)]
        k.pipe(P, 0.018, VARNISH, wood, 6)
        for q in (-0.08, 0.0, 0.08):
            k.pipe([(-0.21, q, 0.42), (-0.25, q, 0.75), (-0.277, q, 0.95)], 0.009, VARNISH, wood, 4)
        if arms:
            for s in (-1, 1):
                k.pipe([(-0.24, s * 0.20, 0.68), (0.0, s * 0.25, 0.66), (0.17, s * 0.23, 0.6), (0.18, s * 0.21, 0.42)], 0.015, VARNISH, wood, 5)


def stool(k, x, y, z, h=0.72, seat=RED, metal=BRASSY, seg=10):
    k.lathe([(0.17, 0), (0.17, 0.02), (0.05, 0.045), (0.028, 0.09), (0.028, h - 0.05)], (x, y, z), BRASS, metal, 8)
    k.pipe([(x + 0.13 * math.cos(i * PI / 4), y + 0.13 * math.sin(i * PI / 4), z + h * 0.35) for i in range(8)], 0.010, BRASS, metal, 4, closed=True)
    k.lathe([(0.0, h - 0.06), (0.17, h - 0.06), (0.19, h - 0.03), (0.18, h + 0.02), (0.12, h + 0.045), (0, h + 0.05)], (x, y, z), FABRIC, seat, seg)


def round_table(k, x, y, z, r=0.4, h=0.74, top=(VARNISH, MAHOG), cloth=None, metal=BRASSY, solid=True):
    k.lathe([(0.25, 0), (0.25, 0.02), (0.08, 0.06), (0.04, 0.12), (0.055, h * 0.5), (0.035, h * 0.65), (0.06, h - 0.05)], (x, y, z), BRASS, metal, 10)
    k.lathe([(0, h - 0.045), (r - 0.02, h - 0.045), (r, h - 0.03), (r, h - 0.008), (r - 0.012, h), (0, h)], (x, y, z), top[0], top[1], 20)
    if cloth:
        rows = [[V(((r + q) * math.cos(2 * PI * i / 24) * (1 + w * (i % 2)), (r + q) * math.sin(2 * PI * i / 24) * (1 + w * (i % 2)), zz)) for i in range(25)] for q, zz, w in ((-r, h + 0.006, 0), (0.0, h + 0.006, 0), (0.02, h - 0.01, 0.01), (0.03, h - 0.22, 0.09))]
        k.sheet_of(rows, FABRIC, cloth, lambda p: p + V((x, y, z)), outward=(x, y, z + h - 0.3))
    if solid:
        k.solid((x, y, z + h / 2), (r * 1.6, r * 1.6, h))


def glass_cup(k, c, h=0.10, r=0.032, drink=lin("#C97A2A", 1.3)):
    k.lathe([(r * 0.75, 0), (r, h)], c, GLASS, lin("#DCE8E8"), 7)
    k.lathe([(0, h * 0.6), (r * 0.9, h * 0.6)], c, FABRIC, drink, 7)


CHIPS = {5: ("#C4242A", "#F0D9A8"), 10: ("#2159B4", "#F2E6C4"), 25: ("#1E8444", "#F2E6C4"), 50: ("#1B191F", "#F2D58A"), 100: ("#7E2C98", "#FFC63E")}    # body, spots
CHIP_H, CHIP_SIDES = 0.0055, 18


def chip_stack(k, c, n, value, r=0.0195, turn=0.0):
    """n chips like SM_Casino_Chip_<value> (build_casino_games_g09.py) on top of each other, without the number: a spot on every third side."""
    main, spot = (lin(q, 1.3) for q in CHIPS[value])
    c, b, up = V(c), 0.0008, V((0, 0, 1))
    P = [V((math.cos(turn + 2 * PI * i / CHIP_SIDES), math.sin(turn + 2 * PI * i / CHIP_SIDES), 0)) for i in range(CHIP_SIDES + 1)]
    for j in range(n):
        m, top = c + V((math.sin(j * 2.4 + turn), math.cos(j * 3.1), 0)) * 0.0007 + up * CHIP_H * j, j == n - 1
        for i, (p, q) in enumerate(zip(P, P[1:])):
            t = spot if (i + j * 2) % 3 == 0 else main
            z = up * (CHIP_H - (b if top else 0))
            k.poly([m + p * r, m + q * r, m + q * r + z, m + p * r + z], FABRIC, shade(t, 0.82 if j % 2 else 1.0), p + q)
            if top:
                h = up * CHIP_H
                k.poly([m + p * r + z, m + q * r + z, m + q * (r - b) + h, m + p * (r - b) + h], FABRIC, shade(t, 1.1), p + q + up * 2)
                k.poly([m + p * (r - b) + h, m + q * (r - b) + h, m + q * r * 0.73 + h, m + p * r * 0.73 + h], FABRIC, shade(t, 0.9), up)
        if top:
            k.poly([m + p * r * 0.73 + up * CHIP_H for p in P[:-1]], FABRIC, spot, up)


def chips(k, c, n=3, r=0.02, spread=0.06):
    for i in range(n):
        a = k.r.uniform(0, 6.28)
        h = k.r.randint(2, 9)
        p = V(c) + V((math.cos(a), math.sin(a), 0)) * k.r.uniform(0.3, 1) * spread
        chip_stack(k, p, h, k.r.choice([5, 10, 25, 50, 100]), r, a)


def card(k, c, yaw, face=True):
    a = V((math.cos(yaw), math.sin(yaw), 0))
    b, c = V((-a.y, a.x, 0)), V(c)
    k.poly([c + a * p * 0.045 + b * q * 0.031 for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))], FABRIC, IVORY if face else RED, (0, 0, 1))
    if face:
        t = k.r.choice([RED, DARK])
        k.poly([c + V((0, 0, 0.0015)) + a * p * 0.014 + b * q * 0.012 for p, q in ((-1, 0), (0, -1), (1, 0), (0, 1))], FABRIC, t, (0, 0, 1))


def plant(k, x, y, z, h=1.5, pot=lin("#A85A38", 1.2), leaves=8, tint=lin("#3D7A3A", 1.25), r=0.17):
    """Potted palm."""
    k.lathe([(r * 0.7, 0), (r * 0.95, r * 1.5), (r * 1.1, r * 1.55), (r * 1.1, r * 1.8), (r * 0.9, r * 1.8), (r * 0.85, r * 1.6), (0, r * 1.6)], (x, y, z), PAINT, pot, 10)
    b = V((x, y, z + r * 1.5))
    for i in range(leaves):
        a = i * 2.4 + k.r.uniform(-0.2, 0.2)
        L, up = h * k.r.uniform(0.35, 0.55), h * k.r.uniform(0.5, 0.85) - r
        d = V((math.cos(a), math.sin(a), 0))
        w = V((-d.y, d.x, 0))
        rows = []
        for j in range(5):
            t = j / 4
            p = b + d * L * t ** 1.3 + V((0, 0, up * (1.55 * t - 0.75 * t * t * t)))
            g = 0.10 * h * 0.6 * math.sin(PI * min(1, 0.12 + t * 0.88)) ** 0.8 + 0.006
            rows.append([p - w * g - V((0, 0, g * 0.35)), p, p + w * g - V((0, 0, g * 0.35))])
        k.sheet_of(rows, FABRIC, shade(tint, k.r.uniform(0.7, 1.25)), n=(0, 0, 1), two=True)


def frame(k, c, w, h, n, picture=None, rim=(BRASS, GOLD)):
    """Picture on a wall; n = (nx, ny)."""
    N, c = V((*n, 0)), V(c)
    e, Z = V((0, 0, 1)).cross(N), V((0, 0, 1))
    R = Matrix((e, N, Z)).transposed()
    for s in (-1, 1):
        k.box(c + e * s * w / 2 + N * 0.02, (0.05, 0.04, h + 0.05), *rim, rot=R, bevel=0.012)
        k.box(c + Z * s * h / 2 + N * 0.02, (w + 0.05, 0.04, 0.05), *rim, rot=R, bevel=0.012)
    t = picture or [k.r.choice(COLS), k.r.choice(COLS), k.r.choice(COLS)]
    k.grid(c - e * w / 2 - Z * h / 2 + N * 0.012, e * w, Z * h, FABRIC, t[0], N, 9)
    k.poly([c - e * w * 0.5 - Z * h * 0.5 + N * 0.014, c + e * w * 0.5 - Z * h * 0.5 + N * 0.014, c + e * w * 0.5 - Z * h * 0.12 + N * 0.014, c + e * w * 0.1 + Z * h * 0.05 + N * 0.014, c - e * w * 0.5 - Z * h * 0.2 + N * 0.014], FABRIC, t[1], N)
    k.lathe([(0, 0), (min(w, h) * 0.17, 0.001), (0, 0.002)], c + Z * h * 0.2 + e * w * 0.18 + N * 0.016, FABRIC, t[2], 12, rot=N.to_track_quat("Z", "Y").to_matrix())


def sconce(k, c, n, light="#FFD08A", metal=BRASSY):
    """Wall lamp with a glass shade."""
    N, c = V((*n, 0)), V(c)
    k.lathe([(0, 0), (0.05, 0.002), (0.05, 0.012), (0.02, 0.02), (0, 0.02)], c, BRASS, metal, 6, rot=N.to_track_quat("Z", "Y").to_matrix())
    k.pipe([c, c + N * 0.10 - V((0, 0, 0.05)), c + N * 0.14 + V((0, 0, 0.01))], 0.010, BRASS, metal, 4)
    k.lathe([(0.03, 0), (0.035, 0.012), (0.055, 0.12), (0.06, 0.13)], c + N * 0.14, BRASS, metal, 6)
    k.lathe([(0.0, 0.02), (0.052, 0.10), (0.062, 0.15), (0.04, 0.21), (0, 0.235)], c + N * 0.14, GLOW, lin(light), 6)


def chandelier(k, c, r=0.5, arms=8, light="#FFD08A", drop=0.35):
    c = V(c)
    k.pipe([c, c - V((0, 0, drop))], 0.012, BRASS, GOLD, 5)
    k.lathe([(0.0, -drop - 0.30), (0.03, -drop - 0.27), (0.07, -drop - 0.18), (0.03, -drop - 0.10), (0.05, -drop - 0.03), (0.015, -drop + 0.03)], c, BRASS, GOLD, 8)
    k.lathe([(0.10, 0), (0.09, -0.03), (0.02, -0.05)], c, BRASS, GOLD, 8)
    for i in range(arms):
        a = 2 * PI * i / arms
        d = V((math.cos(a), math.sin(a), 0))
        b = c - V((0, 0, drop + 0.15))
        k.pipe([b, b + d * r * 0.4 - V((0, 0, 0.09)), b + d * r * 0.85 - V((0, 0, 0.04)), b + d * r + V((0, 0, 0.04))], 0.010, BRASS, GOLD, 4)
        e = b + d * r + V((0, 0, 0.04))
        k.lathe([(0.0, 0), (0.05, 0.012), (0.035, 0.03)], e, BRASS, GOLD, 5)
        k.lathe([(0.0, 0.02), (0.045, 0.06), (0.05, 0.10), (0.025, 0.15), (0, 0.16)], e, GLOW, lin(light), 6)
        q = c - V((0, 0, drop + 0.02))
        for t in (0.33, 0.67):                                   # strings of glass drops
            k.lathe([(0, -0.03), (0.013, 0), (0, 0.02)], q.lerp(e, t) - V((0, 0, 0.10 * math.sin(PI * t))), GLASS, lin("#EAF2F5"), 4)


def life_ring(k, c, n, r=0.30, tint=RED):
    N, c = V(n).normalized(), V(c)
    a = N.cross(V((0, 0, 1))).normalized()
    b = N.cross(a)
    m = 16
    for q in range(4):
        P = [c + (a * math.cos(2 * PI * (q * 4 + i) / m) + b * math.sin(2 * PI * (q * 4 + i) / m)) * r for i in range(5)]
        k.pipe(P[:4], 0.06, FABRIC, IVORY, 6)
        k.pipe(P[3:], 0.063, FABRIC, tint, 6)
    k.pipe([c + (a * math.cos(2 * PI * i / m) + b * math.sin(2 * PI * i / m)) * (r + 0.065 + 0.02 * math.cos(4 * 2 * PI * i / m)) for i in range(m)], 0.008, FABRIC, STRAW, 4, closed=True)


def sofa(k, L, tint=WINE, wood=MAHOG, depth=0.78, solid=True):
    """Buttoned sofa of length L along x, back at y = 0, looks to -y. Use inside at()."""
    k.box((0, -depth / 2, 0.14), (L, depth - 0.06, 0.10), VARNISH, wood, bevel=0.02)
    n = max(1, round(L / 0.62))
    for i in range(n):
        k.cushion(((i + 0.5) * L / n - L / 2, -depth / 2 - 0.05, 0.31), (L / n - 0.015, depth - 0.12, 0.26), tint=shade(tint, k.r.uniform(0.9, 1.12)), seg=3)
    k.cushion((0, -0.12, 0.62), (L, 0.24, 0.62), tint=tint, seg=4, rot=(-0.14, 0, 0))
    for i in range(n * 2):
        for z in (0.58, 0.76):
            k.lathe([(0, 0), (0.016, 0.004), (0, 0.012)], ((i + 0.5 + (0.25 if z > 0.6 else -0.0)) * L / (n * 2) - L / 2, -0.245 + (z - 0.6) * 0.1, z), BRASS, GOLD, 5, rot=(PI / 2, 0, 0))
    for s in (-1, 1):
        k.cushion((s * (L / 2 + 0.05), -depth / 2, 0.42), (0.18, depth, 0.52), tint=shade(tint, 0.95), seg=3)
        k.lathe([(0.03, 0), (0.045, 0.09)], (s * (L / 2 - 0.05), -depth + 0.1, 0), VARNISH, wood, 7)
    if solid:
        k.solid((0, -depth / 2, 0.45), (L + 0.24, depth, 0.9))


def bottles(k, x0, x1, y, z, along="x", every=0.115, tints=None):
    """A row of different bottles."""
    n = max(1, int((x1 - x0) / every))
    pal = tints or ["#2F5A33", "#7A4A1E", "#A8752A", "#8E1F28", "#D8D4C0", "#2B4F78", "#C7A13A", "#4A2A5A"]
    for i in range(n):
        if k.r.random() < 0.08:
            continue
        t = x0 + (i + 0.5) * (x1 - x0) / n + k.r.uniform(-0.01, 0.01)
        q = y + k.r.uniform(-0.02, 0.02)
        c, h, r = (t, q, z) if along == "x" else (q, t, z), k.r.uniform(0.22, 0.33), k.r.uniform(0.031, 0.042)
        k.lathe([(r, 0), (r, h * 0.58), (r * 0.36, h * 0.76), (r * 0.42, h), (0, h)], c, GLASS, lin(k.r.choice(pal), 1.35), 6)
        if k.r.random() < 0.7:
            k.lathe([(r + 0.0015, h * 0.15), (r + 0.0015, h * 0.45)], c, FABRIC, k.r.choice([IVORY, STRAW, RED, NAVY]), 6)


def slot_machine(k, tint, light, name="777"):
    """Looks to +y, back at y = 0, 0.68 wide. Use inside at()."""
    d = 0.56
    k.box((0, d / 2, 0.36), (0.64, d, 0.72), VARNISH, tint, bevel=0.03, skip="z")
    k.box((0, d + 0.004, 0.36), (0.50, 0.02, 0.52), PAINT, shade(tint, 1.5), bevel=0.012)
    k.lathe([(0, 0), (0.15, 0.002), (0.15, 0.012), (0, 0.014)], (0, d + 0.012, 0.38), BRASS, GOLD, 12, rot=(-PI / 2, 0, 0))
    k.text("$", 0.22, (0, d + 0.028, 0.38), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.004, PAINT, RED, 0.012)
    k.box((0, d - 0.02, 0.76), (0.66, 0.24, 0.08), BRASS, GOLD, bevel=0.02, rot=(-0.35, 0, 0))
    for i in range(4):
        k.lathe([(0.026, 0), (0.026, 0.02), (0, 0.025)], (-0.21 + i * 0.11, d + 0.0, 0.805), GLOW, lin(("#FF5A3A", "#FFD040", "#50E070", "#50A0FF")[i]), 7, rot=(-0.35, 0, 0))
    k.box((0, 0.22, 1.08), (0.60, 0.40, 0.66), VARNISH, tint, bevel=0.03)
    k.box((0, 0.425, 1.08), (0.52, 0.02, 0.40), FABRIC, DARK, bevel=0)
    for x in (-0.24, -0.08, 0.08, 0.24):
        k.box((x, 0.455, 1.08), (0.022, 0.03, 0.42), BRASS, GOLD, bevel=0)
    pal = [RED, lin("#D9A93A", 1.3), GREEN, lin("#7A3F86", 1.4), NAVY]
    for i in range(3):
        x = -0.16 + i * 0.16
        k.lathe([(0.12, -0.066), (0.12, 0.066)], (x, 0.335, 1.08), FABRIC, IVORY, 14, rot=(0, PI / 2, 0))
        for z in (-0.095, 0.0, 0.095):
            g = k.r.choice(pal)
            m, w0 = k.r.choice([(4, 0), (3, PI / 2), (8, 0), (5, PI / 2)])
            k.poly([(x + 0.040 * math.cos(w0 + 2 * PI * w / m), 0.462 - abs(z) * 0.16, 1.08 + z + 0.040 * math.sin(w0 + 2 * PI * w / m)) for w in range(m)], FABRIC, g, (0, 1, 0))
    
    for z in (0.86, 1.30):
        k.box((0, 0.44, z), (0.54, 0.03, 0.035), BRASS, GOLD, bevel=0.008)
    # the lit head
    arc = [(-0.31, 1.42), (-0.31, 1.56), (-0.24, 1.70), (-0.12, 1.78), (0, 1.81), (0.12, 1.78), (0.24, 1.70), (0.31, 1.56), (0.31, 1.42)]
    for y, n in ((0.36, 1), (0.06, -1)):
        k.poly([(x, y, z) for x, z in arc], GLOW if n > 0 else VARNISH, shade(lin(light), 0.30) if n > 0 else tint, (0, n, 0))
    sweep(k, [(x, 0.21, z) for x, z in arc], [(-0.02, -0.16), (0.012, -0.16), (0.012, 0.16), (-0.02, 0.16)], VARNISH, tint, up=V((0, 1, 0)))
    bulb_row(k, [(x, 0.375, z) for x, z in arc], every=0.125, r=0.018, tints=["#FFE0A0", light])
    k.text(name, 0.20, (0, 0.365, 1.58), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.012, GLOW, lin("#FFF0C0"), 0.008)
    k.pipe([(-0.33, 0.25, 0.95), (-0.40, 0.25, 0.97), (-0.41, 0.27, 1.32)], 0.014, BRASS, CHROME, 6)
    k.ball((-0.41, 0.27, 1.35), 0.038, VARNISH, RED, 8)
    k.box((0, d + 0.05, 0.13), (0.42, 0.12, 0.05), BRASS, GOLD, bevel=0.012)
    k.solid((0, 0.29, 0.88), (0.68, 0.58, 1.76))


FELT_WHITE = shade(IVORY, 0.25)                                     # white print under the table lamps: full ivory burns out in the game


def dice_table(k, shortest=0.0):
    """In the dealer's own space: he stands at 0 and looks to +x. Felt exactly 0.95 high, 1.35 deep, 1.70 long. shortest: no panels on sides shorter than this."""
    x0, x1, y0, y1, h = 0.255, 1.605, -0.85, 0.85, 0.95
    c = ((x0 + x1) / 2, 0)
    ch = 0.22
    ring = lambda q: [(x0 + q, y0 + ch, 0), (x0 + ch, y0 + q, 0), (x1 - ch, y0 + q, 0), (x1 - q, y0 + ch, 0), (x1 - q, y1 - ch, 0), (x1 - ch, y1 - q, 0), (x0 + ch, y1 - q, 0), (x0 + q, y1 - ch, 0)]
    up = lambda P, z: [(p[0], p[1], z) for p in P]
    k.poly(up(ring(0.07), h), FABRIC, GREEN, (0, 0, 1))
    sweep(k, up(ring(0.045), h - 0.11), [(-0.045, 0), (0.045, 0), (0.045, 0.13), (0.02, 0.155), (-0.02, 0.155), (-0.045, 0.13)], FABRIC, WALNUT, closed=True)
    sweep(k, up(ring(0.03), h - 0.24), rect(0.05, 0.14), VARNISH, MAHOG, closed=True)
    sweep(k, up(ring(0.012), h - 0.20), rect(0.02, 0.025), BRASS, GOLD, closed=True)
    body = ring(0.20)
    sweep(k, up(body, 0.09), rect(0.03, h - 0.33), VARNISH, shade(MAHOG, 0.9), closed=True)
    sweep(k, up(ring(0.16), 0.0), rect(0.08, 0.10), VARNISH, WALNUT, closed=True)
    for p, q in zip(body, body[1:] + body[:1]):                    # raised panels
        a, b = V(p), V(q)
        L = (b - a).length
        if L < shortest:
            continue
        e = (b - a) / L
        N = V((e.y, -e.x, 0))
        for i in range(max(1, round(L / 0.4))):
            n = max(1, round(L / 0.4))
            m = a + e * L * (i + 0.5) / n + N * 0.02 + V((0, 0, 0.40))
            k.box(m, (L / n - 0.10, 0.02, 0.44), VARNISH, shade(MAHOG, 1.35), rot=Matrix((e, -N, V((0, 0, 1)))).transposed(), bevel=0.008)
    k.pipe(up(ring(0.07), 0.16), 0.018, BRASS, GOLD, 6, closed=True)
    z = h + 0.003                                                   # the print on the felt
    for w, t in ((0.0, GOLD),):
        L = [(0.42, -0.62), (1.42, -0.62), (1.42, 0.62), (0.42, 0.62)]
        for (a, b), (e, f) in zip(L, L[1:] + L[:1]):
            k.box(((a + e) / 2, (b + f) / 2, z), (abs(e - a) + 0.012, abs(f - b) + 0.012, 0.002), FABRIC, t, bevel=0)
        for y in (-0.31, 0.31):
            k.box((0.92, y, z), (1.0, 0.010, 0.002), FABRIC, t, bevel=0)
    for y, t in ((-0.465, "7+"), (0.465, "7-")):
        k.text(t, 0.24, (0.95, y, z), (0, 1, 0), (-1, 0, 0), (0, 0, 1), 0.001, FABRIC, FELT_WHITE, 0.004)
    for a in range(24):
        p, q = a * PI / 12, (a + 1) * PI / 12
        k.poly([(0.92 + g * math.cos(w), g * math.sin(w), z) for g, w in ((0.24, p), (0.25, p), (0.25, q), (0.24, q))], FABRIC, RED, (0, 0, 1))
    for w, v in ((0.047, 0.055), (0.0, 0.012)):                      # where the player's stake lies (DiceDealer.cpp: StakeSpot)
        for i in range(20):
            p, q = i * PI / 10, (i + 1) * PI / 10
            k.poly([(1.27 + g * math.cos(u), g * math.sin(u), z) for g, u in ((w, p), (v, p), (v, q), (w, q))], FABRIC, GOLD, (0, 0, 1))
    chip_tray(k, 0.392, 0, h, 0.52, 8)
    chips(k, (1.36, -0.45, h + 0.002), 5, 0.021, 0.09)
    chips(k, (1.40, 0.40, h + 0.002), 4, 0.021, 0.08)
    k.solid((c[0], 0, h / 2), (x1 - x0, y1 - y0, h))


def fortune_wheel(k, r=0.78, moving=True):
    """Looks to -y, stands on z = 0, back at y = 0. Use inside at(). moving=False: without disc, hub and pointer (SM_Casino_Wheel*)."""
    c, n = V(WHEEL_HUB), 16
    pal = [COLS[i] for i in (0, 2, 3, 1, 4, 5, 6, 8)]
    for i in range(n if moving else 0):
        a, b = 2 * PI * i / n, 2 * PI * (i + 1) / n
        P = lambda q, w: c + V((q * math.cos(w), 0, q * math.sin(w)))
        m = (a + b) / 2
        k.poly([P(0.13, a), P(r * 0.92, a), P(r * 0.92, m), P(r * 0.92, b), P(0.13, b)], FABRIC, pal[i % 8], (0, -1, 0))
        q = c + V((math.cos(m), 0, math.sin(m))) * r * 0.66 + V((0, -0.004, 0))
        rr = V((-math.sin(m), 0, math.cos(m)))
        k.text(("10", "5", "50", "2", "20", "5", "100", "0")[i % 8], 0.13, q, -rr, (math.cos(m), 0, math.sin(m)), (0, -1, 0), 0.002, FABRIC, IVORY if i % 8 != 7 else DARK, 0.004)
        k.pipe([P(r * 0.92, a) + V((0, 0.01, 0)), P(r * 0.92, a) - V((0, 0.05, 0))], 0.012, BRASS, GOLD, 5, caps=True)
        k.poly([P(0.13, b), P(r * 0.92, b), P(r * 0.92, a), P(0.13, a)], VARNISH, WALNUT, (0, 1, 0)) if False else None
    ring = [c + V((math.cos(2 * PI * i / 32), 0, math.sin(2 * PI * i / 32))) * r for i in range(32)]
    k.pipe(ring, 0.075, VARNISH, MAHOG, 8, closed=True)
    bulb_row(k, [p - V((0, 0.075, 0)) for p in ring + ring[:1]], every=0.153, r=0.022, tints=["#FFE8B0", "#FF8040"])
    if moving:
        k.lathe([(0, 0), (0.15, 0.0), (0.13, 0.04), (0.05, 0.06), (0.03, 0.11), (0, 0.12)], c, BRASS, GOLD, 14, rot=(PI / 2, 0, 0))
    k.box(c + V((0, 0.08, 0)), (0.16, 0.10, 0.16), VARNISH, WALNUT)
    if moving:
        k.poly([c + V((p, -0.09, q)) for p, q in ((-0.05, r + 0.10), (0.05, r + 0.10), (0, r - 0.10))], BRASS, RED, (0, -1, 0))
    else:                                                           # board behind the disc, bracket of the pointer (it swings sideways)
        k.poly([p + (c - p) * 0.05 + V((0, 0.01, 0)) for p in ring], VARNISH, WALNUT, (0, -1, 0))
        h = V(WHEEL_HINGE)
        k.box(h + V((0, 0.005, 0.045)), (0.040, 0.070, 0.014), BRASS, GOLD, bevel=0.003)
        k.box(h + V((0, -0.024, 0.014)), (0.040, 0.012, 0.076), BRASS, GOLD, bevel=0.003)
        k.lathe([(0.013, 0), (0.013, 0.005), (0, 0.010)], h + V((0, -0.030, 0)), BRASS, CHROME, 8, rot=(PI / 2, 0, 0))
        k.lathe([(0.022, 0), (0.016, 0.016), (0, 0.016)], h + V((0, 0.032, 0)), BRASS, GOLD, 8, rot=(PI / 2, 0, 0))
    k.box(c + V((0, 0.02, r + 0.13)), (0.30, 0.20, 0.10), VARNISH, WALNUT, bevel=0.02)
    for s in (-1, 1):
        k.box((s * 0.34, -0.16, 0.74), (0.10, 0.09, 1.45), VARNISH, WALNUT, bevel=0.015, rot=(0, -s * 0.16, 0))
        k.box((s * 0.46, -0.26, 0.06), (0.14, 0.50, 0.12), VARNISH, WALNUT, bevel=0.02)
    k.box((0, -0.18, 0.30), (0.75, 0.06, 0.10), VARNISH, WALNUT, bevel=0.012)
    k.solid((0, -0.24, 1.15), (1.6, 0.48, 2.3))


# ---------------------------------------------------------------- the games that are played (G-09). What turns are meshes of their own:
# build_casino_games_g09.py. Their places in the at() space of the machine, metres:
SLOT_REELS, SLOT_LEVER, SLOT_SIREN = [(x, 0.335, 1.08) for x in (-0.16, 0.0, 0.16)], (-0.365, 0.25, 0.95), (0.0, 0.21, 1.836)
WHEEL_HUB, WHEEL_HINGE = (0.0, -0.24, 1.42), (0.0, -0.35, 2.30)
ROULETTE_HUB, BOWL = (0.72, 0.0, 0.92), 0.38
SIREN_DOME = [(0.052, 0), (0.052, 0.028), (0.045, 0.052), (0.026, 0.068), (0, 0.073)]
REDS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
CHIP_TINTS = [tuple(lin(q, 1.3) for q in CHIPS[v]) for v in (5, 10, 25, 50, 100)]


def pad(k, pts, z, slot=FABRIC, tint=WALNUT, r=0.04, closed=False, studs=0.07):
    """Upholstered rim along pts (x, y), stuffed round and nailed down on its outer side; z: the felt."""
    prof = [(-r, -0.11), (-r * 1.05, 0.0), (-r * 0.9, 0.026), (-r * 0.45, 0.043), (r * 0.1, 0.047), (r * 0.6, 0.039), (r * 0.95, 0.018), (r, -0.01)]
    P = [V((*p, z)) for p in pts]
    n, rows = len(P), []
    for i in range(n + closed):
        d = (P[(i + 1) % n] if closed or i < n - 1 else P[i]) - (P[i - 1] if closed or i else P[i])
        w = V((-d.y, d.x, 0)).normalized()
        rows.append([P[i % n] + w * a + V((0, 0, b)) for a, b in prof])
    c = sum(P, V((0, 0, 0))) / n
    k.sheet_of(rows, slot, tint, outward=c)
    if not closed:
        for q, o in ((rows[0], P[0] - P[1]), (rows[-1], P[-1] - P[-2])):
            k.poly(q, slot, tint, o)
    for a, b in zip(rows, rows[1:]):
        a, b = a[0].lerp(a[1], 0.25), b[0].lerp(b[1], 0.25)
        m = round((b - a).length / studs) if studs else 0
        N = V((a.y - b.y, b.x - a.x, 0)).normalized() * -1.0
        for i in range(m):
            k.lathe([(0.008, 0), (0, 0.006)], a.lerp(b, (i + 0.5) / m) + N * 0.001, BRASS, GOLD, 5, rot=N.to_track_quat("Z", "Y").to_matrix())


def panelled(k, ring, h, every=0.42, deep=0.20, rail=0.07):
    """Wooden body of a gaming table under a rim: apron, panels, plinth and foot rail. ring(q) = its outline (x, y) moved q inwards, anticlockwise."""
    up = lambda P, z: [(p[0], p[1], z) for p in P]
    sweep(k, up(ring(0.03), h - 0.24), rect(0.05, 0.14), VARNISH, MAHOG, closed=True)
    sweep(k, up(ring(0.012), h - 0.20), rect(0.02, 0.025), BRASS, GOLD, closed=True)
    body = ring(deep)
    sweep(k, up(body, 0.09), rect(0.03, h - 0.33), VARNISH, shade(MAHOG, 0.9), closed=True)
    sweep(k, up(ring(deep - 0.04), 0.0), rect(0.08, 0.10), VARNISH, WALNUT, closed=True)
    for p, q in zip(body, body[1:] + body[:1]):
        a, b = V((*p, 0)), V((*q, 0))
        L = (b - a).length
        if L < 0.12:
            continue
        e, n = (b - a) / L, max(1, round(L / every))
        N, R = V((e.y, -e.x, 0)), Matrix((e, V((-e.y, e.x, 0)), V((0, 0, 1)))).transposed()
        for i in range(n):
            m = a + e * L * (i + 0.5) / n + N * 0.02 + V((0, 0, h / 2 - 0.07))
            k.box(m, (L / n - 0.08, 0.02, h - 0.51), VARNISH, shade(MAHOG, 1.35), rot=R, bevel=0.008, skip="Y")
            k.box(m + N * 0.012, ((L / n - 0.08) * 0.68, 0.012, h - 0.63), VARNISH, shade(MAHOG, 1.05), rot=R, bevel=0, skip="Y")
        for t in ([0.0] if L < 0.3 else [0.0, 1.0]):                   # turned half columns
            k.lathe([(0.030, 0.10), (0.030, 0.17), (0.017, 0.20), (0.026, h * 0.38), (0.018, h - 0.33), (0.030, h - 0.30), (0.030, h - 0.24)], a.lerp(b, t) + N * 0.012, VARNISH, WALNUT, 6)
    foot = up(ring(rail), 0.16)
    k.pipe(foot, 0.018, BRASS, GOLD, 6, closed=True)


def chip_tray(k, x, y, z, L, rows=7, along="y"):
    """Low tray with lying rolls of chips, the middle of its underside at (x, y, z)."""
    arc = [V((0, math.cos(a), math.sin(a))) * 0.0195 for a in [PI * q / 9 for q in range(10)]]      # the upper half is all one sees
    with at(k, x, y, z, 0 if along == "y" else 90):
        k.box((0, 0, 0.010), (0.092, L, 0.020), VARNISH, WALNUT, bevel=0.004, skip="z")
        for s in (-1, 1):
            k.box((0, s * (L / 2 - 0.004), 0.016), (0.092, 0.008, 0.032), BRASS, GOLD, bevel=0, skip="z")
        w = (L - 0.02) / rows
        for i in range(rows):
            (t, spot), c = CHIP_TINTS[i * 3 % 5], V((0, -L / 2 + 0.01 + (i + 0.5) * w, 0.021))
            for q in range(7):                                       # the spots of the chips do not line up
                a, b = V((-0.042 + 0.012 * q, 0, 0)), V((-0.030 + 0.012 * q, 0, 0))
                for s, (p, o) in enumerate(zip(arc, arc[1:])):
                    k.poly([c + p + a, c + o + a, c + o + b, c + p + b], FABRIC, shade(spot if (s + q * 2 + i) % 3 == 0 else t, 0.85 if q % 2 else 1.0), p + o)
            for e in (-1, 1):
                k.poly([c + p + V((e * 0.042, 0, 0)) for p in arc], FABRIC, t, (e, 0, 0))
                k.poly([c + p * 0.73 + V((e * 0.0422, 0, 0)) for p in arc], FABRIC, spot, (e, 0, 0))


def drape(k, a, b, z0, z1, n, tint=RED, folds=4):
    """Heavy curtain at the wall, gathered towards a by a golden cord. a, b: (x, y) of its upper edge; n: the way it looks."""
    a, b, N, m = V((*a, 0)), V((*b, 0)), V((*n, 0)), folds * 2
    rows = []
    for t, w in ((0, 1.0), (0.3, 0.92), (0.52, 0.62), (0.62, 0.42), (0.72, 0.50), (1.0, 0.62)):
        rows.append([a.lerp(b, i / m * w) + N * (0.03 + 0.022 * (i % 2)) + V((0, 0, lerp(z1, z0, t))) for i in range(m + 1)])
    k.sheet_of(rows, FABRIC, tint, n=N)
    k.pipe([p + N * 0.012 for p in rows[3]][::2], 0.012, BRASS, GOLD, 5)
    k.lathe([(0, -0.13), (0.022, -0.10), (0.014, -0.02), (0, 0)], rows[3][2] + N * 0.03, FABRIC, GOLD, 5)


def rosette(k, c, r=0.36):
    """Plaster under the ceiling where a lamp hangs."""
    k.lathe([(r, 0), (r * 0.96, -0.022), (r * 0.70, -0.026), (r * 0.66, -0.042), (r * 0.36, -0.046), (r * 0.30, -0.030)], c, PAINT, IVORY, 20)
    for q in range(10):
        a = q * PI / 5
        k.lathe([(0.030, 0), (0, -0.014)], V(c) + V((r * 0.51 * math.cos(a), r * 0.51 * math.sin(a), -0.042)), BRASS, GOLD, 5)


def borne(k, x, y, z, r=0.60, tint=WINE):
    """Round settee with a palm in its back."""
    k.lathe([(r - 0.10, 0), (r - 0.10, 0.10), (r - 0.04, 0.12), (r - 0.04, 0.16)], (x, y, z), VARNISH, MAHOG, 16)
    k.lathe([(r - 0.05, 0.15), (r, 0.22), (r, 0.36), (r - 0.05, 0.43), (r - 0.20, 0.45), (0.27, 0.42)], (x, y, z), FABRIC, tint, 16)
    k.lathe([(0.31, 0.41), (0.29, 0.60), (0.24, 0.86), (0.20, 0.92), (0.13, 0.92)], (x, y, z), FABRIC, shade(tint, 1.15), 16)
    k.lathe([(0.23, 0.905), (0.25, 0.92), (0.23, 0.94), (0.14, 0.94)], (x, y, z), VARNISH, MAHOG, 16)
    for q in range(10):
        a = q * PI / 5
        k.lathe([(0.014, 0), (0, 0.010)], (x + 0.272 * math.cos(a), y + 0.272 * math.sin(a), z + 0.70), BRASS, GOLD, 5, rot=V((math.cos(a), math.sin(a), 0.18)).to_track_quat("Z", "Y").to_matrix())
    plant(k, x, y, z + 0.86, 0.95, pot=GOLD, leaves=9, r=0.11)
    k.solid((x, y, z + 0.45), (r * 1.7, r * 1.7, 0.9))


def bank_lamp(k, x, y, z):
    """Green desk lamp, its light falls to -y. Use inside at()."""
    k.lathe([(0.055, 0), (0.05, 0.012), (0.012, 0.02), (0.010, 0.27), (0, 0.28)], (x, y, z), BRASS, GOLD, 8)
    k.pipe([(x, y, z + 0.27), (x, y - 0.06, z + 0.30)], 0.007, BRASS, GOLD, 4)
    prof = [(-0.055, -0.045), (-0.045, 0.0), (0.0, 0.028), (0.045, 0.0), (0.055, -0.045)]
    k.sheet_of([[V((x + e, y - 0.06 + a, z + 0.30 + b)) for a, b in prof] for e in (-0.11, 0.11)], GLASS, lin("#1F7A46", 1.3), outward=(x, y - 0.06, z + 0.27), two=True)
    k.pipe([(x - 0.09, y - 0.06, z + 0.29), (x + 0.09, y - 0.06, z + 0.29)], 0.012, GLOW, shade(lin("#FFE2A8"), 0.8), 5, caps=True)


def deck_chair(k, tints=(IVORY, RED)):
    """Folding canvas chair, looks to +x. Use inside at()."""
    for s in (-1, 1):
        k.pipe([(0.62, s * 0.29, 0.03), (-0.50, s * 0.29, 0.92)], 0.018, VARNISH, OAK, 4, caps=True)
        k.pipe([(-0.42, s * 0.25, 0.03), (0.50, s * 0.25, 0.36)], 0.018, VARNISH, OAK, 4, caps=True)
        k.pipe([(-0.18, s * 0.33, 0.56), (0.32, s * 0.33, 0.50)], 0.020, VARNISH, OAK, 4, caps=True)
        k.pipe([(0.28, s * 0.32, 0.50), (0.30, s * 0.30, 0.22)], 0.013, VARNISH, OAK, 4)
    for x, z in ((0.50, 0.36), (-0.50, 0.92), (-0.42, 0.04)):
        k.pipe([(x, -0.29, z), (x, 0.29, z)], 0.016, VARNISH, OAK, 4, caps=True)
    line = [(0.50, 0.375), (0.30, 0.28), (0.05, 0.27), (-0.18, 0.40), (-0.36, 0.66), (-0.50, 0.935)]
    for q in range(4):
        k.sheet_of([[(x, -0.24 + 0.12 * (q + e), z) for x, z in line] for e in (0, 1)], FABRIC, tints[q % 2], n=(0.4, 0, 1), two=True)
    k.solid((0.05, 0, 0.45), (1.15, 0.7, 0.9))


def flower_box(k, x, y, z, L):
    """Geraniums at the rail, L long."""
    k.box((x, y, z + 0.13), (L, 0.24, 0.26), VARNISH, MAHOG, bevel=0.015, skip="z")
    k.box((x, y, z + 0.235), (L + 0.03, 0.27, 0.03), BRASS, GOLD, bevel=0)
    n = max(3, round(L / 0.20))
    for i in range(n):
        p = V((x + ((i + 0.5) / n - 0.5) * (L - 0.06), y + (0.04 if i % 2 else -0.04), z + 0.25))
        k.lathe([(0.02, 0), (0.12, 0.07), (0.08, 0.14), (0, 0.16)], p, FABRIC, shade(lin("#2F7A36", 1.2), k.r.uniform(0.75, 1.15)), 6)
        for q in range(2):
            a = i * 1.3 + q * 2.6
            k.lathe([(0, -0.03), (0.052, 0), (0, 0.038)], p + V((0.055 * math.cos(a), 0.055 * math.sin(a), 0.165 + 0.03 * (q % 2))), FABRIC, k.r.choice([RED, RED, lin("#E2567A", 1.3), IVORY]), 5)


def billiard_lamp(k, x, y, z, top):
    """Green lamp over a table, its lower edge at z, hung from top."""
    k.pipe([(x, y, top), (x, y, z + 0.16)], 0.008, BRASS, GOLD, 4)
    k.lathe([(0.03, 0.16), (0.07, 0.14), (0.20, 0.0), (0.21, -0.01)], (x, y, z), PAINT, GREEN, 14)
    k.lathe([(0.21, -0.01), (0.06, 0.12)], (x, y, z), FABRIC, IVORY, 14, inside=True)
    k.ball((x, y, z + 0.01), 0.05, GLOW, lin("#FFE2A8"), 8)


def slot_cabinet(k, tint, light, name="777"):
    """One-armed bandit without its drums, lever and win light. Looks to +y, back at y = 0, 0.66 wide. Use inside at()."""
    d, hot, night, slope = 0.56, lin(light), shade(DARK, 0.3), 0.416
    X = lambda prof, x0, x1, slot, t: sweep(k, [(x0, 0, 0), (x1, 0, 0)], prof, slot, t)       # an outline (y, z) drawn from x0 to x1
    B = lambda c, s, slot=BRASS, t=GOLD, **q: k.box(c, s, slot, t, **{"bevel": 0, **q})
    # lower half: door with a medal, tray for the winnings
    B((0, 0.27, 0.04), (0.58, 0.50, 0.08), VARNISH, DARK, skip="zZy")
    k.box((0, d / 2, 0.40), (0.64, d, 0.64), VARNISH, tint, bevel=0.03, skip="zy")
    k.box((0, d + 0.004, 0.50), (0.50, 0.02, 0.36), VARNISH, shade(tint, 1.5), bevel=0.012, skip="y")
    for q in (-1, 1):
        B((q * 0.235, d + 0.016, 0.50), (0.010, 0.008, 0.33), skip="y")
        B((0, d + 0.016, 0.50 + q * 0.165), (0.48, 0.008, 0.010), skip="y")
    k.lathe([(0.135, 0), (0.135, 0.008), (0.118, 0.016), (0.110, 0.009), (0, 0.011)], (0, d + 0.013, 0.50), BRASS, GOLD, 16, rot=(-PI / 2, 0, 0))
    k.text("$", 0.20, (0, d + 0.0225, 0.50), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.006, PAINT, RED, 0.012)
    B((0, d + 0.004, 0.235), (0.30, 0.012, 0.10), FABRIC, night, skip="y")
    X([(d, 0.285), (d + 0.030, 0.279), (d + 0.030, 0.291), (d, 0.302)], -0.17, 0.17, BRASS, GOLD)
    X([(d, 0.120), (0.700, 0.120), (0.700, 0.136), (d, 0.150)], -0.21, 0.21, BRASS, BRASSY)
    X([(0.692, 0.116), (0.706, 0.116), (0.730, 0.190), (0.724, 0.200), (0.712, 0.196)], -0.225, 0.225, BRASS, GOLD)
    for q in (-1, 1):
        k.poly([(q * 0.225, y, z) for y, z in ((d, 0.118), (0.706, 0.118), (0.730, 0.193), (d, 0.232))], BRASS, GOLD, (q, 0, 0))
        k.poly([(q * 0.212, y, z) for y, z in ((d, 0.118), (0.700, 0.118), (0.718, 0.193), (d, 0.232))], BRASS, BRASSY, (-q, 0, 0))
        X([(d, 0.222), (0.718, 0.187), (0.730, 0.194), (d, 0.236)], q * 0.2185 - 0.0085, q * 0.2185 + 0.0085, BRASS, GOLD)
        B((q * 0.165, d + 0.012, 0.225), (0.020, 0.024, 0.12), skip="y")
    for x, y, z in ((-0.09, 0.66, 0.140), (-0.06, 0.645, 0.143), (0.05, 0.655, 0.141), (0.12, 0.62, 0.144), (0.085, 0.63, 0.1445)):
        k.lathe([(0.016, 0), (0.016, 0.004), (0, 0.004)], (x, y, z), BRASS, GOLD, 8, rot=(k.r.uniform(-0.12, 0.12), k.r.uniform(-0.12, 0.12), 0))
    # sloping desk with the buttons
    X([(0.40, 0.70), (0.640, 0.70), (0.665, 0.725), (0.665, 0.750), (0.450, 0.845), (0.40, 0.845)], -0.330, 0.330, VARNISH, shade(tint, 0.55))
    X([(0.655, 0.712), (0.676, 0.718), (0.680, 0.752), (0.660, 0.764)], -0.335, 0.335, BRASS, GOLD)
    for i, x in enumerate((0.22, 0.13, 0.04, -0.05, -0.19)):
        g, c = (1.0 if i < 4 else 1.6), (x, 0.560, 0.7985)
        k.lathe([(0.034 * g, -0.002), (0.034 * g, 0.007), (0.026 * g, 0.010)], c, BRASS, GOLD, 10, rot=(-slope, 0, 0))
        k.lathe([(0.026 * g, 0.004), (0.025 * g, 0.018), (0.016 * g, 0.023), (0, 0.024)], c, GLOW, shade(lin(("#3080FF", "#30D860", "#FFB820", "#F4F0E0", "#FF2010")[i]), 0.25), 10, rot=(-slope, 0, 0))
    # upper half: a real hollow for the drums
    for q in (-1, 1):
        k.box((q * 0.277, 0.245, 1.075), (0.054, 0.45, 0.67), VARNISH, tint, bevel=0.012, skip="yz")
        k.grid((q * 0.25, 0.17, 0.935), (0, 0.275, 0), (0, 0, 0.29), FABRIC, night, (-q, 0, 0), 9)
        k.pipe([(q * 0.303, 0.474, 0.79), (q * 0.303, 0.474, 1.385)], 0.007, GLOW, shade(hot, 0.30), 5)
        for z in (0.79, 1.385):
            k.lathe([(0.011, -0.012), (0.011, 0.012), (0, 0.014)], (q * 0.303, 0.474, z), BRASS, GOLD, 6)
        B((q * 0.2535, 0.478, 1.08), (0.017, 0.022, 0.236), skip="y")
        B((q * 0.08, 0.468, 1.08), (0.018, 0.024, 0.200), skip="zZ")
        sweep(k, [(q * 0.278, 0.468, 1.08), (q * 0.278, 0.486, 1.08)], [(-0.014 * q, 0.018), (-0.014 * q, -0.018), (0.015 * q, 0)], GLOW, shade(lin("#FF2A18"), 0.35))      # the line that counts
    k.grid((-0.25, 0.17, 0.935), (0.50, 0, 0), (0, 0, 0.29), FABRIC, night, (0, 1, 0), 9)
    k.grid((-0.25, 0.17, 0.935), (0.50, 0, 0), (0, 0.275, 0), FABRIC, night, (0, 0, 1), 9)
    k.grid((-0.25, 0.17, 1.225), (0.50, 0, 0), (0, 0.275, 0), FABRIC, night, (0, 0, -1), 9)
    for z0, z1 in ((0.80, 0.98), (1.18, 1.41)):
        B((0, 0.4575, (z0 + z1) / 2), (0.512, 0.025, z1 - z0), VARNISH, shade(tint, 1.25), skip="y")
        B((0, 0.478, 1.188 if z0 > 1 else 0.972), (0.524, 0.022, 0.018), skip="y")
    B((0.03, 0.473, 0.905), (0.40, 0.008, 0.070), FABRIC, DARK, skip="y")
    for i in range(5):
        x = 0.19 - i * 0.08
        k.poly([(x + a, 0.4785, 0.905 + b) for a, b in ((-0.022, 0), (0, -0.026), (0.022, 0), (0, 0.026))], FABRIC, (RED, GOLD)[i % 2], (0, 1, 0))
    B((-0.215, 0.474, 0.905), (0.052, 0.010, 0.074), t=CHROME, skip="y")                  # coin slot
    B((-0.215, 0.480, 0.905), (0.007, 0.002, 0.044), FABRIC, night, skip="y")
    k.lathe([(0.040, 0), (0.034, 0.012), (0.020, 0.014), (0, 0.020)], (0, 0.470, 1.240), BRASS, GOLD, 12, rot=(-PI / 2, 0, 0))
    for i in range(-3, 4):                                          # rising sun
        a = i * 0.43
        L = min(0.150 / max(0.05, math.cos(a)), 0.225 / max(0.05, abs(math.sin(a))))
        m = 0.052 + (L - 0.052) / 2
        k.box((m * math.sin(a), 0.473, 1.240 + m * math.cos(a)), (0.016, 0.008, L - 0.052), BRASS, (GOLD, BRASSY)[i % 2], rot=(0, a, 0), bevel=0, skip="y")
    # the lit head
    X([(0.02, 1.405), (0.482, 1.405), (0.482, 1.425), (0.02, 1.425)], -0.322, 0.322, BRASS, GOLD)
    arc = [(-0.31, 1.42), (-0.31, 1.56), (-0.24, 1.70), (-0.12, 1.78), (0, 1.81), (0.12, 1.78), (0.24, 1.70), (0.31, 1.56), (0.31, 1.42)]
    for y, n in ((0.36, 1), (0.06, -1)):
        k.poly([(x, y, z) for x, z in arc], GLOW if n > 0 else VARNISH, shade(hot, 0.30) if n > 0 else tint, (0, n, 0))
    sweep(k, [(x, 0.21, z) for x, z in arc], [(-0.02, -0.16), (0.012, -0.16), (0.012, 0.16), (-0.02, 0.16)], VARNISH, tint, up=V((0, 1, 0)))
    sweep(k, [(x * 0.89, 0.364, 1.42 + (z - 1.42) * 0.89) for x, z in arc], rect(0.008, 0.012, -0.004), BRASS, GOLD, up=V((0, 1, 0)))
    bulb_row(k, [(x, 0.375, z) for x, z in arc], every=0.14, r=0.018, tints=["#FFE0A0", light])
    k.text(name, 0.20, (0, 0.365, 1.58), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.012, GLOW, lin("#FFF0C0"), 0.008)
    k.lathe([(0.078, -0.01), (0.078, 0.004), (0.060, 0.014), (0.050, 0.014)], (0, SLOT_SIREN[1], SLOT_SIREN[2] - 0.014), BRASS, GOLD, 12)
    k.lathe(SIREN_DOME, SLOT_SIREN, GLASS, lin("#6A0A10", 1.0), 12)
    # socket of the lever
    k.lathe([(0.062, 0), (0.062, 0.010), (0.045, 0.016), (0.036, 0.020), (0.036, 0.042), (0, 0.042)], (-0.304, SLOT_LEVER[1], SLOT_LEVER[2]), BRASS, GOLD, 14, rot=(0, -PI / 2, 0))
    for a in range(4):
        k.lathe([(0.007, 0), (0, 0.006)], (-0.314, SLOT_LEVER[1] + 0.053 * math.cos(a * PI / 2 + 0.8), SLOT_LEVER[2] + 0.053 * math.sin(a * PI / 2 + 0.8)), BRASS, CHROME, 5, rot=(0, -PI / 2, 0))
    k.solid((0, 0.29, 0.88), (0.68, 0.58, 1.76))


BJ_ANGLES = (-79, -53, -31, -10, 10, 31, 53, 79)                   # the eight places; BlackjackTable.cpp has the same numbers (PlaceDegrees, StakePlace, PlaceFrame)


def bj_place(a, cx, fwd, side):
    """A point of place a (degrees) on an arc round (cx, 0): fwd deep, side wide."""
    return cx + fwd * math.cos(math.radians(a)), side * math.sin(math.radians(a))


def blackjack_table(k):
    """In the dealer's own space: he stands at 0 and looks to +x. Straight edge at x 0.27, half oval to x 1.34 and 3.5 wide, felt exactly 0.95 high.
    Eight stand round it 38 cm off the rim, 72 to 75 cm from one to the next."""
    x0, h = 0.27, 0.95
    cx, A, B = 0.20, 1.14, 1.76

    def bow(q, n=32, s=0.0):
        """The round edge moved q inwards, from -y to +y; it ends at x0 + s."""
        w = math.acos((x0 + s - cx) / (A - q))
        return [(cx + (A - q) * math.cos(-w + 2 * w * i / n), (B - q) * math.sin(-w + 2 * w * i / n)) for i in range(n + 1)]
    k.poly([(*p, h) for p in bow(0.07)], FABRIC, GREEN, (0, 0, 1))
    pad(k, bow(0.04), h)
    w = bow(0.0)[-1][1]
    k.box((x0 + 0.010, 0, h - 0.045), (0.024, 2 * w - 0.02, 0.112), VARNISH, WALNUT, bevel=0.006)
    k.box((x0 + 0.012, 0, h + 0.013), (0.012, 2 * w - 0.17, 0.008), BRASS, GOLD, bevel=0)

    def base(q):                                                    # two more points on the straight edge keep the mouldings whole at the corners
        P = bow(q, 14, q * 0.55)
        return P + [(P[-1][0], P[-1][1] - 0.25), (P[0][0], P[0][1] + 0.25)]
    panelled(k, base, h, deep=0.22, rail=0.10)
    z = h + 0.002                                                   # the print
    ring = lambda c, a, b, t, n=20: [k.poly([(c[0] + g * math.cos(v), c[1] + g * math.sin(v), z) for g, v in ((a, i * 2 * PI / n), (b, i * 2 * PI / n), (b, (i + 1) * 2 * PI / n), (a, (i + 1) * 2 * PI / n))], FABRIC, t, (0, 0, 1)) for i in range(n)]
    for a in BJ_ANGLES:
        px, py = bj_place(a, 0.26, 0.87, 1.54)
        ring((px, py), 0.047, 0.055, GOLD)
        ring((px, py), 0.0, 0.012, GOLD, 6)
        c, e = V((*bj_place(a, 0.32, 0.57, 1.30), z)), V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        f = V((-e.y, e.x, 0))
        for s in (-1, 1):
            for m, u, v, l, b in ((c + f * s * 0.063, e, f, 0.088, 0.002), (c + e * s * 0.086, f, e, 0.065, 0.002)):
                k.poly([m + u * l * i + v * b * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], FABRIC, FELT_WHITE, (0, 0, 1))
    P = [[(0.27 + a * math.cos(t), b * math.sin(t), z) for t in [math.radians(-37 + 74 * i / 24) for i in range(25)]] for a, b in ((0.348, 0.715), (0.355, 0.722), (0.365, 0.732), (0.368, 0.735))]
    for a, b in ((0, 1), (2, 3)):
        for i in range(24):
            k.poly([P[a][i], P[b][i], P[b][i + 1], P[a][i + 1]], FABRIC, GOLD, (0, 0, 1))
    k.text("21", 0.105, (0.712, 0, z), (0, 1, 0), (-1, 0, 0), (0, 0, 1), 0.001, FABRIC, FELT_WHITE, 0.004)
    chip_tray(k, 0.335, 0, h, 0.60, 9)
    with at(k, 0.42, 0.62, h, -62):                                  # shoe for four decks, its mouth to the middle of the table
        sweep(k, [(0, -0.056, 0), (0, 0.056, 0)], [(0.13, 0), (-0.17, 0), (-0.17, 0.020), (-0.07, 0.085), (0.13, 0.118)], VARNISH, shade(DARK, 1.5))
        for s in (-1, 1):
            k.box((-0.02, s * 0.059, 0.004), (0.305, 0.008, 0.010), BRASS, GOLD, bevel=0)
        k.box((0.152, 0, 0.004), (0.058, 0.090, 0.003), FABRIC, RED, bevel=0)
        k.box((0.152, 0, 0.0058), (0.046, 0.076, 0.0006), FABRIC, IVORY, bevel=0)
    with at(k, 0.42, -0.62, h, 62):                                  # used cards
        k.box((0, 0, 0.004), (0.165, 0.122, 0.008), VARNISH, shade(DARK, 1.5), bevel=0.002)
        for s in (-1, 1):
            k.box((0, s * 0.059, 0.020), (0.165, 0.005, 0.034), VARNISH, shade(DARK, 1.5), bevel=0)
        k.box((0.080, 0, 0.020), (0.005, 0.118, 0.034), VARNISH, shade(DARK, 1.5), bevel=0)
        k.box((-0.003, 0, 0.016), (0.135, 0.095, 0.016), FABRIC, IVORY, rot=(0, 0, 0.06), bevel=0)
        k.box((-0.003, 0, 0.0245), (0.120, 0.080, 0.001), FABRIC, RED, rot=(0, 0, 0.06), bevel=0)
    k.solid((0.61, 0, h / 2), (0.68, 2.60, h))
    rim = bow(0.03, 10)                                             # the round edge in short boxes
    for p, q in zip(rim, rim[1:]):
        e = V((q[0] - p[0], q[1] - p[1], 0))
        n = V((e.y, -e.x, 0)).normalized()
        m = (V((*p, 0)) + V((*q, 0))) / 2 - n * 0.20
        k.solid((m.x, m.y, h / 2), (0.40, e.length, h), math.atan2(n.y, n.x))


def roulette_table(k):
    """In the croupier's own space: he stands at 0 and looks to +x. Felt exactly 0.92 high. The wheel's rotor is SM_Casino_RouletteRotor.
    The print is what the code reads as well: numbers 1..36 from x 1.18 in steps of 0.13, written here with Unreal's y (to the right)."""
    x0, x1, w, h, cr = 0.30, 3.00, 0.62, 0.92, 0.24

    def ring(q, n=5):
        c = [(x1 - cr, w - cr, 0), (x0 + cr, w - cr, 90), (x0 + cr, cr - w, 180), (x1 - cr, cr - w, 270)]
        return [(x + (cr - q) * math.cos(math.radians(a + 90 * i / n)), y + (cr - q) * math.sin(math.radians(a + 90 * i / n))) for x, y, a in c for i in range(n + 1)]
    k.poly([(*p, h) for p in ring(0.07)], FABRIC, GREEN, (0, 0, 1))
    pad(k, ring(0.04), h, closed=True)
    panelled(k, lambda q: ring(q, 2), h, every=0.46, deep=0.17, rail=0.075)
    # ---- the print
    U = lambda x, y, z=0.0015: V((x, -y, h + z))
    quad = lambda xa, xb, ya, yb, t, z=0.0015: k.poly([U(xa, ya, z), U(xb, ya, z), U(xb, yb, z), U(xa, yb, z)], FABRIC, t, (0, 0, 1))
    word = lambda t, size, x, y, tint=IVORY, thick=0.002: flat_text(k, t, size, U(x, y, 0.0035), (1, 0, 0), (0, 1, 0), (0, 0, 1), FABRIC, tint, thick)
    g = 0.0028
    quad(1.06, 1.18, -0.305, 0.085, lin("#2C8A4C", 1.35), 0.0008)
    for c in range(13):
        quad(1.18 + 0.13 * c - g, 1.18 + 0.13 * c + g, -0.305, 0.085, GOLD)
    for y in (-0.305, 0.085):
        quad(1.06, 2.87, y - g, y + g, GOLD)
    for y in (-0.175, -0.045):
        quad(1.18, 2.87, y - g, y + g, GOLD)
    for y in (0.195, 0.305):
        quad(1.18, 2.74, y - g, y + g, GOLD)
    quad(2.87 - g, 2.87 + g, -0.305 - g, 0.085 + g, GOLD)
    for d in range(4):
        quad(1.18 + 0.52 * d - g, 1.18 + 0.52 * d + g, 0.085, 0.195, GOLD)
    for q in range(7):
        quad(1.18 + 0.26 * q - g, 1.18 + 0.26 * q + g, 0.195, 0.305, GOLD)
    red, black = lin("#B3201F", 1.4), shade(DARK, 0.8)
    for c in range(12):
        for r in range(3):
            n, x, y = 3 * c + 1 + r, 1.245 + 0.13 * c, -0.24 + 0.13 * r
            k.poly([U(x + 0.050 * math.cos(a * PI / 8), y + 0.058 * math.sin(a * PI / 8), 0.0022) for a in range(16)], FABRIC, red if n in REDS else black, (0, 0, 1))
            word(str(n), 0.088, x, y)
    word("0", 0.105, 1.138, -0.11)
    for r in range(3):
        word("2:1", 0.066, 2.805, -0.24 + 0.13 * r)
    for d, t in enumerate(("1-12", "13-24", "25-36")):
        word(t, 0.092, 1.44 + 0.52 * d, 0.14)
    for q, t in enumerate(("1-18", "ÇİFT", None, "", "TEK", "19-36")):
        x, y = 1.31 + 0.26 * q, 0.25
        if t:
            word(t, 0.078, x, y)
        else:
            k.poly([U(x + a, y + b, 0.0022) for a, b in ((-0.092, 0), (0, -0.040), (0.092, 0), (0, 0.040))], FABRIC, GOLD, (0, 0, 1))
            k.poly([U(x + a, y + b, 0.0032) for a, b in ((-0.080, 0), (0, -0.035), (0.080, 0), (0, 0.035))], FABRIC, red if t is None else black, (0, 0, 1))
    chip_tray(k, 1.56, 0.43, h, 0.62, 10, along="x")
    # ---- the bowl: outer rim, track of the ball, slope, a flat well for the rotor
    c = V(ROULETTE_HUB)
    k.lathe([(BOWL, 0), (BOWL, 0.074), (BOWL - 0.006, 0.086), (BOWL - 0.016, 0.090), (BOWL - 0.024, 0.087), (BOWL - 0.028, 0.078), (BOWL - 0.028, 0.066), (BOWL - 0.036, 0.059), (BOWL - 0.052, 0.055),
             (0.273, 0.033), (0.270, 0.029), (0.270, 0.005), (0, 0.005)], c, VARNISH, shade(MAHOG, 1.25), 40)
    k.lathe([(BOWL - 0.012, 0.0905), (BOWL - 0.019, 0.0905)], c, BRASS, GOLD, 40)                      # inlaid rings
    k.lathe([(0.279, 0.0362), (0.2735, 0.0340)], c, BRASS, GOLD, 40, inside=True)
    k.lathe([(BOWL + 0.001, 0.022), (BOWL + 0.004, 0.028), (BOWL + 0.001, 0.034)], c, BRASS, GOLD, 40)
    for q in range(8):                                              # deflectors, lying and standing by turns
        a = (q + 0.5) * PI / 4
        e, t = V((math.cos(a), math.sin(a), 0.40)).normalized(), V((-math.sin(a), math.cos(a), 0))
        m, N = c + V((0.301 * math.cos(a), 0.301 * math.sin(a), 0.0445)), e.cross(t)
        L, B = ((0.020, 0.007), (0.009, 0.019))[q % 2]
        P = [m + e * L, m + t * B, m - e * L, m - t * B]
        for i in range(4):
            k.poly([P[i], P[(i + 1) % 4], m + N * 0.007], BRASS, GOLD, N + (P[i] + P[(i + 1) % 4] - m * 2).normalized())
    k.solid(((x0 + x1) / 2, 0, h / 2), (x1 - x0, 2 * w, h))


def flat_text(k, body, size, c, right, up, n, slot, tint, thick=0.0, res=3, wide=None):
    """Print: letters without sides. res: points in each curve. wide: made smaller until they are no wider than this."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.resolution_u, cu.offset, cu.space_character = body, size, res, thick, 1.05
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    co = [v.co for v in me.vertices]
    m = [(min(p[a] for p in co) + max(p[a] for p in co)) / 2 for a in (0, 1)]
    g = min(1.0, wide / 2 / (max(p.x for p in co) - m[0])) if wide else 1.0
    P, off = [V(c) + (V(right) * (p.x - m[0]) + V(up) * (p.y - m[1])) * g for p in co], k.some()
    for f in me.polygons:
        k.poly([P[i] for i in f.vertices], slot, tint, n, off=off)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.curves.remove(cu)


# ---------------------------------------------------------------- G-333: the piano's keys are meshes of their own (SM_Casino_PianoKeyWhite, _Black),
# put on the piano by the game, so that they can go down. All 88 of a real keyboard fit its width: 52 white ones of 23.5 mm are 1.222 m.
PIANO_AT, PIANO_FIRST = (-9.35, 0.0, 90), 21                        # where the piano stands (x, y, yaw); its lowest key is A0 = MIDI 21
KEY_STEP, KEY_REAR = 0.0235, -0.095                                 # width of a white key with its gap; the hinges, in the piano's own space (its player sits at -y)
KEY_WHITE, KEY_BLACK = (0.165, 0.0225, 0.018, 0.737), (0.100, 0.0115, 0.014, 0.750)      # length, width, height, top over the floor
STOOL_Y, STOOL_TOP = -0.62, 0.53


def piano_layout():
    """[(x, black)...] of the 88 keys from A0 to C8 in rising pitch; x: the middle of the key along the keyboard, metres from the piano's middle."""
    out, w, x0 = [], 0, -26 * KEY_STEP
    shift = {1: -0.0025, 3: 0.0025, 6: -0.0035, 8: 0.0, 10: 0.0035}  # the black ones do not sit exactly over the gaps
    for note in range(PIANO_FIRST, PIANO_FIRST + 88):
        if note % 12 in shift:
            out.append((x0 + w * KEY_STEP + shift[note % 12], True))
        else:
            out.append((x0 + (w + 0.5) * KEY_STEP, False))
            w += 1
    return out


def piano_key(k, black):
    """One key in its own space: the origin is its hinge, the rear edge of its top; +x runs along it to the player, z up."""
    L, W, H, _ = KEY_BLACK if black else KEY_WHITE
    if not black:
        return k.box((L / 2, 0, -H / 2), (L, W, H), FABRIC, IVORY, bevel=0, skip="z")
    a, b, f = W / 2, W / 2 - 0.0012, L - 0.006                       # narrower on top, its front slopes
    lo, hi = [(0, -a, -H), (L, -a, -H), (L, a, -H), (0, a, -H)], [(0, -b, 0), (f, -b, 0), (f, b, 0), (0, b, 0)]
    k.poly(hi, VARNISH, DARK, (0, 0, 1))
    for q, n in enumerate(((0, -1, 0.1), (1, 0, 0.4), (0, 1, 0.1), (-1, 0, 0))):
        w = (q + 1) % 4
        k.poly([lo[q], lo[w], hi[w], hi[q]], VARNISH, DARK, n)


def small_parts(parts):
    """Small things of their own beside the ship, made like those of build_casino_games_g09.py: real size, the pivot exact, cloth so fine that it
    looks like enamel, wood so wide that it looks like lacquer, no occlusion (they move). parts: {name: function(kit)}"""
    for name, build in parts.items():
        k = ShipKit(name, None)
        k.true_sides = True
        build(k)
        tidy(k)
        g = {}
        for f, sl in zip(k.f, k.slot):
            for q in f:
                g[q] = {FABRIC: 6.0, VARNISH: 0.08}.get(SLOTS[sl], 1.0)
        k.uv = [(u * g.get(q, 1.0), v * g.get(q, 1.0)) for q, (u, v) in enumerate(k.uv)]
        for o in list(bpy.context.selected_objects):
            o.select_set(False)
        ob = k.mesh_object(1.0)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", use_triangles=True)
        bpy.data.objects.remove(ob)
        lo, hi = ([round(fn(v[a] for v in k.v), 4) for a in range(3)] for fn in (min, max))
        print("[SHIP] %s %d tris, box %s %s" % (name, k.tris(), lo, hi))


def bar_front(k, L, h=1.05, depth=0.55, body=MAHOG, top=WALNUT, pad=RED, solid=True):
    """Bar from -L/2 to L/2 along x; the guests stand at -y. Front face at y = 0, back at y = depth."""
    k.box((0, depth / 2, h / 2 - 0.03), (L, depth - 0.06, h - 0.06), VARNISH, shade(body, 0.8), bevel=0.01, skip="z")
    n = max(2, round(L / 0.5))
    for i in range(n):
        x = (i + 0.5) * L / n - L / 2
        k.box((x, 0.022, h * 0.5), (L / n - 0.09, 0.03, h - 0.38), VARNISH, shade(body, k.r.uniform(1.0, 1.25)), bevel=0.012)
        k.lathe([(0, 0), (0.05, 0.002), (0.05, 0.012), (0, 0.022)], (x, 0.008, h * 0.5), BRASS, GOLD, 8, rot=(PI / 2, 0, 0))
    for i in range(n + 1):
        k.box((i * L / n - L / 2, 0.02, h / 2), (0.07, 0.06, h - 0.1), VARNISH, body, bevel=0.015)
    k.box((0, 0.02, 0.06), (L, 0.06, 0.12), VARNISH, shade(body, 0.7), bevel=0.01)
    k.box((0, depth / 2 - 0.05, h - 0.025), (L + 0.10, depth + 0.16, 0.05), VARNISH, top, bevel=0.015)
    if pad:
        k.pipe([(-L / 2 - 0.05, -0.12, h - 0.03), (L / 2 + 0.05, -0.12, h - 0.03)], 0.04, FABRIC, pad, 8, caps=True)
    k.pipe([(-L / 2, -0.11, 0.16), (L / 2, -0.11, 0.16)], 0.022, BRASS, GOLD, 7, caps=True)
    for i in range(3):
        k.pipe([(-L / 2 + 0.15 + i * (L - 0.3) / 2, 0.0, 0.16), (-L / 2 + 0.15 + i * (L - 0.3) / 2, -0.11, 0.16)], 0.014, BRASS, GOLD, 5)
    if solid:
        k.solid((0, depth / 2 - 0.04, h / 2), (L + 0.06, depth + 0.1, h))


def check_walks(s, start_z, r=0.34, step=0.08):
    """A capsule along every walk against the collision boxes, so that mistakes show before Unreal. start_z: height of the first floor."""
    B = []
    for bx in s.boxes.values():
        for c, q, yaw, pitch in bx:
            B.append((V((c[0] / 100, -c[1] / 100, c[2] / 100)), V(q) / 200, (Matrix.Rotation(math.radians(-yaw), 3, "Z") @ Matrix.Rotation(-math.radians(pitch), 3, "Y")).transposed()))
    inside = lambda p: any(all(abs(w) < g for w, g in zip(m @ (p - c), h)) for c, h, m in B)

    def floor(x, y, z):
        q = z + 0.44
        while q > z - 0.6:
            if inside(V((x, y, q))):
                return q
            q -= 0.02
        return None
    for name, w in s.data["walks"].items():
        P = [(p[0] / 100, -p[1] / 100) for p in w["pts"]]
        z, bad = start_z.get(name, start_z[""]) if isinstance(start_z, dict) else start_z, None
        for (xa, ya), (xb, yb) in zip(P, P[1:]):
            n = max(1, int(math.hypot(xb - xa, yb - ya) / step))
            for i in range(n + 1):
                x, y = lerp(xa, xb, i / n), lerp(ya, yb, i / n)
                f = floor(x, y, z)
                if f is None:
                    bad = bad or "no floor at (%.2f, %.2f) z %.2f" % (x, y, z)
                    break
                z = f
                for g in range(8):
                    for u in (0.50, 0.9, 1.35, 1.74):
                        if inside(V((x + r * math.cos(g * PI / 4), y + r * math.sin(g * PI / 4), z + u))):
                            bad = bad or "blocked at (%.2f, %.2f) z %.2f + %.2f" % (x, y, z, u)
            if bad:
                break
        ok = bool(bad) == w["must_fail"]
        print("[WALK] %s %s: %s, ends at z %.2f" % ("ok  " if ok else "FAIL", name, bad or "free", z))


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return "fast" in a, [q for w in a if w != "fast" for q in w.split(",") if q]


def out(s, prefix, views, man, start_z, night=()):
    """Checks, export and pictures. night: names of views that are taken in the dark as well (name + '_n')."""
    fast, only = args()
    for k in s.kits:
        tidy(k)
    check_walks(s, start_z)
    if fast:
        for k in s.kits:
            k.report()
            k.occlude([o for o in s.kits if o is not k], 6)
        s.data["boxes"] = s.boxes
    else:
        s.finish()
    day = [v for v in views if not only or v[0] in only]
    dark = [(v[0] + "_n", *v[1:]) for v in views if (v[0] in night and not only) or v[0] + "_n" in only]
    if "none" in only:
        return
    lock = os.path.join(ROOT, "Saved", "G50", "heavy.lock")
    import time
    while True:
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            time.sleep(3)
    try:
        if day:
            s.preview(prefix, day, man=man)
        if dark:
            s.preview(prefix, dark, man=man, night=True)
    finally:
        os.rmdir(lock)


# ==================================================================== the casino
D0, D1, CEIL = 1.63, 4.30, 4.12


def casino():
    s = Ship("Casino", 3.2)
    h = s.mesh("SM_Boat_Casino")
    i = s.mesh("SM_Boat_Casino_Games", cull=9000)
    h.true_sides = i.true_sides = True
    HULLC, STRIPE, BOOT = lin("#1E1A1E", 1.3), WINE, lin("#5B1B18", 1.2)
    seats = Seats()                                                    # G-332: where one can sit. Not here: the stools of the slot machines and of the piano

    # ------------------------------------------------ hull
    mid = [(0, .05), (2.55, .08), (3.1, .5), (3.3, 1.1), (3.34, 1.5), (3.34, 1.74)]
    st = [(-10.3, [(0, .35), (2.35, .38), (3.0, .75), (3.24, 1.15), (3.32, 1.5), (3.32, 1.74)]), (-9.0, mid), (-3, mid), (3, mid), (6.2, mid),
          (8.3, [(0, .06), (1.95, .1), (2.6, .5), (2.95, 1.1), (3.1, 1.5), (3.13, 1.75)]), (10.0, [(0, .1), (1.0, .16), (1.6, .55), (2.05, 1.1), (2.35, 1.55), (2.45, 1.92)]),
          (11.2, [(0, .3), (.35, .36), (.65, .75), (.95, 1.2), (1.25, 1.7), (1.38, 2.2)]), (12.1, [(0, .8), (.03, 1.0), (.05, 1.3), (.07, 1.7), (.1, 2.1), (.14, 2.6)])]
    rows = h.hull(st, [(0.46, PAINT, BOOT), (0.52, PAINT, IVORY), (1.42, PAINT, HULLC), (9, PAINT, STRIPE)], cols=5, inside=(0.07, D0 - 0.05, PAINT, IVORY))
    transom(h, st[0][1], -10.3, -1, PAINT, STRIPE)
    half = half_at(rows, D0, 0.03)
    top = [(r[0].x, r[-1].y, r[-1].z) for r in rows]
    hf = table(half)
    for sg in (1, -1):
        P = [(x, sg * (y - 0.03), z) for x, y, z in top]
        sweep(h, P, rect(0.16, 0.055), VARNISH, MAHOG)
        belt = table(half_at(rows, 1.42))
        X = [r[0].x for r in rows if r[0].x < 11.95]
        sweep(h, [(x, sg * (belt(x) + 0.012), 1.39) for x in X], rect(0.05, 0.05), BRASS, GOLD)
        low = table(half_at(rows, 0.9))
        # golden scrolls on the black side
        yy = lambda x, z: table(half_at(rows, z))(x) + 0.012
        for x0 in [-9.4 + 2.15 * q for q in range(9)]:
            for m in (1, -1):                                          # two mirrored tendrils, each ends in a curl
                P = [(x0 + m * (0.08 + 0.66 * w), 0.96 + 0.17 * math.sin(PI * w) * (1 - 0.25 * w)) for w in [q / 7 for q in range(8)]]
                P += [(x0 + m * (0.74 + g * math.sin(a)), 0.845 + g * math.cos(a)) for a, g in [(0.5 + q * 0.75, 0.135 - 0.0135 * q) for q in range(8)]][1:]
                h.pipe([(x, sg * yy(x, z), z) for x, z in P], 0.018, BRASS, GOLD, 4, r2=0.009)
                Q = [(x0 + m * (0.30 + 0.34 * w), 1.06 - 0.24 * w - 0.10 * math.sin(PI * w)) for w in (0, .25, .5, .75, 1)]
                h.pipe([(x, sg * yy(x, z), z) for x, z in Q], 0.014, BRASS, GOLD, 4, r2=0.006)
            h.lathe([(0, 0), (0.07, 0.004), (0.05, 0.02), (0, 0.03)], (x0, sg * yy(x0, 0.96), 0.96), BRASS, GOLD, 8, rot=(-sg * PI / 2, 0, 0))
        nx = V((0.55, sg * 0.83, 0)).normalized()
        h.text("ŞANS YILDIZI", 0.30, (10.0, sg * (yy(10.0, 1.66) + 0.02), 1.68), V((0, 0, 1)).cross(nx), (0, 0, 1), nx, 0.012, BRASS, GOLD, 0.006)
    # ------------------------------------------------ main deck
    h.deck(half, -10.3, 11.85, D0, DECK, TEAK, step=0.45)
    h.deck_solid(half, -10.3, 11.5, D0)
    h.solid((8.3, 2.72, 1.68), (1.5, 0.6, 0.12))                      # gunwale under the gangplank
    B0, B1, W0 = -9.95, 5.6, 3.05
    out_, in_, fr = (PAINT, CREAM), (FABRIC, lin("#6B1B26", 1.25)), (VARNISH, MAHOG)
    zw0, zw1 = D0 + 1.0, D0 + 2.02
    win = lambda x0, x1, a: [(q[0] - a, q[1] - a, zw0, zw1) for q in ((-9.3, -8.1), (-7.3, -6.1), (-4.9, -3.6), (-2.9, -1.6), (-0.6, 0.7), (1.4, 2.7), (3.6, 4.9)) if x0 < q[0] < x1]
    h.wall_panel((B0, W0), (B1, W0), D0, CEIL, 0.10, *out_, windows=win(B0, B1, B0), inner=in_, frame=fr, step=0.6)
    h.wall_panel((B1, -W0), (B0, -W0), D0, CEIL, 0.10, *out_, windows=[(B1 - B0 - q[1], B1 - B0 - q[0], q[2], q[3]) for q in win(B0, B1, B0)], inner=in_, frame=fr, step=0.6)
    h.wall_panel((B1, W0), (B1, -W0), D0, CEIL, 0.10, *out_, doors=[(W0 - 0.75, W0 + 0.75, D0 + 2.32)], windows=[(0.55, 1.75, zw0, zw1), (4.35, 5.55, zw0, zw1)], inner=in_, frame=(VARNISH, MAHOG), step=0.6)
    h.wall_panel((B0, -W0), (B0, W0), D0, CEIL, 0.10, *out_, windows=[(1.0, 1.9, zw0, zw1), (4.2, 5.1, zw0, zw1)], inner=in_, frame=fr, step=0.6)
    h.wall_panel((-5.5, -W0 + .05), (-5.5, W0 - .05), D0, CEIL, 0.10, *in_, doors=[(W0 - 0.7, W0 + 0.6, D0 + 2.28)], inner=in_, frame=fr, step=0.6)
    # leaves of the front door stand open outside, with round windows
    for sg in (1, -1):
        R = Matrix.Rotation(sg * -0.12, 3, "Z")
        c = V((B1 + 0.10, sg * 1.16, D0 + 1.15))
        h.box(c, (0.05, 0.72, 2.24), VARNISH, MAHOG, rot=R, bevel=0.012)
        for z, hh in ((-0.62, 0.72), (0.12, 0.45)):
            h.box(c + V((0.028, 0, z)), (0.02, 0.52, hh), VARNISH, shade(MAHOG, 1.35), rot=R, bevel=0.008)
        h.lathe([(0.17, 0), (0.21, 0.0), (0.21, 0.03), (0.17, 0.03)], c + V((0.03, 0, 0.72)), BRASS, GOLD, 16, rot=(0, PI / 2, 0))
        h.lathe([(0, 0.012), (0.18, 0.012)], c + V((0.03, 0, 0.72)), GLASS, W1, 16, rot=(0, PI / 2, 0))
        h.pipe([c + V((0.06, sg * -0.27, -0.25)), c + V((0.09, sg * -0.27, -0.15)), c + V((0.09, sg * -0.27, 0.15)), c + V((0.06, sg * -0.27, 0.25))], 0.014, BRASS, GOLD, 6)
    # outside: pilasters between the windows, columns with fretwork at the edge, panels under the windows
    XC = [-10.1, -7.75, -5.45, -3.25, -1.1, 1.05, 3.15, 5.5]
    for sg in (1, -1):
        for x in XC:
            column(h, (x, sg * 3.24, D0 + 0.11), D1 - 0.22 - D0 - 0.11, 0.055)
        for a, b in zip(XC, XC[1:]):
            fret(h, (a + 0.06, sg * 3.24), (b - 0.06, sg * 3.24), D1 - 0.22)
        for x0, x1 in ((-9.8, -7.7), (-7.7, -5.4), (-5.4, -3.25), (-3.25, -1.1), (-1.1, 1.05), (1.05, 3.15), (3.15, 5.5)):
            h.box(((x0 + x1) / 2, sg * 3.105, D0 + 0.50), (x1 - x0 - 0.35, 0.02, 0.62), PAINT, lin("#8E2A2E", 1.25), bevel=0)
            h.box(((x0 + x1) / 2, sg * 3.112, D0 + 0.50), (x1 - x0 - 0.55, 0.02, 0.44), PAINT, CREAM, bevel=0)
        h.box(((B0 + B1) / 2, sg * 3.12, D0 + 0.90), (B1 - B0, 0.05, 0.05), PAINT, IVORY, bevel=0.012)
    # ------------------------------------------------ upper deck
    SX, SY, RUN = 6.3, -1.3, 3.6                                        # stairs: top edge x, middle y, run
    h.deck(3.38, -10.3, SX, D1, DECK, shade(TEAK, 0.95), thick=0.18, step=0.6, under=(PAINT, IVORY))
    h.deck_solid(3.38, -10.3, SX, D1, 0.18, 4.2)
    for sg in (1, -1):
        sweep(h, [(-10.3, sg * 3.40, D1 - 0.24), (SX, sg * 3.40, D1 - 0.24)], [(-0.03, 0), (0.03, 0), (0.03, 0.20), (0.06, 0.24), (0.06, 0.27), (-0.03, 0.27)] if sg < 0 else [(-0.03, 0), (0.03, 0), (0.03, 0.27), (-0.06, 0.27), (-0.06, 0.24), (-0.03, 0.20)][::1], PAINT, WINE)
        bulb_row(h, [(-10.2, sg * 3.45, D1 - 0.12), (SX - 0.05, sg * 3.45, D1 - 0.12)], every=0.46, r=0.034, tints=["#FFD48A", "#FFE9BE"])
    for x, e in ((SX + 0.02, 1), (-10.32, -1)):
        h.box((x, 0, D1 - 0.11), (0.06, 6.84, 0.27), PAINT, WINE, bevel=0.012)
    bulb_row(h, [(SX + 0.07, -3.3, D1 - 0.20), (SX + 0.07, 3.3, D1 - 0.20)], every=0.36, r=0.034, tints=["#FFD48A", "#FFE9BE"])
    # fascia sign over the door
    h.box((SX + 0.09, 1.55, D1 + 0.02), (0.08, 2.9, 0.52), PAINT, lin("#7A1620", 1.3), bevel=0.02)
    h.text("ŞANS YILDIZI", 0.36, (SX + 0.135, 1.55, D1 + 0.02), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.02, GLOW, lin("#FFC24A"), 0.010)
    for z in (-0.23, 0.27):
        bulb_row(h, [(SX + 0.14, 0.12, D1 + z + 0.0), (SX + 0.14, 2.98, D1 + z)], every=0.18, r=0.020, tints=["#FFE9BE", "#FF9A50"])
    for sg in (1, -1):
        for x in (SX - 0.10,):
            column(h, (x, sg * 3.2, D0 + 0.02 if sg < 0 else D0 + 0.02), D1 - 0.2 - D0, 0.065)
    for a, b in ((-3.12, -2.05), (-0.55, 3.12)):
        fret(h, (SX - 0.10, a), (SX - 0.10, b), D1 - 0.20, 0.36, n=(1, 0, 0), spindles=8)
    h.stairs((SX + RUN, SY, D0), 180, 1.2, D1 - D0, RUN, DECK, TEAK, side=(PAINT, IVORY), rail_kw=dict(style="baluster", post=(0.045, PAINT, IVORY), top=(0.06, VARNISH, MAHOG), every=0.42), closed=True)
    n = math.ceil((D1 - D0) / 0.21)
    for q in range(n):                                                  # red runner with brass rods
        x, z = SX + RUN - RUN / n * (q + 0.5), D0 + (D1 - D0) / n * (q + 1)
        h.box((x, SY, z + 0.004), (RUN / n + 0.03, 0.72, 0.012), FABRIC, RED, bevel=0, skip="z")
        h.poly([(x + RUN / n / 2 + 0.018, SY - 0.36, z - 0.2), (x + RUN / n / 2 + 0.018, SY + 0.36, z - 0.2), (x + RUN / n / 2 + 0.018, SY + 0.36, z), (x + RUN / n / 2 + 0.018, SY - 0.36, z)], FABRIC, shade(RED, 0.8), (1, 0, 0))
    zr = 1.0
    for sg in (1, -1):
        fence(h, [(-10.2, sg * 3.28, D1), (SX - 0.08, sg * 3.28, D1)], zr)
    fence(h, [(-10.2, -3.28, D1), (-10.2, 3.28, D1)], zr)
    fence(h, [(SX - 0.08, -3.28, D1), (SX - 0.08, SY - 0.66, D1)], zr)
    fence(h, [(SX - 0.08, SY + 0.66, D1), (SX - 0.08, 3.28, D1)], zr)
    # rail of the foredeck; open on +y at the gangplank
    G0, G1 = 7.58, 9.02
    X = [B1 + 0.05, 7.0, G0, G1, 9.7, 10.4, 11.0, 11.45]
    for sg in (1, -1):
        P = [(x, sg * (hf(x) - 0.10), D0) for x in X]
        for a, b in zip(P, P[1:]):
            if sg > 0 and a[0] == G0:
                continue
            fence(h, [a, b], 0.98)
    a = (11.45, hf(11.45) - 0.10)
    fence(h, [(a[0], -a[1], D0), (a[0], a[1], D0)], 0.98)
    for x in (G0, G1):                                                  # lamp posts at the opening
        y = hf(x) - 0.10
        h.lathe([(0.075, 0), (0.075, 0.12), (0.05, 0.16), (0.05, 1.05), (0.08, 1.10), (0.08, 1.15), (0.03, 1.18), (0.03, 1.34), (0.06, 1.36)], (x, y, D0), VARNISH, MAHOG, 10)
        h.ball((x, y, D0 + 1.46), 0.10, GLOW, lin("#FFD48A"), 10)
        h.solid((x, y, D0 + 0.6), (0.14, 0.14, 1.2))
    # ------------------------------------------------ pilot house
    P0, P1, PY, PH = 2.2, 4.9, 1.25, D1 + 2.42
    pw = dict(inner=(VARNISH, OAK), frame=(VARNISH, MAHOG), step=0.6)
    zz = (D1 + 0.98, D1 + 2.0)
    h.wall_panel((P0, PY), (P1, PY), D1, PH, 0.08, PAINT, CREAM, windows=[(0.25, 1.25, *zz), (1.45, 2.45, *zz)], **pw)
    h.wall_panel((P1, -PY), (P0, -PY), D1, PH, 0.08, PAINT, CREAM, windows=[(0.25, 1.25, *zz), (1.45, 2.45, *zz)], **pw)
    h.wall_panel((P1, PY), (P1, -PY), D1, PH, 0.08, PAINT, CREAM, windows=[(0.18, 0.88, *zz), (0.98, 1.52, *zz), (1.62, 2.32, *zz)], **pw)
    h.wall_panel((P0, -PY), (P0, PY), D1, PH, 0.08, PAINT, CREAM, doors=[(0.62, 1.88, D1 + 2.18)], **pw)
    h.box(((P0 + P1) / 2, 0, PH + 0.05), (P1 - P0 + 0.5, 2 * PY + 0.5, 0.10), PAINT, WINE, bevel=0.03)
    h.box(((P0 + P1) / 2, 0, PH + 0.13), (P1 - P0 + 0.2, 2 * PY + 0.2, 0.08), PAINT, IVORY, bevel=0.03)
    x0, x1, y1, zt = P0 - 0.05, P1 + 0.05, PY + 0.05, PH + 0.17         # hipped roof with a lantern
    R0 = [(x0, -y1, zt), (x1, -y1, zt), (x1, y1, zt), (x0, y1, zt)]
    R1 = [(x0 + 0.9, -0.35, zt + 0.55), (x1 - 0.9, -0.35, zt + 0.55), (x1 - 0.9, 0.35, zt + 0.55), (x0 + 0.9, 0.35, zt + 0.55)]
    for q in range(4):
        w = (q + 1) % 4
        h.poly([R0[q], R0[w], R1[w], R1[q]], SHEET, lin("#7A2A2A", 1.2), ((0, -1, 1), (1, 0, 1), (0, 1, 1), (-1, 0, 1))[q])
        h.pipe([R0[q], R1[q]], 0.03, BRASS, GOLD, 5)
    h.poly(R1, SHEET, lin("#7A2A2A", 1.2), (0, 0, 1))
    c = ((P0 + P1) / 2, 0, zt + 0.55)
    h.lathe([(0.30, 0), (0.30, 0.06), (0.20, 0.10), (0.20, 0.13)], c, PAINT, IVORY, 10)
    h.lathe([(0.16, 0.13), (0.18, 0.25), (0.16, 0.42)], c, GLOW, lin("#FFD48A"), 10)
    h.lathe([(0.24, 0.42), (0.20, 0.50), (0.05, 0.62), (0.02, 0.85), (0.05, 0.88), (0, 0.95)], c, BRASS, GOLD, 10)
    for sg in (1, -1):
        for x in (P0, P1):
            column(h, (x, sg * (PY + 0.02), D1), PH - D1, 0.05)
        bulb_row(h, [(P0 - 0.2, sg * (PY + 0.27), PH + 0.05), (P1 + 0.2, sg * (PY + 0.27), PH + 0.05)], every=0.30, r=0.026)
    bulb_row(h, [(P1 + 0.27, -PY - 0.2, PH + 0.05), (P1 + 0.27, PY + 0.2, PH + 0.05)], every=0.30, r=0.026)
    # ------------------------------------------------ funnels, with a brace and crowns
    for sg in (1, -1):
        c = (0.5, sg * 2.05, D1)
        h.lathe([(0.46, 0), (0.46, 0.10), (0.36, 0.16), (0.34, 0.6), (0.31, 0.62), (0.31, 2.15)], c, SHEET, HULLC, 16)
        h.lathe([(0.315, 2.15), (0.315, 2.55)], c, SHEET, lin("#A8262A", 1.25), 16)
        h.lathe([(0.31, 2.55), (0.31, 3.0)], c, SHEET, HULLC, 16)
        h.lathe([(0.31, 3.0), (0.36, 3.07), (0.48, 3.37), (0.50, 3.37), (0.40, 3.05), (0.27, 2.95), (0.27, 2.65), (0, 2.65)], c, BRASS, GOLD, 16)
        for q in range(12):
            a = q * PI / 6
            h.lathe([(0.05, 0), (0.035, 0.05), (0, 0.16)], (c[0] + 0.48 * math.cos(a), c[1] + 0.48 * math.sin(a), D1 + 3.35), BRASS, GOLD, 5)
        for z in (0.62, 1.4, 2.15, 2.55):
            h.lathe([(0.325, z - 0.03), (0.345, z), (0.325, z + 0.03)], c, BRASS, GOLD, 16)
        h.solid((c[0], c[1], D1 + 1.2), (0.62, 0.62, 2.4))
        for x, y, z in ((-0.45, 3.25, D1 + 2.40), (P0 - 0.05, 1.45, PH + 0.02)):                                    # stays to the awning and the pilot house
            h.pipe([(c[0] + (0.3 if x > 0 else -0.3), c[1], D1 + 2.9), (x, sg * y, z)], 0.008, STEEL, IRON, 4)
    h.pipe([(0.5, -1.74, D1 + 2.75), (0.5, 1.74, D1 + 2.75)], 0.035, STEEL, HULLC, 6)
    star = [V((0.5, (0.42 if q % 2 == 0 else 0.18) * math.sin(q * PI / 5), D1 + 2.75 + (0.42 if q % 2 == 0 else 0.18) * math.cos(q * PI / 5))) for q in range(10)]
    for n_ in (1, -1):
        for q in range(10):
            h.poly([V((0.5 + n_ * 0.09, 0, D1 + 2.75)), star[q] + V((n_ * 0.03, 0, 0)), star[(q + 1) % 10] + V((n_ * 0.03, 0, 0))], BRASS, GOLD, (n_, 0, 0))
        bulb_row(h, [p + V((n_ * 0.05, 0, 0)) for p in star + star[:1]], every=0.12, r=0.022)
    # ------------------------------------------------ striped awning over the upper lounge, on brass posts
    A0, A1, AZ = -9.95, -0.35, D1 + 2.42
    arch = lambda y: AZ + 0.55 * (1 - (y / 3.42) ** 2)
    nx = 22
    for q in range(nx):
        x0, x1 = lerp(A0, A1, q / nx), lerp(A0, A1, (q + 1) / nx)
        rowsA = [[(x, y, arch(y) - 0.03 * math.sin(PI * (x - x0) / (x1 - x0))) for x in (x0, (x0 + x1) / 2, x1)] for y in [-3.42 + 6.84 * w / 12 for w in range(13)]]
        h.sheet_of(rowsA, FABRIC, (lin("#A3262C", 1.25), lin("#E9DDBF", 1.2))[q % 2], n=(0, 0, 1), two=True)
        for sg in (1, -1):                                              # scalloped edge
            for n_ in (1, -1):
                h.poly([(x0, sg * 3.42, AZ), (x1, sg * 3.42, AZ), (x1, sg * 3.44, AZ - 0.16), ((x0 + x1) / 2, sg * 3.45, AZ - 0.27), (x0, sg * 3.44, AZ - 0.16)], FABRIC, (lin("#E9DDBF", 1.2), lin("#A3262C", 1.25))[q % 2], (0, n_ * sg, 0))
    for x in [lerp(A0 + 0.1, A1 - 0.1, q / 4) for q in range(5)]:
        h.pipe([(x, -3.40 + 6.8 * w / 10, arch(-3.40 + 6.8 * w / 10) - 0.045) for w in range(11)], 0.025, BRASS, GOLD, 5)
        for sg in (1, -1):
            h.lathe([(0.05, 0), (0.05, 0.05), (0.028, 0.08), (0.028, 2.36)], (x, sg * 3.28, D1), BRASS, GOLD, 8)
        h.pipe([(x, -3.3, AZ - 0.02), (x, 3.3, AZ - 0.02)], 0.014, BRASS, GOLD, 4)
    # roof sign on a frame, read from both sides
    zS = AZ + 1.45
    for n_ in (1, -1):
        for q, ch in enumerate("CASINO"):
            x = -6.0 + (q - 2.5) * 1.15 * -n_
            h.text(ch, 1.25, (x, n_ * 0.05, zS + 0.55), (-n_, 0, 0), (0, 0, 1), (0, n_, 0), 0.05, PAINT, RED, 0.03)
            h.text(ch, 1.10, (x, n_ * 0.105, zS + 0.55), (-n_, 0, 0), (0, 0, 1), (0, n_, 0), 0.006, GLOW, shade(lin("#FFC24A"), 0.8), -0.02)
        for z in (zS + 0.03, zS + 1.08):
            bulb_row(h, [(-9.55, n_ * 0.09, z), (-2.45, n_ * 0.09, z)], every=0.24, r=0.026, tints=["#FFE9BE", "#FF9A50"])
    h.box((-6.0, 0, zS + 0.555), (7.1, 0.10, 1.06), SHEET, lin("#5A1420", 1.6), bevel=0.02)
    for z in (zS + 0.03, zS + 1.08):
        h.pipe([(-9.55, 0, z), (-2.45, 0, z)], 0.045, STEEL, HULLC, 5)
    for x in (-9.5, -7.75, -6.0, -4.25, -2.5):
        h.pipe([(x, 0, arch(0) - 0.05), (x, 0, zS + 1.08)], 0.03, STEEL, HULLC, 5)
        for sg in (1, -1):
            h.pipe([(x, sg * 0.9, arch(0.9) - 0.03), (x, 0, zS + 0.1)], 0.018, STEEL, HULLC, 4)
    # a second board over the wheel house looks to the bow, where a funnel can stand before the big one
    h.box((P1 + 0.14, 0, PH + 0.60), (0.08, 2.7, 0.62), SHEET, lin("#5A1420", 1.6), bevel=0.02)
    h.text("CASINO", 0.50, (P1 + 0.19, 0, PH + 0.59), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.012, GLOW, shade(lin("#FFC24A"), 0.8), 0.004)
    for z in (PH + 0.32, PH + 0.88):
        bulb_row(h, [(P1 + 0.19, -1.32, z), (P1 + 0.19, 1.32, z)], every=0.22, r=0.022, tints=["#FFE9BE", "#FF9A50"])
    for y in (-1.0, 1.0):
        h.pipe([(P1 + 0.08, y, PH + 0.8), (P1 - 0.55, y * 0.8, PH + 0.42)], 0.02, STEEL, HULLC, 5)
    # ------------------------------------------------ stern wheel
    wc, wr = V((-11.75, 0, 1.45)), 1.42
    for y in (-1.75, 0.0, 1.75):
        for r_ in (wr * 0.93, wr * 0.55):
            sweep(h, [wc + V((r_ * math.cos(2 * PI * q / 20), y, r_ * math.sin(2 * PI * q / 20))) for q in range(20)], rect(0.05, 0.07, -0.035), PAINT, RED, closed=True, up=V((0, 1, 0)))
        for q in range(10):
            a = 2 * PI * q / 10
            h.box(wc + V((math.cos(a), 0, math.sin(a))) * wr * 0.5 + V((0, y, 0)), (wr * 0.92, 0.05, 0.07), PAINT, shade(RED, h.r.uniform(0.85, 1.1)), rot=(0, -a, 0), bevel=0)
        h.lathe([(0, -0.07), (0.17, -0.07), (0.17, 0.07), (0, 0.07)], wc + V((0, y, 0)), STEEL, IRON, 10, rot=(PI / 2, 0, 0))
    for q in range(10):
        a = 2 * PI * q / 10
        h.box(wc + V((math.cos(a), 0, math.sin(a))) * wr * 0.86, (0.34, 3.72, 0.045), DECK, shade(lin("#A83A2C", 1.2), h.r.uniform(0.8, 1.1)), rot=(0, -a, 0), bevel=0)
    h.pipe([wc - V((0, 2.05, 0)), wc + V((0, 2.05, 0))], 0.075, STEEL, IRON, 10, caps=True)
    for sg in (1, -1):
        h.box((-11.1, sg * 2.08, 1.42), (1.75, 0.14, 0.26), DECK, WINE, bevel=0.02)
        h.lathe([(0, 0), (0.16, 0), (0.16, 0.06), (0.05, 0.10), (0, 0.10)], (wc.x, sg * 2.15, wc.z), BRASS, GOLD, 10, rot=(-sg * PI / 2, 0, 0))
        h.pipe([(-10.3, sg * 2.08, D1 - 0.25), (-11.8, sg * 2.08, 1.58)], 0.03, STEEL, IRON, 6)
        h.pipe([(wc.x + 0.6 * math.cos(0.8), sg * 1.95, wc.z + 0.6 * math.sin(0.8)), (-10.25, sg * 1.95, 1.95)], 0.045, BRASS, BRASSY, 7)      # crank rod
        P = [wc + V((-(wr + 0.12) * math.cos(t), sg * 2.0, (wr + 0.12) * math.sin(t))) for t in [0.9 + 2.0 * q / 9 for q in range(10)]]
    rowsW = [[wc + V((-(wr + 0.13) * math.cos(t), y, (wr + 0.13) * math.sin(t))) for t in [1.0 + 1.75 * q / 10 for q in range(11)]] for y in (-2.02, 2.02)]
    h.sheet_of(rowsW, SHEET, WINE, n=(0, 0, 1), two=True)
    for sg in (1, -1):
        h.pipe([p + V((0, 0, 0.0)) for p in rowsW[(sg + 1) // 2]], 0.028, BRASS, GOLD, 5)
    h.text("ŞANS", 0.34, wc + V((-(wr + 0.15) * math.cos(1.25), 0, (wr + 0.15) * math.sin(1.25))), (0, -1, 0), (math.sin(1.25), 0, math.cos(1.25)), (-math.cos(1.25), 0, math.sin(1.25)), 0.012, BRASS, GOLD, 0.01)
    h.solid((-10.25, 0, D0 + 1.3), (0.12, 6.6, 2.6))

    # ------------------------------------------------ foredeck
    c = (10.95, 0.0, D0)                                                # capstan
    i.lathe([(0.24, 0), (0.24, 0.06), (0.15, 0.10), (0.11, 0.30), (0.15, 0.46), (0.22, 0.50), (0.22, 0.60), (0.12, 0.64), (0, 0.65)], c, BRASS, BRASSY, 14)
    i.solid((c[0], c[1], D0 + 0.33), (0.4, 0.4, 0.66))
    for q in range(5):
        i.pipe([(10.35 + (0.17 + 0.0) * math.cos(a), 1.0 + 0.17 * math.sin(a), D0 + 0.025 + q * 0.04) for a in [w * PI / 7 for w in range(14)]], 0.022, FABRIC, STRAW, 5, closed=True)
    i.box((9.35, -2.15, D0 + 0.27), (0.5, 0.42, 0.54), VARNISH, MAHOG, bevel=0.02) if False else None
    for y in (1.35,):
        plant(i, 6.0, 2.55, D0, 1.5, pot=lin("#C99A48", 1.2))
    plant(i, 6.0, -2.75, D0, 1.3, pot=lin("#C99A48", 1.2))
    rug(i, B1 + 0.1, 7.2, -0.6, 1.4, D0, RED, GOLD, 0.35)
    # signboard at the gangplank
    with at(i, 6.75, 2.45, D0, 62):
        for sg in (1, -1):
            i.box((0, sg * 0.14, 0.5), (0.62, 0.03, 1.05), VARNISH, WALNUT, rot=(sg * 0.26, 0, 0), bevel=0.01)
            i.box((0, sg * 0.158, 0.52), (0.52, 0.03, 0.88), PAINT, lin("#23262A", 1.2), rot=(sg * 0.26, 0, 0), bevel=0.006)
        nn = V((0, -math.cos(0.26), math.sin(0.26)))
        up = V((0, math.sin(0.26), math.cos(0.26)))
        for body, z, sz, t in (("BU GECE", 0.80, 0.10, GOLD), ("ZAR", 0.60, 0.20, RED), ("7'NİN", 0.40, 0.11, IVORY), ("ALTI ÜSTÜ", 0.27, 0.09, IVORY)):
            i.text(body, sz, V((0, -0.176, 0.52)) + up * (z - 0.52), (1, 0, 0), up, nn, 0.004, PAINT, t, 0.002)

    # ------------------------------------------------ the hall
    H0, H1 = -5.45, B1 - 0.05
    for a, b, f, d in (((H0, 3.0), (H1, 3.0), (0, -1), ()), ((H0, -3.0), (H1, -3.0), (0, 1), ()), ((H1, -3.0), (H1, 3.0), (-1, 0), [(2.17, 3.83)]), ((H0, -3.0), (H0, 3.0), (1, 0), [(2.27, 3.73)]),
                       ((B0 + 0.05, 3.0), (-5.55, 3.0), (0, -1), ()), ((B0 + 0.05, -3.0), (-5.55, -3.0), (0, 1), ()), ((-5.55, -3.0), (-5.55, 3.0), (-1, 0), [(2.27, 3.73)])):
        wainscot(i, a, b, D0, 0.88, f, tint=MAHOG, doors=d, every=0.75)
    for x in (-3.25, -1.1, 1.05, 3.15):                                 # ceiling beams on pilasters
        i.box((x, 0, CEIL - 0.07), (0.16, 6.0, 0.14), VARNISH, MAHOG, bevel=0.02)
        for sg in (1, -1):
            i.box((x, sg * 2.96, D0 + 1.25), (0.18, 0.08, 2.4), VARNISH, MAHOG, bevel=0.015)
            i.box((x, sg * 2.92, CEIL - 0.22), (0.14, 0.18, 0.18), VARNISH, shade(MAHOG, 1.2), bevel=0.03)
            sconce(i, (x, sg * 2.915, D0 + 1.72), (0, -sg))
    for a, b in ((H0, -3.25), (-3.25, -1.1), (-1.1, 1.05), (1.05, 3.15), (3.15, H1)):                      # gold lines in the ceiling bays
        P = [(a + 0.28, -2.6), (b - 0.28, -2.6), (b - 0.28, 2.6), (a + 0.28, 2.6)]
        sweep(i, [(x, y, CEIL - 0.03) for x, y in P], rect(0.05, 0.03), BRASS, GOLD, closed=True)
    for sg in (1, -1):
        i.box(((H0 + H1) / 2, sg * 2.95, CEIL - 0.05), (H1 - H0, 0.10, 0.10), VARNISH, WALNUT, bevel=0.03)
    for x in (2.1, -2.2):
        rosette(i, (x, 0, CEIL))
    for sg in (1, -1):                                                  # portieres at the door of the cash room
        drape(i, (H0 + 0.02, sg * 1.16), (H0 + 0.02, sg * 0.66), D0 + 0.03, D0 + 2.36, (1, 0), shade(RED, 0.9))
    i.pipe([(H0 + 0.06, -1.24, D0 + 2.36), (H0 + 0.06, 1.24, D0 + 2.36)], 0.018, BRASS, GOLD, 6, caps=True)
    borne(i, 4.72, 2.20, D0)
    seats.add(4.72 - 0.47, 2.20, D0, 180, 0.44)                        # G-332: the two sides of it that are not at a wall
    seats.add(4.72, 2.20 - 0.47, D0, -90, 0.44)
    chandelier(i, (2.1, 0, CEIL), 0.52, 8, drop=0.10)
    chandelier(i, (-2.2, 0, CEIL), 0.52, 8, drop=0.10)
    rug(i, -5.2, 5.35, -0.95, 0.95, D0, WINE, GOLD, 0.44)
    DEAL = [((2.55, 2.62), -90)]
    for q, ((x, y), yaw) in enumerate(DEAL):
        with at(i, x, y, D0, yaw):
            dice_table(i, shortest=0.12)
            i.box((-0.02, 0, 0.012), (0.55, 0.9, 0.024), FABRIC, DARK, bevel=0.01)
        a = math.radians(yaw)
        s.trader((x, y, D0), yaw, (x + 0.9 * math.cos(a), y + 0.9 * math.sin(a), D0 + 0.95), (1.94, 1.6, 1.9), name="dealer%d" % q)
        ty = y + 0.93 * math.sin(a)
        for dx in (-0.45, 0.45):
            billiard_lamp(i, x + dx, ty, D0 + 2.02, CEIL)
        i.pipe([(x - 0.5, ty, D0 + 2.19), (x + 0.5, ty, D0 + 2.19)], 0.012, BRASS, GOLD, 5, caps=True)
        i.text("ZAR", 0.24, (x, y - (0.0 if y < 0 else 0.0) + (0.33 if y > 0 else -0.33), D0 + 2.32), (1 if y > 0 else -1, 0, 0), (0, 0, 1), (0, -1 if y > 0 else 1, 0), 0.02, GLOW, lin("#FFB03A"), 0.012)
    pal = [(RED, "#FF7040", "777"), (GREEN, "#60E080", "BAR"), (NAVY, "#60A0FF", "$$$"), (lin("#6B2A78", 1.3), "#D070FF", "777"), (lin("#B8781E", 1.3), "#FFD040", "ŞANS"), (WINE, "#FF5060", "BAR")]
    GAMES = []                                                         # name, kind, origin, the way it looks (degrees round z in this frame)
    for q, (t, l, w) in enumerate(pal):
        x = 0.72 + q * 0.80
        with at(i, x, -2.93, D0, 0):
            slot_cabinet(i, t, l, w)
        stool(i, x, -2.02, D0, 0.60, pal[(q + 2) % 6][0], seg=14)
        GAMES.append(("slot_%d" % q, "slot", (x, -2.93, D0), 90))
    with at(i, -0.35, 2.92, D0, 0):
        fortune_wheel(i, moving=False)
    GAMES.append(("wheel", "wheel", (-0.35, 2.92, D0), -90))
    # bar in the aft corner on +y
    with at(i, -3.75, 1.78, D0, 0):
        bar_front(i, 2.6)
        for x in (-0.95, -0.3, 0.35):
            glass_cup(i, (x + i.r.uniform(-0.1, 0.1), 0.05, 1.05))
        i.lathe([(0.10, 0), (0.10, 0.015), (0.03, 0.03), (0.03, 0.34), (0.05, 0.36), (0, 0.40)], (0.85, 0.28, 1.05), BRASS, GOLD, 10)      # beer tap
        for x in (-0.06, 0.06):
            i.pipe([(0.85 + x, 0.28, 1.35), (0.85 + x, 0.20, 1.35), (0.85 + x, 0.19, 1.28)], 0.012, BRASS, GOLD, 5)
            i.pipe([(0.85 + x, 0.27, 1.37), (0.85 + x, 0.27, 1.50)], 0.016, VARNISH, RED, 6)
        for q in range(4):
            stool(i, -1.0 + q * 0.62, -0.42, 0, 0.74, (RED, WINE)[q % 2])
            seats.on((-3.75, 1.78, D0), 0, -1.0 + q * 0.62, -0.42, 90, 0.79, "Bar")
        i.box((-0.35, 1.16, 0.45), (3.1, 0.10, 0.9), VARNISH, WALNUT, bevel=0.01)
        for z in (0.92, 1.28, 1.64):                                     # shelves before the windows
            i.box((-0.1, 1.06, z), (2.6, 0.26, 0.03), VARNISH, MAHOG, bevel=0.006)
            if z < 1.9:
                bottles(i, -1.35, 1.15, 1.06, z + 0.015, every=0.14)
        i.box((-0.1, 1.17, 1.32), (2.6, 0.02, 0.85), GLASS, lin("#C8D8DC"), bevel=0)
        for x in (-1.42, 1.22):
            i.box((x, 1.07, 1.40), (0.07, 0.28, 1.05), VARNISH, WALNUT, bevel=0.012)
        i.box((-0.1, 1.07, 2.02), (2.75, 0.30, 0.14), VARNISH, WALNUT, bevel=0.03)
        i.text("BAR", 0.24, (-0.1, 0.94, 2.20), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0.02, GLOW, lin("#FF6A4A"), 0.010)
        i.solid((-0.1, 1.05, 1.0), (2.9, 0.36, 2.0))
        i.solid((-1.45, 0.75, 0.5), (0.2, 0.7, 1.0))
    # blackjack on -y, between the slot machines and the aft wall
    x, y = -2.30, -2.62
    with at(i, x, y, D0, 90):
        blackjack_table(i)
        i.box((-0.02, 0, 0.012), (0.55, 0.9, 0.024), FABRIC, DARK, bevel=0.01)
    s.trader((x, y, D0), 90, (x, y + 0.9, D0 + 0.95), (1.94, 3.6, 1.9), name="dealer1")
    GAMES.append(("blackjack", "blackjack", (x, y, D0), 90))
    for dx in (-0.95, 0, 0.95):
        billiard_lamp(i, x + dx, y + 0.80, D0 + 2.02, CEIL)
    i.pipe([(x - 1.0, y + 0.80, D0 + 2.19), (x + 1.0, y + 0.80, D0 + 2.19)], 0.012, BRASS, GOLD, 5, caps=True)
    i.text("21", 0.26, (x, y - 0.33, D0 + 2.32), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.02, GLOW, lin("#FFB03A"), 0.012)
    frame(i, (-5.43, -2.1, D0 + 1.65), 0.9, 0.65, (1, 0))
    frame(i, (-5.43, 1.55, D0 + 1.65), 0.65, 0.85, (1, 0))
    i.text("KASA", 0.20, (-5.42, 0, D0 + 2.40), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.02, GLOW, lin("#FFC24A"), 0.010)
    plant(i, 5.25, -1.55, D0, 1.2, pot=lin("#2E5E66", 1.3)) if False else None
    for sg in (1, -1):                                                 # curtains at the windows
        for x0, x1 in ((-9.3, -8.1), (-7.3, -6.1), (-2.9, -1.6), (-0.6, 0.7), (1.4, 2.7), (3.6, 4.9)) + (((-4.9, -3.6),) if sg < 0 else ()):
            i.pipe([(x0 - 0.18, sg * 2.93, zw1 + 0.12), (x1 + 0.18, sg * 2.93, zw1 + 0.12)], 0.014, BRASS, GOLD, 5, caps=True)
            for e, x in ((1, x0 - 0.12), (-1, x1 + 0.12)):
                rowsC = [[(x + e * w * (0.0625 + 0.025 * abs(z - 0.45)), sg * (2.93 + 0.018 * math.cos(w * PI)), zw1 + 0.12 - 1.2 * z) for w in range(5)] for z in (0, 0.3, 0.65, 1.0)]
                i.sheet_of(rowsC, FABRIC, shade(RED, 0.8), n=(0, -sg, 0), two=False)
    # ------------------------------------------------ cash room
    CX = -7.95
    with at(i, CX, 0, D0, -90):                                        # counter across, the guests are at +x: its -y looks to +x
        with contextlib.nullcontext():
            pass
    with at(i, CX, 0, D0, 90):
        bar_front(i, 5.9, 1.05, 0.55, solid=False)
        for q in range(9):
            i.lathe([(0.05, 1.05), (0.05, 1.09), (0.02, 1.12), (0.02, 2.30), (0.045, 2.34), (0.045, 2.40)], (-2.9 + q * 0.725, 0.12, 0), BRASS, GOLD, 7)
        for q in range(36):
            x = -2.9 + (q + 0.5) * 5.8 / 36
            if min(abs(x + 1.09), abs(x - 1.09)) > 0.30:
                i.pipe([(x, 0.12, 1.10), (x, 0.12, 2.32)], 0.008, BRASS, GOLD, 4)
            else:
                i.pipe([(x, 0.12, 1.62), (x, 0.12, 2.32)], 0.008, BRASS, GOLD, 4)
        i.box((0, 0.12, 2.36), (5.9, 0.10, 0.09), VARNISH, MAHOG, bevel=0.02)
        i.box((0, 0.12, 1.70), (5.9, 0.03, 0.03), BRASS, GOLD, bevel=0.005)
        for x, w in ((-1.09, "GİŞE 1"), (1.09, "GİŞE 2")):
            i.box((x, 0.05, 1.86), (0.62, 0.04, 0.20), PAINT, DARK, bevel=0.01)
            i.text(w, 0.13, (x, 0.028, 1.86), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0.004, PAINT, GOLD, 0.003)
            chips(i, (x, 0.12, 1.05), 7, 0.022, 0.14)
            bank_lamp(i, x - 0.40, 0.30, 1.05)
            for z in range(3):
                i.box((x + 0.42, 0.2, 1.075 + z * 0.035), (0.16, 0.08, 0.03), FABRIC, lin("#7FA070", 1.15), bevel=0.003, rot=(0, 0, 0.1 * z))
        i.solid((0, 0.2, 1.2), (5.9, 0.5, 2.4))
    vx = B0 + 0.09                                                     # the round vault door
    R = V((1, 0, 0)).to_track_quat("Z", "Y").to_matrix()
    i.lathe([(0, 0.0), (1.02, 0.0), (1.02, 0.10), (0.90, 0.12), (0.90, 0.05), (0.84, 0.05), (0.84, 0.16), (0.70, 0.20), (0.30, 0.20), (0.26, 0.24), (0, 0.24)], (vx, 0, D0 + 1.12), STEEL, lin("#A9AEB2", 1.2), 28, rot=R)
    for q in range(12):
        a = q * PI / 6
        i.lathe([(0.045, 0.12), (0.045, 0.18), (0, 0.19)], (vx, 0.96 * math.cos(a), D0 + 1.12 + 0.96 * math.sin(a)), BRASS, GOLD, 7, rot=R)
        if q % 2:
            i.pipe([(vx + 0.215, 0.32 * math.cos(a), D0 + 1.12 + 0.32 * math.sin(a)), (vx + 0.215, 0.82 * math.cos(a), D0 + 1.12 + 0.82 * math.sin(a))], 0.028, BRASS, CHROME, 7)
    i.pipe([(vx + 0.34, 0.27 * math.cos(a), D0 + 1.12 + 0.27 * math.sin(a)) for a in [q * PI / 8 for q in range(16)]], 0.018, BRASS, GOLD, 6, closed=True)
    for q in range(5):
        a = q * 2 * PI / 5
        i.pipe([(vx + 0.26, 0, D0 + 1.12), (vx + 0.34, 0.27 * math.cos(a), D0 + 1.12 + 0.27 * math.sin(a))], 0.014, BRASS, GOLD, 5)
    for q in range(5):                                                 # money bags and bars
        p = (-9.32 + (q % 2) * 0.34, 1.35 + q * 0.30, D0)
        i.lathe([(0.0, 0), (0.15, 0.01), (0.19, 0.12), (0.15, 0.28), (0.05, 0.36), (0.09, 0.43), (0, 0.41)], p, FABRIC, shade(STRAW, i.r.uniform(0.8, 1.05)), 10)
        i.text("$", 0.12, (p[0] + 0.184, p[1], D0 + 0.13), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.006, FABRIC, DARK, 0.006)
    for z in range(3):
        for q in range(4 - z):
            for w in range(2):
                i.box((-9.5 + w * 0.24, -1.7 - (q + z * 0.5) * 0.12, D0 + 0.04 + z * 0.065), (0.21, 0.10, 0.06), BRASS, GOLD, bevel=0.012)
    i.box((-9.72, 2.56, D0 + 0.95), (0.36, 0.78, 1.90), STEEL, lin("#5E676B", 1.2), bevel=0.012)                      # deposit boxes
    for z in range(7):
        for q in range(3):
            p = V((-9.535, 2.56 + (q - 1) * 0.24, D0 + 0.22 + z * 0.245))
            i.box(p, (0.012, 0.225, 0.23), STEEL, shade(lin("#A9AEB2", 1.2), i.r.uniform(0.8, 1.1)), bevel=0, skip="x")
            i.lathe([(0.014, 0), (0, 0.012)], p + V((0.006, 0.05, 0)), BRASS, GOLD, 5, rot=(0, PI / 2, 0))
    i.box((-9.55, -2.6, D0 + 0.55), (0.55, 0.62, 1.10), STEEL, lin("#31483C", 1.3), bevel=0.02)                      # small safe
    i.lathe([(0, 0), (0.06, 0), (0.05, 0.04), (0, 0.045)], (-9.27, -2.6, D0 + 0.62), BRASS, GOLD, 10, rot=R)
    with at(i, -6.62, 2.93, D0, 0):
        sofa(i, 1.7, WINE)
    for q in (-0.6, 0, 0.6):
        seats.on((-6.62, 2.93, D0), 0, q, -0.50, -90, 0.44)
    with at(i, -6.6, -2.93, D0, 0):
        slot_cabinet(i, GOLD, "#FFE070", "777")
        i.text("BÜYÜK ÖDÜL", 0.16, (0, 0.10, 2.02), (-1, 0, 0), (0, 0, 1), (0, 1, 0), 0.02, GLOW, lin("#FF5A3A"), 0.008)
    GAMES.append(("slot_cash", "slot", (-6.6, -2.93, D0), 90))
    plant(i, -5.95, -2.55, D0, 1.2, pot=lin("#7A1E28", 1.3))
    rug(i, -7.75, -5.65, -1.5, 1.5, D0, GREEN, GOLD, 0.34, IVORY)
    chandelier(i, (-6.65, 0, CEIL), 0.38, 6, drop=0.06)
    sconce(i, (-9.88, 1.9, D0 + 1.8), (1, 0))
    sconce(i, (-9.88, -1.9, D0 + 1.8), (1, 0))
    frame(i, (-5.57, 1.75, D0 + 1.65), 1.0, 0.7, (-1, 0))
    frame(i, (-5.57, -1.75, D0 + 1.65), 1.0, 0.7, (-1, 0))

    # ------------------------------------------------ pilot house inside
    c = V((4.25, 0, D1))
    i.lathe([(0.16, 0), (0.16, 0.05), (0.07, 0.10), (0.07, 0.85), (0.10, 0.9), (0.10, 1.05), (0, 1.07)], c, VARNISH, MAHOG, 10)
    cc = c + V((-0.14, 0, 1.0))
    i.pipe([cc + V((0, 0.38 * math.cos(a), 0.38 * math.sin(a))) for a in [q * PI / 9 for q in range(18)]], 0.026, VARNISH, MAHOG, 7, closed=True)
    for q in range(8):
        a = q * PI / 4
        d = V((0, math.cos(a), math.sin(a)))
        i.pipe([cc + d * 0.05, cc + d * 0.52], 0.017, VARNISH, OAK, 6)
    i.lathe([(0, -0.03), (0.07, -0.03), (0.07, 0.03), (0, 0.04)], cc, BRASS, GOLD, 10, rot=R)
    for y, b_ in ((0.85, 1), (-0.85, 0)):                                # engine telegraph, compass
        i.lathe([(0.13, 0), (0.13, 0.03), (0.05, 0.07), (0.045, 0.88)], (4.35, y, D1), BRASS, GOLD, 10)
        i.lathe([(0, -0.06), (0.15, -0.06), (0.17, 0), (0.15, 0.06), (0, 0.06)], (4.35, y, D1 + 1.02), BRASS, GOLD, 14, rot=R if b_ else (0, 0, 0))
        i.lathe([(0, -0.064), (0.13, -0.064)] if b_ else [(0, 0.064), (0.13, 0.064)], (4.35, y, D1 + 1.02), FABRIC, IVORY, 14, rot=R if b_ else (0, 0, 0))
    i.pipe([(4.28, 0.85, D1 + 1.02), (4.27, 0.85, D1 + 1.17)], 0.010, PAINT, RED, 4)
    i.box((2.9, -0.98, D1 + 0.40), (1.1, 0.42, 0.80), VARNISH, OAK, bevel=0.012)
    i.solid((2.9, -0.98, D1 + 0.42), (1.1, 0.42, 0.84))
    i.poly([(2.42, -1.15, D1 + 0.805), (3.3, -1.12, D1 + 0.805), (3.28, -0.8, D1 + 0.805), (2.45, -0.82, D1 + 0.805)], FABRIC, STRAW, (0, 0, 1))
    i.lathe([(0.03, 0), (0.03, 0.02), (0, 0.022)], (3.05, -0.95, D1 + 0.806), BRASS, GOLD, 8)
    with at(i, 2.9, 1.18, D1, 0):
        sofa(i, 0.95, GREEN, depth=0.5)
    seats.on((2.9, 1.18, D1), 0, 0, -0.42, -90, 0.44)                   # a narrow bench: one place
    i.lathe([(0.24, 0), (0.24, -0.04), (0.20, -0.05)], (3.4, 0, PH - 0.01), BRASS, GOLD, 16)                    # lamps, no light of their own in the engine
    i.lathe([(0, -0.15), (0.12, -0.13), (0.20, -0.05)], (3.4, 0, PH - 0.01), GLOW, lin("#FFD9A0"), 16)
    for sg in (1, -1):
        sconce(i, (2.32, sg * 1.0, D1 + 1.75), (1, 0))
        i.box((4.80, sg * 0.62, PH - 0.10), (0.03, 0.95, 0.03), GLOW, shade(lin("#FFD9A0"), 0.7), bevel=0)
        i.box((3.55, sg * (PY - 0.07), PH - 0.10), (2.2, 0.03, 0.03), GLOW, shade(lin("#FFD9A0"), 0.7), bevel=0)

    # ------------------------------------------------ upper lounge
    with at(i, -7.10, 0, D1, 0):
        roulette_table(i)
        i.box((-0.02, 0, 0.022), (0.55, 0.9, 0.024), FABRIC, DARK, bevel=0.01)
    s.trader((-7.10, 0, D1), 0, (-5.45, 0, D1 + 0.95), (3.0, 1.6, 1.9), name="dealer2")
    GAMES.append(("roulette", "roulette", (-7.10, 0, D1), 0))
    bows = [lerp(A0 + 0.1, A1 - 0.1, q / 4) for q in range(5)]
    i.pipe([(bows[1], 0, AZ - 0.02), (bows[3], 0, AZ - 0.02)], 0.018, BRASS, GOLD, 6)      # lamps over it on a bar between two bows
    for x in (-6.38, -5.40, -4.42):
        billiard_lamp(i, x, 0, D1 + 2.02, AZ - 0.02)
    # the sign hangs across the way from the stairs, on the pilot house
    x, y, z = 2.34, -2.16, D1 + 2.31
    i.box((x, y, z), (0.05, 1.56, 0.38), VARNISH, lin("#7A1620", 1.5), bevel=0.012)
    for sg in (1, -1):
        sweep(i, [(x, y - 0.78, z + sg * 0.19), (x, y + 0.78, z + sg * 0.19)], rect(0.07, 0.022, -0.011), BRASS, GOLD)
        i.box((x, y + sg * 0.78, z), (0.07, 0.022, 0.40), BRASS, GOLD, bevel=0)
        i.pipe([(x, y + 0.88, z + sg * 0.13), (x, y + 0.77, z + sg * 0.13)], 0.014, BRASS, GOLD, 5)
        for side in (1, -1):
            for a in range(12):                                        # a little wheel on both ends
                for g0, g1, t in ((0.03, 0.105, (RED, shade(DARK, 0.8))[a % 2]), (0.105, 0.120, GOLD)):
                    i.poly([(x + side * 0.0275, y + sg * 0.63 + g * math.cos(w * PI / 6), z + g * math.sin(w * PI / 6)) for g, w in ((g0, a), (g1, a), (g1, a + 1), (g0, a + 1))], FABRIC, t, (side, 0, 0))
        i.lathe([(0.03, 0), (0.02, 0.01), (0, 0.012)], (x + 0.027, y + sg * 0.63, z), BRASS, GOLD, 8, rot=(0, PI / 2, 0))
    i.text("RULET", 0.31, (x + 0.026, y, z), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.012, GLOW, lin("#FFB03A"), 0.012)
    for q, (x, y) in enumerate(((-1.75, -2.45), (-4.0, -2.45), (-6.25, -2.45), (-2.3, 2.35))):
        round_table(i, x, y, D1, 0.40, 0.74, cloth=(IVORY, lin("#C23A34", 1.2))[q % 2])
        for a in (0, 180):
            w = math.radians(a + 0)
            turn = a + 180 + i.r.uniform(-12, 12)
            chair(i, x + 0.72 * math.cos(w), y + 0.72 * math.sin(w), D1, turn, OAK, (RED, GREEN, NAVY, WINE)[(q + a // 180) % 4])
            seats.on((x + 0.72 * math.cos(w), y + 0.72 * math.sin(w), D1), turn, 0.03, 0, 0, 0.495)
        glass_cup(i, (x + 0.12, y - 0.1, D1 + 0.745))
        glass_cup(i, (x - 0.15, y + 0.12, D1 + 0.745), drink=lin("#A82A3A", 1.3))
        i.bottle((x, y + 0.02, D1 + 0.745), 0.30, lin("#2F5A33", 1.3), label=IVORY)
        if q % 2:
            chips(i, (x + 0.2, y + 0.15, D1 + 0.747), 4)
    # upright piano, its player looks aft. G-333: its keys are not in this mesh: the game puts SM_Casino_PianoKeyWhite / _Black on it ("piano" of the json)
    with at(i, *PIANO_AT[:2], D1, PIANO_AT[2]):
        i.box((0, 0.12, 0.62), (1.45, 0.30, 1.24), VARNISH, DARK, bevel=0.02)
        i.box((0, -0.14, 0.66), (1.40, 0.30, 0.12), VARNISH, DARK, bevel=0.02)
        i.box((0, 0.12, 1.255), (1.50, 0.36, 0.03), VARNISH, DARK, bevel=0.01)
        i.box((0, -0.05, 1.0), (0.5, 0.02, 0.26), FABRIC, IVORY, rot=(0.2, 0, 0), bevel=0)
        for sg in (1, -1):
            i.lathe([(0.05, 0), (0.035, 0.1), (0.045, 0.6)], (sg * 0.64, -0.24, 0), VARNISH, DARK, 8)
            i.pipe([(sg * 0.5, -0.04, 1.10), (sg * 0.5, -0.12, 1.12), (sg * 0.5, -0.12, 1.16)], 0.010, BRASS, GOLD, 5)
            i.lathe([(0.02, 0), (0.02, 0.10), (0, 0.13)], (sg * 0.5, -0.12, 1.16), GLOW, lin("#FFD48A"), 6)
        i.solid((0, 0.05, 0.62), (1.5, 0.6, 1.25))
        stool(i, 0, STOOL_Y, 0, STOOL_TOP - 0.05, WINE)
    with at(i, -7.3, 3.14, D1, 0):
        sofa(i, 2.2, GREEN)
    for q in (-0.7, 0, 0.7):
        seats.on((-7.3, 3.14, D1), 0, q, -0.50, -90, 0.44)
    with at(i, -5.2, 3.14, D1, 0):
        i.box((0, -0.25, 0.42), (0.8, 0.42, 0.84), VARNISH, MAHOG, bevel=0.02)
        i.box((0, -0.25, 0.86), (0.9, 0.5, 0.04), VARNISH, WALNUT, bevel=0.012)
        bottles(i, -0.38, 0.38, -0.2, 0.88)
        i.lathe([(0.10, 0), (0.13, 0.17), (0.14, 0.18)], (0.22, -0.38, 0.88), BRASS, CHROME, 12)
        i.lathe([(0.134, 0.16), (0.06, 0.175), (0, 0.165)], (0.22, -0.38, 0.88), GLASS, lin("#BFE0EA"), 8)
        i.solid((0, -0.25, 0.45), (0.9, 0.5, 0.9))
    for x in (-0.9, -9.6):
        plant(i, x, 2.75, D1, 1.4, pot=lin("#C99A48", 1.2))
    plant(i, -8.6, -2.75, D1, 1.4, pot=lin("#C99A48", 1.2))
    rug(i, -8.4, -1.2, -0.75, 0.75, D1, lin("#8A2430", 1.25), GOLD, 0.5)
    for sg in (1, -1):
        for a, b in zip([lerp(A0 + 0.1, A1 - 0.1, q / 4) for q in range(4)], [lerp(A0 + 0.1, A1 - 0.1, q / 4) for q in range(1, 5)]):
            i.bulbs([(a, sg * 3.2, AZ - 0.05), (b, sg * 3.2, AZ - 0.05)], every=0.48, sag=0.10, r=0.03)
    for x in (-8.6, -2.9, -1.2):
        i.lantern((x, 0, arch(0) - 0.05), GOLD, "#FFC46B", 1.5)
    for sg in (1, -1):
        life_ring(i, (-0.1 - 8.0 * 0, sg * 3.40, D1 + 0.55), (0, sg, 0))
        life_ring(i, (-6.0, sg * 3.40, D1 + 0.55), (0, sg, 0))
    for x, yaw, t in ((2.8, 3, RED), (4.3, -4, NAVY)):                 # in the sun at the rail beside the pilot house
        with at(i, x, 2.78, D1, yaw):
            deck_chair(i, (IVORY, t))
        seats.on((x, 2.78, D1), yaw, -0.13, 0, 0, 0.38)                # where its cloth is 38 cm high
    for x in (2.9, 4.4):
        flower_box(i, x, -3.03, D1, 1.0)
    with at(i, 5.72, 1.6, D1, 0):                                      # telescope at the front rail
        i.lathe([(0.13, 0), (0.05, 0.05), (0.035, 1.1)], (0, 0, 0), BRASS, GOLD, 8)
        i.pipe([(-0.22, 0, 1.12), (0.1, 0, 1.20)], 0.05, BRASS, GOLD, 9, caps=True)
        i.pipe([(0.1, 0, 1.20), (0.36, 0, 1.265)], 0.036, BRASS, BRASSY, 9, caps=True)

    # ------------------------------------------------ data
    # G-169: one lamp casts shadows; the others shine down and sideways (cone), so nothing comes up through the deck; each ends at the hull
    s.light("hall", (0, 0, 3.92), "#FFCB8A", 1250, 500, cone=75, shadow=True, specular=0.08)
    for n, x in (("fore", 2.10), ("aft", -2.20)):
        s.light("chandelier_" + n, (x, 0, 3.66), "#FFCB8A", 950, 470, cone=86, specular=0.05)
        s.light("glow_" + n, (x, 0, 3.52), "#FFCB8A", 100, 150, specular=0.05)          # the ceiling round the chandelier
    s.light("cash", (-7.4, 0, 3.66), "#FFC070", 850, 460, cone=86, specular=0.08)
    s.light("glow_cash", (-6.65, 0, 3.52), "#FFC070", 100, 150, specular=0.05)
    for n, x in (("lounge_aft", -8.2), ("lounge", -5.0), ("lounge_fore", -1.8)):
        s.light(n, (x, 0, 6.10), "#FFC98A", 700, 400, specular=0.12)
    g = [(8.3, 5.9), (8.3, 1.2)]
    s.walk("table0", g + [(7.4, 0.5), (5.0, 0), (3.6, -0.3), (2.55, 0.50)])
    s.walk("cash", g + [(7.4, 0.5), (5.0, 0), (3.5, -0.4), (-0.5, 0.3), (-4.8, -0.05), (-6.3, -0.05), (-6.9, 1.0)])
    s.walk("upper", g + [(9.0, 0.5), (10.3, -0.5), (10.35, SY), (9.7, SY), (6.0, SY), (5.65, -2.2), (1.75, -2.2), (1.55, 0), (2.9, 0.1)])
    s.walk("lounge", g + [(9.0, 0.5), (10.3, -0.5), (10.35, SY), (9.7, SY), (6.0, SY), (5.65, -2.2), (1.75, -2.2), (1.55, 0), (-1.0, 0), (-3.7, 0), (-3.7, 1.4), (-7.9, 1.4), (-7.9, 0)])
    aft = g + [(7.4, 0.5), (5.0, 0), (0.0, -0.3), (-0.6, 0.3), (-2.9, 0.1)]
    for q in range(6):
        s.walk("slot_%d" % q, g + [(7.4, 0.5), (5.0, 0), (0.72 + q * 0.80, -0.5), (0.72 + q * 0.80, -1.98)])
    s.walk("wheel", g + [(7.4, 0.5), (5.0, 0), (0.0, -0.3), (-0.35, 0.3), (-0.35, 2.05)])
    for q, a in enumerate(BJ_ANGLES):                                  # the eight places, side by side
        fwd, side = bj_place(a, 0.20, 1.52, 2.14)
        s.walk("blackjack_%d" % q, aft + [(-2.30 - side * 1.06, -0.7), (-2.30 - side, -2.62 + fwd)])
    s.walk("slot_cash", g + [(7.4, 0.5), (5.0, 0), (3.5, -0.4), (-0.5, 0.3), (-4.8, -0.05), (-6.3, -0.05), (-6.6, -1.0), (-6.6, -1.98)])
    deck = g + [(9.0, 0.5), (10.3, -0.5), (10.35, SY), (9.7, SY), (6.0, SY), (5.65, -2.2), (1.75, -2.2), (1.55, 0), (-1.0, 0), (-3.7, 0)]
    s.walk("sun_side", deck[:-2] + [(1.55, 1.85), (5.5, 1.85)])          # past the deck chairs to the telescope
    s.walk("roulette_end", deck)
    s.walk("roulette_left", deck + [(-3.7, 1.0), (-7.0, 1.0)])
    s.walk("roulette_right", deck + [(-3.7, -1.0), (-7.0, -1.0)])
    s.walk("piano", deck + [(-3.7, 1.35), (-5.2, 1.5), (-5.2, 2.25), (-5.2, 1.75), (-8.2, 1.3), (-8.55, 0.0)])          # past the players, by the bar chest
    s.walk("shut_side", [(10.3, 0.8), (10.3, -4.0)], must_fail=True)
    s.extra(games=[dict(name=n, kind=t, pos=[round(p[0] * 100, 1), round(-p[1] * 100, 1), round(p[2] * 100, 1)], yaw=-yaw) for n, t, p, yaw in GAMES])
    s.extra(deck_z=163, opening=dict(x=830, side=-1, width=144), decks=[163, 430])
    # G-332, G-333: seats, the telescope (it looks 14 degrees up), the piano; all in the hull's space of the game (cm, y to the right)
    pc, ps = math.cos(math.radians(PIANO_AT[2])), math.sin(math.radians(PIANO_AT[2]))
    spot = lambda x, y, z: [round((PIANO_AT[0] + x * pc - y * ps) * 100, 2), round(-(PIANO_AT[1] + x * ps + y * pc) * 100, 2) + 0.0, round((D1 + z) * 100, 2)]
    stool_ = Seats()
    stool_.on((*PIANO_AT[:2], D1), PIANO_AT[2], 0, STOOL_Y, 90, STOOL_TOP)
    way = -(PIANO_AT[2] - 90) % 360                                    # a key's +x: from its hinge to the player
    s.extra(seats=seats.check(), scopes=[scope(5.72 - 0.249, 1.6, D1 + 1.113, 0, 14.0)],
            piano=dict(seat=dict(at=stool_[0]["at"], yaw=stool_[0]["yaw"]), keys_yaw=way if way <= 180 else way - 360, first_midi=PIANO_FIRST,
                       keys=[dict(at=spot(x, KEY_REAR, (KEY_BLACK if b else KEY_WHITE)[3]), black=b) for x, b in piano_layout()]))
    s.boxes["_plank"] = [[[830, -267, 192], [124, 90, 12], 0, 0], [[830, -206, 174], [124, 32, 12], 0, 0], [[830, -456, 156], [124, 298, 10], 90, 0]]
    s.boxes["_plank"][2] = [[830, -456, 154.5], [298, 124, 10], 90, 14.6]
    return s


VIEWS = [("out", (17, 14, 6.5), (0.2, 0, 3.2), 38), ("out2", (-19, -12, 7.5), (-1, 0, 3.0), 38), ("bow", (13.2, 6.8, 3.9), (6.5, 0, 3.2), 26), ("hall", (5.2, 0.0, D0 + 1.62), (-3, 0.0, D0 + 1.05), 19), ("hall2", (-5.1, 0.6, D0 + 1.62), (3, -0.4, D0 + 1.0), 19),
         ("dealer", (2.55, 0.42, D0 + 1.62), (2.55, 2.4, D0 + 1.05), 20), ("cash", (-5.8, 0.2, D0 + 1.62), (-9.4, -0.1, D0 + 1.15), 18), ("upper", (1.5, 0.9, D1 + 1.62), (-8, -0.6, D1 + 0.9), 20), ("pilot", (2.35, 0.2, D1 + 1.62), (5, 0, D1 + 1.1), 17), ("piano", (-7.6, 0.9, D1 + 1.5), (-9.3, 0.0, D1 + 0.75), 24),
         ("blackjack", (-0.9, 1.5, D0 + 1.9), (-2.4, -2.0, D0 + 0.8), 19), ("blackjack_top", (-2.3, -1.6, D0 + 2.4), (-2.3, -1.95, D0), 13),
         ("stern", (-16, 7, 4.4), (-10, 0, 2.6), 30), ("side", (0, 24, 4.2), (0, 0, 3.6), 36)]
MAN = [(8.9, 0.6, D0), (2.55, 2.62, D0), (-2.3, -2.62, D0), (-1.2, 0.0, D1)] + [(-2.30 - side, -2.62 + fwd, D0) for fwd, side in (bj_place(a, 0.20, 1.52, 2.14) for a in BJ_ANGLES[::2])]


if __name__ == "__main__":
    ship = casino()
    plank = ship.boxes.pop("_plank")
    ship.boxes["_plank"] = plank
    fin = ship.finish

    def finish(*a, **k):                                                # the map's own gangplank is only for the check
        ship.boxes.pop("_plank", None)
        return fin(*a, **k)
    ship.finish = finish
    out(ship, "casino", VIEWS, MAN, 1.17, night=("out", "hall", "upper"))
    if not args()[0]:                                                   # G-333: the two keys of the piano, each a mesh of its own
        small_parts({"SM_Casino_PianoKeyWhite": lambda k: piano_key(k, False), "SM_Casino_PianoKeyBlack": lambda k: piano_key(k, True)})
