"""
G-09: what turns, rolls and lies about in the games of the casino ship. The machines and tables themselves are part of SM_Boat_Casino_Games
(build_ship_casino_g50.py); these meshes are put into them by the game.

  blender -b --factory-startup -P build_casino_games_g09.py          SourceArt/Art/Ships/G50/SM_Casino_*.fbx and CasinoGames.json

Same kit and material slots as the ships, real size (scale 1), pivots exact. Built in metres, x forward, y left: Unreal's y = -y.
  SM_Casino_SlotReel        origin in its middle, turns round Unreal Y; symbol k looks to (cos 45k, 0, sin 45k), k = 0 looks to +X
  SM_Casino_SlotLever       origin = pivot, stands up +Z, is pulled towards +X, its pin to -Y
  SM_Casino_SlotSiren       origin in the middle of its underside
  SM_Casino_SlotStool       G-365: the stool of the machine in the cash room, as the others in SM_Boat_Casino_Games; origin on the floor
  SM_Casino_WheelRotor      origin in the hub, looks to +X, turns round X; segment i in the direction (0, sin 22.5i, cos 22.5i)
  SM_Casino_WheelFlap       origin = hinge, hangs down, swings round X
  SM_Casino_RouletteRotor   origin at the height of the felt, turns round Z; pocket k at yaw k * 360 / 37
  SM_Casino_Ball, _Chip_5.._100 (origin in the middle of the underside), _Dolly
  SM_Casino_Die, _DieHouse  5 cm, origin in the middle; in Unreal +Z 1, +X 2, +Y 3, -Y 4, -X 5, -Z 6 (DiceDealer.cpp: FaceNormals)
CasinoGames.json: where they belong in the machine's own Unreal space (cm; origin on the floor at its back or the croupier's feet, +X = the way it looks).
"""
import os
import sys

import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import BOWL, CHIPS, REDS, ROULETTE_HUB, SIREN_DOME, SLOT_LEVER, SLOT_REELS, SLOT_SIREN, WHEEL_HINGE, WHEEL_HUB, flat_text, shade, tidy  # noqa: E402

SYMBOLS = ("SEVEN", "LEMON", "CHERRY", "BAR", "LEMON", "BELL", "CHERRY", "CLOVER")
WHEEL = (10, 5, 50, 2, 20, 5, 100, 0) * 2
ORDER = (0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26)
CM = 0.01
# rotor of the roulette, cm: floor of the pockets (inner and outer radius, height), ring with the numbers
POCKET = dict(r0=17.0, r1=21.0, z=1.2)


class Part(ShipKit):
    """A small thing: the occlusion is measured on it alone and ten times as big (the kit's distances are those of a ship)."""
    true_sides, wood, cloth, bare = True, 0.08, 6.0, False           # wood, cloth: size of the picture; bare: without occlusion

    def grain(self):
        """The pictures are made for walls: cloth gets so fine that it looks like enamel or paper, wood so wide that it looks like lacquer."""
        g = {}
        for f, sl in zip(self.f, self.slot):
            for i in f:
                g[i] = {FABRIC: self.cloth, VARNISH: self.wood}.get(SLOTS[sl], 1.0)
        self.uv = [(u * g.get(i, 1.0), v * g.get(i, 1.0)) for i, (u, v) in enumerate(self.uv)]

    def occlude(self, others=(), rays=20, reach=1.4):
        if self.bare:
            return
        self.v = [p * 10 for p in self.v]
        super().occlude((), rays, reach)
        self.v = [p / 10 for p in self.v]


# ---------------------------------------------------------------- drawing: closed outlines in cm, x to the right, y up
def oval(cx, cy, rx, ry=None, n=14, turn=0.0):
    c, s, ry = math.cos(turn), math.sin(turn), rx if ry is None else ry
    P = [(rx * math.cos(2 * PI * i / n), ry * math.sin(2 * PI * i / n)) for i in range(n)]
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in P]


def bar(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def mirror(half):
    """Right half of a figure from the bottom to the top -> the whole outline."""
    return list(half) + [(-x, y) for x, y in reversed(half) if abs(x) > 1e-6]


def stroke(P, w0, w1):
    """A stalk along P, w0 thick at the start and w1 at the end."""
    L, R = [], []
    for i, (x, y) in enumerate(P):
        (a, b), (c, d) = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        q, w = math.hypot(c - a, d - b), lerp(w0, w1, i / (len(P) - 1)) / 2
        L.append((x - (d - b) / q * w, y + (c - a) / q * w))
        R.append((x + (d - b) / q * w, y - (c - a) / q * w))
    return R + L[::-1]


def grow(P, d):
    """The outline moved d outwards."""
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) < 0:
        P = P[::-1]
    out = []
    for i, p in enumerate(P):
        e = [V((q[0] - o[0], q[1] - o[1], 0)).normalized() for o, q in ((P[i - 1], p), (p, P[(i + 1) % len(P)]))]
        n = [V((q.y, -q.x, 0)) for q in e]
        m = n[0] + n[1]
        m = m * (d / max(0.35, m.length_squared / 2)) if m.length > 1e-4 else n[0] * d
        out.append((p[0] + m.x, p[1] + m.y))
    return out


def seven():
    P = [(-3.9, 4.0), (-3.9, 0.9), (-2.9, 0.9), (-2.4, 1.9), (0.8, 1.9), (-0.9, -0.9), (-1.7, -4.0), (1.7, -4.0), (2.0, -1.4), (4.0, 2.3), (4.0, 4.0)]
    return [(grow(P, 0.42), "#2A0B10"), (grow(P, 0.20), "#F2B63A"), (P, "#D81F26"), ([(-3.5, 3.65), (-3.5, 2.75), (3.6, 2.75), (3.6, 3.65)], "#FF6A55"),
            ([(-0.35, -1.1), (-1.0, -3.6), (-0.3, -3.6), (0.3, -1.0), (1.9, 1.9), (1.4, 1.9)], "#FF6A55")]


def lemon():
    P = []
    for i in range(22):
        a = 2 * PI * i / 22
        P.append((3.75 * math.cos(a) + 0.95 * math.cos(a) ** 9, 2.95 * math.sin(a)))
    t = 0.42
    turn = lambda Q: [(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t) - 0.35) for x, y in Q]
    shadow = [(x, y) for x, y in P if y < -0.4] + [(2.6, -0.9), (0.6, -1.75), (-1.6, -1.6)]
    leaf = [(1.1, 2.6), (2.4, 1.9), (4.0, 2.4), (4.7, 3.7), (3.2, 4.2), (1.7, 3.8)]
    return [(grow(leaf, 0.22), "#16361B"), (leaf, "#3FA045"), (stroke([(1.4, 2.8), (2.9, 3.2), (4.3, 3.6)], 0.28, 0.10), "#8FD86A"), (grow(turn(P), 0.26), "#5A3A08"), (turn(P), "#FFD21F"),
            (turn(shadow), "#F0A312"), (turn(oval(-1.3, 1.25, 1.25, 0.55, 10, 0.25)), "#FFF6B8")]


def cherry():
    out = [(grow(stroke([(-1.8, -0.6), (-1.2, 1.4), (0.2, 3.0), (1.5, 3.9)], 0.5, 0.6), 0.16), "#16361B"), (grow(stroke([(2.1, -0.9), (2.3, 1.4), (1.5, 3.9)], 0.5, 0.6), 0.16), "#16361B"),
           (stroke([(-1.8, -0.6), (-1.2, 1.4), (0.2, 3.0), (1.5, 3.9)], 0.5, 0.6), "#4FA23F"), (stroke([(2.1, -0.9), (2.3, 1.4), (1.5, 3.9)], 0.5, 0.6), "#4FA23F")]
    leaf = [(1.2, 3.7), (-0.4, 4.3), (-2.4, 4.1), (-3.9, 2.9), (-2.2, 2.3), (-0.3, 2.6)]
    out += [(grow(leaf, 0.20), "#16361B"), (leaf, "#3FA045"), (stroke([(0.8, 3.55), (-1.2, 3.4), (-3.3, 3.0)], 0.28, 0.10), "#8FD86A")]
    for x, y in ((-2.1, -2.0), (2.2, -2.15)):
        out += [(oval(x, y, 2.18, n=18), "#3A0710"), (oval(x, y, 1.95, n=18), "#D3182B"),
                ([(x + 1.95 * math.cos(a), y + 1.95 * math.sin(a)) for a in [PI * (1.02 + 0.12 * i) for i in range(8)]] + [(x + 0.9, y - 1.0), (x - 0.5, y - 1.2)], "#93101F"), (oval(x - 0.75, y + 0.8, 0.62, 0.40, 8, 0.6), "#FFC9BE")]
    return out


def plate():
    """BAR on an enamel plate between two golden lines."""
    B = [(0, 0), (1.75, 0), (2.5, 0.4), (2.7, 1.05), (2.5, 1.65), (2.05, 1.9), (2.4, 2.2), (2.5, 2.75), (2.3, 3.25), (1.65, 3.6), (0, 3.6)]
    A = [(0, 0), (0.95, 0), (1.12, 0.75), (1.98, 0.75), (2.15, 0), (3.1, 0), (2.05, 3.6), (1.05, 3.6)]
    R = [(0, 0), (0.92, 0), (0.92, 1.2), (1.2, 1.2), (1.80, 0), (2.85, 0), (2.05, 1.45), (2.5, 1.9), (2.6, 2.55), (2.4, 3.2), (1.7, 3.6), (0, 3.6)]
    P = [(-5.5, -2.0), (-5.1, -2.6), (5.1, -2.6), (5.5, -2.0), (5.5, 2.0), (5.1, 2.6), (-5.1, 2.6), (-5.5, 2.0)]
    to = lambda Q, x: [(a + x, b - 1.8) for a, b in Q]
    out = [(grow(P, 0.35), "#E8A92E"), (P, "#1B1C2B"), (bar(-5.2, 1.95, 5.2, 2.3), "#3B3F66")]
    for x, L, holes in ((-4.65, B, (bar(0.9, 0.75, 1.75, 1.4), bar(0.9, 2.2, 1.6, 2.85))), (-1.55, A, ([(1.27, 1.45), (1.83, 1.45), (1.55, 2.75)],)), (1.85, R, (bar(0.92, 1.9, 1.7, 2.85),))):
        out += [(to(L, x), "#FFD257")] + [(to(q, x), "#1B1C2B") for q in holes]
    for s in (-1, 1):
        out += [(bar(-4.4, s * 3.65 - 0.20, 4.4, s * 3.65 + 0.20), "#C4242A"), ([(-0.9, s * 3.65), (0, s * 3.65 - 0.65), (0.9, s * 3.65), (0, s * 3.65 + 0.65)], "#E8A92E")]
    return out


def bell():
    P = mirror([(0, -2.75), (3.7, -2.75), (3.7, -2.15), (2.85, -1.2), (2.35, 0.1), (2.1, 1.5), (1.65, 2.55), (0.85, 3.25), (0, 3.45)])
    top = oval(0, 3.65, 0.75, n=10)
    return [(oval(0, 3.65, 1.0, n=10), "#4A2607"), (top, "#E8A92E"), (oval(0, -3.05, 1.35, 1.2, 12), "#4A2607"), (oval(0, -3.1, 1.1, 0.95, 12), "#C4761A"), (grow(P, 0.27), "#4A2607"), (P, "#FFC42E"),
            ([(1.0, -2.75), (3.7, -2.75), (3.7, -2.15), (2.85, -1.2), (2.35, 0.1), (2.1, 1.5), (1.65, 2.55), (0.9, 3.2), (1.25, 1.4), (1.35, -0.5)], "#E08E16"), (bar(-3.2, -1.95, 3.2, -1.5), "#B4660F"),
            ([(-1.5, 2.1), (-1.75, 0.9), (-2.0, -0.7), (-1.35, -0.7), (-1.15, 0.9), (-0.8, 2.3)], "#FFF0A8")]


def clover():
    heart = [(0, 0.25), (0.85, 1.1), (1.75, 2.0), (2.05, 2.9), (1.65, 3.65), (0.85, 3.8), (0, 3.2)]
    H, out = mirror(heart), []
    turn = lambda Q, a, g=1.0: [((x * math.cos(a) - y * math.sin(a)) * g, (x * math.sin(a) + y * math.cos(a)) * g + 0.25) for x, y in Q]
    stalk = [(0.1, 0.1), (0.5, -2.0), (1.5, -4.0)]
    out += [(grow(stroke(stalk, 0.5, 0.75), 0.18), "#0E2E18"), (stroke(stalk, 0.5, 0.75), "#2F8F3F")]
    A = [PI / 4 + q * PI / 2 for q in range(4)]
    out += [(grow(turn(H, a), 0.24), "#0E2E18") for a in A] + [(turn(H, a), "#2FA548") for a in A]
    small = mirror([(0, 1.3), (0.8, 2.0), (1.2, 2.8), (0.85, 3.2), (0, 2.8)])
    return out + [(turn(small, a), "#7BDD63") for a in A] + [(oval(0, 0.25, 0.42, n=8), "#0E2E18")]


DRAW = dict(SEVEN=seven, LEMON=lemon, CHERRY=cherry, BAR=plate, BELL=bell, CLOVER=clover)


def skin(k, loop, place, tint, cuts=(), slot=FABRIC):
    """A closed outline laid on a curved face: cut along the lines y = cuts, where the face bends, and carried over by place(x, y)."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, y, 0)) for x, y in loop])
    for c in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, c, 0), plane_no=(0, 1, 0), dist=1e-5)
    bm.normal_update()
    bm.verts.index_update()
    b, off = len(k.v), k.some()
    for v in bm.verts:
        k.v.append(place(v.co.x, v.co.y))
        k.uv.append((v.co.x * CM + off[0], v.co.y * CM + off[1]))
        k.uv1.append((0.0, 0.0))
        k.col.append((*tint, 1.0))
    for f in bm.faces:
        q = [v for v in (f.verts if f.normal.z > 0 else reversed(f.verts))]
        e = [(q[(i + 1) % len(q)].co - v.co).cross(q[(i + 2) % len(q)].co - q[(i + 1) % len(q)].co).z for i, v in enumerate(q)]
        i = e.index(max(e))                                         # starts at an outer corner, there one can tell its front
        k.f.append(tuple(b + v.index for v in q[i:] + q[:i]))
        k.slot.append(SLOTS.index(slot))
        k.smooth.append(True)
    bm.free()


# ---------------------------------------------------------------- slot machine
def slot_reel(k, R=0.12, half=0.066, n=64):
    lay, step, rot = 0.0004, 2 * PI * R / n / CM, (-PI / 2, 0, 0)
    r0 = R - 0.0032
    k.bare = True
    k.lathe([(r0, -half + 0.006), (r0, half - 0.006)], (0, 0, 0), FABRIC, lin("#F6EBCF", 1.25), n, rot=rot)
    for s in (-1, 1):
        k.lathe([(R - 0.003, half * 0.985), (0.02, half * 0.985)], (0, 0, 0), VARNISH, WALNUT, n // 2, rot=(-s * PI / 2, 0, 0))
        k.lathe([(R - 0.003, s * half), (R, s * (half - 0.002)), (R, s * (half - 0.005)), (r0, s * (half - 0.006))], (0, 0, 0), BRASS, GOLD, n, rot=rot)
    k.pipe([(0, -half * 0.99, 0), (0, half * 0.99, 0)], 0.021, BRASS, BRASSY, 8, caps=True)
    for i, name in enumerate(SYMBOLS):
        place = lambda x, y, r, a0=i * PI / 4: V((r * math.cos(a0 + y * CM / R), x * CM, r * math.sin(a0 + y * CM / R)))
        cuts = [step * q for q in range(-4, 5)]
        for x0, x1, y0, y1, t in ((-5.9, 5.9, 4.63, 4.71, "#B5862E"), (-5.9, 5.9, -4.71, -4.63, "#B5862E")):
            skin(k, bar(x0, y0, x1, y1), lambda x, y: place(x, y, r0 + lay), lin(t, 1.2), cuts)
        done = []                                                   # every piece lies on what is under it
        for loop, t in DRAW[name]():
            b = [fn(p[a] for p in loop) for fn in (min, max) for a in (0, 1)]
            up = 1 + max([u for q, u in done if q[0] < b[2] and b[0] < q[2] and q[1] < b[3] and b[1] < q[3]], default=0)
            done.append((b, up))
            skin(k, loop, lambda x, y: place(x, y, r0 + lay * up), lin(t, 1.25), cuts)
        assert max(u for _, u in done) * lay <= R - r0, name


def slot_lever(k):
    P = [(0, 0.0, 0.0), (0, 0.001, 0.05), (0, 0.008, 0.13), (0, 0.018, 0.22), (0, 0.026, 0.33)]
    k.lathe([(0.021, -0.017), (0.027, -0.014), (0.027, 0.012), (0.018, 0.017), (0, 0.019)], (0, 0, 0), BRASS, CHROME, 14, rot=(-PI / 2, 0, 0))
    k.pipe(P, 0.012, BRASS, CHROME, 10, r2=0.0085)
    k.lathe([(0.0085, 0), (0.016, 0.004), (0.016, 0.010), (0.010, 0.016)], (0, 0.0255, 0.318), BRASS, CHROME, 12, rot=(-0.08, 0, 0))
    k.ball((0, 0.0285, 0.3555), 0.033, VARNISH, lin("#D0181C", 1.5), 16)


def slot_siren(k):
    """Lies all round on the dark dome of the machine."""
    P = [(SIREN_DOME[0][0] + 0.003, -0.0005)] + [(r + 0.0028, z + 0.0010) for r, z in SIREN_DOME[1:-1]] + [(0, SIREN_DOME[-1][1] + 0.0035)]
    warm = [shade(lin(c), 0.32) for c in ("#D81808", "#FF1C0C", "#FF3010", "#FF7A1C", "#FFC040")]
    k.lathe(P, (0, 0, 0), GLOW, W1, 16, tints=lambda j: warm[j])
    for q in range(8):                                              # ribs of the glass
        a = q * PI / 4
        k.pipe([(r * 1.01 * math.cos(a), r * 1.01 * math.sin(a), z + 0.0005) for r, z in P[:-1]], 0.0022, GLOW, shade(lin("#FFB030"), 0.7), 4)


# ---------------------------------------------------------------- wheel of fortune
def wheel_rotor(k):
    n, x0, inner, outer = 16, 0.060, 0.135, 0.655
    tint = {10: "#D4262B", 5: "#1F9A55", 50: "#F07F1E", 2: "#2A6FC9", 20: "#8A3AA8", 100: "#F6C02C", 0: "#15141A"}
    turn = (0, PI / 2, 0)                                           # what is turned on a lathe looks to +x
    k.lathe([(0.690, 0.006), (0.698, 0.012), (0.698, 0.054), (0.690, 0.066), (0.664, 0.069), (outer, x0)], (0, 0, 0), BRASS, GOLD, 64, rot=turn)
    k.lathe([(0.168, x0 + 0.001), (0.160, 0.072), (inner, 0.078), (0.110, 0.074), (0.100, 0.083), (0.060, 0.094), (0.048, 0.120), (0.022, 0.134), (0, 0.137)], (0, 0, 0), BRASS, GOLD, 24, rot=turn)
    for i, value in enumerate(WHEEL):
        t = math.radians(22.5 * i)
        d, e = V((0, -math.sin(t), math.cos(t))), V((0, math.cos(t), math.sin(t)))         # outwards; to the right of who stands before it
        p = lambda r, a, x=x0: (d * math.cos(a) + e * math.sin(a)) * r + V((x, 0, 0))
        A = [-PI / n + 2 * PI / n * q / 4 for q in range(5)]
        c = lin(tint[value], 1.35)
        k.poly([p(inner, A[0])] + [p(outer, a) for a in A] + [p(inner, A[-1])], FABRIC, c, (1, 0, 0))
        # inlaid dart, pearl at the rim
        k.poly([p(0.185, 0, x0 + 0.0006), p(0.285, A[-1] * 0.62, x0 + 0.0006), p(0.335, 0, x0 + 0.0006), p(0.285, A[0] * 0.62, x0 + 0.0006)], FABRIC, lin("#FFE7A8" if value != 100 else "#B5231F", 1.1), (1, 0, 0))
        k.poly([p(0.618, 0, x0 + 0.0006) + d * 0.016 * math.cos(a) + e * 0.016 * math.sin(a) for a in [q * PI / 4 for q in range(8)]], FABRIC, IVORY if value != 100 else lin("#B5231F", 1.3), (1, 0, 0))
        front, back = (lin("#8E1418", 1.3), lin("#FFF0B8", 1.2)) if value == 100 else (IVORY, shade(c, 0.22) if value else lin("#C9A24A", 1.2))
        for thick, x, col in ((0.0085, 0.0012, back), (0.0025, 0.0018, front)):
            flat_text(k, str(value), 0.185, p(0.490, 0, x0 + x), e, d, (1, 0, 0), FABRIC, col, thick, 4, 0.150 + 2 * thick)
        a = PI / n                                                  # border: golden ridge and peg
        g = e * math.cos(a) - d * math.sin(a)
        for s in (-1, 1):
            k.poly([p(inner, a) + g * s * 0.005, p(outer, a) + g * s * 0.005, p(outer, a, x0 + 0.005), p(inner, a, x0 + 0.005)], BRASS, GOLD, V((1, 0, 0)) + g * s)
        k.lathe([(0.0095, 0.060), (0.0080, 0.118), (0.0130, 0.124), (0.0130, 0.131), (0.006, 0.137), (0, 0.138)], p(0.670, a, 0), BRASS, CHROME, 8, rot=turn)


def wheel_flap(k):
    """Swings sideways (round X) when a peg pushes it: the tip reaches 4 cm past the pegs, 28 degrees set it free."""
    k.pipe([(-0.0145, 0, 0), (0.0165, 0, 0)], 0.0085, BRASS, CHROME, 8, caps=True)
    P = [(0.027, 0.012), (0.027, -0.125), (0.008, -0.243), (0, -0.250), (-0.008, -0.243), (-0.027, -0.125), (-0.027, 0.012)]
    for s in (-1, 1):
        k.poly([(s * 0.006 if z > -0.13 else s * 0.004, y, z) for y, z in P], VARNISH, lin("#C41C20", 1.5), (s, 0, 0))
    for (y0, z0), (y1, z1) in zip(P, P[1:] + P[:1]):
        a, b = (0.006 if z0 > -0.13 else 0.004), (0.006 if z1 > -0.13 else 0.004)
        k.poly([(a, y0, z0), (-a, y0, z0), (-b, y1, z1), (b, y1, z1)], BRASS, GOLD, (0, y0 + y1, 0.001 if z0 + z1 > 0 else -0.004))
    k.poly([(0.0068, y, z) for y, z in ((0.013, -0.025), (0.013, -0.115), (0, -0.165), (-0.013, -0.115), (-0.013, -0.025))], BRASS, GOLD, (1, 0, 0))
    k.lathe([(0, -0.010), (0.026, -0.010), (0.029, -0.006), (0.029, 0.006), (0.026, 0.010), (0, 0.010)], (0, 0, 0), BRASS, GOLD, 14, rot=(0, PI / 2, 0))


# ---------------------------------------------------------------- roulette
def roulette_rotor(k):
    n, m = 37, 74
    k.wood = 0.5
    c = lambda P, slot, tint, seg=m: k.lathe([(r * CM, z * CM) for r, z in P], (0, 0, 0), slot, tint, seg, rot=(0, 0, PI / n))
    c([(26.5, 0.7), (26.5, 3.0), (26.2, 3.25), (25.8, 3.18)], BRASS, GOLD)
    zn = lambda r: 2.30 + (r - 21.2) * (3.15 - 2.30) / (25.8 - 21.2)
    f0, f1, fz = POCKET["r0"], POCKET["r1"], POCKET["z"]
    col = lambda q: lin("#1F8A48", 1.4) if q == 0 else lin("#B81D1E", 1.45) if q in REDS else shade(DARK, 0.7)
    for i, q in enumerate(ORDER):
        a = -2 * PI * i / n                                         # Unreal's yaw runs the other way round
        p = lambda r, b, z: V((r * math.cos(a + b), r * math.sin(a + b), z)) * CM
        h = PI / n
        for b0, b1 in ((-h, 0), (0, h)):
            k.poly([p(21.2, b0, zn(21.2)), p(25.8, b0, zn(25.8)), p(25.8, b1, zn(25.8)), p(21.2, b1, zn(21.2))], FABRIC, col(q), (0, 0, 1))
            k.poly([p(f0, b0, fz), p(f1, b0, fz), p(f1, b1, fz), p(f0, b1, fz)], FABRIC, shade(col(q), 0.75), (0, 0, 1))
            k.poly([p(f1, b0, fz), p(f1, b1, fz), p(21.2, b1, zn(21.2)), p(21.2, b0, zn(21.2))], BRASS, BRASSY, -p(1, 0, 0))
        d, e = p(100, 0, 0), p(100, PI / 2, 0)
        up, w = -(d * 4.6 + V((0, 0, 0.85))).normalized(), V((0, 0, 1))
        flat_text(k, str(q), 0.034, p(23.75, 0, zn(23.75) + 0.05), e, up, d * -0.18 + w, FABRIC, IVORY, 0.0004, 3, 0.031)
        s, t = p(100, h, 0), p(100, h + PI / 2, 0)                  # wall between two pockets
        A = [s * f0 * CM + w * fz * CM, s * 21.2 * CM + w * fz * CM, s * 21.2 * CM + w * 2.31 * CM, s * f0 * CM + w * 2.31 * CM]
        for g in (-1, 1):
            k.poly([x + t * g * (0.0011 if x.z < 0.02 else 0.0006) for x in A], BRASS, GOLD, t * g)
        k.poly([A[2] + t * 0.0006, A[3] + t * 0.0006, A[3] - t * 0.0006, A[2] - t * 0.0006], BRASS, GOLD, w)
        k.poly([s * 21.3 * CM + t * 0.0009 + w * 0.0236, s * 25.8 * CM + t * 0.0009 + w * 0.0321, s * 25.8 * CM - t * 0.0009 + w * 0.0321, s * 21.3 * CM - t * 0.0009 + w * 0.0236], BRASS, GOLD, w)
    c([(f0, fz), (f0, 2.40), (16.6, 2.62), (15.9, 2.64)], BRASS, GOLD)
    cone = ((16.3, 2.45), (12.5, 3.35), (8.5, 4.6), (5.5, 6.0))
    for q in range(8):                                              # eight fields of two woods, inlaid rays between them
        k.sheet_of([[V((r * math.cos(a), r * math.sin(a), z)) * CM for a in [(q + i / 5) * PI / 4 for i in range(6)]] for r, z in cone], VARNISH, (shade(MAHOG, 1.7), shade(OAK, 1.1))[q % 2], n=(0, 0, 1))
        a = q * PI / 4
        e, t = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        for g in (-1, 1):
            k.poly([e * 0.154 + w * 0.0272, e * 0.105 + t * g * 0.009 + w * 0.0407, e * 0.060 + w * 0.0590, e * 0.105 + w * 0.0415], BRASS, GOLD, w + e * 0.3)
    c([(5.9, 5.5), (5.9, 6.1), (5.3, 6.7), (4.0, 7.2), (2.4, 8.2), (1.7, 9.8), (2.5, 10.8), (2.5, 11.8), (1.5, 12.4), (1.1, 13.2), (1.5, 13.8), (0.9, 14.5), (0, 14.7)], BRASS, GOLD, 16)
    for q in range(4):                                              # the cross to turn it by
        e = V((math.cos(q * PI / 2 + PI / 4), math.sin(q * PI / 2 + PI / 4), 0))
        k.pipe([e * 0.020 + w * 0.113, e * 0.075 + w * 0.113], 0.0042, BRASS, CHROME, 7)
        k.ball(e * 0.080 + w * 0.113, 0.0088, BRASS, GOLD, 8)


def ball(k):
    k.ball((0, 0, 0), 0.011, FABRIC, lin("#FBF4E2", 1.25), 16)


def dolly(k):
    k.lathe([(0.0125, 0), (0.0135, 0.003), (0.0125, 0.006), (0.0085, 0.009)], (0, 0, 0), BRASS, GOLD, 14)
    k.lathe([(0.0085, 0.009), (0.0070, 0.016), (0.0090, 0.027), (0.0070, 0.036)], (0, 0, 0), GLASS, lin("#F0B45A", 1.2), 12)
    k.lathe([(0.0070, 0.036), (0.0095, 0.038), (0.0095, 0.041), (0.0040, 0.043), (0.0055, 0.047), (0.0035, 0.051), (0, 0.052)], (0, 0, 0), BRASS, GOLD, 12)


def chip(k, value):
    """At most 160 triangles: up to 200 lie on a table."""
    main, spot = (lin(c, 1.3) for c in CHIPS[value])
    n, r, r1, h, w = 18, 0.0195, 0.0142, 0.0055, V((0, 0, 1))
    P = [V((math.cos(2 * PI * i / n), math.sin(2 * PI * i / n), 0)) for i in range(n + 1)]
    for a, b, i in zip(P, P[1:], range(n)):
        t = spot if i % 3 == 0 else main
        k.poly([a * r, b * r, b * r + w * h, a * r + w * h], FABRIC, t, a + b)
        k.poly([a * r + w * h, b * r + w * h, b * r1 + w * h, a * r1 + w * h], FABRIC, shade(t, 0.9), w)
    k.poly([p * r1 + w * h for p in P[:-1]], FABRIC, spot, w)
    k.poly([p * r for p in P[:-1]], FABRIC, main, -w)
    flat_text(k, str(value), 0.0205, w * (h + 0.0002), (0, 1, 0), (-1, 0, 0), w, FABRIC, main if value != 100 else shade(main, 0.7), 0.0004, 2, 0.0225)


PIPS = {1: ((0, 0),), 2: ((-1, -1), (1, 1)), 3: ((-1, -1), (0, 0), (1, 1)), 4: ((-1, -1), (1, -1), (-1, 1), (1, 1)), 5: ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)),
        6: ((-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1))}


def die(k, body, pip):
    """A cube with round edges, about 800 triangles; opposite faces add up to 7."""
    k.bare, k.cloth = True, 0.02                                     # no weave on it
    h, r = 0.025, 0.0062
    q = [math.tan(math.radians(a)) * r + h - r for a in (0, 15, 30, 45)]
    line = [-c for c in reversed(q)] + q
    for face, n in ((1, V((0, 0, 1))), (2, V((1, 0, 0))), (3, V((0, -1, 0))), (4, V((0, 1, 0))), (5, V((-1, 0, 0))), (6, V((0, 0, -1)))):
        u = V((1, 0, 0)) if abs(n.z) > 0.5 else V((0, 0, 1))
        v = n.cross(u)

        def skin(x, y):
            p = n * h + u * x + v * y
            c = V([max(r - h, min(h - r, a)) for a in p])
            return c + (p - c).normalized() * r
        k.sheet_of([[skin(x, y) for x in line] for y in line], FABRIC, body, outward=V((0, 0, 0)))
        for x, y in PIPS[face]:
            c = n * (h + 0.00015) + u * x * 0.0125 + v * y * 0.0125
            big = 0.0062 if face == 1 else 0.0046
            k.poly([c + (u * math.cos(2 * PI * i / 14) + v * math.sin(2 * PI * i / 14)) * big for i in range(14)], FABRIC, pip, n)


PARTS = {"SlotReel": slot_reel, "SlotLever": slot_lever, "SlotSiren": slot_siren, "SlotStool": lambda k: stool(k, 0, 0, 0, 0.60, RED, seg=14), "WheelRotor": wheel_rotor, "WheelFlap": wheel_flap, "RouletteRotor": roulette_rotor, "Ball": ball,
         "Dolly": dolly, "Die": lambda k: die(k, lin("#F6EBD0", 0.3), lin("#1A1512", 0.5)), "DieHouse": lambda k: die(k, lin("#B3161C", 0.9), lin("#FBF4E2", 0.3)), **{"Chip_%d" % v: (lambda k, v=v: chip(k, v)) for v in CHIPS}}


def places():
    """Where the parts sit, cm in the machine's own Unreal space (+X = the way it looks, Y to its right)."""
    slot = lambda p: [round(p[1] * 100, 2), round(p[0] * 100, 2), round(p[2] * 100, 2)]                # built looking to +y
    wheel = lambda p: [round(-p[1] * 100, 2), round(0.0 - p[0] * 100, 2), round(p[2] * 100, 2)]             # built looking to -y
    # the ball (radius 1.1) in the track of the bowl touches the outer wall and the floor
    r = (BOWL * 100 - 2.8) * math.cos(PI / 40) - 1.1                 # 40 sides
    z = 5.9 - (BOWL * 100 - 3.6 - r) * 0.25 + 1.1 * math.sqrt(1 + 0.25 ** 2) + 0.1
    return dict(slot=dict(reels=[slot(p) for p in SLOT_REELS], lever=slot(SLOT_LEVER), siren=slot(SLOT_SIREN), symbols=SYMBOLS),
                wheel=dict(rotor=wheel(WHEEL_HUB), flap=wheel(WHEEL_HINGE), values=WHEEL),
                roulette=dict(rotor=[round(q * 100, 2) for q in ROULETTE_HUB], order=ORDER, pocket=dict(radius=19.2, floor_z=POCKET["z"], ball_z=POCKET["z"] + 1.1), track=dict(radius=round(r, 2), ball_z=round(z, 2))))


def parts():
    s = Ship("CasinoGames", 1.0)
    for name, build in PARTS.items():
        k = Part("SM_Casino_" + name, s)
        s.kits.append(k)
        build(k)
        tidy(k)
        k.grain()
    s.extra(places=places())
    return s


if __name__ == "__main__":
    ship = parts()
    ship.finish()
    print("[GAMES]", json.dumps(ship.data["places"]))
