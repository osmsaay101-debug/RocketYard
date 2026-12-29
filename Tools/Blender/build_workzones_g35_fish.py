"""
G-35, fishing cove: SM_Fish_GrandPier, SM_Fish_ShackAndRack, SM_Fish_CratesAndRods.

  blender.exe --background --factory-startup --python build_workzones_g35_fish.py -- [Pier Shack Crates Scrap] [tex=512]

Places are those of the old meshes (build_main_workzones.py). The pier looks along x: the arch at x = -7.2 stands on the beach,
the sand covers the deck up to about x = 1.5, the sea end is at x = +8. G-199: the pier has no ropes any more. Players stand at z = 0.12 (collision box), sea at z = -0.9.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workzones_g35_kit import *

TOP = 0.11  # deck

style("beam", like="wood_dark", a="#5E4C3A", b="#3A2E23", wear=0.3, dust=0.0)
style("deck", like="wood_grey", a="#9C8F7D", b="#6D6152", wear=0.45, dust=0.15, bump=0.8)
style("deck2", like="deck", a="#8B7A64", b="#5C4E3E")
style("pile", dust=0.0)
style("rope", a="#A8946C", b="#85724F", dust=0.0)
style("rope_old", like="rope", a="#8C8470", b="#69614F")
style("net", kind="plain", a="#3E5A52", b="#2B403B", under="#6A857C", wear=0.2, rough=0.95, bump=0.6, dust=0.15, streaks=0.1)
style("net_red", like="net", a="#7A4636", b="#553024", under="#A0705E")
style("float_o", like="plastic_orange", wear=0.5, rough=0.55)
style("float_w", like="plastic_white", wear=0.5, rough=0.55)
style("ice", kind="plain", a="#C9D6D8", b="#A9BCC2", under="#E5EEEE", wear=0.2, rough=0.25, bump=0.3, dust=0.0, streaks=0.0, grime=0.2)
style("cane", kind="plain", a="#B8954F", b="#8D6C34", under="#D3B87A", wear=0.3, rough=0.5, bump=0.2, dust=0.0)
style("floor_c", like="concrete", a="#8B8577", b="#676154", bump=0.7, dust=0.7)
style("cork", kind="plain", a="#A9794A", b="#7A5431", under="#C99B68", wear=0.5, rough=0.97, bump=0.7)
style("staves", like="wood_weathered", a="#7E6142", b="#553E2A", wear=0.4)


def _pile(m):
    band(m, "#3A3A2A", -0.15, -0.75, 0.85, 5.0, rough=0.5, keep=0.6)
    band(m, "#4F5D2C", -0.55, -0.95, 0.8, 7.0, rough=0.6, depth=0.004, keep=0.4)

    def shells(N):
        z = N.xyz(N.pos)[2]
        return N.mul(N.ramp(N.cells(N.pos, 24.0), 0.42, 0.22), N.ramp(z, -0.55, -0.8), N.ramp(N.noise(N.pos, 4.0), 0.42, 0.56))
    layer(m, "#9C9787", shells, rough=0.9, depth=0.012, keep=0.3)


def _knots(m, pitch=13.0):
    """Meshes of a net that lies in folds."""
    def mask(N):
        x = N.xyz(N.pos)  # both nets hang: place along the wall and height make upright diamonds
        u = N.m("ADD", N.m("ADD", x[0], x[1]), N.mul(N.noise(N.pos, 5.0), 0.05))
        q = [N.m("ABSOLUTE", N.m("SINE", N.mul(N.m(op, u, N.mul(x[2], 0.7)), PI * pitch))) for op in ("ADD", "SUBTRACT")]
        return N.ramp(N.m("MINIMUM", q[0], q[1]), 0.20, 0.36, 0.9)
    layer(m, "#0E1211", mask, rough=0.98, depth=-0.005)


def _staves(m):
    """Upright joints of a barrel."""
    layer(m, "#35261A", lambda N: N.ramp(N.noise(N.vec(N.pos, (40.0, 40.0, 2.0)), 1.0, 4.0), 0.52, 0.62, 0.6), depth=-0.003)


COATS.update({"pile": _pile, "net": _knots, "net_red": _knots, "staves": _staves, "beam": lambda m: band(m, "#48532C", 0.0, -0.75, 0.6, 5.0, keep=0.4),
              "floor_c": lambda m: kitchen.cracks(m, 1.3, 0.01)})


def hang_fish(a, L, mat="dry_skin", seed=0.0):
    """A fish hanging by the tail from z = 0: its flat sides look along +-y."""
    H = [(0.0, 0.10, 0.01), (0.10, 0.045, 0.02), (0.18, 0.028, 0.02), (0.38, 0.10, 0.045), (0.6, 0.135, 0.055), (0.8, 0.115, 0.05), (0.93, 0.07, 0.035), (1.0, 0.025, 0.015)]
    bend = lambda v: 0.05 * L * math.sin(3 * v + seed)
    a.loft([[(bend(v) + h * L * math.cos(g), w * L * math.sin(g), -v * L) for g in [2 * PI * k / 6 for k in range(6)]] for v, h, w in H], mat)
    a.shell(lambda u, v: ((-0.12 - 0.07 * v * math.sin(PI * min(1, u + 0.15))) * L + bend(0.55), 0, -(0.42 + 0.3 * u) * L), 2, 1, 0.003, mat)
    for s in (1, -1):
        a.sphere(0.014 * L, (0.02 * L + bend(0.92), s * 0.036 * L, -0.92 * L), "soot", (1, 0.5, 1), u=5, v=3)


def Pier(tex):
    a = Zone("SM_Fish_GrandPier", 3)
    a.glow = {"lamp"}
    XS = [-7.2 + 2.4 * i for i in range(7)]
    # deck: eight planks, laid again and again
    xs, x = [], -1.95
    while x < 7.9:
        w = min(a.u(0.185, 0.225), 7.99 - x)
        xs.append((x, w))
        x += w + a.u(0.008, 0.02)
    order = []
    for i in range(len(xs)):
        order.append(i if i < 8 else a.rng.choice([k for k in range(8) if k not in order[-2:]]))
    R = axes((0, 1, 0), (-1, 0, 0), (0, 0, 1))
    with a.dens(1.1):
        for k in range(8):
            x0, w = xs[k]
            with a.part("p%d" % k, (x0 + w / 2, a.u(-0.03, 0.03), TOP - 0.024), R):
                n0 = len(a.bm.faces)
                a.box((4.40 if k == 5 else 4.56, w, 0.046), (0, 0, 0), ("deck", "deck2", "deck", "deck", "deck2", "deck", "deck", "deck2")[k], bevel=0.007, warp=0.007, cuts=1)
                a.low(n0, (0, 0, -1), 0.3)
                for y in (-1.9, 0.0, 1.9):
                    for s in (-0.25, 0.25):
                        a.dot((y + a.u(-0.02, 0.02), s * w, 0.027), r=0.009)
    for i, (x0, w) in enumerate(xs[8:]):
        k, s = order[i + 8], a.rng.choice((1, -1))
        a.again("p%d" % k, (x0 + w / 2, a.u(-0.05, 0.05), TOP - 0.024 + a.u(-0.004, 0.002)), rot4((0, 0, a.u(-0.006, 0.006))) @ R, (a.rng.choice((1, -1)), s * w / xs[k][1], 1))
    # piles: one tall, one short, turned
    with a.dens(0.8):
        with a.part("tall", (2.4, -2.18, 0)):
            a.limb((0, 0, -4.6), (0, 0, 1.06), 0.185, 0.155, "pile", wob=0.02, n=7, segs=10)
        with a.part("low", (4.8, -2.18, 0)):
            a.limb((0, 0, -4.6), (0, 0, 0.15), 0.18, 0.165, "pile", wob=0.02, n=6, segs=10)
    with a.dens(1.3):
        with a.part("cap", (2.4, -2.18, 1.06)):  # tin hat
            a.lathe([(0.168, -0.07), (0.172, -0.005), (0.10, 0.03), (0, 0.045)], (0, 0, 0), "tin_roof2", segs=11)
    for i, x in enumerate(XS[1:], 1):
        for s in (-1, 1):
            if (i, s) in ((4, -1), (5, -1)) or (x < 1 and i % 2 == 0):
                continue  # built above, or under the sand
            rot = (0, 0, a.u(0, 6.28))
            if i % 2 or i == 6:
                a.again("tall", (x, s * 2.18, 0), rot, cuts=[((0, 0, -0.8), (0, 0, -1))] if x < 1 else [])
                a.again("cap", (x, s * 2.18, 1.06), rot)
            else:
                a.again("low", (x, s * 2.18, 0), rot)
    # frame under the free part
    with a.dens(0.55):
        with a.part("str", (3.0, -1.9, TOP - 0.148)):
            a.box((9.9, 0.13, 0.20), (0, 0, 0), "beam", bevel=0.01, warp=0.006, cuts=3)
        for y in (0.0, 1.9):
            a.again("str", (3.0, y, TOP - 0.148), scale=(-1 if y else 1, 1, 1))
        with a.part("cross", (4.8, 0, TOP - 0.35)):
            a.box((0.16, 4.75, 0.20), (0, 0, 0), "beam", bevel=0.012, warp=0.006, cuts=2)
            for s in (1, -1):
                a.beam((0.1, s * 2.12, -0.95), (0.1, -s * 0.1, 0.06), 0.14, 0.05, "beam", up=(1, 0, 0), bevel=0.006)
                a.bolt((0.13, s * 2.0, -0.86), normal=(1, 0, 0), r=0.016)
        for x in (2.4, 7.2):
            a.again("cross", (x, 0, TOP - 0.35), scale=(-1 if x > 5 else 1, 1, 1))
        for s in (1, -1):  # edge timbers
            a.box((9.9, 0.07, 0.15), (3.0, s * 2.29, TOP - 0.10), "beam", bevel=0.008, warp=0.005, cuts=3)
        a.box((0.06, 4.5, 0.18), (7.96, 0, TOP - 0.13), "beam", bevel=0.008, warp=0.004, cuts=2)
    # the arch on the beach
    for s in (1, -1):
        a.limb((-7.2, s * 2.18, -0.5), (-7.2, s * 2.12, 3.9), 0.17, 0.125, "pile", wob=0.03, n=8, segs=11)
        a.beam((-7.2, s * 2.1, 2.95), (-7.2, s * 1.35, 3.62), 0.10, 0.09, "wood_weathered", up=(1, 0, 0), bevel=0.008)
    a.limb((-7.2, -2.42, 3.66), (-7.2, 2.42, 3.62), 0.10, 0.085, "pile", wob=0.04, n=8, segs=9)
    with a.dens(2.2):
        for k, (z, w) in enumerate(((3.87, 2.46), (4.085, 2.38))):
            a.box((0.045, w, 0.205), (-7.2, 0.02 * k, z), "sign_board", rot=(0.006 * (1 - 2 * k), 0, 0), bevel=0.006, warp=0.003, cuts=2)
        for y in (-0.85, 0.85):
            a.box((0.05, 0.07, 0.56), (-7.155, y, 3.92), "wood_dark", bevel=0.004)
        a.text("BALIKÇI İSKELESİ", 0.235, T(-7.2265, 0.0, 3.975) @ axes((0, -1, 0), (0, 0, 1), (-1, 0, 0)), "ink_white", bold=0.003, wob=0.006)
        for y, z in ((-1.12, 3.9), (1.12, 3.9), (-1.12, 4.08), (1.1, 4.08)):
            a.dot((-7.227, y, z), (-1, 0, 0), 0.013)
    with a.dens(2.0):
        with a.part("lamp", (-7.2, 1.45, 3.48)):
            a.tube([(0, 0, 0.12), (0, 0, 0.0)], 0.006, "steel_rusty", segs=4)
            lantern(a)
        a.again("lamp", (-7.2, -1.45, 3.48), (0, 0, 1.3))
    # ladder down to the water, tyres and cleats at the sea end
    with a.dens(0.9):
        for s in (-0.22, 0.22):
            a.beam((6.1 + s, -2.39, -2.0), (6.1 + s, -2.39, 0.75), 0.07, 0.045, "pile", up=(0, 1, 0), bevel=0.006)
        for k in range(8):
            a.cyl(0.022, 0.42, (6.1, -2.39, -1.75 + 0.31 * k), "steel_rusty", rot=(0, PI / 2, 0), segs=7)
        up = axes((1, 0, 0), (0, 0, 1), (0, -1, 0))
        with a.part("tyre", (6.6, 2.365, -0.25), up):
            ring_tyre(a, 0.21, 0.085)
            a.tube([(0.0, 0.19, 0.04), (0.02, 0.348, 0.02), (0.02, 0.362, 0.097)], 0.014, "steel_rusty", segs=5)  # an iron hook over the edge
        a.again("tyre", (3.6, 2.365, -0.25), up @ rot4((0, 0, 0.1)))
    with a.dens(1.5):
        with a.part("cleat", (3.6, 2.02, TOP)):
            a.box((0.16, 0.07, 0.018), (0, 0, 0.009), "steel_rusty", bevel=0.004)
            a.box((0.05, 0.035, 0.05), (0, 0, 0.04), "steel_rusty", bevel=0.006)
            a.cyl(0.018, 0.27, (0, 0, 0.075), "steel_rusty", rot=(0, PI / 2, 0), segs=7, bevel=0.005)
        a.again("cleat", (6.0, 2.02, TOP), (0, 0, 0.05))
        a.again("cleat", (4.1, -2.02, TOP), (0, 0, -0.04))
    a.finish(tex=tex, cam=(0.9, -1.0, 0.35))
    look("Fish_Pier_walk", (0.8, 0.6, 1.8), (7.5, -0.5, 0.2), 22)
    look("Fish_Pier_side", (10.5, -6.5, 0.8), (5.0, 0, -0.3), 26)
    look("Fish_Pier_arch", (-11.0, 1.2, 1.8), (-7.2, 0, 3.0), 26)


def Shack(tex):
    a = Zone("SM_Fish_ShackAndRack", 7)
    X0, X1, Y, H = -3.2, 0.82, 1.62, 3.05
    S = math.tan(0.14)

    def rz(x, h=0.0):  # underside of the roof: higher at the front
        return 2.93 + S * (x + 1.05) + h
    tilt = rot4((0, -0.14, 0))
    with a.dens(0.5):
        n0 = len(a.bm.faces)
        a.box((4.6, 3.8, 0.52), (-1.2, 0, -0.262), "floor_c", bevel=0.03)
        a.low(n0, (0, 0, -1), 0.02)
    # frame
    with a.dens(0.8):
        for x in (X0 + 0.05, -1.2, X1 - 0.05):
            for s in (1, -1):
                h = rz(x) - 0.02
                a.box((0.10, 0.10, h), (x, s * (Y - 0.075), h / 2), "wood_weathered", bevel=0.008)
        for s in (1, -1):
            a.beam((X0 - 0.25, s * (Y - 0.07), rz(X0 - 0.25, 0.05)), (X1 + 0.62, s * (Y - 0.07), rz(X1 + 0.62, 0.05)), 0.09, 0.12, "wood_weathered", bevel=0.007)
            a.beam((-3.1, s * (Y - 0.05), 0.06), (0.75, s * (Y - 0.05), 0.06), 0.10, 0.12, "wood_dark", bevel=0.008)
        for x, m in ((-1.2, "wood_dark"), (X1 + 0.5, "wood_weathered"), (X0 - 0.2, "wood_weathered")):
            a.beam((x, -1.98, rz(x, 0.05)), (x, 1.98, rz(x, 0.05)), 0.07, 0.10, m, bevel=0.005)
    # walls: seven painted boards, baked in front of the wall and sawn to length under the roof
    wid = [0.19, 0.165, 0.21, 0.18, 0.20, 0.17, 0.215]
    side = {1: axes((0, 0, 1), (1, 0, 0), (0, 1, 0)), -1: axes((0, 0, 1), (-1, 0, 0), (0, -1, 0))}
    fr, bk = axes((0, 0, 1), (0, 1, 0), (-1, 0, 0)) @ rot4((PI, 0, 0)), axes((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    with a.dens(1.15):
        for i, w in enumerate(wid):
            with a.part("w%d" % i, (-3.0 + 0.6 * i, -6.0, H / 2 + 0.03), side[-1], keep=False):
                board(a, H, w, 0.022, "teal_board", nails=(-1.38, 0.2), warp=0.004, back="wood_weathered")
    k = 0
    for s in (-1, 1):
        x = X0 - 0.02
        while x < X1 - 0.02:
            i = k % 7
            k += 1
            xc = x + wid[i] / 2
            cuts = [((xc, 0, rz(xc) + 0.05), (0, 0, 1))]
            if x + wid[i] > X1 + 0.02:
                cuts.append(((X1 + 0.02, 0, 0), (1, 0, 0)))
            a.again("w%d" % i, (xc, s * (Y + 0.012), H / 2 + 0.03), side[s], (1, a.rng.choice((1, -1)), 1), cuts)
            x += wid[i] - 0.001
    y, k = -Y - 0.02, 3
    while y < Y:
        i = k % 7
        k += 1
        w, yc = wid[i], y + wid[i] / 2
        lim = [((0, Y + 0.02, 0), (0, 1, 0))] if y + w > Y + 0.02 else []
        a.again("w%d" % i, (X0 - 0.012, yc, H / 2 + 0.03), bk, (1, a.rng.choice((1, -1)), 1), [((0, 0, rz(X0) + 0.05), (0, 0, 1))] + lim)
        top = [((0, 0, rz(X1) + 0.05), (0, 0, 1))]
        at = ((X1 + 0.012, yc, H / 2 + 0.03), fr, (1, 1, 1))
        if abs(yc) > 1.0 + w / 2:
            a.again("w%d" % i, *at, top + lim)
        else:
            a.again("w%d" % i, *at, [((0, 0, 1.03), (0, 0, 1))])
            a.again("w%d" % i, *at, top + [((0, 0, 2.18), (0, 0, -1))])
        y += w - 0.001
    # window frame, counter with brackets
    with a.dens(1.3):
        for s in (1, -1):
            a.box((0.10, 0.07, 1.22), (X1 + 0.01, s * 1.04, 1.60), "wood_weathered", bevel=0.006)
        a.box((0.11, 2.26, 0.08), (X1 + 0.01, 0, 2.20), "wood_weathered", bevel=0.006)
        for k, x in enumerate((0.80, 0.965, 1.10)):
            a.box((0.15 if k < 2 else 0.11, 2.2 + 0.03 * k, 0.045), (x, 0.01 * k, 1.06), ("wood_grey", "wood_pale", "wood_grey")[k], bevel=0.006, warp=0.002, cuts=1)
        for yy in (-0.85, 0.85):
            a.beam((0.86, yy, 0.72), (1.10, yy, 1.02), 0.05, 0.05, "wood_dark", up=(0, 1, 0), bevel=0.004)
    # roof: three rusty sheets laid eight times
    with a.dens(0.85):
        q = tilt @ rot4((0, 0, PI / 2))
        for i, m in enumerate(("tin_roof", "tin_roof2", "tin_roof")):
            with a.part("t%d" % i, (-2.35, -1.53 + 1.02 * i, rz(-2.35, 0.135 + 0.006 * (i % 2))), q):
                a.tin(1.06, 2.70, (0, 0, 0), m, rows=2, bent=(0.03, 0.0, 0.05)[i], pitch=0.152, amp=0.017)
        a.again("t1", (-2.35, 1.53, rz(-2.35, 0.141)), q, (1, -1, 1))
        for j, (n, sx) in enumerate((("t1", 1), ("t2", -1), ("t0", -1), ("t2", 1))):
            a.again(n, (0.20 + 0.04 * (j % 2), -1.53 + 1.02 * j, rz(0.20, 0.158 + 0.006 * (j % 2))), q, (sx, -1, 1))
        for x in (-3.4, -2.2, -0.9, 0.3, 1.2):
            for y in (-1.75, -0.85, 0.15, 1.05, 1.8):
                a.dot((x, y, rz(x, 0.187)), (-0.14, 0, 1), r=0.016)
        for x, y, r in ((-3.2, -1.2, 0.13), (-3.1, 0.9, 0.12), (1.05, 1.35, 0.11)):
            a.lump(r, (x, y, rz(x, 0.17 + r * 0.5)), "stone", (1.2, 0.9, 0.65), smooth=True)
        with a.at((-0.9, -0.95, rz(-0.9, 0.25)), tilt):
            ring_tyre(a, 0.24, 0.085, "tyre", 16)
    # back door, shut; a patch of tin on the side
    for k in range(5):
        a.box((0.026, 0.165, 1.95), (X0 - 0.035, -0.34 + 0.17 * k, 1.0), "wood_weathered" if k == 2 else "white_board", bevel=0.004, warp=0.002)
    for z in (0.35, 1.65):
        a.box((0.024, 0.84, 0.12), (X0 - 0.058, 0, z), "wood_weathered", bevel=0.004)
        a.box((0.008, 0.36, 0.045), (X0 - 0.073, -0.24, z), "steel_rusty", bevel=0.002)
    a.beam((X0 - 0.058, -0.33, 0.42), (X0 - 0.058, 0.33, 1.58), 0.11, 0.022, "wood_weathered", up=(1, 0, 0), bevel=0.004)
    a.tube([(X0 - 0.05, 0.33, 0.92), (X0 - 0.10, 0.33, 0.95), (X0 - 0.10, 0.33, 1.08), (X0 - 0.05, 0.33, 1.11)], 0.009, "steel_rusty", segs=5)
    a.tin(0.76, 1.05, (-2.25, -Y - 0.04, 0.72), "tin_roof2", TO_Y @ rot4((0, 0, 0.05)), rows=1, bent=0.02, pitch=0.152, amp=0.014)
    # signs
    wall = axes((0, 1, 0), (0, 0, 1), (1, 0, 0))
    with a.dens(1.8):
        with a.at((X1 + 0.055, 0, 2.74), wall @ rot4((0, 0, 0.02))):
            a.box((1.55, 0.36, 0.028), (0, 0, 0), "sign_board", bevel=0.006, warp=0.002, cuts=2)
            a.text("YEM · AĞ · OLTA", 0.19, T(0, -0.005, 0.016), "ink_white", bold=0.003, wob=0.006)
            for s in (1, -1):
                for z in (0.1, -0.1):
                    a.dot((s * 0.72, z, 0.016), r=0.012)
        with a.at((X1 + 0.035, 1.33, 1.55), wall @ rot4((0, 0, -0.06))):
            a.box((0.34, 0.26, 0.018), (0, 0, 0), "wood_pale", bevel=0.004)
            a.text("TAZE\nBALIK", 0.082, T(0, 0.028, 0.0105), "ink_dark", bold=0.002)
    # on the counter and behind it
    a.lod = 0.65
    with a.dens(1.6):
        with a.at((0.97, -0.62, 1.085), (0, 0, 0.5)):
            a.bucket(0.11, 0.19, "tin_rust")
        a.box((0.26, 0.44, 0.02), (0.93, 0.02, 1.093), "wood_pale", bevel=0.004)
        for k, yy in enumerate((-0.12, 0.0, 0.13)):  # fish lying on their side, heads out
            with a.at((0.80, yy + 0.02, 1.118), rot4((0, 0, 0.2 * (k - 1))) @ rot4((0, -PI / 2, 0)) @ rot4((0, 0, PI / 2))):
                hang_fish(a, 0.27, "fish_silver", k)
        with a.at((0.95, 0.72, 1.085), (0, 0, -0.6)):  # scales
            a.box((0.19, 0.15, 0.20), (0, 0, 0.10), "paint_teal", bevel=0.012, segs=2)
            a.cyl(0.062, 0.02, (0.10, 0, 0.11), "ceramic", rot=(0, PI / 2, 0), segs=14)
            a.box((0.004, 0.008, 0.05), (0.112, 0, 0.125), "soot", rot=(0.5, 0, 0), bevel=0)
            a.cyl(0.012, 0.07, (0, 0, 0.23), "steel", segs=6)
            a.lathe([(0, 0.255), (0.07, 0.255), (0.105, 0.275), (0.103, 0.278), (0.068, 0.26), (0, 0.26)], (0, 0, 0), "tin_clean", segs=14)
        for z in (1.35, 1.95):
            a.box((0.28, 2.7, 0.03), (X0 + 0.29, 0, z), "wood_weathered", bevel=0.004, warp=0.003, cuts=1)
            for j, yy in enumerate((-0.75, -0.3, 0.35, 0.6)):
                with a.at((X0 + 0.30, yy, z + 0.015), (0, 0, a.u(0, 6))):
                    (lambda: a.can(0.05, 0.13, "tin_rust"), lambda: a.jar(0.05, 0.15, fill="onion"), lambda: a.bottle(0.04, 0.24, "glass_green"))[(j + int(z * 2)) % 3]()
    a.lod = 1.0
    # net with floats and the lifebuoy on the +y side
    with a.at((-2.45, Y + 0.05, 2.25), axes((-1, 0, 0), (0, 0, 1), (0, 1, 0))):
        def bag(u, v):
            w = 0.62 * (1 - 0.25 * math.sin(PI * v))
            return (u - 0.5) * 2 * w, -1.35 * v - 0.10 * math.sin(PI * u) - 0.05 * math.sin(9 * u), 0.04 + 0.10 * math.sin(PI * min(1, v * 0.9 + 0.1)) * (0.6 + 0.4 * math.sin(u * 21 + 2.5 * v)) * math.sin(PI * u)
        a.shell(bag, 16, 5, 0.006, "net")
        a.tube([(-0.66, 0.02, 0.06), (-0.2, -0.06, 0.09), (0.25, -0.05, 0.08), (0.66, 0.03, 0.06)], 0.012, "rope_old", segs=5, smooth_path=3)
        for j, (x, z) in enumerate(((-0.5, -0.03), (-0.28, -0.12), (0.02, -0.10), (0.3, -0.14), (0.52, -0.02), (-0.1, -0.35))):
            a.sphere(0.062, (x, z - 0.05, 0.15), ("float_o", "float_w")[j % 2], (1, 1.25, 1), u=8, v=5)
    with a.at((-1.2, Y + 0.085, 1.75), axes((1, 0, 0), (0, 0, 1), (0, -1, 0))):
        n, m = 24, 8
        for red in (False, True):
            t = bmesh.new()
            p = lambda k, j: ((0.285 + 0.07 * math.cos(2 * PI * j / m)) * math.cos(2 * PI * k / n), (0.285 + 0.07 * math.cos(2 * PI * j / m)) * math.sin(2 * PI * k / n), 0.05 * math.sin(2 * PI * j / m))
            for k in range(n):
                if ((k + 1) % 6 < 2) == red:
                    for j in range(m):
                        t.faces.new([t.verts.new(p(*c)) for c in ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1))]).smooth = True
            bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-5)
            for f in t.faces:
                f.normal_update()
            with a.raw_normals():
                a.add(t, "plastic_red" if red else "plastic_white")
        for k in range(4):
            g0 = PI / 4 + k * PI / 2
            a.tube([(0.362 * math.cos(g0 + 0.2 * j) * (1 + 0.1 * math.sin(PI * j / 7)), 0.362 * math.sin(g0 + 0.2 * j) * (1 + 0.1 * math.sin(PI * j / 7)), -0.02) for j in range(8)], 0.008, "rope", segs=4)
    # oars and a string of floats on the -y side
    for x, r in ((-0.1, 0.05), (0.18, -0.04)):
        with a.at((x, -Y - 0.06, 0.05), (0, r, 0)):
            a.limb((0, 0, 0.0), (0, 0, 1.75), 0.02, 0.022, "wood_pale", wob=0.003, n=2, segs=7)
            a.loft([[(sx * w, sy * 0.012, z) for sx, sy in ((1, 0.4), (0.5, 1), (-0.5, 1), (-1, 0.4), (-1, -0.4), (-0.5, -1), (0.5, -1), (1, -0.4))] for z, w in ((1.70, 0.022), (1.85, 0.06), (2.1, 0.078), (2.35, 0.07), (2.38, 0.06))], "wood_pale")
    a.tube([(-1.1, -Y - 0.05, 2.45), (-1.1, -Y - 0.07, 1.3)], 0.008, "rope", segs=4)
    for k in range(6):
        a.sphere(0.07, (-1.1 + 0.05 * math.sin(k * 2.2), -Y - 0.10, 2.25 - 0.16 * k), ("float_o", "float_w", "float_o")[k % 3], (1, 0.9, 1.15), u=8, v=5)
    # the drying rack
    with a.dens(0.8):
        for s in (1, -1):
            for f, y0 in ((0.46, 0.0), (-0.46, 0.05)):
                a.limb((2.4 + f, s * (1.35 + y0), -0.03), (2.4 - f * 0.14, s * (1.35 + y0), 2.42), 0.042, 0.03, "branch", wob=0.02, n=5, segs=8)
            a.lash((2.4, s * 1.37, 2.16), (0, 1, 0), 0.075, 4, 0.011)
            a.limb((2.1, s * 1.33, 0.62), (2.7, s * 1.33, 0.60), 0.022, 0.018, "branch", wob=0.01, n=2, segs=6)
        a.limb((2.4, -1.62, 2.23), (2.4, 1.62, 2.21), 0.045, 0.036, "branch", wob=0.03, n=7, segs=8)
        a.tube([(2.46, -1.3 + 2.6 * k / 8, 1.72 - 0.06 * math.sin(PI * k / 8)) for k in range(9)], 0.007, "rope", segs=4)
    with a.dens(1.5):
        for n, y, r, L, m in (("f0", 0.62, 1.45, 0.52, "dry_skin"), ("f1", 0.84, 1.7, 0.44, "fish")):
            with a.part(n, (2.4, y, 2.10), (0, 0, r)):
                a.tube([(0, 0, 0.16), (0, 0, -0.03)], 0.005, "rope", segs=4)
                hang_fish(a, L, m, r * 2)
        for n, y, z, s in (("f1", 0.40, 2.10, 1.1), ("f0", 1.06, 2.10, 0.9), ("f1", 0.18, 2.10, 1.0), ("f0", 1.12, 1.62, 0.8), ("f1", 0.9, 1.60, 0.85), ("f0", 0.66, 1.585, 0.8), ("f1", 0.42, 1.575, 0.9), ("f0", 0.16, 1.57, 0.8)):
            a.again(n, (2.4 if z > 2 else 2.46, y, z), (0, 0, 1.5 + a.u(-0.35, 0.35)), (s, s, s))

    def hung(u, v):  # a net thrown over the other half
        k = abs(2 * v - 1)
        z = 2.275 - 1.75 * k * (0.85 + 0.15 * math.sin(6 * u + 1) * (1 if v > 0.5 else -0.6))
        return 2.4 + (v - 0.5) * 2 * (0.05 + 0.12 * k) + k * 0.045 * math.sin(u * 24 + 3 * v), -1.18 + (1.16 - 0.15 * k) * u + 0.07 * k, z
    a.shell(hung, 20, 8, 0.006, "net_red")
    for v in (0.0, 1.0):                                                           # G-300: a rope along each lower edge, the floats are threaded on it
        a.tube([hung(0.02 + 0.96 * k / 12, v) for k in range(13)], 0.009, "rope", segs=4)
        for u in (0.10, 0.30, 0.52, 0.72, 0.92) if v else (0.06, 0.24, 0.44, 0.64, 0.84):
            x, y, z = hung(u, v)
            a.sphere(0.045, (x, y, z - 0.012), "float_w", (1, 1.3, 1), u=9, v=6)
    a.finish(tex=tex, cam=(1.0, -0.8, 0.35))
    look("Fish_Shack_front", (5.2, 0.9, 1.7), (0, 0, 1.5), 26)
    look("Fish_Shack_back", (-5.5, 4.2, 1.8), (-1.2, 0.5, 1.4), 28)


def Crates(tex):
    a = Zone("SM_Fish_CratesAndRods", 5)
    a.lod = 0.75
    a.glow = {"lamp"}
    flat = rot4((0, -PI / 2, 0)) @ rot4((0, 0, PI / 2))  # a hanging fish laid on its side, head along +x

    def catch(L, W, z, n, seed):
        a.shell(lambda u, v: ((u - 0.5) * L, (v - 0.5) * W, z - 0.02 + 0.035 * noise.noise((u * 5, v * 4, seed))), 7, 5, 0.006, "ice")
        for k in range(n):
            x, y, r = ((k % 4) / 3 - 0.5) * L * 0.62, (k // 4 - 0.5) * W * 0.4 + a.u(-0.04, 0.04), PI / 2 + a.u(-0.5, 0.5) + (PI if k % 3 == 0 else 0)
            z1 = z + 0.02 + 0.012 * (k % 3)
            a.again("fish%d" % (k % 2), (x - 0.17 * math.cos(r), y - 0.17 * math.sin(r), z1), rot4((0, 0, r)) @ flat)
    with a.dens(1.4):
        for k in range(2):
            with a.part("fish%d" % k, (-1.0 + 0.6 * k, -1.5, 0.4), flat, keep=False):
                hang_fish(a, 0.34, "fish_silver", k * 2.0)
    with a.at((-0.45, -0.25, 0), (0, 0, 0.06)):
        a.crate(0.88, 0.62, 0.44, "wood_weathered", 3)
        catch(0.82, 0.56, 0.38, 8, 1.0)
    with a.at((0.45, -0.40, 0), (0, 0, -0.10)):
        a.crate(0.80, 0.56, 0.36, "wood_pale", 2)
        catch(0.74, 0.50, 0.30, 7, 4.0)
    with a.at((0.55, 0.42, 0)):  # barrel with a lantern and a knife
        prof = [(0.255, 0.0), (0.285, 0.14), (0.302, 0.30), (0.308, 0.44), (0.302, 0.58), (0.285, 0.74), (0.258, 0.88)]
        a.lathe([(0, 0.0)] + prof + [(0.236, 0.88), (0.236, 0.85), (0, 0.85)], (0, 0, 0), "staves", segs=18)
        for z, r in ((0.07, 0.272), (0.27, 0.303), (0.61, 0.303), (0.81, 0.274)):
            a.lathe([(r - 0.006, z - 0.024), (r + 0.005, z - 0.022), (r + 0.005, z + 0.022), (r - 0.006, z + 0.024)], (0, 0, 0), "steel_rusty", segs=18)
        with a.dens(1.5), a.at((0.03, 0.02, 1.21)):
            lantern(a)
        a.box((0.15, 0.028, 0.006), (-0.11, -0.09, 0.856), "blade", rot=(0, 0, 0.6), bevel=0.001)
        a.box((0.10, 0.024, 0.018), (-0.205, -0.155, 0.862), "wood_dark", rot=(0, 0, 0.6), bevel=0.004)
    with a.at((-0.55, 0.55, 0)):  # rod rack
        for s in (1, -1):
            a.box((0.05, 0.09, 0.78), (s * 0.44, 0, 0.39), "wood_weathered", bevel=0.005)
            a.box((0.06, 0.30, 0.05), (s * 0.44, 0, 0.025), "wood_dark", bevel=0.005)
        for z, w in ((0.10, 0.14), (0.70, 0.12)):
            a.box((0.94, w, 0.035), (0, 0, z), "wood_weathered", bevel=0.005, warp=0.002, cuts=1)
        a.box((0.84, 0.02, 0.10), (0, 0.055, 0.40), "wood_pale", bevel=0.003)
        with a.dens(1.6):
            with a.part("rod", (-0.28, 0, 0), (0.03, -0.035, 0)):
                a.tube([(0, 0, 0.115), (0, 0, 0.62)], 0.015, "cork", segs=7)
                a.tube([(0, 0, 0.60), (0, 0, 1.2), (0.01, 0, 1.8), (0.035, 0, 2.34)], 0.0085, "cane", segs=6)
                a.lathe([(0.017, 0.60), (0.019, 0.605), (0.019, 0.66), (0.012, 0.67)], (0, 0, 0), "brass", segs=8)
                a.cyl(0.042, 0.035, (0, -0.052, 0.70), "steel_dark", rot=(0, PI / 2, 0), segs=12)
                a.cyl(0.032, 0.05, (0, -0.052, 0.70), "cane", rot=(0, PI / 2, 0), segs=10)
                a.tube([(0.02, -0.052, 0.70), (0.045, -0.052, 0.70), (0.05, -0.02, 0.69)], 0.004, "steel", segs=4)
                for z in (1.05, 1.5, 1.95, 2.3):
                    a.tube([(0.01 * (z - 0.6) ** 2, -0.02 + 0.012 * math.cos(g), z + 0.012 * math.sin(g)) for g in [2 * PI * k / 6 for k in range(6)]], 0.002, "steel", segs=3, closed=True)
                a.tube([(0.0, -0.06, 0.72), (0.01, -0.02, 1.5), (0.035, -0.012, 2.3)], 0.0012, "label", segs=3)
            a.again("rod", (0.0, 0, 0), (0.05, 0.03, 0.4))
            a.again("rod", (0.27, 0, 0), (0.02, 0.05, -0.3))
    with a.at((-0.02, 0.18, 0)):
        a.bucket(0.13, 0.24, "tin_rust")
        a.cyl(0.112, 0.002, (0, 0, 0.17), "soot", segs=14)
    a.finish(tex=tex, cam=(0.6, -1.2, 0.7))


def Scrap(tex):
    """G-251: what lies in the bait shack: a floor of old deck planks, the front half of a wrecked rowing boat, a keel with its last
    ribs, planks, a rudder, oars and an anchor. Same pivot as the shack (the window looks along +x); the way in and the middle stay free."""
    a = Zone("SM_Fish_BoatScrap", 11)
    st = lambda v, e: abs(v) ** e
    # floor
    with a.dens(0.8):
        for k in range(5):
            with a.part("d%d" % k, (-1.19, -6.0 + 0.3 * k, 0.022), keep=False):       # baked out in the open: no shadow of the boat on every board
                n0 = len(a.bm.faces)
                a.box((3.88, 0.163, 0.034), (0, 0, 0), ("deck", "deck2", "deck", "wood_weathered", "deck2")[k], bevel=0.005, warp=0.004, cuts=3)
                a.low(n0, (0, 0, -1), 0.05)
                for x in (-1.85, -0.95, 0.0, 0.95, 1.85):
                    for s in (-0.05, 0.05):
                        a.dot((x + a.u(-0.02, 0.02), s, 0.0175), r=0.007)
        for k in range(18):
            j = (k * 3 + k // 5) % 5
            a.again("d%d" % j, (-1.19 + a.u(-0.004, 0.004), -1.44 + 0.171 * k, 0.022 + a.u(-0.002, 0.002)), (0, 0, 0), (a.rng.choice((1, -1)), a.rng.choice((1, -1)), 1))
    F = 0.04  # top of the floor

    # the front half of a rowing boat: stem at the back wall, broken end towards the window; lists to the room
    L = 1.95
    half = lambda s: 0.55 * (1 - st(s, 2.6)) ** 0.75
    sheer = lambda s: 0.50 + 0.17 * s * s
    keel = lambda s: 0.03 + 0.34 * st(s, 5)

    def hull(s, t, out=0.0):
        q = t * PI / 2
        b, z0, z1 = half(s), keel(s), sheer(s)
        y, z = b * math.sin(q) ** 0.85, z0 + (z1 - z0) * (1 - math.cos(q)) ** 0.8
        n = Vector((0, (z1 - z0) * math.sin(q) + 0.05, -b * math.cos(q) - 0.02)).normalized() * out
        return (1 - s) * L + 0.05, y + n.y, z + n.z
    with a.at((-3.02, 0.86, F + 0.015), (-0.13, 0, -0.03)):
        T_ = [0.0, 0.26, 0.46, 0.64, 0.81, 1.0]
        for side in (1, -1):
            for i in range(5):
                gaps = [(0.02 + a.u(0, 0.10), 1.0)]
                if side == -1 and i == 2:
                    gaps = [(0.06, 0.30), (0.52, 1.0)]                             # a strake is stove in on the side of the room
                if side == 1 and i == 3:
                    gaps = [(0.24, 1.0)]
                for u0, u1 in gaps:
                    ph = a.u(0, 6)

                    def strake(u, v, u0=u0, u1=u1, i=i, side=side, ph=ph):
                        rag = lambda e: 0.030 * math.sin(9 * v + ph) + 0.018 * math.sin(23 * v + ph * 2) if e else 0.0
                        s = u0 + rag(True) * (1 - u) ** 6 + (u1 - u0) * u + (rag(True) * u ** 6 if u1 < 1 else 0)
                        t = T_[i] + (T_[i + 1] - T_[i] + 0.035) * v
                        x, y, z = hull(min(max(s, 0.0), 0.995), min(t, 1.0), 0.011 * (1 - v))
                        return x, side * y, z
                    a.shell(strake, 12, 3, 0.013, "white_board" if i == 4 else "teal_board")
            a.tube([(lambda p: (p[0], side * (p[1] + 0.004), p[2] + 0.008))(hull(s, 1.0)) for s in (0.14 if side > 0 else 0.03, 0.2, 0.35, 0.5, 0.65, 0.78, 0.88, 0.95, 0.99)], 0.021, "wood_weathered", segs=6)
            for k, s in enumerate((0.10, 0.27, 0.44, 0.61, 0.78)):                # ribs
                top = 0.98 if (k, side) not in ((1, -1), (0, 1)) else 0.66
                a.tube([(lambda p: (p[0], side * p[1], p[2]))(hull(s, 0.05 + (top - 0.05) * j / 6, -0.022)) for j in range(7)], 0.015, "wood_pale" if k % 2 else "wood_weathered", segs=5)
        a.tube([(L * (1 - s) + 0.05 - 0.012, 0, keel(s) - 0.012) for s in (0.0, 0.25, 0.5, 0.7, 0.85, 0.94)] + [(0.045, 0, 0.36), (0.028, 0, 0.52), (0.02, 0, 0.74)], 0.027, "wood_dark", segs=6)
        a.beam((L + 0.13, 0.0, 0.035), (0.75, 0, 0.055), 0.10, 0.03, "wood_dark", bevel=0.005)
        for s, w in ((0.36, 0.97), (0.83, 0.92)):                                  # a seat, and the little deck at the bow
            b = half(s) * w
            z = 0.40 if s < 0.5 else 0.56
            a.box((0.19 if s < 0.5 else 0.24, 2 * b * (1.0 if s < 0.5 else 0.9), 0.022), (L * (1 - s) + 0.05, 0, z), "wood_weathered", rot=(0, 0, 0.03), bevel=0.004, warp=0.002, cuts=1)
        a.tube([(0.07 + 0.035 * math.cos(g), 0.035 * math.sin(g), 0.665) for g in [2 * PI * k / 10 for k in range(10)]], 0.007, "steel_rusty", segs=5, closed=True)

        def net(u, v):                                                             # an old net over the side
            w = -0.05 + 1.02 * v
            y = -0.06 - 0.62 * min(w, 0.72) - 0.05 * math.sin(5 * u + 1) * v
            z = 0.455 + 0.10 * math.sin(PI * min(1, w * 1.25)) - (0.62 * max(0.0, w - 0.62)) / 0.4 * 0.42 + 0.02 * math.sin(15 * u + 3 * v)
            return 1.02 + 0.62 * (u - 0.5) * (1 + 0.25 * v) + 0.03 * math.sin(6 * v), y, z
        a.shell(net, 14, 10, 0.007, "net")
        def on_net(u, v, up):                                                      # a point above the net, square to it, on the side one sees
            p, q, r = (Vector(net(*c)) for c in ((u, v), (u + 0.01, v), (u, v + 0.01)))
            n = (q - p).cross(r - p).normalized()
            return p + n * (up if n.z - n.y > 0 else -up)
        a.tube([on_net(0.93, 0.04 + 0.92 * k / 14, 0.016) for k in range(15)], 0.009, "rope_old", segs=5)      # G-300: the floats sit on the net's rope and lie on the net
        for j, v in enumerate((0.10, 0.27, 0.62, 0.78, 0.93)):
            a.sphere(0.052, on_net(0.93, v, 0.046), ("float_o", "float_w")[j % 2], (1, 1, 1), u=10, v=7)
        for k in range(4):                                                         # a coil of rope in the bottom
            r = 0.15 - 0.018 * k
            a.tube([(1.62 + r * math.cos(g), 0.02 + r * math.sin(g), 0.115 + 0.022 * k + 0.004 * math.sin(3 * g)) for g in [2 * PI * j / 14 for j in range(14)]], 0.013, "rope_old", segs=5, closed=True)
    for x, y, r in ((-2.55, 0.42, 0.5), (-1.55, 0.40, -0.3)):                      # chocks under the bilge
        a.box((0.10, 0.20, 0.09), (x, y, F + 0.045), "wood_dark", rot=(0, 0, r), bevel=0.006)

    # a keel with its last ribs, along the other wall
    with a.at((-3.0, -1.12, F), (0.10, 0, 0.02)):
        a.beam((0.0, 0, 0.055), (2.15, 0, 0.055), 0.085, 0.11, "wood_dark", bevel=0.008)
        a.tube([(0.03, 0, 0.09), (-0.02, 0, 0.24), (-0.035, 0, 0.46), (-0.01, 0, 0.70)], 0.045, "wood_dark", segs=6)
        for k in range(7):
            x = 0.22 + 0.27 * k
            wide = 0.34 * (1 - 0.35 * (1 - k / 6) ** 2)
            for s in (1, -1):
                hi = [0.70, 0.62, 0.74, 0.30, 0.66, 0.52, 0.18][k] if s > 0 else [0.62, 0.70, 0.45, 0.66, 0.24, 0.60, 0.40][k]
                pts = [(x, s * wide * math.sin(q) ** 0.8, 0.115 + 0.62 * (1 - math.cos(q)) ** 0.9) for q in [PI / 2 * 1.02 * j / 8 for j in range(9)]]
                pts = [p for p in pts if p[2] <= hi + 0.05]
                if len(pts) > 1:
                    a.tube(pts, 0.021, "wood_weathered" if (k + s) % 3 else "wood_grey", segs=5)
            a.box((0.055, 0.30 if k else 0.18, 0.045), (x, 0, 0.13), "wood_grey", bevel=0.005)
            a.bolt((x, 0, 0.153), r=0.012)

        def rest(u, v):                                                            # one plank still hangs on the ribs
            q = 1.12 + 0.24 * v
            return 0.12 + 1.45 * u + 0.03 * math.sin(11 * v) * (u - 0.5) * 2, -0.365 * (0.80 + 0.2 * min(1, u * 1.6)) * math.sin(q) ** 0.8 - 0.012, 0.115 + 0.62 * (1 - math.cos(q)) ** 0.9 - 0.05 * u
        a.shell(rest, 9, 2, 0.016, "teal_board")

    # planks of the hull against the wall of the counter side, a rudder
    wallm = axes((0, 0, 1), (1, 0, 0), (0, 1, 0))                                  # leaning on the wall at -y: along = up, out = +y
    for k, (x, h, w, m, lean, side) in enumerate(((-0.72, 1.72, 0.15, "teal_board", 0.16, 0.05), (-0.54, 1.38, 0.17, "wood_grey", 0.17, -0.04), (-0.36, 1.95, 0.14, "teal_board", 0.14, 0.03),
                                                  (-0.20, 1.15, 0.16, "white_board", 0.20, 0.09))):
        foot = -1.46 + h * math.sin(lean)
        with a.at((x, foot - 0.5 * h * math.sin(lean), F + 0.5 * h * math.cos(lean)), rot4((lean, side, 0)) @ wallm):
            n0 = len(a.bm.faces)
            board(a, h, w, 0.02, m, nails=(-h * 0.4, h * 0.1), warp=0.006, back="wood_weathered", back_dens=0.4)
            sp = [(h / 2 - 0.004, -w / 2 + 0.004), (h / 2 + 0.07, -w * 0.30), (h / 2 + 0.015, -w * 0.12), (h / 2 + 0.11, w * 0.10), (h / 2 + 0.02, w * 0.28), (h / 2 + 0.05, w * 0.42), (h / 2 - 0.004, w / 2 - 0.004)]
            for p, q in zip(sp[:-1], sp[1:]):                                      # splinters where it broke
                a.beam((h / 2 - 0.02, (p[1] + q[1]) / 2, 0), (max(p[0], q[0]), (p[1] + q[1]) / 2 + 0.004, 0), abs(q[1] - p[1]) * 0.8, 0.013, "wood_pale", up=(0, 0, 1), bevel=0.002)
    with a.at((0.20, -1.30, F), (0.13, 0, 0)):                                     # rudder
        a.loft([[(sx * w + dx, sy * 0.016, z) for sx, sy in ((1, -0.4), (1, 0.4), (0, 1), (-1, 0.4), (-1, -0.4), (0, -1))] for z, w, dx in ((0.0, 0.10, 0.03), (0.06, 0.16, 0.03), (0.30, 0.17, 0.02), (0.52, 0.13, 0.0), (0.66, 0.065, -0.03), (1.05, 0.045, -0.045), (1.10, 0.04, -0.045))], "white_board")
        for z in (0.22, 0.62):
            a.box((0.20, 0.045, 0.03), (-0.06, 0, z), "steel_rusty", bevel=0.003)
            a.cyl(0.013, 0.12, (-0.165, 0, z + 0.03), "steel_rusty", segs=7)
        a.beam((-0.06, 0, 1.06), (0.36, 0.015, 1.13), 0.035, 0.03, "wood_pale", bevel=0.005)

    # oars against the other wall, one of them snapped; an anchor and its rope
    def oar(h, blade=True):
        a.limb((0, 0, 0.0), (0, 0, h), 0.021, 0.024, "wood_pale", wob=0.004, n=3, segs=7)
        if blade:
            a.loft([[(sx * w, sy * 0.011, h + z) for sx, sy in ((1, -0.4), (1, 0.4), (0, 1), (-1, 0.4), (-1, -0.4), (0, -1))] for z, w in ((-0.05, 0.023), (0.10, 0.06), (0.32, 0.078), (0.56, 0.07), (0.60, 0.055))], "teal_board")
            a.lathe([(0.027, 0.62 * h), (0.031, 0.63 * h), (0.031, 0.74 * h), (0.027, 0.75 * h)], (0, 0, 0), "rope_old", segs=7)
    with a.at((-0.62, 1.16, F), (-0.155, 0.03, 0)):
        oar(1.55)
    with a.at((-0.40, 1.20, F), (-0.18, -0.06, 0.4)):
        oar(1.02, False)
        for j in range(4):
            g = j * 1.6
            a.beam((0.009 * math.cos(g), 0.009 * math.sin(g), 0.98), (0.016 * math.cos(g), 0.016 * math.sin(g), 1.05 + 0.04 * (j % 3)), 0.012, 0.009, "wood_pale", bevel=0.001)
    with a.at((0.32, 1.05, F), (-0.30, 0, 0.5)):                                   # anchor
        a.beam((0, 0, 0.10), (0, 0, 0.78), 0.045, 0.030, "steel_rusty", up=(0, 1, 0), bevel=0.006)
        a.tube([(0.30 * math.sin(g), 0, 0.36 - 0.30 * math.cos(g)) for g in [-1.25 + 2.5 * k / 10 for k in range(11)]], 0.026, "steel_rusty", segs=7)
        for s in (1, -1):
            a.loft([[(s * (0.285 - 0.05 * q) + sx * 0.012, sy * 0.055 * (1 - q), 0.27 + 0.13 * q) for sx, sy in ((1, -1), (1, 1), (-1, 1), (-1, -1))] for q in (0.0, 0.5, 0.95)], "steel_rusty")
        a.cyl(0.014, 0.50, (0, 0, 0.70), "steel_rusty", rot=(PI / 2, 0, 0), segs=7)
        a.tube([(0.045 * math.cos(g), 0, 0.825 + 0.045 * math.sin(g)) for g in [2 * PI * k / 10 for k in range(10)]], 0.009, "steel_rusty", segs=5, closed=True)
    for k in range(5):
        r = 0.17 - 0.012 * (k % 3)
        a.tube([(-0.02 + r * math.cos(g), 0.82 + r * math.sin(g), F + 0.014 + 0.023 * k + 0.004 * math.sin(2 * g + k)) for g in [2 * PI * j / 14 for j in range(14)]], 0.0125, "rope_old", segs=5, closed=True)
    a.finish(tex=tex, cam=(1.1, -0.35, 0.9))
    look("Fish_Scrap_window", (1.4, 0.0, 1.75), (-1.6, 0.0, 0.3), 20)
    look("Fish_Scrap_back", (-2.6, -0.1, 1.7), (-0.5, 0.1, 0.4), 18)


if __name__ == "__main__":
    run(dict(Pier=(Pier, 2048), Shack=(Shack, 2048), Crates=(Crates, 1024), Scrap=(Scrap, 2048)))
