"""
G-84: the electric chainsaw, sibling of the soil vacuum of G-83: same maker, same hands, orange-red paint instead of yellow.

  SourceArt/Art/Tools/ChainSaw/  SM_ChainSaw (all but bar and chain), _Bar, _Link (one piece of chain, 4.678 cm), _Blur (band along the whole chain),
                                 each with _LOD1 and _LOD2; Textures/T_ChainSaw_BC/_N/_ORM (one set for the first three) and T_ChainSaw_Blur (streaks)
  SourceArt/UI/Theme/IronBrass/T_Icon_IB_ChainSaw.png        picture for the hot bar

Method and tools are those of build_soil_vacuum_g83.py: everything is written down in UNREAL's axes and centimetres (+X nose of the bar, +Y right, +Z up,
origin = middle of the right fist on the rear grip) and is mirrored on its way into Blender. Every part is a grid of rings that exists twice, a light one for
the game and a rich one that is baked onto it; the far models leave out rings, columns and small parts. New here: flat plates with holes (sheet), parts
that lie apart while baking because they are too close to each other (spread, bake_as), and parts only the far models have (lodmin, like).

  blender --background --factory-startup --python Tools/Blender/build_chain_saw_g84.py -- [draft] [bake] [export] [look=rear,left,front,right] [lod=1] [icon] [rich] [count]
     bake    pictures and models (draft: small and quick, into Saved/)     look   pictures of the finished model -> Saved/ChainSawPreview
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
from mathutils.geometry import tessellate_polygon
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dorm_detail_kit import ROOT, _gpu, lin  # noqa: E402

PI, V = math.pi, Vector
OUT = os.path.join(ROOT, "SourceArt", "Art", "Tools", "ChainSaw")
PREVIEW = os.environ.get("CHAINSAW_PREVIEW", os.path.join(ROOT, "Saved", "ChainSawPreview"))
ICON = os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_ChainSaw.png")
TOL = (0.0, 0.29, 0.50)                                  # how far a ring may lie beside the line of its neighbours to be left out
PIECES = ("Body", "Bar", "Link")
WHEEL, NOSE, PATH, LINKS = 24.0, 72.4, 3.95, 26          # chain: x of the drive wheel and of the nose, radius of its path, pieces in the loop
LOOP = 2 * (NOSE - WHEEL) + 2 * PI * PATH
PITCH = LOOP / LINKS                                     # 4.678

# -- looks -------------------------------------------------------------------------------------------------------------
# kind: paint (chips off at the edges, primer, then steel) | metal | plain. a, b two tones, under = where it is worn
STY = {
    "paint": dict(kind="paint", a="#D4512B", b="#B63C1E", fade="#EB9367", under="#A9ABA8", prime="#4C2A22", wear=0.55, rough=0.48),
    "paint_grey": dict(kind="paint", a="#74827D", b="#5A6863", fade="#AEB8AE", under="#B4B6B2", prime="#3D3B34", wear=0.62, rough=0.52),
    "paint_black": dict(kind="paint", a="#4D4F51", b="#3B3D3F", fade="#86888A", under="#C3C5C3", prime="#4A2D22", scratch="#9A9C9C", wear=0.62, rough=0.46),
    "paint_yellow": dict(kind="paint", a="#DFA544", b="#C98634", fade="#EBCB8E", under="#A3A5A2", wear=0.60, rough=0.48),
    "steel": dict(kind="metal", a="#A2A8A9", b="#838A8C", under="#E0E3E2", wear=0.7, rough=0.42, metal=0.42, rust=0.24),
    "dark": dict(kind="metal", a="#7B7F82", b="#5F6467", under="#C9CCCB", wear=0.80, rough=0.48, metal=0.28, rust=0.28),
    "tin": dict(kind="metal", a="#B4B9B8", b="#979E9E", under="#E6E8E6", wear=0.6, rough=0.44, metal=0.42, rust=0.30),
    "bar": dict(kind="metal", a="#AEB3B3", b="#8E9596", under="#E9ECEA", wear=0.75, rough=0.38, metal=0.48, rust=0.16, trace="#E8B352"),
    "rail": dict(kind="metal", a="#B9BDBC", b="#979D9D", under="#EDEFED", wear=0.8, rough=0.34, metal=0.5, rust=0.10),
    "chain": dict(kind="metal", a="#868C90", b="#686E72", under="#D8DBDA", wear=0.85, rough=0.40, metal=0.42, rust=0.12),
    "tooth": dict(kind="metal", a="#C6C9C6", b="#A5AAA9", under="#F4F5F2", wear=0.8, rough=0.32, metal=0.48, rust=0.05),
    "brass": dict(kind="metal", a="#D9AC55", b="#AE7E3A", under="#F6DD9C", wear=0.7, rough=0.34, metal=0.50, rust=0.0, green=0.35),
    "copper": dict(kind="metal", a="#EE9A5A", b="#C46A35", under="#FFD3AA", wear=0.6, rough=0.32, metal=0.48, rust=0.0, dirt=0.35),
    "weld": dict(kind="metal", a="#98948C", b="#77716A", under="#D2CFC8", wear=0.6, rough=0.46, metal=0.35, rust=0.40),
    "rubber": dict(kind="plain", a="#5D5B58", b="#474644", under="#8E8A83", wear=0.55, rough=0.78, bump=0.03),
    "tape": dict(kind="plain", a="#C3AE86", b="#9B845F", under="#7E6A4C", wear=0.35, rough=0.92, bump=0.02, weave=True),
    "cord": dict(kind="plain", a="#CDBB93", b="#A08B64", under="#DDD0B0", wear=0.3, rough=0.95, bump=0.03),
    "wire_red": dict(kind="plain", a="#B53325", b="#8F241A", under="#D9705F", wear=0.3, rough=0.45, bump=0.005),
    "wire_black": dict(kind="plain", a="#4F4E4D", b="#3E3D3D", under="#7D7A75", wear=0.3, rough=0.45, bump=0.005),
    "hole": dict(kind="plain", a="#17130F", b="#0F0C0A", under="#2B241D", wear=0.2, rough=0.9, bump=0.02),
    "inside": dict(kind="metal", a="#5E554D", b="#453D36", under="#93897D", wear=0.4, rough=0.7, metal=0.10, rust=0.35),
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
        col = mix(M("MULTIPLY", prime, 0.9), col, lin(s.get("prime", "#6E3020")))
        bare = mix(ramp(grain, 0.35, 0.65), lin("#74777A"), lin(s["under"]))
        rot = M("MULTIPLY", ramp(M("ADD", nz(off, 1.5, 7.0, 0.7), M("MULTIPLY", cav, 0.35)), 0.50, 0.60), 0.9)
        bare = mix(rot, bare, mix(ramp(grain, 0.4, 0.6), lin("#5A2C17"), lin("#A85A2A")))
        col = mix(chip, col, bare)
        thin = 0.0                                                                                       # scratches down to a lighter tone
        for k, (sc, lo) in enumerate((((0.16, 8.0, 2.6), 0.685), ((3.4, 0.22, 9.0), 0.70), ((9.0, 4.5, 0.20), 0.695))):
            line = M("MULTIPLY", ramp(nz(vmul(off, sc), 0.9, 2.0, 0.5, 0.4), lo, lo + 0.012), ramp(nz(pos, 0.31 + 0.07 * k, 2.0), 0.50, 0.56))
            thin = line if k == 0 else M("MAXIMUM", thin, line)
        col = mix(M("MULTIPLY", thin, 0.45), col, lin(s.get("scratch", "#E9CFA0")))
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
        if s.get("trace"):                                                                                   # bar: rails run bright, what is left of its paint in the middle
            z_ = n("ShaderNodeSeparateXYZ", {0: pos}, out=2)
            nose = M("MAXIMUM", M("SUBTRACT", x_, NOSE), 0.0)
            dist = M("SQRT", M("ADD", M("MULTIPLY", nose, nose), M("MULTIPLY", z_, z_)))
            lean = M("ADD", x_, M("MULTIPLY", z_, 0.45))                                                      # two slanted bands
            band = M("MAXIMUM", *[M("MULTIPLY", ramp(lean, p, p + 0.05), ramp(lean, q + 0.05, q)) for p, q in ((53.0, 58.0), (59.0, 60.6))])
            left_ = M("ADD", M("MULTIPLY", nz(vmul(off, (0.6, 1.0, 1.2)), 0.8, 9.0, 0.72), 0.75), M("MULTIPLY", big, 0.25))
            pm = M("MULTIPLY", M("MULTIPLY", band, ramp(dist, 2.70, 2.62)), ramp(left_, 0.455, 0.467))
            col = mix(M("MULTIPLY", pm, 0.93), col, mix(ramp(fine, 0.36, 0.64), lin("#CC9238"), lin(s["trace"])))
            r, mt = M("ADD", M("MULTIPLY", r, M("SUBTRACT", 1.0, pm)), M("MULTIPLY", pm, 0.5)), M("MULTIPLY", mt, M("SUBTRACT", 1.0, pm))
            height = M("ADD", height, M("MULTIPLY", pm, 0.9))
            col = mix(M("MULTIPLY", ramp(M("ABSOLUTE", M("SUBTRACT", dist, 2.92)), 0.16, 0.03), 0.55), col, lin("#33302D"))       # oily line below the rail
            col = mix(M("MULTIPLY", ramp(dist, 3.0, 3.2), 0.45), col, lin("#D5DAD9"))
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
        col = mix(M("MULTIPLY", grime, 0.82 * s.get("dirt", 1.0)), col, lin("#241A12"))
        # sawdust: some of it where the chain leaves the housing, a little in all corners
        much = M("MULTIPLY", ramp(x_, 20.0, 29.0, 0.0, 0.085), ramp(x_, 33.0, 38.0, 1.0, 0.0))
        soil = ramp(M("ADD", M("ADD", nz(pos, 0.95, 8.0, 0.68), much), M("ADD", M("MULTIPLY", cav, 0.20), M("MULTIPLY", up, 0.02))), 0.675, 0.80)
        col = mix(M("MULTIPLY", soil, 0.80), col, mix(ramp(grain, 0.38, 0.62), lin("#8A6238"), lin("#CDA56C")))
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


def fillet(pts, r, n):
    """Path with round corners: n steps on each; r: one radius or one for each inner corner"""
    P, out = [V(p) for p in pts], [V(pts[0])]
    for i in range(1, len(P) - 1):
        q = r[i - 1] if isinstance(r, (list, tuple)) else r
        a, b = (P[i - 1] - P[i]).normalized(), (P[i + 1] - P[i]).normalized()
        half = a.angle(b) / 2
        mid = P[i] + (a + b).normalized() * (q / math.sin(half))
        s, e = P[i] + a * (q / math.tan(half)) - mid, P[i] + b * (q / math.tan(half)) - mid
        w = s.angle(e)
        out += [mid + (s * math.sin(w * (1 - k / n)) + e * math.sin(w * k / n)) / math.sin(w) for k in range(n + 1)]
    return out + [P[-1]]


def rounded(corners, n):
    """Outline from corners (x, y, radius), n points on each"""
    out, c = [], len(corners)
    for i, (x, y, r) in enumerate(corners):
        p = V((x, y))
        a, b = (V(corners[i - 1][:2]) - p).normalized(), (V(corners[(i + 1) % c][:2]) - p).normalized()
        half = math.acos(max(-1, min(1, a.dot(b)))) / 2
        mid = p + (a + b).normalized() * (r / math.sin(half))
        s, e = p + a * (r / math.tan(half)) - mid, p + b * (r / math.tan(half)) - mid
        w = math.acos(max(-1, min(1, s.normalized().dot(e.normalized()))))
        out += [mid + (s * math.sin(w * (1 - k / (n - 1))) + e * math.sin(w * k / (n - 1))) / math.sin(w) for k in range(n)]
    return out


def dense(pts, step):
    """The same outline with points at least every `step`"""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        k = max(1, math.ceil((b - a).length / step))
        out += [a.lerp(b, i / k) for i in range(k)]
    return out


def inset(pts, e):
    """Outline moved inwards by e (one number, or one for each point)"""
    n = len(pts)
    s = 1 if sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(n)) > 0 else -1
    out = []
    for i, p in enumerate(pts):
        a, b = (p - pts[i - 1]).normalized(), (pts[(i + 1) % n] - p).normalized()
        na, nb = V((-a.y, a.x)) * s, V((-b.y, b.x)) * s
        m = (na + nb).normalized()
        out.append(p + m * ((e[i] if hasattr(e, "__len__") else e) / max(0.35, m.dot(na))))
    return out


def dent(p):
    """Small waves in pressed sheet"""
    return 0.05 * noise.noise(V((p[0] * 0.33, p[1] * 0.33, p[2] * 0.33 + 7)))


def chain_at(s):
    """The chain's path: place, direction of running and outwards, s cm from (24, 3.95); y is always 0"""
    s, L, A = s % LOOP, NOSE - WHEEL, PI * PATH
    if s < L:
        return V((WHEEL + s, 0, PATH)), V((1, 0, 0)), V((0, 0, 1))
    if s < L + A or s >= 2 * L + A:
        far = s < L + A
        a = (s - L) / PATH if far else PI + (s - 2 * L - A) / PATH
        o = V((math.sin(a), 0, math.cos(a)))
        return V((NOSE if far else WHEEL, 0, 0)) + o * PATH, V((o.z, 0, -o.x)), o
    return V((NOSE - (s - L - A), 0, -PATH)), V((-1, 0, 0)), V((0, 0, -1))


XY = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))                           # slabs: outline in x, y, stacked along z
YZ = Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))                           # outline in y, z, stacked along x


def left(x, z, y=-5.0):
    """Frame on the left cheek: Z out, X up, Y backwards"""
    return along((0, -1, 0), (x, y, z))


def right(x, z, y=4.6):
    """Frame on the right cheek: Z out, X up, Y forwards"""
    return along((0, 1, 0), (x, y, z))


class Machine:
    def __init__(self, seed=84):
        self.low, self.rng, self.M, self.piece = [], random.Random(seed), Matrix(), "Body"
        self.high = {p: bmesh.new() for p in PIECES}
        self.lay = {p: (b.verts.layers.float_vector.new("pc"), b.verts.layers.float.new("pr"), b.verts.layers.float_vector.new("sp")) for p, b in self.high.items()}
        self.mats, self.d, self.apart = list(STY), 1.0, V((0, 0, 0))

    @contextmanager
    def at(self, M=None, piece=None, d=None, spread=None):
        """spread: how far these parts are moved while baking, for parts that lie closer to each other than the bake's rays are long"""
        o = self.M, self.piece, self.d, self.apart
        self.M, self.piece, self.d, self.apart = self.M @ (M or Matrix()), piece or self.piece, self.d * (d or 1.0), self.apart + V(spread or (0, 0, 0))
        try:
            yield
        finally:
            self.M, self.piece, self.d, self.apart = o

    # one part: rings of points. lod = the farthest model that still has it, d = how fine its texture is, high = the rich twin (False: none)
    # cuts, rcuts: columns and rings where the picture is cut although the surface is smooth; bake_as: the same rings laid out for the bake (looks to `bface`)
    # lodmin: first model that has it (then it borrows the picture of the part with the tag `like`); glass: second material, no picture
    def grid(self, rings, mat, closed=True, caps=(True, True), lod=2, d=1.0, slack=1.0, inside=False, face=None, high=None, glass=False, only_high=False, ang=38, cuts=(), rcuts=(), bake_as=None, bface=None, lodmin=0, tag=None, like=None):
        turn = self.M.to_3x3()
        P = [[self.M @ V(p) for p in r] for r in rings]
        B = [[self.M @ V(p) + self.apart for p in r] for r in (bake_as or rings)]
        face, bface = face and turn @ V(face), bface and turn @ V(bface)
        tone = self.rng.random()
        if not only_high:
            self.low.append(dict(P=P, B=B, mat=mat, closed=closed, caps=caps, lod=lod, lodmin=lodmin, d=d * self.d, inside=inside, face=face, bface=bface or face, glass=glass, piece=self.piece, ang=ang, slack=slack,
                                 cuts=tuple(cuts), rcuts=tuple(rcuts), tag=tag, like=like))
        if high is not False and not glass and not lodmin:
            H = [[self.M @ V(p) + self.apart for p in r] for r in high] if high else B
            self._rich(H, mat, closed, caps, inside, bface or face, tone, [[b - p for p, b in zip(x, y)] for x, y in zip(P, B)] if not high else None)

    # a flat plate with holes: loops[lod] = [outline, hole, hole ..] in the frame's x and y, looks along the frame's +z
    def sheet(self, loops, mat, high=None, d=1.0):
        P = [[[self.M @ V((x, y, 0)) for x, y in q] for q in lp] for lp in loops]
        self.low.append(dict(kind="sheet", flat=loops, P=P, n=(self.M.to_3x3() @ V((0, 0, 1))).normalized(), apart=self.apart.copy(), mat=mat, lod=2, lodmin=0, d=d * self.d, glass=False, piece=self.piece, ang=38, tag=None, like=None))
        bm, (lpc, lpr, lsp) = self.high[self.piece], self.lay[self.piece]
        q = high or loops[0]
        tone, up = self.rng.random(), V((0, 0, 1))
        vs = []
        for x, y in [p for lp in q for p in lp]:
            p = self.M @ V((x, y, 0)) + self.apart
            v = bm.verts.new((p.x, -p.y, p.z))
            v[lpc], v[lpr], v[lsp] = (y, x, 0), tone, (self.apart.x, -self.apart.y, self.apart.z)
            vs.append(v)
        want = self.M.to_3x3() @ up
        for t in tessellate_polygon([[V((x, y, 0)) for x, y in lp] for lp in q]):
            f = [vs[i] for i in t]
            nrm = (f[1].co - f[0].co).cross(f[2].co - f[0].co)
            if nrm.length < 1e-9:
                continue
            g = bm.faces.new(f if nrm.dot(V((want.x, -want.y, want.z))) > 0 else f[::-1])
            g.smooth, g.material_index = True, self.mats.index(mat)

    def _rich(self, P, mat, closed, caps, inside, face, tone, moved=None):
        bm, (lpc, lpr, lsp) = self.high[self.piece], self.lay[self.piece]
        K, run, rows, faces = len(P[0]), 0.0, [], []
        for i, r in enumerate(P):
            run += (sum(((a - b).length for a, b in zip(r, P[i - 1])), 0.0) / K) if i else 0.0
            flat = all((p - r[0]).length < 1e-5 for p in r)
            row, t = [], 0.0
            for k, p in enumerate(r[:1] if flat else r):
                t += (p - r[k - 1]).length if k else 0.0
                v = bm.verts.new((p.x, -p.y, p.z))
                o = moved[i][k] if moved else self.apart
                v[lpc], v[lpr], v[lsp] = (run, t, 0), tone, (o.x, -o.y, o.z)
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
    def lathe(self, prof, mat, K=20, high=None, closed_prof=False, **kw):
        """Turned round the frame's Z: prof = [(radius, along)]; closed_prof: a ring with a cross-section"""
        def rings(pr, n):
            pr = list(pr) + ([pr[0]] if closed_prof else [])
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

    def slab(self, corners, rows, mat, n=4, hn=10, hrows=None, step=0.6, wave=0.0, **kw):
        """Outline in the frame's x and z from corners (x, z, radius), stacked along y: rows = [(y, how far in)]"""
        def rings(base, rr):
            out = []
            for y, e in rr:
                out.append([(p.x, y, p.y) for p in inset(base, e)])
            return out
        fine = dense(rounded(corners, hn), step)
        high = rings(fine, hrows or rows)
        if wave:
            high = [[V(p) + V((0, 0, wave * dent(p))) for p in r] for r in high]
        self.grid(rings(rounded(corners, n), rows), mat, high=high, **kw)

    def strap(self, pts, w, t, mat, r=0.8, n=3, side=(0, 1, 0), **kw):
        """Flat steel bent along a path"""
        def rings(P):
            out, s = [], V(side)
            for i, p in enumerate(P):
                q = s.cross((P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized())
                out.append([p + s * (a * w / 2) + q * (b * t / 2) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
            return out
        self.grid(rings(fillet(pts, r, n)), mat, high=rings(fillet(pts, r, n * 4)), **kw)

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
HOUSE = [(7.6, -6.6, 1.6), (7.6, 7.4, 2.2), (13.5, 9.0, 5.0), (22.5, 8.8, 5.0), (29.6, 4.9, 2.2), (29.6, -6.2, 1.8)]
MOTOR = (14.2, 1.2)                                      # x, z of the motor's axis, it looks out on the left


def curve(y0, y1, r, n):
    """Rows of a slab with round rims: [(y, how far in)]"""
    q = [PI / 2 * i / n for i in range(n + 1)]
    return [(y0 + r - r * math.cos(t), r - r * math.sin(t)) for t in q], [(y1 - r + r * math.sin(t), r - r * math.cos(t)) for t in q]


def housing(a):
    """Two pressed half shells: a hole for the motor in the left one, a seam all round"""
    def shell(n, low):
        base = rounded(HOUSE, n)
        base = base if low else dense(base, 0.5)
        l, r = curve(-5.0, 4.6, 1.1, 2 if low else 9)
        mid = [] if low else sorted([-3.7 + 0.36 * i for i in range(20)] + [-0.2 + 0.035 * i for i in range(-9, 10)])
        rows = []
        for y, e in l + [(y, 0.16 * math.exp(-((y + 0.2) / 0.13) ** 4) - 0.07 * math.exp(-((abs(y + 0.2) - 0.42) / 0.16) ** 2)) for y in mid] + r:
            q = [V((p.x, y, p.y)) for p in inset(base, e)]
            if not low:
                q = [p + (V((p.x, 0, p.z)) - V((17, 0, 1))).normalized() * dent(p) for p in q]
            rows.append(q)
        hole = []
        for p in base:
            d = (V((p.x, p.y)) - V(MOTOR)).normalized() * 4.9
            hole.append(V((MOTOR[0] + d.x, -5.0, MOTOR[1] + d.y)))
        return [hole] + rows
    a.grid(shell(6, True), "paint", caps=(False, True), high=shell(14, False), ang=50, rcuts=(1,), cuts=(2, 9, 26, 33), d=1.05)
    # small clamps over the seam, a screw on either side
    for x, z, t in ((20.2, 8.86, 0.03), (25.9, 6.95, 0.50)):
        M = Matrix.Translation((x, -0.2, z)) @ Matrix.Rotation(t, 4, "Y")
        with a.at(M):
            a.box((1.5, 2.5, 0.62), "dark", c=0.16, lod=1, d=1.2)
            for s in (-1, 1):
                a.screw((0, s * 0.78, 0.31), (0, 0, 1), 0.33, "brass")
    # air slots with a pressed lip on the back
    for i in range(4):
        x = 12.6 + 1.75 * i
        z = 8.92 - max(0.0, 13.2 - x) * 0.27
        a.tube([(x, -3.1, z - 0.18), (x, -2.7, z + 0.06), (x, 2.3, z + 0.06), (x, 2.7, z - 0.18)], 0.46, "paint", K=6, flat=0.72, side=(0, 0, 1), lod=0, d=1.0)
        a.box((0.34, 4.8, 0.10), "hole", Matrix.Translation((x - 0.58, -0.2, z + 0.03)) @ Matrix.Rotation(-0.35, 4, "Y"), only_high=True)
    # the same, along the right cheek
    for i in range(4):
        z = 6.3 - 1.55 * i
        w = (9.7, 14.9) if i else (10.6, 14.9)
        a.tube([(w[0] - 0.4, 4.45, z), (w[0], 4.68, z), (w[1], 4.68, z), (w[1] + 0.4, 4.45, z)], 0.44, "paint", K=6, flat=0.72, side=(0, 1, 0), lod=0, d=1.0)
        a.box((w[1] - w[0] - 0.1, 0.10, 0.34), "hole", Matrix.Translation(((w[0] + w[1]) / 2, 4.63, z - 0.56)), only_high=True)
    # rivets along both cheeks where nothing else sits
    rim = dense(inset(rounded(HOUSE, 14), 1.75), 0.2)
    run = 0.0
    for p, q in zip(rim, rim[1:] + rim[:1]):
        run += (q - p).length
        if run > 1.9:
            run = 0.0
            if (p - V(MOTOR)).length > 6.6 and not 20.0 < p.x < 24.0:
                a.rivet((p.x, -5.0, p.y), (0, -1, 0), 0.20, "steel")
            if p.x < 15.0:
                a.rivet((p.x, 4.6, p.y), (0, 1, 0), 0.20, "steel")
    # a patch of tin over a hole in the left cheek, welded on
    with a.at(left(26.25, -3.25)):
        out = [(-1.55, -1.95, 0.25), (1.45, -2.05, 0.3), (1.6, 1.9, 0.25), (-1.45, 2.0, 0.3)]
        with a.at(XY):
            a.slab(out, [(-0.05, 0.0), (0.16, 0.0)], "tin", n=2, hn=5, caps=(False, True), lod=1, d=1.2)
        rim = [V((p.x, p.y, 0.05)) for p in inset(dense(rounded(out, 5), 0.4), -0.05)]
        a.weld(rim + rim[:1], 0.15, 0.20)
        for x, y in ((-1.1, -1.5), (1.05, -1.55), (1.15, 1.45), (-1.05, 1.5), (0.0, -1.6), (0.0, 1.55)):
            a.rivet((x, y, 0.16), (0, 0, 1), 0.24)
    # oil cap: ribbed rim, a bar to turn it
    with a.at(left(26.3, 1.55), d=1.2):
        a.lathe([(2.2, -0.05), (2.2, 0.22), (1.75, 0.34)], "dark", K=16, lod=1)

        def knurl(n, m, rows):
            return [[((r - (0.09 if m and 0.35 < z < 0.95 and k % 6 > 2 else 0)) * math.cos(2 * PI * k / n), (r - (0.09 if m and 0.35 < z < 0.95 and k % 6 > 2 else 0)) * math.sin(2 * PI * k / n), z) for k in range(n)] for r, z in rows]
        a.grid(knurl(16, 0, [(1.66, 0.25), (1.66, 0.88), (1.40, 1.10), (0.0, 1.12)]), "brass", caps=(False, False),
               high=knurl(192, 1, [(1.66, 0.25), (1.66, 0.34), (1.66, 0.36), (1.66, 0.88), (1.66, 0.96), (1.58, 1.06), (1.42, 1.10), (1.30, 1.06), (0.0, 1.06)]))
        a.box((2.35, 0.55, 0.62), "brass", Matrix.Rotation(0.6, 4, "Z") @ Matrix.Translation((0, 0, 1.2)), c=0.14, lod=0)


def motor(a):
    """Round opening on the left: nine copper coils round the rotor behind a grille of bent wire"""
    with a.at(left(*MOTOR), d=1.25):
        a.lathe([(5.95, -1.2), (5.95, 0.52), (5.68, 0.84), (4.98, 0.92), (4.72, 0.70), (4.72, 0.0)], "dark", K=32,
                high=[(5.95, -1.2), (5.95, 0.40), (5.86, 0.46), (5.86, 0.56), (5.95, 0.60), (5.72, 0.84), (5.02, 0.92), (4.82, 0.86), (4.72, 0.70), (4.72, 0.0)])
        for i in range(6):
            q = PI / 3 * i + PI / 6
            a.bolt((5.36 * math.cos(q), 5.36 * math.sin(q), 0.86), (0, 0, 1), 0.40, 0.30, "brass", lod=0)
        for i in range(24):
            if i % 4 != 2:
                q = 2 * PI * i / 24
                a.rivet((5.36 * math.cos(q), 5.36 * math.sin(q), 0.86), (0, 0, 1), 0.15, "steel")
        a.lathe([(4.76, 0.3), (4.76, -3.6)], "inside", K=16, inside=True, d=0.55)
        a.lathe([(4.8, -3.4), (0.0, -3.4)], "inside", K=16, face=(0, 0, 1), d=0.55)                       # stays in the far models: the housing has a real hole here
        a.lathe([(4.76, -2.2), (4.2, -2.2), (4.2, -3.5)], "steel", K=18, face=(0, 0, 1), d=0.8, lod=1,
                high=[(4.76, -2.2), (4.2, -2.2)] + [(4.2 - 0.05 * (i % 2), -2.25 - 0.06 * i) for i in range(20)])

        def coil(rich):
            """Wire wound round one tooth of the stator: every turn is a ridge across it"""
            rows, m = [], 96 if rich else 3
            for j in range(m + 1):
                u = j / m
                r = 1.75 + 2.45 * u
                end = min(1.0, min(u, 1 - u) / 0.12) if rich else (0.0 if j in (0, m) else 1.0)
                end = 0.62 + 0.38 * math.sqrt(end)
                w, h = 0.262 * r * end * (1 + 0.10 * (1 - u)), 2.60 * end
                q = 0.075 * abs(math.sin(PI * (r - 1.75) / 0.205)) - 0.03 if rich else 0.0
                arch = [(-1, 0.0), (-1.0, 0.62), (-0.86, 0.86), (-0.5, 1.0), (0.5, 1.0), (0.86, 0.86), (1.0, 0.62), (1, 0.0)]
                if rich:
                    arch = [(math.copysign(abs(math.cos(t)) ** 0.55, -math.cos(t)), math.sin(t) ** 0.6 if 0 < t < PI else 0.0) for t in [PI * k / 28 for k in range(29)]]
                rows.append([(r, x * (w + q), -3.3 + z * (h + q)) for x, z in arch])
            return rows
        for i in range(9):
            with a.at(Matrix.Rotation(2 * PI * i / 9 + 0.17, 4, "Z"), d=0.85):
                low = coil(False)
                a.grid(low, "copper", closed=False, face=(0, 0, 1), high=coil(True), lod=1, ang=75)
                a.tube([(4.28, -0.75, -1.75), (4.42, 0.0, -1.55), (4.28, 0.75, -1.75)], 0.16, "cord", K=8, only_high=True)          # lacing
        a.lathe([(1.62, -3.4), (1.62, -1.35), (1.30, -0.95), (0.55, -0.80), (0.55, -0.2), (0.0, -0.15)], "steel", K=14, lod=1,
                high=[(1.62, -3.4), (1.62, -2.3), (1.55, -2.25), (1.55, -2.1), (1.62, -2.05), (1.62, -1.35), (1.50, -1.1), (1.30, -0.95), (0.62, -0.82), (0.55, -0.75), (0.55, -0.25), (0.48, -0.15), (0.0, -0.15)])
        # grille
        for r, z in ((2.95, 0.98),):
            a.lathe([(r - 0.15, z), (r, z - 0.15), (r + 0.15, z), (r, z + 0.15)], "steel", K=18, closed_prof=True, lod=0, d=0.9)
        for i in range(8):
            q = PI / 4 * i
            path = [((1.0 + 3.95 * u) * math.cos(q + 0.62 * u * u), (1.0 + 3.95 * u) * math.sin(q + 0.62 * u * u), 1.12 - 0.34 * u * u) for u in (0, 0.2, 0.4, 0.6, 0.8, 1.0)]
            a.tube(path, 0.165, "steel", K=4, caps=(False, False), lod=1, d=0.9)
        a.lathe([(1.25, 0.95), (1.25, 1.15), (0.95, 1.32), (0.0, 1.34)], "paint_yellow", K=12)
        a.screw((0, 0, 1.32), (0, 0, 1), 0.42)


def handle(a):
    """Rear plate with the D-handle: as on the vacuum, but the grip is ribbed rubber and only its foot is bound with tape"""
    with a.at(YZ, d=1.1):
        out = [(-3.3, -8.3, 0.9), (-3.3, 6.2, 1.3), (-1.75, 8.45, 1.1), (1.75, 8.45, 1.1), (3.3, 6.2, 1.3), (3.3, -8.3, 0.9)]
        a.slab(out, [(6.80, 0.12), (6.92, 0.0), (7.75, 0.0)], "dark", n=3, hrows=[(6.80, 0.14), (6.84, 0.05), (6.92, 0.0), (7.75, 0.0)], caps=(True, False), ang=60)
    for y in (-2.45, 2.45):
        for z in (5.4, -6.2):
            a.bolt((6.80, y, z), (-1, 0, 0), 0.52, 0.38, "brass" if z > 0 else "steel", lod=0)
        for z in (-3.6, -1.2, 1.2, 3.4):
            a.rivet((6.80, y * 1.04, z), (-1, 0, 0), 0.24)
    for s in (-1, 1):                                                                                    # two ribs pressed into the plate
        a.tube([(6.84, s * 1.15, -4.6), (6.84, s * 1.15, 4.0)], 0.28, "dark", K=8, only_high=True)
    top = [(7.0, 0, 7.0), (5.4, 0, 8.05), (3.3, 0, 8.45), (1.35, 0, 7.85), (0.25, 0, 6.6), (0.0, 0, 5.2)]
    low = [(7.0, 0, -7.2), (5.2, 0, -8.05), (3.1, 0, -8.15), (1.3, 0, -7.5), (0.25, 0, -6.5), (0.0, 0, -5.2)]
    for pts in (top, low):
        a.tube(pts, [1.22, 1.05, 0.98, 1.0, 1.05, 1.1], "dark", K=10, k=2, caps=(False, False), flat=0.82, side=(0, 1, 0), d=1.4)
        c, up = V(pts[0]) + V((-0.12, 0, 0)), 0.18 if pts is top else -0.18
        a.weld([c + V((0, 1.02 * math.sin(t), up + 1.36 * math.cos(t))) for t in [2 * PI * i / 24 for i in range(25)]], 0.24, 0.27)
        for s in (-1, 1):                                                                                # a rib pressed along both cheeks
            a.tube([p + V((0, s * 0.82, 0)) for p in smooth(pts, 6)[6:-6]], 0.17, "dark", K=8, only_high=True)

    def grip(n, m, rich):
        rows = []
        for i in range(m + 1):
            z = -5.75 + 11.5 * i / m
            e = min(1.0, (5.75 - abs(z)) / 0.35)
            swell = 1.0 - 0.05 * math.cos(z * 1.12)
            row = []
            for k in range(n):
                t, q = 2 * PI * k / n, 0.0
                if rich and z > -2.55:                                                                   # ribs across the fingers' side, a smooth back
                    q = 0.10 * math.tanh(2.5 * math.sin(2 * PI * z / 0.62)) * max(0.0, min(1.0, (math.cos(t) + 0.55) * 3)) - 0.03
                elif rich:                                                                               # each turn of the tape lies on the one before
                    f = (z / 1.05 + k / n) % 1.0
                    q = 0.10 + 0.085 * (1 - f) * min(1.0, f / 0.06) + 0.02 * noise.noise(V((math.cos(t) * 2, math.sin(t) * 2, z * 1.3)))
                u = (0.90 + 0.10 * math.sqrt(max(0.0, e))) * swell
                row.append(((1.76 * u + q) * math.cos(t), (1.46 * u + q) * math.sin(t), z))
            rows.append(row)
        return rows
    light, rich = grip(14, 23, False), grip(90, 300, True)
    cut = next(i for i in range(301) if -5.75 + 11.5 * i / 300 > -2.55)
    a.grid([light[i] for i in (0, 1, 4, 6)] + [[V((p[0], p[1], -2.55)) for p in light[6]]], "tape", caps=(False, False), high=rich[:cut + 1], d=1.5)
    a.grid([[V((p[0], p[1], -2.55)) for p in light[6]]] + [light[i] for i in (8, 12, 15, 19, 22, 23)], "rubber", caps=(False, False), high=rich[cut:], d=1.5)
    for z in (-5.75, 5.75):
        a.lathe([(0.85, z - 0.36), (1.95, z - 0.30), (2.08, z), (1.95, z + 0.30), (0.85, z + 0.42)], "rubber", K=14, d=1.3, lod=1)
    # trigger with its housing below the upper arm
    a.box((2.7, 1.75, 1.7), "dark", Matrix.Translation((3.55, 0, 6.85)) @ Matrix.Rotation(-0.12, 4, "Y"), c=0.28, d=1.3, lod=1)
    for s in (-1, 1):
        a.screw((2.75, s * 0.88, 6.9), (0, s, 0), 0.30)
        a.screw((4.35, s * 0.88, 7.05), (0, s, 0), 0.24, "brass")
    a.tube([(3.0, 0, 6.3), (2.55, 0, 5.2), (2.2, 0, 3.9), (2.15, 0, 2.6), (2.40, 0, 1.3), (2.95, 0, 0.55)], [0.62, 0.66, 0.70, 0.70, 0.64, 0.45], "paint_yellow", K=8, k=1, flat=0.55, side=(1, 0, 0), d=1.4, lod=1)
    # switch box on the shoulder: the trigger's two wires run into it
    B = Matrix.Translation((10.55, 1.75, 8.55)) @ Matrix.Rotation(-0.26, 4, "Y")
    with a.at(B, d=1.3):
        a.box((3.2, 3.0, 1.5), "dark", c=0.22, lod=1)
        a.box((2.8, 2.6, 0.2), "steel", Matrix.Translation((0, 0, 0.78)), only_high=True)
        for sx in (-1, 1):
            for sy in (-1, 1):
                a.screw((sx * 1.1, sy * 1.0, 0.87), (0, 0, 1), 0.2, "brass")
        a.lathe([(0.62, 0.7), (0.62, 1.12), (0.42, 1.30), (0.0, 1.30)], "brass", K=8, lod=0)
        a.tube([(0, 0, 1.2), (0.42, 0.1, 1.95), (0.62, 0.15, 2.35)], [0.15, 0.2, 0.3], "steel", K=6, lod=0)
    for y, m, o in ((0.42, "wire_red", 0.0), (-0.42, "wire_black", 0.25)):
        a.tube([(4.2, y * 1.6, 7.4), (4.4, y * 2.7, 8.6), (5.6, y * 2.4 + 0.2 + o, 9.35), (7.3, y + 1.35, 9.3), (9.2, y + 1.75, 8.35)], 0.21, m, K=6, k=3, caps=(False, False), d=1.2, lod=0)
        with a.at(along((-1, 0, 0.27), (8.98, y + 1.75, 8.35))):
            a.lathe([(0.38, 0.0), (0.38, 0.25), (0.27, 0.36), (0.0, 0.36)], "rubber", K=8, only_high=True)
    a.box((0.5, 2.6, 0.34), "steel", Matrix.Translation((4.95, 0.1, 9.05)) @ Matrix.Rotation(-0.30, 4, "Y"), lod=0)


def front_handle(a):
    path = [(22, 3.6, 7.9), (22, 7.1, 7.9), (22, 7.1, 16), (22, -9, 16), (22, -9, -5), (22, -4.6, -5)]
    r = [2.0, 2.8, 2.8, 2.6]
    with a.at(d=1.05):
        P = fillet(path, r, 4)
        a.grid(ringed(P, 1.4, 10), "paint_black", caps=(False, False), high=ringed(fillet(path, r, 16), 1.4, 28))
    # where it goes into the housing: clamped on the right, a flange on the left
    a.box((4.4, 2.3, 3.3), "dark", Matrix.Translation((22, 4.75, 7.55)), c=0.35, lod=1, d=1.1)
    for x in (20.55, 23.45):
        a.bolt((x, 5.9, 7.75), (0, 1, 0), 0.42, 0.32, "steel", lod=0)
    with a.at(left(22, -5)):
        a.lathe([(2.35, -0.2), (2.35, 0.42), (1.95, 0.62), (1.4, 0.70)], "dark", K=14, lod=1, d=1.1)
        for i in range(4):
            q = PI / 2 * i + PI / 4
            a.screw((1.86 * math.cos(q), 1.86 * math.sin(q), 0.58), (0, 0, 1), 0.26, "brass")
        a.weld([V((1.45 * math.cos(t), 1.45 * math.sin(t), 0.72)) for t in [2 * PI * i / 24 for i in range(25)]], 0.17, 0.22)
    # rubber sleeve for the left fist
    with a.at(along((0, 1, 0), (22, -1.0, 16)), d=1.25):
        light = [(1.45, -5.45), (2.05, -5.25), (2.15, -4.95), (2.0, -4.68), (1.66, -4.55), (1.60, -3.0), (1.68, 0.0), (1.60, 3.0), (1.66, 4.55), (2.0, 4.68), (2.12, 4.95), (2.0, 5.2), (1.45, 5.35)]
        rich = [(1.45, -5.45), (1.90, -5.40), (2.08, -5.2), (2.15, -4.95), (2.05, -4.72), (1.85, -4.6), (1.62, -4.5)]
        for i in range(17):
            z = -4.35 + 0.51 * i
            w = 1.64 + 0.04 * math.cos(z * 1.05)
            rich += [(w, z), (w + 0.02, z + 0.05), (w + 0.02, z + 0.32), (w, z + 0.36), (w - 0.12, z + 0.39), (w - 0.12, z + 0.48)]
        rich += [(1.62, 4.45), (1.85, 4.6), (2.05, 4.72), (2.12, 4.95), (2.02, 5.18), (1.85, 5.3), (1.45, 5.35)]
        a.lathe(light, "rubber", K=14, high=rich)


def ringed(P, r, n, side=(1, 0, 0)):
    """Rings of a pipe whose path lies in the plane across `side`"""
    s, out = V(side), []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        q = s.cross(d)
        out.append([p + (s * math.cos(2 * PI * j / n) + q * math.sin(2 * PI * j / n)) * r for j in range(n)])
    return out


def guard(a):
    """Hand guard: a plate with a window through which the user sees the bar, on two straps"""
    u = V((1.7, 0, 11.0)).normalized()
    F = Matrix.Translation((28.5, 0, 10.0)) @ Matrix((V((0, 1, 0)), V((u.z, 0, -u.x)), u)).transposed().to_4x4()                      # local x right, y forward, z up the plate
    out = [(-5.2, 0.0, 1.2), (-7.0, 3.6, 2.4), (-6.5, 11.1, 2.3), (6.5, 11.1, 2.3), (7.0, 3.6, 2.4), (5.2, 0.0, 1.2)]
    win = [(-3.4, 3.7, 0.8), (-4.8, 4.8, 0.9), (-4.5, 8.8, 1.1), (4.5, 8.8, 1.1), (4.8, 4.8, 0.9), (3.4, 3.7, 0.8)]

    def rings(o, w, rows):
        res = []
        for which, y, e in rows:
            res.append([(p.x, y, p.y) for p in inset(o if which else w, e)])
        return res + [res[0]]
    with a.at(F, d=1.0):
        a.grid(rings(rounded(out, 4), rounded(win, 4), ((1, 0.0, 0), (1, 0.75, 0), (0, 0.75, 0), (0, 0.0, 0))), "paint_black", caps=(False, False),
               high=rings(rounded(out, 16), rounded(win, 16), ((1, 0.0, 0.10), (1, 0.08, 0.0), (1, 0.67, 0.0), (1, 0.75, 0.10), (0, 0.75, -0.10), (0, 0.67, 0), (0, 0.08, 0), (0, 0.0, -0.10))))
        for y in (0.0, 0.75):                                                                            # a bead round the window, another along the rim
            for o, e in ((win, -0.5), (out, 0.55)):
                q = [V((p.x, y, p.y)) for p in dense(inset(rounded(o, 14), e), 0.6)]
                a.tube(q + q[:1], 0.17, "paint_black", K=8, caps=(False, False), only_high=True)
            for x, z in ((-3.4, 1.55), (3.4, 1.55), (-3.4, 2.75), (3.4, 2.75), (-5.65, 5.0), (5.65, 5.0), (-5.5, 7.4), (5.5, 7.4), (0, 9.95), (-2.9, 9.95), (2.9, 9.95), (0, 1.5), (0, 2.75)):
                a.rivet((x, y, z), (0, 1 if y else -1, 0), 0.26 if abs(x) == 3.4 else 0.20, "steel")
    for y in (-3.4, 3.4):
        a.strap([(24.2, y, 8.20), (26.9, y, 6.72), (28.12, y, 9.4), (28.72, y, 13.25)], 1.7, 0.5, "dark", r=0.9, n=3, lod=1, d=1.1)
        for p in ((24.95, 8.05), (26.05, 7.42)):
            a.bolt((p[0], y, p[1]), (0.48, 0, 0.88), 0.36, 0.28, "brass", lod=0)
        a.weld([V((25.0 + 0.4 * i, y - 0.92, 7.50 - 0.22 * i)) for i in range(6)], 0.13, 0.18)


def cover(a):
    """Steel cover over the drive wheel, held by two nuts"""
    out = [(16.0, -4.1, 2.6), (16.0, 4.2, 2.6), (20.6, 5.95, 3.4), (30.9, 5.0, 1.9), (30.9, -5.7, 1.9), (20.6, -6.1, 3.4)]
    _, r = curve(4.4, 7.0, 0.75, 2)
    _, rr = curve(4.4, 7.0, 0.75, 7)
    # rim turned over the housing, then the domed face with a raised field
    a.slab(out, [(4.4, 0.0)] + r, "steel", n=4, hn=12, step=0.5, hrows=[(4.4, -0.05), (4.72, -0.05), (4.78, 0.0)] + rr + [(7.0, 1.15), (6.88, 1.28), (6.88, 1.50), (7.0, 1.62)], wave=1.0, caps=(False, True), ang=50, cuts=(2, 14), d=1.05)
    for x in (21.6, 26.4):
        with a.at(right(x, 0.0, 6.95), d=1.2):
            a.lathe([(1.55, 0.0), (1.55, 0.16), (1.40, 0.24), (0.6, 0.24)], "dark", K=14, lod=1)
            hexa = lambda q, z: [(q * math.cos(PI / 3 * k + 0.3 * x), q * math.sin(PI / 3 * k + 0.3 * x), z) for k in range(6)]
            a.grid([hexa(1.02, 0.2), hexa(1.02, 0.95)], "brass", caps=(False, True), lod=1, ang=70, high=[hexa(1.02, 0.2), hexa(1.02, 0.86), hexa(0.90, 0.95)])
            a.lathe([(0.50, 0.9), (0.50, 1.35), (0.38, 1.45), (0.0, 1.45)], "steel", K=8, lod=0, high=[(0.50, 0.9)] + [(0.50 - 0.05 * (i % 2), 0.95 + 0.05 * i) for i in range(9)] + [(0.38, 1.45), (0.0, 1.45)])
    for i in range(3):                                                                                   # ribs pressed outwards, like arrows' tails along the bar
        for s in (-1, 1):
            a.tube([(17.9 + 1.5 * i, 6.98, s * (1.1 + 0.25 * i)), (19.0 + 1.5 * i, 6.98, s * 3.6)], 0.26, "steel", K=8, only_high=True)
    for i in range(3):                                                                                   # slots that show the dark behind
        a.box((3.0, 0.10, 0.48), "hole", Matrix.Translation((26.6, 6.97, 2.3 + 0.95 * i)), only_high=True)
        a.box((3.0, 0.10, 0.48), "hole", Matrix.Translation((26.6, 6.97, -2.5 - 0.95 * i)), only_high=True)
        for s in (1, -1):
            a.tube([(25.2, 6.98, s * (2.62 + 0.95 * i) - 0.1 * (s < 0)), (28.0, 6.98, s * (2.62 + 0.95 * i) - 0.1 * (s < 0))], 0.13, "steel", K=8, only_high=True)
    for x, z in ((17.4, 3.4), (17.4, -3.3), (29.6, 3.7), (29.6, -4.4)):
        a.screw((x, 7.0, z), (0, 1, 0), 0.40, "steel")
    a.screw((24.0, 7.0, -4.6), (0, 1, 0), 0.34, "brass")
    # two thick cables from the battery into the right cheek
    for x, m, o in ((9.7, "wire_red", 0.0), (11.5, "wire_black", 0.35)):
        a.tube([(x, 4.9, -9.2), (x, 5.9 + o, -8.9), (x + 0.15, 6.5 + o, -7.0), (x + 0.3, 6.35 + o, -4.4), (x + 0.45, 5.6 + o, -2.6), (x + 0.5, 4.5, -2.0)], 0.34, m, K=6, k=2, caps=(False, False), d=1.1, lod=0)
        for y, z, s in ((5.0, -9.2, 0), (4.6, -2.0, 0.5)):
            with a.at(right(x + s, z, y)):
                a.lathe([(0.66, -0.1), (0.66, 0.30), (0.46, 0.55), (0.0, 0.56)], "brass", K=8, lod=0)
    a.box((3.2, 0.42, 0.55), "steel", Matrix.Translation((10.85, 6.85, -6.2)) @ Matrix.Rotation(0.12, 4, "X").inverted(), only_high=False, lod=0)


def front(a):
    """Dark frame the bar comes out of, with a spiked bumper on either side"""
    def frame(n, rows):
        o = rounded([(-2.7, -5.9, 0.7), (-2.7, 5.35, 0.7), (2.7, 5.35, 0.7), (2.7, -5.9, 0.7)], n)
        s = rounded([(-0.78, -5.05, 0.35), (-0.78, 5.05, 0.35), (0.78, 5.05, 0.35), (0.78, -5.05, 0.35)], n)
        return [[(p.x, x, p.y) for p in inset(o if w else s, e)] for w, x, e in rows]
    with a.at(YZ, d=1.1):
        a.grid(frame(3, ((1, 29.2, 0), (1, 30.7, 0), (1, 31.0, 0.3), (0, 31.0, 0), (0, 30.4, 0))), "dark", caps=(False, False), high=frame(12, ((1, 29.2, 0), (1, 30.7, 0), (1, 30.92, 0.09), (1, 31.0, 0.3), (0, 31.0, -0.1), (0, 30.9, 0), (0, 30.4, 0))))
        a.grid(frame(3, ((0, 30.45, 0), (0, 29.75, 0))), "hole", caps=(False, True), inside=True, d=0.5)
    a.weld([V((29.75, s * 2.72, z)) for s in (1,) for z in [-5.0 + 0.5 * i for i in range(20)]], 0.17, 0.22)
    a.weld([V((29.75, -2.72, z)) for z in [-5.0 + 0.5 * i for i in range(20)]], 0.17, 0.22)
    out = [(29.8, -5.75), (31.1, -6.0)]
    for i in range(5):
        z = -6.0 + 2.2 * i
        out += [(33.0, z + 1.45), (31.55, z + 2.2 if i < 4 else 5.0)]
    out += [(29.8, 4.9)]
    for y in (-2.05, 2.05):
        def plate(q, rows):
            return [[(p.x, y + dy, p.y) for p in inset([V(p) for p in q], e)] for dy, e in rows]
        a.grid(plate(out, ((-0.25, 0), (0.25, 0))), "tin", lod=1, d=1.1, high=plate(out, ((-0.25, 0.08), (-0.17, 0), (0.17, 0), (0.25, 0.08))))
        for z in (-4.4, 0.0, 4.0):
            a.rivet((30.55, y + math.copysign(0.25, y), z), (0, 1 if y > 0 else -1, 0), 0.30, "steel")


def battery(a):
    """Pack below the rear: painted box in a rubber boot, on a steel shoe; latch and four lamps on the left"""
    a.box((13.4, 10.5, 1.5), "dark", Matrix.Translation((14.2, 0, -6.95)), c=0.3, d=0.95)
    for s in (-1, 1):
        for x in (9.0, 12.2, 19.6):
            a.rivet((x, s * 5.25, -6.95), (0, s, 0), 0.24)
    out = [(7.5, -5.0, 1.2), (20.0, -5.0, 1.2), (20.0, 5.0, 1.2), (7.5, 5.0, 1.2)]
    groove = lambda z, q, w=0.10, k=0.10: k * math.exp(-((z - q) / w) ** 4)
    body = [(-12.2, 0.03), (-7.6, 0.03)]
    zs = sorted({-12.2 + 0.1 * i for i in range(47)})
    with a.at(XY):
        a.slab(out, body, "paint_grey", n=4, hn=10, caps=(False, False), hrows=[(z, 0.03 + groove(z, -8.35) + groove(z, -11.35)) for z in zs], cuts=(1, 5, 9, 13), d=1.05, wave=0.7)
        boot = [(-14.0, 0.95), (-13.72, 0.22), (-13.0, -0.22), (-12.05, -0.22), (-11.8, 0.03)]
        rich = [(-14.0, 0.95), (-13.93, 0.62), (-13.78, 0.28), (-13.6, 0.0), (-13.35, -0.16), (-13.1, -0.22), (-12.98, -0.22), (-12.94, -0.12), (-12.82, -0.12), (-12.78, -0.22), (-12.55, -0.22), (-12.51, -0.12), (-12.39, -0.12), (-12.35, -0.22), (-12.0, -0.22), (-11.88, -0.14), (-11.8, 0.03)]
        a.slab(out, boot, "rubber", n=4, hn=10, caps=(True, False), hrows=rich, cuts=(1, 5, 9, 13), d=0.9, ang=60)
    for y in (-5.0, 5.0):                                                                                # ribs pressed into both sides
        for x in ((8.9, 14.6) if y < 0 else (13.4, 14.7, 16.0, 17.3, 18.6)):
            if y > 0:
                a.tube([(x, y - 0.06, -10.95), (x, y - 0.06, -8.8)], 0.22, "paint_grey", K=8, only_high=True)
    for x, y in ((8.6, -1), (19.0, -1), (8.0, 1), (19.4, 1)):
        a.screw((x, y * 4.97, -7.95), (0, y, 0), 0.24, "brass")
    for y in (-3.3, -1.1, 1.1, 3.3):                                                                     # rear and front face
        a.tube([(7.56, y, -10.9), (7.56, y, -8.8)], 0.2, "paint_grey", K=8, only_high=True)
        a.tube([(19.94, y, -10.9), (19.94, y, -8.8)], 0.2, "paint_grey", K=8, only_high=True)
    # charge lamps
    a.box((5.6, 0.36, 1.75), "dark", Matrix.Translation((11.3, -5.08, -9.85)), c=0.12, lod=1, d=1.4)
    for i in range(4):
        with a.at(left(9.5 + 1.2 * i, -9.85, -5.24), d=1.4):
            a.lathe([(0.40, -0.02), (0.60, 0.0), (0.58, 0.12), (0.44, 0.14), (0.38, 0.0)], "steel", K=12, only_high=True)
            a.lathe([(0.40, -0.02), (0.36, 0.16), (0.20, 0.28), (0.0, 0.32)], "lamp", K=8, glass=True, lod=1)
    # toggle latch: plate, lever and a bow of wire over the hook on the shoe
    a.box((2.5, 0.32, 3.1), "steel", Matrix.Translation((17.3, -5.08, -9.95)), c=0.10, lod=1, d=1.2)
    a.box((1.55, 0.5, 2.7), "paint_yellow", Matrix.Translation((17.3, -5.50, -10.05)) @ Matrix.Rotation(0.07, 4, "X"), c=0.16, lod=1, d=1.3)
    a.tube([(16.25, -5.35, -9.3), (18.35, -5.35, -9.3)], 0.27, "steel", K=6, lod=0)
    a.tube([(16.5, -5.42, -9.3), (16.5, -5.74, -7.5), (16.62, -5.76, -6.85), (17.98, -5.76, -6.85), (18.1, -5.74, -7.5), (18.1, -5.42, -9.3)], 0.17, "steel", K=5, caps=(False, False), lod=0, d=1.2)
    a.strap([(17.3, -5.2, -7.35), (17.3, -5.95, -7.3), (17.3, -5.95, -6.75)], 1.0, 0.26, "dark", r=0.3, n=1, side=(1, 0, 0), lod=0)
    for x, z in ((16.35, -11.2), (18.25, -11.2)):
        a.rivet((x, -5.24, z), (0, -1, 0), 0.2)


# -- bar and chain ---------------------------------------------------------------------------------------------------------
HOLES = ((39.6, 1.55), (44.9, 1.30), (49.6, 1.05))


def bar(a):
    """Its plane is y = 0. Rails, a groove between them for the chain's tangs, three holes, a wheel riveted into the nose"""
    X0, H, T, G, DEEP = 25.0, 3.6, 0.30, 0.115, 0.55

    def outline(n, e=0.0):
        q = [PI * i / (n - 1) for i in range(n)]
        return [V((X0, H - e))] + [V((NOSE + (H - e) * math.sin(t), (H - e) * math.cos(t))) for t in q] + [V((X0, -H + e)), V((X0, 0))]

    def hole(x, r, n):
        return [(x + r * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n)) for k in range(n)]
    flat = lambda n, m: [[tuple(p) for p in outline(n)]] + ([hole(x, r, m) for x, r in HOLES] if m else [])
    far = outline(9)
    third = [far[i] for i in range(0, 12, 2)]
    with a.at(piece="Bar"):
        for s in (-1, 1):
            F = Matrix(((1, 0, 0, 0), (0, 0, s, s * T), (0, 1, 0, 0), (0, 0, 0, 1)))                    # local x, y = machine x, z; local z = out of the side
            with a.at(F):
                a.sheet([flat(29, 16), [[tuple(p) for p in far]] + [hole(x, r, 8) for x, r in HOLES], [[tuple(p) for p in third]]], "bar", d=1.3,
                        high=[[tuple(p) for p in outline(61, 0.05)]] + [hole(x, r + 0.13, 64) for x, r in HOLES])
                for x, r in HOLES:
                    with a.at(Matrix.Translation((x, 0, 0))):
                        a.lathe([(r + 0.13, 0.0), (r, -0.12)], "rail", K=64, face=(0, 0, 1), only_high=True)
                with a.at(Matrix.Translation((NOSE, 0, 0))):                                              # the nose wheel's cheeks
                    a.lathe([(2.62, -0.02), (2.62, 0.05), (2.52, 0.09), (0.0, 0.09)], "rail", K=64, only_high=True)
                    a.lathe([(2.84, -0.01), (2.84, 0.012), (2.62, 0.012)], "hole", K=64, only_high=True)
                    a.rivet((0, 0, 0.09), (0, 0, 1), 0.62, "rail")
                    for i in range(6):
                        a.rivet((1.75 * math.cos(PI / 3 * i + 0.3), 1.75 * math.sin(PI / 3 * i + 0.3), 0.09), (0, 0, 1), 0.27, "dark")
                for x in (62.6, 64.4):
                    for z in (-1.3, 1.3):
                        a.rivet((x, z, 0.0), (0, 0, 1), 0.27, "dark")
        rim = outline(29)
        ring = lambda pts, y, e=0.0: [(p.x, y, p.y) for p in (inset(pts, e) if e else pts)]
        with a.at(d=0.9):
            for s in (-1, 1):
                a.grid([ring(rim, s * T), ring(rim, s * G)], "rail", caps=(False, False), lod=0, cuts=(1, 29, 30), tag="rail" if s > 0 else None,
                       high=[ring(dense(rim, 0.7), s * T, 0.05), ring(dense(rim, 0.7), s * (T - 0.05)), ring(dense(rim, 0.7), s * (G + 0.02)), ring(dense(rim, 0.7), s * G, 0.02)])
            a.grid([ring(far, -T), ring(far, T)], "rail", caps=(False, False), lodmin=1, like="rail")
        # the groove is narrower than the bake's rays are long: it is laid out flat for the bake
        loop = rim[:-1]
        inner = inset(rim, DEEP)[:-1]
        run = [0.0]
        for p, q in zip(loop, loop[1:]):
            run.append(run[-1] + (q - p).length)
        lay = [[(s, 40.0 + t, 30.0) for s in run] for t in (0.0, DEEP, DEEP + 2 * G, 2 * DEEP + 2 * G)]
        a.grid([ring(loop, -G), ring(inner, -G), ring(inner, G), ring(loop, G)], "inside", closed=False, bake_as=lay, bface=(0, 0, 1), lod=0, d=0.36, cuts=(1, 29))
        # walls of the holes
        for x, r in HOLES:
            a.grid([[(p[0], y, p[1]) for p in hole(x, r, 16)] for y in (-T, T)], "dark", caps=(False, False), inside=True, lod=1, d=0.8)


def link(a):
    """One piece of chain round the origin on its path: +x = the way it runs, +z = away from the bar. Its rear end is one thin plate, its front end a pair of
    straps, so that a neighbour's plate slips between the straps; both ends are round and reach a little over the joint, which closes the gap at the nose"""
    def plate(q, y0, y1, mat, seen=(True, True), **kw):
        """seen: which of the two flat sides exists"""
        a.grid([[(x, y, z) for x, z in q] for y in (y0, y1)], mat, caps=seen, **kw)
    drive = [(-0.985, 0.0), (-0.74, 0.37), (0.74, 0.37), (0.985, 0.0), (0.74, -0.36), (0.42, -1.12), (-0.28, -1.05), (-0.74, -0.36)]
    strap = [(-1.02, -0.02), (-0.80, 0.40), (0.0, 0.30), (0.80, 0.40), (1.02, -0.02), (0.82, -0.36), (0.0, -0.33), (-0.82, -0.36)]
    fine = [(-1.02, 0.02), (-0.98, 0.20), (-0.84, 0.36), (-0.62, 0.43), (-0.38, 0.36), (-0.14, 0.27), (0.14, 0.27), (0.38, 0.36), (0.62, 0.43), (0.84, 0.36), (0.98, 0.20), (1.02, 0.02), (0.97, -0.20), (0.84, -0.35), (0.55, -0.38), (0.2, -0.31), (-0.2, -0.31), (-0.55, -0.38), (-0.84, -0.35), (-0.97, -0.20)]
    saw = [(-1.62, -0.10), (-1.38, -0.36), (0.20, -0.36), (0.45, -0.08), (0.47, 0.48), (0.30, 0.74), (0.06, 0.68), (-0.10, 0.28), (-0.42, 0.26), (-0.54, 0.86), (-1.62, 0.70), (-1.72, 0.36)]
    q = PITCH / 4
    move = lambda pts, x: [(p[0] + x, p[1]) for p in pts]
    straps = ((1.5 * q, (-1, 1)), (-0.5 * q, (-1,)))
    # top of the tooth: bent over to the other side, its edge ground at a slant
    roof = lambda x, y: [(-1.64, y, 0.52), (x - 0.10, y, 0.66), (x, y, 0.92), (-1.66, y, 0.74)]
    top = [roof(-0.46, 0.345), roof(-0.74, -0.36)]
    with a.at(piece="Link", d=2.7):
        with a.at(spread=(0, 0, -5.0)):
            for x in (-1.5 * q, 0.5 * q):
                plate(move(drive, x), -0.10, 0.10, "chain", d=0.85, lod=0)
        for x, sides in straps:
            for s in sides:
                with a.at(spread=(0, 3.0 * s, 0)):
                    plate(move(strap, x), s * 0.13, s * 0.33, "chain", tag="strap" if s > 0 else None, lod=0, high=[[(px + x, y, z) for px, z in fine] for y in (s * 0.13, s * 0.33)])
        with a.at(spread=(0, 3.0, 0)):
            plate(saw, 0.13, 0.34, "tooth", lod=0)
        with a.at(spread=(0, 0, 5.0)):
            a.grid(top, "tooth", lod=0, d=1.1, tag="roof")
        with a.at(spread=(0, 0, 9.0)):
            for i in (-1, 0, 1, 2):                                                                        # rivets
                turned = lambda r, y, n: [(i * q + r * math.cos(2 * PI * k / n + 0.3), y, 0.02 + r * math.sin(2 * PI * k / n + 0.3)) for k in range(n)]
                a.grid([turned(0.22, -0.405, 5), turned(0.22, 0.405, 5)], "rail", lod=0, d=0.8, high=[turned(r, y, 25) for r, y in ((0.15, -0.415), (0.205, -0.38), (0.215, -0.33), (0.215, 0.33), (0.205, 0.38), (0.15, 0.415))])
        # farther away: four-sided plates
        for x in (-1.5 * q, 0.5 * q):
            plate(move([(-0.95, 0.30), (0.95, 0.30), (0.50, -1.05), (-0.45, -1.0)], x), -0.10, 0.10, "chain", lodmin=1, lod=1, like="strap")
        for x, sides in straps:
            for s in sides:
                plate(move([(-0.95, 0.34), (0.95, 0.34), (0.95, -0.34), (-0.95, -0.34)], x), s * 0.13, s * 0.33, "chain", lodmin=1, lod=1, like="strap")
        plate([(-1.66, -0.34), (0.43, -0.34), (0.40, 0.66), (-0.12, 0.30), (-1.66, 0.52)], 0.13, 0.34, "tooth", lodmin=1, lod=1, like="roof")
        a.grid(top, "tooth", lodmin=1, lod=1, like="roof")
        # from far one bar with a tooth on it
        a.grid([[(x, y, z) for y, z in ((-0.33, -0.36), (0.33, -0.36), (0.33, 0.36), (-0.33, 0.36))] for x in (-2.55, 2.55)], "chain", caps=(False, False), lodmin=2, like="strap")
        a.grid([[(x, y, z) for y, z in ((-0.34, 0.3), (0.34, 0.3), (0.34, t), (-0.34, t))] for x, t in ((-1.65, 0.72), (-0.5, 0.9))], "tooth", lodmin=2, like="roof")



def lathe_at(self, loc, axis, prof, mat, K, **kw):
    with self.at(along(axis, loc)):
        self.lathe(prof, mat, K=K, **kw)


Machine.lathe_at = lathe_at


build_order = (housing, motor, handle, front_handle, guard, cover, front, battery, bar, link)


def build():
    a = Machine()
    for part in build_order:
        part(a)
    return a


# -- from grids to models --------------------------------------------------------------------------------------------------


def runs(P, closed, ang, cuts=(), rcuts=()):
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
    ring = [0] + sorted(set(cut) | set(rcuts)) + [n - 1]
    fold = [k for k in range(0 if closed else 1, K if closed else K - 1) if sum(nr[i][k - 1].dot(nr[i][k]) < lim for i in range(n - 1) if nr[i][k - 1].length and nr[i][k].length) > (n - 1) * 0.5]
    fold = sorted(set(fold) | set(cuts))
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


def columns(k0, k1, size, lod, whole=0):
    n = k1 - k0
    if lod == 0 or n < 3:
        return list(range(k0, k1 + 1))
    least = (5 if size > 2 else 3) if lod == 1 else (7 if size > 5 else 5 if size > 2 else 3)
    least = max(1, math.ceil(least * n / whole)) if whole else least                                       # a round part that is cut into strips
    step = next((s for s in ((2,) if lod == 1 else (4, 3, 2)) if n % s == 0 and n // s >= least), 1)
    return list(range(k0, k1 + 1, step))


def flat_frame(rings):
    """Into the plane all these points lie in; nothing if they do not"""
    big = max(rings, key=lambda r: (r[0] - r[len(r) // 2]).length)
    mid = sum(big, V((0, 0, 0))) / len(big)
    nrm = sum(((a - mid).cross(b - mid) for a, b in zip(big, big[1:] + big[:1])), V((0, 0, 0)))
    if nrm.length < 1e-6:
        return None
    M = along(nrm, mid).inverted()
    return M if all(abs((M @ p).z) < 0.004 for r in rings for p in r) else None


def chart(part):
    """Flat place of every corner in cm: {(island, ring, column): (u, v)}"""
    if part.get("kind") == "sheet":
        return {("s", 0, i, 0): tuple(p) for i, p in enumerate(p for lp in part["flat"][0] for p in lp)}
    P, K, out = part["B"], len(part["B"][0]), {}
    part["rows"], part["cols"] = runs(P, part["closed"], part["ang"], part["cuts"], part["rcuts"])
    for bi, (i0, i1) in enumerate(part["rows"]):
        whole = part["closed"] and len(part["cols"]) == 1
        rings = P[i0:i1 + 1]
        plane = flat_frame(rings) if part["closed"] else None
        if plane:                                                                                       # a flat rim or cheek keeps its shape
            for bj, (k0, k1) in enumerate(part["cols"]):
                for i, r in enumerate(rings):
                    for k in range(k0, k1 + 1):
                        q = plane @ r[k % K]
                        out[(bi, bj, i0 + i, k)] = (q.x, q.y)
            continue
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


def faces_of(part, lod, bake=False):
    """Faces as lists of corners (island, side island, ring, column); caps are islands -1 and -2; plates: ("s", lod, point, 0)"""
    if part.get("kind") == "sheet":
        flat, out = part["flat"][lod], []
        pts = [V((x, y, 0)) for lp in flat for x, y in lp]
        want = V((part["n"].x, -part["n"].y, part["n"].z))
        P = [V((p.x, -p.y, p.z)) for lp in part["P"][lod] for p in lp]
        for t in tessellate_polygon([[V((x, y, 0)) for x, y in lp] for lp in flat]):
            nrm = (P[t[1]] - P[t[0]]).cross(P[t[2]] - P[t[0]])
            if nrm.length > 1e-7:
                out.append([("s", lod, i, 0) for i in (t if nrm.dot(want) > 0 else t[::-1])])
        assert len(pts) == len(P)
        return out
    P, K, far = part["P"], len(part["P"][0]), lod - part["lodmin"]
    size = max(sum((p - sum(r, V((0, 0, 0))) / K).length for p in r) / K for r in P)
    out, used = [], set()
    same = lambda a, b: (a - b).length < 1e-5
    for bi, (i0, i1) in enumerate(part["rows"]):
        R_ = thin(P, i0, i1, TOL[far] * part["slack"])
        for bj, (k0, k1) in enumerate(part["cols"]):
            C = columns(k0, k1, size, far, K if part["cuts"] else 0)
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
    if wrong(part["B"] if bake else P, part["closed"], part["inside"], part["bface" if bake else "face"], True):
        out = [f[::-1] for f in out]
    return out


def cap_chart(part):
    out = {}
    if part.get("kind") == "sheet":
        return out
    for c, i in ((-1, 0), (-2, len(part["B"]) - 1)):
        r = part["B"][i]
        mid = sum(r, V((0, 0, 0))) / len(r)
        nrm = sum(((a - mid).cross(b - mid) for a, b in zip(r, r[1:] + r[:1])), V((0, 0, 0)))
        if nrm.length < 1e-9:
            continue
        M = along(nrm, mid).inverted()
        for k, p in enumerate(r):
            q = M @ p
            out[(c, 0, i, k)] = (q.x, q.y)
    return out


def spot(part, c, bake=False):
    """Where a corner lies"""
    if c[0] == "s":
        return [p for lp in part["P"][c[1]] for p in lp][c[2]] + (part["apart"] if bake else V((0, 0, 0)))
    Q = part["B" if bake else "P"]
    return Q[c[2]][c[3] % len(Q[0])]


def fit_sheets(a, uvs):
    """The far models of a plate have other corners: their places in the picture follow from how the plate was laid into it"""
    for pi, part in enumerate(a.low):
        if part.get("kind") != "sheet":
            continue
        got = [(p, uvs[(pi, "s", 0, i, 0)]) for i, p in enumerate(p for lp in part["flat"][0] for p in lp) if (pi, "s", 0, i, 0) in uvs]
        X = np.array([(x, y, 1.0) for (x, y), _ in got])
        fit, rest, _, _ = np.linalg.lstsq(X, np.array([uv for _, uv in got]), rcond=None)
        assert rest.max() < 1e-6, rest
        for lod in (1, 2):
            for i, (x, y) in enumerate(p for lp in part["flat"][lod] for p in lp):
                uvs[(pi, "s", lod, i, 0)] = tuple(np.array((x, y, 1.0)) @ fit)


def borrow(a, uvs):
    """Parts that only the far models have take the middle of the picture of the part they stand for"""
    for pi, part in enumerate(a.low):
        if not part["lodmin"]:
            continue
        di = next(i for i, p in enumerate(a.low) if p["tag"] == part["like"])
        isl = {}
        for k, uv in uvs.items():
            if k[0] == di:
                isl.setdefault(k[1:3], []).append(uv)
        area = lambda q: (max(u for u, _ in q) - min(u for u, _ in q)) * (max(v for _, v in q) - min(v for _, v in q))
        q = max(isl.values(), key=area)
        lo, hi = (min(u for u, _ in q), min(v for _, v in q)), (max(u for u, _ in q), max(v for _, v in q))
        mine = {}
        for c, p in {**chart(part), **cap_chart(part)}.items():
            mine.setdefault(c[:2], {})[c] = p
        for ch in mine.values():
            l2, h2 = [min(p[j] for p in ch.values()) for j in (0, 1)], [max(p[j] for p in ch.values()) for j in (0, 1)]
            swap = (h2[0] - l2[0] > h2[1] - l2[1]) != (hi[0] - lo[0] > hi[1] - lo[1])
            for c, p in ch.items():
                t = [0.2 + 0.6 * (p[j] - l2[j]) / max(h2[j] - l2[j], 1e-6) for j in (0, 1)]
                t = t[::-1] if swap else t
                uvs[(pi,) + c] = tuple(lo[j] + t[j] * (hi[j] - lo[j]) for j in (0, 1))


# while baking the pieces lie beside each other
APART = {"Body": V((0, 0, 0)), "Bar": V((0, 60, 0)), "Link": V((0, 90, 0))}


def model(a, name, pieces, lod, uv=None, nrm=None, glass=True, unit=1.0, bake=False):
    """Blender object from the light grids. uv, nrm: {corner: value} taken over from the nearest model; bake: laid out for the bake"""
    bm = bmesh.new()
    luv, key = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.int.new("key")
    keys, book = [], {}
    for pi, part in enumerate(a.low):
        if part["piece"] not in pieces or not part["lodmin"] <= lod <= part["lod"] or (part["glass"] and not glass):
            continue
        vs, ch = {}, {**chart(part), **cap_chart(part)}
        off = APART[part["piece"]] if bake else V((0, 0, 0))
        for f in faces_of(part, lod, bake):
            ring = []
            for c in f:
                p = spot(part, c, bake) + off
                at = tuple(round(x, 4) for x in p)                                                              # one vertex for the tip of a cone
                if at not in vs:
                    vs[at] = bm.verts.new((p.x * unit, -p.y * unit, p.z * unit))
                ring.append(vs[at])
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
                lp[luv].uv = uv[k] if uv else (ch[c][0] * part["d"] * 0.01, ch[c][1] * part["d"] * 0.01)
    angs = {pi: math.radians(p["ang"]) for pi, p in enumerate(a.low)}
    bm.normal_update()                                                                                 # new faces have none: no edge would be sharp, and plates with teeth would be filled wrongly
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


def rich(a, piece, bake=False):
    """The object with all details and shaders"""
    bm = a.high[piece].copy()
    lsp = bm.verts.layers.float_vector["sp"]
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(32):
            e.smooth = False
    if not bake:                                                                                       # everything back in its place
        for v in bm.verts:
            v.co -= v[lsp]
    me = bpy.data.meshes.new("Rich_" + piece)
    bm.to_mesh(me)
    bm.free()
    for m in a.mats:
        me.materials.append(shader(m))
    ob = bpy.data.objects.new("Rich_" + piece, me)
    if bake:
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
    print("[G84] %.1f %% of the covered texels are filled from beside them" % (100.0 * (bad & cover).sum() / cover.sum()))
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


def decode(c):
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4).astype(np.float32)


def encode(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055).astype(np.float32)


def shrink(arr, bad, k):
    """Average of k x k texels, the bad ones left out"""
    n = arr.shape[0] // k
    good = (~bad)[..., None].astype(np.float32)
    box = lambda x: x.reshape(n, k, n, k, -1).sum((1, 3))
    many = box(good)
    return box(arr * good) / np.maximum(many, 1), many[..., 0] == 0


def bake(a, tex, samples, folder, fine=2):
    """Lays out the light model, bakes the rich one onto it (`fine` times as large, for clean edges), writes the pictures. Returns uv and normal of every corner"""
    sc = bpy.context.scene
    low, keys, ids = model(a, "Low", PIECES, 0, glass=False, bake=True)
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
    fit_sheets(a, uvs)
    borrow(a, uvs)
    if tex:
        area = sum(p.area for p in me.polygons)
        q = np.array([d.uv[:] for d in lay]).reshape(-1, 3, 2)
        fill = np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])).sum() / 2 if q.shape[2] == 3 else np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])).sum() / 2
        print("[G84] light model %d tris, %.0f cm2, picture filled %.0f %%, about %.0f px/cm" % (len(me.polygons), area, fill * 100, tex * math.sqrt(fill / area)))
    if folder is None:
        bpy.data.objects.remove(low)
        return uvs, nrm
    full = [rich(a, p, True) for p in PIECES]
    print("[G84] rich model %d faces" % sum(len(o.data.polygons) for o in full))
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples = samples
    sc.world = sc.world or bpy.data.worlds.new("w")
    b = sc.render.bake
    b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance, b.margin = True, 0.33, 0.8, max(4, tex * fine // 170)
    im = {k: bpy.data.images.new("bake_" + k, tex * fine, tex * fine, float_buffer=k == "N") for k in ("BC", "R", "M", "N", "AO")}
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
        print("[G84] baked", k)
    os.makedirs(folder, exist_ok=True)
    bad = buried(low, full, tex * fine, 2 * fine)
    get = lambda k: read(im[k], tex * fine)
    nrm_, gone = shrink(get("N")[..., :3], bad, fine)
    v = nrm_ * 2 - 1
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-3)
    save_png("T_ChainSaw_BC", folder, encode(refill(shrink(decode(get("BC")[..., :3]), bad, fine)[0], gone)))
    save_png("T_ChainSaw_N", folder, refill(v * 0.5 + 0.5, gone), True)
    orm = np.stack([get(k)[..., 0] for k in ("AO", "R", "M")], axis=-1)
    save_png("T_ChainSaw_ORM", folder, refill(shrink(orm, bad, fine)[0], gone), True)
    for o in full + [low]:
        bpy.data.objects.remove(o)
    return uvs, nrm


def blur_mesh(lod, unit=1.0):
    """Closed band along the chain's path; u: 0 .. 26 once round in the way the chain runs, from above the drive wheel; v: 0 .. 1 left side, top, right side"""
    nose, rear = ((16, 5), (8, 3), (5, 2))[lod]
    L, A = NOSE - WHEEL, PI * PATH
    S = [0.0] + [L + A * i / nose for i in range(nose + 1)] + [2 * L + A + A * i / rear for i in range(rear + 1)]
    half, tall = 0.42, 0.90
    prof = ((-half, 0.0, 0.0), (-half, tall, 0.34), (half, tall, 0.66), (half, 0.0, 1.0))
    bm = bmesh.new()
    uv, rows = bm.loops.layers.uv.new("UVMap"), []
    for s in S:
        s_ = min(s, LOOP - 1e-6)
        p, _, o = chain_at(s_)
        rows.append([bm.verts.new((q.x * unit, -q.y * unit, q.z * unit)) for q in [p + o * h + V((0, y, 0)) for y, h, _ in prof]])
    for i in range(len(S) - 1):
        for k in range(3):
            f = [rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]]
            w = [(S[i], k), (S[i], k + 1), (S[i + 1], k + 1), (S[i + 1], k)]
            mid = sum((v.co for v in f), V((0, 0, 0))) / 4
            nrm = (f[1].co - f[0].co).cross(f[2].co - f[0].co)
            p, _, o = chain_at((S[i] + S[i + 1]) / 2)
            out = mid - V((p.x, 0, p.z)) * unit - V((o.x, 0, o.z)) * 0.5 * tall * unit
            if nrm.dot(out) < 0:
                f, w = f[::-1], w[::-1]
            g = bm.faces.new(f)
            g.smooth = True
            for lp, (s, j) in zip(g.loops, w):
                lp[uv].uv = (s / PITCH, prof[j][2])
    bmesh.ops.remove_doubles(bm, verts=[v for r in (rows[0], rows[-1]) for v in r], dist=1e-4 * unit)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.9:
            e.smooth = False
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Blur%d" % lod)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def blur_picture(folder, w=256, h=64):
    """Streaks of a running chain, one repeat = one piece of chain. R: how dense, G: how bright"""
    rng = np.random.default_rng(84)
    f = np.fft.fft2(rng.standard_normal((h, w)))
    y, x = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")

    def soft(ax, ay, beta):
        k = np.sqrt((x * ax) ** 2 + (y * ay) ** 2)
        k[0, 0] = 1
        g = np.real(np.fft.ifft2(f / k ** beta * (k > 0.4)))
        return (g - g.mean()) / g.std()
    v = (np.arange(h) + 0.5)[:, None] / h
    thin = np.clip(0.42 + 0.34 * soft(2.6, 0.30, 1.1), 0, 1)
    side = np.minimum(v, 1 - v) / 0.34                                                                   # 0 at the bar, 1 at the outer edge
    fade = np.clip(np.where(side < 1, 0.35 + 0.65 * side, 0.85), 0, 1) * np.clip(side * 6, 0, 1)
    u = (np.arange(w) + 0.5)[None, :] / w
    tooth = 0.72 + 0.28 * np.cos(2 * PI * (u - 0.4))                                                     # a hint of the teeth that pass
    lum = np.clip(0.45 + 0.30 * soft(3.0, 0.22, 0.8), 0, 1)
    save_png("T_ChainSaw_Blur", folder, np.stack([thin * fade * tooth, lum, np.zeros_like(lum)], axis=-1).astype(np.float32), True)


def lamp_uv(a):
    return {(pi,) + c: (0.5, 0.5) for pi, part in enumerate(a.low) if part["glass"] for c in {**chart(part), **cap_chart(part)}}


SLOT = {"Body": ("M_ChainSaw", "M_ChainSaw_Lamp"), "Bar": ("M_ChainSaw_Steel",), "Link": ("M_ChainSaw_Steel",), "Blur": ("M_ChainSaw_Blur",)}


def export(a, uvs, nrm, folder):
    os.makedirs(folder, exist_ok=True)
    slot = lambda n: bpy.data.materials.get(n) or bpy.data.materials.new(n)
    uvs = {**uvs, **lamp_uv(a)}
    for piece in PIECES + ("Blur",):
        counts = []
        for lod in range(3):
            name = "SM_ChainSaw" + ("" if piece == "Body" else "_" + piece) + ("_LOD%d" % lod if lod else "")
            if piece == "Blur":
                ob = blur_mesh(lod, 0.01)
            else:
                ob = model(a, name, (piece,), lod, uvs, nrm if lod else None, unit=0.01)[0]
                ob.data.attributes.remove(ob.data.attributes["key"])
            ob.name = ob.data.name = name
            for m in SLOT[piece]:
                ob.data.materials.append(slot(m))
            pick(ob)
            bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                     mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
            counts.append(tris(ob))
            if not lod:
                q = [v.co * 100 for v in ob.data.vertices]
                print("[G84] %s in Unreal: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (name, min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q)))
            bpy.data.objects.remove(ob)
        print("[G84] %s triangles %s" % (piece, counts))


# -- pictures ----------------------------------------------------------------------------------------------------------------


def baked_look(folder):
    m = bpy.data.materials.new("Baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = {}
    for k in ("BC", "N", "ORM"):
        tx[k] = nt.nodes.new("ShaderNodeTexImage")
        tx[k].image = bpy.data.images.load(os.path.join(folder, "T_ChainSaw_%s.png" % k), check_existing=False)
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


VIEWS = {"rear": ((-30, -24, 27), (16, 0, 1.5), 40), "left": ((30, -112, 14), (35, 0, 1.5), 45), "front": ((98, -66, 36), (36, 0, 2), 50), "right": ((30, 112, 14), (35, 0, 1.5), 45), "top": ((22, -2, 105), (35, 0, 3), 45),
         "motor": ((2, -36, 13), (15.5, -3, 0.5), 48), "cover": ((12, 44, 16), (20.5, 4, 0), 48), "nose": ((86, -20, 15), (66, 0, 0), 50), "below": ((0, -50, -40), (20, 0, -2), 45), "chain": ((60, -12, 13), (52, 0, 3.4), 60),
         "guard": ((46, 26, 26), (26, 0, 5), 45), "tip": ((90, 10, 6), (73, 0, 0), 55), "spikes": ((46, 16, 7), (31.5, 1, 0), 50)}


def stage(a, folder, show_rich, uvs=None, nrm=None, lod=0):
    """The whole saw: body, bar, 26 pieces of chain"""
    objs = []
    if show_rich:
        objs = [rich(a, p) for p in PIECES]
    else:
        m = baked_look(folder)
        for p in PIECES:
            objs.append(model(a, "Show_" + p, (p,), lod, {**uvs, **lamp_uv(a)}, nrm if lod else None, glass=False)[0])
            objs[-1].data.materials.append(m)
    piece = objs[-1]
    for i in range(LINKS):
        ob = piece if not i else bpy.data.objects.new("Link%d" % i, piece.data)
        if i:
            bpy.context.scene.collection.objects.link(ob)
        p, d, o = chain_at((i + 0.35) * PITCH)
        ob.matrix_world = Matrix(((d.x, 0, o.x, p.x), (0, 1, 0, 0), (d.z, 0, o.z, p.z), (0, 0, 0, 1)))
    lamps = model(a, "Lamps", ("Body",), min(lod, 1), {**uvs, **lamp_uv(a)} if uvs else None)[0]
    lamps.data.materials.append(plain_look("g0", "#FFFFFF"))
    lamps.data.materials.append(plain_look("lamp", "#0C2A10"))
    b = next(x for x in bpy.data.materials["lamp"].node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = lin("#58FF6A"), 0.9
    bm = bmesh.new()
    bm.from_mesh(lamps.data)
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.material_index == 0], context="FACES")
    bm.to_mesh(lamps.data)
    bm.free()
    return objs + [lamps]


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
        print("[G84] picture", sc.render.filepath)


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
    """The picture for the hot bar in the manner of its neighbours: strong light, rich colour, dark outline, clear at 50 px. Mirrored, so that the bar's nose is on the right"""
    sc = bpy.context.scene
    stage(a, None, True)
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising, sc.render.film_transparent = 96, True, True
    sc.view_settings.view_transform = "Standard"
    n = size * 4                                                                                         # drawn four times as large
    sc.render.resolution_x = sc.render.resolution_y = n
    light(sc, 4.2, 0.95)
    c = camera(sc, (124, -132, 70), (36, 0, 2), 70)
    c.rotation_euler.rotate_axis("Z", math.radians(-28))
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
    print("[G84] icon", path)


def main(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    draft = "draft" in args
    folder = os.path.join(PREVIEW, "Draft") if draft else os.path.join(OUT, "Textures")
    a = build()
    views = next((x[5:].split(",") for x in args if x.startswith("look=")), [])
    if "bake" in args:
        uvs, nrm = bake(a, 1024 if draft else 2048, 6 if draft else 14, folder)
        blur_picture(folder)
    elif "icon" not in args and "rich" not in args:
        uvs, nrm = bake(a, 2048, 0, None)
    else:
        uvs = nrm = None
    if "count" in args:
        for part in build_order:
            b = Machine()
            part(b)
            row = [sum(len(f) - 2 for q in b.low if q["lodmin"] <= lod <= q["lod"] and (chart(q) or True) for f in faces_of(q, lod)) for lod in range(3)]
            print("[G84] %-12s %s" % (part.__name__, row))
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
