"""
G-87: the throw net ("serpme ağ"): gathered in the fist, flying open, and drawn together with the catch; and the coil of rope that stays in the fist meanwhile.

  SourceArt/Art/Tools/Net/  SM_Tool_Net, SM_Tool_NetRope, SM_Net_Open, SM_Net_Full, each with _LOD1 and _LOD2
                            Textures/T_Tool_Net_BC/_N/_ORM (1024, one set for the solid parts of all four), T_Net_Mesh_BC (alpha = the cords) and _N (512, repeats)
  SourceArt/UI/Theme/IronBrass/T_Icon_IB_Net.png        picture for the hot bar

UNREAL's axes and centimetres: +X forwards, +Y right, +Z up. SM_Tool_Net and SM_Tool_NetRope: origin = middle of the right fist's grip (z -4 .. +4, 2.6 cm thick);
SM_Net_Open and SM_Net_Full: origin = where the rope is tied, the net hangs along -Z. The free end of SM_Tool_NetRope is FREE_END.
Two slots: MI_Tool_Net (baked) and M_Net_Mesh (netting: masked, two-sided, times the vertex colour).

Grids and bake are those of build_chain_saw_g84.py. New here: the small parts (a piece of rope, lead weights, ring, toggle, knots) are baked once, lying beside
each other, and then set many times into the four models (put); a rope is that one piece repeated along a path (rope); the netting is a grid whose diamonds
keep their size because every gore is laid into the picture on its own, one mirrored beside the other, so that the cords meet at the seams (netting).

  blender --background --factory-startup --python Tools/Blender/build_net_g87.py -- [draft] [bake] [mesh] [export] [look=eyes,side,..] [lod=1] [hand] [icon]
     bake   the solid parts' pictures, then all models (draft: small and quick, into Saved/)     mesh   only the pictures of the netting
     export models only, the pictures stay       look  pictures of the finished files -> Saved/NetPreview
"""
import math
import os
import random
import sys
from contextlib import contextmanager

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_chain_saw_g84 as g                                                                            # noqa: E402
from dorm_detail_kit import ROOT, lin                                                                       # noqa: E402

PI, V = math.pi, Vector
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "Net")
PREVIEW = os.environ.get("NET_PREVIEW", os.path.join(ROOT, "Saved", "NetPreview"))
ICON = os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_Net.png")
MODELS = ("SM_Tool_Net", "SM_Tool_NetRope", "SM_Net_Open", "SM_Net_Full")
SOLID, MESH = "MI_Tool_Net", "M_Net_Mesh"
FREE_END = (6.0, 0.0, 5.0)                                 # SM_Tool_NetRope: the middle of the rope's end, cm; the game's rope to the net starts here
CELLS = 4                                                  # diamonds across one repeat of the netting's picture
CLIP = 0.33

# -- looks: a, b two tones, under = where it is worn ------------------------------------------------------------------------------------
STY = {
    "rope": dict(kind="rope", a="#E8CC8C", b="#C5A05E", under="#F7E8BC", rough=0.90, metal=0.0, yarns=6, deep=1.0),              # straw
    "laid": dict(kind="rope", a="#E8CC8C", b="#C5A05E", under="#F7E8BC", rough=0.90, metal=0.0, yarns=3, deep=2.6),              # the same, its strands only painted: knots
    "tar": dict(kind="rope", a="#A5723C", b="#784F27", under="#CB9B5E", rough=0.86, metal=0.0, yarns=4, deep=1.4),               # tarred cord
    "lead": dict(kind="lead", a="#878A8B", b="#64686A", under="#D3D6D6", rough=0.50, metal=0.38),
    "wood": dict(kind="wood", a="#CF9550", b="#A06A31", under="#EFCF97", rough=0.60, metal=0.0),
    "core": dict(kind="core", a="#A97840", b="#80562B", under="#C79C60", rough=0.88, metal=0.0),
}


def shader(name):
    """The rich model's material, in cm. nc: where the noise is read (the part's own place; on a piece of rope it closes to a ring, so that the piece repeats).
    pc: rope: cm along and across the strand; core: diamonds across and along, how deep in the fold"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    s = STY[name]
    kind = s["kind"]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    def n(t, ins=None, out=0, **props):
        x = nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x if out is None else x.outputs[out]

    def M(op, a, b=0.0, clamp=False):
        return n("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp)

    def ramp(v, lo, hi, a=0.0, b=1.0):
        return n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Min": a, "To Max": b})

    def nz(vec, scale, detail=5.0, rough=0.6, dist=0.0):
        return n("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})

    def vmul(v, k):
        return n("ShaderNodeVectorMath", {0: v, 1: k}, operation="MULTIPLY")

    def mix(f, a, b, mode="MIX"):
        x = n("ShaderNodeMix", out=None, data_type="RGBA", blend_type=mode)
        cols = [i for i in x.inputs if i.type == "RGBA"]
        for sock, v in ((x.inputs[0], f), (cols[0], a), (cols[1], b)):
            if hasattr(v, "is_output"):
                nt.links.new(v, sock)
            else:
                sock.default_value = v
        return next(o for o in x.outputs if o.type == "RGBA")

    def grey(v):
        return n("ShaderNodeCombineColor", {0: v, 1: v, 2: v})

    def add(*q):
        x = q[0]
        for y in q[1:]:
            x = M("ADD", x, y)
        return x

    def mul(*q):
        x = q[0]
        for y in q[1:]:
            x = M("MULTIPLY", x, y)
        return x

    geo = n("ShaderNodeNewGeometry", out=None)
    nrm = geo.outputs["Normal"]
    pos = n("ShaderNodeAttribute", attribute_name="nc", out=1)
    pc = n("ShaderNodeSeparateXYZ", {0: n("ShaderNodeAttribute", attribute_name="pc", out=1)}, out=None)
    pr = n("ShaderNodeAttribute", attribute_name="pr", out=2)
    off = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeCombineXYZ", {0: mul(pr, 31.0), 1: mul(pr, 17.0), 2: 0.0})}, operation="ADD")
    big, mid, fine, grain = nz(off, 0.16, 3.0), nz(off, 0.55, 5.0), nz(off, 2.3, 8.0, 0.68), nz(off, 9.0, 5.0, 0.7)
    ao = n("ShaderNodeAmbientOcclusion", {"Distance": 5.0 if kind == "core" else 1.2}, samples=16, out=1)
    near = n("ShaderNodeAmbientOcclusion", {"Distance": 0.4}, samples=8, out=1)
    cav = M("SUBTRACT", 1.0, ao)
    edge = M("SUBTRACT", 1.0, n("ShaderNodeVectorMath", {0: n("ShaderNodeBevel", {"Radius": 0.16}, samples=8), 1: nrm}, operation="DOT_PRODUCT", out=1))
    edge = mul(ramp(edge, 0.004, 0.075), ramp(near, 0.50, 0.80))                                             # only edges that stand out
    rough, mt = s["rough"], s["metal"]
    col = mix(ramp(mid, 0.36, 0.64), lin(s["a"]), lin(s["b"]))
    dirt, soft = 0.75, 0.05

    if kind == "rope":
        lay = M("SINE", mul(add(mul(pc.outputs[1], s["yarns"]), mul(pc.outputs[0], 1.0)), 2 * PI))           # pc is written in turns, see strand()
        hair = nz(n("ShaderNodeVectorMath", {0: off, 1: n("ShaderNodeCombineXYZ", {0: mul(lay, 0.12), 1: 0.0, 2: 0.0})}, operation="ADD"), 11.0, 4.0, 0.75)
        col = mix(mul(ramp(lay, -0.15, -1.0), 0.55), col, lin("#7A5B31" if name != "tar" else "#3A2614"))
        col = mix(mul(ramp(lay, 0.25, 1.0), ramp(hair, 0.38, 0.62), 0.55), col, lin(s["under"]))
        col = mix(mul(ramp(hair, 0.60, 0.72), 0.45), col, lin(s["under"]))
        col = mix(mul(ramp(nz(off, 0.42, 5.0, 0.65), 0.54, 0.72), 0.24), col, lin("#A58A50" if name != "tar" else "#66693E"))        # where it was wet
        col = mix(mul(ramp(near, 0.78, 0.30), 0.72), col, lin("#5E4320" if name != "tar" else "#2A1A0D"))     # dark between the strands
        height = add(mul(lay, 0.5, s["deep"]), mul(hair, 0.55), mul(grain, 0.2))
        r, bump = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.25)), 0.040
        dirt = 0.80
    elif kind == "lead":
        dents = n("ShaderNodeTexVoronoi", {"Vector": off, "Scale": 2.1, "Smoothness": 0.4, "Randomness": 0.95}, feature="SMOOTH_F1")
        col = mix(0.45, col, grey(ramp(dents, 0.05, 0.60, 0.36, 0.60)), "OVERLAY")
        col = mix(mul(ramp(nz(off, 1.1, 7.0, 0.7), 0.52, 0.64), 0.42), col, lin("#A9AFA9"))                    # pale skin that lead gets in salt water
        col = mix(mul(ramp(grain, 0.56, 0.70), 0.45), col, lin("#3D4247"))
        shine = ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 0.8)), 0.06, 0.40)
        col = mix(mul(shine, 0.92), col, lin(s["under"]))
        thin = mul(ramp(nz(vmul(off, (0.5, 6.0, 1.4)), 1.0, 2.0, 0.5, 0.4), 0.66, 0.68), 0.6)                  # scratches
        col = mix(thin, col, lin(s["under"]))
        height = add(mul(dents, 0.8), mul(grain, 0.18), mul(thin, -0.4))
        r, mt, bump = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.4), mul(shine, -0.14)), add(mt, mul(shine, 0.25)), 0.05
    elif kind == "wood":
        z = n("ShaderNodeSeparateXYZ", {0: pos}, out=2)
        bent = n("ShaderNodeVectorMath", {0: pos, 1: vmul(n("ShaderNodeTexNoise", {"Vector": vmul(pos, (0.5, 0.5, 0.2)), "Scale": 1.0}, out=1), (1.4, 1.4, 0.0))}, operation="ADD")
        ring = M("FRACT", mul(nz(vmul(bent, (1.0, 1.0, 0.10)), 1.5, 3.0, 0.5, 0.6), 5.0))
        fibre = nz(vmul(pos, (1.0, 1.0, 0.10)), 7.0, 6.0, 0.7)
        col = mix(ramp(ring, 0.15, 0.95), lin(s["a"]), lin(s["b"]))
        col = mix(0.65, col, grey(ramp(fibre, 0.28, 0.72, 0.30, 0.70)), "OVERLAY")
        # both ends of the toggle were dipped in red paint once (the ring lies between z -1 and 1: none there)
        far = M("ABSOLUTE", z)
        left = add(nz(off, 1.3, 7.0, 0.7), mul(edge, 0.25))
        paint = mul(ramp(add(far, mul(M("SUBTRACT", mid, 0.5), 0.35)), 1.86, 1.92), ramp(left, 0.62, 0.60))
        col = mix(mul(paint, 0.94), col, mix(ramp(mid, 0.35, 0.65), lin("#B53A28"), lin("#8E2A1D")))
        col = mix(mul(ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 1.0)), 0.12, 0.55), 0.75), col, lin(s["under"]))
        split = ramp(nz(vmul(pos, (1.3, 1.3, 0.12)), 1.0, 3.0, 0.5, 0.3), 0.64, 0.66)
        col = mix(mul(split, 0.7), col, lin("#4A2C14"))
        height = add(mul(fibre, 0.45), mul(ring, 0.15), mul(split, -1.6), mul(paint, 0.5))
        r, bump = add(rough, mul(M("SUBTRACT", fibre, 0.5), 0.35), mul(paint, -0.12)), 0.035
    else:                                                                                                       # many layers of netting behind each other
        def lattice(u, v, wide):
            d = [M("ABSOLUTE", M("SUBTRACT", M("FRACT", add(c, 100.5)), 0.5)) for c in (add(u, v), M("SUBTRACT", u, v))]
            knot = add(mul(d[0], d[0]), mul(d[1], d[1]))
            return M("MAXIMUM", ramp(M("MINIMUM", *d), wide, wide * 0.55), ramp(knot, 0.030, 0.018))
        wob = mul(M("SUBTRACT", nz(pos, 0.9, 3.0), 0.5), 0.22)
        u, v, deep = add(pc.outputs[0], wob), add(pc.outputs[1], mul(wob, 0.8)), pc.outputs[2]
        top, below = lattice(u, v, 0.105), lattice(add(mul(u, 1.25), 0.31), add(mul(v, 1.12), 0.17), 0.105)
        col = mix(ramp(mid, 0.40, 0.62), lin("#5A3E22"), lin("#432D17"))
        cord = mix(ramp(fine, 0.36, 0.64), lin(s["a"]), lin(s["b"]))
        col = mix(mul(below, 0.62), col, cord)
        col = mix(top, col, mix(mul(ramp(grain, 0.5, 0.7), 0.5), cord, lin(s["under"])))
        col = mix(mul(ramp(nz(pos, 0.22, 5.0, 0.65), 0.48, 0.66), 0.34), col, lin("#6A7544"))                  # weed and water
        height = add(mul(top, 1.0), mul(below, 0.45), mul(grain, 0.15))
        r, bump, soft, dirt = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.2)), 0.10, 0.0, 0.55
        col = mix(mul(ramp(deep, 0.35, 1.0), 0.60), col, lin("#1E140B"))

    col = mix(0.30, col, grey(ramp(pr, -0.35, 1.35)), "OVERLAY")
    grime = ramp(add(mul(cav, 1.25), mul(M("SUBTRACT", mid, 0.5), 0.9)), 0.40, 0.95)
    col = mix(mul(grime, dirt), col, lin("#2B1E12"))
    r, mt = M("MAXIMUM", r, mul(grime, 0.85)), mul(mt, M("SUBTRACT", 1.0, mul(grime, 0.8)))
    col = mix(0.42, col, grey(ramp(ao, 0.15, 1.0, 0.10, 1.0)), "MULTIPLY")                                   # a head lamp throws no shadows
    bs = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": M("MINIMUM", M("MAXIMUM", r, 0.2), 0.98), "Metallic": mt}, out=None)
    b = n("ShaderNodeBump", {"Strength": 1.0, "Distance": bump, "Height": height}, out=None)
    if soft:
        nt.links.new(n("ShaderNodeBevel", {"Radius": soft}, samples=8), b.inputs["Normal"])
    nt.links.new(b.outputs[0], bs.inputs["Normal"])
    nt.links.new(bs.outputs[0], n("ShaderNodeOutputMaterial", out=None).inputs[0])
    return m


# the tools of the chainsaw, with the looks and names of this one
_save = g.save_png
g.STY, g.PIECES, g.shader, g.PREVIEW, g.APART = STY, ("Core", "Kit"), shader, PREVIEW, {"Core": V((0, 0, 0)), "Kit": V((0, 70, 0))}
g.save_png = lambda name, folder, arr, data=False: _save(name.replace("ChainSaw", "Tool_Net"), folder, arr, data)


def fract(x):
    return x - math.floor(x)


def step(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def table(rows, x):
    """Smooth curve through (x, value) pairs, x rising"""
    if x <= rows[0][0]:
        return rows[0][1]
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        if x <= b[0]:
            p, q = rows[max(i - 1, 0)], rows[min(i + 2, len(rows) - 1)]
            u, h = (x - a[0]) / (b[0] - a[0]), b[0] - a[0]
            m0, m1 = (b[1] - p[1]) / (b[0] - p[0]) * h, (q[1] - a[1]) / (q[0] - a[0]) * h
            return (2 * u ** 3 - 3 * u * u + 1) * a[1] + (u ** 3 - 2 * u * u + u) * m0 + (3 * u * u - 2 * u ** 3) * b[1] + (u ** 3 - u * u) * m1
    return rows[-1][1]


# -- the small parts, each baked once ------------------------------------------------------------------------------------------------------
TILE = {"rope": (0.62, 7.2, 6, 8), "cord": (0.30, 3.6, 4, 6)}                                     # radius, length, columns, rings of the piece that repeats


class Kit(g.Machine):
    def __init__(self):
        super().__init__(87)
        self.moulds, self.shelf = {}, 0.0
        self.nc = {p: b.verts.layers.float_vector.new("nc") for p, b in self.high.items()}
        self.lay = {p: (b.verts.layers.float_vector["pc"], b.verts.layers.float["pr"], b.verts.layers.float_vector["sp"]) for p, b in self.high.items()}
        self.own = {p: set() for p in self.high}

    @contextmanager
    def mould(self, name, wide, d=1.0):
        """What is added inside becomes the part `name`; for the bake it lies alone on the shelf"""
        a = len(self.low)
        with self.at(piece="Kit", d=d, spread=(self.shelf + wide / 2, 0, 0)):
            yield
        self.shelf += wide + 2.5
        self.moulds[name] = range(a, len(self.low))

    def skin(self, rings, mat, turns=None, close=0.0, **kw):
        """A rich surface; turns(i, k) -> pc for its points; close: the length after which it repeats along z"""
        bm = self.high[self.piece]
        a = len(bm.verts)
        self.grid(rings, mat, only_high=True, high=rings, **kw)
        bm.verts.ensure_lookup_table()
        (lpc, _, lsp), lnc, K = self.lay[self.piece], self.nc[self.piece], len(rings[0])
        whole = len(bm.verts) - a == K * len(rings)
        for i in range(a, len(bm.verts)):
            v = bm.verts[i]
            if turns and whole:
                v[lpc] = turns((i - a) // K, (i - a) % K)
            if close:
                p, rho = v.co - v[lsp], close / (2 * PI)
                w = 2 * PI * p.z / close
                v[lnc] = ((rho + p.x) * math.cos(w), (rho + p.x) * math.sin(w), p.y)
                self.own[self.piece].add(i)

    def strand(self, P, r, mat, frame, K=14, close=0.0, twist=1.0, caps=(False, False)):
        """A rich round strand; frame(i, direction) -> the way its seam looks. pc: turns of the yarns along it, turns round it"""
        rings, run = [], [0.0]
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            u = frame(i, d)
            u = (u - d * u.dot(d)).normalized()
            w = d.cross(u)
            rings.append([p + (u * math.cos(2 * PI * k / K) + w * math.sin(2 * PI * k / K)) * r for k in range(K)])
            if i:
                run.append(run[-1] + (p - P[i - 1]).length)
        # a seam column would need a second vertex: the yarns are whole turns, so the last face runs from (K - 1) / K to 0; the sine takes it back because K is a multiple of nothing here
        self.skin(rings, mat, lambda i, k: (run[i] * twist, k / K, 0), close, caps=caps)

    def finish(self):
        """Where nothing else was said the noise is read at the part's own place"""
        for p, bm in self.high.items():
            lsp, lnc = self.lay[p][2], self.nc[p]
            for i, v in enumerate(bm.verts):
                if i not in self.own[p]:
                    v[lnc] = v.co - v[lsp]


def yarn_turns(length, about):
    """Turns per cm near `about`, whole over the length"""
    return round(length * about) / length


def laid(a, name, mat, d):
    """A piece of three-stranded rope along Z that goes on where it ends"""
    R, L, K, N = TILE[name]
    circle = lambda z: [(R * math.cos(2 * PI * k / K), R * math.sin(2 * PI * k / K), z) for k in range(K)]
    with a.mould(name, 2 * R, d):
        a.grid([circle(L * i / N) for i in range(N + 1)], mat, caps=(False, False), high=False, ang=179)
        rs, ro, turns, more = R * 0.50, R * 0.50, 2, R * 2
        long = math.hypot(L, 2 * PI * ro * turns)
        n = 150
        for s in range(3):
            zs = [-more + (L + 2 * more) * i / n for i in range(n + 1)]
            w = [2 * PI * (turns * z / L + s / 3) for z in zs]
            P = [V((ro * math.cos(q), ro * math.sin(q), z)) for q, z in zip(w, zs)]
            a.strand(P, rs, mat, lambda i, dr: V((math.cos(w[i]), math.sin(w[i]), 0)), close=L, twist=-yarn_turns(long, 0.55 / R))


def lead(a, name, seed, d):
    """A weight, cast round the line and squeezed shut; along Z"""
    prof = [(0.40, -1.18), (0.69, -0.80), (0.69, 0.80), (0.40, 1.18)]
    with a.mould(name, 1.5, d):
        rng = random.Random(seed)
        bites = [(rng.uniform(0, 6.28), rng.uniform(-0.55, 0.55), rng.uniform(0.07, 0.14), rng.uniform(0.16, 0.30)) for _ in range(5)]

        def r(z, t):
            q = abs(z) / 1.18
            x = 0.71 * (1 - 0.05 * (z / 0.8) ** 2) if q < 0.60 else 0.71 - 0.33 * step(0.60, 1.05, q)
            x += 0.05 * noise.noise(V((math.cos(t) * 1.4 + seed, math.sin(t) * 1.4, z * 1.6))) + 0.02 * noise.noise(V((math.cos(t) * 4 + seed, math.sin(t) * 4, z * 5)))
            x -= 0.15 * math.exp(-(math.remainder(t - 1.0 - 0.10 * math.sin(3 * z + seed), 2 * PI) / 0.10) ** 2)                          # the slit
            x += 0.035 * math.exp(-((abs(math.remainder(t - 1.0, 2 * PI)) - 0.25) / 0.10) ** 2)
            for g_, h, deep, wide in bites:                                                                                              # the pliers' teeth
                x -= deep * math.exp(-(math.remainder(t - g_, 2 * PI) / 0.42) ** 2 - ((z - h) / wide) ** 2)
            return x
        K, n = 72, 60
        zs = [-1.18 + 2.36 * i / n for i in range(n + 1)]
        body = [[(r(z, t) * math.cos(t), r(z, t) * math.sin(t), z) for t in [2 * PI * k / K for k in range(K)]] for z in zs]
        end = lambda s: [[(q * math.cos(t), q * math.sin(t), s * z) for t in [2 * PI * k / K for k in range(K)]] for q, z in ((0.0, 1.02), (0.16, 1.02), (0.20, 1.16), (0.26, 1.20))]
        high = end(-1) + body + end(1)[::-1]
        a.lathe(prof, "lead", K=8, high=False, caps=(True, True), ang=50, slack=0.6)
        a.skin(high, "lead", caps=(False, False))


def horn(a, d):
    """The ring in the middle of the net: turned wood, the net's cords tied round it"""
    R, r = 2.65, 0.95
    sec = lambda q, n, e=0.0: [(R + q * math.cos(2 * PI * k / n + e), q * math.sin(2 * PI * k / n + e)) for k in range(n)]
    with a.mould("horn", 7.6, d):
        a.lathe(sec(r, 8, PI), "wood", K=28, closed_prof=True, high=False, ang=100, rcuts=())
        K, prof = 144, [(R + (0.86 - 0.05 * max(0.0, 1 - abs(math.remainder(t - q, 2 * PI)) / 0.10)) * math.cos(t), (0.86 - 0.05 * max(0.0, 1 - abs(math.remainder(t - q, 2 * PI)) / 0.10)) * math.sin(t))
                        for q in (0.75,) for t in [2 * PI * k / 60 for k in range(60)]]
        a.skin([[(x * math.cos(2 * PI * k / K), x * math.sin(2 * PI * k / K), z) for k in range(K)] for x, z in prof + prof[:1]], "wood", caps=(False, False))
        for j in range(9):
            t0 = 2 * PI * (j + 0.22 * math.sin(j * 2.7)) / 9
            for s in (-1, 0, 1):                                                                              # three turns, the last one slanted
                P, n = [], 40
                for i in range(n + 1):
                    w = 2 * PI * i / n
                    t = t0 + s * 0.092 + (0.05 * math.sin(w) if s == 0 else 0.0)
                    q = 0.98 + (0.07 if s == 0 else 0.0)
                    P.append(V(((R + q * math.cos(w)) * math.cos(t), (R + q * math.cos(w)) * math.sin(t), q * math.sin(w))))
                a.strand(P, 0.125, "tar", lambda i, dr, t0=t0: V((-math.sin(t0), math.cos(t0), 0)), K=10, twist=3.0)


def toggle(a, d):
    """Wood, thin in the middle where the rope lies; along Z"""
    prof = [(0.0, -3.32), (0.60, -3.22), (0.93, -2.75), (0.97, -1.25), (0.84, -0.62), (0.84, 0.62), (0.97, 1.25), (0.93, 2.75), (0.60, 3.22), (0.0, 3.32)]
    with a.mould("toggle", 2.4, d):
        a.lathe(prof, "wood", K=10, high=False, ang=75, slack=0.7)
        pts = [(0.0, -3.30), (0.30, -3.29), (0.62, -3.18), (0.86, -2.92), (0.95, -2.55), (0.97, -2.0), (0.96, -1.5), (0.88, -1.12), (0.70, -0.85), (0.62, -0.5)]
        fine = [(q.x, q.z) for q in g.smooth([(r, 0, z) for r, z in pts + [(r, -z) for r, z in pts[::-1]]], 9)]
        groove = lambda z: sum(0.055 * max(0.0, 1 - abs(abs(z) - c) / 0.07) for c in (1.62, 1.86))
        K = 64
        a.skin([[((r - groove(z)) * math.cos(2 * PI * k / K) if r > 0.05 else 0.0, (r - groove(z)) * math.sin(2 * PI * k / K) if r > 0.05 else 0.0, z) for k in range(K)] for r, z in fine], "wood", caps=(False, False))
        n, P = 200, []
        for i in range(n + 1):                                                                                 # the cord that holds it
            t = i / n
            P.append(V((0.74 * math.cos(2 * PI * 5 * t), 0.74 * math.sin(2 * PI * 5 * t), -0.62 + 1.24 * t)))
        a.strand(P, 0.135, "tar", lambda i, dr: V((P[i].x, P[i].y, 0)), K=10, twist=2.0)


def whipping(a, d):
    """Tarred cord wound tight round a bundle of ropes; along Z, one size fits all"""
    with a.mould("whip", 3.2, d):
        a.lathe([(1.18, -1.10), (1.47, -0.90), (1.47, 0.90), (1.18, 1.10)], "tar", K=10, high=False, ang=75, slack=0.5)
        a.skin([[(1.24 * math.cos(2 * PI * k / 60), 1.24 * math.sin(2 * PI * k / 60), z) for k in range(60)] for z in (-1.12, -0.5, 0.5, 1.12)], "tar", caps=(False, False))
        n, P = 420, []
        for i in range(n + 1):
            t = i / n
            P.append(V((1.32 * math.cos(2 * PI * 7 * t), 1.32 * math.sin(2 * PI * 7 * t), -0.94 + 1.88 * t)))
        a.strand(P, 0.165, "tar", lambda i, dr: V((P[i].x, P[i].y, 0)), K=10, twist=2.0)
        Q = g.smooth([(1.46, -0.05, -0.95), (1.60, 0.02, -0.4), (1.60, 0.0, 0.4), (1.46, -0.05, 0.95)], 14)     # its end, pulled through below the turns
        a.strand(Q, 0.13, "tar", lambda i, dr: V((1, 0, 0)), K=10, twist=2.0)


def band(a, d):
    """Three turns of straw rope round the net's neck"""
    with a.mould("band", 6.8, d):
        low = [(2.20, -1.50), (2.86, -1.42), (3.36, -1.0), (3.10, -0.5), (3.36, 0.0), (3.10, 0.5), (3.36, 1.0), (2.86, 1.42), (2.20, 1.50)]
        a.lathe(low, "rope", K=16, high=False, ang=179, slack=1.2)
        for j, z0 in enumerate((-1.0, 0.0, 1.0)):
            for s in range(3):
                n, P, w = 330, [], []
                for i in range(n + 1):
                    t = 2 * PI * i / n
                    q = 14 * t + 2 * PI * s / 3 + j
                    w.append((t, q))
                    c = 2.87 + 0.26 * math.cos(q)
                    P.append(V((c * math.cos(t), c * math.sin(t), z0 + 0.10 * math.sin(2 * t + j) * (j - 1) * 0.6 + 0.26 * math.sin(q))))
                a.strand(P, 0.265, "rope", lambda i, dr: V((math.cos(w[i][0]) * math.cos(w[i][1]), math.sin(w[i][0]) * math.cos(w[i][1]), math.sin(w[i][1]))), K=12, twist=0.8)


def knot(a, d):
    """A ball of rope, three times round and woven"""
    with a.mould("knot", 3.4, d):
        a.lathe([(0.0, -1.24), (0.86, -1.02), (1.44, -0.40), (1.44, 0.40), (0.86, 1.02), (0.0, 1.24)], "laid", K=10, high=False, ang=75, slack=0.7)
        K = 40
        a.skin([[(0.98 * math.cos(b) * math.cos(2 * PI * k / K), 0.98 * math.cos(b) * math.sin(2 * PI * k / K), 0.98 * math.sin(b)) for k in range(K)] for b in [-PI / 2 + PI * i / 20 for i in range(21)]], "laid", caps=(False, False))
        n, P = 520, []
        for i in range(n + 1):
            t = 2 * PI * i / n
            lat, lon, q = 1.12 * math.sin(4 * t), 3 * t + 0.10 * math.sin(8 * t), 1.08 + 0.13 * math.cos(8 * t + 0.6)
            P.append(V((q * math.cos(lat) * math.cos(lon), q * math.cos(lat) * math.sin(lon), q * math.sin(lat))))
        a.strand(P, 0.35, "laid", lambda i, dr: P[i], K=16, twist=0.75)


# -- the gathered net's body: folds that widen downwards -----------------------------------------------------------------------------------------
FOLDS, PER = 8, 6
WIDTH = (1.10, 0.86, 1.18, 0.95, 1.22, 0.82, 1.06, 0.81)
CREST = (1.04, 0.90, 1.08, 0.95, 1.07, 0.88, 1.05, 0.93)
LEAN = (0.78, 1.25, 0.92, 1.38, 0.74, 1.10, 1.32, 0.84)                                                   # to which side a fold leans
DEEP = (1.10, 0.62, 1.15, 0.80, 1.05, 0.70, 1.20, 0.75)                                                   # the valley before it
HEM = (-44.6, -43.0, -45.2, -43.6, -44.9, -42.4, -45.0, -43.2)
RADIUS = [(-46, 13.6), (-44, 13.2), (-38, 11.3), (-30, 9.1), (-20, 6.7), (-13, 5.1), (-9, 4.1), (-7, 3.15), (-5.4, 2.42), (-3, 2.50), (0, 2.52), (3.5, 2.45), (6.5, 2.0)]
DEPTH = [(-46, 0.46), (-40, 0.43), (-30, 0.37), (-20, 0.30), (-13, 0.22), (-9, 0.15), (-5.4, 0.06), (0, 0.055), (6.5, 0.05)]
NECK = 5.6


def fold_at(f):
    i = int(math.floor(f)) % FOLDS
    return i, f - math.floor(f)


def around(vals, f):
    """Value between the folds: each fold's own at its crest"""
    x = f - 0.5
    i = int(math.floor(x))
    return vals[i % FOLDS] + (vals[(i + 1) % FOLDS] - vals[i % FOLDS]) * step(0, 1, x - i)


def bundle(f, z, out=0.0):
    """Point of the gathered net: f = 0 .. FOLDS round it (whole numbers are the valleys)"""
    i, s = fold_at(f)
    total = sum(WIDTH)
    a = 2 * PI * (sum(WIDTH[:i]) + WIDTH[i] * s) / total + 2 * PI * math.floor(f / FOLDS)
    low = step(-6, -40, z)
    a += 0.42 * low + 0.10 * math.sin(a * 2 + 1.3) * low                                                      # the folds turn a little as they fall
    q = s ** (1 + (LEAN[i] - 1) * low)
    crest = math.sin(PI * q) ** (0.75 + 0.35 * low) if 0 < s < 1 else 0.0
    r = table(RADIUS, z) * (1 + (around(CREST, f) - 1) * low * crest)
    r *= 1 - table(DEPTH, z) * (1 + ((DEEP[i] + (DEEP[(i + 1) % FOLDS] - DEEP[i]) * step(0, 1, s)) - 1) * low) * (1 - crest)
    r *= 1 + 0.045 * low * math.sin(z * 0.34 + 2.1 * i) * crest                                               # and sags here and there
    r *= 1 + 0.03 * math.sin(3 * a + z * 0.22) * low
    c = V((0.9 * low * math.sin(z * 0.06), 0.7 * low, 0))                                                      # and it does not hang quite straight
    return c + V((math.cos(a) * (r + out), math.sin(a) * (r + out), z))


def hem(f):
    return around(HEM, f) + 0.5 * math.sin(2 * PI * f) * 0.6


def lattice_pc(rings, crest_every, wide, high):
    """Diamonds across and along for a rich grid whose columns run round the folds: counted from each crest, mirrored in every second fold"""
    K, F = len(rings[0]), FOLDS
    per = K // F
    out, run = [], [0.0] * K
    for i, r in enumerate(rings):
        if i:
            run = [q + (V(p) - V(o)).length for q, p, o in zip(run, r, rings[i - 1])]
        row = [None] * K
        for f in range(F):
            mid = f * per + per // 2
            side = 1 if f % 2 else -1
            for way in (1, -1):
                s, p = 0.0, V(r[mid])
                row[mid] = (0.0, run[mid] / high, 0.0)
                for j in range(1, per // 2 + 1):
                    k = (mid + way * j) % K
                    q = V(r[k])
                    s += (q - p).length
                    p = q
                    if j < per // 2 or way == 1:
                        row[k] = (side * way * s / wide, run[k] / high, (j / (per / 2)) ** 1.5)
        out.append(row)
    return out


def core(a):
    """What one sees through the outer netting: the inner layers, dark and closed"""
    K, F = FOLDS * PER, FOLDS * 40
    first = len(a.low)
    for z0, z1, zs, wide, high, d in ((NECK, -5.6, (NECK, 2.0, -2.0, -5.6), 0.62, 5.0, 1.0), (-5.6, None, (-5.6, -8.0, -11.0, -15.5, -21.0, -27.0, -33.5, -39.5, None), 2.3, 4.6, 0.62)):
        at = lambda f, z: bundle(f, hem(f) if z is None else z)
        n = 90 if z1 is not None else 240
        dense = [[at(FOLDS * k / F, (z0 + ((z1 if z1 is not None else hem(FOLDS * k / F)) - z0) * i / n)) for k in range(F)] for i in range(n + 1)]
        with a.at(piece="Core", d=d):
            a.grid([[at(FOLDS * k / K, z) for k in range(K)] for z in zs], "core", caps=(False, False), high=False, ang=179, cuts=(0, 12, 24, 36), slack=1.4)
            pc = lattice_pc(dense, FOLDS, wide, high)
            a.skin(dense, "core", lambda i, k: pc[i][k], caps=(False, False))
    inner = lambda k, n, q, z: V((0, 0, 0)) + (lambda p: V((p.x * q, p.y * q, z if z is not None else p.z + 0.15)))(bundle(FOLDS * k / n, hem(FOLDS * k / n)))
    rows = ((1.0, None), (0.62, -39.5), (0.0, -37.5))
    dense = []
    for (q0, z0), (q1, z1) in zip(rows, rows[1:]):
        for i in range(24 if q1 else 25):
            t = i / 24
            dense.append([inner(k, F, q0, z0).lerp(inner(k, F, q1, z1), t) for k in range(F)])
    dense[-1] = [V((0, 0, -37.5))] * F
    with a.at(piece="Core", d=0.34, spread=(45, 0, 0)):
        a.grid([[inner(k, K, q, z) for k in range(K)] for q, z in rows], "core", caps=(False, False), high=False, ang=179, face=(0, 0, -1), slack=2.0)
        pc = lattice_pc(dense[:-1], FOLDS, 2.4, 4.0)
        a.skin(dense[:-1], "core", lambda i, k: (pc[i][k][0], pc[i][k][1], 0.75), caps=(False, False), face=(0, 0, -1))
    a.moulds["core"] = range(first, len(a.low))


def kit():
    a = Kit()
    laid(a, "rope", "rope", 2.1)
    laid(a, "cord", "tar", 2.4)
    lead(a, "lead0", 3, 1.9)
    lead(a, "lead1", 11, 1.9)
    horn(a, 1.35)
    toggle(a, 1.6)
    whipping(a, 1.3)
    band(a, 1.35)
    knot(a, 1.5)
    core(a)
    a.finish()
    return a


# -- finished models from the baked parts ----------------------------------------------------------------------------------------------------------
class Model:
    """Triangles with their uv, normal and colour; UNREAL's axes and cm until ob()"""
    def __init__(self, a, uvs, nrm, lod=0):
        self.a, self.uvs, self.nrm, self.lod = a, uvs, nrm, lod
        self.P, self.T, self.UV, self.N, self.C, self.S = [], [], [], [], [], []
        self.book, self.count = {}, {}
        self.part = 0

    def tri(self, p, uv, n, slot, col):
        if (p[1] - p[0]).cross(p[2] - p[0]).length < 1e-6:
            return
        if (p[1] - p[0]).cross(p[2] - p[0]).dot(n[0] + n[1] + n[2]) > 0:                                       # mirrored on its way into Blender: turned over here
            p, uv, n, col = p[::-1], uv[::-1], n[::-1], col[::-1]
        ids = []
        for q in p:
            k = (self.part,) + tuple(round(x, 4) for x in q)
            if k not in self.book:
                self.book[k] = len(self.P)
                self.P.append((q.x * 0.01, -q.y * 0.01, q.z * 0.01))
            ids.append(self.book[k])
        if len(set(ids)) < 3:
            return
        self.T.append(ids)
        self.UV += uv
        self.N += [(x.x, -x.y, x.z) for x in n]
        self.C += col
        self.S.append(slot)

    def face(self, p, uv, n, slot=0, col=None):
        col = col or [(1, 1, 1)] * len(p)
        if len(p) == 4 and (p[0] - p[2]).length > (p[1] - p[3]).length + 1e-5:
            p, uv, n, col = p[1:] + p[:1], uv[1:] + uv[:1], n[1:] + n[:1], col[1:] + col[:1]
        for i in range(1, len(p) - 1):
            self.tri([p[0], p[i], p[i + 1]], [uv[0], uv[i], uv[i + 1]], [n[0], n[i], n[i + 1]], slot, [col[0], col[i], col[i + 1]])

    @contextmanager
    def named(self, name):
        n = len(self.T)
        self.part += 1
        yield
        self.count[name] = self.count.get(name, 0) + len(self.T) - n

    def put(self, name, M, lod=None):
        """One of the small parts"""
        lod = self.lod if lod is None else lod
        turn = M.to_3x3().inverted().transposed()
        for pi in self.a.moulds[name]:
            part = self.a.low[pi]
            if "rows" not in part:
                g.chart(part)
            with self.named(name):
                for f in g.faces_of(part, lod):
                    n = [self.nrm[(pi,) + c] for c in f]
                    self.face([M @ g.spot(part, c) for c in f], [self.uvs[(pi,) + c] for c in f], [(turn @ V((x.x, -x.y, x.z))).normalized() for x in n])

    def rope(self, pts, r, name="rope", bend=None, every=1, ends=(False, False), smooth=6, closed=False, long=8, up=None, tag=None, stretch=1.0, off=0.30):
        """The piece of rope repeated along a path. bend: how many degrees one length may turn, off: how far (in r) it may leave the path;
        every: 2 = half the columns; ends: rounded shut; stretch: the piece drawn long, for ropes seen from afar"""
        a, (R, L, K, N) = self.a, TILE[name]
        pi = a.moulds[name][0]
        bend = bend or (24, 40, 62)[self.lod]
        every = 1 if K < 6 else max(every, 1 if self.lod == 0 else 2)
        P = [V(p) for p in pts]
        if smooth:
            P = g.smooth(P + P[:3], smooth)[smooth:-2 * smooth] + [] if closed else g.smooth(P, smooth)
        run = [0.0]
        for p, q in zip(P, P[1:]):
            run.append(run[-1] + (q - p).length)
        S, one = run[-1], L * r / R / N * stretch
        n = max(1, round(S / one))
        if closed:
            n = max(N, round(n / N) * N)
        at, dirs, j = [], [], 0
        for i in range(n + 1):
            s = S * i / n
            while j < len(run) - 2 and run[j + 1] < s:
                j += 1
            at.append(P[j].lerp(P[j + 1], (s - run[j]) / max(run[j + 1] - run[j], 1e-9)))
        for i in range(n + 1):
            p, q = at[max(i - 1, 0)], at[min(i + 1, n)]
            if closed and i in (0, n):
                p, q = at[n - 1], at[1]
            dirs.append((q - p).normalized())
        keep, i = [0], 0
        while i < n:                                                                                       # as long as it stays nearly straight, and never over the end of the piece
            k = i + 1
            while k < n and k % N and k - i < long and dirs[i].angle(dirs[k + 1]) < math.radians(bend) and (at[(i + k + 1) // 2] - (at[i] + at[k + 1]) / 2).length < r * (off + 0.5 * self.lod):
                k += 1
            rest = N - i % N                                                                               # what is left of this piece, in even lengths
            if k - i < rest < 2 * (k - i):
                k = i + (rest + 1) // 2
            keep.append(k)
            i = k
        u = (V(up) if up else dirs[0].orthogonal()).normalized()
        frames = []
        for d in dirs:
            u = (u - d * u.dot(d)).normalized()
            frames.append((u.copy(), d.cross(u)))
        cols = list(range(0, K + 1, every))
        way = lambda i, k: frames[i][0] * math.cos(2 * PI * k / K) + frames[i][1] * math.sin(2 * PI * k / K)
        uv = lambda i, k: self.uvs[(pi, 0, 0, i, k)]
        with self.named(tag or name):
            for b, e in zip(keep, keep[1:]):
                ib = b % N
                ie = ib + e - b
                for k, m in zip(cols, cols[1:]):
                    self.face([at[b] + way(b, k) * r, at[b] + way(b, m) * r, at[e] + way(e, m) * r, at[e] + way(e, k) * r], [uv(ib, k), uv(ib, m), uv(ie, m), uv(ie, k)], [way(b, k), way(b, m), way(e, m), way(e, k)])
            for i, s, yes in ((0, -1, ends[0]), (n, 1, ends[1])):
                if yes and not closed:
                    c = at[i]
                    for k, m in zip(cols, cols[1:]):                                                            # nearly flat, its rim round; the end itself stays where the path ends
                        w, x = way(i, k), way(i, m)
                        ia, ic = (i % N, i % N + 1)
                        self.face([c + w * r, c + x * r, c + x * r * 0.55 + dirs[i] * s * r * 0.22, c + w * r * 0.55 + dirs[i] * s * r * 0.22], [uv(ia, k), uv(ia, m), uv(ic, m), uv(ic, k)],
                                  [w, x, (x * 0.4 + dirs[i] * s).normalized(), (w * 0.4 + dirs[i] * s).normalized()])
                        self.face([c + w * r * 0.55 + dirs[i] * s * r * 0.22, c + x * r * 0.55 + dirs[i] * s * r * 0.22, c + dirs[i] * s * r * 0.26], [uv(ia, k), uv(ia, m), uv(ic, k)],
                                  [(w * 0.4 + dirs[i] * s).normalized(), (x * 0.4 + dirs[i] * s).normalized(), dirs[i] * s])
        return at, dirs

    def netting(self, G, UV, shade, closed=False, out=None, tag="netting"):
        """A sheet of netting from a grid of points G[row][column]; UV: diamonds [row][column] or [row][column][side] at the seams of the gores; shade: colours"""
        n, K = len(G), len(G[0])
        N = [[V((0, 0, 0)) for _ in range(K)] for _ in range(n)]
        quads = [(i, k, (k + 1) % K) for i in range(n - 1) for k in range(K if closed else K - 1)]
        for i, k, m in quads:
            x = (G[i][m] - G[i][k]).cross(G[i + 1][k] - G[i][k]) + (G[i + 1][k] - G[i + 1][m]).cross(G[i][m] - G[i + 1][m])
            for p, q in ((i, k), (i, m), (i + 1, m), (i + 1, k)):
                N[p][q] = N[p][q] + x
        total = sum((N[i][k].dot(G[i][k] - V(out)) for i in range(n) for k in range(K)), 0.0) if out is not None else 1.0
        N = [[(q if total > 0 else -q).normalized() for q in r] for r in N]
        with self.named(tag):
            for i, k, m in quads:
                uv = [UV(i, k, 0), UV(i, k, 1), UV(i + 1, k, 1), UV(i + 1, k, 0)]
                self.face([G[i][k], G[i][m], G[i + 1][m], G[i + 1][k]], [(x / CELLS, y / CELLS) for x, y in uv], [N[i][k], N[i][m], N[i + 1][m], N[i + 1][k]], 1, [shade(i, k), shade(i, m), shade(i + 1, m), shade(i + 1, k)])
        return N

    def ob(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.P, [], self.T)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", [x for q in self.UV for x in q])
        for s in (SOLID, MESH)[:1 + max(self.S)]:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        me.polygons.foreach_set("material_index", self.S)
        if max(self.S):
            c = me.color_attributes.new("Color", "FLOAT_COLOR", "CORNER")
            c.data.foreach_set("color", [x for q in self.C for x in (min(q[0], 1), min(q[1], 1), min(q[2], 1), 1.0)])
        me.polygons.foreach_set("use_smooth", [True] * len(self.T))
        me.normals_split_custom_set(self.N)
        me.update()
        assert not me.validate(verbose=True), name
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def gore_uv(G, per, wide, high, rows=None, centre=None):
    """Diamonds for a closed grid cut into gores of `per` columns: across from the middle of each gore, along from the top; every second gore mirrored.
    Returns UV(row, column, side): side 1 = the right end of the face that starts at this column"""
    n, K = len(G), len(G[0])
    down = [0.0]
    for a, b in zip(G, G[1:]):
        down.append(down[-1] + sum((p - q).length for p, q in zip(a, b)) / K)
    table_ = []
    for r in G:
        row = []
        for f in range(K // per):
            run = [0.0]
            for j in range(per):
                run.append(run[-1] + (r[(f * per + j + 1) % K] - r[f * per + j]).length)
            side = 1 if f % 2 else -1
            row.append([side * (x - run[-1] / 2) / wide for x in run])
        table_.append(row)

    def UV(i, k, side):
        return table_[i][k // per][k % per + side], down[i] / high
    return UV


def turned(x_to, z_to, at):
    """Frame: Z along z_to, X as near to x_to as it can"""
    z = V(z_to).normalized()
    x = V(x_to)
    x = (x - z * x.dot(z)).normalized()
    return Matrix.Translation(V(at)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def scaled(M, x, y=None, z=None):
    y, z = x if y is None else y, x if z is None else z
    return M @ Matrix.Diagonal((x, y, z, 1.0))


def on_line(line, s):
    """Place and direction at length s of a closed line of points"""
    n, run = len(line), 0.0
    for i in range(n):
        a, b = line[i], line[(i + 1) % n]
        w = (b - a).length
        if s <= run + w or i == n - 1:
            return a.lerp(b, min(1.0, (s - run) / max(w, 1e-9))), (b - a).normalized()
        run += w


def weights(m, line, many, size, rng, out, slant=0.0, drop=0.0, off=0.0, phase=0.0, each=None):
    """Lead weights strung on a closed line; out(p) = away from the net there"""
    L = sum((a - b).length for a, b in zip(line, line[1:] + line[:1]))
    for i in range(many):
        s = (L * (i + phase) / many + rng.uniform(-0.12, 0.12) * L / many) % L
        p, d = on_line(line, s)
        o = out(p)
        d = (d + V((0, 0, -1)) * rng.uniform(-slant, slant) + o * rng.uniform(-slant, slant) * 0.5).normalized()
        k = size * rng.uniform(0.92, 1.10)
        M = turned(o, d, p + o * off + V((0, 0, -drop * rng.uniform(0.3, 1.0)))) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
        m.put("lead%d" % (i % 2), scaled(M, k))
        if each:
            each(p, d, o, k)


EYE = V((-22, -30, 0)).normalized()                                                                     # from the fist towards the player's eyes, level
ACROSS = V((-EYE.y, EYE.x, 0))                                                                          # to the right as he sees it


def tool(m, bold=False):
    """Gathered, in one fist. bold: stouter, only for the picture in the hot bar"""
    rng, lod = random.Random(87), m.lod
    fat = 1.45 if bold else 1.0
    m.put("core", Matrix())
    # outer netting, a little in front of the inner layers
    per = (6, 2, 2)[lod]
    rows = [(0.0, 0.05), (0.045, 0.30), (0.12, 0.45), (0.24, 0.55), (0.40, 0.60), (0.58, 0.65), (0.78, 0.70), (1.0, 0.70)]
    rows = rows if lod == 0 else [rows[i] for i in (0, 2, 4, 7)]
    K, top = FOLDS * per, -6.4
    at = lambda f, t, out: bundle(f, top + (hem(f) - 0.4 - top) * t, out)
    if lod < 2:
        G = [[at(FOLDS * k / K, t, o) for k in range(K)] for t, o in rows]
        wide, high = (4.3, 7.4) if bold else (2.7, 4.7)

        def shade(i, k):
            s = (k % per) / per
            deep, t = 1 - math.sin(PI * s) ** 0.7, rows[i][0]
            v = 1.0 - 0.40 * deep * (0.35 + 0.65 * t) - 0.20 * (1 - step(0.0, 0.12, t))
            wet = step(0.55, 1.0, t)
            return v * (1 - 0.16 * wet), v * (1 - 0.06 * wet), v * (1 - 0.14 * wet)
        m.netting(G, gore_uv(G, per, wide, high), shade, closed=True, out=(0, 0, -25))
    # some of it falls over the rest in loose swags, a cord along each edge
    for f0, span, low, far in ((0.10, 1.7, 0.60, 2.0), (2.25, 1.5, 0.80, 1.6), (4.05, 1.8, 0.50, 2.2), (6.05, 1.6, 0.72, 1.8)) if lod < 2 else ():
        n, r_ = (9, 6) if lod == 0 else (5, 4)
        S = []
        for i in range(r_):
            t = i / (r_ - 1)
            row = []
            for k in range(n):
                x = k / (n - 1)
                bow = math.sin(PI * x)
                fall = 0.05 + (low - 0.05) * t * (0.45 + 0.55 * bow ** 0.8)
                rr = far * bow ** 0.6 * math.sin(PI * 0.86 * t) ** 0.8 * (1 + 0.22 * math.sin(3 * PI * x + f0))
                p = at(f0 + span * x, fall, 0.12 + 0.4 * min(1, t * 4) + rr)
                q = bundle(f0 + span * x, p.z, 0.12 + 0.7 * min(1, t * 4) + rr)
                row.append(p.lerp(q, 0.5))
            S.append(row)
        # the valleys below are spanned, not followed
        for row in S:
            for _ in range(3 if lod == 0 else 1):
                row[1:-1] = [(row[k - 1] + row[k] * 2 + row[k + 1]) / 4 + (V((row[k].x, row[k].y, 0)).normalized() * 0.16 * min(1.0, (S.index(row)) / 2)) for k in range(1, n - 1)]
        run = [[0.0] for _ in S]
        for row, q in zip(S, run):
            for a_, b_ in zip(row, row[1:]):
                q.append(q[-1] + (b_ - a_).length)
        down = [[0.0] * n]
        for a_, b_ in zip(S, S[1:]):
            down.append([x + (p - q).length for x, p, q in zip(down[-1], a_, b_)])
        w, h = (4.3, 7.0) if bold else (2.9, 4.4)
        m.netting(S, lambda i, k, s, run=run, down=down: ((run[i][k + s] - run[i][-1] / 2) / w, down[i][k + s] / h), lambda i, k, n=n: (lambda v: (v, v, v * 0.97))(0.72 + 0.28 * math.sin(PI * k / (n - 1))), out=(0, 0, -20), tag="swags")
        m.rope([S[-1][k] for k in range(n)], 0.20 * fat, "cord", smooth=2, bend=50, long=99, stretch=3.2, off=1.4, tag="swag cords")
    # lead line and weights
    line = [at(FOLDS * k / (FOLDS * 6), 1.0, 0.72) for k in range(FOLDS * 6)]
    away = lambda p: V((p.x, p.y, 0)).normalized()
    if lod == 0:
        m.rope(line, 0.34 * fat, "rope", every=2, smooth=2, closed=True, bend=55, stretch=1.5, off=0.8, tag="lead line")
    elif lod == 1:
        m.rope(line[::2], 0.36, "rope", every=2, smooth=1, closed=True, bend=60, tag="lead line")
    else:
        line = line[::3]                                                                                      # the weights sit on the line that is drawn
        straight(m, line, 0.36)
    weights(m, line, (17 if bold else 30, 30, 15)[lod], (1.9 if bold else 1.18, 1.18, 1.6)[lod], rng, away, slant=0.42, drop=0.55, off=0.10)
    # the neck: three turns of rope below the fist, knotted towards the player
    m.put("band", scaled(Matrix.Translation((0, 0, -6.0)) @ Matrix.Rotation(0.4, 4, "Z"), 0.98 * (1.12 if bold else 1), None, 0.86))
    if lod < 2:
        k = EYE * 3.45 + V((0, 0, -6.0))
        m.put("knot", scaled(turned((0, 0, 1), EYE, k), 0.72 * fat, None, 0.60 * fat))
        m.rope([k + ACROSS * 0.3, k + ACROSS * 1.1 + EYE * 0.5 + V((0, 0, -1.3)), k + ACROSS * 1.5 + EYE * 0.9 + V((0, 0, -3.4)), k + ACROSS * 1.1 + EYE * 1.6 + V((0, 0, -5.6))], 0.36 * fat, "rope", ends=(False, True), tag="rope ends")
        m.rope([k - ACROSS * 0.3, k - ACROSS * 1.2 + EYE * 0.4 + V((0, 0, -1.0)), k - ACROSS * 1.7 + EYE * 0.8 + V((0, 0, -2.6)), k - ACROSS * 1.5 + EYE * 1.2 + V((0, 0, -4.2))], 0.36 * fat, "rope", ends=(False, True), tag="rope ends")
    # the ring, and the rope that comes out of it
    m.put("horn", scaled(Matrix.Translation((0, 0, 6.0)) @ Matrix.Rotation(0.10, 4, "X") @ Matrix.Rotation(-0.08, 4, "Y"), 1.0 * (1.12 if bold else 1)))
    r = 0.56 * (1.25 if bold else 1)
    m.rope([(0.1, 0.1, 4.6), (0.0, 0.0, 6.2), (0.05, 0.0, 7.6), (0.0, 0.1, 9.0)], r, "rope", tag="coil")
    m.rope([(-0.9, 0.5, 5.2), (-0.8, 0.4, 6.4), (-0.6, 0.3, 7.6), (-0.4, 0.3, 9.0)], r, "rope", tag="coil")
    base, tie = V((0, 0, 8.5)), V((0, 0, 8.6))
    #        turned round z, how far its top leans away from the player, height, width, moved
    loops = ((-0.70, 3.9, 6.6, 10.4, 0.6), (-0.28, 1.5, 7.6, 11.6, 0.3), (0.10, -0.3, 7.0, 13.4, 0.0), (0.42, -2.3, 7.4, 11.0, -0.4), (0.16, 6.2, 5.2, 9.8, 0.5))
    if bold:
        loops = loops[1:4]
    for j, (yaw, lean, high, wide, move) in enumerate(loops[:3] if lod == 2 else loops):
        turn = Matrix.Rotation(yaw, 3, "Z")
        u, back = turn @ ACROSS, turn @ -EYE
        P = []
        for i in range(15):                                                                                   # straight up out of the binding, then out and over
            t = 2 * PI * i / 14
            x = math.sin(t) * (abs(math.sin(t / 2)) ** 0.9) * wide / 2 * 1.10
            h = (1 - math.cos(t)) / 2
            P.append(base + back * (move * 0.8 + lean * h ** 1.5 + 0.45 * math.sin(2 * t + j)) + u * (x + 0.55 * math.sin(t / 2 + j) + 0.35 * math.cos(t / 2)) + V((0, 0, h ** 0.80 * high - 0.6)))
        m.rope(P, r, "rope", smooth=5, bend=(21, 46, 80)[lod], off=0.22, long=(5, 8, 8)[lod], tag="coil")
    m.put("whip", scaled(turned(EYE, (0.05, 0, 1), tie), 1.42, None, 0.92))
    if lod < 2:
        m.put("toggle", scaled(turned(EYE, ACROSS + V((0, 0, 0.20)), tie + EYE * 2.75 + V((0, 0, -0.1))), 1.0 * (1.15 if bold else 1)))
        for s in (-0.42, 0.42):                                                                               # the cord that ties it on
            c, x = tie + EYE * 1.75 + ACROSS * s, EYE * 2.15
            m.rope([c + x * math.cos(t) + V((0, 0, 1)) * 1.02 * math.sin(t) for t in [2 * PI * i / 9 for i in range(9)]], 0.17, "cord", closed=True, smooth=3, bend=50, tag="cords")
        m.rope([tie + ACROSS * 1.5, tie + ACROSS * 3.6 + EYE * 0.6 + V((0, 0, 0.4)), tie + ACROSS * 5.4 + EYE * 1.0 + V((0, 0, -1.4)), tie + ACROSS * 6.0 + EYE * 1.2 + V((0, 0, -4.4))], r * 0.9, "rope", ends=(False, True), tag="rope ends")
        m.put("whip", scaled(turned(EYE, ACROSS * 0.15 + V((0, 0, -1)), tie + ACROSS * 5.95 + EYE * 1.18 + V((0, 0, -3.5))), 0.42 * r / 0.56, None, 0.55))


def hand_rope(m):
    """What stays in the fist while the net is out: a loose coil, and the end that runs to the net"""
    lod, r = m.lod, 0.56
    #        turned, lowest z, width, swung out of the plane, lean of its lowest point
    loops = ((-0.30, -21.5, 13.4, 1.6, 0.8), (0.14, -18.4, 11.8, 0.4, -1.3), (0.44, -20.6, 14.0, -0.8, 0.5), (-0.06, -16.0, 11.4, -1.7, 1.2))
    ring = [(1.42 * math.cos(2 * PI * k / 7 + 0.2), 1.42 * math.sin(2 * PI * k / 7 + 0.2)) for k in range(7)] + [(0.05, 0.05)]                                # where the strands lie in the fist
    spots, order = ring, ((3, 6), (2, 5), (4, 0), (7, 1))
    u0, n0 = ACROSS, -EYE
    place = lambda i, z: u0 * spots[i][0] + n0 * spots[i][1] + V((0, 0, z))
    P = []
    for j, ((yaw, low, wide, out, lean), (i0, i1)) in enumerate(zip(loops, order)):
        turn = Matrix.Rotation(yaw, 3, "Z")
        u, n = turn @ u0, turn @ n0
        # left strand down, round, right strand up; over the top of the fist to the next
        P += [place(i0, 2.6), place(i0, -3.6)]
        mid = -4.0
        for t in (0.13, 0.27, 0.40, 0.50, 0.60, 0.73, 0.87):
            w = PI * 2 * t
            x = -math.sin(w) * abs(math.sin(w / 2)) ** 0.35 * wide / 2 * 1.03
            z = mid + (low - mid) * (1 - math.cos(w)) / 2
            P.append(u * (x + lean * math.sin(w / 2) ** 4) + n * (out * math.sin(w / 2) ** 2 + 0.5 * math.sin(2 * w + j)) + V((0, 0, z)))
        P += [place(i1, -3.6), place(i1, 2.6)]
        if j < len(loops) - 1:
            a, b = place(i1, 0), place(order[j + 1][0], 0)
            P.append((a + b) / 2 * 1.02 + V((0, 0, 4.3 + 0.35 * (j % 2))))
    m.rope(P, r, "rope", smooth=6, bend=(38, 58, 95)[lod], off=0.60, stretch=1.35, tag="coil")
    # the free end: up out of the fist and forwards. It ends in FREE_END, looking forwards
    e = V(FREE_END)
    m.rope([(0.35, 0.10, -1.5), (0.40, 0.10, 2.2), (0.95, 0.06, 4.7), (2.7, 0.02, 5.75), (4.6, 0.0, 5.45), e], r, "rope", smooth=6, bend=(26, 45, 70)[lod], long=6, ends=(True, True), tag="free end")
    if lod < 2:
        m.put("whip", scaled(turned((0, 0, 1), (1, 0, -0.30), e + V((-0.75, 0, 0.21))), 0.405, None, 0.52))


OPEN_R, OPEN_DROP, GORES = 220.0, 45.0, 12


def open_at(t, r):
    """The spread net: t = angle in gores, r = 0 .. 1 from the ring to the rim"""
    a, s = 2 * PI * t / GORES, fract(t)
    sag = math.sin(PI * s) if 0 < s < 1 else 0.0
    much = 1 + 0.6 * math.sin(math.floor(t) * 2.4)
    rr = OPEN_R * r * (1 - 0.017 * much * sag * r ** 2 + 0.012 * math.sin(3 * a + 0.7) * r + 0.008 * math.sin(5 * a) * r)                 # the rim hangs between the cords
    z = -OPEN_DROP * r ** 1.75 + r * (1 - 0.35 * r) * (2.6 - 6.4 * sag) - 1.3 + 1.6 * math.sin(2 * a + 1) * r * (1 - r)
    a += 0.055 * math.sin(4.2 * r + 2.3 * a) * r + 0.03 * math.sin(7 * r + 3 * a) * r                          # no cord lies quite straight
    return V((rr * math.cos(a), rr * math.sin(a), z))


def net_open(m):
    lod, rng = m.lod, random.Random(5)
    per = (4, 2, 1)[lod]
    rows = ((0.010, 0.10, 0.225, 0.36, 0.50, 0.64, 0.77, 0.89, 1.0), (0.010, 0.16, 0.38, 0.62, 0.83, 1.0), (0.010, 0.33, 0.70, 1.0))[lod]
    K = GORES * per
    G = [[open_at(k / per, r) for k in range(K)] for r in rows]

    def shade(i, k):
        s, r = (k % per) / per, rows[i]
        v = 1.0 - (0.34 * (1 - math.sin(PI * s)) if per > 1 else 0.15) * (0.4 + 0.6 * r) - 0.18 * step(0.12, 0.0, r)
        v *= 0.94 + 0.06 * math.sin(k * 2.1 + i * 1.7)
        wet = step(0.6, 1.0, r)
        return v * (1 - 0.15 * wet), v * (1 - 0.03 * wet), v * (1 - 0.12 * wet)
    m.netting(G, gore_uv(G, per, 5.0, 6.0), shade, closed=True, out=(0, 0, -400))
    if lod < 2:
        for t in range(GORES):
            straight(m, [open_at(t, r) + V((0, 0, 0.25)) for r in ((0.026,) + rows[1:] if lod == 0 else (0.026, 0.38, 0.83, 1.0))], 0.80, "cord", False, 4, "long cords")
    line = [open_at(k / 4, 1.0) for k in range(GORES * 4)]
    line = line[::(1, 2, 4)[lod]]                                                                             # the weights sit on the line that is drawn
    straight(m, line, (1.05, 1.1, 1.3)[lod], sides=(6, 3, 3)[lod])
    weights(m, line, 36, 3.7, rng, lambda p: V((p.x, p.y, 0)).normalized(), slant=0.14, drop=0.6, off=0.2, phase=0.5)
    m.put("horn", scaled(Matrix.Translation((0, 0, -0.9)), 2.15, None, 1.9))
    m.put("knot", scaled(Matrix.Translation((0, 0, 0.6)), 2.25, None, 2.0))


def straight(m, line, r, name="rope", closed=True, sides=3, tag="lead line"):
    """A rope from point to point, the piece drawn out over each length: for long ropes that nobody sees from near"""
    (R, L, K, N), pi, n = TILE[name], m.a.moulds[name][0], len(line)
    ring, w = [], K // sides
    for i, p in enumerate(line):
        d = (line[(i + 1) % n if closed else min(i + 1, n - 1)] - line[i - 1 if closed else max(i - 1, 0)]).normalized()
        u = V((0, 0, 1)) - d * d.z
        u.normalize()
        o = d.cross(u)
        ring.append([(p + q * r, q) for q in (u * math.cos(2 * PI * k / sides) + o * math.sin(2 * PI * k / sides) for k in range(sides + 1))])
    with m.named(tag):
        for A, B in zip(ring, ring[1:] + (ring[:1] if closed else [])):
            for k in range(sides):
                q = [A[k], A[k + 1], B[k + 1], B[k]]
                m.face([x[0] for x in q], [m.uvs[(pi, 0, 0, i, c)] for i, c in ((0, w * k), (0, w * k + w), (N, w * k + w), (N, w * k))], [x[1] for x in q])


# the full net: radius and height down its side; the mouth is tied below the belly, the hem with the weights stands out under it
SACK = [(2.2, -1.6), (2.7, -4.2), (4.6, -8.6), (9.2, -15.0), (16.8, -23.5), (25.6, -33.5), (33.0, -44.0), (37.6, -54.5), (39.2, -64.0), (37.6, -72.6), (32.2, -79.6), (24.0, -84.6), (14.6, -87.2), (7.6, -88.3), (4.6, -89.4)]
RUFF = [(4.8, -90.0), (9.0, -90.6), (15.6, -91.4)]
FISH = [(0.4, -62, 0.3, 3.0), (1.5, -48, -0.5, 2.6), (2.35, -68, 0.9, 3.1), (3.3, -53, 0.1, 2.9), (4.1, -71, -0.6, 2.7), (4.95, -58, 0.7, 3.2), (5.8, -45, -0.2, 2.4), (0.95, -77, -0.3, 2.3), (2.9, -36, 0.5, 2.0), (5.3, -76, 0.2, 2.4), (3.8, -40, -0.8, 1.9), (0.1, -40, 0.6, 2.0)]


def sack_at(t, v):
    """t = angle in gores, v = place along SACK (0 .. len - 1)"""
    a, s = 2 * PI * t / GORES, fract(t)
    i = min(int(v), len(SACK) - 2)
    q = [SACK[max(i - 1, 0)], SACK[i], SACK[i + 1], SACK[min(i + 2, len(SACK) - 1)]]
    u = v - i
    r, z = (0.5 * (2 * b + (c - a_) * u + (2 * a_ - 5 * b + 4 * c - d) * u * u + (3 * b - a_ - 3 * c + d) * u ** 3) for a_, b, c, d in zip(*q))
    crest = math.sin(PI * s) ** 0.8 if 0 < s < 1 else 0.0
    deep = 0.30 * step(9, 1.5, v) + 0.075 + 0.30 * step(10.5, 13.5, v)                                         # the long cords cut in, most where it is gathered
    r *= 1 - deep * (1 - crest) + 0.02
    lump = 0.0
    for fa, fz, tilt, much in FISH:                                                                            # they press from inside
        x, y = math.remainder(a - fa, 2 * PI) * max(r, 8), z - fz
        x, y = x * math.cos(tilt) + y * math.sin(tilt), -x * math.sin(tilt) + y * math.cos(tilt)
        lump += 1.25 * much * math.exp(-(x / 12.0) ** 2 - (y / 7.2) ** 2)
    r += lump * step(4, 24, r)
    lean = V((1.2 * math.sin(z * 0.035), -0.9 * math.sin(z * 0.03 + 0.6), 0)) * step(-5, -40, z) * step(-90, -70, z)
    return V((r * math.cos(a), r * math.sin(a), z - 1.2 * (crest * step(20, 38, r)))) + lean


def net_full(m):
    lod, rng = m.lod, random.Random(9)
    per = (4, 2, 1)[lod]
    rows = ([i for i in range(len(SACK))] + [4.5, 5.5, 6.5, 7.5, 8.5, 9.5], [0, 1, 3, 5, 6.5, 8, 9.5, 11, 12.4, 14], [0, 2.4, 5, 8, 10.6, 14])[lod]
    rows = sorted(rows)
    K = GORES * per
    G = [[sack_at(k / per, v) for k in range(K)] for v in rows]

    def shade(i, k):
        s, v = (k % per) / per, rows[i]
        deep = (1 - math.sin(PI * s)) if per > 1 else 0.4
        x = 1.0 - 0.30 * deep - 0.25 * step(4.5, 0.5, v) - 0.30 * step(9.5, 13.5, v)
        wet = step(5, 11, v)
        return x * (1 - 0.16 * wet), x * (1 - 0.04 * wet), x * (1 - 0.10 * wet)
    m.netting(G, gore_uv(G, per, 4.6, 5.4), shade, closed=True, out=(0, 0, -55))
    # the hem below the tied mouth: folds that fan out
    def ruff(t, j):
        a = 2 * PI * t / GORES
        r, z = RUFF[j]
        w = j / 2
        r *= 1 + w * (0.16 * math.sin(3 * a + 1.0) + 0.10 * math.sin(5 * a))
        return V((r * math.cos(a + 0.12 * w), r * math.sin(a + 0.12 * w), z + w * (2.2 * math.sin(PI * t) ** 2 - 1.6 + 1.3 * math.sin(2 * a + 2))))
    Q = [[ruff(k / per, j) for k in range(K)] for j in range(3)]
    m.netting(Q, gore_uv(Q, per, 4.6, 5.4), lambda i, k: (0.62 + 0.10 * i,) * 3, closed=True, out=(0, 0, -70), tag="ruff")
    line = [ruff(k / 4, 2) for k in range(GORES * 4)]
    if lod == 0:
        m.rope(line, 0.62, "rope", smooth=1, closed=True, every=2, bend=40, tag="lead line")
    else:
        line = line[::2] if lod == 1 else line[::4]
        straight(m, line, 0.75)
    away = lambda p: V((p.x, p.y, 0)).normalized()
    weights(m, line, (26, 26, 13)[lod], (2.35, 2.35, 3.2)[lod], rng, away, slant=0.45, drop=1.0, off=0.3)
    down = ((0.6, 1.8, 3, 4.2, 5.4, 6.6, 7.8, 9, 10, 11, 12, 13, 14), (0.6, 3.5, 6.5, 9.2, 11.6, 14), (0.6, 5))[lod]       # far off only the neck, where the diamonds are too narrow
    for t in range(GORES):
        pts = [sack_at(t, v) for v in down]
        straight(m, [p + V((p.x, p.y, 0)).normalized() * 0.25 for p in pts], 0.52 if lod == 0 else 0.62, "cord", False, 4, "long cords")
    m.put("band", scaled(Matrix.Translation((0, 0, -89.6)), 1.72, None, 1.05))
    m.put("knot", scaled(Matrix.Translation((0, 0, -89.8)), 3.1, None, 2.6))
    m.put("band", scaled(Matrix.Translation((0, 0, -5.0)) @ Matrix.Rotation(1.0, 4, "Z"), 1.10, None, 1.0))
    m.put("horn", scaled(Matrix.Translation((0, 0, -1.3)) @ Matrix.Rotation(0.06, 4, "X"), 1.35, None, 1.30))
    m.put("knot", scaled(Matrix.Translation((0, 0, 0.3)), 1.55, None, 1.45))


MAKE = {"SM_Tool_Net": tool, "SM_Tool_NetRope": hand_rope, "SM_Net_Open": net_open, "SM_Net_Full": net_full}


def export(a, uvs, nrm, folder, only=MODELS):
    os.makedirs(folder, exist_ok=True)
    for name in only:
        counts = []
        for lod in range(3):
            m = Model(a, uvs, nrm, lod)
            MAKE[name](m)
            full = name + ("_LOD%d" % lod if lod else "")
            ob = m.ob(full)
            g.pick(ob)
            bpy.ops.export_scene.fbx(filepath=os.path.join(folder, full + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                     colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
            counts.append(len(m.T))
            if not lod:
                q = [v.co * 100 for v in ob.data.vertices]
                print("[G87] %s in Unreal: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (name, min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q)))
                print("[G87]   %s" % ", ".join("%s %d" % (k, v) for k, v in m.count.items()))
            bpy.data.objects.remove(ob)
        print("[G87] %s triangles %s" % (name, counts))


# -- the netting's own picture ------------------------------------------------------------------------------------------------------------------------
def mesh_picture(folder, size=512):
    """Knotted diamonds: CELLS x CELLS of them, drawn four times as large. Colour under the holes too, so that the small mips do not go dark; alpha = the cords"""
    n = size * 4
    x = (np.arange(n) + 0.5) / n * CELLS
    u, v = np.meshgrid(x, x)
    rng = np.random.default_rng(87)

    def fbm(lo, hi, power=1.2, stretch=(1, 1)):
        f = np.fft.fftfreq(n) * n
        R = np.hypot(*np.meshgrid(f * stretch[0], f * stretch[1]))
        q = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n)).astype(np.float32)) * ((R > lo) & (R < hi)) / np.maximum(R, 1) ** power).real
        q = (q - q.mean()) / q.std()
        return np.clip(q * 0.22 + 0.5, 0, 1).astype(np.float32)
    bend = 0.030 * np.sin(2 * PI * (v / CELLS * 3 + 0.1)) * np.sin(2 * PI * u / CELLS * 2) + 0.018 * np.sin(2 * PI * (u / CELLS * 5 + 0.3))
    r = 0.050                                                                                                # half the cord in diamonds: 0.5 cm thick where a diamond is 5 cm
    h, tone, lay = np.full((n, n), -1.0, np.float32), np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    for s in (1, -1):
        c = u + s * v + bend * (1 if s > 0 else -1)
        line = np.round(c)
        d = (c - line) / math.sqrt(2)
        e = (u - s * v) / 2                                                                                  # along the cord, 1 from knot to knot over two halves
        thick = r * (1 + 0.10 * np.sin(2 * PI * (e * 2 + line * 0.37)))
        q = np.sqrt(np.maximum(1 - (d / thick) ** 2, 0))
        tw = np.sin(2 * PI * (e * 13 + d / thick * 0.42 * s))
        z = r * (q * (1 + 0.20 * tw) + 0.0 * s)
        on = (np.abs(d) < thick) & (z > h)
        h[on], tone[on], lay[on] = z[on], (0.5 + 0.5 * np.sin(line * 12.9898 + s * 3.1))[on], tw[on]
    # knots where two cords cross: a fat round one with a turn lying over it
    kx, ky = np.round(u + v), np.round(u - v)
    p, q = (kx + ky) / 2, (kx - ky) / 2
    du, dv = u + bend * 0.7 - p, v - q
    wild = np.sin(p * 3.7 + q * 5.1)
    ang = np.arctan2(dv, du) + 0.5 * wild
    rho = np.hypot(du * (1.0 + 0.10 * wild), dv * 0.86)
    kr = 0.128 * (1 + 0.07 * np.sin(3 * ang + wild * 4))
    dome = np.sqrt(np.maximum(1 - (rho / kr) ** 2, 0))
    groove = np.cos(2 * PI * (rho / kr * 1.25 + ang / (2 * PI)))                                             # the cord goes round in it like a snail
    z = 0.090 * dome * (1 + 0.16 * groove)
    on = (rho < kr) & (z > h)
    h[on], tone[on], lay[on] = z[on], (0.5 + 0.5 * wild)[on], groove[on]
    knot = np.clip((kr - rho) / 0.03, 0, 1)
    mask = (h > 0.0).astype(np.float32)
    fine, patch, wash = fbm(40, 500, 0.8), fbm(1, 26, 1.0), fbm(1, 7, 1.0)
    base = np.maximum(h, 0) + mask * 0.004 * fine
    # slope in texels -> normal, green looks down as Unreal wants it (rows run upwards here)
    gx, gy = ((np.roll(base, -1, ax) - np.roll(base, 1, ax)) * (n / CELLS) / 2 for ax in (1, 0))
    L = np.stack([-gx * 0.85, -gy * 0.85, np.ones_like(gx)], -1) * np.where(mask[..., None] > 0, 1, 0) + np.array([0, 0, 1e-3])
    col = lambda c: np.array(lin(c)[:3], dtype=np.float32)
    lerp = lambda a, b, t: a + (b - a) * t[..., None]
    c = lerp(col("#C08B4B"), col("#976633"), np.clip(tone * 0.6 + patch * 0.7 - 0.15, 0, 1))
    c = lerp(c, col("#DFB575"), np.clip(lay, 0, 1) * np.clip((fine - 0.35) * 2.4, 0, 1) * 0.60)
    c = lerp(c, col("#5A3A1A"), np.clip(-lay - 0.05, 0, 1) * 0.70)
    c = lerp(c, col("#74432A"), knot * 0.30)
    c = lerp(c, col("#6F7D45"), np.clip((wash - 0.46) * 3.2, 0, 1) * (0.22 + 0.40 * np.clip(fine * 1.4 - 0.2, 0, 1)))                                       # weed
    c = c * (0.50 + 0.50 * np.clip(base / (r * 0.75), 0, 1))[..., None] * (0.86 + 0.28 * fine)[..., None]                                              # round: darker towards its sides
    k4 = lambda a: a.reshape(size, 4, size, 4, -1).mean((1, 3))
    m4 = k4(mask[..., None])
    c4 = k4(c * mask[..., None]) / np.maximum(m4, 1e-4)
    N4 = k4(L)
    # outwards into the holes
    bad = m4[..., 0] < 0.02
    mean = (c * mask[..., None]).sum((0, 1)) / mask.sum()
    c4[bad] = mean
    for _ in range(6):
        near, many = np.zeros_like(c4), np.zeros((size, size, 1))
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            ok = ~np.roll(bad, (dy, dx), (0, 1))[..., None]
            near += np.roll(c4, (dy, dx), (0, 1)) * ok
            many += ok
        new = bad & (many[..., 0] > 0)
        c4[new] = (near / np.maximum(many, 1))[new]
        bad = bad & ~new
    N4 = N4 + np.array([0, 0, 1.0]) * (1 - m4)
    N4 /= np.linalg.norm(N4, axis=-1, keepdims=True)
    os.makedirs(folder, exist_ok=True)
    for name, rgb, al, data in (("T_Net_Mesh_BC", g.encode(c4), m4[..., 0], False), ("T_Net_Mesh_N", np.stack([N4[..., 0] * 0.5 + 0.5, 0.5 - N4[..., 1] * 0.5, N4[..., 2] * 0.5 + 0.5], -1), np.ones((size, size)), True)):
        im = bpy.data.images.new(name, size, size, alpha=True)
        im.alpha_mode = "CHANNEL_PACKED"
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(np.dstack([np.clip(rgb, 0, 1), al]).astype(np.float32).ravel())
        im.filepath_raw, im.file_format = os.path.join(folder, name + ".png"), "PNG"
        im.save()
    print("[G87] netting: the cords cover %.0f %%" % (100 * mask.mean()))
    al, keep = m4[..., 0], (m4[..., 0] > CLIP).mean()
    for lv in range(1, 7):                                                                                   # what Unreal does with the small mips when it keeps their coverage
        al = al.reshape(al.shape[0] // 2, 2, -1, 2).mean((1, 3))
        k = sorted(al.ravel())[int((1 - keep) * al.size) if int((1 - keep) * al.size) < al.size else -1]
        print("[G87]   mip %d (%d px a diamond): covers %.0f %% as it is, alpha times %.2f keeps %.0f %%" % (lv, al.shape[0] // CELLS, 100 * (al > CLIP).mean(), CLIP / max(k, 1e-3), 100 * keep))


# -- pictures ---------------------------------------------------------------------------------------------------------------------------------------------
def looks(folder, mip=0):
    """The two materials, as the game builds them"""
    solid = bpy.data.materials.new("Baked")
    net = bpy.data.materials.new("Netting")
    for m, short, keys in ((solid, "T_Tool_Net", ("BC", "N", "ORM")), (net, "T_Net_Mesh", ("BC", "N"))):
        m.use_nodes = True
        nt = m.node_tree
        new = lambda t, **kw: [setattr(x, k, v) or x for x in [nt.nodes.new("ShaderNode" + t)] for k, v in (kw or {"label": ""}).items()][-1]
        bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        tx = {}
        for k in keys:
            tx[k] = new("TexImage")
            tx[k].image = bpy.data.images.load(os.path.join(folder, "%s_%s.png" % (short, k)), check_existing=False)
            tx[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
            if k == "BC" and m is net:
                tx[k].image.alpha_mode = "CHANNEL_PACKED"
        q, c, i, nm = new("SeparateColor"), new("CombineColor"), new("Math", operation="SUBTRACT"), new("NormalMap")
        i.inputs[0].default_value = 1.0
        for p, r in ((tx["N"].outputs[0], q.inputs[0]), (q.outputs[0], c.inputs[0]), (q.outputs[1], i.inputs[1]), (i.outputs[0], c.inputs[1]), (q.outputs[2], c.inputs[2]), (c.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
            nt.links.new(p, r)
        if m is solid:
            s = new("SeparateColor")
            for p, r in ((tx["BC"].outputs[0], bs.inputs["Base Color"]), (tx["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"])):
                nt.links.new(p, r)
        else:
            vc, mul, cut = new("VertexColor"), new("VectorMath", operation="MULTIPLY"), new("Math", operation="GREATER_THAN")
            cut.inputs[1].default_value = CLIP
            for p, r in ((tx["BC"].outputs[0], mul.inputs[0]), (vc.outputs[0], mul.inputs[1]), (mul.outputs[0], bs.inputs["Base Color"]), (tx["BC"].outputs[1], cut.inputs[0]), (cut.outputs[0], bs.inputs["Alpha"])):
                nt.links.new(p, r)
            bs.inputs["Roughness"].default_value = 0.85
    return {SOLID: solid, MESH: net}


def bring(name, folder, mats, M=None, lod=0, unit=100.0):
    """A finished file as the game gets it, in cm"""
    was = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(folder, name + ("_LOD%d" % lod if lod else "") + ".fbx"))
    obs = [o for o in bpy.data.objects if o not in was]
    for o in obs:
        for s in o.material_slots:
            s.material = mats[s.material.name.split(".")[0]]
        o.matrix_world = (M or Matrix()) @ Matrix.Scale(unit, 4) @ o.matrix_world
    return obs


def fist(col="#C4622F"):
    """A rough hand, only to judge what it hides"""
    m = g.plain_look("skin", col, 0.6)
    for z in (-3.1, -1.05, 1.0, 3.0):
        pts = [V((math.cos(t) * 3.55, math.sin(t) * 3.55, z)) for t in [-2.6 + 4.3 * i / 14 for i in range(15)]]
        cu = bpy.data.curves.new("finger", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 1.05, 5
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, q in zip(sp.points, pts):
            p.co = (q.x, -q.y, q.z, 1)
        o = bpy.data.objects.new("finger", cu)
        cu.materials.append(m)
        bpy.context.scene.collection.objects.link(o)


#            eye, aim, lens; UNREAL's axes, cm
VIEWS = {"SM_Tool_Net": {"eyes": ((-30, -40, 44), (3, 2, -4), 40), "near": ((-20, -27, 27), (0, 0, 5), 55), "side": ((-60, -120, 10), (0, 0, -16), 60), "back": ((96, 88, 30), (0, 0, -16), 60), "below": ((-50, -50, -90), (0, 0, -25), 50), "hem": ((-40, -56, -24), (0, 0, -36), 55)},
         "SM_Tool_NetRope": {"eyes": ((-30, -40, 44), (3, 2, -4), 45), "side": ((-34, -70, 4), (0, 0, -8), 60), "front": ((50, -44, 14), (1, 0, -6), 60)},
         "SM_Net_Open": {"above": ((-420, -420, 330), (0, 0, -30), 40), "low": ((-560, -260, 40), (0, 0, -20), 45), "middle": ((-52, -66, 62), (0, 0, -4), 45), "rim": ((-300, -90, 40), (-205, 0, -40), 50), "under": ((-300, -260, -240), (0, 0, -20), 35)},
         "SM_Net_Full": {"side": ((-180, -210, 10), (0, 0, -46), 55), "top": ((-70, -84, 50), (0, 0, -14), 45), "bottom": ((-90, -120, -120), (0, 0, -78), 50), "eyes": ((-90, -60, 90), (0, 0, -40), 40)}}


def look(folder, names, views, lod=0, hand=False, size=(900, 900), samples=48):
    for n in names:
        for v in views:
            if v not in VIEWS[n]:
                continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bring(n, folder[0], looks(folder[1]), lod=lod)
            if hand and n.startswith("SM_Tool"):
                fist()
            g.VIEWS = VIEWS[n]
            bpy.context.scene.cycles.transparent_max_bounces = 32
            g.shoot([v], n[3:] + ("_LOD%d" % lod if lod else ""), size, samples)


def icon(a, uvs, nrm, folder, path):
    """In the manner of the chainsaw's picture; the net is drawn stouter than the model: fewer and larger diamonds, weights and loops, to be clear at 50 px"""
    see, was = g.camera, g.stage

    def camera(sc, eye, aim, lens):
        c = see(sc, (-66, -120, 18), (0, 0, -15), 70)
        c.rotation_euler.rotate_axis("Z", math.radians(28 + 20))                                               # takes back the turn that g.icon adds, then its own
        return c

    def stage(*_):
        m = Model(a, uvs, nrm, 0)
        tool(m, True)
        ob = m.ob("Icon")
        mats = looks(folder)
        for s in ob.material_slots:
            s.material = mats[s.material.name]
        ob.matrix_world = Matrix.Diagonal((112, 112, 88, 1))
        bpy.context.scene.cycles.transparent_max_bounces = 32
    g.camera, g.stage = camera, stage
    try:
        g.icon(a, path)
    finally:
        g.camera, g.stage = see, was


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    draft = "draft" in args
    pics = os.path.join(PREVIEW, "Draft") if draft else os.path.join(OUT, "Textures")
    files = pics if draft else OUT
    only = [n for n in MODELS if n in args] or list(MODELS)
    if "mesh" in args or "bake" in args or not os.path.exists(os.path.join(pics, "T_Net_Mesh_BC.png")):
        mesh_picture(pics)
    a = uvs = nrm = None
    if {"bake", "export", "icon"} & set(args):
        a = kit()
        uvs, nrm = g.bake(a, 1024, 5 if draft else 14, pics, 1 if draft else 2) if "bake" in args else g.bake(a, 1024, 0, None)
    if {"bake", "export"} & set(args):
        export(a, uvs, nrm, files, only)
    if "icon" in args:
        icon(a, uvs, nrm, pics, os.path.join(PREVIEW, "icon.png") if draft else ICON)
    views = next((x[5:].split(",") for x in args if x.startswith("look=")), [])
    if views:
        look((files, pics), only, views, next((int(x[4:]) for x in args if x.startswith("lod=")), 0), "hand" in args)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
