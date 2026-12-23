"""
G-98: the goods of the black market that had no model of their own: gold watch, pearl, rum, the bag no X-ray sees through, three bundles of dried weed
(one shape, three colours), ruby and volcano diamond (sisters of the ores of G-76). And four rocket parts gathered for the shop window: on the rocket
their pieces stand metres apart. They are the pieces of SM_RocketPart_01, 03, 07 and 12 (G-53) with their UVs, so they wear the materials they have.

  blender --background --factory-startup --python Tools/Blender/build_trade_goods_g98.py -- [names] [bake]      without bake: only pictures in Saved/TradeGoodsG98
SourceArt/Art/Props/Goods: SM_Goods_<Name>.fbx, Textures/T_Goods_<Name>_{BC,N,ORM}.png. Ruby and VolcanoDiamond have no textures but the vertex
colours of M_CaveOre (R = crystal, G = open to hollow, B = tone of the facet).

Each thing is built about half a metre big, the size the baked materials are made for, and shrinks to its real size at the export (last number of GOODS).
Front = -y here, +Y in Unreal. Origin = middle of the bottom.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_cave_ores_g76 as g76                                                                  # noqa: E402
import build_workzones_g35_kit as g35                                                              # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import exact, hard                                                         # noqa: E402
from build_workzones_g35_kit import COATS, layer                                                   # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Goods")
T, Rot = Matrix.Translation, Matrix.Rotation
FRONT = Rot(PI / 2, 4, "X")                                                                        # turned things: their axis looks to the front
NEAR = dict(edge=0.005, dust=0.0, streaks=0.0)


# ---- materials ------------------------------------------------------------------------------------------------------
def polar(N, z0, x0=0.0):
    """Distance and angle (0 = up, clockwise) round a point of the front"""
    p = N.xyz(N.pos)
    x, z = N.m("SUBTRACT", p[0], x0), N.m("SUBTRACT", p[2], z0)
    return N.m("SQRT", N.m("ADD", N.mul(x, x), N.mul(z, z))), N.m("ARCTAN2", x, z)


def line(N, v, at, half):
    """1 where v is nearer than half to at, with a soft border"""
    return N.ramp(N.m("ABSOLUTE", N.m("SUBTRACT", v, at)), half, half * 0.55)


def inside(N, v, lo, hi):
    return N.mul(N.m("GREATER_THAN", v, lo), N.m("LESS_THAN", v, hi))


def dashes(N, along, period, share=0.6):
    return N.m("LESS_THAN", N.m("FRACT", N.mul(along, 1.0 / period)), share)


def sheen(m, *colours):
    """Mother-of-pearl: soft clouds of colour"""
    for i, (c, k, s) in enumerate(colours):
        layer(m, c, lambda N, k=k, s=s, i=i: N.ramp(N.noise(N.n("ShaderNodeVectorMath", 0, {0: N.pos, 1: (i * 3.1, i * 1.7, 0.0)}, operation="ADD"), s, 2.0, 0.5, 1.2), 0.46, 0.66, k))


def twist(period, dark):
    """The strands of a cord, from pc = (along, round)"""
    def fn(m):
        def mask(N):
            x = N.xyz(N.pc)
            return N.ramp(N.m("SINE", N.m("ADD", N.mul(x[0], 2 * PI / period), N.mul(N.m("ARCTAN2", x[2], x[1]), 3.0))), -0.35, -1.0, 0.8)
        layer(m, dark, mask, depth=-0.003, keep=0.4)
    return fn


style("w_gold", kind="plain", a="#EDB23C", b="#CE8C22", under="#FFE397", wear=0.55, rough=0.27, metal=0.4, bump=0.03, grime=0.42, **NEAR)
style("w_gold_back", like="w_gold")
style("w_gold_rim", like="w_gold")
style("w_link", like="w_gold", grime=0.3)
style("w_dial", kind="plain", a="#F3EBD6", b="#EADFC3", under="#FFFFFF", wear=0.0, rough=0.24, bump=0.0, grime=0.10, **NEAR)
style("w_hand", kind="plain", a="#1D2B4F", b="#141E38", under="#5A74AC", wear=0.4, rough=0.25, metal=0.2, bump=0.0, grime=0.0, **NEAR)
style("s_out", kind="plain", a="#8B7F6C", b="#5B5146", under="#D8CCB2", wear=0.75, rough=0.86, bump=1.0, grime=0.55, **NEAR)
style("s_in", kind="plain", a="#EFE8E6", b="#E3DADC", under="#FFFFFF", wear=0.1, rough=0.22, bump=0.05, grime=0.04, **NEAR)
style("s_flesh", kind="plain", a="#D9AFA0", b="#C08E86", under="#F2D6C8", wear=0.2, rough=0.30, bump=0.15, grime=0.30, **NEAR)
style("s_pearl", kind="plain", a="#FBF5EE", b="#F5ECE6", under="#FFFFFF", wear=0.0, rough=0.13, bump=0.0, grime=0.0, **NEAR)
style("r_glass", kind="plain", a="#2C3319", b="#232A14", under="#76804A", wear=0.35, rough=0.10, bump=0.05, grime=0.2, **NEAR)
style("r_cork", kind="plain", a="#C79A66", b="#A37847", under="#E2C091", wear=0.4, rough=0.9, bump=0.6, grime=0.3, **NEAR)
style("r_paper", kind="plain", a="#D9C495", b="#C2A871", under="#EBDDB8", wear=0.5, rough=0.92, bump=0.25, grime=0.3, **NEAR)
style("g_twine", kind="plain", a="#C6A468", b="#A17F48", under="#E0C792", wear=0.3, rough=0.92, bump=0.4, grime=0.45, **NEAR)
style("x_canvas", kind="plain", a="#66684C", b="#4E5039", under="#85866A", wear=0.2, rough=0.93, bump=0.25, grime=0.5, **NEAR)
style("x_leather", like="leather_black", a="#6B3A20", b="#4B2714", under="#B07843", wear=0.6, rough=0.50, bump=0.35, grime=0.45, **NEAR)
style("x_flap", like="x_leather")
style("x_lead", kind="plain", a="#8A9199", b="#6C737B", under="#C4CBD1", wear=0.55, rough=0.42, metal=0.35, bump=0.5, grime=0.35, **NEAR)
style("x_steel", kind="plain", a="#A9AEB0", b="#878D90", under="#E6EAEB", wear=0.6, rough=0.32, metal=0.4, bump=0.08, grime=0.4, **NEAR)
DZ = 0.20                                                                                          # the middle of the watch's dial


def _dial(m):
    layer(m, "#D8C9A3", lambda N: N.mul(N.ramp(N.m("SINE", N.mul(polar(N, DZ)[1], 60.0)), -0.2, 0.9, 0.55), N.ramp(polar(N, DZ)[0], 0.092, 0.088)), depth=-0.0008)
    for r, w in ((0.153, 0.0016), (0.138, 0.0012), (0.093, 0.0012)):
        layer(m, "#3A2A1C", lambda N, r=r, w=w: line(N, polar(N, DZ)[0], r, w))
    layer(m, "#3A2A1C", lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(polar(N, DZ)[1], 30.0))), 0.26, 0.14), inside(N, polar(N, DZ)[0], 0.138, 0.153)))
    small = lambda N: polar(N, DZ - 0.068)
    layer(m, "#F6EFDD", lambda N: N.m("LESS_THAN", small(N)[0], 0.040), depth=-0.002)
    for r in (0.040, 0.030):
        layer(m, "#3A2A1C", lambda N, r=r: line(N, small(N)[0], r, 0.0012))
    layer(m, "#3A2A1C", lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(small(N)[1], 6.0))), 0.22, 0.12), inside(N, small(N)[0], 0.030, 0.040)))


def _back(m):
    """Engine turning: a rose of fine waves inside two rings"""
    def rose(N):
        r, g = polar(N, DZ)
        a = N.m("SINE", N.m("ADD", N.mul(g, 24.0), N.mul(N.m("SINE", N.mul(r, 90.0)), 1.6)))
        return N.mul(N.ramp(a, 0.1, 0.8, 0.8), N.ramp(r, 0.112, 0.109))
    layer(m, "#8A5714", rose, depth=-0.002, keep=0.3)
    for r in (0.118, 0.128):
        layer(m, "#8A5714", lambda N, r=r: line(N, polar(N, DZ)[0], r, 0.0025), depth=-0.002)


def _nacre_out(m):
    from_hinge = lambda N: N.m("ADD", N.xyz(N.pc)[0], N.mul(N.noise(N.pos, 9.0), 0.05))
    layer(m, "#CDBFA3", lambda N: N.ramp(N.m("FRACT", N.mul(from_hinge(N), 21.0)), 0.55, 0.98, 0.75), depth=0.004, keep=0.35)
    layer(m, "#6A4A5C", lambda N: N.ramp(N.noise(N.vec(N.pc, (1.5, 9.0, 0.0)), 2.0, 4.0), 0.56, 0.68, 0.55), keep=0.6)
    layer(m, "#5F6B3C", lambda N: N.ramp(N.noise(N.pos, 11.0, 7.0, 0.7), 0.58, 0.66, 0.6), keep=0.6)


def _glass(m):
    z = lambda N: N.m("ADD", N.xyz(N.pos)[2], N.mul(N.xyz(N.pos)[0], 0.05))                        # the rum stands a little askew
    layer(m, "#7A2C08", lambda N: N.ramp(z(N), 0.2495, 0.2475), keep=0.15)                         # rum
    layer(m, "#C9701C", lambda N: N.mul(N.ramp(z(N), 0.17, 0.035, 0.85), N.ramp(N.noise(N.vec(N.pos, (1.0, 1.0, 0.45)), 11.0, 2.0), 0.30, 0.66)))
    layer(m, "#B8621A", lambda N: N.mul(N.ramp(z(N), 0.205, 0.2475, 0.75), N.m("LESS_THAN", z(N), 0.2475)))
    layer(m, "#F2B45A", lambda N: line(N, z(N), 0.2495, 0.0032))                                   # the edge of the liquid catches the light
    layer(m, "#141A0C", lambda N: line(N, z(N), 0.2555, 0.0035), keep=0.2)
    layer(m, "#1C1206", lambda N: N.ramp(z(N), 0.020, 0.008, 0.85))                                # thick bottom
    layer(m, "#E6B870", lambda N: N.ramp(N.cells(N.pos, 34.0), 0.085, 0.055, 0.7))                 # bubbles in the glass


def _paper(m):
    side = lambda N: N.m("MAXIMUM", N.m("SUBTRACT", N.m("ABSOLUTE", N.xyz(N.pc)[0]), 0.102), N.m("SUBTRACT", N.m("ABSOLUTE", N.xyz(N.pc)[1]), 0.062))
    for d, w in ((-0.011, 0.0018), (-0.017, 0.0009)):                                              # an empty printed frame
        layer(m, "#6B3A1E", lambda N, d=d, w=w: N.mul(line(N, side(N), d, w), N.ramp(N.noise(N.pos, 40.0), 0.30, 0.45)))
    layer(m, "#8E6A3A", lambda N: N.ramp(N.m("ADD", side(N), N.mul(N.noise(N.pos, 16.0, 6.0), 0.03)), 0.002, 0.018, 0.75))
    layer(m, "#A5814A", lambda N: N.mul(line(N, polar(N, 0.100, 0.046)[0], 0.034, 0.0035), N.ramp(N.noise(N.pos, 14.0), 0.46, 0.60, 0.8)), keep=0.5)      # where a wet glass stood


def _stitched(half, thread="#CDB07A", hole=0.0070):
    """Two rows of stitches along a strip, from pc = (along, across)"""
    def fn(m):
        rim = lambda N: N.m("ABSOLUTE", N.xyz(N.pc)[1])
        layer(m, "#3A2010", lambda N: line(N, rim(N), half - hole, 0.0026), depth=-0.003, keep=0.5)
        layer(m, thread, lambda N: N.mul(line(N, rim(N), half - hole, 0.0017), dashes(N, N.xyz(N.pc)[0], 0.0125, 0.66)), depth=0.003)
    return fn


def _weave(m):
    def cloth(N):
        x = N.xyz(N.pos)
        return N.ramp(N.mul(N.m("SINE", N.mul(N.m("ADD", x[0], x[1]), 900.0)), N.m("SINE", N.mul(x[2], 900.0))), 0.0, 0.7, 0.6)
    layer(m, "#77785A", cloth, depth=0.0012, keep=0.6)
    for x0 in (0.176, 0.184):                                                                      # double seams beside the corners
        at = lambda N, x0=x0: N.m("ABSOLUTE", N.xyz(N.pos)[0])
        layer(m, "#2A2A1E", lambda N, x0=x0: line(N, at(N), x0, 0.0030), depth=-0.003, keep=0.4)
        layer(m, "#C9B27C", lambda N, x0=x0: N.mul(line(N, at(N), x0, 0.0020), dashes(N, N.xyz(N.pos)[2], 0.013)), depth=0.002)


FLAP_W, FLAP_L = 0.385, 0.345                                                                      # the flap laid flat


def _flap(m):
    def rim(N):
        x = N.xyz(N.pc)
        return N.m("MINIMUM", N.m("SUBTRACT", FLAP_W / 2, N.m("ABSOLUTE", x[0])), N.m("SUBTRACT", FLAP_L, x[1]))
    along = lambda N: N.m("ADD", N.xyz(N.pc)[0], N.xyz(N.pc)[1])
    for d in (0.013, 0.024):
        layer(m, "#3A2010", lambda N, d=d: line(N, rim(N), d, 0.0026), depth=-0.003, keep=0.5)
        layer(m, "#CDB07A", lambda N, d=d: N.mul(line(N, rim(N), d, 0.0017), dashes(N, along(N), 0.0125, 0.66)), depth=0.003)


COATS.update({
    "w_dial": _dial, "w_gold_back": _back,
    "w_gold_rim": lambda m: layer(m, "#7A4A10", lambda N: N.ramp(N.m("SINE", N.mul(polar(N, DZ)[1], 84.0)), 0.0, 0.8, 0.8), depth=-0.004),
    "s_out": _nacre_out, "s_in": lambda m: sheen(m, ("#F0B4C8", 0.70, 6.0), ("#B2E4DA", 0.60, 7.0), ("#C6BAF2", 0.60, 6.5), ("#FBE6B4", 0.55, 9.0)),
    "s_flesh": lambda m: layer(m, "#5C4148", lambda N: N.ramp(N.xyz(N.pc)[1], 0.55, 0.95, 0.85), keep=0.3),
    "s_pearl": lambda m: sheen(m, ("#FFC4D2", 0.65, 5.0), ("#C2DBFA", 0.6, 5.5), ("#FFE2B0", 0.5, 6.0)),
    "r_glass": _glass, "r_paper": _paper, "g_twine": twist(0.0125, "#7A5A30"),
    "r_cork": lambda m: layer(m, "#5E3D1E", lambda N: N.ramp(N.cells(N.vec(N.pos, (1.0, 1.0, 2.2)), 60.0), 0.24, 0.16, 0.8), depth=-0.003),
    "x_canvas": _weave, "x_flap": _flap, "x_leather": _stitched(0.0205),
    "x_lead": lambda m: layer(m, "#596068", lambda N: N.ramp(N.cells(N.pos, 26.0), 0.36, 0.52, 0.45), depth=-0.003, keep=0.4),
})
for n_, leaf, leaf2, bud, bud2, tip, hair in (("Green", "#5E7F3C", "#44602E", "#93AC4E", "#6D8A3A", "#D3D794", "#D9822B"),
                                              ("Purple", "#614C78", "#443558", "#8E5BAE", "#5F3A80", "#D7A9E6", "#E39A4A"),
                                              ("Gold", "#9A8836", "#75682A", "#E0AC3C", "#B27F24", "#FFE49A", "#C4541C")):
    style("b_leaf_" + n_, kind="plain", a=leaf, b=leaf2, under=bud, wear=0.3, rough=0.75, bump=0.3, grime=0.35, **NEAR)
    style("b_bud_" + n_, kind="plain", a=bud, b=bud2, under=tip, wear=0.35, rough=0.8, bump=0.6, grime=0.65, **NEAR)
    style("b_hair_" + n_, kind="plain", a=hair, b=hair, under=tip, wear=0.0, rough=0.8, bump=0.0, grime=0.0, **NEAR)
    style("b_stem_" + n_, kind="wood", a="#8E8A52", b="#66683A" if n_ != "Purple" else "#6A4C62", under="#B9B27A", wear=0.4, rough=0.85, bump=0.4, grime=0.4, **NEAR)
    COATS["b_leaf_" + n_] = lambda m, c=tip: layer(m, c, lambda N: line(N, N.xyz(N.pc)[1], 0.0, 0.0012), keep=0.6)
    COATS["b_bud_" + n_] = lambda m, c=tip, d=bud2: (layer(m, d, lambda N: N.ramp(N.xyz(N.pc)[2], 0.45, 0.0, 0.7), keep=0.5), layer(m, c, lambda N: N.ramp(N.xyz(N.pc)[2], 0.45, 1.0, 0.45), keep=0.4), layer(m, d, lambda N: N.ramp(N.noise(N.pos, 62.0, 3.0), 0.50, 0.62, 0.6), depth=-0.003, keep=0.4),
                                                     layer(m, c, lambda N: N.ramp(N.cells(N.pos, 95.0), 0.30, 0.18, 0.8), depth=0.002))       # lighter to the top of each lump; crystals


# ---- shapes ---------------------------------------------------------------------------------------------------------
class Thing(tk.Tool):
    def __init__(self, name):
        kit.Asset.__init__(self, "SM_Goods_" + name, 98)
        self.glow, self.spin, self.lit = self.bm.faces.layers.int.new("glow"), None, False

    def rivet(self, p, n, mat="x_lead", r=0.006):
        self.lathe([(r, -0.0015), (r * 0.84, r * 0.42), (0, r * 0.62)], p, mat, Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4(), segs=8)

    def grid(self, rows, mat, pc, loop=False, to=None, crease=0.87):
        """A smooth skin over rows of points (one point = a tip); pc(i, k): what the paint needs to know of a point. Edges over crease (radians) stay hard.
        to(point): the way an open skin looks (else it is guessed)"""
        t, co = bmesh.new(), {}
        if to:
            t.faces.layers.int.new("sharp")                                                        # Tool.add leaves the sides of such pieces as they are
        V = [[t.verts.new(p) for p in r] for r in rows]
        for i, r in enumerate(V):
            for k, v in enumerate(r):
                co[v] = pc(i, k)
        n = max(map(len, V))
        for A, B in zip(V, V[1:]):
            for k in range(n if loop else n - 1):
                j = (k + 1) % n
                q = list(dict.fromkeys((A[min(k, len(A) - 1)], A[min(j, len(A) - 1)], B[min(j, len(B) - 1)], B[min(k, len(B) - 1)])))
                if len(q) > 2:
                    t.faces.new(q).smooth = True
        t.normal_update()
        if to and sum(f.normal.dot(to(f.calc_center_median())) * f.calc_area() for f in t.faces) < 0:
            for f in t.faces:
                f.normal_flip()
        with exact(self), hard(self, crease):
            self.add(t, mat, pc=lambda v: co[v])

    def strip(self, pts, up, wide, thick, mat, tip=0.0):
        """A strap along pts; up(point) = the way its good side looks; tip: how much of its last piece runs to a point"""
        P, rows, run, runs = [Vector(p) for p in pts], [], 0.0, []
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            s = d.cross(Vector(up(p))).normalized()
            n, w = s.cross(d), wide / 2 * (tip if tip and i == len(P) - 1 else 1.0)
            run += (p - P[i - 1]).length if i else 0.0
            runs.append(run)
            rows.append([p + s * w * a + n * thick * b for a, b in ((-1, 0), (-1, 0.65), (-0.88, 1), (0.88, 1), (1, 0.65), (1, 0))])
        ends = [[rows[0][0].lerp(rows[0][-1], 0.5)]] + rows + [[rows[-1][0].lerp(rows[-1][-1], 0.5)]]
        runs = [0.0] + runs + [run]
        self.grid(ends, mat, lambda i, k: (runs[i], (-1, -1, -0.88, 0.88, 1, 1)[k] * wide / 2, 0.0), loop=True)

    def blade(self, base, d, up, length, wide, mat, droop=0.4, fold=0.3, rows=4):
        """A leaf of one skin (the material shows both sides)"""
        d, up = Vector(d).normalized(), Vector(up)
        s = d.cross(up).normalized()
        p, out = Vector(base), []
        for i in range(rows + 1):
            f = i / rows
            w = wide * ((0.35 if rows > 1 else 1.0) if i == 0 else sin(PI * f ** 0.8) ** 0.8 if i < rows else 0.0)
            n = s.cross(d).normalized()
            out.append([p - s * w / 2 + n * w * fold, p.copy(), p + s * w / 2 + n * w * fold] if w else [p.copy()])
            d = (d - n * droop / rows).normalized()
            p = p + d * length / rows
        self.grid(out, mat, lambda i, k: (length * i / rows, (k - 1) * wide / 2 if i < rows else 0.0, 0.0))

    def finish_goods(self, scale, tex, bake):
        ob = self.done(tex=tex, samples=24, bake=bake)
        lo, hi = (Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max))
        if bake:
            real = ob.copy()
            real.data = ob.data.copy()
            bpy.context.scene.collection.objects.link(real)
            real.data.transform(Matrix.Scale(scale, 4) @ T(Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))))
            export(real, self.name)
            bpy.data.objects.remove(real)
        look(self.name, lo, hi)


# ---- the things -----------------------------------------------------------------------------------------------------
def GoldWatch():
    a = Thing("GoldWatch")
    c = T((0, 0, DZ)) @ FRONT
    with hard(a, 0.6):
        a.lathe([(0, -0.050), (0.075, -0.049), (0.134, -0.043)], c.translation, "w_gold_back", FRONT, segs=36)
        a.lathe([(0.134, -0.043), (0.140, -0.047), (0.150, -0.045), (0.170, -0.033), (0.181, -0.018)], c.translation, "w_gold", FRONT, segs=36)
        a.lathe([(0.181, -0.018), (0.188, -0.014), (0.188, 0.012), (0.181, 0.016)], c.translation, "w_gold_rim", FRONT, segs=36)
        a.lathe([(0.181, 0.016), (0.193, 0.021), (0.194, 0.030), (0.185, 0.041), (0.173, 0.043), (0.166, 0.035), (0.163, 0.022)], c.translation, "w_gold", FRONT, segs=36)
    with a.fine(1.9):
        a.lathe([(0.166, 0.023), (0, 0.0235)], c.translation, "w_dial", FRONT, segs=36)
    for k in range(12):                                                                            # gold markers, longer at 12, 3 and 9; the small dial has the place of the 6
        if k != 6:
            big = k % 3 == 0
            with a.moved(T((0, 0, DZ)) @ Rot(PI * k / 6, 4, "Y")):
                a.plate([(-0.0055 if big else -0.0035, 0.100), (0.0055 if big else 0.0035, 0.100), (0.0075 if big else 0.0045, 0.134), (-0.0075 if big else -0.0045, 0.134)], -0.0305, -0.022, "w_gold", bevel=0.0)
    leaf = lambda L, w: [(-w * 0.35, -0.022), (w * 0.35, -0.022), (w * 0.3, L * 0.35), (w, L * 0.62), (w * 0.45, L * 0.80), (0, L), (-w * 0.45, L * 0.80), (-w, L * 0.62), (-w * 0.3, L * 0.35)]
    for g, L, w, y in ((-1.02, 0.088, 0.0115, -0.033), (1.08, 0.130, 0.0095, -0.037)):              # ten past ten
        with a.moved(T((0, 0, DZ)) @ Rot(g, 4, "Y")):
            a.plate(leaf(L, w), y - 0.003, y, "w_hand", bevel=0.0)
    with a.moved(T((0, 0, DZ - 0.068)) @ Rot(2.4, 4, "Y")):
        a.plate([(-0.0022, -0.012), (0.0022, -0.012), (0.0010, 0.034), (-0.0010, 0.034)], -0.029, -0.027, "w_hand", bevel=0.0)
    a.lathe([(0.0105, 0.030), (0.0105, 0.041), (0.006, 0.044), (0, 0.0445)], c.translation, "w_gold", FRONT, segs=12)
    # neck, crown with its ribs, bow
    a.lathe([(0.030, 0.378), (0.022, 0.392), (0.019, 0.402), (0.027, 0.406), (0.027, 0.412), (0.016, 0.415)], (0, 0, 0), "w_gold", segs=18)
    ribs = lambda r, d: [Vector(((r - (d if k % 2 else 0)) * cos(PI * k / 14), (r - (d if k % 2 else 0)) * sin(PI * k / 14), 0)) for k in range(28)]
    a.loft([[p + Vector((0, 0, z)) for p in ribs(r, d)] for z, r, d in ((0.415, 0.026, 0.001), (0.420, 0.034, 0.005), (0.446, 0.035, 0.005), (0.455, 0.028, 0.002), (0.459, 0.012, 0.0))], "w_gold", angle=0.9)
    ring = [Vector((0.057 * sin(g), 0, 0.436 + 0.060 * cos(g))) for g in (PI * 0.80 * (k / 8 - 1) for k in range(17))]
    a.tube(ring, 0.0085, "w_gold", segs=7)
    # chain: from the bow over the shoulder of the watch to the ground, once round its foot, a bar at the end
    path = [(0.035, 0.0, 0.484), (0.090, 0.012, 0.500), (0.165, 0.012, 0.440), (0.225, 0.004, 0.330), (0.246, -0.006, 0.200), (0.252, -0.030, 0.085), (0.238, -0.080, 0.022), (0.165, -0.130, 0.012), (0.070, -0.135, 0.012), (-0.020, -0.120, 0.012), (-0.105, -0.140, 0.012)]
    P = [Vector(path[0])]                                                                          # the same way between all links
    fine = [Vector(p) for p in _curve(path, 24)]
    for p in fine:
        if (p - P[-1]).length >= 0.050:
            P.append(p)
    for i, (p, q) in enumerate(zip(P, P[1:])):
        d, m = (q - p).normalized(), (p + q) / 2
        side = d.cross(Vector((0, 1, 0.01))).normalized()
        if i % 2:
            side = d.cross(side)
        if m.z < 0.03:                                                                             # on the ground: links lie flat or lean, none sinks in
            side = d.cross(Vector((0, 0, 1))).normalized() if i % 2 else (d.cross(Vector((0, 0, 1))) + Vector((0, 0, 0.8))).normalized()
            m = m + Vector((0, 0, 0.0 if i % 2 else 0.006))
        a.tube([m + d * 0.0265 * cos(g) * (1.0 + 0.12 * abs(sin(g))) + side * 0.0185 * sin(g) for g in (2 * PI * k / 9 for k in range(9))], 0.0082, "w_link", segs=5, closed=True)
    e = P[-1]
    a.tube([e + Vector((-0.012, -0.045, 0)), e + Vector((-0.012, 0.045, 0))], 0.0095, "w_gold", segs=8)
    for s in (-1, 1):
        a.sphere(0.0145, e + Vector((-0.012, 0.048 * s, 0.002)), "w_gold", u=9, v=6)
    return a


def _curve(path, n):
    P, out = [Vector(p) for p in path], []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        out += [0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3) for u in (k / n for k in range(n))]
    return out + [P[-1]]


def Pearl():
    a = Thing("Pearl")
    NU, NV = 46, 6

    def half(deep, thick, seed, m):
        """One shell, its mouth up, the hinge at +y; m puts it in its place"""
        rim = []
        for k in range(NU):
            g = 2 * PI * k / NU
            back = max(0.0, sin(g)) ** 3                                                           # narrow at the hinge
            r = 0.205 * (1 - 0.10 * back) * (1 + 0.030 * sin(7 * g + seed) + 0.05 * noise.noise(Vector((cos(g) * 1.4, sin(g) * 1.4, seed))))
            rim.append((g, r * (1 - 0.32 * back * abs(cos(g))), 0.016 * sin(7 * g + seed + 0.6) * (1 - back) + 0.010 * noise.noise(Vector((cos(g) * 3, sin(g) * 3, seed)))))
        In, Out, far = [], [], {}
        for j in range(NV + 1):
            q = (j / NV) ** 0.85
            ri, ro = [], []
            for k, (g, r, w) in enumerate(rim):
                x, y = r * q * cos(g), r * q * sin(g) * 1.04
                z = -deep * (1 - q ** 2.3) + w * q ** 4
                h = Vector((x, y - 0.20)).length                                                   # from the hinge: the shell grew in steps
                step = 0.010 * ((h * 13 + 0.5 * noise.noise(Vector((x * 9, y * 9, seed)))) % 1.0)
                ri.append(m @ Vector((x * 0.985, y * 0.985, z)))
                ro.append(m @ Vector((x * 1.02, y * 1.02, z - thick * (1 - 0.72 * q ** 3) - (step if 0 < j < NV else 0.0))))
                far[(j, k)] = (h, math.atan2(x, 0.24 - y), 0.0)
            In.append(ri if j else ri[:1])
            Out.append(ro if j else ro[:1])
        mouth = m.to_3x3() @ Vector((0, 0, 1))
        a.grid(In, "s_in", lambda j, k: far[(j, k)], loop=True, to=lambda p: mouth)
        a.grid(Out, "s_out", lambda j, k: far[(j, k)], loop=True, to=lambda p: -mouth)
        a.grid([In[-1], Out[-1]], "s_out", lambda j, k: far[(NV, k)], loop=True, to=lambda p: p - m.translation)

    low = T((0, 0, 0.085)) @ Rot(0.16, 4, "X")
    hinge = low @ T((0, 0.196, 0.004))
    half(0.062, 0.024, 1.0, low)
    half(0.050, 0.022, 4.0, hinge @ Rot(-1.32, 4, "X") @ T((0, -0.196, 0.0)) @ Matrix.Diagonal((1.03, 1.03, -1, 1)))
    # the soft body: a frilled hem round the pearl
    rows = []
    for j, (r, z) in enumerate(((0.060, -0.048), (0.108, -0.034), (0.140, -0.010), (0.153, 0.001), (0.163, -0.006), (0.165, -0.022))):
        k_ = (0.0, 0.4, 1.0, 1.2, 1.2, 1.0)[j]
        rows.append([low @ Vector(((r + 0.006 * k_ * sin(8 * g + 1)) * cos(g), (r + 0.006 * k_ * sin(8 * g + 1)) * sin(g) + 0.005, z + 0.005 * k_ * (sin(8 * g + 2.4) + 0.6 * sin(5 * g)))) for g in (2 * PI * k / 40 for k in range(40))])
    a.grid(rows, "s_flesh", lambda j, k: (0.02 * k, (0.0, 0.2, 0.5, 0.75, 0.95, 1.0)[j], 0.0), loop=True, to=lambda p: low.to_3x3() @ Vector((0, 0, 1)), crease=3.0)
    with a.fine(1.3):
        a.sphere(0.094, low @ Vector((0, -0.012, 0.046)), "s_pearl", u=26, v=15)
    for g, r, s in ((-0.9, 0.17, 1.0), (-0.62, 0.185, 0.7), (-2.35, 0.17, 0.85)):                  # barnacles
        p = low @ Vector((r * cos(g), r * sin(g), -0.052))
        n = Vector((cos(g), sin(g), -0.35)).normalized()
        a.lathe([(0.024 * s, -0.012 * s), (0.017 * s, 0.012 * s), (0.011 * s, 0.021 * s), (0.008 * s, 0.018 * s), (0.005 * s, 0.006 * s), (0, 0.004 * s)], p, "s_out", Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4(), segs=9)
    return a


def Rum():
    a = Thing("Rum")
    with a.fine(1.15):
        a.lathe([(0, 0.014), (0.060, 0.010), (0.092, 0.000), (0.108, 0.006), (0.116, 0.022), (0.119, 0.060), (0.121, 0.120), (0.122, 0.180), (0.119, 0.220), (0.109, 0.254), (0.090, 0.283), (0.066, 0.304), (0.049, 0.320),
                 (0.041, 0.342), (0.038, 0.380), (0.036, 0.410)], (0, 0, 0), "r_glass", segs=34)
    with hard(a, 0.7):
        a.lathe([(0.035, 0.408), (0.046, 0.411), (0.050, 0.420), (0.049, 0.431), (0.042, 0.437), (0.044, 0.442), (0.042, 0.450), (0.034, 0.452), (0.028, 0.447), (0.027, 0.430)], (0, 0, 0), "r_glass", segs=26)
        a.lathe([(0.0268, 0.0), (0.0290, 0.032), (0.0320, 0.058), (0.0290, 0.063), (0, 0.065)], (0, 0, 0.430), "r_cork", Rot(0.05, 4, "Y"), segs=16)
    neck = tk.Shaft([(0.325, 0.0465, 0.0465), (0.345, 0.0405, 0.0405), (0.380, 0.038, 0.038), (0.410, 0.036, 0.036)], square=2.0)
    a.cord(neck, 0.338, 0.392, 0.0058, "g_twine", segs=14, sides=6, start=-PI / 2)
    for g, z, r in ((0.0, 0.366, 0.0125), (0.9, 0.360, 0.0105)):                                   # knot and its two ends
        a.sphere(r, (0.010 * sin(g * 5), -0.049, z), "g_twine", scale=(1.25, 0.8, 0.9), u=10, v=7)
    for pts in ([(0.004, -0.052, 0.364), (0.020, -0.062, 0.350), (0.034, -0.082, 0.318), (0.040, -0.106, 0.285), (0.046, -0.121, 0.240)], [(-0.004, -0.052, 0.362), (-0.018, -0.060, 0.345), (-0.026, -0.077, 0.318), (-0.036, -0.100, 0.292)]):
        a.tube(pts, 0.0056, "g_twine", segs=6, smooth_path=2)
        e, d = Vector(pts[-1]), (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        a.sphere(0.0085, e, "g_twine", scale=(1, 1, 0.9), u=8, v=5)
        for k in range(5):                                                                         # frayed end
            q = d + Vector((0.35 * cos(k * 1.26), 0.10 * sin(k * 1.26), 0.25 * sin(k * 1.26)))
            a.tube([e, e + q.normalized() * 0.026], 0.0016, "g_twine", segs=3)
    # an old label without a word on it, its corners coming off
    W, H, nx, ny = 0.204, 0.124, 14, 6

    def paper(i, j, lift):
        u, v = i / nx * 2 - 1, j / ny * 2 - 1
        z = 0.118 + v * H / 2 + 0.002 * sin(7 * u) * abs(v)
        r = 0.1222 + lift + (0.020 if u > 0 and v > 0 else 0.012) * max(0.0, abs(u * v) - 0.45) ** 1.5 * 2.4
        g = u * W / 2 / 0.122
        return Vector((r * sin(g), -r * cos(g), z - (0.012 * max(0.0, abs(u * v) - 0.5) if v > 0 else 0)))
    pc = lambda j, i: ((i / nx * 2 - 1) * W / 2, (j / ny * 2 - 1) * H / 2, 0.0)
    with a.fine(1.4):
        a.grid([[paper(i, j, 0.0042) for i in range(nx + 1)] for j in range(ny + 1)], "r_paper", pc, to=lambda p: Vector((p.x, p.y, 0)))
    with a.fine(0.5):
        a.grid([[paper(nx - i, j, 0.0028) for i in range(nx + 1)] for j in range(ny + 1)], "r_paper", lambda j, i: pc(j, nx - i), to=lambda p: Vector((-p.x, -p.y, 0)))
    return a


def XRayBag():
    a = Thing("XRayBag")
    rows = [(0.0, 0.196, 0.064), (0.012, 0.207, 0.074), (0.10, 0.212, 0.083), (0.20, 0.208, 0.080), (0.27, 0.200, 0.068), (0.296, 0.190, 0.054)]
    body = tk.Shaft(rows, square=6.0)
    ang = [2 * PI * (k + 0.5) / 28 for k in range(28)]
    a.loft([[body.at(z, g) for g in ang] for z, *_ in rows], "x_canvas", angle=0.8)
    # flap: from the back over the top down the front; below it a lead sheet that stands out all round
    path = _curve([(0, 0.060, 0.270), (0, 0.054, 0.300), (0, 0.000, 0.312), (0, -0.056, 0.302), (0, -0.090, 0.262), (0, -0.099, 0.200), (0, -0.101, 0.150), (0, -0.097, 0.088)], 2)
    run = [0.0]
    for p, q in zip(path, path[1:]):
        run.append(run[-1] + (q - p).length)

    def sheet(out, grow, cut, mat, nx=10):
        """grow: wider and longer than the flap; cut: how round its corners are"""
        def point(i, k, w):
            f, u = run[i] / run[-1], k / nx * 2 - 1
            end = max(0.0, run[i] - (run[-1] - cut)) / cut                                         # the corners below are round
            half_ = (FLAP_W / 2 + grow) - cut * (1 - math.sqrt(max(0.0, 1 - end * end)))
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            n = Vector((0, d.z, -d.y))
            n = -n if n.dot(path[i] - Vector((0, 0, 0.17))) < 0 else n
            p = path[i] + d * grow * (f ** 6) + n * (out + w)
            return Vector((u * half_, p.y - 0.004 * (1 - u * u) * f, p.z)), half_
        for w, way in ((0.0055, 1), (0.0, -1))[:1 if mat == "x_flap" else 2]:                       # nobody sees the leather's other side: lead lies on it
            G = [[point(i, k, w)[0] for k in range(nx + 1)] for i in range(len(path))]
            H = [point(i, 0, w)[1] for i in range(len(path))]
            a.grid(G, mat, lambda i, k: ((k / nx * 2 - 1) * H[i] * FLAP_W / 2 / (FLAP_W / 2 + grow), run[i] * FLAP_L / run[-1], 0.0), to=lambda p, way=way: Vector((0, p.y, p.z - 0.17)) * way)
        E = lambda w: [point(i, 0, w)[0] for i in range(len(path))] + [point(len(path) - 1, k, w)[0] for k in range(1, nx + 1)] + [point(i, nx, w)[0] for i in range(len(path) - 2, -1, -1)]
        a.grid([E(0.0055), E(0.0)], mat, lambda i, k: (0.0, 0.02, 0.0))
    sheet(0.0005, 0.011, 0.055, "x_lead")
    with a.fine(1.2):
        sheet(0.0065, 0.0, 0.050, "x_flap")
    # lead plate, riveted on, two pressed ribs
    front = -0.1155
    with a.moved(T((0, front, 0.186)) @ Rot(0.02, 4, "X")):
        w, h, c = 0.076, 0.052, 0.014
        a.plate([(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)], -0.006, 0.003, "x_steel", bevel=0.0025)
        for z in (-0.016, 0.016):
            a.box((0.100, 0.010, 0.013), (0, -0.006, z), "x_steel", bevel=0.004)
        for x, z in ((-0.063, -0.039), (0, -0.041), (0.063, -0.039), (-0.063, 0.039), (0, 0.041), (0.063, 0.039)):
            a.rivet((x, -0.006, z), (0, -1, 0), "x_lead", r=0.0068)
    # two straps with buckles
    for s in (-1, 1):
        x = 0.128 * s
        top = [Vector((x, p.y, p.z)) for p in path]
        mid = Vector((0, 0, 0.17))
        lift = [p + Vector((0, p.y, (p.z - 0.17) * 0.9)).normalized() * 0.0125 for p in top]
        a.strip(lift[1:] + [Vector((x, -0.1105, 0.062)), Vector((x, -0.1035, 0.040))], lambda p: Vector((0, p.y, 0.9 * (p.z - 0.17) if p.z > 0.25 else 0)), 0.041, 0.006, "x_leather", tip=0.45)
        q = T((x, -0.121, 0.120))
        a.tube([q @ Vector((u * 0.030, -0.002 * abs(u), v * 0.023)) for u, v in ((-1, -0.7), (-0.7, -1), (0.7, -1), (1, -0.7), (1, 0.7), (0.7, 1), (-0.7, 1), (-1, 0.7))], 0.0048, "x_steel", segs=6, closed=True)
        a.tube([q @ Vector((0, -0.002, 0.024)), q @ Vector((0, -0.006, 0.0)), q @ Vector((0, -0.006, -0.027))], 0.0036, "x_steel", segs=5)
        a.strip([q @ Vector((-0.026, 0.001, -0.040)), q @ Vector((-0.024, -0.005, -0.040)), q @ Vector((0.024, -0.005, -0.040)), q @ Vector((0.026, 0.001, -0.040))], lambda p, x=x: Vector(((p.x - x) * 14, -0.3, 0)), 0.014, 0.003, "x_leather")
        a.rivet((x, -0.1185, 0.262 - 0.020), (0, -1, 0.15), "x_steel", r=0.0062)
    # corner caps of steel, each with three rivets
    for s, f in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        g0 = math.atan2(f * 0.60, s * 0.60)
        G = [g0 + 0.62 * (k / 6 - 0.5) * 2 for k in range(7)]
        cap = [[body.at(z, g, o) for g in G] for z, o in ((-0.001, -0.030), (-0.003, 0.002), (0.012, 0.0045), (0.050 , 0.0045), (0.052, 0.0))]
        for r in cap[3:]:
            for k in range(7):
                r[k] = r[k] - Vector((0, 0, 0.026 * abs(k / 3 - 1) ** 2))
        a.grid(cap, "x_steel", lambda i, k: (0.01 * k, 0.01 * i, 0.0))
        for k, z in ((1, 0.020), (5, 0.020), (3, 0.036)):
            a.rivet(body.at(z, G[k], 0.0045), body.normal(z, G[k]), "x_lead", r=0.0058)
    # rings at the sides, and the shoulder strap lying slack behind
    for s in (-1, 1):
        a.strip([(0.2105 * s, 0, 0.175), (0.2125 * s, 0, 0.215), (0.2110 * s, 0, 0.255), (0.2200 * s, 0, 0.270), (0.2240 * s, 0, 0.262)], lambda p, s=s: Vector((s, 0, 0.6 if p.z > 0.258 else 0)), 0.036, 0.005, "x_leather")
        a.rivet((0.2175 * s, 0, 0.196), (s, 0, 0), "x_steel", r=0.0062)
        a.tube([Vector((0.220 * s, 0, 0.276)) + Vector((0.004 * s * v, 0.024 * u, 0.018 * v)) for u, v in ((-1, -0.7), (1, -0.7), (0.95, 0.4), (0.5, 1), (-0.5, 1), (-0.95, 0.4))], 0.0042, "x_steel", segs=6, closed=True)
    arc = _curve([(-0.224, 0, 0.292), (-0.214, 0.018, 0.335), (-0.150, 0.050, 0.392), (-0.050, 0.070, 0.412), (0.050, 0.070, 0.410), (0.150, 0.050, 0.388), (0.214, 0.018, 0.333), (0.224, 0, 0.292)], 3)
    a.strip(arc, lambda p: Vector((p.x, 0.02, p.z - 0.20)), 0.040, 0.006, "x_leather")
    a.strip([(p.x, p.y, p.z + 0.006) for p in arc[8:14]], lambda p: Vector((p.x, 0.02, p.z - 0.20)), 0.058, 0.010, "x_canvas")
    return a


def Weed(kind):
    """The harvest of the field, dried and tied: crowns up, cut stems down"""
    a = Thing("Weed_" + kind)
    leaf, bud, hair, stem, rng = "b_leaf_" + kind, "b_bud_" + kind, "b_hair_" + kind, "b_stem_" + kind, a.rng
    TIE = 0.145
    crowns = [(0.0, 0.0, 0.330, 0.185, 0.052)] + [(2 * PI * k / 4 + 0.75, 0.092, 0.285 + 0.024 * (k % 2), 0.155, 0.047) for k in range(4)] + [(2 * PI * k / 4, 0.150, 0.238 + 0.02 * (k % 2), 0.125, 0.041) for k in (0, 1, 2)]
    for i, (g, r, z, L, R) in enumerate(crowns):
        out = Vector((cos(g), sin(g), 0))
        base = out * r + Vector((0, 0, z))
        foot = Vector((-out.x * (0.02 + r * 0.45), -out.y * (0.02 + r * 0.45), 0.012 * (i % 3)))
        waist = Vector((cos(g + 2.2), sin(g + 2.2), 0)) * (0.022 if r else 0.0) + Vector((0, 0, TIE))
        a.tube([foot, waist, waist.lerp(base, 0.55) + out * 0.010, base + out * 0.004], 0.0088 if r < 0.12 else 0.0074, stem, segs=6)
        crown(a, base, (out * (0.15 + r * 4.6) + Vector((0, 0, 1))).normalized(), L, R, bud, leaf, hair, rng)
    for k in range(8):                                                                             # fan leaves, curled as they dried
        g = 2 * PI * k / 8 + 0.40
        out = Vector((cos(g), sin(g), 0))
        side = Vector((-out.y, out.x, 0))
        q = out * (0.120 + 0.03 * (k % 2)) + Vector((0, 0, 0.268 + 0.030 * (k % 2)))
        a.tube([out * 0.034 + Vector((0, 0, 0.195)), q], 0.0028, stem, segs=3)
        for f in (-3, -2, -1, 0, 1, 2, 3):
            a.blade(q, out * cos(f * 0.52) + side * sin(f * 0.52) + Vector((0, 0, 0.35)), (0, 0, 1), 0.120 * (1 - 0.16 * abs(f)) * rng.uniform(0.85, 1.1), 0.034 * (1 - 0.10 * abs(f)), leaf, droop=rng.uniform(0.9, 1.7), fold=0.30, rows=3)
    sh = tk.Shaft([(0.11, 0.042, 0.041), (TIE, 0.038, 0.037), (0.18, 0.043, 0.042)], square=2.0)
    a.cord(sh, 0.118, 0.174, 0.0080, "g_twine", segs=12, sides=5, start=-PI / 2)
    c = Vector((0.0, -0.056, TIE + 0.002))
    a.sphere(0.0155, c, "g_twine", scale=(1.2, 0.85, 0.95), u=10, v=7)
    for s in (-1, 1):                                                                              # a bow
        a.tube([c, c + Vector((0.036 * s, -0.016, 0.026)), c + Vector((0.080 * s, -0.022, 0.018)), c + Vector((0.084 * s, -0.022, -0.014)), c + Vector((0.040 * s, -0.014, -0.014)), c], 0.0064, "g_twine", segs=5, smooth_path=2)
        a.tube([c, c + Vector((0.014 * s, -0.012, -0.030)), c + Vector((0.034 * s, -0.012, -0.066)), c + Vector((0.036 * s, -0.008, -0.096 - 0.012 * s))], 0.0064, "g_twine", segs=5, smooth_path=2)
    return a


def crown(a, base, d, L, R, bud, leaf, hair, rng):
    """One flower: a core, soft lumps in a spiral over each other, thin leaves and hairs between them"""
    q = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
    wide = lambda t: R * (0.62 + 1.5 * t if t < 0.25 else 1.0 - 0.95 * ((t - 0.25) / 0.75) ** 1.7)
    at = lambda t, g, o=0.0: base + q @ Vector(((wide(t) + o) * cos(g), (wide(t) + o) * sin(g), L * t))
    a.grid([[base]] + [[at(t, 2 * PI * k / 7, -0.10 * R) for k in range(7)] for t in (0.04, 0.25, 0.5, 0.78)] + [[base + d * L]], bud, lambda i, k: (0.1 * i, 0.1 * k, 0.0), loop=True)
    n = 30
    for i in range(n):
        t, g = 0.02 + 0.93 * (i / n) ** 0.92, 2.39996 * i
        s = R * (0.66 - 0.22 * t) * rng.uniform(0.80, 1.25)
        side, tmp, co = q @ Vector((-sin(g), cos(g), 0)), bmesh.new(), {}
        c = at(t, g, -0.24 * R) + d * s * 0.1
        foot = [tmp.verts.new(c + side * s * cos(2 * PI * k / 5 + i) + d * s * 1.15 * sin(2 * PI * k / 5 + i)) for k in range(5)]
        top = tmp.verts.new(at(t, g, 0.36 * s) + d * s * rng.uniform(0.75, 1.05))
        for k in range(5):
            tmp.faces.new((foot[k], foot[(k + 1) % 5], top))
        with exact(a):
            a.add(tmp, bud, smooth=True, pc=lambda v: (0.0, 0.0, 1.0 if v is top else 0.0))
    for i in range(7):
        t, g = 0.06 + 0.72 * i / 7, 2.39996 * i * 1.7 + 1.0
        o = q @ Vector((cos(g), sin(g), 0))
        a.blade(at(t, g, 0.05 * R), o * 0.75 + d * 0.8, d, R * rng.uniform(1.2, 1.75), R * 0.36, leaf, droop=0.7, fold=0.2, rows=3)
    for i in range(16):
        t, g = 0.10 + 0.82 * i / 16, 2.39996 * i * 2.3
        a.blade(at(t, g, 0.20 * R), q @ Vector((cos(g + 0.6), sin(g + 0.6), 0)) + d * 0.6, d, R * 0.50, R * 0.13, hair, droop=0.0, fold=0.0, rows=1)


class Stone(g76.Ore):
    """An ore of G-76 under its new name. fire > 0: black lava stone whose broken edges glow"""
    def __init__(self, name, seed, fire=0.0):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        super().__init__(name, seed)
        self.name, self.fire = "SM_Goods_" + name, fire

    def face(self, pts, cols, smooth=False):
        if self.fire and cols[0][0] < 0.5:
            p, q, r = (v.co for v in pts[:3])
            near = noise.noise((p + q + r) * 9 + Vector((4, 2, 8)))
            crack = (q - p).cross(r - p).length < 0.0052 * max((q - p).length, (r - q).length, (p - r).length) and near > 0.18 - self.fire
            cols = [(1.0, 1.0, 0.55 + 0.45 * abs(near))] * len(pts) if crack else [(0.0, c[1] * 0.75, 0.0) for c in cols]
        return super().face(pts, cols, smooth)

    def barrel(self, at, d, r, length, twist):
        """Ruby grows as a stout six-sided barrel with a flat, stepped end"""
        t = bmesh.new()
        rows = [[t.verts.new((r * s * cos(PI * k / 3), r * s * sin(PI * k / 3), z * length)) for k in range(6)] for z, s in ((0.0, 0.84), (0.66, 1.0), (1.0, 0.60))]
        for A, B in zip(rows, rows[1:]):
            for k in range(6):
                t.faces.new((A[k], A[(k + 1) % 6], B[(k + 1) % 6], B[k]))
        t.faces.new(rows[0][::-1])
        top = t.faces.new(rows[-1])
        bmesh.ops.bevel(t, geom=list(t.edges), offset=r * 0.040, segments=1, affect="EDGES")
        big = [f for f in t.faces if f.calc_area() > 0.10 * r * r]
        top = max(big, key=lambda f: f.calc_center_median().z)
        bmesh.ops.inset_individual(t, faces=[f for f in big if f is not top], thickness=r * 0.045, depth=-r * 0.020)
        for h in (0.060, 0.055):                                                                   # steps on the end
            bmesh.ops.inset_individual(t, faces=[top], thickness=r * 0.15, depth=r * h)
        tone = {f: self.rng.choice((0.22, 0.45, 0.70, 1.00)) if f.calc_area() > 0.10 * r * r else 1.0 for f in t.faces}
        tone[top] = 0.92
        t.transform(T(at) @ Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4() @ Rot(twist, 4, "Z"))
        o = Vector(at)
        self.take(t, lambda f, v: (1.0, g76.clamp((v.co - o).dot(Vector(d).normalized()) / length * 1.3 + 0.25), tone[f]))


def Ruby():
    o = Stone("Ruby", 21)
    c = Vector((0, 0, -0.040))
    hull = o.rock((0.076, 0.064, 0.036), 22, tuple(c), quartz=0.80)                                # pale stone: the red stands out, and no other ore has it
    for d, r, length in (((-0.16, -0.22, 1.0), 0.036, 0.088), ((0.72, -0.30, 0.85), 0.024, 0.056), ((-0.95, -0.10, 0.62), 0.0215, 0.050), ((0.25, 0.85, 0.80), 0.0225, 0.056), ((0.16, -1.0, 0.50), 0.0200, 0.044), ((-0.62, 0.80, 0.55), 0.0150, 0.036),
                         ((1.0, 0.45, 0.35), 0.0135, 0.030)):
        d = Vector(d).normalized()
        o.barrel(c + d * (o.leave(hull, d, c) - length * 0.24), d, r, length, o.rng.uniform(0, 1))
    return o


def VolcanoDiamond():
    o = Stone("VolcanoDiamond", 33, fire=0.36)
    base = Vector((0, 0, -0.036))
    o.rock((0.078, 0.068, 0.036), 24, tuple(base))
    o.fire = 0.01                                                                                  # the small ones have only a few cracks
    for i in range(6):                                                                             # broken lava stone stands round the crystal like a crater
        g = 2 * PI * i / 6 + 0.35
        s = o.rng.uniform(0.85, 1.15) * (0.72 if sin(g) < -0.3 else 1.0)                           # lower in front
        o.rock((0.021 * s, 0.015, 0.034 * s), 12, (0.054 * cos(g), 0.047 * sin(g), -0.012 + 0.010 * s), turn=Rot(g, 3, "Z") @ Rot(0.42, 3, "Y"))
    turn = Rot(0.45, 3, "Z") @ Rot(0.16, 3, "X") @ Rot(-0.12, 3, "Y")
    o.gem((0.0, 0.0, 0.030), 0.046, turn, stretch=1.62)
    for x, y, r, a in ((0.050, -0.040, 0.016, 0.7), (-0.046, -0.044, 0.013, -0.6), (0.072, 0.020, 0.012, 0.4), (-0.070, 0.012, 0.014, -0.3)):
        o.gem((x, y, -0.006), r, Rot(a, 3, "Y") @ Rot(a, 3, "X"), stretch=1.5)
    return o


# ---- rocket parts, gathered ------------------------------------------------------------------------------------------
SCRAP = os.path.join(kit.ROOT, "SourceArt", "Art", "Rocket", "Scrap")


class Pieces:
    """The loose pieces of a rocket part. Each: its faces, middle and size"""
    def __init__(self, part):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(SCRAP, "SM_RocketPart_%s.fbx" % part))
        new = [o for o in bpy.data.objects if o not in old]
        self.ob = next(o for o in new if o.type == "MESH" and o.name.startswith("SM_"))
        for o in new:
            if o is not self.ob:                                                                   # its collision
                bpy.data.objects.remove(o)
        self.ob.data.transform(self.ob.matrix_world)
        self.ob.matrix_world = Matrix()
        self.ob.hide_render = True
        self.out = []

    def take(self, want, move, cut=()):
        """A copy of the pieces that want(middle, size) names, moved by the matrix. cut: ((point, normal), ...) = what lies on the normal's side goes"""
        ob = self.ob.copy()
        ob.data = self.ob.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        ob.hide_render = False
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        left, gone = set(bm.verts), []
        while left:
            piece, todo = [], [left.pop()]
            while todo:
                v = todo.pop()
                piece.append(v)
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if w in left:
                        left.discard(w)
                        todo.append(w)
            lo, hi = (Vector([f(v.co[i] for v in piece) for i in range(3)]) for f in (min, max))
            if not want((lo + hi) / 2, hi - lo):
                gone += piece
        bmesh.ops.delete(bm, geom=gone, context="VERTS")
        for at, way in cut:
            res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=at, plane_no=way, clear_outer=True)
            bmesh.ops.holes_fill(bm, edges=[e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)], sides=0)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.transform(move)
        self.out.append(ob)


def gather(name, *parts):
    """One mesh of all that was taken, its foot on the ground, and its pictures with the colours it has"""
    obs = [o for q in parts for o in q.out]
    for q in parts:
        bpy.data.objects.remove(q.ob)
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = obs[0]
    ob.name = ob.data.name = "SM_Goods_" + name
    lo, hi = (Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max))
    ob.data.transform(T((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    print("[G98] %s: %d tris, %s m, %s" % (ob.name, sum(len(f.vertices) - 2 for f in ob.data.polygons), [round(x, 2) for x in hi - lo], [m.name for m in ob.data.materials]))
    for m in ob.data.materials:
        m.use_nodes = True
        nt = m.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(SCRAP, "Textures", "T_%s_BC.png" % m.name[2:]))
        b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.6
    return ob


def RocketLegs():
    """One leg with its wheel, and one fin that leans behind it"""
    q = Pieces("01")
    beam = lambda c, d: c.z < 1.30 or (d.z > 0.72 and c.z < 1.65)
    q.take(lambda c, d: c.x > 0 and c.y > 0 and beam(c, d), Rot(-PI / 4, 4, "Z"))
    q.take(lambda c, d: c.x > 0 and c.y > 0 and not beam(c, d), T((2.06, 0.26, 0.02)) @ Rot(-0.06, 4, "Y") @ Rot(-0.07, 4, "X") @ T((-2.10, 0, -1.30)) @ Rot(-PI / 4, 4, "Z"))
    return gather("RocketLegs", q)


def RocketSill():
    """The step with its rails; the two tyres stand before it instead of beside it"""
    q = Pieces("03")
    at = {s: Vector((0.895 * s, -1.845, 1.5)) for s in (-1, 1)}
    tyre = lambda c, s: (c - at[s]).length < 0.42 and c.z < 1.80
    q.take(lambda c, d: d.x < 2 and abs(c.x) < 0.75 and c.y < -1.6 and c.z > 1.6 and not tyre(c, -1) and not tyre(c, 1), Matrix())
    for s in (-1, 1):
        q.take(lambda c, d, s=s: tyre(c, s), T((0.29 * s, -2.24, 1.575)) @ Rot(-0.12, 4, "X") @ Rot(-0.45 * s, 4, "Z") @ T(-at[s]))
    return gather("RocketSill", q)


def RocketPipes():
    """A bundle: three copper pipes with red valves before three grey ones with yellow valves, the hose across. Thicker than on the rocket, to be seen"""
    q = Pieces("07")
    THICK = 1.8
    for i in range(3):
        for s, x, y, z0, z1, up, lean in ((-1, (i - 1) * 0.29 - 0.05, 0.0, 1.30, 2.75, 0.20 * (i == 1), (i - 1) * 0.08), (1, (i - 1) * 0.27 + 0.09, 0.24, 2.30, 4.00, 0.0, (i - 1) * 0.12 + 0.02)):
            turn = Rot(-PI / 2 - i * PI / 2 - s * (0.235 if s < 0 else 0.265), 4, "Z")
            near = lambda c, w=0.17: abs((turn @ c).x) < w and (turn @ c).y < -1.5
            place = T((x, y, up)) @ Rot(lean, 4, "Y") @ Matrix.Diagonal((THICK, THICK, 1, 1)) @ T((0, 1.98, -z0)) @ turn
            q.take(lambda c, d: d.z > 3 and near(c, 0.35), place, [(Vector((0, 0, z1)), Vector((0, 0, 1))), (Vector((0, 0, z0)), Vector((0, 0, -1)))])
            valve = lambda c: (turn @ c).y < -1.985 and (2.0 < c.z < 2.45 if s < 0 else 3.3 < c.z < 3.6)
            q.take(lambda c, d: d.z < 3 and near(c) and z0 < c.z < z1 + 0.05 and not valve(c), place)
            mid = turn.inverted() @ Vector((0, -2.02, 2.22 if s < 0 else 3.45))
            q.take(lambda c, d: d.z < 3 and near(c) and valve(c), T(place @ mid) @ Rot(lean, 4, "Y") @ Matrix.Scale(THICK, 4) @ turn @ T(-mid))
    way = math.atan2(1.15, -0.97)                                                                  # the hose runs so on the rocket
    q.take(lambda c, d: d.x > 0.9 and d.z < 0.5, T((0.0, -0.34, 0.24)) @ Matrix.Diagonal((0.78, 1.3, 1.5, 1)) @ Rot(-way, 4, "Z") @ T((1.595, 1.085, -1.225)))
    return gather("RocketPipes", q)


def RocketThrusters():
    """Two stand, the third lies between them and shows its mouth; before them the battery that fires them, without its long leads"""
    q, w = Pieces("12"), Pieces("12_Igniter")
    for i, m in enumerate((T((-0.36, 0.20, -0.40)), T((0.36, 0.20, -0.40)) @ Rot(0.5, 4, "Z"), T((-0.10, -0.34, 0.315)) @ Rot(0.30, 4, "Z") @ Rot(-PI / 2 - 0.05, 4, "X") @ T((0, 0, -0.85)))):
        a = Vector((cos(i * PI / 2), sin(i * PI / 2), 0)) * 2.35
        q.take(lambda c, d: (Vector((c.x, c.y, 0)) - a).length < 0.6, m @ T(-a))
    w.take(lambda c, d: d.x < 1, T((0.68, -0.50, 0)) @ Rot(-0.80, 4, "Z") @ Matrix.Scale(1.35, 4) @ T((-2.2, 2.45, 0)))
    return gather("RocketThrusters", q, w)


# ---- pictures and export --------------------------------------------------------------------------------------------
def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def look(name, lo, hi):
    mid, r = (lo + hi) / 2, (hi - lo).length / 2
    for tag, eye in (("", (-0.45, -1.0, 0.42)), ("_back", (0.6, 1.0, 0.35))):
        tk.studio(name + tag, mid + Vector(eye).normalized() * r * 4.6, mid, size=(900, 900), lens=70)


GOODS = {"GoldWatch": (GoldWatch, 1024, 0.135), "Pearl": (Pearl, 1024, 0.29), "Rum": (Rum, 1024, 0.54), "XRayBag": (XRayBag, 1024, 0.80), "Weed_Green": (lambda: Weed("Green"), 1024, 0.56),
         "Weed_Purple": (lambda: Weed("Purple"), 1024, 0.56), "Weed_Gold": (lambda: Weed("Gold"), 1024, 0.56), "Ruby": (Ruby, 0, 1.0), "VolcanoDiamond": (VolcanoDiamond, 0, 1.0),
         "RocketLegs": (RocketLegs, 0, 0), "RocketSill": (RocketSill, 0, 0), "RocketPipes": (RocketPipes, 0, 0), "RocketThrusters": (RocketThrusters, 0, 0)}

if __name__ == "__main__":
    kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
    tk.LOOK = os.path.join(kit.ROOT, "Saved", "TradeGoodsG98")
    words = tk.words()
    for name in [w for w in words if w in GOODS] or GOODS:
        make, tex, scale = GOODS[name]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        thing = make()
        if tex:
            thing.finish_goods(scale, tex, "bake" in words)
            for k in ("N", "ORM") if "bake" in words and name in ("Weed_Purple", "Weed_Gold") else ():     # the same as the green one's
                os.remove(os.path.join(kit.TEX, "T_Goods_%s_%s.png" % (name, k)))
            continue
        ob = thing.object() if scale else thing
        ob.data.transform(T((0, 0, -min(v.co.z for v in ob.data.vertices))))
        if "bake" in words:
            export(ob, ob.name)
        if scale:
            g76.COLORS[name], g76.METAL[name] = {"Ruby": (1.0, 0.02, 0.06), "VolcanoDiamond": (1.0, 0.20, 0.015)}[name], 0.0
            g76.preview(ob, name)
        look(ob.name, *(Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max)))
