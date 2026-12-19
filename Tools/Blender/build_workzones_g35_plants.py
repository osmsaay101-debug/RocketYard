"""
G-35, plants of the cornfield: SM_Farm_DenseCornCluster, SM_Farm_DroopingCornCob, SM_Farm_Weed_{Green,Purple,Gold}.

  blender.exe --background --factory-startup --python build_workzones_g35_plants.py -- [Corn Cob Weed_Green Weed_Purple Weed_Gold] [tex=512]

Corn and cob keep two slots: 0 the green parts, 1 the golden ones (ACornStalkHarvestActor sets materials by number).
Leaves are one skin, the materials are two-sided. The wind material bends by height: foot at z = 0, the cluster is 2.845 high;
the cob hangs at (0.18, 0, 1.52) on the stalk near the origin.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workzones_g35_kit import *

SOFT = dict(kind="plain", wear=0.0, bump=0.2, dust=0.0, streaks=0.0, grime=0.35)
style("corn_leaf", a="#5E8034", b="#45672A", under="#7F9A4C", rough=0.62, **SOFT)
style("corn_stalk", a="#7A8F45", b="#5B7434", under="#93A05C", rough=0.7, **SOFT)
style("tassel", a="#C2A057", b="#97753A", under="#D6BC7C", rough=0.9, **SOFT)
style("husk", a="#8DA352", b="#6C8A3C", under="#B4BF7C", rough=0.75, **SOFT)
style("kernels", a="#E0AC35", b="#C98F22", under="#F0CC6C", rough=0.38, **SOFT)
style("silk", a="#8A5A2E", b="#5E3A1E", under="#B88A52", rough=0.8, **SOFT)
for n, a_, b_, bud, bud2 in (("Green", "#4F7A36", "#37592A", "#8FA64E", "#6E8A3C"), ("Purple", "#57476A", "#3C3350", "#8A5FA0", "#5E3F78"), ("Gold", "#8C8538", "#6A6A2C", "#D0A748", "#A87F30")):
    style("leaf_" + n, a=a_, b=b_, under=a_, rough=0.65, **SOFT)
    style("stem_" + n, a="#6F7F45", b="#566434" if n != "Purple" else "#5C4560", under=b_, rough=0.75, **SOFT)
    style("bud_" + n, a=bud, b=bud2, under=bud, rough=0.85, **dict(SOFT, bump=1.0))


def _corn_leaf(m):
    layer(m, "#33501F", lambda N: N.ramp(N.m("SINE", N.mul(N.xyz(N.pc)[1], 900.0)), 0.1, 0.9, 0.45), keep=0.6, depth=-0.0012)
    layer(m, "#A9B876", lambda N: N.ramp(N.m("ABSOLUTE", N.xyz(N.pc)[1]), 0.0065, 0.003, 0.85), keep=0.3, depth=0.002)

    def dry(N):  # dry tips and torn brown edges
        x = N.xyz(N.pc)
        s = N.m("ADD", N.m("ADD", N.mul(x[0], 0.75), N.mul(N.m("ABSOLUTE", x[1]), 5.5)), N.mul(N.noise(N.vec(N.pc, (5.0, 30.0, 1.0)), 1.6, 6.0), 0.9))
        return N.ramp(s, 1.18, 1.36, 0.9)
    layer(m, "#A98F55", dry, rough=0.9, keep=0.5)


def _stalk(m):
    layer(m, "#4D5F2B", lambda N: N.ramp(N.m("SINE", N.mul(N.m("ARCTAN2", N.xyz(N.pc)[2], N.xyz(N.pc)[1]), 9.0)), 0.2, 0.9, 0.5), keep=0.5)
    layer(m, "#B5A468", lambda N: N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(N.xyz(N.pos)[2], 11.0))), 0.14, 0.04, 0.8), keep=0.4, depth=0.003)
    band(m, "#8C7448", 0.75, 0.1, 0.85, 5.0, keep=0.5)


def _kernels(m):
    """Rows of grains: 14 rows round the cob, a grain every 11 mm."""
    def grain(N):
        x = N.xyz(N.pc)
        g = N.m("ABSOLUTE", N.m("SINE", N.mul(N.m("ARCTAN2", x[2], x[1]), 7.0)))
        l = N.m("ABSOLUTE", N.m("SINE", N.mul(x[0], PI / 0.0125)))
        return N.ramp(N.m("MINIMUM", g, l), 0.42, 0.05, 0.9)
    layer(m, "#7A4A12", grain, rough=0.7, depth=-0.004)
    layer(m, "#F2D27C", lambda N: N.ramp(N.noise(N.pc, 95.0, 2.0), 0.55, 0.7, 0.5), keep=0.6)


def _husk(m):
    layer(m, "#56702E", lambda N: N.ramp(N.m("SINE", N.mul(N.xyz(N.pc)[1], 700.0)), 0.0, 0.9, 0.5), keep=0.6, depth=-0.001)
    layer(m, "#C9B47A", lambda N: N.ramp(N.m("ADD", N.xyz(N.pc)[0], N.mul(N.noise(N.pc, 14.0), 0.2)), 0.26, 0.38, 0.85), keep=0.5, rough=0.9)


def _vein(colour, tip):
    def fn(m):
        layer(m, colour, lambda N: N.ramp(N.m("ABSOLUTE", N.xyz(N.pc)[1]), 0.0026, 0.0010, 0.8), keep=0.4)

        def ribs(N):
            x = N.xyz(N.pc)
            return N.ramp(N.m("SINE", N.mul(N.m("SUBTRACT", x[0], N.m("ABSOLUTE", x[1])), 520.0)), 0.5, 0.95, 0.5)
        layer(m, "#22331A", ribs, keep=0.7, depth=-0.001)
        layer(m, tip, lambda N: N.ramp(N.m("ADD", N.xyz(N.pc)[0], N.mul(N.noise(N.pos, 12.0), 0.12)), 0.16, 0.25, 0.7), keep=0.7)
    return fn


def _bud(c):
    return lambda m: layer(m, c, lambda N: N.ramp(N.cells(N.pos, 75.0), 0.45, 0.15, 0.7), depth=0.006, keep=0.4)


COATS.update({"corn_leaf": _corn_leaf, "corn_stalk": _stalk, "kernels": _kernels, "husk": _husk,
              "leaf_Green": _vein("#9CB36A", "#7F8F3E"), "leaf_Purple": _vein("#A58BB5", "#6E3F6E"), "leaf_Gold": _vein("#D6C67A", "#B98A34"),
              "bud_Green": _bud("#C9C27A"), "bud_Purple": _bud("#C58FD0"), "bud_Gold": _bud("#F0D080")})


def arc(L, rise, droop, n, side=0.0):
    """A leaf's middle line in the xz plane: up from the stalk, over and down."""
    P, p, g = [Vector((0, 0, 0))], Vector((0, 0, 0)), rise
    for k in range(n):
        p = p + Vector((math.cos(g), side * (k / n) ** 2, math.sin(g))) * (L / n)
        P.append(p.copy())
        g -= droop / n * (0.5 + 1.0 * k / n)
    return P


def Corn(tex):
    a = Zone("SM_Farm_DenseCornCluster", 31, FARM)
    a.lift = 1.1
    blade = lambda w: (lambda f: w * min(1.0, 0.45 + 3.2 * f) * (1 - f) ** 0.62 if f < 0.999 else 0.0)
    # masters are baked beside the plant
    with a.dens(1.0):
        for k, (L, rise, droop, w, sd) in enumerate(((1.02, 1.12, 2.3, 0.178, 0.10), (0.92, 0.95, 2.6, 0.16, -0.16), (0.82, 1.25, 1.9, 0.15, 0.12), (0.66, 1.0, 1.5, 0.125, -0.05))):
            with a.part("leaf%d" % k, (2.0, 0.6 * k, 1.2), keep=False):
                a.leaf(arc(L, rise, droop, 6, sd), blade(w), "corn_leaf", fold=0.30, waves=0.05)
    with a.dens(0.9):
        with a.part("stalk", (-2.0, 0, 0), keep=False):
            H = 2.66
            a.loft([[(r * math.cos(g) + 0.02 * math.sin(z * 1.3), r * math.sin(g), z) for g in [2 * PI * q / 6 for q in range(6)]] for z, r in ((-0.02, 0.024), (0.9, 0.019), (1.9, 0.013), (H, 0.006))], "corn_stalk")
        with a.part("tassel", (-2.0, 1.0, 0), keep=False):
            for k in range(6):
                g, o = k * 1.05, 0.0 if k == 5 else 1.0
                P = [(0, 0, -0.03 + 0.02 * k), (0.05 * o * math.cos(g), 0.05 * o * math.sin(g), 0.10), (0.15 * o * math.cos(g), 0.15 * o * math.sin(g), 0.175 + 0.02 * (k % 2) if o else 0.225)]
                a.leaf(P, lambda f: (0.012, 0.020, 0.007)[round(f * 2)], "tassel", fold=0.0, up=(math.sin(g), -math.cos(g), 0.3), sides=1)
        with a.part("ear", (-2.0, 2.0, 0), keep=False):  # a closed young ear
            a.loft([[(r * math.cos(g), r * math.sin(g), z) for g in [2 * PI * q / 6 for q in range(6)]] for z, r in ((0.0, 0.012), (0.07, 0.030), (0.17, 0.028), (0.27, 0.008))], "husk")
            a.blades([[(0, 0, 0.25), (0.02 * math.cos(q), 0.02 * math.sin(q), 0.31), (0.06 * math.cos(q), 0.06 * math.sin(q), 0.29)] for q in (0, 2, 4)], "silk", 0.010)
    STALKS = [((0.026, 0.011), 2.71, 0.0), ((0.33, -0.28), 2.59, 1.0), ((-0.33, -0.225), 2.66, 2.1), ((0.24, 0.40), 2.55, 3.3), ((-0.355, 0.277), 2.63, 4.4)]
    for i, ((x, y), h, g0) in enumerate(STALKS):
        s = h / 2.66
        a.again("stalk", (x, y, 0), (0.01 * math.sin(i * 2), 0.012 * math.cos(i * 3), g0), (1, 1, s))
        a.again("tassel", (x + 0.004, y, h - 0.015), (0, 0, g0 * 1.7), (1, 1, 0.65 if i else 0.59))
        n = 8
        for k in range(n):
            f = k / (n - 1)
            g = g0 + k * PI + 0.45 * math.sin(k * 2.2 + i) + k * 0.16
            z = h * (0.20 + 0.66 * f)
            m = (3, 1, 0, 0, 1, 0, 2, 3)[k]
            q = 0.92 + 0.12 * math.sin(k * 3 + i * 2)
            a.again("leaf%d" % m, (x + 0.012 * math.cos(g), y + 0.012 * math.sin(g), z), (0, 0, g), (q, q if (k + i) % 2 else -q, q))
        if i in (1, 3, 4):
            g = g0 + 1.3
            a.again("ear", (x + 0.015 * math.cos(g), y + 0.015 * math.sin(g), h * 0.46), rot4((0, 0, g)) @ rot4((0, 0.38, 0)))
    a.finish(tex=tex, cam=(1.0, -1.2, 0.1), split={"CornGold": ["tassel", "silk"]})


def Cob(tex):
    a = Zone("SM_Farm_DroopingCornCob", 32, FARM)
    A, B = Vector((0.145, 0, 0.065)), Vector((0.275, 0, -0.375))   # the cob hangs from A to its tip B
    d = (B - A).normalized()
    F = Matrix.Translation(A) @ axes(Vector((0, 1, 0)).cross(d), (0, 1, 0), d)
    with a.dens(1.0):
        a.tube([(-0.02, 0, -0.02), (0.05, 0, 0.065), (0.115, 0, 0.10), (0.150, 0, 0.055)], 0.013, "corn_stalk", segs=7, smooth_path=2)
        prof = [(0.0, 0.0), (0.040, 0.005), (0.058, 0.05), (0.064, 0.12), (0.062, 0.21), (0.054, 0.30), (0.040, 0.375), (0.022, 0.43), (0.0, 0.452)]
        n, t, rows, co = 14, bmesh.new(), [], {}
        for r, z in prof:
            row = []
            for k in range(n if r else 1):
                g = 2 * PI * k / n
                v = t.verts.new((r * math.cos(g), r * math.sin(g), z))
                co[v] = (z, max(r, 0.004) * math.cos(g), max(r, 0.004) * math.sin(g))
                row.append(v)
            rows.append(row)
        for P, Q in zip(rows, rows[1:]):
            for k in range(n):
                vs = list(dict.fromkeys((P[k % len(P)], P[(k + 1) % len(P)], Q[(k + 1) % len(Q)], Q[k % len(Q)])))
                if len(vs) > 2:
                    t.faces.new(vs).smooth = True
        with a.at(F.translation, F.to_3x3()), a.exact():
            a.add(t, "kernels", pc=lambda v: co[v])
        with a.at(F.translation, F.to_3x3()):
            for k in range(7):  # husk leaves, peeled back and curling away
                g, L, o = k * 2 * PI / 7 + 0.3, 0.30 + 0.05 * (k % 3), 0.7 + 0.3 * (k % 2)
                P = [Vector((r * math.cos(g), r * math.sin(g), z)) for r, z in ((0.012, -0.035), (0.052, 0.01), (0.074 + 0.012 * o, 0.10), (0.092 + 0.045 * o, 0.19), (0.115 + 0.085 * o, 0.235 + 0.04 * (1 - o) + 0.02 * (k % 3)))]
                a.leaf(P, lambda f: 0.085 * min(1.0, 0.5 + 2 * f) * (1 - f) ** 0.5 if f < 0.99 else 0.0, "husk", fold=-0.55, up=(math.cos(g), math.sin(g), 0), waves=0.06)
            a.blades([[(0, 0, 0.44), (0.012 * math.cos(q), 0.012 * math.sin(q), 0.475), (0.03 * math.cos(q), 0.03 * math.sin(q), 0.50 + 0.01 * math.sin(3 * q))] for q in (0, 1.1, 2.3, 3.4, 4.6, 5.5)], "silk", 0.005)
    a.finish(tex=tex, cam=(0.9, -1.2, 0.3), split={"CornGold": ["kernels", "silk"]})


def Weed(kind):
    def fn(tex):
        a = Zone("SM_Farm_Weed_" + kind, 33, FARM)
        leaf, stem, bud = "leaf_" + kind, "stem_" + kind, "bud_" + kind
        w = lambda W: (lambda f: (0.0, 0.55, 1.0, 0.72, 0.0)[round(f * 4)] * W)
        for j, (R, n) in enumerate(((0.235, 7), (0.175, 7), (0.10, 5))):
            with a.dens((0.8, 1.0, 1.4)[j]), a.part("fan%d" % j, (1.2, 0.5 * j, 0.3), keep=False):
                a.tube([(0, 0, 0), (0.45 * R, 0, 0.10 * R), (0.62 * R, 0, 0.10 * R)], 0.0032, stem, segs=3)
                for k in range(n):
                    g = (k - (n - 1) / 2) * (0.50 if n == 7 else 0.62)
                    L = R * (1.0 - 0.20 * abs(k - (n - 1) / 2))
                    c, s = math.cos(g), math.sin(g)
                    P = [Vector((0.62 * R + L * f * c, L * f * s, 0.10 * R + R * (0.16 * f - 0.42 * f * f))) for f in (0, 0.16, 0.45, 0.75, 1.0)]
                    a.leaf(P, w(0.30 * R * (0.8 if abs(g) > 1.2 else 1.0)), leaf, fold=0.35)
        a.limb((0, 0, -0.01), (0.015, 0.01, 0.80), 0.012, 0.006, stem, wob=0.012, n=4, segs=6)
        ARMS = [(0.16, 0.0, 0.30), (0.26, 2.2, 0.30), (0.36, 4.2, 0.26), (0.46, 1.0, 0.22), (0.55, 3.2, 0.17)]
        tops = []
        for z, g, L in ARMS:
            p, q = Vector((0.005, 0.005, z)), Vector((L * math.cos(g), L * math.sin(g), z + L * 0.62))
            a.tube([p, p.lerp(q, 0.5) + Vector((0, 0, -0.02)), q], 0.0055, stem, segs=4)
            tops.append((q, 0.75, g))
            a.again("fan1", p.lerp(q, 0.55) + Vector((0, 0, -0.01)), (0, 0.05, g + 1.2))
            a.again("fan1", p.lerp(q, 0.8), (0, 0.0, g - 1.1), (0.9, 0.9, 0.9))
        tops.append((Vector((0.015, 0.01, 0.78)), 1.15, 0.0))
        for k, (z, g) in enumerate(((0.10, 1.1), (0.20, 3.4), (0.30, 5.4), (0.42, 2.5), (0.52, 0.2), (0.62, 4.0), (0.68, 1.7))):
            s = 1.0 - 0.45 * z
            a.again("fan0", (0.005, 0.005, z), (0, -0.25 + 0.05 * k, g), (s, s if k % 2 else -s, s))
        for q, s, g in tops:
            with a.at(q, (0.12 * math.sin(g), 0.12 * math.cos(g), g)):
                for k, (r, z) in enumerate(((0.030, 0.0), (0.027, 0.038), (0.020, 0.074))):
                    a.lump(r * s, (0.006 * math.cos(k * 2.5), 0.006 * math.sin(k * 2.5), z * s), bud, (1, 1, 1.25), sub=0, smooth=True, rough=0.5)
            for k in range(3):
                a.again("fan2", q + Vector((0, 0, 0.015 * k * s)), (0, -0.55 - 0.12 * k, g + 2.1 * k + 0.5), (s, s, s))
        a.finish(tex=tex, cam=(1.0, -1.1, 0.45))
    return fn


if __name__ == "__main__":
    run(dict(Corn=(Corn, 1024), Cob=(Cob, 512), Weed_Green=(Weed("Green"), 512), Weed_Purple=(Weed("Purple"), 512), Weed_Gold=(Weed("Gold"), 512)))
