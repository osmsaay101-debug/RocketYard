"""
G-35, farm buildings and props: SM_Farm_Shed, SM_Farm_HayAndCart (WorkZones); SM_Farm_WaterTank, SM_Farm_Scarecrow,
SM_Farm_OrganicFence (MapOverhaul/Farm).

  blender.exe --background --factory-startup --python build_workzones_g35_farm.py -- [Shed Hay Tank Scarecrow Fence] [tex=512]

Places are those of the old meshes. The fence lies in world coordinates; its posts and rails stand where the old ones stood
(FENCE file: 8 corners of each old piece, read once from the old mesh).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workzones_g35_kit import *
from build_workzones_g35_log import mound

FENCE = os.path.join(FARM, "farm_fence_layout.json")

style("trim", like="wood_weathered", a="#8F8371", b="#63594A", wear=0.4, bump=0.6)
style("blue_barrel", like="plastic_blue", a="#2C5E8C", b="#24496C", wear=0.6, rough=0.55)
style("iron_rust", like="steel_rusty", a="#5F4030", b="#7A4527", rust=0.85)
style("split_rail", like="wood_grey", a="#9A8D7B", b="#6A5E50", wear=0.4, bump=1.1)
style("split_rail2", like="split_rail", a="#8A7860", b="#594A39")
style("tank_wood", like="wood_weathered", a="#8A7257", b="#5B4935", wear=0.35)
style("water", kind="plain", a="#3A4A3C", b="#2C3A30", wear=0.0, rough=0.08, bump=0.04, grime=0.3, streaks=0.0, dust=0.0)
style("shirt", like="cloth_canvas", a="#96603C", b="#774628", under="#B48C6A", bump=0.5, dust=0.2)
style("trousers", like="cloth_canvas", a="#4F5B66", b="#394550", under="#7F8A93", bump=0.5)
style("feather", kind="plain", a="#1E1F24", b="#121317", under="#383B45", wear=0.2, rough=0.5, bump=0.3, dust=0.0)
style("turnip", kind="plain", a="#B9A0A8", b="#8A4E6B", under="#E2D3CC", wear=0.2, rough=0.6, bump=0.1)
style("plant", kind="plain", a="#5F7A35", b="#435A25", under="#8FA25A", wear=0.2, rough=0.8, bump=0.3, dust=0.0, streaks=0.0)
style("wood_light", like="wood_weathered", a="#AD9A7E", b="#7F6D55", under="#C8B698", wear=0.4)
style("wood_light2", like="wood_light", a="#A19280", b="#776A58", under="#BDB09C")
style("limewash", like="wood_weathered", a="#A2957F", b="#7D715E", under="#B9AC95", wear=0.3, grime=0.45, dust=0.4)
style("tin_pale", like="tin", a="#BDBAAE", b="#A29E90", under="#D2CFC4", rust=0.22, wear=0.3, streaks=0.3, rough=0.85, metal=0.0, grime=0.4)
style("footing", like="stone", a="#8A8375", b="#615B50", dust=0.6, bump=0.9)


def _tank(m):
    def mask(N):
        x = N.xyz(N.pos)
        return N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(N.m("ARCTAN2", x[1], x[0]), 13.0))), 0.14, 0.05, 0.9)
    layer(m, "#1F1711", mask, depth=-0.008)
    band(m, "#39402A", 2.6, 2.1, 0.7, 4.0, rough=0.6, keep=0.5)
    layer(m, "#4A3B2C", lambda N: N.ramp(N.noise(N.vec(N.pos, (9.0, 9.0, 0.5)), 1.0, 6.0), 0.52, 0.66, 0.7), keep=0.4)


def _spiral(m):
    """The wound ends of a round bale, centre (0.75, -0.45, 0.62), axis along y."""
    def mask(N):
        x = N.xyz(N.pos)
        u, v = N.m("SUBTRACT", x[0], 0.75), N.m("SUBTRACT", x[2], 0.62)
        r = N.m("SQRT", N.m("ADD", N.mul(u, u), N.mul(v, v)))
        s = N.m("SINE", N.m("ADD", N.mul(r, 125.0), N.m("ADD", N.m("ARCTAN2", v, u), N.mul(N.noise(N.pos, 8.0), 3.0))))
        return N.mul(N.ramp(s, 0.2, 0.9, 0.8), N.ramp(N.m("ABSOLUTE", N.xyz(N.nrm)[1]), 0.6, 0.9))
    COATS["hay"](m)
    layer(m, "#5F4A22", mask, depth=-0.012)


COATS.update({"trim": lambda m: paint(m, "#CFC8B5", 0.66), "limewash": lambda m: paint(m, "#DAD4C3", 0.95), "tank_wood": _tank, "hay_round": _spiral, "footing": lambda m: kitchen.cracks(m, 2.6, 0.02, "#2E2921", 0.9),
              "split_rail": lambda m: moss(m, "#626C3C", 0.6, 3.0, 0.35), "split_rail2": lambda m: moss(m, "#626C3C", 0.6, 3.0, 0.3)})
style("hay_round", like="hay")


def tufts(a, n, at, r, L=(0.10, 0.22), mat="straw", w=0.006, lie=0.5):
    """Loose straws round `at`. lie: how flat they are."""
    S = []
    for _ in range(n):
        g, q = a.u(0, 6.28), r * math.sqrt(a.u(0, 1))
        p = Vector((at[0] + q * math.cos(g), at[1] + q * math.sin(g), at[2]))
        d = Vector((a.u(-1, 1), a.u(-1, 1), a.u(0, 1.2) * (1 - lie) + 0.04)).normalized() * a.u(*L)
        S.append([p, p + d * 0.5 + Vector((0, 0, 0.01)), p + d])
    a.blades(S, mat, w)


def Shed(tex):
    """Open barn: the long sides have boards up to a sill and are open above it, between posts; only the rear end is closed."""
    a = Zone("SM_Farm_Shed", 12)
    a.glow = {"lamp"}
    X, Y, EAVE, RIDGE = 3.1, 2.2, 3.0, 4.0
    REAR, SILL, DOOR = -1.5, 1.09, 2.46  # the sides are open in front of REAR and above SILL; height of the doorway
    S = (RIDGE - EAVE) / Y - 0.03
    ang = math.atan(S)
    ca, sa = math.cos(ang), math.sin(ang)
    under = lambda y: RIDGE - 0.12 - S * abs(y)  # underside of the rafters' top line, where boards end
    with a.dens(0.35):
        n0 = len(a.bm.faces)
        a.box((6.8, 5.0, 0.46), (0, 0, -0.215), "footing", bevel=0.04)
        a.low(n0, (0, 0, -1), 0.01)
        a.low(n0, (0, 0, 1), 0.12)
    R = axes((0, 1, 0), (-1, 0, 0), (0, 0, 1))
    with a.dens(0.8):
        for k in range(4):  # baked near the doorway: under the bench the whole floor would get its shade
            with a.part("f%d" % k, (-2.97 + 0.247 * (20 + k), 0, 0.022), R):
                board(a, 4.26, 0.24, 0.036, ("wood_light", "wood_light2")[k % 2], nails=(-1.9, 1.9), bevel=0.004, back_dens=0.02)
        for i in [*range(20), 24]:
            a.again("f%d" % ((i * 3 + i // 4) % 4), (-2.97 + 0.247 * i, a.u(-0.01, 0.01), 0.022), R, (a.rng.choice((1, -1)), a.rng.choice((1, -1)), 1))
    # walls: eight boards, baked beside the shed
    wid = [0.235, 0.21, 0.25, 0.22, 0.24, 0.20, 0.245, 0.23]
    side = {1: axes((0, 0, 1), (1, 0, 0), (0, 1, 0)), -1: axes((0, 0, 1), (-1, 0, 0), (0, -1, 0))}
    gab = {1: axes((0, 0, 1), (0, 1, 0), (-1, 0, 0)) @ rot4((PI, 0, 0)), -1: axes((0, 0, 1), (0, 1, 0), (-1, 0, 0))}
    L = 3.95
    with a.dens(1.1):
        for i, w in enumerate(wid):
            with a.part("w%d" % i, (-3.0 + 0.7 * i, -7.0, L / 2 + 0.03), side[-1], keep=False):
                board(a, L, w, 0.024, "barn2" if i in (2, 5) else "barn", nails=(-1.75, -0.35, 0.85), warp=0.004, back="limewash", back_dens=0.4)
    k = 0
    for s in (-1, 1):
        x = -X - 0.01
        while x < X - 0.02:
            i = k % 8
            k += 1
            xc = x + wid[i] / 2
            cut = [((X + 0.012, 0, 0), (1, 0, 0))] if x + wid[i] > X + 0.012 else []
            loc, flip = (xc, s * (Y + 0.012), L / 2 + 0.03 + a.u(-0.01, 0.01)), (1, a.rng.choice((1, -1)), 1)
            top = ((0, 0, under(Y) + 0.02), (0, 0, 1))
            if x + wid[i] < REAR + 0.01:
                a.again("w%d" % i, loc, side[s], flip, cut + [top])
            else:
                a.again("w%d" % i, loc, side[s], flip, cut + [((0, 0, SILL), (0, 0, 1))])
                if x < REAR - 0.02:  # the board at the corner post: its upper part ends behind the trim
                    a.again("w%d" % i, loc, side[s], flip, [top, ((0, 0, SILL), (0, 0, -1)), ((REAR, 0, 0), (1, 0, 0))])
                for q in (-0.28, 0.28):
                    a.dot((min(xc + q * wid[i], X - 0.02), s * (Y + 0.027), 1.035), (0, s, 0), r=0.008)
            x += wid[i] - 0.001
    for s in (-1, 1):
        y = -Y - 0.02
        while y < Y:
            i = k % 8
            k += 1
            w, yc = wid[i], y + wid[i] / 2
            cut = [((0, Y + 0.02, 0), (0, 1, 0))] if y + w > Y + 0.02 else []
            for q in (1, -1):  # both slopes of the gable
                if q * yc > -w / 2:
                    cut.append(((0, 0, RIDGE - 0.10), (0, q * sa, ca)))
            loc, flip = (s * (X + 0.012), yc, L / 2 + 0.03), (1, a.rng.choice((1, -1)), 1)
            if s == 1 and abs(yc) < 1.0 + w / 2:
                a.again("w%d" % i, loc, gab[s], flip, cut + [((0, 0, DOOR), (0, 0, -1))])
                e = math.copysign(1.0, yc)
                if abs(yc) + w / 2 > 1.02:  # what is left of the board beside the doorway
                    a.again("w%d" % i, loc, gab[s], flip, cut + [((0, 0, DOOR), (0, 0, 1)), ((0, e, 0), (0, -e, 0))])
            else:
                a.again("w%d" % i, loc, gab[s], flip, cut)
            y += w + (-0.001 if s > 0 else 0.004)
    # frame
    with a.dens(0.7):
        for x in (-X + 0.07, REAR, 0.95, X - 0.07):  # as deep as the trim outside, it closes the post where no boards are
            for s in (1, -1):
                a.box((0.12, 0.143, 2.9), (x, s * (Y - 0.0585), 1.47), "wood_light", bevel=0.008)
        for s in (1, -1):
            for x, d in ((REAR, 1), (0.95, 1), (0.95, -1), (X - 0.07, -1)):
                a.beam((x + d * 0.04, s * (Y - 0.07), 2.32), (x + d * 0.52, s * (Y - 0.07), 2.83), 0.08, 0.06, "limewash", up=(0, 1, 0), bevel=0)
            for z in (0.12, 1.03, 2.86):
                a.box((6.1, 0.07 if z < 2 else 0.12, 0.11), (0, s * (Y - 0.045 if z < 2 else Y - 0.07), z), "wood_light", bevel=0.006)
            for yy in (1.10, -1.10):
                a.box((0.10, 0.10, 2.95), (s * (X - 0.06), yy, 1.5), "wood_light", bevel=0.006)
        for x in (-1.5, 0.95):
            a.box((0.10, 4.2, 0.13), (x, 0, 2.86), "wood_light", bevel=0.007, warp=0.005, cuts=1)
            a.box((0.09, 0.09, 0.92), (x, 0, 3.38), "wood_light", bevel=0.006)
        a.box((6.9, 0.06, 0.13), (0.05, 0, RIDGE - 0.16), "wood_light", bevel=0)

    def slope(s):  # local y runs down the roof
        return axes((s, 0, 0), (0, s * ca, -sa), (0, s * sa, ca))
    top = Vector((0.05, 0, RIDGE - 0.02))
    with a.dens(0.6):
        for s in (1, -1):
            for x in (-3.45, -2.3, -1.15, 0.0, 1.15, 2.3, 3.45):
                a.box((0.055, 2.92, 0.09), top + slope(s) @ Vector((s * x, 1.45, -0.06)), "limewash", rot=slope(s), bevel=0)
    with a.dens(0.8):
        for i, m in enumerate(("tin_roof2", "tin_roof", "tin_roof2", "tin_roof")):
            with a.part("t%d" % i, top + Vector((1.0 * i, 0, 0)), slope(1)):
                n0 = len(a.bm.faces)
                a.tin(1.09, 2.98, (0, 1.49, 0.01 + 0.007 * (i % 2)), m, rows=2, bent=(0.06, 0.0, 0.03, 0.0)[i], pitch=0.156, amp=0.017)
                a.inner(n0, a.frame.to_3x3() @ Vector((0, 0, -1)), "tin_pale", 0.4)
                for y in (0.14, 1.45, 2.8):
                    for x in (-0.36, 0.05, 0.4):
                        a.dot((x, y, 0.036 + 0.007 * (i % 2)), r=0.015)
        for i in range(4, 7):
            a.again("t%d" % ((i * 3 + 1) % 4), top + Vector((-7.0 + i, 0, 0.002 * (i % 3))), slope(1), (-1, 1, 1))
        for i in range(7):
            a.again("t%d" % ((i * 3 + 2) % 4), top + Vector((-3.0 + i, 0, 0.002 * (i % 3))), slope(-1), (1 if i % 3 else -1, 1, 1))
        for s in (1, -1):
            a.box((7.05, 0.24, 0.004), top + slope(s) @ Vector((0, 0.10, 0.045)), "tin_roof2", rot=slope(s), bevel=0)
    # white trim: corners, gable edge, doorway, the open sides with their sill
    with a.dens(1.1):
        for x in (1, -1):
            for s in (1, -1):
                a.box((0.14, 0.036, 2.95), (x * (X - 0.045), s * (Y + 0.029), 1.5), "trim", bevel=0.003)
                a.box((0.022, 0.14, 2.95), (x * (X + 0.036), s * (Y - 0.045), 1.5), "trim", bevel=0.003)
                a.beam((x * (X + 0.04), s * 0.01, RIDGE - 0.16), (x * (X + 0.04), s * 2.62, RIDGE - 0.16 - S * 2.62), 0.15, 0.024, "trim", up=(1, 0, 0), bevel=0.003)
        for s in (1, -1):
            a.box((0.03, 0.14, 2.45), (X + 0.04, s * 1.06, 1.26), "trim", bevel=0.004)
            a.box((0.13, 0.05, 2.42), (X - 0.02, s * 1.015, 1.25), "wood_weathered", bevel=0.004)
        a.box((0.03, 2.42, 0.15), (X + 0.042, 0, 2.53), "trim", bevel=0.004)
        for s in (1, -1):
            a.box((4.70, 0.23, 0.045), (0.76, s * (Y - 0.025), SILL + 0.022), "trim", bevel=0.007, warp=0.003, cuts=2)
            a.box((4.415, 0.062, 0.17), (0.7775, s * (Y + 0.016), 2.81), "trim", bevel=0.004)
            a.box((0.14, 0.036, 1.845), (REAR, s * (Y + 0.029), SILL + 0.96), "trim", bevel=0.003)
            a.box((0.12, 0.036, 1.60), (0.95, s * (Y + 0.029), SILL + 0.838), "trim", bevel=0.003)
    # the two doors, swung open by 160 degrees: they hang on pins at the jambs and stand along the front wall
    with a.dens(1.15):
        with a.part("door", (X + 0.077, 1.04, 1.24)):  # origin: the pin
            g = math.radians(20)
            F = axes((math.sin(g), math.cos(g), 0), (0, 0, 1), (math.cos(g), -math.sin(g), 0)).to_4x4()  # local x from the pin across, y up, z away from the wall
            out = F.to_3x3() @ Vector((0, 0, 1))
            for j in range(5):
                a.box((0.188, 2.36, 0.026), F @ Vector((0.117 + 0.194 * j, 0, 0.03)), "barn" if j != 3 else "barn2", rot=F, bevel=0.004, warp=0.002)
            for sg in (1, -1):
                for yy in (-0.98, 0.98):
                    a.box((0.97, 0.14, 0.022), F @ Vector((0.505, yy, 0.03 + sg * 0.025)), "trim", rot=F, bevel=0.003)
                p, q = F @ Vector((0.075, -0.88, 0.03 + sg * 0.025)), F @ Vector((0.935, 0.88, 0.03 + sg * 0.025))
                a.beam(p, q, 0.13, 0.020, "trim", up=out, bevel=0.003)
            for yy in (-0.98, 0.98):  # the strap runs round the edge of the door to the pin; the pin sits on a plate on the jamb
                a.box((0.56, 0.05, 0.008), F @ Vector((0.28, yy, -0.010)), "iron_rust", rot=F, bevel=0)
                a.box((0.54, 0.05, 0.008), F @ Vector((0.28, yy, 0.070)), "iron_rust", rot=F, bevel=0.002)
                a.box((0.008, 0.05, 0.088), F @ Vector((0.014, yy, 0.030)), "iron_rust", rot=F, bevel=0)
                a.cyl(0.018, 0.13, (0, 0, yy), "iron_rust", segs=8)
                a.box((0.008, 0.10, 0.09), (-0.018, 0.03, yy), "iron_rust", bevel=0)
                for x in (0.08, 0.28, 0.48):
                    a.dot(F @ Vector((x, yy, 0.0742)), out, r=0.012, mat="steel_dark", h=0.004)
            a.tube([F @ Vector(p) for p in ((0.91, -0.12, 0.04), (0.91, -0.12, 0.10), (0.91, 0.08, 0.10), (0.91, 0.08, 0.04))], 0.011, "iron_rust", segs=6)
        a.again("door", (X + 0.077, -1.04, 1.24), scale=(1, -1, 1))
    # lamp over the doorway, horseshoe
    with a.dens(1.6):
        a.tube([(X + 0.04, 0, 2.84), (X + 0.20, 0, 2.90), (X + 0.26, 0, 2.84), (X + 0.26, 0, 2.78)], 0.012, "iron_rust", segs=6, smooth_path=2)
        with a.at((X + 0.26, 0, 2.79)):
            lantern(a, "steel_dark")
        a.tube([(X + 0.065, 0.075 * math.cos(g), 3.26 + 0.095 * math.sin(g)) for g in [-0.95 + (PI + 1.9) * k / 9 for k in range(10)]], 0.013, "iron_rust", segs=5)
    # G-298: the lantern over the way to the bench; its light is WorkFarm_ShedLight on the map (place_places_g298.py)
    with a.dens(1.6):
        a.tube([(-1.45, 0.12, 2.80), (-1.442, 0.12, 2.925), (-1.5, 0.12, 2.94), (-1.558, 0.12, 2.925), (-1.555, 0.12, 2.79), (-1.5, 0.12, 2.735), (-1.46, 0.12, 2.785)], 0.007, "iron_rust", segs=6, smooth_path=2)
        with a.at((-1.5, 0.12, 2.735)):
            lantern(a, "steel_dark")
    # rain barrel under the gutter
    with a.dens(1.0):
        with a.at((2.55, -2.63, 0)):
            a.lathe([(0, 0.02), (0.31, 0.0), (0.325, 0.02), (0.35, 0.28), (0.355, 0.31), (0.35, 0.34), (0.35, 0.62), (0.355, 0.65), (0.35, 0.68), (0.325, 0.93), (0.335, 0.96), (0.30, 0.96), (0.295, 0.86), (0, 0.86)], (0, 0, 0), "blue_barrel", segs=20)
            a.cyl(0.293, 0.004, (0, 0, 0.865), "water", segs=20)
        yg = -(Y + 0.60)
        zg = RIDGE - 0.10 - S * (Y + 0.60)
        a.shell(lambda u, v: (-3.45 + 6.95 * u, yg + 0.055 * math.cos(PI + PI * v), zg - 0.055 * math.sin(PI * v) - 0.04 * u), 3, 5, 0.003, "tin_roof")
        a.tube([(3.03, yg, zg - 0.08), (3.03, yg, zg - 0.22), (3.03, -2.45, zg - 0.62), (3.03, -2.42, 1.40), (2.86, -2.52, 1.13), (2.76, -2.58, 1.02)], 0.035, "tin_roof", segs=8, smooth_path=2)
        for z in (1.5, 2.0):
            a.box((0.10, 0.03, 0.03), (3.03, -2.375, z), "iron_rust", bevel=0.002)
            a.box((0.02, 0.17, 0.02), (3.03, -2.31, z), "iron_rust", bevel=0)
    # inside: bench, sacks, crate, tools on the far wall
    with a.dens(1.1):
        for j in range(4):
            a.box((0.235, 3.2 - 0.04 * (j % 2), 0.05), (-2.81 + 0.24 * j, 0, 0.86), ("wood_grey", "wood_pale", "wood_weathered")[j % 3], bevel=0.005, warp=0.002, cuts=1)
        for yy in (-1.5, 0.0, 1.5):
            for x in (-2.85, -2.08):
                a.box((0.09, 0.09, 0.83), (x, yy, 0.43), "wood_dark", bevel=0.006)
            a.box((0.80, 0.07, 0.07), (-2.46, yy, 0.22), "wood_dark", bevel=0.004)
        a.box((0.06, 3.0, 0.12), (-2.04, 0, 0.77), "wood_weathered", bevel=0.005)
        for x, y, w, h, sd in ((-1.6, -1.45, 0.48, 0.66, 1.0), (-1.08, -1.58, 0.46, 0.60, 4.0)):
            with a.at((x, y, 0.04), (0, 0, sd)):
                a.sack(w, w * 0.8, h, "burlap", sd, n=18)
        with a.at((-1.75, 1.55, 0.04), (0, 0, 0.15)):
            a.crate(0.76, 0.62, 0.50, "wood_pale", 3)
            mound(a, 0.33, 0.14, "potato", (0, 0, 0.36), 2.0, n=14, rings=2)
            for j in range(11):
                a.lump(0.055, (0.26 * math.cos(j * 2.4) * (j / 11) ** 0.5, 0.2 * math.sin(j * 2.4) * (j / 11) ** 0.5, 0.49 - 0.06 * (j / 11)), "potato", (1.3, 1, 0.9), sub=0, smooth=True, rough=0.15)
    with a.dens(1.3):
        for j, r in enumerate((0.10, -0.06, 0.05)):  # rake, fork, hoe lean on the sills
            base = Matrix.Translation((-0.4 - 0.45 * j, Y - 0.32 if j < 2 else -Y + 0.32, 0.043)) @ rot4((-0.152 if j < 2 else 0.152, r, 0))
            with a.at(base.translation, base.to_3x3()):
                a.limb((0, 0, 0.0), (0, 0, 1.62), 0.016, 0.018, "wood_pale", wob=0.004, n=2, segs=6)
                if j == 0:
                    a.box((0.42, 0.035, 0.03), (0, 0, 1.63), "iron_rust", bevel=0.003)
                    for q in range(8):
                        a.box((0.009, 0.10, 0.009), (-0.19 + 0.054 * q, -0.05, 1.62), "iron_rust", bevel=0)
                elif j == 1:
                    for q in (-0.09, 0, 0.09):
                        a.tube([(0, 0, 1.60), (q * 0.8, 0, 1.68), (q, -0.01, 1.80), (q, -0.02, 1.98)], 0.007, "iron_rust", segs=4)
                else:
                    a.box((0.16, 0.004, 0.13), (0, 0.07, 1.60), "iron_rust", rot=(1.2, 0, 0), bevel=0)
        F = -X + 0.015  # scythe and a coil over the bench
        a.tube([(F + 0.03, -1.2, 1.45), (F + 0.03, -0.6, 1.75), (F + 0.03, 0.1, 1.95), (F + 0.03, 0.55, 2.25)], 0.016, "wood_pale", segs=6, smooth_path=2)
        a.shell(lambda u, v: (F + 0.035, -1.22 + 0.75 * u, 1.46 + 0.28 * math.sin(PI * u * 0.62) - 0.07 * v * (1 - u) ** 0.5 - 0.30 * u), 7, 1, 0.003, "blade")
        for k, (y, r, m) in enumerate(((1.15, 0.13, "rope"), (1.15, 0.115, "rope"))):
            a.tube([(F + 0.03 + 0.015 * k, y + r * math.cos(2 * PI * q / 12), 1.75 + 1.35 * r * math.sin(2 * PI * q / 12)) for q in range(12)], 0.012, m, segs=4, closed=True)
        for j, yy in enumerate((-0.9, -0.55, 0.3, 0.75, 1.1)):
            with a.at((-2.75, yy, 0.885), (0, 0, yy * 7)):
                (lambda: a.can(0.055, 0.15, "tin_rust", open_=True), lambda: a.bucket(0.12, 0.2, "tin_rust"), lambda: a.bottle(0.04, 0.24, "glass_brown"), lambda: a.can(0.07, 0.17, "paint_green"), lambda: a.jar(0.05, 0.15, fill="onion"))[j]()
        tufts(a, 60, (0.9, -0.6, 0.045), 1.5, lie=0.95)
        tufts(a, 26, (3.4, 0.2, 0.01), 0.8, lie=0.95)
    a.finish(tex=tex, cam=(1.2, -0.9, 0.4))
    look("Farm_Shed_front", (8.2, 1.8, 1.7), (1.5, 0.2, 1.9), 26)
    look("Farm_Shed_in", (2.7, 0.7, 1.7), (-2.4, -0.1, 1.1), 18)
    look("Farm_Shed_side", (2.0, 7.6, 1.8), (-0.4, 1.5, 1.9), 26)
    look("Farm_Shed_out", (-2.0, 0.5, 1.7), (2.6, -0.3, 1.5), 18)
    look("Farm_Shed_hinge", (5.2, 0.6, 1.9), (3.2, 1.5, 1.4), 24)


def bale(a, L, W, H, mat, seed):
    """Pressed bale in the current frame, centre at the origin, with two strings."""
    t = bmesh.new()
    bmesh.ops.create_cube(t, size=1.0)
    bmesh.ops.subdivide_edges(t, edges=list(t.edges), cuts=3, use_grid_fill=True)
    for v in t.verts:
        c = v.co * 2
        k = 1 - 0.055 * (abs(c.x * c.y * c.z) ** 0.5 + max(0, abs(c.y * c.z) - 0.6))
        pinch = 0.03 * (math.exp(-((c.x - 0.45) * 7) ** 2) + math.exp(-((c.x + 0.45) * 7) ** 2))
        n = noise.noise(Vector((c.x * 2.2 + seed, c.y * 2, c.z * 2))) * 0.025
        v.co = Vector((c.x * L / 2 * (k + n), c.y * (W / 2) * (k + n - pinch), c.z * (H / 2) * (k + n - pinch)))
    for f in t.faces:
        f.smooth = True
    a.add(t, mat)
    for x in (-0.45, 0.45):
        w, h = W / 2 * 0.975, H / 2 * 0.975
        a.tube([(x * L / 2, sy * w, sz * h) for sy, sz in ((1, 0.9), (0.9, 1), (-0.9, 1), (-1, 0.9), (-1, -0.9), (-0.9, -1), (0.9, -1), (1, -0.9))], 0.006, "twine", segs=4, closed=True)
    S = []
    for _ in range(46):
        f = a.rng.choice((0, 1, 2))
        p = Vector((a.u(-1, 1), a.u(-1, 1), a.u(-1, 1)))
        p[f] = a.rng.choice((-1, 1)) * 0.97
        if f == 2 and p.z < 0:
            continue
        q = Vector((p.x * L / 2, p.y * W / 2, p.z * H / 2))
        d = Vector((a.u(-1, 1), a.u(-1, 1), a.u(-1, 1)))
        d[f] = math.copysign(0.45, p[f])
        d = d.normalized() * a.u(0.06, 0.15)
        S.append([q, q + d * 0.6, q + d + Vector((0, 0, -0.02))])
    a.blades(S, "straw", 0.006)


def Hay(tex):
    a = Zone("SM_Farm_HayAndCart", 2)
    with a.dens(1.0):
        with a.at((-0.65, -0.35, 0.35), (0, 0, 0.03)):
            bale(a, 1.35, 0.78, 0.70, "hay", 1.0)
        with a.at((-0.55, -0.32, 1.0), (0, 0, -0.10)):
            bale(a, 1.28, 0.74, 0.62, "hay", 5.0)
        # round bale, axis along y
        with a.at((0.75, -0.45, 0.62), axes((1, 0, 0), (0, 0, 1), (0, -1, 0))):
            prof = [(0, -0.555), (0.2, -0.57), (0.42, -0.575), (0.55, -0.55), (0.605, -0.49), (0.62, -0.25), (0.615, 0.0), (0.62, 0.25), (0.605, 0.49), (0.55, 0.55), (0.42, 0.575), (0.2, 0.57), (0, 0.555)]
            a.lathe(prof, (0, 0, 0), "hay_round", segs=22)
            for z in (-0.36, -0.12, 0.12, 0.36):
                a.tube([(0.625 * math.cos(2 * PI * k / 20), 0.625 * math.sin(2 * PI * k / 20), z + 0.01 * math.sin(k * 2)) for k in range(20)], 0.005, "twine", segs=3, closed=True)
        S = []
        for _ in range(70):
            g, y = a.u(0, 6.28), a.u(-0.55, 0.55)
            p = Vector((0.75 + 0.61 * math.cos(g), -0.45 + y, 0.62 + 0.61 * math.sin(g)))
            d = Vector((math.cos(g) * 0.35 + a.u(-1, 1), a.u(-1, 1), math.sin(g) * 0.35 + a.u(-1, 1))).normalized() * a.u(0.05, 0.14)
            if p.z > 0.08:
                S.append([p, p + d * 0.6, p + d + Vector((0, 0, -0.02))])
        a.blades(S, "straw", 0.006)
    with a.dens(0.7):
        mound(a, 0.42, 0.10, "hay", (-0.75, 0.12, 0), 2.0, n=16, rings=3)
        mound(a, 0.28, 0.06, "hay", (0.12, -0.42, 0), 6.0, n=12, rings=2)
        tufts(a, 120, (-0.1, -0.1, 0.012), 1.22, lie=0.9)
    # wheelbarrow
    with a.dens(1.5), a.at((0.35, 0.83, 0)):
        for s in (1, -1):
            a.tube([(0.80, s * 0.07, 0.285), (0.30, s * 0.20, 0.40), (-0.30, s * 0.26, 0.47), (-0.85, s * 0.29, 0.60)], 0.019, "iron_rust", segs=7, smooth_path=2)
            a.tube([(-0.86, s * 0.291, 0.603), (-1.02, s * 0.295, 0.64)], 0.024, "rubber", segs=7)
            a.tube([(-0.22, s * 0.25, 0.46), (-0.30, s * 0.25, 0.02), (-0.16, s * 0.25, 0.02), (-0.02, s * 0.22, 0.43)], 0.014, "iron_rust", segs=6)
        a.cyl(0.011, 0.20, (0.78, 0, 0.285), "steel", rot=(PI / 2, 0, 0), segs=6)
        with a.at((0.78, 0, 0.285), axes((1, 0, 0), (0, 0, 1), (0, -1, 0))):
            ring_tyre(a, 0.235, 0.045, "tyre", 18)
            a.cyl(0.045, 0.09, (0, 0, 0), "iron_rust", segs=8)
            for k in range(3):
                a.box((0.40, 0.022, 0.01), (0, 0, 0), "iron_rust", rot=(0, 0, k * PI / 3), bevel=0)
        ring = lambda w, d, z, dx: [(dx + sx * w, sy * d, z) for sx, sy in ((1, 0.75), (0.85, 1), (-0.85, 1), (-1, 0.75), (-1, -0.75), (-0.85, -1), (0.85, -1), (1, -0.75))]
        a.loft([ring(0.28, 0.20, 0.435, 0.02), ring(0.33, 0.24, 0.45, 0.02), ring(0.46, 0.32, 0.72, 0.05), ring(0.475, 0.335, 0.725, 0.05), ring(0.45, 0.31, 0.715, 0.05), ring(0.38, 0.27, 0.60, 0.04)], "drum_green")
        mound(a, 0.40, 0.17, "soil", (0.04, 0, 0.60), 3.0, n=14, rings=3)
        for j in range(7):
            g = j * 2.4
            with a.at((0.05 + 0.20 * math.cos(g) * (0.4 + 0.1 * j), 0.15 * math.sin(g) * (0.4 + 0.1 * j), 0.745 - 0.008 * j), (a.u(-1.2, 1.2), a.u(-1.2, 1.2), g)):
                a.sphere(0.058, (0, 0, 0), "turnip", (1, 1, 0.85), u=9, v=6)
                a.blades([[(0, 0, 0.04), (0.03 * math.cos(q), 0.03 * math.sin(q), 0.10), (0.09 * math.cos(q), 0.09 * math.sin(q), 0.15)] for q in (0, 1.6, 3.2, 4.8)], "plant", 0.022)
    with a.dens(1.3):  # a pitchfork stuck in the bale
        with a.at((-0.15, -0.30, 1.22), (0.22, 0.30, 0.4)):
            a.limb((0, 0, 0.16), (0, 0, 0.05), 0.02, 0.02, "iron_rust", wob=0, n=1, segs=6)
    a.finish(tex=tex, cam=(0.5, 1.3, 0.6))


style("drum_green", like="paint_green", a="#4C6A4E", b="#3B533E", rust=0.55, wear=0.7)


def Tank(tex):
    a = Zone("SM_Farm_WaterTank", 8, FARM)
    H = 2.05  # platform
    with a.dens(0.8):
        for sx in (1, -1):
            for sy in (1, -1):
                a.beam((sx * 0.84, sy * 0.84, -0.03), (sx * 0.70, sy * 0.70, H), 0.12, 0.12, "wood_weathered", up=(sx, -sy, 0), bevel=0.01, warp=0.003, cuts=1)
                a.box((0.20, 0.20, 0.07), (sx * 0.835, sy * 0.835, 0.005), "concrete", bevel=0.01)
        k = lambda z: 0.84 - 0.14 * z / H
        for s in (1, -1):
            for z in (0.42, 1.45):
                a.beam((-k(z), s * (k(z) + 0.07), z), (k(z), s * (k(z) + 0.07), z), 0.035, 0.10, "wood_weathered", bevel=0.004)
                a.beam((s * (k(z) + 0.07), -k(z), z + 0.1), (s * (k(z) + 0.07), k(z), z + 0.1), 0.035, 0.10, "wood_grey", bevel=0.004)
            a.beam((-k(0.45), s * (k(1) + 0.085), 0.48), (k(1.4), s * (k(1) + 0.05), 1.42), 0.03, 0.09, "wood_weathered", bevel=0.004)
            a.beam((s * (k(1) + 0.085), k(0.45), 0.58), (s * (k(1) + 0.05), -k(1.4), 1.52), 0.03, 0.09, "wood_grey", bevel=0.004)
            for c in (1, -1):
                for z in (0.42, 1.45):
                    a.bolt((c * k(z), s * (k(z) + 0.09), z), normal=(0, s, 0), r=0.014)
        for s in (0.55, 0, -0.55):
            a.box((1.8, 0.10, 0.12), (0, s, H + 0.03), "wood_dark", bevel=0.006)
        for i in range(8):
            a.box((0.225, 1.86 + a.u(-0.03, 0.03), 0.042), (-0.82 + 0.234 * i, 0, H + 0.112), ("wood_grey", "wood_weathered")[i % 2], bevel=0.005, warp=0.002)
    z0 = H + 0.133
    with a.dens(1.1):
        a.lathe([(0.0, z0), (0.755, z0), (0.765, z0 + 0.02), (0.775, z0 + 0.7), (0.745, z0 + 1.50), (0, z0 + 1.50)], (0, 0, 0), "tank_wood", segs=26)
        for z, r in ((0.12, 0.768), (0.48, 0.776), (0.88, 0.776), (1.32, 0.756)):
            a.lathe([(r - 0.008, z0 + z - 0.022), (r + 0.006, z0 + z - 0.02), (r + 0.006, z0 + z + 0.02), (r - 0.008, z0 + z + 0.022)], (0, 0, 0), "iron_rust", segs=26)
            a.box((0.035, 0.09, 0.05), ((r + 0.01) * math.cos(0.5 + z), (r + 0.01) * math.sin(0.5 + z), z0 + z), "iron_rust", rot=(0, 0, 0.5 + z), bevel=0.004)
    zr = z0 + 1.46
    with a.dens(0.9):  # tin cone of twelve sheets with standing seams
        n, r1, top = 12, 0.90, 4.31
        t = bmesh.new()
        c = [t.verts.new((r1 * math.cos(2 * PI * k / n), r1 * math.sin(2 * PI * k / n), zr + 0.01 * (k % 2))) for k in range(n)]
        u = [t.verts.new((0.07 * math.cos(2 * PI * k / n), 0.07 * math.sin(2 * PI * k / n), top)) for k in range(n)]
        for k in range(n):
            t.faces.new((c[k], c[(k + 1) % n], u[(k + 1) % n], u[k]))
        t.faces.new(u)
        t.faces.new(c[::-1])
        a.add(t, "tin_roof")
        for k in range(n):
            g = 2 * PI * k / n
            a.beam((r1 * math.cos(g), r1 * math.sin(g), zr + 0.012), (0.07 * math.cos(g), 0.07 * math.sin(g), top + 0.006), 0.018, 0.026, "tin_roof2", bevel=0)
        a.lathe([(0.10, top - 0.04), (0.10, top + 0.015), (0.03, top + 0.06), (0, top + 0.065)], (0, 0, 0), "tin_roof2", segs=10)
    with a.dens(1.2):  # outlet pipe, tap, trough
        P = [(0.55, 0.0, z0 + 0.05), (0.55, 0.0, H - 0.12), (0.62, 0.0, H - 0.30), (1.02, 0.0, 1.10), (1.04, 0.0, 0.86)]
        a.tube(P, 0.032, "iron_rust", segs=8, smooth_path=2)
        a.cyl(0.045, 0.05, (1.04, 0, 0.90), "iron_rust", segs=8)
        a.tube([(0.89 + 0.075 * math.cos(g), 0.075 * math.sin(g), 1.36) for g in [2 * PI * q / 10 for q in range(10)]], 0.008, "paint_red", segs=4, closed=True)
        a.box((0.14, 0.014, 0.014), (0.89, 0, 1.36), "paint_red", bevel=0)
        a.cyl(0.009, 0.12, (0.89, 0, 1.31), "steel", segs=5)
        for x in (0.89, 1.555):
            a.box((0.035, 0.62, 0.40), (x, 0, 0.22), "wood_dark", bevel=0.006)
        for s in (1, -1):
            for q, z in enumerate((0.125, 0.315)):
                a.box((0.69, 0.035, 0.185), (1.222, s * 0.295, z), ("wood_weathered", "wood_grey")[q], bevel=0.005, warp=0.001)
        a.box((0.66, 0.56, 0.03), (1.222, 0, 0.05), "wood_dark", bevel=0)
        a.box((0.64, 0.555, 0.004), (1.222, 0, 0.335), "water", bevel=0)
        tufts(a, 40, (1.1, 0.0, 0.0), 0.5, (0.08, 0.20), "plant", 0.010, 0.2)
        tufts(a, 40, (0.0, 0.0, 0.0), 0.85, (0.08, 0.18), "plant", 0.010, 0.2)
    a.finish(tex=tex, cam=(1.0, -0.9, 0.15))


def Scarecrow(tex):
    a = Zone("SM_Farm_Scarecrow", 15, FARM)
    with a.dens(0.9):
        a.limb((0, 0, 0.0), (0.02, 0, 2.62), 0.045, 0.036, "branch", wob=0.015, n=5, segs=8)
        a.frame = T(0, 0, 0.27)  # arms, shirt and head
        a.limb((0.03, -0.86, 1.80), (0.03, 0.86, 1.83), 0.030, 0.026, "branch", wob=0.02, n=5, segs=7)
        a.lash((0.03, 0, 1.81), (0, 1, 1), 0.055, 3, 0.008)
    sd = 3.0

    def torso(u, v):  # open shirt: from the shoulders down to a torn hem
        g = 2 * PI * u
        w = 0.235 + 0.05 * v - 0.05 * math.sin(PI * min(1, v * 1.4))
        d = 0.135 + 0.03 * v
        f = 1 + (0.02 + 0.07 * v) * math.sin(7 * g + 2 * v) + 0.05 * noise.noise((math.cos(g) * 2, math.sin(g) * 2, v * 3 + sd))
        hem = 0.06 * math.sin(5 * g) + 0.045 * math.sin(11 * g + 1) if v > 0.95 else 0
        k = min(1.0, 0.35 + v * 5.0)
        return 0.03 + d * f * math.cos(g) * k, w * f * math.sin(g) * min(1.0, 0.45 + v * 4.0), 1.96 - 0.82 * v + hem
    a.shell(torso, 20, 8, 0.006, "shirt")
    for s in (1, -1):
        def sleeve(u, v, s=s):
            g = 2 * PI * u
            y = s * (0.16 + 0.62 * v)
            r = (0.105 - 0.01 * v) * (1 + (0.03 + 0.09 * v) * math.sin(5 * g + 3 * v))
            tear = 0.035 * math.sin(4 * g + s) if v > 0.95 else 0
            return 0.03 + r * 0.85 * math.cos(g), y + s * tear, 1.83 - 0.05 * v - 0.05 * math.sin(PI * v) + r * math.sin(g) * 1.1 - 0.02 * max(0, -math.sin(g)) * v
        a.shell(sleeve, 12, 5, 0.005, "shirt")
        S = []
        for _ in range(26):
            p = Vector((0.03 + a.u(-0.05, 0.05), s * a.u(0.70, 0.76), 1.80 + a.u(-0.05, 0.05)))
            d = Vector((a.u(-0.5, 0.5), s * 1.0, a.u(-0.7, 0.35))).normalized() * a.u(0.10, 0.20)
            S.append([p, p + d * 0.6, p + d + Vector((0, 0, -0.03))])
        a.blades(S, "straw", 0.009)
    S = []
    for _ in range(60):  # straw out of the shirt and at the neck
        g, low = a.u(0, 6.28), a.rng.random() < 0.65
        p = Vector((0.03 + 0.10 * math.cos(g), 0.17 * math.sin(g) if low else 0.09 * math.sin(g), 1.16 if low else 1.95))
        d = Vector((0.4 * math.cos(g), 0.4 * math.sin(g), -1.0 if low else 0.5)).normalized() * a.u(0.12, 0.24)
        S.append([p, p + d * 0.5, p + d])
    a.blades(S, "straw", 0.009)
    with a.dens(1.3):  # rope belt, patch, number
        a.tube([(0.03 + 0.172 * math.cos(2 * PI * k / 14), 0.265 * math.sin(2 * PI * k / 14), 1.36 + 0.012 * math.sin(k * 2)) for k in range(14)], 0.012, "rope", segs=5, closed=True)
        a.tube([(0.20, 0.05, 1.36), (0.225, 0.06, 1.28), (0.21, 0.055, 1.15)], 0.010, "rope", segs=4)
    with a.dens(1.8):  # sack head with a sewn face
        with a.at((0.03, 0.0, 2.0), (0.06, 0.05, 0)):
            rings = []
            for f, r in ((0.0, 0.055), (0.05, 0.075), (0.16, 0.125), (0.32, 0.155), (0.52, 0.163), (0.72, 0.15), (0.88, 0.11), (1.0, 0.05)):
                rings.append([(r * 0.95 * (1 + 0.05 * noise.noise((math.cos(g) * 2, math.sin(g) * 2, f * 4))) * math.cos(g), r * math.sin(g) * (1 + 0.05 * noise.noise((math.sin(g) * 3, f * 5, 2))), 0.40 * f) for g in [2 * PI * k / 14 for k in range(14)]])
            a.loft(rings, "burlap")
            for s in (1, -1):
                a.cyl(0.022, 0.008, (0.148, s * 0.058, 0.235), "soot", rot=(0, PI / 2, s * 0.35), segs=10)
                a.tube([(0.154, s * 0.058 - 0.012, 0.223), (0.158, s * 0.058 + 0.012, 0.247)], 0.003, "ink_white", segs=3)
            a.tube([(0.140 - 0.5 * y * y * 2.4, y, 0.135 - 0.02 * math.cos(y * 28)) for y in [-0.075 + 0.025 * k for k in range(7)]], 0.004, "soot", segs=3)
            for k in range(6):
                y = -0.065 + 0.026 * k
                a.tube([(0.146 - 1.2 * y * y, y, 0.117), (0.146 - 1.2 * y * y, y + 0.004, 0.148)], 0.003, "soot", segs=3)
            a.prism([(-0.02, 0), (0.02, 0), (0, 0.045)], 0.006, "cloth_red", (0.160, 0, 0.18), TO_X)
            a.lash((0, 0, 0.02), (0, 0, 1), 0.075, 2, 0.008)
    with a.dens(1.1):  # straw hat
        with a.at((0.02, 0.0, 2.33), (0.10, -0.10, 0.3)):
            n, t, rows = 20, bmesh.new(), []
            prof = [(0.385, 0.012), (0.30, 0.0), (0.17, 0.012), (0.155, 0.10), (0.145, 0.19), (0.11, 0.225), (0.0, 0.205)]
            for s_ in (0, 1):
                for i, (r, z) in enumerate(prof if not s_ else [(0.30, -0.008), (0.16, 0.004), (0.145, 0.10)]):
                    if r == 0:
                        rows.append([t.verts.new((0, 0, z))])
                        continue
                    wv = 0.035 * (r / 0.38) ** 3
                    rows.append([t.verts.new((r * (1 + (0.05 * noise.noise((k * 1.7, i, 2)) if i == 0 and not s_ else 0)) * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n), z + wv * math.sin(4 * PI * k / n + 1))) for k in range(n)])
            for A, B in list(zip(rows[:7], rows[1:7])) + [(rows[0], rows[7]), (rows[7], rows[8]), (rows[8], rows[9])]:
                for k in range(n):
                    vs = list(dict.fromkeys((A[k % len(A)], A[(k + 1) % len(A)], B[(k + 1) % len(B)], B[k % len(B)])))
                    if len(vs) > 2:
                        t.faces.new(vs).smooth = True
            a.add(t, "hat")
            a.lathe([(0.168, 0.018), (0.172, 0.03), (0.168, 0.06), (0.160, 0.062)], (0, 0, 0), "cloth_red", segs=16)
            S = []
            for _ in range(22):
                g = a.u(0, 6.28)
                p = Vector((0.375 * math.cos(g), 0.375 * math.sin(g), 0.01 + 0.035 * math.sin(2 * g + 1)))
                d = Vector((math.cos(g + a.u(-0.8, 0.8)), math.sin(g + a.u(-0.8, 0.8)), a.u(-0.3, 0.3))) * a.u(0.03, 0.08)
                S.append([p, p + d])
            a.blades(S, "straw", 0.005)
    with a.dens(1.5):  # a crow that is not afraid
        with a.at((0.03, 0.50, 1.855), (0, 0, 0.5)):
            B = [((-0.13, 0, 0.03), 0.018, 0.012), ((-0.07, 0, 0.055), 0.036, 0.032), ((0.0, 0, 0.085), 0.05, 0.048), ((0.055, 0, 0.125), 0.042, 0.042), ((0.085, 0, 0.165), 0.032, 0.033), ((0.115, 0, 0.185), 0.028, 0.026), ((0.135, 0, 0.183), 0.012, 0.012)]
            a.loft([[(p[0] - 0.4 * h * math.sin(g), w * math.cos(g), p[2] + h * math.sin(g)) for g in [2 * PI * k / 8 for k in range(8)]] for p, w, h in B], "feather")
            a.loft([[(0.135, y, 0.183 + z) for y, z in ((0.008, 0.008), (-0.008, 0.008), (-0.008, -0.009), (0.008, -0.009))], [(0.185, y, 0.174 + z) for y, z in ((0.001, 0.002), (-0.001, 0.002), (-0.001, -0.002), (0.001, -0.002))]], "soot")
            for s in (1, -1):
                a.shell(lambda u, v, s=s: (0.05 - 0.22 * u, s * (0.045 + 0.012 * math.sin(PI * v) - 0.02 * u), 0.135 - 0.07 * v * (1 - 0.5 * u) - 0.065 * u), 4, 3, 0.004, "feather")
                a.tube([(0.0, s * 0.02, 0.045), (0.01, s * 0.02, -0.03)], 0.004, "soot", segs=4)
            a.shell(lambda u, v: (-0.11 - 0.11 * u, (v - 0.5) * (0.035 + 0.04 * u), 0.035 - 0.03 * u), 2, 2, 0.004, "feather")
    a.frame = Matrix.Identity(4)
    with a.dens(0.8):
        mound(a, 0.34, 0.07, "soil", (0, 0, 0.0), 4.0, n=14, rings=2)
        tufts(a, 30, (0, 0, 0.02), 0.4, (0.10, 0.2), "straw", 0.008, 0.8)
    a.finish(tex=tex, cam=(1.3, 0.55, 0.12))


style("hat", like="straw", a="#B99A58", b="#8F7238", bump=0.6, grime=0.8)
COATS["hat"] = lambda m: kitchen.weave(m, 0.012, "#6E5528", 0.5)
COATS["burlap"] = lambda m: kitchen.weave(m, 0.010, "#54401F", 0.5)


def Fence(tex):
    a = Zone("SM_Farm_OrganicFence", 21, FARM)
    comps = json.load(open(FENCE))
    for k in range(5):  # grey split posts
        with a.part("post%d" % k, (0.6 * k, -2, 0), keep=False):
            m = ("split_rail", "split_rail2")[k % 2]
            t, n, rows, co = bmesh.new(), 7, [], {}
            lean = 0.015 * math.sin(k * 2.1)
            for z, r in ((-0.05, 0.088), (0.55, 0.082), (1.05, 0.078), (1.34, 0.074)):
                row = []
                for q in range(n):
                    g = 2 * PI * q / n + 0.3 * k
                    rr = r * (1 + 0.28 * noise.noise((math.cos(g) * 1.3 + 9 * k, math.sin(g) * 1.3, z * 0.8)))
                    v = t.verts.new((rr * math.cos(g) + lean * z, rr * math.sin(g), z + (0.05 * math.sin(g + k) if z > 1.3 else 0)))
                    co[v] = (z, rr * math.cos(g), rr * math.sin(g))
                    row.append(v)
                rows.append(row)
            for A, B in zip(rows, rows[1:]):
                for q in range(n):
                    t.faces.new((A[q], A[(q + 1) % n], B[(q + 1) % n], B[q])).smooth = q % 3 > 0
            t.faces.new(rows[-1])
            a.add(t, m, pc=lambda v: co[v])
    for k in range(6):  # rails: split, thinner at the ends
        with a.part("rail%d" % k, (3, -2 + 0.4 * k, 0.5), keep=False):
            t, n, rows, co = bmesh.new(), 6, [], {}
            for x in (-1.11, -0.9, 0.0, 0.9, 1.11):
                row = []
                for q in range(n):
                    g = 2 * PI * q / n
                    rr = (0.062 if abs(x) < 1 else 0.045) * (1 + 0.35 * noise.noise((x * 0.7 + 7 * k, math.cos(g) * 1.4, math.sin(g) * 1.4)))
                    c = 0.03 * noise.noise((x * 0.9, k * 3.3, 0))
                    v = t.verts.new((x, rr * 0.8 * math.cos(g) + c, rr * 1.15 * math.sin(g) + c * 0.8))
                    co[v] = (x, rr * math.cos(g), rr * math.sin(g))
                    row.append(v)
                rows.append(row)
            for A, B in zip(rows, rows[1:]):
                for q in range(n):
                    t.faces.new((A[q], A[(q + 1) % n], B[(q + 1) % n], B[q])).smooth = True
            t.faces.new(rows[0])
            t.faces.new(rows[-1])
            a.add(t, ("split_rail", "split_rail2", "split_rail")[k % 3], pc=lambda v: co[v])
    posts = rails = 0
    for i, c in enumerate(comps):
        P = [Vector(p) for p in c]
        lo, hi = Vector([min(p[j] for p in P) for j in range(3)]), Vector([max(p[j] for p in P) for j in range(3)])
        if max(hi.x - lo.x, hi.y - lo.y) < 0.3:
            h = (hi.z - lo.z) / 1.38
            a.again("post%d" % a.rng.randrange(5), ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z), (a.u(-0.035, 0.035), a.u(-0.035, 0.035), a.u(0, 6.28)), (1, 1, h * a.u(0.95, 1.0)))
            posts += 1
        else:
            j = 0 if hi.x - lo.x > hi.y - lo.y else 1
            P.sort(key=lambda p: p[j])
            A, B = sum(P[:4], Vector()) / 4, sum(P[4:], Vector()) / 4
            A.z, B.z = A.z + a.u(-0.02, 0.02), B.z + a.u(-0.02, 0.02)
            x = (B - A).normalized()
            y = Vector((0, 0, 1)).cross(x).normalized()
            a.again("rail%d" % a.rng.randrange(6), (A + B) / 2, axes(x, y, x.cross(y)) @ rot4((a.rng.choice((0, PI)) + a.u(-0.3, 0.3), 0, a.u(-0.008, 0.008))), ((B - A).length / 2.08, 1, 1))
            rails += 1
    print("[KIT] fence: %d posts, %d rails" % (posts, rails))
    a.finish(tex=tex, preview=False)
    look("Farm_Fence", (-48.5, 98.0, 7.2), (-47.0, 94.0, 5.2), 24)


if __name__ == "__main__":
    run(dict(Shed=(Shed, 2048), Hay=(Hay, 1024), Tank=(Tank, 1024), Scarecrow=(Scarecrow, 1024), Fence=(Fence, 1024)))
