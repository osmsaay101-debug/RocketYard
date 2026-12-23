"""
G-83: the soil vacuum, a scrap-built machine the prisoner holds in both hands; it sucks the brown soil out of the wall of the mine.

  SourceArt/Art/Tools/SoilVacuum/  SM_SoilVacuum (body: baked set + thin glass), _Fan, _Needle (the same baked set), _Soil (soil of the mine),
                                   each with _LOD1 and _LOD2; Textures/T_SoilVacuum_BC/_N/_ORM and T_SoilVacuum_Glass (R dirt, G streaks, B scratches)
  SourceArt/UI/Theme/IronBrass/T_Icon_IB_SoilVacuum.png        picture for the hot bar

Everything is written down in UNREAL's axes and centimetres (+X mouth, +Y right, +Z up, origin = middle of the right fist on the rear grip) and is
mirrored on its way into Blender. Every part is a grid of rings, and it exists twice: a light one for the game and a rich one (finer, with rivets, weld
beads, tape, tick marks) that is baked onto it. The far models leave out rings, columns and small parts of the light one, so they fit the same pictures.

  blender --background --factory-startup --python Tools/Blender/build_soil_vacuum_g83.py -- [draft] [bake] [export] [look=rear,left,front,gauge] [icon] [rich]
     bake    pictures and models (draft: small and quick, into Saved/)     look   pictures of the finished model -> Saved/SoilVacuumPreview
     export  models only, the pictures stay                                rich   the pictures show the rich model with its shaders
"""
import math
import os
import random
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dorm_detail_kit import ROOT, _gpu, lin  # noqa: E402

PI, V = math.pi, Vector
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "SoilVacuum")
PREVIEW = os.environ.get("SOILVAC_PREVIEW", os.path.join(ROOT, "Saved", "SoilVacuumPreview"))
ICON = os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_SoilVacuum.png")
AXIS_Z, R = 3.0, 9.0                                     # the drum: height of its axis, radius
JAR = V((18.5, 1.0, 12.6))                               # middle of the jar's floor
DIAL, TILT = V((9.5, -4.5, 13.5)), math.radians(35)      # gauge: middle of the dial, how far it leans back
FAN = V((10.0, 0.0, 3.0))
TOL = (0.0, 0.29, 0.50)                                  # how far a ring may lie beside the line of its neighbours to be left out
PIECES = ("Body", "Fan", "Needle", "Soil")

# -- looks -------------------------------------------------------------------------------------------------------------
# kind: paint (chips off at the edges, red primer, then steel) | metal | plain. a, b two tones, under = where it is worn
STY = {
    "paint": dict(kind="paint", a="#DFA544", b="#C98634", fade="#EBCB8E", under="#A3A5A2", wear=0.50, rough=0.50),
    "paint_red": dict(kind="paint", a="#C25136", b="#9C3A26", fade="#D8856A", under="#A3A5A2", wear=0.60, rough=0.46),
    "steel": dict(kind="metal", a="#A2A8A9", b="#838A8C", under="#E0E3E2", wear=0.7, rough=0.42, metal=0.42, rust=0.30),
    "dark": dict(kind="metal", a="#7B7F82", b="#5F6467", under="#C9CCCB", wear=0.80, rough=0.48, metal=0.28, rust=0.30),
    "tin": dict(kind="metal", a="#B4B9B8", b="#979E9E", under="#E6E8E6", wear=0.6, rough=0.44, metal=0.42, rust=0.35),
    "blade": dict(kind="metal", a="#B9B6A8", b="#8F8D82", under="#E6E5DE", wear=0.7, rough=0.42, metal=0.45, rust=0.30),
    "exhaust": dict(kind="metal", a="#8A6249", b="#5D4538", under="#B9AFA4", wear=0.5, rough=0.58, metal=0.45, rust=0.75),
    "brass": dict(kind="metal", a="#D9AC55", b="#AE7E3A", under="#F6DD9C", wear=0.7, rough=0.34, metal=0.50, rust=0.0, green=0.45),
    "copper": dict(kind="metal", a="#D3834F", b="#A55C38", under="#F3BC94", wear=0.6, rough=0.36, metal=0.48, rust=0.0, green=0.6),
    "weld": dict(kind="metal", a="#98948C", b="#77716A", under="#D2CFC8", wear=0.6, rough=0.46, metal=0.35, rust=0.45),
    "rubber": dict(kind="plain", a="#5D5B58", b="#474644", under="#8E8A83", wear=0.55, rough=0.78, bump=0.03),
    "seal": dict(kind="plain", a="#B4492F", b="#8C3421", under="#D08468", wear=0.4, rough=0.65, bump=0.02),
    "tape": dict(kind="plain", a="#C3AE86", b="#9B845F", under="#7E6A4C", wear=0.35, rough=0.92, bump=0.02, weave=True),
    "cord": dict(kind="plain", a="#CDBB93", b="#A08B64", under="#DDD0B0", wear=0.3, rough=0.95, bump=0.03),
    "ceramic": dict(kind="plain", a="#E3DDCB", b="#CFC7B1", under="#F1ECDF", wear=0.2, rough=0.25, bump=0.005),
    "wire_red": dict(kind="plain", a="#B53325", b="#8F241A", under="#D9705F", wear=0.3, rough=0.45, bump=0.005),
    "wire_black": dict(kind="plain", a="#4F4E4D", b="#3E3D3D", under="#7D7A75", wear=0.3, rough=0.45, bump=0.005),
    "dial": dict(kind="plain", a="#EFE4C4", b="#DFCFA3", under="#F6EFD9", wear=0.0, rough=0.45, bump=0.0, clean=True),
    "mark": dict(kind="plain", a="#2A2521", b="#2A2521", under="#2A2521", wear=0.0, rough=0.5, bump=0.0, clean=True),
    "mark_red": dict(kind="plain", a="#C43A24", b="#B3301D", under="#C43A24", wear=0.0, rough=0.5, bump=0.0, clean=True),
    "mark_amber": dict(kind="plain", a="#E09A2B", b="#D08A20", under="#E09A2B", wear=0.0, rough=0.5, bump=0.0, clean=True),
    "hole": dict(kind="plain", a="#17130F", b="#0F0C0A", under="#2B241D", wear=0.2, rough=0.9, bump=0.02),
    "inside": dict(kind="metal", a="#6A5C50", b="#4E4339", under="#93897D", wear=0.4, rough=0.7, metal=0.10, rust=0.6),
}


def shader(name):
    """The rich model's material. All lengths in cm; what the light of a head lamp cannot show (shade in corners) is painted in"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    s = STY[name]
    kind, wear, rust, clean = s["kind"], s["wear"], s.get("rust", 0.35 if s["kind"] == "paint" else 0.0), s.get("clean", False)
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

    geo = n("ShaderNodeNewGeometry", out=None)
    pos, nrm = geo.outputs["Position"], geo.outputs["Normal"]
    pc = n("ShaderNodeAttribute", attribute_name="pc", out=1)
    pr = n("ShaderNodeAttribute", attribute_name="pr", out=2)
    off = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeCombineXYZ", {0: M("MULTIPLY", pr, 31.0), 1: M("MULTIPLY", pr, 17.0), 2: 0.0})}, operation="ADD")
    big, mid, fine, grain = nz(pos, 0.13, 3.0), nz(off, 0.55, 5.0), nz(off, 2.3, 8.0, 0.68), nz(off, 9.0, 5.0, 0.7)
    round_ = n("ShaderNodeBevel", {"Radius": 0.30}, samples=8)
    ao = n("ShaderNodeAmbientOcclusion", {"Distance": 2.6}, samples=16, out=1)
    near = n("ShaderNodeAmbientOcclusion", {"Distance": 0.55}, samples=8, out=1)
    cav = M("SUBTRACT", 1.0, ao)
    edge = M("SUBTRACT", 1.0, n("ShaderNodeVectorMath", {0: round_, 1: nrm}, operation="DOT_PRODUCT", out=1))
    edge = M("MULTIPLY", ramp(edge, 0.004, 0.075), ramp(near, 0.50, 0.80))                                  # only edges that stand out
    up = n("ShaderNodeSeparateXYZ", {0: nrm}, out=2)
    x_ = n("ShaderNodeSeparateXYZ", {0: pos}, out=0)
    rough, metal = s["rough"], s.get("metal", 0.0)
    field = M("ADD", M("MULTIPLY", fine, 0.6), M("MULTIPLY", mid, 0.4))                                     # ragged, about 0.35 .. 0.65

    if clean:
        col = mix(ramp(mid, 0.4, 0.62), lin(s["a"]), lin(s["b"]))
        col = mix(M("MULTIPLY", ramp(fine, 0.60, 0.66), 0.25), col, lin("#8A6A3C"))
        height, bump, r, mt = 0.0, 0.0, rough, 0.0
    elif kind == "paint":
        col = mix(ramp(mid, 0.38, 0.64), lin(s["a"]), lin(s["b"]))
        col = mix(M("MULTIPLY", M("MULTIPLY", ramp(up, 0.1, 0.95), ramp(big, 0.32, 0.62)), 0.55), col, lin(s["fade"]))      # bleached from above
        col = mix(M("MULTIPLY", ramp(grain, 0.45, 0.75), 0.18), col, lin(s["b"]))
        col = mix(M("MULTIPLY", ramp(edge, 0.0, 0.6), 0.45), col, lin(s["fade"]))
        t = 0.655 - 0.05 * wear
        wornout = M("ADD", field, M("ADD", M("MULTIPLY", edge, 0.17 + 0.10 * wear), M("MULTIPLY", M("SUBTRACT", big, 0.5), 0.16)))
        halo, prime, chip = ramp(wornout, t - 0.075, t - 0.01), ramp(wornout, t - 0.026, t - 0.018), ramp(wornout, t, t + 0.007)
        col = mix(M("MULTIPLY", M("MULTIPLY", halo, ramp(fine, 0.40, 0.60)), 0.45), col, lin("#8A4A1E"))
        col = mix(M("MULTIPLY", prime, 0.9), col, lin("#6E3020"))
        bare = mix(ramp(grain, 0.35, 0.65), lin("#74777A"), lin(s["under"]))
        rot = M("MULTIPLY", ramp(M("ADD", nz(off, 1.5, 7.0, 0.7), M("MULTIPLY", cav, 0.35)), 0.50, 0.60), 0.9)
        bare = mix(rot, bare, mix(ramp(grain, 0.4, 0.6), lin("#5A2C17"), lin("#A85A2A")))
        col = mix(chip, col, bare)
        thin = 0.0                                                                                       # scratches down to a lighter tone
        for k, (sc, lo) in enumerate((((0.16, 8.0, 2.6), 0.685), ((3.4, 0.22, 9.0), 0.70), ((9.0, 4.5, 0.20), 0.695))):
            line = M("MULTIPLY", ramp(nz(vmul(off, sc), 0.9, 2.0, 0.5, 0.4), lo, lo + 0.012), ramp(nz(pos, 0.31 + 0.07 * k, 2.0), 0.50, 0.56))
            thin = line if k == 0 else M("MAXIMUM", thin, line)
        col = mix(M("MULTIPLY", thin, 0.45), col, lin("#E9CFA0"))
        height = M("SUBTRACT", M("MULTIPLY", grain, 0.10), M("ADD", M("MULTIPLY", chip, 0.9), M("ADD", M("MULTIPLY", prime, 0.35), M("MULTIPLY", thin, 0.25))))
        bump = 0.035
        r = M("ADD", rough, M("MULTIPLY", M("SUBTRACT", fine, 0.5), 0.5))
        r = M("ADD", M("MULTIPLY", r, M("SUBTRACT", 1.0, chip)), M("MULTIPLY", chip, 0.42))
        r = M("MAXIMUM", r, M("MULTIPLY", M("MULTIPLY", chip, rot), 0.85))
        mt = M("MULTIPLY", chip, M("SUBTRACT", 0.65, M("MULTIPLY", rot, 0.6)))
    elif kind == "metal":
        turned = nz(vmul(pc, (5.5, 0.10, 1.0)), 1.6, 4.0, 0.6)                                            # fine lines round the part, as from a lathe
        col = mix(ramp(mid, 0.36, 0.64), lin(s["a"]), lin(s["b"]))
        col = mix(0.55, col, grey(ramp(turned, 0.25, 0.75, 0.28, 0.72)), "OVERLAY")
        col = mix(M("MULTIPLY", ramp(M("ADD", edge, M("MULTIPLY", M("SUBTRACT", fine, 0.5), 0.9)), 0.12, 0.55), 0.55 + 0.4 * wear), col, lin(s["under"]))
        scr = M("MULTIPLY", ramp(nz(vmul(off, (0.22, 7.0, 3.6)), 1.1, 2.0, 0.5, 0.4), 0.675, 0.69), ramp(nz(pos, 0.4, 2.0), 0.48, 0.56))
        col = mix(M("MULTIPLY", scr, 0.55), col, lin(s["under"]))
        r = M("ADD", rough, M("ADD", M("MULTIPLY", M("SUBTRACT", fine, 0.5), 0.45), M("MULTIPLY", M("SUBTRACT", turned, 0.5), 0.25)))
        mt, height, bump = metal, M("ADD", M("MULTIPLY", grain, 0.25), M("SUBTRACT", M("MULTIPLY", turned, 0.25), M("MULTIPLY", scr, 0.3))), 0.016
        if rust > 0:
            rm = ramp(M("ADD", nz(off, 0.85, 9.0, 0.7), M("ADD", M("MULTIPLY", cav, 0.30), M("MULTIPLY", edge, -0.20))), 0.80 - 0.30 * rust, 0.89 - 0.30 * rust)
            col = mix(M("MULTIPLY", rm, 0.9), col, mix(ramp(fine, 0.38, 0.62), lin("#54290F" if rust < 0.6 else "#4C2A1B"), lin("#A9602C")))
            r, mt = M("MAXIMUM", r, M("MULTIPLY", rm, 0.85)), M("MULTIPLY", mt, M("SUBTRACT", 1.0, M("MULTIPLY", rm, 0.9)))
            height = M("ADD", height, M("MULTIPLY", rm, M("MULTIPLY", fine, 1.2)))
        if s.get("green"):
            gm = ramp(M("ADD", M("MULTIPLY", cav, 0.55), mid), 0.86, 1.02)
            col = mix(M("MULTIPLY", gm, s["green"]), col, lin("#5C9A84"))
            r, mt = M("MAXIMUM", r, M("MULTIPLY", gm, 0.8)), M("MULTIPLY", mt, M("SUBTRACT", 1.0, M("MULTIPLY", gm, 0.8)))
    else:
        col = mix(ramp(mid, 0.36, 0.64), lin(s["a"]), lin(s["b"]))
        col = mix(M("MULTIPLY", ramp(M("ADD", edge, M("MULTIPLY", M("SUBTRACT", fine, 0.5), 1.2)), 0.15, 0.7), wear), col, lin(s["under"]))
        r, mt = M("ADD", rough, M("MULTIPLY", M("SUBTRACT", fine, 0.5), 0.35)), 0.0
        height, bump = M("ADD", M("MULTIPLY", grain, 0.6), M("MULTIPLY", fine, 0.6)), s["bump"]
        if s.get("weave"):                                                                                   # threads of the cloth tape
            sep = n("ShaderNodeSeparateXYZ", {0: pc}, out=None)
            w = M("MULTIPLY", M("ADD", M("SINE", M("MULTIPLY", sep.outputs[0], 2 * PI / 0.115)), M("SINE", M("MULTIPLY", sep.outputs[1], 2 * PI / 0.115))), 0.25)
            height, bump = M("ADD", height, M("MULTIPLY", w, 1.6)), 0.03
            col = mix(ramp(w, 0.0, -0.45, 0.0, 0.35), col, lin("#6A583B"))
            col = mix(M("MULTIPLY", ramp(big, 0.42, 0.60), 0.55), col, lin("#6B5439"))                             # sweat and dirt of the hand

    if not clean:
        col = mix(0.42, col, grey(ramp(pr, -0.35, 1.35)), "OVERLAY")                                             # one tone for each part
        grime = ramp(M("ADD", M("MULTIPLY", cav, 1.25), M("MULTIPLY", M("SUBTRACT", mid, 0.5), 1.1)), 0.34, 0.92)
        col = mix(M("MULTIPLY", grime, 0.82), col, lin("#241A12"))
        # brown soil: much of it at the mouth, a little on everything that looks up and in the corners
        much = ramp(x_, 41.0, 63.0, 0.0, 0.17)
        soil = ramp(M("ADD", M("ADD", nz(pos, 0.75, 8.0, 0.68), much), M("ADD", M("MULTIPLY", cav, 0.16), M("MULTIPLY", up, 0.035))), 0.655, 0.80)
        col = mix(M("MULTIPLY", soil, 0.85), col, mix(ramp(grain, 0.38, 0.62), lin("#5F412A"), lin("#8D6843")))
        dull = M("MAXIMUM", grime, soil)
        r = M("MAXIMUM", r, M("MULTIPLY", dull, 0.9))
        mt = M("MULTIPLY", mt, M("SUBTRACT", 1.0, M("MULTIPLY", dull, 0.9)))
        height = M("ADD", height, M("MULTIPLY", soil, 0.5))
        col = mix(0.42, col, grey(ramp(ao, 0.15, 1.0, 0.10, 1.0)), "MULTIPLY")                                   # a head lamp throws no shadows
    bs = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": M("MINIMUM", M("MAXIMUM", r, 0.2), 0.98), "Metallic": mt}, out=None)
    soft = n("ShaderNodeBevel", {"Radius": 0.0 if clean else 0.09}, samples=8)
    nt.links.new(n("ShaderNodeBump", {"Strength": 1.0 if bump else 0.0, "Distance": max(bump, 0.001), "Height": height, "Normal": soft}), bs.inputs["Normal"])
    nt.links.new(bs.outputs[0], n("ShaderNodeOutputMaterial", out=None).inputs[0])
    return m


# -- the machine as grids ----------------------------------------------------------------------------------------------
def smooth(pts, k):
    """Rounded path through the points, k steps from one to the next"""
    P, Q, c = [V(p) for p in pts], [], len(pts)
    for i in range(c - 1):
        a, b, d, e = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, c - 1)]
        for s in range(k):
            u = s / k
            Q.append(0.5 * ((2 * b) + (d - a) * u + (2 * a - 5 * b + 4 * d - e) * u * u + (3 * b - a - 3 * d + e) * u ** 3))
    return Q + [P[-1]]


def along(axis, loc=(0, 0, 0), up=(0, 0, 1)):
    """Frame whose Z looks along the axis; its X looks up as far as it can"""
    z = V(axis).normalized()
    u = V(up) if abs(z.dot(V(up).normalized())) < 0.95 else V((1, 0, 0))
    x = (u - z * u.dot(z)).normalized()
    return Matrix.Translation(V(loc)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


DRUM = Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (1, 0, 0, AXIS_Z), (0, 0, 0, 1)))                    # local (up, right, along) -> machine; angle 0 = top, 90 = right


def seat(x, th):
    """The hollow below the gauge, so that its rim does not cut into the ring"""
    a = ((th + 21 + 180) % 360 - 180) * PI / 180 * R
    return 0.62 * math.exp(-(a / 3.0) ** 4) * max(0.0, min(1.0, (9.6 - x) / 1.2))


def dent(x, th):
    """How far the sheet of the drum is knocked in at x, angle th (degrees)"""
    d = 0.0
    for x0, t0, r, k in ((11.4, -55, 1.9, 0.22), (23.2, -58, 1.6, 0.20), (11.0, 96, 2.1, 0.20), (23.0, 40, 1.5, 0.14), (11.6, -100, 1.8, 0.16)):
        a = ((th - t0 + 180) % 360 - 180) * PI / 180 * R
        q = ((x - x0) ** 2 + a * a) / (r * r)
        d += k * math.exp(-q * 1.6)
    return d + seat(x, th) + 0.035 * (noise.noise(V((x * 0.35, math.cos(math.radians(th)) * 3, math.sin(math.radians(th)) * 3))))


def drum(x, th, h=0.0):
    """Point on the drum and what is outwards there"""
    a = math.radians(th)
    o = V((0, math.sin(a), math.cos(a)))
    return V((x, 0, AXIS_Z)) + o * (R + h - dent(x, th)), o


class Machine:
    def __init__(self, seed=83):
        self.low, self.rng, self.M, self.piece = [], random.Random(seed), Matrix(), "Body"
        self.high = {p: bmesh.new() for p in PIECES}
        self.lay = {p: (b.verts.layers.float_vector.new("pc"), b.verts.layers.float.new("pr")) for p, b in self.high.items()}
        self.mats, self.d = list(STY), 1.0

    @contextmanager
    def at(self, M=None, piece=None, d=None):
        o = self.M, self.piece, self.d
        self.M, self.piece, self.d = self.M @ (M or Matrix()), piece or self.piece, self.d * (d or 1.0)
        try:
            yield
        finally:
            self.M, self.piece, self.d = o

    # one part: rings of points. lod = the farthest model that still has it, d = how fine its texture is, high = the rich twin (False: none)
    def grid(self, rings, mat, closed=True, caps=(True, True), lod=2, d=1.0, slack=1.0, inside=False, face=None, high=None, glass=False, only_high=False, ang=38):
        P = [[self.M @ V(p) for p in r] for r in rings]
        tone = self.rng.random()
        if not only_high:
            self.low.append(dict(P=P, mat=mat, closed=closed, caps=caps, lod=lod, d=d * self.d, inside=inside, face=face and (self.M.to_3x3() @ V(face)), glass=glass, piece=self.piece, ang=ang, slack=slack))
        if high is not False and not glass:
            self._rich([[self.M @ V(p) for p in r] for r in high] if high else P, mat, closed, caps, inside, face and (self.M.to_3x3() @ V(face)), tone)

    def _rich(self, P, mat, closed, caps, inside, face, tone):
        bm, (lpc, lpr) = self.high[self.piece], self.lay[self.piece]
        K, run, rows, faces = len(P[0]), 0.0, [], []
        for i, r in enumerate(P):
            run += (sum(((a - b).length for a, b in zip(r, P[i - 1])), 0.0) / K) if i else 0.0
            flat = all((p - r[0]).length < 1e-5 for p in r)
            row, t = [], 0.0
            for k, p in enumerate(r[:1] if flat else r):
                t += (p - r[k - 1]).length if k else 0.0
                v = bm.verts.new((p.x, -p.y, p.z))
                v[lpc], v[lpr] = (run, t, 0), tone
                row.append(v)
            rows.append(row * K if flat else row)
        for A, B in zip(rows, rows[1:]):
            for k in range(K if closed else K - 1):
                j = (k + 1) % K
                vs = [A[k], A[j], B[j], B[k]]
                vs = [v for i, v in enumerate(vs) if v not in vs[:i]]
                if len(vs) > 2:
                    faces.append(vs)
        if closed:
            faces += [r[::s] for r, c, s in ((rows[0], caps[0], -1), (rows[-1], caps[1], 1)) if c and r[0] is not r[1]]
        if wrong(P, closed, inside, face, True):
            faces = [f[::-1] for f in faces]
        for f in faces:
            g = bm.faces.new(f)
            g.smooth, g.material_index = True, self.mats.index(mat)

    # shapes
    def lathe(self, prof, mat, K=20, high=None, closed_prof=False, less=None, **kw):
        """Turned round the frame's Z: prof = [(radius, along)]; closed_prof: a ring with a cross-section; less(along, degrees): how much smaller the radius is there"""
        def rings(pr, n):
            pr = list(pr) + ([pr[0]] if closed_prof else [])
            if less:
                pr = [[r - less(z, 360 * k / n) * (r > 8.2) for k in range(n)] + [z] for r, z in pr]
                return [[(q[k] * math.cos(2 * PI * k / n), q[k] * math.sin(2 * PI * k / n), q[-1]) for k in range(n)] for q in pr]
            return [[(r * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n), z) for k in range(n)] for r, z in pr]
        kw.setdefault("caps", (False, False))
        self.grid(rings(prof, K), mat, high=rings(high or prof, max(40, K * 3)) if high is not False else False, **kw)

    def tube(self, pts, r, mat, K=8, k=0, caps=(True, True), flat=1.0, side=None, **kw):
        """Round bar along a path; k > 0 rounds its corners; r: number or one for each point; flat: thickness across `side`"""
        def rings(P, rr, n):
            up, out = V(side).normalized() if side else None, []
            for i, p in enumerate(P):
                d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
                up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
                q = d.cross(up)
                out.append([p + (up * math.cos(a) * flat + q * math.sin(a)) * rr[i] for a in [2 * PI * j / n for j in range(n)]])
            return out
        P = [V(p) for p in pts]
        rr = list(r) if isinstance(r, (list, tuple)) else [r] * len(P)
        fine = lambda s: (smooth(P, s), [q.x for q in smooth([(x, 0, 0) for x in rr], s)]) if s else (P, rr)
        self.grid(rings(*fine(k), K), mat, caps=caps, high=rings(*fine(k * 3), max(16, K * 2)), **kw)

    def box(self, size, mat, M=None, c=0.0, **kw):
        """c: chamfer of all edges"""
        x, y, z = (s / 2 for s in size)
        ring = lambda i, h: [(sx * (x - (c if j else 0) - i), sy * (y - (0 if j else c) - i), h) for sx, sy, js in ((1, 1, (0, 1)), (-1, 1, (1, 0)), (-1, -1, (0, 1)), (1, -1, (1, 0))) for j in js] if c else \
            [(sx * x, sy * y, h) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        with self.at(M):
            self.grid([ring(c * 0.8, -z), ring(0, -z + c), ring(0, z - c), ring(c * 0.8, z)] if c else [ring(0, -z), ring(0, z)], mat, **kw)

    def plate(self, poly, h, mat, c=0.0, **kw):
        """Flat plate: outline in the frame's XY, from z 0 to h; c: chamfer of its upper rim (only seen in the baked twin)"""
        mid = sum((V(p) for p in poly), V((0, 0))) / len(poly)
        low = [[(x, y, z) for x, y in poly] for z in (0.0, h)]
        self.grid(low, mat, **kw)
        del mid

    def bolt(self, p, nrm, r=0.45, h=0.32, mat="steel", lod=0, washer=True, turn=None):
        M = along(nrm, p) @ Matrix.Rotation(self.rng.uniform(0, 1) if turn is None else turn, 4, "Z")
        hexa = lambda q, z: [(q * math.cos(PI / 3 * k), q * math.sin(PI / 3 * k), z) for k in range(6)]
        with self.at(M, d=1.15):
            self.grid([hexa(r, 0), hexa(r, h)], mat, caps=(False, True), lod=lod, ang=70, high=[hexa(r, 0), hexa(r, h * 0.8), hexa(r * 0.86, h)])
            if washer:
                self.lathe([(r * 1.45, -0.05), (r * 1.45, 0.07), (r * 1.3, 0.10), (0, 0.10)], mat, only_high=True)

    # details that only the rich model has
    def rivet(self, p, nrm, r=0.27, mat="steel"):
        with self.at(along(nrm, p)):
            self.lathe([(r * 1.35, -0.03), (r * 1.3, 0.025), (r * 1.02, 0.03), (r * 0.93, r * 0.38), (r * 0.6, r * 0.62), (0, r * 0.70)], mat, K=8, only_high=True)

    def screw(self, p, nrm, r=0.32, mat="steel"):
        with self.at(along(nrm, p) @ Matrix.Rotation(self.rng.uniform(0, 3), 4, "Z")):
            self.lathe([(r * 1.1, -0.03), (r, 0.10), (r * 0.8, 0.15), (0, 0.17)], mat, K=8, only_high=True)
            self.box((r * 1.7, r * 0.26, 0.04), "hole", Matrix.Translation((0, 0, 0.165)), only_high=True)

    def weld(self, pts, r=0.2, step=0.24, mat="weld", out=None):
        """Bead of overlapping scales along a path"""
        P = [V(p) for p in pts]
        run, left = [], 0.0
        for a, b in zip(P, P[1:]):
            ln = (b - a).length
            while left < ln:
                run.append((a.lerp(b, left / ln), (b - a).normalized()))
                left += step
            left -= ln
        for p, d in run:
            q = r * self.rng.uniform(0.85, 1.15)
            M = along(d, p + V([self.rng.uniform(-0.03, 0.03) for _ in range(3)]), out or (0, 0, 1))
            with self.at(M):
                self.grid([[(q * w * math.cos(2 * PI * k / 10), q * w * math.sin(2 * PI * k / 10), z * q) for k in range(10)] for w, z in ((0.0, -1.3), (0.62, -1.0), (0.97, -0.3), (0.9, 0.45), (0.5, 0.9), (0.0, 1.05))],
                          mat, caps=(False, False), only_high=True)


def wrong(P, closed, inside, face, mirrored):
    """True when the faces (ring by ring) look the wrong way"""
    s, K = 0.0, len(P[0])
    f = (lambda p: V((p.x, -p.y, p.z))) if mirrored else (lambda p: p)
    fc = f(V(face)) if face else None
    for A, B in zip(P, P[1:]):
        A, B = [f(p) for p in A], [f(p) for p in B]
        mid = (sum(A, V((0, 0, 0))) + sum(B, V((0, 0, 0)))) / (2 * K)
        for k in range(K if closed else K - 1):
            j = (k + 1) % K
            nrm = (A[j] - A[k]).cross(B[k] - A[k]) + (B[k] - B[j]).cross(A[j] - B[j])
            s += nrm.dot(fc) if face else nrm.dot((A[k] + A[j] + B[k] + B[j]) / 4 - mid)
    return (s < 0) != inside


# -- parts ---------------------------------------------------------------------------------------------------------------
def shell_drum(a):
    xs = (7.9, 9.4, 11.6, 14.0, 21.5, 23.6, 26.1)

    def skin(xs, n):
        return [[drum(x, 360 * k / n)[0] for k in range(n)] for x in xs]
    a.grid(skin(xs, 36), "paint", caps=(False, False), high=skin([7.9 + 18.2 * i / 90 for i in range(91)], 220), d=1.15)
    # rear ring, painted; the well of the fan behind it
    with a.at(DRUM, d=1.35):
        a.lathe([(9.02, 8.7), (9.34, 8.4), (9.36, 7.35), (9.05, 6.95), (7.35, 6.85), (6.95, 7.15), (6.95, 8.0)], "paint", K=36,
                high=[(9.02, 8.75), (9.34, 8.5), (9.40, 7.9), (9.36, 7.35), (9.05, 6.95), (8.75, 6.93), (8.70, 7.0), (7.65, 7.0), (7.60, 6.86), (7.35, 6.85), (7.0, 7.0), (6.95, 7.15), (6.95, 8.0)], less=seat)
    with a.at(DRUM):
        a.lathe([(6.92, 7.55), (6.92, 13.2)], "inside", K=18, inside=True, d=0.5)                              # starts inside the ring: no daylight between the two
        a.lathe([(6.95, 13.2), (2.4, 13.2), (2.2, 12.5), (0.0, 12.4)], "inside", K=14, face=(0, 0, -1), d=0.6)
        for i in range(6):
            with a.at(Matrix.Rotation(PI / 3 * i + 0.4, 4, "Z")):
                a.box((3.4, 0.35, 0.3), "dark", Matrix.Translation((4.6, 0, 13.05)), only_high=True)
        for t in (-45, -90, -135, 45, 90, 135):
            q = math.radians(t)
            a.bolt((8.22 * math.cos(q), 8.22 * math.sin(q), 6.98), (0, 0, -1), 0.46, 0.34, lod=0)
        for t in range(0, 360, 15):                                                                    # small spot welds between the bolts
            if t % 45:
                q = math.radians(t)
                a.rivet((8.22 * math.cos(q), 8.22 * math.sin(q), 7.0), (0, 0, -1), 0.17, "dark")
        # grille of bent wire
        for r, n, z in ((2.7, 12, 7.42), (4.35, 16, 7.5), (5.95, 20, 7.6)):
            a.lathe([(r - 0.15, z), (r, z - 0.15), (r + 0.15, z), (r, z + 0.15)], "steel", K=n, closed_prof=True, lod=1, d=0.9)
        for i in range(6):
            q = PI / 3 * i + PI / 6
            c, s = math.cos(q), math.sin(q)
            a.tube([(1.0 * c, 1.0 * s, 7.5), (4.4 * c, 4.4 * s, 7.68), (7.1 * c, 7.1 * s, 7.9)], 0.17, "steel", K=4, caps=(False, False), lod=1, d=0.9)
        a.lathe([(1.5, 7.62), (1.45, 7.35), (1.0, 7.2), (0.0, 7.15)], "dark", K=12, lod=1)
        a.screw((0, 0, 7.16), (0, 0, -1), 0.5)


def handle(a):
    # tongues of thick plate that carry the handle, bolted onto the ring
    for z0, z1, zb in ((6.5, 11.85, (10.9,)), (-8.9, -3.7, (-4.85,))):
        w, up = 1.65, z0 > 0
        e, f = (z0, z1) if up else (z1, z0)                                                               # e: the round end
        s = 1 if up else -1
        poly = [(e + s * 1.3, w), (f - s * 0.9, w), (f - s * 0.1, w * 0.62), (f, 0), (f - s * 0.1, -w * 0.62), (f - s * 0.9, -w), (e + s * 1.3, -w), (e + s * 0.35, -w * 0.72), (e, -w * 0.25), (e, w * 0.25), (e + s * 0.35, w * 0.72)]
        with a.at(Matrix(((0, 0, -1, 6.98), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))), d=1.35):               # local x = up, y = right, z = backwards
            a.plate(poly, 0.62, "dark", lod=1)
            for zz in zb:
                for y in (-0.85, 0.85):
                    a.bolt((zz, y, 0.62), (0, 0, 1), 0.42, 0.32, "brass" if up else "steel", lod=0)
    top = [(6.6, 0, 8.45), (5.2, 0, 8.75), (3.2, 0, 8.7), (1.35, 0, 7.9), (0.25, 0, 6.6), (0.0, 0, 5.2)]
    low = [(6.6, 0, -7.3), (5.0, 0, -8.05), (3.0, 0, -8.1), (1.3, 0, -7.5), (0.25, 0, -6.5), (0.0, 0, -5.2)]
    for pts in (top, low):
        a.tube(pts, [1.12, 1.0, 0.98, 1.0, 1.05, 1.1], "dark", K=10, k=2, caps=(False, False), flat=0.82, side=(0, 1, 0), d=1.4)
        c = V(pts[0]) + V((-0.12, 0, 0))
        a.weld([c + V((0, 0.95 * math.sin(t), 1.12 * math.cos(t))) for t in [2 * PI * i / 24 for i in range(25)]], 0.24, 0.27)
        for s in (-1, 1):                                                                                # a rib pressed along both cheeks
            q = smooth(pts, 6)[6:-6]
            a.tube([p + V((0, s * 0.80, 0)) for p in q], 0.17, "dark", K=8, only_high=True)
    # grip: bound with cloth tape

    def grip(n, m, wrap):
        rows = []
        for i in range(m + 1):
            z = -5.75 + 11.5 * i / m
            e = min(1.0, (5.75 - abs(z)) / 0.35)
            swell = 1.0 + 0.05 * math.cos(z * 1.12) * -1
            row = []
            for k in range(n):
                t = 2 * PI * k / n
                q = 0.0
                if wrap:                                                                                # each turn lies on the one before
                    f = (z / 1.55 + k / n) % 1.0
                    q = 0.085 * (1 - f) * min(1.0, f / 0.06) + 0.02 * noise.noise(V((math.cos(t) * 2, math.sin(t) * 2, z * 1.3)))
                u = (0.90 + 0.10 * math.sqrt(max(0.0, e))) * swell
                row.append(((1.78 * u + q) * math.cos(t), (1.48 * u + q) * math.sin(t), z))
            rows.append(row)
        return rows
    low = [r for i, r in enumerate(grip(14, 23, False)) if i in (0, 1, 4, 8, 12, 15, 19, 22, 23)]
    a.grid(low, "tape", caps=(False, False), high=grip(90, 260, True), d=1.5)
    for z in (-5.75, 5.75):
        a.lathe([(0.85, z - 0.36), (1.95, z - 0.30), (2.08, z), (1.95, z + 0.30), (0.85, z + 0.42)], "rubber", K=14, d=1.3, lod=1)
    # trigger with its housing below the upper arm
    a.box((2.7, 1.75, 1.7), "dark", Matrix.Translation((3.55, 0, 6.95)) @ Matrix.Rotation(-0.12, 4, "Y"), c=0.28, d=1.3, lod=1)
    for s in (-1, 1):
        a.screw((2.75, s * 0.88, 7.0), (0, s, 0), 0.30)
        a.screw((4.35, s * 0.88, 7.15), (0, s, 0), 0.24, "brass")
    a.tube([(3.0, 0, 6.3), (2.55, 0, 5.2), (2.15, 0, 3.9), (2.05, 0, 2.6), (2.35, 0, 1.3), (2.95, 0, 0.55)], [0.62, 0.66, 0.70, 0.70, 0.64, 0.45], "paint_red", K=8, k=1, flat=0.55, side=(1, 0, 0), d=1.4, lod=1)
    # its two wires, clipped to the arm
    for y, m, o in ((0.42, "wire_red", 0.0), (-0.42, "wire_black", 0.25)):
        a.tube([(4.2, y * 1.6, 7.6), (4.3, y * 2.6, 8.9), (5.4, y * 2.4 + o, 10.2), (6.3, y + 0.8, 11.7), (7.0, y + 1.7, 12.95), (8.5, y + 2.4, 12.95)], 0.21, m, K=6, k=4, caps=(False, False), d=1.2, lod=0)
    a.box((0.5, 2.7, 0.34), "steel", Matrix.Translation((4.75, 0.1, 9.72)) @ Matrix.Rotation(-0.25, 4, "Y"), only_high=False, lod=0)


def gauge(a):
    n, u = V((-math.cos(TILT), 0, math.sin(TILT))), V((math.sin(TILT), 0, math.cos(TILT)))
    F = Matrix.Translation(DIAL) @ Matrix((u, V((0, 1, 0)), n)).transposed().to_4x4()                          # local x = up on the dial, y = right, z = to the eye
    with a.at(F):
        with a.at(d=1.2):
            a.lathe([(0.0, -2.5), (1.5, -2.45), (2.50, -1.75), (2.90, -0.9), (2.90, -0.25)], "dark", K=20)
        with a.at(d=1.6):
            a.lathe([(2.90, -0.45), (3.08, -0.35), (3.12, 0.30), (2.98, 0.60), (2.72, 0.60), (2.58, 0.34), (2.58, -0.12)], "brass", K=32,
                    high=[(2.90, -0.45), (3.08, -0.42), (3.14, -0.25), (3.14, -0.05), (3.07, 0.0), (3.07, 0.10), (3.14, 0.15), (3.14, 0.32), (3.00, 0.58), (2.86, 0.64), (2.72, 0.60), (2.62, 0.42), (2.58, 0.30), (2.58, -0.12)])
            for i in range(4):
                q = PI / 2 * i + PI / 4
                a.screw((3.12 * math.cos(q), 3.12 * math.sin(q), -0.14), (math.cos(q), math.sin(q), 0), 0.2, "steel")
        with a.at(d=2.7):
            a.lathe([(2.58, -0.12), (0.0, -0.12)], "dial", K=32, face=(0, 0, 1), lod=2)
        z, on = -0.108, dict(only_high=True, face=(0, 0, 1))

        def arc(r0, r1, a0, a1, mat):                                                                        # clockwise from the top, as the eye sees it
            k = max(2, int(abs(a1 - a0) / 3))
            a.grid([[(r * math.cos(math.radians(t)), r * math.sin(math.radians(t)), z) for r in (r0, r1)] for t in [a0 + (a1 - a0) * i / k for i in range(k + 1)]], mat, closed=False, **on)
        arc(1.50, 1.86, -120, 40, "mark")
        z = -0.098
        arc(1.55, 1.81, -118.5, 38.5, "dial")
        z = -0.090
        arc(1.50, 1.86, 41, 78, "mark_amber")
        arc(1.50, 1.86, 79.5, 120, "mark_red")
        for i in range(25):
            t, big = -120 + 10 * i, i % 3 == 0
            q = math.radians(t)
            z = -0.078
            w = 0.075 if big else 0.035
            c, s = math.cos(q), math.sin(q)
            a.grid([[(r * c - k * w * s, r * s + k * w * c, z) for k in (-1, 1)] for r in ((1.78 if big else 1.95), 2.32)], "mark" if t < 80 else "mark_red", closed=False, **on)
        arc(2.38, 2.43, -124, 124, "mark")
        a.lathe([(0.62, -0.10), (0.60, -0.07), (0.0, -0.07)], "mark", K=8, only_high=True)
        a.lathe([(2.62, 0.40), (1.75, 0.56), (0.0, 0.64)], "glass", K=18, face=(0, 0, 1), glass=True, lod=1)
    a.tube([(10.6, -4.5, 13.0), (10.6, -4.5, 9.8)], 0.78, "brass", K=10, caps=(False, False), lod=1)
    with a.at(along((0, -0.45, 1), (10.6, -4.6, 10.55)) @ Matrix.Rotation(0.3, 4, "Z"), d=1.2):
        a.grid([[(1.25 * math.cos(PI / 3 * k), 1.25 * math.sin(PI / 3 * k), z) for k in range(6)] for z in (0, 0.75)], "brass", caps=(False, True), lod=1)
    # copper line from the gauge to the neck of the jar
    pts = [(11.4, -5.0, 12.9), (12.3, -5.9, 13.2), (12.9, -6.2, 15.0), (12.9, -6.1, 18.5), (13.0, -6.0, 21.6), (13.6, -4.9, 23.5), (14.6, -2.9, 23.75)]
    a.tube(pts, 0.30, "copper", K=8, k=3, caps=(False, False), d=1.4, lod=1)
    for p, d in ((pts[0], (-0.6, 0.6, -0.1)), (pts[-1], (0.45, 0.89, 0.1))):
        with a.at(along(d, V(p) - V(d).normalized() * 0.1), d=1.2):
            hexa = lambda q, z: [(q * math.cos(PI / 3 * k), q * math.sin(PI / 3 * k), z) for k in range(6)]
            a.grid([hexa(0.34, -0.55), hexa(0.58, -0.35), hexa(0.58, 0.45)], "brass", caps=(False, True), lod=0)
    # switch box on top, right beside it: the wires go in, the plug's cable comes out
    B = Matrix.Translation((10.2, 2.75, 12.35)) @ Matrix.Rotation(0.27, 4, "X").inverted()
    with a.at(B, d=1.35):
        a.box((3.3, 3.0, 1.7), "dark", c=0.22, lod=1)
        a.box((2.9, 2.6, 0.2), "steel", Matrix.Translation((0, 0, 0.88)), only_high=True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                a.screw((sx * 1.15, sy * 1.02, 0.97), (0, 0, 1), 0.2, "brass")
        a.lathe([(0.62, 0.8), (0.62, 1.25), (0.42, 1.42), (0.0, 1.42)], "brass", K=8, lod=0)
        a.tube([(0, 0, 1.3), (-0.42, 0.1, 2.1), (-0.62, 0.15, 2.5)], [0.15, 0.2, 0.3], "steel", K=6, lod=0)
        for y in (-0.75, 0.1):
            with a.at(along((-1, 0, 0), (-1.65, y, 0.35))):
                a.lathe([(0.40, 0.0), (0.40, 0.22), (0.28, 0.32), (0.0, 0.32)], "rubber", K=8, only_high=True)
    # spark plug on the right shoulder
    p, o = drum(11.4, 55)
    with a.at(along(o, p), d=1.2):
        a.lathe([(0.95, -0.1), (0.95, 0.5), (0.62, 0.62), (0.55, 0.9)], "steel", K=8, lod=1)
        a.lathe([(0.46, 0.9), (0.46, 1.7)], "ceramic", K=8, lod=1)
        a.lathe([(0.60, 1.6), (0.66, 1.8), (0.66, 2.6), (0.45, 3.0), (0.0, 3.0)], "rubber", K=8, lod=1)
    q = p + o * 2.8
    a.tube([q, q + V((-0.1, 0.55, 0.9)), (10.9, 7.3, 13.2), (10.4, 5.6, 13.35), (10.2, 4.2, 12.35)], 0.27, "wire_black", K=6, k=4, caps=(False, False), lod=1, d=1.2)


def jar(a):
    def saddle(n):
        rows = [[JAR + V((r * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n), z)) for k in range(n)] for r, z in ((6.12, -0.1), (6.12, 0.75), (6.38, 0.95), (6.66, 0.70), (6.66, 0.1), (6.60, -0.6))]
        foot = []
        for k in range(n):
            t = 2 * PI * k / n
            q = JAR + V((6.62 * math.cos(t), 6.62 * math.sin(t), 0))
            foot.append(V((q.x, q.y, AXIS_Z + math.sqrt(R * R - min(abs(q.y), 8.6) ** 2) - 0.15)))
        return rows + [foot]
    a.grid(saddle(32), "dark", caps=(False, False), high=saddle(96), d=1.15)
    a.weld(saddle(140)[-1] + saddle(140)[-1][:1], 0.22, 0.26)
    with a.at(Matrix.Translation(JAR)):
        a.lathe([(6.12, -0.1), (0.0, -0.1)], "dark", K=12, face=(0, 0, 1), d=0.6)
        for i in range(12):
            t = 2 * PI * (i + 0.5) / 12
            a.rivet((6.68 * math.cos(t), 6.68 * math.sin(t), 0.35), (math.cos(t), math.sin(t), 0), 0.24, "steel")
        # the glass: foot, wall, shoulder, neck
        a.lathe([(5.55, 0.02), (5.95, 0.45), (6.0, 1.2), (6.0, 9.6), (5.85, 10.5), (5.45, 11.1), (5.40, 12.0)], "glass", K=32, glass=True)
        # neck ring, red rubber seal, lid with a rolled rim
        a.lathe([(5.42, 10.95), (5.80, 10.85), (5.86, 11.0), (5.86, 11.55), (5.75, 11.70), (5.42, 11.70)], "steel", K=32, lod=1, d=1.1)
        a.lathe([(5.42, 11.62), (6.12, 11.68), (6.16, 11.95), (5.8, 12.1)], "seal", K=32, lod=1, d=1.1)

        def lid(n, rich):
            rows = []
            for r, z in ((5.7, 12.02), (6.28, 12.05), (6.36, 12.25), (6.36, 13.05), (6.12, 13.28), (5.45, 13.24), (5.05, 13.12), (4.75, 13.45), (3.0, 13.72), (1.3, 13.80), (0.0, 13.80)) if rich else \
                    ((5.7, 12.02), (6.36, 12.12), (6.36, 13.05), (6.1, 13.28), (5.05, 13.12), (4.75, 13.45), (1.3, 13.80), (0.0, 13.80)):
                rows.append([((r - (0.11 if rich and r > 6.3 and (k * 48 // n) % 2 else 0.0)) * math.cos(2 * PI * k / n), (r - (0.11 if rich and r > 6.3 and (k * 48 // n) % 2 else 0.0)) * math.sin(2 * PI * k / n), z) for k in range(n)])
            return rows
        a.grid(lid(32, False), "steel", caps=(False, False), high=lid(288, True), d=1.3)
        for i in range(3):                                                                               # rings pressed into the lid
            a.lathe([(3.9 - 0.8 * i - 0.12, 13.57 + 0.09 * i), (3.9 - 0.8 * i, 13.67 + 0.09 * i), (3.9 - 0.8 * i + 0.12, 13.55 + 0.09 * i)], "steel", K=20, face=(0, 0, 1), only_high=True)
        # bail: two wires over the lid, held by lugs, and the wing nut that pulls it tight
        for s in (-1, 1):
            a.box((2.3, 0.55, 1.5), "dark", Matrix.Translation((0, s * 6.0, 11.35)), c=0.12, lod=1)
            a.tube([(-1.5, s * 6.42, 11.4), (1.5, s * 6.42, 11.4)], 0.33, "steel", K=6, lod=1)
        for x in (-0.95, 0.95):
            a.tube([(x * 1.25, -6.45, 11.4), (x * 1.2, -7.0, 12.6), (x, -6.1, 13.85), (x * 0.8, -3.0, 14.25), (x * 0.75, 0, 14.32), (x * 0.8, 3.0, 14.25), (x, 6.1, 13.85), (x * 1.2, 7.0, 12.6), (x * 1.25, 6.45, 11.4)],
                   0.20, "steel", K=6, k=2, caps=(False, False), d=1.25, lod=1)
        a.box((2.7, 1.7, 0.42), "dark", Matrix.Translation((0, 0, 14.12)), c=0.12, d=1.3, lod=1)
        a.lathe([(0.32, 14.2), (0.32, 14.86), (0.0, 14.9)], "brass", K=6, lod=0)
        with a.at(Matrix.Rotation(1.05, 4, "Z"), d=1.4):
            a.lathe([(0.72, 14.32), (0.62, 14.62), (0.46, 14.78), (0.3, 14.80)], "brass", K=10, lod=1)
            for s in (-1, 1):
                wing = [(0.45, 14.40), (1.15, 14.48), (1.85, 14.62), (1.95, 14.82), (1.70, 14.90), (0.95, 14.80), (0.45, 14.72)]
                a.grid([[(s * x, y, z) for x, z in wing] for y in (-0.15, 0.15)], "brass", lod=1)
        # guard rods round the glass
        for t in (0, 112, 248):
            c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
            a.tube([(6.42 * c, 6.42 * s, 0.3), (6.42 * c, 6.42 * s, 10.2), (6.0 * c, 6.0 * s, 11.3)], 0.21, "dark", K=6, caps=(False, True), lod=1, d=0.9)
            a.box((0.6, 1.1, 1.3), "dark", Matrix.Rotation(math.radians(t), 4, "Z") @ Matrix.Translation((6.55, 0, 0.25)), lod=0)


def sides(a):
    # cooling fins round the lower half
    for i in range(8):
        x, e = 12.75 + 1.32 * i, a.rng.uniform(-0.03, 0.03)

        def fin(n, bent):
            rows = []
            for k in range(n + 1):
                t = -70 - 220 * k / n
                o = V((0, math.sin(math.radians(t)), math.cos(math.radians(t))))
                b = bent * (0.10 * math.sin(k / n * 23 + i * 2.1) + (0.22 * math.exp(-((k / n - 0.07 - 0.02 * i) * 40) ** 2) if i in (2, 5) else 0))
                q = V((x + e, 0, AXIS_Z))
                rows.append([q + o * r + V((d + b * (r - 8.9), 0, 0)) for r, d in ((8.9, -0.17), (10.05, -0.12), (10.05, 0.12), (8.9, 0.17))])
            return rows
        a.grid(fin(14, 0), "paint", closed=False, high=fin(150, 1), lod=1, d=0.5, slack=2.2)
        for k in (0, 14):                                                                                # their ends
            r = fin(14, 0)[k]
            a.grid([[r[0], r[1]], [r[3], r[2]]], "paint", closed=False, face=drum(0, -70 + 90 if k == 0 else 70 - 90)[1], lod=1, d=0.62)
    # bolted bands
    for x0, x1, h, t0 in ((9.15, 10.55, 0.30, -84), (24.0, 26.0, 0.36, 28)):
        with a.at(DRUM):
            a.lathe([(8.9, x0), (R + h, x0), (R + h, x1), (8.9, x1)], "dark", K=36, d=1.15, high=[(8.9, x0), (R + h, x0), (R + h, x0 + 0.18), (R + h - 0.05, x0 + 0.24), (R + h - 0.05, x1 - 0.24), (R + h, x1 - 0.18), (R + h, x1), (8.9, x1)])
        for s in (-1, 1):
            p, o = drum((x0 + x1) / 2, t0 + s * 4.0, h)
            side = V((1, 0, 0)).cross(o)
            M = Matrix((V((1, 0, 0)), side, o)).transposed().to_4x4()
            M.translation = p + o * 0.55
            a.box((x1 - x0 - 0.1, 0.32, 1.35), "dark", M, c=0.0, lod=1)
        p, o = drum((x0 + x1) / 2, t0, h)
        side = V((1, 0, 0)).cross(o)
        a.tube([p + o * 0.68 - side * 1.35, p + o * 0.68 + side * 1.35], 0.24, "steel", K=6, lod=0)
        for s in (-1, 1):
            a.bolt(p + o * 0.68 + side * s * 0.78, side * s, 0.48, 0.38, "brass", lod=0)
    # a patch of tin over a hole in the left shoulder
    def patch(n, m, h, skirt=True):
        steps = lambda c: ([-0.035] if skirt else []) + [i / c for i in range(c + 1)] + ([1.035] if skirt else [])
        rows = []
        for u in steps(n):
            row = []
            for v in steps(m):
                x = 12.3 + 5.4 * u + 0.25 * math.sin(v * 5 + 1) * (u - 0.5)
                t = -67.5 + 25.5 * v + 2.0 * math.sin(u * 4) * (v - 0.4)
                p, o = drum(x, t, 0)
                e = min(u, 1 - u, v * 0.8, (1 - v) * 0.8)
                row.append(p + o * (h + 0.05 * math.sin(u * 9 + v * 4) * min(1, e * 6) if e >= 0 else -0.12))
            rows.append(row)
        return rows
    a.grid(patch(3, 3, 0.16), "tin", closed=False, face=drum(0, -55)[1], high=patch(30, 26, 0.16), d=1.25, lod=1, ang=80)
    rim = patch(30, 26, 0.16, False)
    rim = rim[0] + [r[-1] for r in rim] + rim[-1][::-1] + [r[0] for r in rim[::-1]]
    a.weld(rim, 0.15, 0.20, out=drum(0, -55)[1])
    for u, v in ((0.12, 0.14), (0.5, 0.12), (0.88, 0.14), (0.12, 0.86), (0.5, 0.88), (0.88, 0.86), (0.1, 0.5), (0.9, 0.5)):
        p, o = drum(12.3 + 5.4 * u, -67.5 + 25.5 * v, 0.17)
        a.rivet(p, o, 0.26)
    for x in (8.95,):                                                                                    # rows of rivets round the drum
        for t in range(-170, 190, 12):
            a.rivet(*drum(x, t), 0.17, "steel")
    for t in range(-172, 188, 12):
        a.rivet(*drum(23.4, t), 0.18, "steel")
    # pull-cord starter on the left
    with a.at(along((0, -1, 0), (17.2, -8.0, 1.2)), d=1.1):
        a.lathe([(4.35, 0.0), (4.55, 0.35), (4.55, 1.55), (4.2, 2.15), (3.0, 2.55), (1.45, 2.62), (1.3, 3.0), (0.0, 3.05)], "paint_red", K=24,
                high=[(4.35, 0.0), (4.55, 0.35), (4.55, 0.7), (4.47, 0.75), (4.47, 0.9), (4.55, 0.95), (4.55, 1.55), (4.2, 2.15), (3.75, 2.34), (3.68, 2.30), (3.55, 2.30), (3.45, 2.44), (3.0, 2.55), (1.75, 2.60), (1.70, 2.52), (1.50, 2.52), (1.45, 2.62), (1.3, 3.0), (0.0, 3.05)])
        for i in range(10):                                                                              # air slots with a pressed lip
            with a.at(Matrix.Rotation(2 * PI * i / 10, 4, "Z") @ Matrix.Translation((2.55, 0, 2.58)) @ Matrix.Rotation(0.1, 4, "Y")):
                a.box((1.35, 0.42, 0.06), "hole", Matrix.Translation((0, 0.12, 0)), only_high=True)
                a.tube([(-0.72, -0.12, 0.0), (-0.5, -0.12, 0.1), (0.5, -0.12, 0.08), (0.72, -0.12, -0.03)], 0.14, "paint_red", K=8, only_high=True)
        a.screw((0, 0, 3.03), (0, 0, 1), 0.55)
        for i in range(3):
            q = 2 * PI * i / 3 + 0.55
            c, s = math.cos(q), math.sin(q)
            a.box((1.5, 1.2, 0.5), "paint_red", Matrix.Rotation(q, 4, "Z") @ Matrix.Translation((4.75, 0, 0.35)), lod=0)
            a.bolt((5.0 * c, 5.0 * s, 0.6), (0, 0, 1), 0.36, 0.28, lod=0)
    a.lathe_at((13.9, -9.55, 4.9), (-0.55, -0.35, 0.75), [(0.75, -0.8), (0.75, 0.2), (0.55, 0.45), (0.30, 0.45), (0.28, 0.1)], "brass", 8, lod=1)
    p, d = V((13.55, -9.78, 5.4)), V((-0.55, -0.35, 0.75)).normalized()
    a.tube([p - d * 0.4, p + d * 0.9], 0.2, "cord", K=5, lod=0)
    q = V((0.55, -0.8, 0.0)).normalized()
    c = p + d * 1.25
    a.tube([c - q * 1.75, c - q * 1.45, c, c + q * 1.45, c + q * 1.75], [0.42, 0.62, 0.52, 0.62, 0.42], "rubber", K=8, lod=1, d=1.2)
    for s in (-0.28, -0.09, 0.10, 0.29):
        a.lathe_at(c + q * s, q, [(0.52, -0.10), (0.66, 0.0), (0.52, 0.10)], "cord", 10, only_high=True)


def side_handle(a):
    with a.at(along((0, -1, 0), (25.0, 0.0, 3.0)), d=1.0):                                                 # Z = out to the left, X = up
        a.box((4.6, 2.3, 1.2), "dark", Matrix.Translation((0, 0, 9.55)), c=0.25, lod=1)
        for s in (-1, 1):
            a.bolt((s * 1.72, 0, 10.15), (0, 0, 1), 0.45, 0.32, lod=0)
        a.lathe([(1.25, 9.9), (1.25, 10.6), (2.30, 10.75), (2.42, 10.95), (2.30, 11.15), (1.55, 11.3)], "rubber", K=16, lod=1)
        low = [(1.55, 11.2), (1.66, 11.45), (1.52, 12.0), (1.46, 14.0), (1.52, 16.0), (1.46, 18.2), (1.55, 20.2), (1.70, 20.55), (1.62, 20.9), (1.2, 21.0)]
        rich = [(1.55, 11.2), (1.68, 11.45), (1.56, 11.75)]
        for i in range(17):
            z = 12.0 + 0.48 * i
            w = 1.50 + 0.05 * math.cos((z - 11.6) * 1.55)
            rich += [(w, z), (w + 0.02, z + 0.05), (w + 0.02, z + 0.30), (w, z + 0.34), (w - 0.11, z + 0.37), (w - 0.11, z + 0.45)]
        rich += [(1.55, 20.2), (1.72, 20.5), (1.72, 20.7), (1.60, 20.92), (1.2, 21.0)]
        a.lathe(low, "rubber", K=14, high=rich, d=1.25)
        a.lathe([(1.3, 20.9), (1.3, 21.15), (1.05, 21.25), (0.0, 21.25)], "steel", K=14)
        a.bolt((0, 0, 21.2), (0, 0, 1), 0.55, 0.32, "steel", lod=0, washer=False)
    # two struts carry the mouth, the hose between is only a hose
    for s in (-1, 1):
        a.tube([(26.4, s * 6.9, 0.4), (28.6, s * 6.9, 0.6), (45.0, s * 5.6, 1.7), (47.6, s * 5.6, 1.9)], [0.62, 0.42, 0.42, 0.62], "dark", K=6, flat=1.0, d=0.8, lod=2)
        for p in ((27.0, s * 7.5, 0.45), (47.0, s * 6.0, 1.85)):
            a.bolt(p, (0, s, 0), 0.42, 0.3, lod=0)


def exhaust(a):
    a.lathe_at((21.4, 8.3, 1.0), (0, 1, -0.05), [(1.7, 0.2), (1.7, 1.0), (1.05, 1.15)], "steel", 10, lod=1)
    a.tube([(21.4, 9.0, 1.0), (21.4, 10.9, 0.9), (20.6, 11.75, 0.95), (19.6, 11.8, 1.1)], 0.88, "exhaust", K=8, k=2, caps=(False, False), lod=1)
    d = V((-1, 0, 0.22)).normalized()
    with a.at(along(d, (20.3, 11.8, 1.0))):
        a.lathe([(0.0, 0.0), (1.2, 0.05), (1.75, 0.45), (1.75, 4.1), (1.25, 4.55), (0.0, 4.6)], "exhaust", K=14,
                high=[(0.0, 0.0), (1.2, 0.05), (1.62, 0.25), (1.80, 0.42), (1.80, 0.62), (1.70, 0.70), (1.70, 1.5), (1.78, 1.58), (1.78, 1.75), (1.70, 1.83), (1.70, 2.7), (1.78, 2.78), (1.78, 2.95), (1.70, 3.03), (1.70, 3.85), (1.80, 3.95), (1.80, 4.12),
                      (1.6, 4.4), (1.25, 4.55), (0.0, 4.6)])
        for z in (1.0, 3.4):
            a.lathe([(1.70, z - 0.3), (1.92, z - 0.3), (1.92, z + 0.3), (1.70, z + 0.3)], "steel", K=14, lod=0)
    pts = [(16.2, 11.8, 1.95), (15.2, 11.75, 2.2), (14.25, 11.4, 3.1), (14.0, 11.05, 4.6), (14.0, 11.0, 6.0)]
    a.tube(pts, [0.72, 0.72, 0.72, 0.76, 0.92], "exhaust", K=10, k=2, caps=(False, False), d=1.2)
    a.lathe_at((14.0, 11.0, 6.0), (0, 0, 1), [(0.92, 0.0), (0.76, 0.02), (0.70, -1.4)], "exhaust", 10, inside=True, lod=1)
    a.lathe_at((14.0, 11.0, 6.0), (0, 0, 1), [(0.70, -1.3), (0.0, -1.3)], "hole", 8, face=(0, 0, 1), lod=1, d=0.5)
    a.weld([V((14.0 + 0.8 * math.cos(t), 11.02 + 0.8 * math.sin(t), 4.6)) for t in [2 * PI * i / 16 for i in range(17)]], 0.13, 0.17)


HOSE0, HOSE1 = 28.3, 43.6


def hose(a):
    with a.at(DRUM):
        a.lathe([(9.05, 25.95), (9.30, 26.1), (9.30, 26.75), (8.85, 27.2), (5.9, 28.2), (5.5, 28.45), (4.6, 28.6)], "dark", K=36,
                high=[(9.05, 25.95), (9.30, 26.1), (9.30, 26.3), (9.18, 26.36), (9.18, 26.5), (9.30, 26.56), (9.30, 26.75), (8.85, 27.2), (7.4, 27.7), (7.3, 27.66), (6.7, 27.86), (6.6, 27.97), (5.9, 28.2), (5.5, 28.45), (4.6, 28.6)], d=0.85)
        for i in range(8):
            q = 2 * PI * (i + 0.5) / 8
            a.bolt((8.1 * math.cos(q), 8.1 * math.sin(q), 27.42), (0.33 * math.cos(q), 0.33 * math.sin(q), 0.94), 0.42, 0.3, lod=0)
    n = 11
    step = (HOSE1 - HOSE0) / n
    sag = lambda x: -0.55 * math.sin(PI * (x - HOSE0) / (HOSE1 - HOSE0))
    ring = lambda x, r, k: [V((x, r * math.sin(2 * PI * j / k), AXIS_Z + sag(x) + r * math.cos(2 * PI * j / k))) for j in range(k)]
    low, prof = [ring(HOSE0, 4.0, 16)], ((0.22, 4.42), (0.62, 4.42), (0.92, 3.86))
    for i in range(n):
        low += [ring(HOSE0 + step * (i + u), r, 16) for u, r in prof]
    low[-1] = ring(HOSE1, 4.0, 16)
    rich = [ring(HOSE0 + step * n * i / 260, 4.13 + 0.34 * math.tanh(2.2 * math.sin(2 * PI * n * i / 260 - 0.95)) + 0.02 * math.sin(i * 3.1), 80) for i in range(261)]
    a.grid(low, "rubber", caps=(False, False), high=rich, d=0.66)
    for x in (28.9, 42.9):                                                                               # hose clamps with their worm screw
        with a.at(DRUM):
            a.lathe([(4.2, x - 0.6), (4.72, x - 0.6), (4.72, x + 0.6), (4.2, x + 0.6)], "steel", K=16, lod=1, d=0.9)
            for i in range(44):
                with a.at(Matrix.Rotation(2 * PI * i / 44, 4, "Z") @ Matrix.Translation((4.74, 0, x))):
                    a.box((0.05, 0.16, 0.62), "hole", only_high=True)
        o = V((0, -0.62, 0.78)).normalized()
        c = V((x, 0, AXIS_Z)) + o * 5.0
        side = V((1, 0, 0)).cross(o)
        M = Matrix((V((1, 0, 0)), side, o)).transposed().to_4x4()
        M.translation = c
        a.box((1.35, 1.9, 0.85), "steel", M, c=0.15, lod=0)
        a.lathe_at(c + side * 0.9, side, [(0.42, 0.0), (0.42, 0.55), (0.0, 0.6)], "brass", 6, lod=0)


def oblong(w, h, r, K=28):
    """Outline of the mouth: half width, half height, corner radius; K points from the top clockwise"""
    n, out = K // 4, []
    for q, (sy, sz) in enumerate(((1, 1), (1, -1), (-1, -1), (-1, 1))):
        for j in range(n):
            t = math.radians(6 + 78 * j / (n - 1))
            t = t if q % 2 == 0 else math.radians(90) - t
            out.append((sy * (w - r + r * math.sin(t)), sz * (h - r + r * math.cos(t))))
    return out


def flat(x):
    """Size of the mouth's body at x"""
    s = max(0.0, min(1.0, (x - 44.8) / 17.0))
    s = s * s * (3 - 2 * s)
    return 4.75 + 8.95 * s, 4.75 - 0.35 * math.sin(PI * s) - 0.05 * s, 4.7 - 3.1 * s


def mouth(a):
    def body(xs, K):
        rows = []
        for x in xs:
            w, h, r = flat(x)
            rows.append([V((x, y, AXIS_Z + z)) for y, z in oblong(w, h, r, K)])
        return rows

    def dented(xs, K):
        rows = body(xs, K)
        for r in rows:
            for p in r:
                top = max(0.0, min(1.0, (p.z - AXIS_Z - 3.0)))
                rib = sum(math.exp(-((p.y - y0 * (p.x - 40) / 22) / 0.48) ** 4) for y0 in (-8.4, -4.2, 0, 4.2, 8.4)) * min(1, max(0, (p.x - 48.5) / 1.5)) * min(1, max(0, (60.0 - p.x) / 1.2))
                p.z += (0.30 * rib if p.z > AXIS_Z else -0.30 * rib) * min(1.0, abs(p.z - AXIS_Z) / 3)
                p.z -= top * 0.30 * math.exp(-((p.x - 55) ** 2 + (p.y + 7.5) ** 2) / 5.0)
        return rows
    a.grid(body((43.2, 46.0, 48.2, 50.8, 55.4, 58.0, 60.2, 62.6), 28), "paint", caps=(False, False), high=dented([43.2 + 19.4 * i / 110 for i in range(111)], 28 * 9), d=0.66)
    with a.at(DRUM):
        a.lathe([(4.3, 43.0), (5.05, 43.1), (5.05, 44.3), (4.7, 44.5)], "dark", K=16, lod=1, d=0.8)
    for s in (-1, 1):                                                                                    # welded along both sides, a strip of steel below the weld
        a.weld([V((x, s * (flat(x)[0] + 0.03), AXIS_Z)) for x in [45 + 17 * i / 40 for i in range(41)]], 0.23, 0.30, out=(0, s, 0))
    # steel lip
    def lip(K):
        return [[V((x, y, AXIS_Z + z)) for y, z in oblong(w, h, r, K)] for x, w, h, r in ((61.9, 13.75, 4.72, 1.6), (62.0, 14.0, 5.0, 1.75), (65.5, 14.0, 5.0, 1.75), (66.0, 13.75, 4.75, 1.6), (66.0, 13.35, 4.35, 1.3), (64.5, 13.2, 4.2, 1.2))]
    a.grid(lip(28), "steel", caps=(False, False), high=lip(28 * 5), d=0.85)
    a.grid([[V((x, y, AXIS_Z + z)) for y, z in oblong(w, h, r, 28)] for x, w, h, r in ((64.5, 13.2, 4.2, 1.2), (57.0, 11.0, 3.8, 1.6), (50.0, 5.6, 3.9, 3.5), (46.0, 4.2, 4.0, 3.9))], "inside", caps=(False, False), inside=True, d=0.32)
    a.grid([oblong3(46.0, 4.2, 4.0, 3.9), [V((46.0, 0, AXIS_Z))] * 28], "hole", caps=(False, False), face=(1, 0, 0), d=0.2, lod=1)
    for i in range(12):
        y = -11.9 + 23.8 * i / 11
        for s in (-1, 1):
            a.rivet((63.4, y, AXIS_Z + s * 5.0), (0, 0, s), 0.34)
    # short teeth
    for z, s, n, ln in ((AXIS_Z - 4.62, 1, 9, 2.0), (AXIS_Z + 4.62, -1, 8, 1.55)):
        for i in range(n):
            y = (i - (n - 1) / 2) * (2.72 if n == 9 else 3.05) + a.rng.uniform(-0.1, 0.1)
            t = ln + a.rng.uniform(-0.25, 0.15)
            root = [(65.2, y - 0.85, z - s * 0.42), (65.2, y + 0.85, z - s * 0.42), (65.2, y + 0.85, z + s * 0.45), (65.2, y - 0.85, z + s * 0.45)]
            half = [(65.9 + t * 0.35, y - 0.78, z - s * 0.40), (65.9 + t * 0.35, y + 0.78, z - s * 0.40), (65.9 + t * 0.35, y + 0.70, z + s * 0.34), (65.9 + t * 0.35, y - 0.70, z + s * 0.34)]
            tip = [(65.9 + t, y - 0.34, z - s * 0.22), (65.9 + t, y + 0.34, z - s * 0.22), (65.9 + t, y + 0.30, z - s * 0.08), (65.9 + t, y - 0.30, z - s * 0.08)]
            a.grid([[V(p) for p in q] for q in (root, half, tip)], "tin", caps=(False, True), lod=1, d=0.8)


def oblong3(x, w, h, r):
    return [V((x, y, AXIS_Z + z)) for y, z in oblong(w, h, r, 28)]


def fan(a):
    """Round X, its middle on the origin; seen from behind through the grille"""
    F = Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))
    with a.at(F, piece="Fan"):
        a.lathe([(0.0, -1.35), (0.75, -1.3), (1.55, -0.85), (1.75, -0.3), (1.75, 1.0), (1.2, 1.15)], "brass", K=14)
        a.bolt((0, 0, -1.32), (0, 0, -1), 0.5, 0.3, "steel", lod=0, washer=False)
        for i in range(7):
            def blade(m):
                rows = []
                for j in range(m + 1):
                    u = j / m
                    r = 1.5 + 5.0 * u
                    w = 0.42 - 0.05 * u + 0.10 * math.sin(PI * u)                                              # half angle of the blade
                    tw, mid = 0.95 - 0.40 * u, 0.28 * u * u
                    row = []
                    for k, thick in ((-1, 0), (-0.35, 1), (0.4, 1), (1, 0), (0.4, -1), (-0.35, -1)):
                        g = mid + w * k * (1 - 0.15 * u)
                        rr = min(r, 6.5) - (0.30 * abs(k) ** 3 * u)
                        row.append((rr * math.cos(g), rr * math.sin(g), k * w * r * 0.55 * tw * -1 + thick * 0.09 + 0.25 * (1 - k * k) * u))
                    rows.append(row)
                return rows
            with a.at(Matrix.Rotation(2 * PI * i / 7, 4, "Z")):
                a.grid(blade(4), "blade" if i else "paint_red", caps=(False, True), high=blade(14), d=1.0)
                for r in (2.1, 2.7):
                    a.rivet((r * math.cos(0.05), r * math.sin(0.05), -0.2), (0.0, 0.25, -1), 0.17, "steel")


def needle(a):
    """Pivot on the origin, points to +Z, its face looks to -X"""
    N = Matrix(((0, 0, -1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))                                         # local x = up, y = right, z = to the eye
    with a.at(N, piece="Needle", d=1.8):
        a.grid([[(x, y, z) for y, z in ((-w, 0.05), (0, 0.12), (w, 0.05), (0, 0.03))] for x, w in ((-0.85, 0.20), (-0.55, 0.16), (0.0, 0.17), (1.3, 0.10), (2.12, 0.02))], "mark_red")
        a.lathe([(0.42, 0.02), (0.40, 0.22), (0.26, 0.30), (0.0, 0.31)], "brass", K=10)


def soil(a):
    """Heap in the jar: turns about Z, a swirl runs round it and up to a tip that lies beside the middle"""
    H, RR = 9.5, 5.4

    def heap(n, m, rough):
        rows = []
        for i in range(m + 1):
            u = i / m
            row = []
            for k in range(n):
                t = 2 * PI * k / n
                if u < 0.55:                                                                             # wall
                    q = u / 0.55
                    r, z = RR * (0.93 + 0.07 * min(1, q * 5)) - 0.10 * q, 6.6 * q
                    r -= 0.16 * (0.5 + 0.5 * math.sin(2 * t + q * 5.0)) + 0.10 * abs(noise.noise(V((math.cos(t) * 2.2, math.sin(t) * 2.2, z * 0.7)))) * 2
                    z += (0.55 * math.sin(t + 0.6) + 0.25 * math.sin(2 * t)) * q
                else:                                                                                    # top: a cone with a spiral ridge
                    q = (u - 0.55) / 0.45
                    r = (RR - 0.16) * (1 - q) ** 0.9
                    z = 6.6 + (H - 6.6) * (1 - (1 - q) ** 1.25)
                    z += (0.55 * math.sin(t + 0.6) + 0.25 * math.sin(2 * t)) * (1 - q)
                    z += 0.42 * math.sin(2 * t - 7.5 * (1 - q)) * math.sin(PI * min(1, q * 1.12))
                    z += 0.35 * noise.noise(V((r * math.cos(t) * 0.9, r * math.sin(t) * 0.9, 3.0))) * (1 - q * 0.5)
                if rough:
                    pass
                x = 0.35 * max(0.0, u - 0.55) * 2
                row.append((min(RR, r) * math.cos(t) + (x if u > 0.55 else 0), min(RR, r) * math.sin(t), min(H, max(0.0, z))))
            rows.append(row)
        rows[-1] = [rows[-1][0]] * n
        return rows
    with a.at(piece="Soil"):
        rows = heap(28, 18, False)
        a.grid(rows, "soil", caps=(True, False), high=False)
        bits = random.Random(5)
        for i in range(16):                                                                              # lumps that stick out of it
            t, q = bits.uniform(0, 2 * PI), bits.uniform(0.62, 0.92)
            j = int(q * 18)
            p = V(rows[j][int(t / (2 * PI) * 28)])
            r = bits.uniform(0.35, 0.75)
            lump = []
            for s, z in ((0.0, -0.8), (0.85, -0.45), (1.0, 0.2), (0.55, 0.75), (0.0, 0.85)):
                lump.append([p + V((r * s * math.cos(w) * bits.uniform(0.75, 1.1), r * s * math.sin(w) * bits.uniform(0.75, 1.1), r * z)) if s else p + V((0, 0, r * z)) for w in [2 * PI * k / 6 for k in range(6)]])
            for row in lump:
                for v in row:
                    d = math.hypot(v.x, v.y)
                    v.z = min(v.z, H)
                    if d > RR:
                        v.x, v.y = v.x * RR / d, v.y * RR / d
            a.grid(lump, "soil", caps=(False, False), high=False, lod=0, ang=60)


def lathe_at(self, loc, axis, prof, mat, K, **kw):
    with self.at(along(axis, loc)):
        self.lathe(prof, mat, K=K, **kw)


Machine.lathe_at = lathe_at


build_order = (shell_drum, handle, gauge, jar, sides, side_handle, exhaust, hose, mouth, fan, needle, soil)


def build():
    a = Machine()
    for part in build_order:
        part(a)
    return a


# -- from grids to models --------------------------------------------------------------------------------------------------
def runs(P, closed, ang):
    """Where the surface folds: [first, last] ring and column of each island"""
    n, K = len(P), len(P[0])
    lim = math.cos(math.radians(ang))
    nr = [[None] * K for _ in range(n - 1)]
    for i in range(n - 1):
        for k in range(K if closed else K - 1):
            j = (k + 1) % K
            v = (P[i][j] - P[i][k]).cross(P[i + 1][k] - P[i][k]) + (P[i + 1][k] - P[i + 1][j]).cross(P[i][j] - P[i + 1][j])
            nr[i][k] = v.normalized()
    cut = [i for i in range(1, n - 1) if sum(a.dot(b) < lim for a, b in zip(nr[i - 1], nr[i]) if a and b and a.length and b.length) > K * 0.3]
    ring = [0] + cut + [n - 1]
    fold = [k for k in range(0 if closed else 1, K if closed else K - 1) if sum(nr[i][k - 1].dot(nr[i][k]) < lim for i in range(n - 1) if nr[i][k - 1].length and nr[i][k].length) > (n - 1) * 0.5]
    if closed:
        cols = [(a, b) for a, b in zip(fold, fold[1:] + [fold[0] + K])] if len(fold) > 1 else [(0, K)]
    else:
        c = [0] + fold + [K - 1]
        cols = list(zip(c, c[1:]))
    return list(zip(ring, ring[1:])), cols


def thin(P, i0, i1, tol):
    """The rings that must stay between i0 and i1 so that nothing moves by more than tol"""
    keep, todo = {i0, i1}, [(i0, i1)]
    while todo and tol:
        a, b = todo.pop()
        if b - a < 2:
            continue
        worst, at = 0.0, None
        A, B = P[a], P[b]
        for i in range(a + 1, b):
            e = 0.0
            for p, q, r in zip(P[i], A, B):
                d = r - q
                t = max(0.0, min(1.0, (p - q).dot(d) / d.length_squared)) if d.length_squared > 1e-9 else 0.0
                e = max(e, (q + d * t - p).length)
            if e > worst:
                worst, at = e, i
        if worst > tol:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return sorted(keep) if tol else list(range(i0, i1 + 1))


def columns(k0, k1, size, lod):
    n = k1 - k0
    if lod == 0 or n < 3:
        return list(range(k0, k1 + 1))
    least = (5 if size > 2 else 3) if lod == 1 else (7 if size > 5 else 5 if size > 2 else 3)
    step = next((s for s in ((2,) if lod == 1 else (4, 3, 2)) if n % s == 0 and n // s >= least), 1)
    return list(range(k0, k1 + 1, step))


def chart(part):
    """Flat place of every corner in cm: {(island, ring, column): (u, v)}"""
    P, K, out = part["P"], len(part["P"][0]), {}
    part["rows"], part["cols"] = runs(P, part["closed"], part["ang"])
    for bi, (i0, i1) in enumerate(part["rows"]):
        whole = part["closed"] and len(part["cols"]) == 1
        rings = P[i0:i1 + 1]
        mids = [sum(r, V((0, 0, 0))) / K for r in rings]
        rad = [sum((p - c).length for p in r) / K if (r[0] - r[K // 2]).length > 1e-5 else 0.0 for r, c in zip(rings, mids)]
        slant = [0.0]
        for a, b in zip(rings, rings[1:]):
            slant.append(slant[-1] + sum((p - q).length for p, q in zip(a, b)) / K)
        if whole and abs(rad[-1] - rad[0]) > 0.6 * max(slant[-1], 1e-6) and min(rad[0], rad[-1]) < 0.62 * max(rad[0], rad[-1]):                                      # a disc or a flat cone lies flat as it is
            for i, (r, c) in enumerate(zip(rings, mids)):
                rho = (rad[0] + slant[i] if rad[-1] > rad[0] else rad[-1] + slant[-1] - slant[i]) * (rad[i] > 0)
                for k in range(K + 1):
                    t = 2 * PI * k / K
                    out[(bi, 0, i0 + i, k)] = (rho * math.cos(t), rho * math.sin(t))
            continue
        for bj, (k0, k1) in enumerate(part["cols"]):
            lens = []
            for r in rings:
                s = [0.0]
                for k in range(k0, k1):
                    s.append(s[-1] + (r[(k + 1) % K] - r[k % K]).length)
                lens.append(s)
            tot = [s[-1] for s in lens]
            if min(tot) > 0.62 * max(tot):
                avg = [sum(s[j] for s in lens) / len(lens) for j in range(k1 - k0 + 1)]
                lens = [avg] * len(lens)
            ds = [0.0]
            for a, b in zip(rings, rings[1:]):
                ds.append(ds[-1] + sum((a[k % K] - b[k % K]).length for k in range(k0, k1 + 1)) / (k1 - k0 + 1))
            for i, s in enumerate(lens):
                for j, x in enumerate(s):
                    out[(bi, bj, i0 + i, k0 + j)] = (x - s[-1] / 2, ds[i])
    return out


def faces_of(part, lod):
    """Faces as lists of corners (island, side island, ring, column); caps are islands -1 and -2"""
    P, K = part["P"], len(part["P"][0])
    mid = sum((p for r in P for p in r), V((0, 0, 0))) / (len(P) * K)
    size = max(sum((p - sum(r, V((0, 0, 0))) / K).length for p in r) / K for r in P)
    del mid
    out, used = [], set()
    same = lambda a, b: (a - b).length < 1e-5
    for bi, (i0, i1) in enumerate(part["rows"]):
        R_ = thin(P, i0, i1, TOL[lod] * part["slack"])
        for bj, (k0, k1) in enumerate(part["cols"]):
            C = columns(k0, k1, size, lod)
            used |= {k % K for k in C}
            for a, b in zip(R_, R_[1:]):
                for k, j in zip(C, C[1:]):
                    q = [(bi, bj, a, k), (bi, bj, a, j), (bi, bj, b, j), (bi, bj, b, k)]
                    if same(P[a][k % K], P[a][j % K]):
                        q = [q[0], q[2], q[3]]
                    elif same(P[b][k % K], P[b][j % K]):
                        q = q[:3]
                    if len(q) > 2:
                        out.append(q)
    if part["closed"]:
        ks = sorted(used)
        out += [[(c, 0, i, k) for k in ks[::s]] for c, i, s, yes in ((-1, 0, -1, part["caps"][0]), (-2, len(P) - 1, 1, part["caps"][1])) if yes and not same(P[i][0], P[i][K // 2])]
    if wrong(P, part["closed"], part["inside"], part["face"], True):
        out = [f[::-1] for f in out]
    return out


def cap_chart(part):
    out = {}
    for c, i in ((-1, 0), (-2, len(part["P"]) - 1)):
        r = part["P"][i]
        mid = sum(r, V((0, 0, 0))) / len(r)
        nrm = sum(((a - mid).cross(b - mid) for a, b in zip(r, r[1:] + r[:1])), V((0, 0, 0)))
        if nrm.length < 1e-9:
            continue
        M = along(nrm, mid).inverted()
        for k, p in enumerate(r):
            q = M @ p
            out[(c, 0, i, k)] = (q.x, q.y)
    return out


APART = {"Body": V((0, 0, 0)), "Fan": V((0, 60, 0)), "Needle": V((0, 90, 0)), "Soil": V((0, 0, 0))}                  # while baking the loose parts lie beside the body


def model(a, name, pieces, lod, uv=None, nrm=None, glass=True, only=None, unit=1.0, shift=False):
    """Blender object from the light grids. uv, nrm: {corner: value} taken over from the nearest model"""
    bm = bmesh.new()
    luv, key = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.int.new("key")
    keys, book = [], {}
    for pi, part in enumerate(a.low):
        if part["piece"] not in pieces or part["lod"] < lod or (part["glass"] and not glass):
            continue
        P, vs, ch = part["P"], {}, None if uv else {**chart(part), **cap_chart(part)}
        off = APART[part["piece"]] if shift else V((0, 0, 0))
        for f in faces_of(part, lod):
            ring = []
            for c in f:
                p = P[c[2]][c[3] % len(P[0])]
                spot = tuple(round(x, 4) for x in p)                                                              # one vertex for the tip of a cone
                if spot not in vs:
                    q = p + off
                    vs[spot] = bm.verts.new((q.x * unit, -q.y * unit, q.z * unit))
                ring.append(vs[spot])
            if len(set(ring)) < 3 or len(set(ring)) < len(ring):
                continue
            try:
                g = bm.faces.new(ring)
            except ValueError:
                continue
            g.smooth, g.material_index = True, 1 if part["glass"] else 0
            for lp, c in zip(g.loops, f):
                k = (pi,) + c
                if k not in book:
                    book[k] = len(keys)
                    keys.append(k)
                lp[key] = book[k]
                q = uv[k] if uv else (ch[c][0] * part["d"] * 0.01, ch[c][1] * part["d"] * 0.01)
                lp[luv].uv = q
    angs = {pi: math.radians(p["ang"]) for pi, p in enumerate(a.low)}
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angs[keys[e.link_loops[0][key]][0]]:
            e.smooth = False
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ids = np.empty(len(me.loops), dtype=np.int32)
    me.attributes["key"].data.foreach_get("value", ids)
    if nrm:
        have = [nrm.get(keys[i]) for i in ids]
        base = [n.vector.copy() for n in me.corner_normals]
        me.normals_split_custom_set([h if h is not None else b for h, b in zip(have, base)])
    return ob, keys, ids


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def rich(a, piece, shift=False):
    """The object with all details and shaders"""
    bm = a.high[piece]
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(32):
            e.smooth = False
    me = bpy.data.meshes.new("Rich_" + piece)
    bm.to_mesh(me)
    for m in a.mats:
        me.materials.append(shader(m))
    ob = bpy.data.objects.new("Rich_" + piece, me)
    if shift:
        o = APART[piece]
        ob.location = (o.x, -o.y, o.z)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def pick(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def read(im, size):
    x = np.empty(size * size * 4, dtype=np.float32)
    im.pixels.foreach_get(x)
    return x.reshape(size, size, 4)


def save_png(name, folder, arr, data=False):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=arr.shape[2] == 4)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    full = np.ones((h, w, 4), dtype=np.float32)
    full[..., :arr.shape[2]] = arr
    im.pixels.foreach_set(full.ravel())
    im.update()
    im.filepath_raw, im.file_format = os.path.join(folder, name + ".png"), "PNG"
    im.save()
    return im


def buried(low, full, tex, step=2):
    """Texels whose bake ray starts inside a neighbouring part (beside a wire, under the bezel): they would show that part's dark underside. And the texels no face covers"""
    P, F = [], []
    for o in full:
        k, off = len(P), o.location
        P += [v.co + off for v in o.data.vertices]
        F += [[k + i for i in f.vertices] for f in o.data.polygons]
    tree = BVHTree.FromPolygons(P, F)
    n = tex // step
    bad, cover = np.zeros((n, n), dtype=bool), np.zeros((n, n), dtype=bool)
    me, uv = low.data, low.data.uv_layers.active.data
    for f in me.polygons:
        L = list(f.loop_indices)
        for j in range(1, len(L) - 1):
            t = (L[0], L[j], L[j + 1])
            A, B, C = (np.array(uv[i].uv) * n for i in t)
            det = (B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])
            if abs(det) < 1e-9:
                continue
            x0, y0 = np.floor(np.minimum(np.minimum(A, B), C)).astype(int)
            x1, y1 = np.ceil(np.maximum(np.maximum(A, B), C)).astype(int)
            x, y = np.meshgrid(np.arange(max(x0, 0), min(x1, n)), np.arange(max(y0, 0), min(y1, n)))
            b = ((x + 0.5 - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (y + 0.5 - A[1])) / det
            c = ((B[0] - A[0]) * (y + 0.5 - A[1]) - (x + 0.5 - A[0]) * (B[1] - A[1])) / det
            ok = (b >= -0.02) & (c >= -0.02) & (b + c <= 1.02)
            Q, N = [me.vertices[me.loops[i].vertex_index].co for i in t], [me.corner_normals[i].vector for i in t]
            for px, py, v, w in zip(x[ok], y[ok], b[ok], c[ok]):
                cover[py, px] = True
                d = (N[0] * (1 - v - w) + N[1] * v + N[2] * w).normalized()
                hit = tree.ray_cast(Q[0] * (1 - v - w) + Q[1] * v + Q[2] * w + d * 0.33, -d, 0.8)
                if hit[0] is None or hit[1].dot(d) < 0:
                    bad[py, px] = True
    bad |= grow(bad, 1) | (grow(bad, 3) & ~cover)
    print("[G83] %.1f %% of the covered texels are filled from beside them" % (100.0 * (bad & cover).sum() / cover.sum()))
    return bad.repeat(step, 0).repeat(step, 1)


def refill(arr, bad, rounds=60):
    """Grows the good texels into the bad ones"""
    arr, bad, n = arr.copy(), bad.copy(), bad.shape[0]
    for _ in range(rounds):
        y, x = np.nonzero(bad)
        if not len(y):
            break
        total, count = np.zeros((len(y), arr.shape[2]), dtype=np.float32), np.zeros((len(y), 1), dtype=np.float32)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            u, v = np.clip(y + dy, 0, n - 1), np.clip(x + dx, 0, n - 1)
            g = ~bad[u, v][:, None]
            total += arr[u, v] * g
            count += g
        k = count[:, 0] > 0
        arr[y[k], x[k]] = total[k] / count[k]
        bad[y[k], x[k]] = False
    return arr


def bake(a, tex, samples, folder):
    """Lays out the light model, bakes the rich one onto it, writes the pictures. Returns uv and normal of every corner"""
    sc = bpy.context.scene
    low, keys, ids = model(a, "Low", ("Body", "Fan", "Needle"), 0, glass=False, shift=True)
    pick(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=3.2 / tex, rotate=True, scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = low.data
    uvs, nrm = {}, {}
    lay = me.uv_layers.active.data
    for i, (d, n) in enumerate(zip(lay, me.corner_normals)):
        k = keys[ids[i]]
        uvs[k] = tuple(d.uv)
        nrm.setdefault(k, V((0, 0, 0)))
        nrm[k] += n.vector
    nrm = {k: v.normalized() for k, v in nrm.items()}
    if tex:
        area = sum(p.area for p in me.polygons)
        q = np.array([d.uv[:] for d in lay]).reshape(-1, 3, 2)
        fill = np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])).sum() / 2 if q.shape[2] == 3 else np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])).sum() / 2
        print("[G83] light model %d tris, %.0f cm2, picture filled %.0f %%, about %.0f px/cm" % (len(me.polygons), area, fill * 100, tex * math.sqrt(fill / area)))
    if folder is None:
        bpy.data.objects.remove(low)
        return uvs, nrm
    full = [rich(a, p, True) for p in ("Body", "Fan", "Needle")]
    print("[G83] rich model %d faces" % sum(len(o.data.polygons) for o in full))
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples = samples
    sc.world = sc.world or bpy.data.worlds.new("w")
    b = sc.render.bake
    b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance, b.margin = True, 0.33, 0.8, max(4, tex // 170)
    im = {k: bpy.data.images.new("bake_" + k, tex, tex, float_buffer=k == "N") for k in ("BC", "R", "M", "N", "AO")}
    for k, i in im.items():
        i.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    target = bpy.data.materials.new("target")
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = node
    me.materials.append(target)
    pick(*full, low)
    find = lambda nt, kind: next(x for x in nt.nodes if x.type == kind)

    def emit(socket):
        undo = []
        for m in full[0].data.materials:
            nt = m.node_tree
            s, em = find(nt, "BSDF_PRINCIPLED").inputs[socket], nt.nodes.new("ShaderNodeEmission")
            if s.is_linked:
                nt.links.new(s.links[0].from_socket, em.inputs[0])
            else:
                v = s.default_value
                em.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1.0)
            nt.links.new(em.outputs[0], find(nt, "OUTPUT_MATERIAL").inputs[0])
            undo.append((nt, em))
        return undo
    for k, socket in (("BC", "Base Color"), ("R", "Roughness"), ("M", "Metallic"), ("N", None), ("AO", None)):
        node.image = im[k]
        undo = emit(socket) if socket else []
        if k == "N":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z", use_selected_to_active=True, cage_extrusion=0.33, max_ray_distance=0.8)
        else:
            sc.cycles.samples = samples * 2 if k == "AO" else samples
            bpy.ops.object.bake(type="EMIT" if socket else "AO", use_selected_to_active=True, cage_extrusion=0.33, max_ray_distance=0.8)
        for nt, em in undo:
            nt.nodes.remove(em)
        for m in full[0].data.materials:
            nt = m.node_tree
            nt.links.new(find(nt, "BSDF_PRINCIPLED").outputs[0], find(nt, "OUTPUT_MATERIAL").inputs[0])
        print("[G83] baked", k)
    os.makedirs(folder, exist_ok=True)
    bad = buried(low, full, tex)
    save_png("T_SoilVacuum_BC", folder, refill(read(im["BC"], tex)[..., :3], bad))
    save_png("T_SoilVacuum_N", folder, refill(read(im["N"], tex)[..., :3], bad), True)
    orm = np.stack([read(im[k], tex)[..., 0] for k in ("AO", "R", "M")], axis=-1)
    save_png("T_SoilVacuum_ORM", folder, refill(orm, bad), True)
    for o in full + [low]:
        bpy.data.objects.remove(o)
    return uvs, nrm


def glass_picture(folder, n=512):
    """R: dust, G: streaks and finger marks, B: fine scratches; it repeats round the jar"""
    rng = np.random.default_rng(83)

    def soft(beta, stretch=(1, 1)):
        f = np.fft.fft2(rng.standard_normal((n, n)))
        y, x = np.meshgrid(np.fft.fftfreq(n) * n * stretch[0], np.fft.fftfreq(n) * n * stretch[1], indexing="ij")
        k = np.sqrt(x * x + y * y)
        k[0, 0] = 1
        g = np.real(np.fft.ifft2(f / k ** beta))
        return (g - g.mean()) / g.std()
    v = np.linspace(0, 1, n)[:, None]                                                                                  # row 0 = foot of the jar
    foot, top = np.exp(-v * 7), np.exp(-(1 - v) * 9)
    dust = np.clip(0.18 + 0.13 * soft(1.6) + 0.08 * soft(0.7) + 0.65 * foot + 0.35 * top, 0, 1)
    streak = np.clip((soft(1.3, (0.12, 1.0)) - 0.7) * 0.5, 0, 1) * np.clip(soft(2.0) * 0.5 + 0.6, 0, 1)
    scr = np.zeros((n, n))
    for _ in range(70):
        x, y, t, ln = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(-0.6, 0.6) + (1.57 if rng.random() < 0.25 else 0), int(rng.uniform(20, 130))
        for s in range(ln):
            scr[int(y + s * math.sin(t)) % n, int(x + s * math.cos(t)) % n] = max(0.3, 1 - abs(2 * s / ln - 1))
    save_png("T_SoilVacuum_Glass", folder, np.stack([dust, streak, scr], axis=-1).astype(np.float32), True)


def glass_uv(a):
    """The glass has a picture of its own: once round the jar, foot to neck"""
    out = {}
    for pi, part in enumerate(a.low):
        if part["glass"]:
            ch = {**chart(part), **cap_chart(part)}
            n, K = len(part["P"]), len(part["P"][0])
            jar_ = n > 5
            for c in ch:
                r = part["P"][c[2]][c[3] % K]
                out[(pi,) + c] = (c[3] / K, (r.z - JAR.z) / 12.4) if jar_ else (0.5 + ch[c][0] / 12, 0.55 + ch[c][1] / 12)
    return out


def soil_uv(a):
    """The mine's soil picture shows 2.2 m of wall; here the repeat is 40 cm, wound round the heap, so that stones look like crumbs"""
    out = {}
    for pi, part in enumerate(a.low):
        if part["piece"] != "Soil":
            continue
        ch = {**chart(part), **cap_chart(part)}
        K, P = len(part["P"][0]), part["P"]
        for c in ch:
            p = P[c[2]][c[3] % K]
            t, run = 2 * PI * c[3] / K, sum((P[i][0] - P[i - 1][0]).length for i in range(1, c[2] + 1))
            out[(pi,) + c] = (p.x / 22.0 + 0.1 * pi, p.y / 22.0) if c[0] < 0 or len(P) < 8 else (2.0 * t / (2 * PI) + run * 0.030, run / 18.0)
    return out


def export(a, uvs, nrm, folder):
    os.makedirs(folder, exist_ok=True)
    slot = lambda n: bpy.data.materials.get(n) or bpy.data.materials.new(n)
    uvs = {**uvs, **glass_uv(a), **soil_uv(a)}
    for piece in PIECES:
        counts = []
        for lod in range(3):
            name = "SM_SoilVacuum" + ("" if piece == "Body" else "_" + piece) + ("_LOD%d" % lod if lod else "")
            ob, keys, _ = model(a, name, (piece,), lod, uvs, nrm if lod else None, unit=0.01)
            for m in ("M_SoilVacuum_Soil",) if piece == "Soil" else ("M_SoilVacuum", "M_SoilVacuum_Glass") if piece == "Body" else ("M_SoilVacuum",):
                ob.data.materials.append(slot(m))
            for k in ("key",):
                ob.data.attributes.remove(ob.data.attributes[k])
            pick(ob)
            bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                     mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
            counts.append(tris(ob))
            if not lod:
                q = [v.co * 100 for v in ob.data.vertices]
                print("[G83] %s in Unreal: x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (name, min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q)))
            bpy.data.objects.remove(ob)
        print("[G83] %s triangles %s" % (piece, counts))


# -- pictures ----------------------------------------------------------------------------------------------------------------
def baked_look(folder):
    m = bpy.data.materials.new("Baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = {}
    for k in ("BC", "N", "ORM"):
        tx[k] = nt.nodes.new("ShaderNodeTexImage")
        tx[k].image = bpy.data.images.load(os.path.join(folder, "T_SoilVacuum_%s.png" % k), check_existing=False)
        tx[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, g, c, i, nm = (nt.nodes.new("ShaderNode" + x) for x in ("SeparateColor", "SeparateColor", "CombineColor", "Math", "NormalMap"))
    i.operation = "SUBTRACT"
    i.inputs[0].default_value = 1.0
    for p, q in ((tx["BC"].outputs[0], bs.inputs["Base Color"]), (tx["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"]), (tx["N"].outputs[0], g.inputs[0]),
                 (g.outputs[0], c.inputs[0]), (g.outputs[1], i.inputs[1]), (i.outputs[0], c.inputs[1]), (g.outputs[2], c.inputs[2]), (c.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
        nt.links.new(p, q)
    return m


def plain_look(name, col, rough=0.9, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = lin(col), rough, alpha
    return m


VIEWS = {"rear": ((-25, -13, 20), (17, 0, 8), 24), "left": ((26, -78, 16), (31, 0, 7), 50), "front": ((95, -62, 38), (34, 0, 5), 50), "gauge": ((-9, -13, 25), (14, -2, 14.5), 45),
         "right": ((8, 66, 30), (26, 0, 6), 45), "top": ((20, -1, 95), (31, 0, 5), 50), "below": ((-8, -48, -38), (28, 0, 0), 45), "mouth": ((88, 26, 14), (60, 0, 3), 50)}


def stage(a, folder, show_rich, uvs=None, nrm=None, lod=0):
    objs = []
    if show_rich:
        for p in ("Body", "Fan", "Needle"):
            objs.append(rich(a, p))
    else:
        m = baked_look(folder)
        for p in ("Body", "Fan", "Needle"):
            objs.append(model(a, "Show_" + p, (p,), lod, {**uvs, **glass_uv(a)}, nrm if lod else None, glass=False)[0])
            objs[-1].data.materials.append(m)
    f, nd = objs[1], objs[2]
    f.location = (FAN.x, -FAN.y, FAN.z)
    nd.matrix_world = Matrix.Translation((DIAL.x, -DIAL.y, DIAL.z)) @ Matrix.Rotation(TILT, 4, "Y") @ Matrix.Rotation(math.radians(50), 4, "X")
    g = model(a, "Show_Glass", ("Body",), 0, {**uvs, **glass_uv(a)} if uvs else None)[0]
    g.data.materials.append(plain_look("g0", "#FFFFFF"))
    g.data.materials.append(plain_look("g1", "#CFE0DC", 0.08, 0.05))
    bm = bmesh.new()
    bm.from_mesh(g.data)
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.material_index == 0], context="FACES")
    bm.to_mesh(g.data)
    bm.free()
    s = model(a, "Show_Soil", ("Soil",), 0, soil_uv(a))[0]
    s.location, s.scale = (JAR.x, -JAR.y, JAR.z), (1, 1, 0.62)
    s.data.materials.append(plain_look("s", "#7A5638"))
    im = os.path.join(ROOT, "SourceArt", "Art", "DailyCave", "Textures", "T_CaveSoil_BC.png")
    if os.path.exists(im):
        nt = s.data.materials[0].node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(im, check_existing=True)
        t.image.alpha_mode = "CHANNEL_PACKED"
        nt.links.new(t.outputs[0], next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"])
    return objs + [g, s]


def light(sc, sun=2.6, sky=0.55):
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = next((x for x in nt.nodes if x.type == "BACKGROUND"), None) or nt.nodes.new("ShaderNodeBackground")
    o = next((x for x in nt.nodes if x.type == "OUTPUT_WORLD"), None) or nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], o.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.70, 0.76, 0.86, 1), sky
    for rot, e, col in (((0.75, 0.25, 0.8), sun, (1, 0.94, 0.84)), ((1.1, 0, -2.2), sun * 0.35, (0.75, 0.86, 1.0))):
        d = bpy.data.lights.new("s", "SUN")
        d.energy, d.angle, d.color = e, 0.10, col
        q = bpy.data.objects.new("s", d)
        q.rotation_euler = rot
        sc.collection.objects.link(q)


def camera(sc, eye, aim, lens):
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.lens, c.data.clip_start, c.data.clip_end = lens, 0.5, 2000
    sc.collection.objects.link(c)
    e, t = V((eye[0], -eye[1], eye[2])), V((aim[0], -aim[1], aim[2]))
    c.location = e
    c.rotation_euler = (t - e).to_track_quat("-Z", "Y").to_euler()
    sc.camera = c
    return c


def shoot(names, tag, size=(1280, 860), samples=48):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size
    os.makedirs(PREVIEW, exist_ok=True)
    light(sc)
    for n in names:
        camera(sc, *VIEWS[n])
        sc.render.filepath = os.path.join(PREVIEW, "%s_%s.png" % (tag, n))
        bpy.ops.render.render(write_still=True)
        print("[G83] picture", sc.render.filepath)


def grow(a, r):
    """Widest value within r pixels"""
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if 0 < dx * dx + dy * dy <= r * r + 1:
                out = np.maximum(out, np.roll(a, (dy, dx), (0, 1)))
    return out


def soften(a, r):
    for ax in (0, 1):
        a = sum(np.roll(a, k, ax) for k in range(-r, r + 1)) / (2 * r + 1)
    return a


def icon(a, path, size=256):
    """The picture for the hot bar in the manner of its neighbours: strong light, rich colour, dark outline, clear at 50 px. Mirrored, so that the mouth is on the right"""
    sc = bpy.context.scene
    objs = stage(a, None, True)
    for m, col, al in (("g1", "#A9D3E0", 0.10), ("s", "#7E4C28", 1.0)):
        b = next(x for x in bpy.data.materials[m].node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value, b.inputs["Alpha"].default_value = lin(col), al
        for k in list(b.inputs["Base Color"].links):
            bpy.data.materials[m].node_tree.links.remove(k)
    objs[-1].scale = (1, 1, 0.95)
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising, sc.render.film_transparent = 96, True, True
    sc.view_settings.view_transform = "Standard"
    n = size * 4                                                                                         # drawn four times as large
    sc.render.resolution_x = sc.render.resolution_y = n
    light(sc, 4.2, 0.95)
    c = camera(sc, (135, -118, 74), (31, 0, 7), 78)
    c.rotation_euler.rotate_axis("Z", math.radians(-9))
    os.makedirs(PREVIEW, exist_ok=True)
    raw = sc.render.filepath = os.path.join(PREVIEW, "icon_raw.png")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(raw, check_existing=False)
    p = read(im, n)[:, ::-1].copy()
    ys, xs = np.where(p[..., 3] > 0.1)                                                                   # cut out, centred, 7 % of air
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    side = int(max(y1 - y0, x1 - x0) / 0.88)
    q = np.zeros((side, side, 4), dtype=np.float32)
    oy, ox = (side - (y1 - y0)) // 2, (side - (x1 - x0)) // 2
    q[oy:oy + y1 - y0, ox:ox + x1 - x0] = p[y0:y1, x0:x1]
    t = (np.arange(n) + 0.5) * side / n
    i = np.clip(t.astype(int), 0, side - 1)
    p = q[i][:, i]
    rgb, al = p[..., :3], p[..., 3:4]
    grey = rgb @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
    rgb = np.clip(grey[..., None] + (rgb - grey[..., None]) * 1.28, 0, 1)
    rgb = np.clip(rgb + (rgb - soften(rgb * al, 10) / np.maximum(soften(al, 10), 1e-3)) * 0.55, 0, 1)          # forms stand out as if painted
    rgb = np.clip((rgb - 0.5) * 1.10 + 0.545, 0, 1)
    line = soften(grow(al[..., 0], 7), 1)[..., None]
    inner = 1 - soften(1 - al[..., 0], 5)[..., None]
    rgb = rgb * (0.45 + 0.55 * np.clip(inner * 1.9 - 0.9, 0, 1))                                        # darker towards the outline
    ink = np.array([0.150, 0.110, 0.165], dtype=np.float32)
    rgb = rgb * al + ink * (1 - al)
    pre = np.concatenate([rgb * line, line], axis=-1).reshape(size, 4, size, 4, 4).mean((1, 3))
    out = np.concatenate([pre[..., :3] / np.maximum(pre[..., 3:], 1e-4), pre[..., 3:]], axis=-1)
    folder, name = os.path.split(path)
    save_png(name[:-4], folder, np.clip(out, 0, 1).astype(np.float32))
    print("[G83] icon", path)


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    draft = "draft" in args
    folder = os.path.join(PREVIEW, "Draft") if draft else os.path.join(OUT, "Textures")
    a = build()
    views = next((x[5:].split(",") for x in args if x.startswith("look=")), [])
    if "bake" in args:
        uvs, nrm = bake(a, 1024 if draft else 2048, 6 if draft else 28, folder)
        glass_picture(folder)
    elif "icon" not in args:
        uvs, nrm = bake(a, 2048, 0, None)
    if "count" in args:
        for part in build_order:
            b = Machine()
            part(b)
            row = []
            for lod in range(3):
                row.append(sum(len(f) - 2 for q in b.low if q["lod"] >= lod and (chart(q) or True) for f in faces_of(q, lod)))
            print("[G83] %-12s %s" % (part.__name__, row))
    if "bake" in args or "export" in args:
        export(a, uvs, nrm, os.path.dirname(folder) if not draft else folder)
    if "icon" in args:
        icon(a, os.path.join(PREVIEW, "icon.png") if draft else ICON)
    elif views:
        lod = next((int(x[4:]) for x in args if x.startswith("lod=")), 0)
        stage(a, folder, "rich" in args, uvs, nrm, lod)
        shoot(views, "rich" if "rich" in args else "baked%s" % (lod or ""))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
