"""
G-85: the sickle for the corn field.

  SourceArt/Art/Tools/Sickle/SM_Tool_Sickle.fbx, _LOD1, _LOD2; Textures/T_Tool_Sickle_BC/_N/_ORM (1024)
  SourceArt/UI/Theme/IronBrass/T_Icon_IB_Sickle.png        picture for the hot bar

UNREAL's axes and centimetres: origin = middle of the right fist, handle along Z (-9 .. +8.5, thumb side up), the blade leaves its top, bulges to -X and hooks
over to +X (highest point z = 42, tip x = 30, z = 30); the ground inner edge looks to +X and to the hand, the flat sides are +-Y.
Grids, bake and pictures are those of build_chain_saw_g84.py; new here are the blade, its shader and the wood.

  blender --background --factory-startup --python Tools/Blender/build_sickle_g85.py -- [draft] [bake] [export] [look=left,right,front,back,root] [lod=1] [icon] [rich] [beside]
     bake   pictures and models (draft: small and quick, into Saved/)     look   pictures of the finished model -> Saved/SicklePreview
     export models only, the pictures stay                                rich   the pictures show the rich model with its shaders; beside: our axe next to it
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_chain_saw_g84 as g                                                                            # noqa: E402
from dorm_detail_kit import ROOT, lin                                                                       # noqa: E402

PI, V = math.pi, Vector
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "Sickle")
PREVIEW = os.environ.get("SICKLE_PREVIEW", os.path.join(ROOT, "Saved", "SicklePreview"))
FAT = 1.0                                                  # only the picture for the hot bar is drawn stouter than the model, to be clear at 50 px
ICON = os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_Sickle.png")

# -- looks: a, b two tones, under = where it is worn. The colours are those of our axe (tool_kit_g91.py) -----------------------------
STY = {
    "blade": dict(kind="blade", a="#737C81", b="#525B61", under="#BFC6C8", rough=0.44, metal=0.42),
    "wood": dict(kind="wood", a="#D9A35B", b="#AE783A", under="#EFCF97", rough=0.60, metal=0.0),
    "brass": dict(kind="metal", a="#D3A24A", b="#A67831", under="#F6DD9C", rough=0.34, metal=0.50),
    "steel": dict(kind="metal", a="#A2A8A9", b="#7F8688", under="#E6E9E8", rough=0.40, metal=0.45),
    "leather": dict(kind="leather", a="#86502B", b="#5C361D", under="#C08A56", rough=0.66, metal=0.0),
    "thread": dict(kind="leather", a="#DCC893", b="#B9A26C", under="#F0E4BC", rough=0.85, metal=0.0),
}


def shader(name):
    """The rich model's material, in cm. On the blade the attribute pc holds: cm along the blade, cm from the edge, blade 0 .. 1"""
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
    pos, nrm = geo.outputs["Position"], geo.outputs["Normal"]
    pc = n("ShaderNodeAttribute", attribute_name="pc", out=1)
    pr = n("ShaderNodeAttribute", attribute_name="pr", out=2)
    off = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeCombineXYZ", {0: mul(pr, 31.0), 1: mul(pr, 17.0), 2: 0.0})}, operation="ADD")
    big, mid, fine, grain = nz(pos, 0.13, 3.0), nz(off, 0.55, 5.0), nz(off, 2.3, 8.0, 0.68), nz(off, 9.0, 5.0, 0.7)
    ao = n("ShaderNodeAmbientOcclusion", {"Distance": 1.8}, samples=16, out=1)
    near = n("ShaderNodeAmbientOcclusion", {"Distance": 0.5}, samples=8, out=1)
    cav = M("SUBTRACT", 1.0, ao)
    edge = M("SUBTRACT", 1.0, n("ShaderNodeVectorMath", {0: n("ShaderNodeBevel", {"Radius": 0.22}, samples=8), 1: nrm}, operation="DOT_PRODUCT", out=1))
    edge = mul(ramp(edge, 0.004, 0.075), ramp(near, 0.50, 0.80))                                             # only edges that stand out
    rough, mt = s["rough"], s["metal"]
    col = mix(ramp(mid, 0.36, 0.64), lin(s["a"]), lin(s["b"]))
    dirt = 0.75

    if kind == "blade":
        sep = n("ShaderNodeSeparateXYZ", {0: pc}, out=None)
        run, e, on = sep.outputs
        flat = n("ShaderNodeCombineXYZ", {0: run, 1: e, 2: mul(n("ShaderNodeSeparateXYZ", {0: nrm}, out=1), 0.4)})
        across = lambda a, b, sc, k=4.0: nz(vmul(flat, (a, b, 1.0)), sc, k, 0.62)                            # lines that run from the edge to the back
        # hammer marks: shallow bowls, dark in the middle, their rims rubbed bright
        cell = n("ShaderNodeTexVoronoi", {"Vector": n("ShaderNodeVectorMath", {0: flat, 1: vmul(n("ShaderNodeTexNoise", {"Vector": flat, "Scale": 0.6}, out=1), (0.9, 0.9, 0.0))}, operation="ADD"), "Scale": 0.80,
                                          "Smoothness": 0.35, "Randomness": 0.85}, feature="SMOOTH_F1")
        bowl = ramp(cell, 0.10, 0.62)
        col = mix(0.50, col, grey(ramp(bowl, 0.0, 1.0, 0.41, 0.58)), "OVERLAY")
        col = mix(mul(ramp(add(bowl, mul(M("SUBTRACT", fine, 0.5), 0.9)), 0.92, 1.12), 0.42), col, lin(s["under"]))
        back = n("ShaderNodeAttribute", attribute_name="pb", out=2)                                          # cm from the back
        col = mix(mul(ramp(M("ABSOLUTE", M("SUBTRACT", back, 1.16)), 0.30, 0.03), 0.62), col, lin("#22282C"))  # shade below the raised back ..
        col = mix(mul(ramp(M("ABSOLUTE", M("SUBTRACT", back, 0.70)), 0.20, 0.02), ramp(fine, 0.30, 0.60), 0.75), col, lin(s["under"]))        # .. and its rubbed shoulder
        col = mix(mul(ramp(grain, 0.50, 0.72), 0.25), col, lin("#3A4248"))                                   # forge scale
        rust = ramp(add(nz(off, 0.75, 9.0, 0.7), mul(cav, 0.34), mul(edge, -0.2), mul(on, -0.05)), 0.735, 0.80)
        col = mix(mul(rust, 0.80), col, mix(ramp(fine, 0.38, 0.62), lin("#5A2D14"), lin("#A9602C")))
        col = mix(mul(ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 0.8)), 0.12, 0.5), 0.85), col, lin(s["under"]))
        height = add(mul(bowl, 1.35, ramp(back, 0.85, 1.35, 0.35, 1.0)), mul(grain, 0.10), mul(rust, -0.25))
        r = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.45))
        # the ground edge: its line wavers, fine grinding lines, teeth, one bright rim
        lines = across(9.0, 0.30, 1.0)
        line = add(1.42, mul(M("SUBTRACT", nz(vmul(flat, (1.0, 0.0, 0.0)), 0.35, 3.0), 0.5), 0.75), mul(M("SUBTRACT", fine, 0.5), 0.10))
        blank = mul(ramp(M("SUBTRACT", line, e), 0.0, 0.07), ramp(on, 0.18, 0.22))
        shine = mix(ramp(lines, 0.32, 0.68), lin("#C0C7C9"), lin("#E4E8E8"))
        shine = mix(mul(ramp(M("ABSOLUTE", M("SUBTRACT", M("SUBTRACT", line, e), 0.05)), 0.09, 0.02), 0.7), shine, lin("#5A6266"))        # dark line where it begins
        slant = M("FRACT", M("DIVIDE", add(run, mul(e, 0.55)), 0.40))
        tooth = mul(ramp(e, 0.62, 0.46), ramp(on, 0.18, 0.22))
        shine = mix(mul(tooth, ramp(slant, 0.62, 0.95), 0.75), shine, lin("#5F676B"))
        shine = mix(mul(tooth, ramp(slant, 0.45, 0.10), 0.8), shine, lin("#F6F8F7"))
        shine = mix(mul(ramp(across(1.6, 0.25, 0.7), 0.60, 0.72), 0.35), shine, lin("#7F888B"))             # old scratches
        shine = mix(ramp(e, 0.11, 0.04), shine, lin("#FFFFFF"))
        col = mix(blank, col, shine)
        inv = M("SUBTRACT", 1.0, blank)
        height = add(mul(height, inv), mul(blank, add(mul(lines, 0.16), mul(tooth, M("ABSOLUTE", M("SUBTRACT", slant, 0.5)), 1.5))))
        r = add(mul(r, inv), mul(blank, add(0.27, mul(lines, 0.12))))
        mt = add(mul(M("SUBTRACT", 1.0, mul(rust, 0.9)), mt, inv), mul(blank, 0.50))
        # sap of the plants: green, wiped from the edge towards the back
        reach = add(across(0.75, 0.16, 0.9, 7.0), mul(M("SUBTRACT", nz(vmul(flat, (1.0, 0.0, 0.0)), 0.12, 2.0), 0.5), 0.55), mul(e, -0.060))
        sap = mul(ramp(reach, 0.40, 0.60), ramp(on, 0.24, 0.34), ramp(e, 0.0, 0.25, 0.25, 1.0), ramp(e, 4.2, 2.6))
        col = mix(mul(sap, ramp(fine, 0.30, 0.62, 0.30, 0.80)), col, mix(ramp(grain, 0.36, 0.64), lin("#55692B"), lin("#8C9E4A")))
        r, mt = M("MAXIMUM", r, mul(sap, 0.55)), mul(mt, M("SUBTRACT", 1.0, mul(sap, 0.7)))
        bump, dirt = 0.075, 0.60
    elif kind == "wood":
        z = n("ShaderNodeSeparateXYZ", {0: pos}, out=2)
        bent = n("ShaderNodeVectorMath", {0: pos, 1: vmul(n("ShaderNodeTexNoise", {"Vector": vmul(pos, (0.5, 0.5, 0.12)), "Scale": 1.0}, out=1), (1.4, 1.4, 0.0))}, operation="ADD")
        ring = nz(vmul(bent, (1.0, 1.0, 0.045)), 1.5, 3.0, 0.5, 0.6)                                          # broad bands of the grain
        ring = M("FRACT", mul(ring, 5.0))
        fibre = nz(vmul(pos, (1.0, 1.0, 0.05)), 7.0, 6.0, 0.7)
        col = mix(ramp(ring, 0.15, 0.95), lin(s["a"]), lin(s["b"]))
        col = mix(0.65, col, grey(ramp(fibre, 0.28, 0.72, 0.30, 0.70)), "OVERLAY")
        pores = ramp(nz(vmul(pos, (1.0, 1.0, 0.035)), 13.0, 2.0), 0.63, 0.70)
        col = mix(mul(pores, 0.55), col, lin("#5B3515"))
        held = mul(ramp(z, -6.2, -4.2), ramp(z, 5.0, 3.2), ramp(add(big, mul(M("SUBTRACT", mid, 0.5), 0.9)), 0.30, 0.55, 0.55, 1.0))
        col = mix(mul(held, 0.50), col, lin("#7A4821"))                                                      # dark and smooth from the hand
        col = mix(mul(ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 1.0)), 0.15, 0.6), 0.65), col, lin(s["under"]))
        burnt = 0.0
        for at in (-5.55, -5.95, 4.35):                                                                     # lines burnt in on the lathe
            burnt = M("MAXIMUM", burnt, ramp(M("ABSOLUTE", M("SUBTRACT", z, at)), 0.12, 0.05))
        col = mix(mul(burnt, 0.85), col, lin("#2E190B"))
        split = mul(ramp(nz(vmul(pos, (1.3, 1.3, 0.09)), 1.0, 3.0, 0.5, 0.3), 0.655, 0.672), ramp(z, -4.0, -6.5))
        col = mix(mul(split, 0.9), col, lin("#2A170A"))
        height = add(mul(fibre, 0.45), mul(ring, 0.15), mul(pores, -0.4), mul(split, -2.2), mul(held, -0.05))
        r = add(rough, mul(M("SUBTRACT", fibre, 0.5), 0.35), mul(held, -0.18))
        bump = 0.035
    elif kind == "metal":
        turned = nz(vmul(pc, (5.5, 0.10, 1.0)), 1.6, 4.0, 0.6)
        col = mix(0.55, col, grey(ramp(turned, 0.25, 0.75, 0.30, 0.70)), "OVERLAY")
        col = mix(mul(ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 0.9)), 0.12, 0.55), 0.85), col, lin(s["under"]))
        r = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.45), mul(M("SUBTRACT", turned, 0.5), 0.25))
        height, bump = add(mul(grain, 0.25), mul(turned, 0.25)), 0.016
        if name == "brass":
            gm = ramp(add(mul(cav, 0.55), mid), 0.84, 1.02)
            col = mix(mul(gm, 0.35), col, lin("#5C9A84"))
            r, mt = M("MAXIMUM", r, mul(gm, 0.8)), mul(mt, M("SUBTRACT", 1.0, mul(gm, 0.8)))
    else:
        col = mix(mul(ramp(add(edge, mul(M("SUBTRACT", fine, 0.5), 1.2)), 0.15, 0.7), 0.7), col, lin(s["under"]))
        r = add(rough, mul(M("SUBTRACT", fine, 0.5), 0.35))
        height, bump = add(mul(grain, 0.6), mul(fine, 0.6)), 0.03

    col = mix(0.30, col, grey(ramp(pr, -0.35, 1.35)), "OVERLAY")
    grime = ramp(add(mul(cav, 1.25), mul(M("SUBTRACT", mid, 0.5), 0.9)), 0.40, 0.95)
    col = mix(mul(grime, dirt), col, lin("#241A12"))
    r, mt = M("MAXIMUM", r, mul(grime, 0.85)), mul(mt, M("SUBTRACT", 1.0, mul(grime, 0.8)))
    col = mix(0.42, col, grey(ramp(ao, 0.15, 1.0, 0.10, 1.0)), "MULTIPLY")                                   # a head lamp throws no shadows
    bs = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": M("MINIMUM", M("MAXIMUM", r, 0.2), 0.98), "Metallic": mt}, out=None)
    soft = n("ShaderNodeBevel", {"Radius": 0.03 if kind == "blade" else 0.07}, samples=8)
    nt.links.new(n("ShaderNodeBump", {"Strength": 1.0, "Distance": bump, "Height": height, "Normal": soft}), bs.inputs["Normal"])
    nt.links.new(bs.outputs[0], n("ShaderNodeOutputMaterial", out=None).inputs[0])
    return m


# the tools of the chainsaw, with the looks and names of this one
_save = g.save_png
g.STY, g.PIECES, g.shader, g.PREVIEW = STY, ("Body",), shader, PREVIEW
g.save_png = lambda name, folder, arr, data=False: _save(name.replace("ChainSaw", "Tool_Sickle"), folder, arr, data)

# -- the blade ---------------------------------------------------------------------------------------------------------------------------
BACK = [(-0.65, 7.4), (-0.70, 10.4), (-2.0, 13.4), (-4.4, 17.2), (-6.5, 22.4), (-6.6, 28.4), (-4.0, 34.4), (1.1, 39.1), (8.0, 41.8), (15.4, 41.7), (22.4, 38.9), (27.4, 34.7), (30.0, 30.0)]      # its back, x and z
# cm along the back: width, half thickness of the raised back, of the body, of the line where the ground edge begins; how wide the ground edge is
ROWS = [(0.0, 1.30, 0.48, 0.48, 0.48, 0.10), (3.2, 1.30, 0.48, 0.48, 0.48, 0.10), (5.2, 1.55, 0.55, 0.53, 0.50, 0.12), (6.6, 2.50, 0.57, 0.46, 0.40, 0.30), (7.6, 3.95, 0.57, 0.36, 0.30, 0.95), (9.2, 4.55, 0.56, 0.31, 0.26, 1.35),
        (18, 5.05, 0.55, 0.29, 0.24, 1.45), (30, 5.40, 0.53, 0.28, 0.23, 1.50), (42, 5.00, 0.48, 0.26, 0.21, 1.45), (50, 4.00, 0.43, 0.23, 0.18, 1.25), (56, 2.70, 0.36, 0.20, 0.15, 0.95), (60, 1.45, 0.27, 0.15, 0.11, 0.60), (64, 0.16, 0.10, 0.07, 0.05, 0.06)]
NICKS = [(13.6, 0.24, 0.34), (22.3, 0.42, 0.55), (30.0, 0.22, 0.30), (37.6, 0.32, 0.42), (47.4, 0.20, 0.28), (56.0, 0.28, 0.36)]                    # cm along, how deep, half as long


class Blade:
    def __init__(self):
        P = g.smooth([(x, 0, z) for x, z in BACK], 60)
        run = [0.0]
        for a, b in zip(P, P[1:]):
            run.append(run[-1] + (b - a).length)
        self.P, self.run, self.long = P, run, run[-1]
        f = self.long / ROWS[-1][0]
        self.rows = [(r[0] * f if r[0] > 10 else r[0],) + r[1:] for r in ROWS]

    def at(self, s):
        """Place on the back and the way to the edge"""
        import bisect
        i = min(max(bisect.bisect_right(self.run, s) - 1, 0), len(self.P) - 2)
        t = (s - self.run[i]) / (self.run[i + 1] - self.run[i])
        a, b = max(i - 6, 0), min(i + 7, len(self.P) - 1)
        d = (self.P[b] - self.P[a]).normalized()
        return self.P[i].lerp(self.P[i + 1], t), V((d.z, 0, -d.x))

    def row(self, s, whole=False):
        R = self.rows
        i = next((i for i in range(len(R) - 1) if s <= R[i + 1][0]), len(R) - 2)
        a, b = R[i], R[i + 1]
        t = min(max((s - a[0]) / (b[0] - a[0]), 0), 1)
        t = t * t * (3 - 2 * t) if s < 10 else t
        w = [(p + (q - p) * t) * FAT for p, q in zip(a[1:], b[1:])]
        for c, deep, half in () if whole else NICKS:
            w[0] -= deep * max(0.0, 1 - abs(s - c) / half)
        return w

    def section(self, s, fine=False):
        """Outline from the edge over the right side (+y), the back and the left side; with each point its distance from the edge (as if there were no nicks) and from the back"""
        p, d = self.at(s)
        W, back, body, line, ground = self.row(s)
        rise, foot = min(0.80, W * 0.30), min(1.20, W * 0.45)                                                  # the raised back and where it ends
        side = [(W, 0.0), (W - ground, line), (foot, body), (rise, back), (min(0.10, W * 0.1), back * 0.92)]
        if fine:
            q = [(W, 0.004)] + [(W - ground * t, 0.004 + (line - 0.004) * t) for t in (0.04, 0.10, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)]
            q += [(W - ground + (foot - W + ground) * t, line + (body - line) * t - 0.02 * math.sin(PI * t) * min(1, W / 4)) for t in [i / 14 for i in range(1, 14)]]
            q += [(foot + (rise - foot) * t, body + (back - body) * (t * t * (3 - 2 * t))) for t in [i / 8 for i in range(9)]]
            q += [(rise * (1 - t) + 0.10 * t, back * (1 - 0.03 * t * t)) for t in (0.25, 0.5, 0.75)] + [(0.10 * (1 - t) ** 1.3 * min(1, W), back * (0.97 - 0.12 * t * t)) for t in (0.0, 0.5, 1.0)]
            side = q
        side = [(min(x, W), y) for x, y in side]
        both = [(x, y) for x, y in side] + [(x, -y) for x, y in (side[::-1] if fine else side[:0:-1])]
        return [p + d * x + V((0, y, 0)) for x, y in both], [(self.row(s, True)[0] - x, x) for x, _ in both]


def blade(a):
    b = Blade()
    L = b.long
    at = [0.0, 3.2, 4.6, 5.6, 6.4, 7.0, 7.6, 8.4]
    n = 38
    at += [9.8 + (L - 2.6 - 9.8) * i / n for i in range(n + 1)] + [L - 1.5, L - 0.6, L]
    for c, _, h in NICKS:
        at = [s for s in at if s < 9.5 or abs(s - c) > h + 0.45] + [c - h, c, c + h]
    at.sort()
    cuts = [min(range(len(at)), key=lambda i: abs(at[i] - q)) for q in (L * 0.36, L * 0.68)]
    a.grid([b.section(s)[0] for s in at], "blade", caps=(False, True), cuts=(), rcuts=cuts, high=False, ang=40, d=1.12)
    N = 620
    fine = sorted([L * i / N for i in range(N)] + [c + h * k for c, _, h in NICKS for k in (-1, -0.5, 0, 0.5, 1)] + [L - 0.01])
    H = [b.section(s, True) for s in fine]
    bm, (lpc, _, _), lpb = a.high["Body"], a.lay["Body"], a.lpb
    bm.verts.ensure_lookup_table()
    n0, K = len(bm.verts), len(H[0][0])
    a._rich([q for q, _ in H], "blade", True, (False, True), False, None, 0.5)
    bm.verts.ensure_lookup_table()
    assert len(bm.verts) - n0 == K * len(H)
    for i, (s, (_, e)) in enumerate(zip(fine, H)):
        for k in range(K):
            v = bm.verts[n0 + i * K + k]
            v[lpc], v[lpb] = (s, e[k][0], min(1.0, max(0.0, (s - 5.0) / 10.0))), e[k][1]
    print("[G85] blade: %.1f cm along its back, %.1f cm along its edge, highest z %.2f, tip x %.2f z %.2f, farthest back x %.2f" % (
        L, sum((H[i][0][0] - H[i - 1][0][0]).length for i in range(1, len(H)) if fine[i] > 7.6), max(p.z for q, _ in H for p in q), H[-1][0][0].x, H[-1][0][0].z, min(p.x for q, _ in H for p in q)))


def handle(a):
    prof = [(0.0, -9.0), (1.10, -9.0), (1.72, -8.72), (2.06, -8.1), (2.14, -7.35), (2.00, -6.5), (1.78, -5.6), (1.66, -4.3), (1.62, -2.0), (1.70, 0.6), (1.73, 2.6), (1.64, 4.2), (1.48, 5.3)]
    fine = [(q.x, q.z) for q in g.smooth([(r, 0, z) for r, z in prof[1:]], 6)]
    groove = lambda z: sum(0.055 * max(0.0, 1 - abs(z - c) / 0.13) for c in (-5.55, -5.95, 4.35))
    dense = []
    for (r, z), (r2, z2) in zip(fine, fine[1:]):
        k = max(1, math.ceil((z2 - z) / 0.045))
        dense += [(r + (r2 - r) * i / k, z + (z2 - z) * i / k) for i in range(k)]
    high = [(0.0, -9.0), (0.6, -9.0)] + [(r - groove(z), z) for r, z in dense] + [prof[-1]]
    a.lathe(prof, "wood", K=20, high=high, rcuts=(2,), d=1.1)
    # ferrule: a brass cone with a rolled lip at both ends, closed on top round the tang
    low = [(1.50, 4.85), (1.80, 4.92), (1.80, 5.30), (1.68, 5.45), (1.46, 8.05), (1.50, 8.35), (1.20, 8.52), (0.0, 8.52)]
    rich = [(1.50, 4.80), (1.70, 4.80), (1.79, 4.88), (1.82, 5.02), (1.80, 5.18), (1.72, 5.30), (1.665, 5.36), (1.68, 5.44)] + [(1.68 - 0.21 * t, 5.44 + 2.42 * t) for t in [i / 12 for i in range(1, 13)]] + \
        [(1.455, 7.92), (1.50, 7.98), (1.55, 8.10), (1.56, 8.24), (1.50, 8.38), (1.36, 8.48), (1.18, 8.52), (0.98, 8.50), (0.90, 8.42), (0.0, 8.40)]
    a.lathe(low, "brass", K=20, high=rich, d=1.05)
    for z in (5.72, 7.55):                                                                                    # two turned lines
        with a.at(Matrix.Translation((0, 0, z))):
            r = 1.68 - 0.21 * (z - 5.44) / 2.42
            a.lathe([(r - 0.02, -0.09), (r + 0.045, -0.04), (r + 0.045, 0.04), (r - 0.02, 0.09)], "brass", K=48, only_high=True)
    # the pin through ferrule, tang and wood: hammered flat on both sides
    for s in (-1, 1):
        with a.at(g.along((0, s, 0), (0, s * 1.50, 6.62)), d=1.2):
            a.lathe([(0.50, 0.0), (0.46, 0.22), (0.24, 0.33), (0.0, 0.34)], "steel", K=8, lod=0, high=[(0.52, -0.06), (0.52, 0.12), (0.47, 0.21), (0.36, 0.28), (0.2, 0.31), (0.0, 0.32)])


def loop(a):
    """Leather lace through the end of the handle, tied below it, with a loop to hang it up"""
    mirror = lambda q: [(x, -y, z) for x, y, z in q[::-1]]
    half = [(0.0, 1.7, -7.45), (0.0, 2.28, -7.55), (0.05, 2.42, -8.2), (0.12, 1.75, -9.35), (0.22, 0.62, -10.35), (0.30, 0.20, -10.95)]
    drop = [(0.34, 0.20, -11.3), (0.46, 1.05, -12.6), (0.66, 1.60, -14.3), (0.86, 1.25, -16.0), (0.96, 0.0, -16.75)]
    with a.at(d=0.85, spread=(0, 0, -6)):
        for q in (half, mirror(half)):
            a.tube(q, 0.23, "leather", K=5, k=2, caps=(False, False), lod=1, flat=0.72, side=(1, 0, 0), slack=0.7)
        a.tube(drop + mirror(drop)[1:], 0.23, "leather", K=5, k=2, caps=(False, False), lod=1, flat=0.72, side=(1, 0, 0), slack=0.7)
        with a.at(g.along((0.10, 0, -1), (0.30, 0, -10.62)) @ Matrix.Diagonal((0.72, 1.0, 1.0, 1.0))):         # the winding that ties it
            wind = [(0.40 + 0.11 * abs(math.sin(PI * i / 6)), 0.95 * i / 24) for i in range(25)]
            a.lathe([(0.12, -0.02), (0.47, 0.05), (0.50, 0.48), (0.47, 0.90), (0.12, 0.97)], "thread", K=8, lod=1, high=[(0.1, 0.0)] + wind + [(0.1, 0.95)])
        for y, x in ((0.55, -0.12), (-0.35, 0.75)):                                                           # its two ends
            a.tube([(0.36, y * 0.5, -11.3), (x + 0.1, y * 1.3, -12.2), (x, y * 1.6, -13.2)], [0.17, 0.19, 0.13], "leather", K=4, k=1, caps=(False, True), lod=0, flat=0.6, side=(1, 0, 0))


def build(fat=1.0):
    global FAT
    FAT = fat
    a = g.Machine(85)
    at = a.high["Body"].verts.layers
    at.float.new("pb")
    a.lay["Body"], a.lpb = (at.float_vector["pc"], at.float["pr"], at.float_vector["sp"]), at.float["pb"]
    with a.at(Matrix.Diagonal((fat, fat, 1.0, 1.0))):
        handle(a)
    blade(a)
    loop(a)
    return a


# -- models and pictures -------------------------------------------------------------------------------------------------------------------


def export(a, uvs, nrm, folder):
    os.makedirs(folder, exist_ok=True)
    counts = []
    for lod in range(3):
        name = "SM_Tool_Sickle" + ("_LOD%d" % lod if lod else "")
        ob = g.model(a, name, ("Body",), lod, uvs, nrm if lod else None, unit=0.01)[0]
        ob.data.attributes.remove(ob.data.attributes["key"])
        ob.name = ob.data.name = name
        ob.data.materials.append(bpy.data.materials.get("M_Tool_Sickle") or bpy.data.materials.new("M_Tool_Sickle"))
        g.pick(ob)
        bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        counts.append(g.tris(ob))
        if not lod:
            q = [v.co * 100 for v in ob.data.vertices]
            print("[G85] in Unreal: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q)))
        bpy.data.objects.remove(ob)
    print("[G85] triangles", counts)


def baked_look(folder, short="T_Tool_Sickle"):
    m = bpy.data.materials.new("Baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = {}
    for k in ("BC", "N", "ORM"):
        tx[k] = nt.nodes.new("ShaderNodeTexImage")
        tx[k].image = bpy.data.images.load(os.path.join(folder, "%s_%s.png" % (short, k)), check_existing=False)
        tx[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, q, c, i, nm = (nt.nodes.new("ShaderNode" + x) for x in ("SeparateColor", "SeparateColor", "CombineColor", "Math", "NormalMap"))
    i.operation = "SUBTRACT"
    i.inputs[0].default_value = 1.0
    for p, r in ((tx["BC"].outputs[0], bs.inputs["Base Color"]), (tx["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"]), (tx["N"].outputs[0], q.inputs[0]),
                 (q.outputs[0], c.inputs[0]), (q.outputs[1], i.inputs[1]), (i.outputs[0], c.inputs[1]), (q.outputs[2], c.inputs[2]), (c.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
        nt.links.new(p, r)
    return m


g.VIEWS = {"left": ((11, -118, 14), (11, 0, 14), 60), "right": ((11, 118, 14), (11, 0, 14), 60), "front": ((112, -46, 22), (8, 0, 14), 60), "back": ((-104, 52, 40), (8, 0, 14), 60),
           "root": ((22, -34, 22), (-0.5, 0, 12), 60), "edge": ((22, -36, 26), (8, 0, 36.5), 60), "grip": ((14, -34, -2), (0, 0, -5), 55), "tip": ((44, -26, 30), (24, 0, 35), 60),
           "eyes": ((-22, -30, 34), (6, 0, 14), 28)}


def stage(a, folder, show_rich, uvs=None, nrm=None, lod=0, beside=False):
    if show_rich:
        g.rich(a, "Body")
    else:
        g.model(a, "Show", ("Body",), lod, uvs, nrm if lod else None)[0].data.materials.append(baked_look(folder))
    if beside:
        src = os.path.join(ROOT, "SourceArt", "Art", "Tools", "G91")
        was = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(src, "SM_Tool_Axe_L3.fbx"))
        for o in [o for o in bpy.data.objects if o not in was]:
            o.data.materials.clear()
            o.data.materials.append(baked_look(os.path.join(src, "Textures"), "T_Tool_Axe_L3"))
            o.matrix_world = Matrix.Translation((-22, 0, -14)) @ Matrix.Scale(62, 4) @ o.matrix_world                   # it is hung up at 0.6 in the game


def icon(path):
    """In the manner of the chainsaw's picture: that function, looking at the sickle; handle below on the left, the blade over to the right"""
    look, was = g.camera, g.stage

    def camera(sc, eye, aim, lens):
        c = look(sc, (26, -150, 46), (11, 0, 14), 70)
        c.rotation_euler.rotate_axis("Z", math.radians(28 - 40))                                             # takes back the turn that g.icon adds, then its own
        return c
    g.camera, g.stage = camera, lambda b, *_: g.rich(b, "Body")
    try:
        g.icon(build(1.42), path)
    finally:
        g.camera, g.stage = look, was


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    draft = "draft" in args
    folder = os.path.join(PREVIEW, "Draft") if draft else os.path.join(OUT, "Textures")
    a = build()
    views = next((x[5:].split(",") for x in args if x.startswith("look=")), [])
    uvs = nrm = None
    if "bake" in args:
        uvs, nrm = g.bake(a, 1024, 5 if draft else 14, folder, 1 if draft else 2)
    elif "icon" not in args and "rich" not in args:
        uvs, nrm = g.bake(a, 1024, 0, None)
    if "bake" in args or "export" in args:
        export(a, uvs, nrm, folder if draft else OUT)
    if "icon" in args:
        icon(os.path.join(PREVIEW, "icon.png") if draft else ICON)
    elif views:
        lod = next((int(x[4:]) for x in args if x.startswith("lod=")), 0)
        stage(a, folder, "rich" in args, uvs, nrm, lod, "beside" in args)
        g.shoot(views, "rich" if "rich" in args else "baked%s" % (lod or ""), (900, 900))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
