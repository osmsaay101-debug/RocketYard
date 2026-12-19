"""
Dorm island (G-28): the loose props on the smugglers' pier: mooring bollard, rope coil, tyre fender, crab traps,
fish crates and a heaped fishing net.

  blender --background --factory-startup --python Tools/Blender/build_dorm_pier_props_g28.py -- [--tex=512] [names...]

Without names every asset is built. Names may leave out "SM_Dorm_Pier_" (Bollard, NetHeap).
Built on dorm_detail_kit.py; the general shapes (turned parts, shells, plates, frames) come from build_dorm_gym_g27.py.
New here: ropes with laid strands in the shader, cords and ropes that come to rest on whatever lies below them, a net
pattern, fish skin and algae that grow up from the water.
"""
import math
import os
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import STYLES, Asset, lin, shoot, style
from build_dorm_gym_g27 import PI, Path, X, Y, Z, around, at, dens, frame, gusset, hard, loft, move, plate, rotm, shell, smooth_pts, turn, weld_ring, zone

# -- styles ------------------------------------------------------------------------------------------------------
# lay: metres for one full turn of the three strands | net: mesh size | skin: dark tone of a fish back | crush: pieces per metre of broken ice | algae: (z all green, z clean)
style("rope_moor", like="rope", a="#A5916C", b="#7E6C4D", lay=0.125, deep=0.0055, streaks=0.15, dust=0.35)
style("rope_coil", like="rope", a="#9C8A68", b="#73644A", lay=0.105, deep=0.0060, streaks=0.15, dust=0.35)
style("rope_wet", like="rope", a="#857351", b="#5E5039", lay=0.075, deep=0.0035, streaks=0.2, dust=0.0, rough=0.75, algae=(-1.0, -0.45))
style("rope_thin", like="rope", a="#A5916C", b="#7E6C4D", lay=0.045, deep=0.0020, streaks=0.1)
style("line_blue", like="rope", a="#5C83A3", b="#46677F", under="#9DB4C2", lay=0.040, deep=0.0018, streaks=0.1, dust=0.3, rough=0.75)
style("line_orange", like="rope", a="#B9724A", b="#8F5535", under="#D3A382", lay=0.045, deep=0.0020, streaks=0.1, dust=0.1)
style("twine", like="rope", a="#C0AE88", b="#978460", bump=0.15, streaks=0.0)
style("iron_moor", like="iron_cast", a="#3E3C3B", b="#2C2A29", under="#77726C", wear=0.6, rust=0.52, bump=0.35, streaks=0.8)
style("iron_base", like="iron_cast", a="#4A4340", b="#332E2B", under="#77726C", wear=0.5, rust=0.66, bump=0.3)
style("tyre", like="rubber", a="#38383A", b="#262627", under="#66625C", wear=0.5, rough=0.6, bump=0.2, dust=0.0, streaks=0.35, algae=(-1.02, -0.72), sipes=True)
style("barnacle", kind="plain", a="#BDB6A3", b="#8F8875", under="#DAD4C4", wear=0.3, rough=0.9, bump=0.5, dust=0.0, streaks=0.0)
style("weed_wet", kind="plain", a="#4C5C22", b="#2F3C16", under="#6F7C35", wear=0.1, rough=0.35, bump=0.2, dust=0.0, streaks=0.0)
style("mesh_green", kind="plain", a="#57806A", b="#3F6350", under="#7B5236", wear=0.12, rust=0.30, rough=0.6, dust=0.2, streaks=0.2)
style("rod_rust", like="steel_rusty", a="#74503A", b="#8A5630", rust=0.7)
style("hoop_wood", like="wood_weathered", a="#94805F", b="#665440", under="#B9A27C", wear=0.5)
style("slat_wood", like="wood_weathered", a="#857765", b="#5D5144", under="#AD9C82", wear=0.55, bump=0.7)
style("net_tar", like="rope", a="#6B4A30", b="#4A3222", under="#8C6A4A", bump=0.15, streaks=0.0)
style("float_red", like="plastic_orange", a="#C4714E", b="#A55A3E", under="#DDB49C", wear=0.6, rough=0.7, bump=0.25)
style("float_white", like="plastic_white", a="#CFC9B8", b="#ABA491", wear=0.5, rough=0.7, bump=0.25)
style("crate_wood", like="wood_pale", a="#A58C64", b="#76603F", under="#C7AE80", wear=0.5, bump=0.7, streaks=0.4)
style("crate_wet", like="wood_weathered", a="#7B664A", b="#4F3F2C", under="#A08862", wear=0.45, bump=0.7, rough=0.7)
style("tin_blue", like="paint_blue", a="#6F93A8", b="#527388", under="#8B8E8C", wear=0.75, rust=0.42, rough=0.5)
style("ice", kind="plain", a="#D9E6EA", b="#B4CBD4", under="#F2F8FA", wear=0.2, rough=0.22, bump=0.2, dust=0.0, streaks=0.0, grime=0.25, crush=70.0)
style("ice_lump", like="ice", a="#E4EEF0", b="#A9C4CE", crush=45.0)
style("melt", kind="plain", a="#4E6468", b="#3E5256", wear=0.0, rough=0.06, bump=0.04, dust=0.0, streaks=0.0, grime=0.15)
style("fish_fresh", kind="plain", a="#A9B7BB", b="#8599A0", under="#D9E1E2", wear=0.1, rough=0.22, bump=0.05, dust=0.0, streaks=0.0, grime=0.35, skin="#23343B")
style("fish_red", like="fish_fresh", a="#C98470", b="#A9604F", under="#E5BBAA", skin="#6E2A20")
style("fin", kind="plain", a="#6E7F84", b="#4E5D62", under="#98A6A9", wear=0.1, rough=0.3, bump=0.2, dust=0.0, streaks=0.0)
style("fin_red", like="fin", a="#A85A48", b="#86402F", under="#C98B7B")
style("eye", kind="plain", a="#101314", b="#0B0D0E", wear=0.0, rough=0.08, bump=0.01, dust=0.0, streaks=0.0, grime=0.0)
style("eye_rim", kind="plain", a="#D8CFA0", b="#B9AE7C", wear=0.0, rough=0.2, bump=0.01, dust=0.0, streaks=0.0, grime=0.1)
style("cloth_wet", like="cloth_canvas", a="#8C6A5E", b="#64483F", under="#96766A", wear=0.1, rough=0.42, bump=0.5, dust=0.1)
style("net_heap", kind="plain", a="#5F8880", b="#466B62", under="#8FADA4", wear=0.3, rough=0.85, bump=0.1, streaks=0.0, dust=0.3, grime=0.7, net=0.042)
style("net_cord", kind="plain", a="#739A90", b="#54796F", under="#9DBBB1", wear=0.3, rough=0.85, bump=0.15, streaks=0.0, dust=0.25, grime=0.3)
style("cork_old", like="cork", a="#9C8260", b="#6F5A40", under="#B8A07C")
style("stave", like="wood_weathered", a="#7A5F42", b="#4E3A28", under="#A08460", wear=0.5, bump=0.7)
for _s in STYLES.values():
    _s.setdefault("under", _s["a"])


# -- shader extras -------------------------------------------------------------------------------------------------
def _extras(m, s):
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")

    def n(t, ins=None, out=0, **props):
        x = nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x.outputs[out]

    def M(op, p, q=0.0):
        return n("ShaderNodeMath", {0: p, 1: q}, operation=op)

    def ramp(v, lo, hi, top=1.0):
        return n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Max": top})

    def blot(vec, scale, detail=6.0):
        return n("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail})

    def split(v):
        x = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(v, x.inputs[0])
        return x.outputs

    def tint(f, colour):
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type = "RGBA"
        cols = [i for i in x.inputs if i.type == "RGBA"]
        nt.links.new(f, x.inputs[0])
        nt.links.new(bs.inputs["Base Color"].links[0].from_socket, cols[0])
        cols[1].default_value = lin(colour)
        nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), bs.inputs["Base Color"])

    def relief(h, dist):
        nt.links.new(n("ShaderNodeBump", {"Strength": 1.0, "Distance": dist, "Height": h, "Normal": bs.inputs["Normal"].links[0].from_socket}), bs.inputs["Normal"])

    pos = n("ShaderNodeNewGeometry")
    px, py, pz = split(n("ShaderNodeAttribute", attribute_name="pc", out=1))
    if "lay" in s:  # three strands, each made of yarns that run the other way
        turns = M("MULTIPLY", px, 2 * PI / s["lay"])
        ang = M("SUBTRACT", M("ARCTAN2", pz, py), turns)
        strand = M("ABSOLUTE", M("COSINE", M("MULTIPLY", ang, 1.5)))
        yarn = M("ADD", M("MULTIPLY", M("SINE", M("ADD", M("MULTIPLY", ang, 9.0), M("MULTIPLY", turns, 14.0))), 0.5), 0.5)
        fuzz = blot(pos, 260.0, 3.0)
        tint(M("MULTIPLY", ramp(strand, 0.62, 0.05, 0.72), ramp(fuzz, 0.15, 0.55)), "#2F2418")
        tint(M("MULTIPLY", ramp(yarn, 0.55, 0.0, 0.55), ramp(fuzz, 0.35, 0.6)), "#3F3122")
        relief(M("ADD", M("POWER", strand, 0.6), M("ADD", M("MULTIPLY", yarn, 0.10), M("MULTIPLY", fuzz, 0.12))), s["deep"])
    if "net" in s:  # two layers of knotted net over the dark inside of the heap
        wx, wy = (M("MULTIPLY", M("SUBTRACT", q, 0.5), 0.05) for q in (blot(pos, 9.0), blot(n("ShaderNodeVectorMath", {0: pos, 1: (7, 3, 5)}, operation="ADD"), 9.0)))
        u, v = M("ADD", px, wx), M("ADD", py, wy)
        tops = []
        for k, (size, shift) in enumerate(((1.0, 0.0), (0.83, 0.37))):
            c = PI / (s["net"] * size)
            lines = [M("ABSOLUTE", M("SINE", M("ADD", M("MULTIPLY", M(op, u, M("MULTIPLY", v, 1.35)), c), shift + k))) for op in ("ADD", "SUBTRACT")]
            knot = ramp(M("MAXIMUM", *lines), 0.42, 0.30)
            tops.append(M("MAXIMUM", ramp(M("MINIMUM", *lines), 0.34, 0.20), knot))
        lie = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(M("MULTIPLY", px, 4.0), lie.inputs[0])
        nt.links.new(M("MULTIPLY", py, 26.0), lie.inputs[1])
        crease = ramp(blot(lie.outputs[0], 1.0, 3.0), 0.36, 0.58)
        gap = M("SUBTRACT", 1.0, M("MAXIMUM", tops[0], M("MULTIPLY", tops[1], 0.55)))
        tint(M("MULTIPLY", gap, 0.90), "#0F1714")
        tint(M("MULTIPLY", M("SUBTRACT", 1.0, crease), 0.72), "#121A17")
        relief(M("ADD", M("ADD", tops[0], M("MULTIPLY", tops[1], 0.4)), M("MULTIPLY", crease, 3.2)), 0.006)
    if "skin" in s:  # px 0 nose .. 1 tail, py -1 belly .. 1 back
        dark = s["skin"]
        wob = M("MULTIPLY", M("SUBTRACT", blot(pos, 60.0), 0.5), 0.5)
        h = M("ADD", py, wob)
        bars = M("ADD", M("MULTIPLY", M("SINE", M("ADD", M("MULTIPLY", px, 62.0), M("MULTIPLY", wob, 5.0))), 0.5), 0.5)
        tint(ramp(h, -0.05, -0.65, 0.85), "#E9ECE6")
        tint(ramp(h, 0.10, 0.80, 0.92), dark)
        tint(M("MULTIPLY", ramp(bars, 0.55, 0.75, 0.75), M("MULTIPLY", ramp(h, 0.0, 0.25), ramp(px, 0.28, 0.34))), dark)
        gill = M("ABSOLUTE", M("SUBTRACT", M("ADD", px, M("MULTIPLY", M("MULTIPLY", py, py), 0.035)), 0.265))
        tint(ramp(gill, 0.010, 0.003, 0.85), "#3B2320")
        mouth = M("ADD", M("ABSOLUTE", M("SUBTRACT", M("ADD", py, M("MULTIPLY", px, 5.0)), 0.05)), ramp(px, 0.050, 0.060))
        tint(ramp(mouth, 0.16, 0.06, 0.9), "#2A1B19")
        tint(M("MULTIPLY", ramp(blot(pos, 170.0, 2.0), 0.60, 0.66, 0.7), ramp(h, -0.35, 0.15)), dark)
        tint(M("MULTIPLY", ramp(M("ABSOLUTE", M("SUBTRACT", py, 0.12)), 0.07, 0.02, 0.5), ramp(px, 0.27, 0.30)), "#D9C98A" if dark == "#23343B" else "#F0C9B0")
        relief(M("SUBTRACT", 1.0, n("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 260.0})), 0.0007)
    if "crush" in s:
        at_ = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeVectorMath", {0: n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 40.0}, out=1), 1: (0.012, 0.012, 0.012)}, operation="MULTIPLY")}, operation="ADD")
        v = nt.nodes.new("ShaderNodeTexVoronoi")
        nt.links.new(at_, v.inputs["Vector"])
        v.inputs["Scale"].default_value = s["crush"]
        rim = nt.nodes.new("ShaderNodeTexVoronoi")
        rim.feature = "DISTANCE_TO_EDGE"
        nt.links.new(at_, rim.inputs["Vector"])
        rim.inputs["Scale"].default_value = s["crush"]
        tone, slope = split(v.outputs["Color"])[:2]
        tint(ramp(tone, 0.35, 1.0, 0.65), "#86A7B4")
        tint(ramp(slope, 0.55, 1.0, 0.8), "#F4FAFB")
        tint(ramp(rim.outputs["Distance"], 0.10, 0.0, 0.75), "#587684")
        relief(M("ADD", M("MULTIPLY", tone, 0.8), ramp(rim.outputs["Distance"], 0.0, 0.22)), 0.008)
    if "sipes" in s:  # tyre at z = -0.75: fine cuts across the tread, ribs on the side wall
        x, y, z = split(pos)
        z = M("ADD", z, 0.75)
        ang = M("ARCTAN2", z, x)
        rad = M("SQRT", M("ADD", M("MULTIPLY", x, x), M("MULTIPLY", z, z)))
        cut = M("ABSOLUTE", M("SINE", M("ADD", M("MULTIPLY", ang, 66.0), M("MULTIPLY", M("SINE", M("MULTIPLY", y, 180.0)), 0.9))))
        cut = M("MULTIPLY", ramp(cut, 0.30, 0.12), ramp(rad, 0.2935, 0.2950))
        rib = M("ABSOLUTE", M("SINE", M("MULTIPLY", ang, 150.0)))
        rib = M("MULTIPLY", ramp(rib, 0.2, 0.8), M("MULTIPLY", ramp(rad, 0.247, 0.249), ramp(rad, 0.268, 0.266)))
        tint(M("MULTIPLY", cut, 0.8), "#0C0C0C")
        relief(M("SUBTRACT", M("MULTIPLY", rib, 0.35), cut), 0.003)
    if "algae" in s:
        lo, hi = s["algae"]
        z = M("ADD", split(pos)[2], M("MULTIPLY", M("SUBTRACT", blot(pos, 14.0, 8.0), 0.5), (hi - lo) * 1.5))
        f = M("MULTIPLY", ramp(z, hi, lo), ramp(blot(pos, 45.0), 0.30, 0.55))
        tint(M("MULTIPLY", f, 0.9), "#46561F")
        tint(M("MULTIPLY", f, ramp(blot(pos, 80.0), 0.5, 0.7, 0.8)), "#6F8232")
        nt.links.new(M("SUBTRACT", bs.inputs["Roughness"].links[0].from_socket, M("MULTIPLY", f, 0.22)), bs.inputs["Roughness"])


_before = kit._material  # the gym version: zones, pits, weave


def _material(name):
    new = name not in bpy.data.materials
    m = _before(name)
    if new and any(k in STYLES[name] for k in ("lay", "net", "skin", "crush", "algae", "sipes")):
        _extras(m, STYLES[name])
    return m


kit._material = _material


# -- helpers -------------------------------------------------------------------------------------------------------
class _NoShift:
    """Keeps local coordinates where they are but still gives every part its own tone."""
    def __init__(self, r):
        self.r = r

    def uniform(self, *_):
        return 0.0

    def random(self):
        return self.r.random()


@contextmanager
def local(a):
    r, a.rng = a.rng, _NoShift(a.rng)
    try:
        yield
    finally:
        a.rng = r


def rope(a, pts, r, mat, step=0.03, segs=7, lobes=0.0):
    """Laid rope through pts. lobes > 0 gives the strands real relief (then keep step below a seventh of the lay)."""
    w, up, t, rings, co = Path(pts), None, bmesh.new(), [], {}
    n, lay = max(2, round(w.len / step)), STYLES[mat]["lay"]
    for i in range(n + 1):
        s = w.len * i / n
        d = w.along(s, step * 0.5)
        up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
        side, c, ring = d.cross(up), w.on(s), []
        for k in range(segs):
            g = 2 * PI * k / segs
            q, rr = (g + 2 * PI * s / lay, r * (1 + lobes * math.cos(3 * g))) if lobes else (g, r)
            v = t.verts.new(c + (up * math.cos(q) + side * math.sin(q)) * rr)
            co[v] = (s, math.cos(q) * r, math.sin(q) * r)
            ring.append(v)
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(segs):
            t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
    t.faces.new(rings[0])
    t.faces.new(rings[-1])
    with local(a):
        a.add(t, mat, pc=lambda v: co[v])


def whip(a, p, d, r, fray=6, turns=3):
    """The end of a rope: wound with twine, behind that the yarns come apart. d: direction out of the rope."""
    F, w = around(d, p), r * 0.36
    prof = [(r * 0.95, 0.0)] + [(r * (1.16 if k % 2 else 1.02), w * (k + 1) / 2) for k in range(2 * turns)] + [(r * 0.95, w * (turns + 0.5))]
    with at(a, F @ move(0, 0, -w * turns - r)):
        a.lathe(prof, (0, 0, 0), "twine", segs=8)
    runs = []
    for _ in range(fray):
        g, o, ln = a.rng.uniform(0, 2 * PI), a.rng.uniform(0.3, 0.85) * r, a.rng.uniform(1.0, 2.2) * r
        e = Vector((math.cos(g), math.sin(g), 0))
        runs.append([F @ (e * o - Z * r * 0.2), F @ (e * o * 1.3 + Z * ln * 0.6), F @ (e * o * a.rng.uniform(1.4, 2.1) + Z * ln)])
    if 0.0 < p[2] < 0.1:  # the deck is hard
        for q in (q for R in runs for q in R):
            q.z = max(q.z, r * 0.16)
    cords(a, runs, r * 0.16, "twine")


def cords(a, runs, r, mat, sides=3):
    """Many thin cords as one part, without end caps."""
    t, co = bmesh.new(), {}
    for P in runs:
        P = [Vector(p) for p in P]
        rings, up, run = [], None, a.rng.uniform(0, 9)
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            s, ring = d.cross(up), []
            run += (p - P[i - 1]).length if i else 0.0
            for k in range(sides):
                q = 2 * PI * k / sides
                v = t.verts.new(p + (up * math.cos(q) + s * math.sin(q)) * r)
                co[v] = (run, math.cos(q) * r, math.sin(q) * r)
                ring.append(v)
            rings.append(ring)
        for A, B in zip(rings, rings[1:]):
            for k in range(sides):
                t.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k])).smooth = True
    a.add(t, mat, pc=lambda v: co[v])


def rest(a, pts, r, step=0.02, stiff=8, on=None):
    """Lays a line of radius r on everything built so far: pts give x, y (and the order); returns points with the height.
    The line spans small gaps and passes over itself. r may be a function of the running length; on: another surface."""
    tree, w = on or BVHTree.FromBMesh(a.bm), Path(pts)
    n = max(2, round(w.len / step))
    P, low = [w.on(w.len * i / n) for i in range(n + 1)], []
    for i, p in enumerate(P):
        rr, z = r(w.len * i / n) if callable(r) else r, 0.0
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            hit = tree.ray_cast(Vector((p.x + dx * rr * 0.8, p.y + dy * rr * 0.8, 3.0)), -Z)[0]
            if hit:
                z = max(z, hit.z - (rr * 0.4 if dx or dy else 0.0))
        z += rr
        for j in range(0, i - int(6 * rr / step) - 2):
            d = math.hypot(P[j].x - p.x, P[j].y - p.y)
            if d < 2 * rr:
                over = low[j] + math.sqrt(4 * rr * rr - d * d)
                z = over if over > z > low[j] - 2 * rr else z
        low.append(z)
    h = low[:]
    for _ in range(stiff):
        h = [max(low[i], (h[max(i - 1, 0)] + h[min(i + 1, n)]) * 0.5) for i in range(n + 1)]
    return [Vector((p.x, p.y, z)) for p, z in zip(P, h)]


def nail(a, loc, nrm=(0, 0, 1), r=0.0045, mat="steel_rusty"):
    a.lathe([(r, -0.001), (r * 0.9, r * 0.35), (0, r * 0.5)], loc, mat, rot=around(nrm), segs=6)


def ring_solid(a, prof, segs, mat, crease=0.5):
    """Like a lathe, for a closed section (tyre): no open seam."""
    t = bmesh.new()
    R = [[t.verts.new((rr * math.cos(2 * PI * k / segs), rr * math.sin(2 * PI * k / segs), z)) for k in range(segs)] for rr, z in prof]
    for i in range(len(R)):
        A, B = R[i], R[(i + 1) % len(R)]
        for k in range(segs):
            t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
    with hard(a, crease):
        a.add(t, mat)


# -- 1. bollard ----------------------------------------------------------------------------------------------------
def Bollard():
    a = Asset("SM_Dorm_Pier_Bollard", seed=4)
    gull = dict(col="#CFCBBB", rough=0.9, metal=0.0, k=0.8)
    style("iron_moor", zones=[zone((0.035, -0.022, 0.54), (0.017, 0.027, 0.04), gull, n=60.0), zone((0.045, -0.034, 0.54), (0.028, 0.010, 0.04), gull, n=60.0), zone((0.018, 0.004, 0.54), (0.009, 0.011, 0.04), gull, n=60.0),
                              zone((0, 0, 0.30), (0.2, 0.2, 0.09), dict(col="#6E6A66", rough=0.35, metal=0.8, k=0.55))])
    h = 0.016
    a.box((0.30, 0.30, h), (0, 0, h / 2), "iron_base", bevel=0.003)
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        p = Vector((sx * 0.118, sy * 0.118, h))
        a.cyl(0.023, 0.005, p + Z * 0.0022, "steel_rusty", segs=14, bevel=0.001)
        if i == 2:  # one was lost: a bent spike instead
            a.tube(smooth_pts([p + Z * -0.002, p + Z * 0.022, p + Vector((0.008, 0.004, 0.036)), p + Vector((0.030, 0.012, 0.041))], 3), 0.0065, "steel_rusty", segs=6)
        else:
            a.cyl(0.0165, 0.013, p + Z * 0.011, "rod_rust", rot=(0, 0, 0.3 + i), segs=6, bevel=0.0015)
            a.cyl(0.0085, 0.010, p + Z * 0.021, "steel_rusty", segs=8, bevel=0.001)
    turn(a, [(0.112, h - 0.001), (0.112, h + 0.010), (0.106, h + 0.016), (0.090, 0.044), (0.080, 0.062), (0.075, 0.09), (0.072, 0.14), (0.070, 0.25), (0.071, 0.35), (0.076, 0.385), (0.090, 0.412),
             (0.108, 0.430), (0.117, 0.446), (0.119, 0.463), (0.114, 0.484), (0.100, 0.508), (0.075, 0.529), (0.040, 0.543), (0.0, 0.548)], (0, 0, 0), "iron_moor", segs=26)
    for d in (X, Y, -X, -Y):
        gusset(a, d * 0.066 + Z * (h - 0.001), d, Z, 0.072, 0.082, "iron_moor", 0.013)
    weld_ring(a, (0, 0, h + 0.002), Z, 0.113, 0.0045, 22)
    # the pin that keeps the rope from riding up
    a.cyl(0.0125, 0.262, (0, 0, 0.378), "rod_rust", rot=(PI / 2, 0, 0.5), segs=10, bevel=0.002)
    # rope: a tucked end at the top, five turns down, a riding turn over them, then off to the deck
    r = 0.0165
    R, R2 = 0.0715 + r, 0.0715 + 2.75 * r

    def pt(g, rr, z):
        return Vector((rr * math.cos(g), rr * math.sin(g), z))
    P = [pt(-0.95, R + 0.066, 0.352), pt(-0.62, R + 0.026, 0.350)]
    for k in range(51):
        g = 2 * PI * k / 10
        P.append(pt(g, R + 0.0015 * math.sin(3.1 * g), 0.338 - 0.0345 * g / (2 * PI) + 0.004 * math.sin(1.7 * g + 1)))
    g0, z0 = 10 * PI, P[-1].z
    for k in range(1, 15):  # back up and round over the other turns, then down
        u = k / 14
        P.append(pt(g0 + u * 1.45 * 2 * PI, R + (R2 - R) * min(1, u * 5.0), z0 + 0.125 * math.sin(PI * min(1, u * 1.04)) ** 0.8 + 0.004))
    g = math.atan2(P[-1].y, P[-1].x)
    body = smooth_pts(P + [pt(g + 0.45, 0.150, 0.105), pt(g + 0.80, 0.190, 0.048)], 3)
    last = body[-1]
    lie = rest(a, smooth_pts([last, pt(g + 1.05, 0.235, 0), pt(g + 1.25, 0.31, 0), pt(g + 1.18, 0.40, 0), pt(g + 1.34, 0.47, 0), pt(g + 1.52, 0.455, 0)], 5), r, stiff=3)
    lie = [Vector((p.x, p.y, max(p.z, last.z * (1 - i / 5) ** 2 if i < 5 else 0))) for i, p in enumerate(lie)]
    rope(a, body[:-1] + lie, r, "rope_moor", step=0.0185, segs=9, lobes=0.085)
    whip(a, lie[-1], lie[-1] - lie[-3], r)
    whip(a, P[0], P[0] - P[1], r, fray=5)
    return a, dict(cam=(0.75, -1.0, 0.85)), [("eye", (0, 0, 0.30), 0.34, (-0.8, -0.9, 0.95))]


# -- 2. rope coil --------------------------------------------------------------------------------------------------
def RopeCoil():
    a = Asset("SM_Dorm_Pier_RopeCoil", seed=9)
    r, P = 0.0215, []

    def lay(r0, r1, turns, z, g0, cx=0.0, cy=0.0, wob=0.006, dz=0.004):
        n = int(turns * 14)
        for k in range(n):
            u = k / n
            g = g0 + 2 * PI * turns * u
            rr = r0 + (r1 - r0) * u + wob * noise.noise(Vector((math.cos(g) * 1.3, math.sin(g) * 1.3, turns * u * 0.8 + z * 40)))
            P.append(Vector((cx + rr * math.cos(g), cy + rr * math.sin(g) * 0.96, z + dz * math.sin(2.3 * g + z * 90))))
        return g0 + 2 * PI * turns
    g = lay(0.372, 0.172, 4.45, r, 0.2, wob=0.004, dz=0.0)
    g = lay(0.186, 0.338, 3.55, r + 0.037, g + 0.25, 0.006, 0.0, wob=0.010)
    g = lay(0.322, 0.232, 2.35, r + 0.074, g + 0.3, -0.012, 0.010, wob=0.030, dz=0.006)
    tail = [Vector((0.45, -0.335, r)), Vector((0.36, -0.27, r)), Vector((0.345, -0.16, r)), Vector((0.377, -0.02, r))]
    body = smooth_pts(tail + P, 3)
    rope(a, body, r, "rope_coil", step=0.050, segs=6)
    whip(a, body[0], body[0] - body[2], r, fray=9)
    # the upper end falls across the coil into its middle
    e, d = P[-1], (P[-1] - P[-2]).normalized()
    i = Vector((-e.x, -e.y, 0)).normalized()
    q = rest(a, smooth_pts([e, e + d * 0.08 + i * 0.015, e + d * 0.15 + i * 0.065, e + d * 0.165 + i * 0.14, e + d * 0.11 + i * 0.22, i * 0.06 - d * 0.02, i * 0.10 - d * 0.10], 6), r, stiff=3)
    q[0] = e
    rope(a, q, r, "rope_coil", step=0.035, segs=7)
    whip(a, q[-1], q[-1] - q[-3], r, fray=6)
    # binding that holds the turns together
    for g in (2.4, 5.2):
        c, s = math.cos(g), math.sin(g)
        pts = [(0.152, 0.02), (0.160, 0.062), (0.19, 0.098), (0.25, 0.121), (0.31, 0.117), (0.355, 0.085), (0.392, 0.048), (0.398, 0.018), (0.37, 0.004), (0.17, 0.004)]
        for k in (-0.5, 0.5):
            a.tube([(c * x - s * 0.011 * k * (1 + z * 4), s * x * 0.97 + c * 0.011 * k * (1 + z * 4), z) for x, z in pts], 0.0042, "twine", segs=4, closed=True, smooth_path=2)
        k = Vector((c * 0.335, s * 0.335 * 0.97, 0.114))  # reef knot and its two ends
        a.tube([k + Vector(v) * 0.0085 for v in ((-1.2, 0, 0), (-0.4, 0.9, 0.5), (0.6, 0.5, 0), (1.2, -0.3, 0.2), (0.4, -0.9, 0.6), (-0.6, -0.5, 0.2))], 0.0042, "twine", segs=5, closed=True, smooth_path=2)
        for e in (-1, 1):
            a.tube([k, k + Vector((e * 0.018, 0.010, 0.006)), k + Vector((e * 0.036, 0.018 * e, -0.002))], 0.0036, "twine", segs=4, smooth_path=2)
    # thin blue line thrown over it
    ctl = [(-0.44, -0.20), (-0.36, -0.22), (-0.26, -0.10), (-0.10, 0.02), (0.02, 0.20), (-0.08, 0.33), (-0.25, 0.26), (-0.24, 0.08), (-0.06, -0.10), (0.14, -0.14), (0.30, -0.02), (0.28, 0.17),
           (0.12, 0.22), (-0.02, 0.10), (-0.06, -0.12), (0.02, -0.30), (0.18, -0.34), (0.24, -0.24), (0.10, -0.16), (-0.12, -0.24), (-0.22, -0.37), (-0.12, -0.44), (0.02, -0.43)]
    rb = 0.0065
    q = rest(a, smooth_pts([(x, y, 0) for x, y in ctl], 6), rb, step=0.020, stiff=5)
    rope(a, q, rb, "line_blue", step=0.027, segs=5)
    whip(a, q[0], q[0] - q[2], rb, fray=5)
    whip(a, q[-1], q[-1] - q[-3], rb, fray=5)
    return a, dict(cam=(0.55, -1.0, 1.05)), [("near", (0.0, -0.12, 0.06), 0.28, (0.3, -0.8, 0.8))]


# -- 3. tyre fender ------------------------------------------------------------------------------------------------
def TyreFender():
    a = Asset("SM_Dorm_Pier_TyreFender", seed=5)
    style("iron_cleat", like="iron_base", dust=0.15, rust=0.5)
    cz, y0, w = -0.75, 0.030, 0.185
    side = [(0.179, 0.036), (0.181, 0.026), (0.196, 0.0135), (0.204, 0.0125), (0.206, 0.0085), (0.240, 0.0), (0.2445, 0.0026), (0.248, 0.0026), (0.268, 0.008), (0.2705, 0.0115), (0.283, 0.020)]
    tread = []
    for c in (0.058, 0.0925, 0.127):
        tread += [(0.2975, c - 0.0045), (0.2895, c - 0.003), (0.2895, c + 0.003), (0.2975, c + 0.0045)]
    inner = [(0.176, w - 0.046), (0.184, w - 0.054), (0.225, w - 0.022), (0.280, w - 0.040), (0.280, 0.040), (0.225, 0.022), (0.184, 0.054), (0.176, 0.046)]
    prof = side + [(0.2955, 0.034)] + tread + [(0.2955, w - 0.034)] + [(rr, w - z) for rr, z in side[::-1]] + inner
    F = frame(Y, Z, (0, y0, cz))
    with at(a, F):
        ring_solid(a, prof, 36, "tyre", 0.55)
        for k in range(38):  # shoulder blocks, some worn away
            for s in (0, 1):
                g = 2 * PI * (k + 0.5 * s) / 38
                if a.rng.random() < 0.06:
                    continue
                t = bmesh.new()
                q = [(0.2985, 0.047), (0.2975, 0.032), (0.286, 0.0185), (0.272, 0.0105), (0.270, 0.018), (0.286, 0.047)]
                R = []
                for e in (-1, 1):
                    R.append([])
                    for i, (rr, z) in enumerate(q):
                        b = g + e * (0.056 if i < 3 else 0.048)
                        R[-1].append(t.verts.new((rr * math.cos(b), rr * math.sin(b), w - z if s else z)))
                for i in range(3):
                    t.faces.new((R[0][i], R[0][i + 1], R[1][i + 1], R[1][i]))
                for S in R:
                    t.faces.new(S)
                a.add(t, "tyre")
        for g, pat in ((0.62, (9, 6, 9, 5, 9, 9, 4, 8)), (3.75, (6, 6, 9, 3, 8, 6))):  # raised marks on the side wall, worn past reading
            for d in pat:
                a.box((0.2275 * math.radians(d) * 0.62, 0.015, 0.0035), (0.2275 * math.cos(g), 0.2275 * math.sin(g), w - 0.0025), "tyre", rot=(0, 0, g + PI / 2), bevel=0.0)
                g += math.radians(d * 0.5 + 4)
    # ropes: a loop round the body of the tyre, a hitch, up the edge of the pier
    r, hx = 0.011, 0.125
    ztop, zin = cz + math.sqrt(0.2985 ** 2 - hx ** 2), cz + math.sqrt(0.176 ** 2 - hx ** 2)
    back, front = y0 - r, y0 + w + r
    for s in (-1, 1):
        x = s * hx
        loop = [(x, back + 0.001, zin + 0.10), (x, back + 0.001, zin + 0.02), (x, y0 + 0.022, zin - 0.004), (x, y0 + 0.05, zin - r), (x, y0 + w - 0.05, zin - r), (x, front - 0.026, zin - 0.002), (x, front, zin + 0.035),
                (x, front, ztop - 0.045), (x, front - 0.020, ztop - 0.008), (x, y0 + w - 0.055, ztop + r), (x, y0 + 0.055, ztop + r), (x + s * 0.004, y0 + 0.020, ztop + r + 0.008), (x + s * 0.006, back + 0.010, ztop + 0.040)]
        hitch = [(x + 0.020 * math.cos(g) * s, back + 0.016 + 0.016 * math.sin(g), ztop + 0.052 + 0.0040 * g) for g in [0.4 + PI * i / 4 for i in range(17)]]
        end = [(x + s * 0.034, back + 0.032, ztop + 0.076), (x + s * 0.052, back + 0.034, ztop + 0.035), (x + s * 0.056, back + 0.030, ztop - 0.002)]
        rope(a, smooth_pts(loop + hitch + end, 3), r, "rope_wet", step=0.032, segs=6)
        whip(a, end[-1], (0.05 * s, 0, -1), r, fray=5)
        ex = x * 0.93
        rise = [(x, back + 0.001, zin + 0.05), (x, back + 0.002, ztop + 0.03), (x, back + 0.004, ztop + 0.10), ((x + ex) / 2, 0.016, -0.2), (ex, 0.0125, -0.035), (ex, 0.0085, 0.0075), (ex * 0.97, -0.014, 0.0125)]
        if s < 0:  # this one is made fast in eights over the horns
            rise += [(-0.092, -0.050, 0.013), (-0.074, -0.098, 0.016), (-0.030, -0.116, 0.022), (0.035, -0.113, 0.026), (0.076, -0.094, 0.036), (0.078, -0.066, 0.052), (0.030, -0.066, 0.073), (-0.035, -0.099, 0.074),
                     (-0.076, -0.104, 0.050), (-0.084, -0.082, 0.032), (-0.070, -0.060, 0.048), (-0.020, -0.066, 0.084), (0.045, -0.104, 0.074), (0.084, -0.100, 0.046), (0.092, -0.074, 0.034), (0.070, -0.052, 0.040),
                     (0.010, -0.050, 0.030), (-0.060, -0.040, 0.020), (-0.135, -0.056, 0.012), (-0.190, -0.048, 0.011), (-0.225, -0.075, 0.011)]
        else:  # and this one goes twice round the foot
            rise += [(0.094, -0.040, 0.0125), (0.066, -0.052, 0.014), (0.0, -0.054, 0.016), (-0.050, -0.064, 0.020), (-0.058, -0.094, 0.022), (-0.015, -0.108, 0.014), (0.045, -0.110, 0.013), (0.063, -0.085, 0.014),
                     (0.060, -0.062, 0.022), (0.110, -0.078, 0.013), (0.170, -0.092, 0.011), (0.215, -0.070, 0.011), (0.240, -0.084, 0.011)]
        P = smooth_pts(rise, 4)
        rope(a, P, r, "rope_wet", step=0.030, segs=6)
        whip(a, P[-1], P[-1] - P[-3], r, fray=5)
    # iron cleat on the deck
    cy = -0.084
    plate(a, [(x, cy + y, 0.0035) for x, y in ((0.062, -0.030), (0.076, -0.016), (0.076, 0.016), (0.062, 0.030), (-0.062, 0.030), (-0.076, 0.016), (-0.076, -0.016), (-0.062, -0.030))], 0.007, "iron_cleat", 0.0015)
    for x in (-0.030, 0.030):
        turn(a, [(0.019, 0.006), (0.013, 0.014), (0.0115, 0.030), (0.0125, 0.050)], (x, cy, 0), "iron_cleat", segs=10)
    horn = [(-0.130, 0.061, 0.005), (-0.126, 0.060, 0.0085), (-0.095, 0.054, 0.0105), (-0.045, 0.050, 0.0125), (0, 0.050, 0.0130), (0.045, 0.050, 0.0125), (0.095, 0.054, 0.0105), (0.126, 0.060, 0.0085), (0.130, 0.061, 0.005)]
    loft(a, [[Vector((x, cy + rr * 1.1 * math.cos(2 * PI * k / 10), z + rr * math.sin(2 * PI * k / 10))) for k in range(10)] for x, z, rr in horn], "iron_cleat")
    for sx in (-1, 1):
        for sy in (-1, 1):
            nail(a, (sx * 0.058, cy + sy * 0.018, 0.007), r=0.007)
    # barnacles and weed where the sea reaches
    with at(a, F):
        for k in range(15):
            g, q = -PI / 2 + a.rng.gauss(0, 0.42), a.rng.uniform(0.005, 0.0095)
            if k % 3:
                p, nrm = Vector((0.2965 * math.cos(g), 0.2965 * math.sin(g), a.rng.uniform(0.05, 0.14))), Vector((math.cos(g), math.sin(g), 0))
            else:
                rr = a.rng.uniform(0.215, 0.262)
                p, nrm = Vector((rr * math.cos(g), rr * math.sin(g), w - 0.004)), Z
            a.lathe([(q, -0.002), (q * 0.62, q * 0.75), (q * 0.36, q * 0.72), (0, q * 0.25)], p, "barnacle", rot=around(nrm), segs=5)
        for k in range(9):
            g = -PI / 2 + a.rng.uniform(-0.62, 0.62)
            p, ln, ww, ph = Vector((0.294 * math.cos(g), 0.294 * math.sin(g), a.rng.uniform(0.04, 0.15))), a.rng.uniform(0.03, 0.085), a.rng.uniform(0.006, 0.012), a.rng.uniform(0, 6)
            with dens(a, 0.7):
                shell(a, lambda u, v, t: p + Vector(((u - 0.5) * ww * (1 - 0.7 * v) + 0.006 * math.sin(ph + 4 * v), -ln * v, 0.007 * math.sin(ph * 2 + 5 * v) + 0.0012 * t)), 1, 3, "weed_wet")
    return a, dict(cam=(0.75, 1.15, 0.30), pier=True), [("top", (0, 0.0, -0.10), 0.30, (0.4, -0.45, 1.1)), ("eye", (0, 0.06, -0.42), 0.60, (0.55, 0.65, 1.1))]


# -- 4. crab traps -------------------------------------------------------------------------------------------------
def funnel(a, outline, ring_c, ring_r, r, mat, levels=3):
    """Net tunnel from an outline (list of points) to a small ring inside."""
    n, mid, G = len(outline), sum(outline, Vector()) / len(outline), []
    for l in range(levels + 1):
        row = []
        for k in range(n):
            f = (k + 0.5 * l) % n
            o = outline[int(f)].lerp(outline[(int(f) + 1) % n], f - int(f))
            row.append(o.lerp(ring_c + (o - mid).normalized() * ring_r, (l / levels) ** 0.8))
        G.append(row)
    cords(a, [[G[l][(k - m * l) % n] for l in range(levels + 1)] for k in range(n) for m in (0, 1)], r, mat)


def CrabTraps():
    a = Asset("SM_Dorm_Pier_CrabTraps", seed=12)
    style("tin_bait", like="tin", rust=0.6)
    # lower one: a box of rusty rods with plastic coated wire mesh
    L, W, H, z0, f = 0.92, 0.54, 0.36, 0.030, 0.0065
    z1 = z0 + H

    def face(o, du, dv, nu, nv, skip=()):
        o, du, dv = Vector(o), Vector(du), Vector(dv)
        nn, dent, runs = du.cross(dv).normalized(), a.rng.uniform(-0.010, 0.010), []

        def q(u, v):
            return o + du * u + dv * v + nn * (dent * math.sin(PI * u) * math.sin(PI * v) + 0.004 * noise.noise(Vector((u * 3, v * 3, o.x * 9 + o.y * 5))))
        for i in range(1, nu):
            runs.append([q(i / nu, k / 2) for k in range(3)])
        for j in range(1, nv):
            runs.append([q(k / 2, j / nv) + nn * 0.0025 for k in range(3)])
        cords(a, [R for i, R in enumerate(runs) if i not in skip], 0.0023, "mesh_green")
    with at(a, rotm("Z", -3.0)):
        hx, hy = L / 2, W / 2
        for y in (-hy + 0.04, hy - 0.04):  # wooden skids under it
            a.box((L + 0.02, 0.045, z0 - f), (0, y, (z0 - f) / 2), "slat_wood", bevel=0.004)
        corner = [(0.02, 0.0), (0.004, 0.004), (0.0, 0.02)]
        loop = [(sx * (hx - p), sy * (hy - q)) for sx, sy, flip in ((1, -1, 0), (1, 1, 1), (-1, 1, 0), (-1, -1, 1)) for p, q in (corner[::-1] if flip else corner)]
        for z in (z0, z1):
            a.tube([(x, y, z) for x, y in loop], f, "rod_rust", segs=6, closed=True)
            a.tube([(0.02, -hy, z), (0.02, hy, z)], f * 0.9, "rod_rust", segs=6)
        for x in (-hx + 0.006, 0.02, hx - 0.006):
            for y in (-1, 1):
                yy = y * (hy - (0 if x == 0.02 else 0.006))
                a.tube([(x, yy, z0), (x + 0.004, yy, (z0 + z1) / 2), (x, yy, z1)], f, "rod_rust", segs=6)
        face((-hx, -hy, z1), (L, 0, 0), (0, W, 0), 15, 9)
        face((-hx, -hy, z0), (L, 0, 0), (0, W, 0), 10, 6)
        face((-hx, -hy, z0), (L, 0, 0), (0, 0, H), 15, 6, skip=(5,))
        face((hx, hy, z0), (-L, 0, 0), (0, 0, H), 15, 6)
        for s in (1, -1):
            out = [Vector((s * hx, y, z)) for y, z in ((-hy, z0), (-0.09, z0), (0.09, z0), (hy, z0), (hy, z0 + H / 2), (hy, z1), (0.09, z1), (-0.09, z1), (-hy, z1), (-hy, z0 + H / 2))]
            c = Vector((s * (hx - 0.19), 0.01, z0 + H * 0.46))
            funnel(a, out, c, 0.062, 0.0023, "net_tar")
            a.tube([c + Vector((0, 0.064 * math.cos(g), 0.064 * math.sin(g))) for g in [2 * PI * i / 12 for i in range(12)]], 0.0035, "rod_rust", segs=5, closed=True)
        # the lid is tied shut with orange line; a bait tin hangs inside
        for x in (-0.25, 0.27):
            rope(a, smooth_pts([(x, -hy - 0.011, z1 - 0.05), (x + 0.004, -hy - 0.012, z1 - 0.01), (x, -hy + 0.002, z1 + 0.012), (x - 0.006, -hy + 0.03, z1 + 0.010), (x - 0.010, -hy + 0.014, z1 - 0.004), (x - 0.008, -hy - 0.010, z1 - 0.012),
                                (x + 0.012, -hy - 0.016, z1 - 0.022), (x + 0.020, -hy - 0.014, z1 - 0.075)], 3), 0.0045, "line_orange", step=0.016, segs=5)
        turn(a, [(0, 0), (0.036, 0.0), (0.038, 0.004), (0.036, 0.03), (0.0375, 0.035), (0.036, 0.04), (0.037, 0.095), (0.034, 0.095), (0.033, 0.01), (0, 0.008)], (0.05, -0.05, z1 - 0.19), "tin_bait", rot=(0.12, 0.1, 0), segs=12)
        for s in (-1, 1):
            a.tube([(0.05 + s * 0.034, -0.05, z1 - 0.10), (0.052, -0.046, z1 - 0.002)], 0.0015, "steel_rusty", segs=3)
    # upper one: bent wooden hoops, laths and tarred net
    L, hy, rise, zb = 0.84, 0.245, 0.335, 0.034

    def arc(g, k=1.0):  # g 0..pi over the top; steep legs, round head
        c, s = math.cos(g), math.sin(g)
        return hy * k * math.copysign(abs(c) ** 0.72, c), zb + rise * k * abs(s) ** 0.80
    ribs, top = (-L / 2 + 0.02, 0.0, L / 2 - 0.02), move(0.035, 0.012, z1 + f) @ rotm("Z", 9.0)
    with at(a, top):
        for y in (-hy + 0.016, 0.0, hy - 0.016):
            a.box((L + 0.03, 0.036, 0.016), (0, y, 0.0265), "slat_wood", bevel=0.003)
        for x in ribs:
            a.box((0.040, 2 * hy + 0.03, 0.018), (x, 0, 0.0095), "slat_wood", bevel=0.003)
            t, rings, run = bmesh.new(), [], {}
            for k in range(15):
                rings.append([t.verts.new((x + e * 0.015, *arc(PI * k / 14, kk))) for e, kk in ((-1, 0.955), (1, 0.955), (1, 1.0), (-1, 1.0))])
                for i, v in enumerate(rings[-1]):
                    run[v] = (0.06 * k, v.co.x, i * 0.003)
                    if k in (0, 14):  # the feet stand on the cross slat
                        v.co.z = 0.018
            for A, B in zip(rings, rings[1:]):
                for e in range(4):
                    t.faces.new((A[e], A[(e + 1) % 4], B[(e + 1) % 4], B[e])).smooth = e in (0, 2)
            t.faces.new(rings[0])
            t.faces.new(rings[-1])
            with hard(a, 0.7):
                a.add(t, "hoop_wood", pc=lambda v: run[v])
        for g in (0.16, 0.46, 0.80, 1.20, 1.57, 2.36, 2.70, 2.98):  # laths outside the hoops; one is missing
            (y, z), p, q = arc(g, 1.022), arc(g - 0.03, 1.018), arc(g + 0.03, 1.018)
            tilt = math.atan2(q[1] - p[1], q[0] - p[0])
            a.box((L + a.rng.uniform(-0.01, 0.03), 0.030, 0.0085), (a.rng.uniform(-0.008, 0.008), y, z), "slat_wood", rot=(tilt, 0, 0), bevel=0.002)
            nn = Vector((0, math.sin(tilt), -math.cos(tilt)))
            nn = nn if nn.z * (z - 0.15) + nn.y * y > 0 else -nn
            for x in ribs:
                nail(a, Vector((x, y, z)) + nn * 0.0045, nn, 0.0042)
        nx, nt = 14, 12

        def node(i, j):
            return Vector((-L / 2 + 0.025 + (L - 0.05) * i / nx, *arc(PI * j / nt, 0.945 - 0.018 * abs(math.sin(2 * PI * i / nx)))))
        runs = []
        for s in (1, -1):
            for i0 in range(-nt, nx + nt + 1, 2):
                R = [node(i0 + s * j, j) for j in range(nt + 1) if 0 <= i0 + s * j <= nx]
                if len(R) > 1:
                    runs.append(R)
        cords(a, runs, 0.0021, "net_tar")
        for s in (1, -1):
            x = s * (L / 2 - 0.02)
            out = [Vector((x, *arc(PI * k / 8, 0.95))) for k in range(9)] + [Vector((x, y, 0.036)) for y in (-0.08, 0.08)]
            c = Vector((s * (L / 2 - 0.19), 0, 0.17))
            funnel(a, out, c, 0.055, 0.0021, "net_tar")
            a.tube([c + Vector((0, 0.057 * math.cos(g), 0.057 * math.sin(g))) for g in [2 * PI * i / 10 for i in range(10)]], 0.004, "hoop_wood", segs=5, closed=True)
    # rope over the top with the float; the laths and the net carry them, so they rest on a smooth skin over both
    skin = [[top @ Vector((s * L * 0.52, *arc(PI * k / 24, 1.033))) for k in range(25)] for s in (-1, 1)]
    skin[0] = skin[0] + [Vector((-0.6, 0.30, z1 + 0.008)), Vector((-0.6, -0.30, z1 + 0.008))]
    skin[1] = skin[1] + [Vector((0.6, 0.30, z1 + 0.008)), Vector((0.6, -0.30, z1 + 0.008))]
    skin = BVHTree.FromPolygons(skin[0] + skin[1], [(k, k + 1, k + 28, k + 27) for k in (*range(24), 25)])
    ctl = [(-0.20, -0.285), (-0.19, -0.22), (-0.22, -0.06), (-0.16, 0.10), (0.02, 0.13), (0.15, 0.06), (0.13, -0.07), (-0.02, -0.11), (-0.15, -0.04), (-0.12, 0.09), (0.04, 0.10), (0.11, 0.0), (0.0, -0.07), (-0.10, 0.01), (-0.02, 0.05), (0.05, 0.015), (0.105, -0.025)]
    rr = 0.0085
    q = rest(a, smooth_pts([(x, y, 0) for x, y in ctl], 5), rr, step=0.022, stiff=4, on=skin)
    drop = [q[0] + Vector(v) for v in ((-0.006, -0.018, -0.24), (0.004, -0.014, -0.17), (-0.004, -0.010, -0.07))]
    q = smooth_pts(drop + [q[1]], 3)[:-1] + q[2:]
    rope(a, q, rr, "line_orange", step=0.028, segs=5)
    whip(a, q[0], q[0] - q[1], rr, fray=5)
    c = Vector((0.215, 0.0, 3.0))
    hit = skin.ray_cast(c, -Z)[0]
    with at(a, move(c.x, c.y, hit.z + 0.058) @ rotm("Z", 14) @ rotm("Y", 92)):
        turn(a, [(0.0115, -0.06), (0.0115, -0.104), (0.026, -0.106), (0.044, -0.098), (0.056, -0.080), (0.060, -0.050), (0.060, -0.022)], (0, 0, 0), "float_red", segs=14)
        turn(a, [(0.060, -0.022), (0.0607, -0.020), (0.0607, 0.018), (0.060, 0.020)], (0, 0, 0), "float_white", segs=14)
        turn(a, [(0.060, 0.020), (0.059, 0.050), (0.052, 0.078), (0.036, 0.098), (0.022, 0.104), (0.0115, 0.102), (0.0115, 0.06)], (0, 0, 0), "float_red", segs=14)
        rope(a, [(0, 0, -0.122), (0, 0, 0), (0, 0, 0.118)], rr, "line_orange", step=0.03, segs=6)
        a.sphere(0.018, (0, 0, 0.120), "line_orange", u=8, v=6)
    return a, dict(cam=(0.75, -1.15, 0.75)), [("top", (0.02, 0, 0.72), 0.42, (0.5, -0.9, 0.9)), ("end", (0.40, -0.1, 0.35), 0.45, (1.0, -0.55, 0.45))]


# -- 5. fish crates ------------------------------------------------------------------------------------------------
def fish(a, L, red=False, bend=0.0):
    """Lies on its side: nose at x = 0, tail at x = L, back towards +y, middle at z = 0."""
    skin, fin, fat = ("fish_red", "fin_red", 1.28) if red else ("fish_fresh", "fin", 1.0)
    sect = [(0.0, 0.012, 0.010), (0.03, 0.042, 0.026), (0.10, 0.082, 0.046), (0.20, 0.118, 0.060), (0.34, 0.134, 0.064), (0.50, 0.118, 0.055), (0.66, 0.080, 0.038), (0.80, 0.042, 0.022), (0.90, 0.030, 0.012)]

    def cy(u):
        return bend * (u - 0.35) ** 2
    t, R, co, n = bmesh.new(), [], {}, 8
    for u, h, w in sect:
        R.append([])
        for k in range(n):
            g = 2 * PI * k / n
            v = t.verts.new((u * L, (cy(u) + h * fat * math.sin(g) - (0.008 if u < 0.15 else 0)) * L, w * math.cos(g) * L))
            co[v] = (u, math.sin(g), math.cos(g))
            R[-1].append(v)
    for A, B in zip(R, R[1:]):
        for k in range(n):
            t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = True
    t.faces.new(R[0])
    t.faces.new(R[-1])
    with local(a):
        a.add(t, skin, pc=lambda v: co[v])

    def flap(fn, nu, nv):
        shell(a, lambda u, v, w: Vector(fn(u, v)) * L + Z * (w - 0.5) * 0.0022, nu, nv, fin)
    flap(lambda u, v: (0.885 + v * (0.055 + 0.085 * abs(2 * u - 1)), cy(0.92) + (2 * u - 1) * (0.026 + 0.095 * v), 0.006 * math.sin(7 * u + 2)), 4, 2)
    flap(lambda u, v: (0.26 + 0.34 * u + 0.05 * v, cy(0.26 + 0.34 * u) + 0.125 * fat * (1 - 0.42 * u * u) - 0.015 + v * 0.062 * math.sin(PI * min(1, 0.18 + u * 0.85)), 0.004 * math.sin(8 * u)), 5, 1)
    flap(lambda u, v: (0.60 + 0.15 * u + 0.04 * v, cy(0.65) - 0.088 * fat + 0.048 * u - v * 0.045 * (1 - 0.7 * u), 0), 2, 1)
    flap(lambda u, v: (0.285 + 0.12 * v, cy(0.3) - 0.025 - 0.045 * v + (u - 0.5) * (0.030 + 0.050 * v), 0.061 + 0.020 * v), 2, 2)
    a.sphere(0.0165 * L, (0.085 * L, 0.018 * L, 0.036 * L), "eye_rim", scale=(1, 1, 0.5), u=6, v=3)
    a.sphere(0.0105 * L, (0.085 * L, 0.018 * L, 0.0425 * L), "eye", scale=(1, 1, 0.5), u=6, v=3)


def crate(a, L, W, H, mat, slats=2, nails=(-0.25, 0.25)):
    """Open box of sawn boards: corner posts inside, boards nailed on the outside."""
    t, p, hh = 0.011, 0.028, (H - 0.016 * (slats - 1) - 0.012) / slats
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.box((p, p, H - 0.018), (sx * (L / 2 - t - p / 2), sy * (W / 2 - t - p / 2), H / 2 + 0.002), mat, bevel=0.0)
    for k in range(slats):
        z = 0.012 + hh / 2 + k * (hh + 0.016)
        for s in (-1, 1):
            a.box((L + a.rng.uniform(0, 0.012), t, hh * a.rng.uniform(0.94, 1.0)), (0, s * (W / 2 - t / 2), z), mat, rot=(0, a.rng.uniform(-0.008, 0.008), 0), bevel=0.002, warp=0.002, cuts=1)
            a.box((t, W - 2 * t - 0.002, hh), (s * (L / 2 - t / 2), 0, z), mat, bevel=0.002)
            for sx in (-1, 1):
                for dz in nails:
                    nail(a, (sx * (L / 2 - t - p / 2 + a.rng.uniform(-0.005, 0.005)), s * (W / 2 + 0.0005), z + dz * hh), (0, s, 0), 0.0042)
    wd = (W - 0.02) / 4
    for k in range(4):
        with dens(a, 0.6):
            a.box((L - 0.004, wd - 0.012, 0.010), (0, -W / 2 + 0.01 + wd * (k + 0.5), 0.006), mat, bevel=0.0)


def lumps(a, pts, rmin, rmax, mat):
    """Broken ice: small blocks with uneven corners."""
    t = bmesh.new()
    for p in pts:
        q = a.rng.uniform(rmin, rmax) * 0.62
        R = rotm("X", a.rng.uniform(0, 360)) @ rotm("Z", a.rng.uniform(0, 360)) @ rotm("Y", a.rng.uniform(0, 360))
        v = [t.verts.new(Vector(p) + R @ Vector((x * a.rng.uniform(0.6, 1.1), y * a.rng.uniform(0.6, 1.1), z * a.rng.uniform(0.5, 1.0))) * q) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        for f in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            t.faces.new([v[i] for i in f])
    a.add(t, mat)


def FishCrates():
    a = Asset("SM_Dorm_Pier_FishCrates", seed=17)
    L, W, H = 0.60, 0.42, 0.205
    wet = dict(col="#35291C", rough=0.45, metal=0.0, k=0.62)
    style("crate_wood", zones=[zone((-0.30, -0.21, 0.23), (0.13, 0.06, 0.06), wet, n=14.0), zone((0.02, -0.22, 0.25), (0.07, 0.06, 0.10), wet, n=14.0), zone((0.12, 0.05, 0.22), (0.03, 0.14, 0.09), wet, n=14.0)])
    style("crate_wet", zones=[zone((-0.2, 0.0, 0.0), (0.5, 0.5, 0.055), dict(wet, col="#2A2418", k=0.7), n=12.0), zone((-0.05, -0.21, 0.12), (0.09, 0.06, 0.12), wet, n=14.0)])
    with at(a, move(-0.20, 0.0, 0) @ rotm("Z", 4)):
        crate(a, L, W, H, "crate_wet", nails=(0.1,))
    with at(a, move(-0.185, -0.005, H + 0.001) @ rotm("Z", -7)):
        crate(a, L, W, H, "crate_wood")
        hx, hy = L / 2 - 0.012, W / 2 - 0.012

        def hz(x, y):
            return H - 0.052 + 0.022 * noise.noise(Vector((x * 9, y * 9, 2))) + 0.016 * noise.noise(Vector((x * 26, y * 26, 5))) + 0.018 * (1 - (x / hx) ** 2) * (1 - (y / hy) ** 2)
        t, nx, ny = bmesh.new(), 15, 10
        G = [[t.verts.new(((2 * i / nx - 1) * hx, (2 * j / ny - 1) * hy, hz((2 * i / nx - 1) * hx, (2 * j / ny - 1) * hy))) for i in range(nx + 1)] for j in range(ny + 1)]
        for j in range(ny):
            for i in range(nx):
                t.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i])).smooth = True
        a.add(t, "ice")
        for x, y, ln, yaw, red, bend, up in ((-0.235, 0.085, 0.27, 2, False, 0.10, 0.012), (0.245, 0.095, 0.26, 186, False, -0.12, 0.014), (-0.22, -0.015, 0.29, -9, True, 0.05, 0.016), (0.225, -0.02, 0.25, 172, False, 0.12, 0.010),
                                             (-0.235, -0.120, 0.25, 6, False, -0.10, 0.012), (0.24, -0.115, 0.27, 187, True, 0.06, 0.014), (-0.10, 0.055, 0.25, -24, False, 0.16, 0.034)):
            mid = hz(x + 0.5 * ln * math.cos(math.radians(yaw)), y + 0.5 * ln * math.sin(math.radians(yaw)))
            with at(a, move(x, y, mid + up) @ rotm("Z", yaw) @ rotm("Y", a.rng.uniform(-3, 3)) @ rotm("X", a.rng.uniform(-10, 10))):
                fish(a, ln, red, bend)
        pts = [(a.rng.uniform(-0.96, 0.96) * hx, a.rng.uniform(-0.96, 0.96) * hy) for _ in range(36)]
        lumps(a, [(x, y, hz(x, y) + 0.002) for x, y in pts], 0.010, 0.024, "ice_lump")
        for s in (-1, 1):  # rope handles through the end boards
            x = s * L / 2
            rope(a, smooth_pts([(x - s * 0.02, -0.06, 0.135), (x + s * 0.004, -0.06, 0.137), (x + s * 0.020, -0.052, 0.126), (x + s * 0.024, 0, 0.098), (x + s * 0.020, 0.052, 0.126), (x + s * 0.004, 0.06, 0.137), (x - s * 0.02, 0.06, 0.135)], 3),
                 0.0065, "rope_thin", step=0.024, segs=5)
    # dented tin box, once blue
    bw, bd, bh = 0.36, 0.29, 0.30
    dents = ((Vector((-0.02, -0.15, 0.10)), 0.075, 0.020), (Vector((0.19, 0.03, 0.17)), 0.070, 0.017), (Vector((0.14, -0.14, 0.23)), 0.05, 0.012))
    with at(a, move(0.335, -0.02, 0) @ rotm("Z", 12)):
        def ring(k, z, dent=0.0):
            rr, P = 0.032, []
            cx, cy = bw / 2 * k - rr, bd / 2 * k - rr
            quad = ((1, 1), (-1, 1), (-1, -1), (1, -1))
            for c, (sx, sy) in enumerate(quad):
                P += [Vector((sx * cx + rr * math.cos(g), sy * cy + rr * math.sin(g), z)) for g in [PI / 2 * (c + e / 3) for e in range(4)]]
                nx, ny = quad[(c + 1) % 4]
                end = P[-1]
                to = Vector((nx * cx, ny * cy, z)) + (end - Vector((sx * cx, sy * cy, z)))
                P += [end.lerp(to, e / 4) for e in range(1, 4)]
            for p in P:
                nn = Vector((p.x, p.y, 0)).normalized()
                p -= nn * sum(dd * dent * math.exp(-((p - dc).length / dr) ** 2) for dc, dr, dd in dents)
                p += nn * 0.003 * dent * noise.noise(p * 14 + Vector((3.1, 7.7, 1.3)))
            return P
        out = [ring(0.90, 0.0), ring(0.925, 0.006, 0.4)] + [ring(0.93 + 0.07 * z / bh, z, 1.0) for z in (0.045, 0.085, 0.125, 0.165, 0.205)]
        out += [ring(1.018, 0.214, 0.8), ring(1.018, 0.228, 0.8), ring(0.99, 0.236, 0.8), ring(1.0, 0.27, 0.6), ring(1.0, bh, 0.4)]
        inn = [ring(0.99, bh, 0.4), ring(0.975, 0.235, 0.8), ring(0.955, 0.17, 1.0), ring(0.935, 0.11, 1.0), ring(0.915, 0.05, 0.6)]
        with hard(a, 0.9):
            loft(a, out + inn, "tin_blue")
        a.tube([p + Z * 0.001 for p in ring(1.008, bh, 0.4)], 0.0055, "tin_blue", segs=5, closed=True)
        loft(a, [[p.lerp(Vector((0.01, 0, 0.155)), k) + Z * 0.003 * math.sin(9 * k + p.x * 20) for p in ring(0.95, 0.155, 1.0)] for k in (0.0, 0.45, 0.85)], "melt")
        lumps(a, [(a.rng.uniform(-0.13, 0.13), a.rng.uniform(-0.09, 0.10), 0.157) for _ in range(14)], 0.014, 0.030, "ice_lump")
        with at(a, move(-0.11, 0.045, 0.166) @ rotm("Z", -12)):
            fish(a, 0.22, False, 0.1)
        for s in (-1, 1):  # drop handles
            x = s * (bw / 2 - 0.001)
            a.box((0.004, 0.085, 0.030), (x + s * 0.001, 0, 0.252), "tin_blue", bevel=0.001)
            a.tube(smooth_pts([(x + s * 0.006, -0.036, 0.256), (x + s * 0.011, -0.036, 0.246), (x + s * 0.014, -0.030, 0.206), (x + s * 0.014, 0.030, 0.206), (x + s * 0.011, 0.036, 0.246), (x + s * 0.006, 0.036, 0.256)], 3), 0.0036, "rod_rust", segs=6)
            for y in (-0.036, 0.036):
                a.sphere(0.0055, (x + s * 0.004, y, 0.256), "steel_rusty", u=7, v=5)
        # wet cloth over the front rim
        prof = Path(smooth_pts([(0, -0.085, 0.168), (0, -0.122, 0.215), (0, -0.134, 0.285), (0, -0.1465, 0.3115), (0, -0.160, 0.295), (0, -0.166, 0.22), (0, -0.168, 0.13), (0, -0.166, 0.055)], 5))

        def cloth(u, v, w):
            p = prof.on(prof.len * v * (0.90 + 0.07 * math.sin(5 * u + 1) + 0.04 * u))
            away = max(0.0, (v - 0.48) / 0.52)
            fold = 0.0035 + 0.034 * away ** 0.7 * abs(math.sin(u * 8.5 + 0.9 * v)) ** 1.4 + 0.008 * away * math.sin(u * 23 + 2) ** 2
            x = -0.035 + (u - 0.5) * 0.215 * (1 - 0.20 * away + 0.10 * math.sin(3 * v)) + 0.012 * math.sin(4 * v + 1)
            return Vector((x, p.y - (fold if v > 0.45 else -0.2 * fold) - 0.0022 * w, p.z + (0.003 if 0.36 < v < 0.6 else 0) + 0.0012 * w))
        shell(a, cloth, 15, 9, "cloth_wet")
    return a, dict(cam=(0.35, -1.0, 0.95)), [("fish", (-0.18, 0, 0.36), 0.33, (0.2, -0.7, 1.0)), ("tin", (0.33, -0.05, 0.18), 0.30, (0.45, -1.0, 0.75))]


# -- 6. net heap ---------------------------------------------------------------------------------------------------
def NetHeap():
    a = Asset("SM_Dorm_Pier_NetHeap", seed=23)
    # small keg, upside down
    kc, kh, n = Vector((-0.34, 0.06, 0)), 0.47, 14

    def bulge(z):
        return 0.168 + 0.026 * math.sin(PI * z / kh)
    for k in range(n):
        g0, g1 = 2 * PI * k / n + 0.012, 2 * PI * (k + 1) / n - 0.012
        t, rings, co = bmesh.new(), [], {}
        for z in (0.0, 0.15, 0.32, kh + a.rng.uniform(-0.004, 0.002)):
            rings.append([t.verts.new(kc + Vector((rr * math.cos(g), rr * math.sin(g), z))) for g, rr in
                          ((g0, bulge(z) - 0.003), ((g0 + g1) / 2, bulge(z) + 0.0015), (g1, bulge(z) - 0.003), (g1, bulge(z) - 0.018), (g0, bulge(z) - 0.018))])
            for i, v in enumerate(rings[-1]):
                co[v] = (z, 0.02 * i, 0.0)
        for A, B in zip(rings, rings[1:]):
            for i in range(5):
                t.faces.new((A[i], A[(i + 1) % 5], B[(i + 1) % 5], B[i]))
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
        a.add(t, "stave", pc=lambda v: co[v])
    for i in range(5):  # bottom boards, set into the rim
        y = (i - 2) * 0.062
        a.box((2 * math.sqrt(0.158 ** 2 - (abs(y) * 0.92) ** 2), 0.059, 0.014), kc + Vector((0, y, kh - 0.022)), "stave", bevel=0.0)
    for z, hh in ((0.030, 0.015), (0.130, 0.013), (0.440, 0.015)):
        rr = bulge(z) - 0.002
        turn(a, [(rr, -hh), (bulge(z - hh) + 0.0035, -hh), (bulge(z + hh) + 0.0035, hh), (rr, hh)], kc + Z * z, "rod_rust", segs=18)
    # the heap: the net was flaked down in gathered folds, layer on layer, over a low core
    t, G, co = bmesh.new(), [], {}
    for u in (0.2, 0.7, 1.0):
        G.append([t.verts.new((0.24 + 0.36 * u * math.cos(g), 0.30 * u * math.sin(g), 0.17 * (1 - u ** 2.2))) for g in [2 * PI * k / 18 for k in range(18)]])
    for A, B in zip(G, G[1:]):
        for k in range(18):
            t.faces.new((A[k], A[(k + 1) % 18], B[(k + 1) % 18], B[k])).smooth = True
    t.faces.new(G[0])
    with local(a), dens(a, 0.4):
        a.add(t, "net_heap")

    def bundle(pts, R, segs=10, step=0.060):
        """Net gathered into a thick pleated sausage that lies on what is below it."""
        P = Path(rest(a, smooth_pts([(x, y, 0) for x, y in pts], 6), R * 0.78, step=0.03, stiff=3))
        m, seed, t, rings, co = round(P.len / step), a.rng.uniform(0, 50), bmesh.new(), [], {}
        for i in range(m + 1):
            s = P.len * i / m
            d = P.along(s, 0.02)
            side = d.cross(Z).normalized()
            up, fat = side.cross(d), R * min(1.0, 0.35 + 2.2 * math.sin(PI * i / m)) * (1 + 0.28 * noise.noise(Vector((s * 5, seed, 0))))
            rings.append([])
            for k in range(segs):
                g = 2 * PI * k / segs - PI / 2  # the seam of the pattern lies below
                rr = fat * (1 + 0.20 * math.cos(4 * g + 2.0 * math.sin(s * 7 + seed)) + 0.30 * noise.noise(Vector((s * 11, 1.6 * math.cos(g) + seed, 1.6 * math.sin(g)))))
                q = P.on(s) + side * math.cos(g) * rr * 1.22 + up * math.sin(g) * rr * 0.84
                v = t.verts.new((q.x, q.y, max(q.z, 0.001)))
                co[v] = (s * 0.62, (g + PI / 2) * R * 1.5, 0.0)
                rings[-1].append(v)
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
        with local(a):
            a.add(t, "net_heap", pc=lambda v: co[v])
    bundle([(-0.12, 0.27), (0.10, 0.34), (0.35, 0.31), (0.54, 0.22), (0.50, 0.11), (0.25, 0.13), (0.0, 0.14), (-0.08, 0.04), (0.1, 0.0), (0.4, 0.02), (0.61, -0.03), (0.57, -0.15), (0.35, -0.13), (0.1, -0.15), (-0.1, -0.17), (-0.06, -0.29), (0.12, -0.31), (0.38, -0.29), (0.56, -0.29)], 0.064)
    bundle([(-0.02, 0.22), (0.2, 0.24), (0.41, 0.17), (0.43, 0.06), (0.2, 0.05), (0.02, 0.0), (0.04, -0.11), (0.25, -0.07), (0.46, -0.10), (0.42, -0.22), (0.2, -0.23), (0.0, -0.21)], 0.060)
    bundle([(0.05, 0.13), (0.27, 0.12), (0.31, 0.0), (0.08, -0.03), (0.10, -0.15), (0.30, -0.16)], 0.056)

    # the part that hangs over the keg: from its middle over the rim, then in pleats down onto the heap
    def skirt(u, v, off=0.0):
        g, q = -1.28 + 2.50 * u, (v - 0.36) / 0.64
        if q < 0:
            rr = max(0.02 + 0.156 * v / 0.36, 0.09 + 0.05 * math.sin(6 * u + 1))
            z = kh + 0.008 + 0.010 * math.sin(11 * u + 20 * v)
        else:
            z = kh + 0.004 - 0.36 * q ** 1.15
            pleat = abs(math.sin(8.5 * u + 0.6 * math.sin(4 * q) + 0.4)) ** 0.8
            rr = 0.194 + 0.045 * q ** 0.8 + (0.018 + 0.095 * q) * pleat * min(1, q * 5) + 0.07 * q ** 3
        return kc + Vector(((rr + off) * math.cos(g), (rr + off) * math.sin(g), z + off))
    t, co, nu, nv, G = bmesh.new(), {}, 36, 10, []
    for j in range(nv + 1):
        G.append([t.verts.new(skirt(i / nu, j / nv)) for i in range(nu + 1)])
        for i, v in enumerate(G[-1]):
            co[v] = (0.62 * i / nu, 0.60 * j / nv, 0)
    for j in range(nv):
        for i in range(nu):
            t.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i])).smooth = True
    for side in (0, nu):  # close the two free edges against the keg
        prev = None
        for j in range(nv + 1):
            p = G[j][side].co
            d = Vector((p.x - kc.x, p.y - kc.y, 0))
            v = t.verts.new(kc + d.normalized() * min(d.length, 0.180) + Z * (p.z - (0.012 if j < 5 else 0)))
            co[v] = (co[G[j][side]][0] + 0.03, co[G[j][side]][1], 0)
            if prev:
                t.faces.new((prev, v, G[j][side], G[j - 1][side])).smooth = True
            prev = v
    with local(a):
        a.add(t, "net_heap", pc=lambda v: co[v])
    # real cords on top: loose meshes of the outer layer
    runs = []
    for s in (1, -1):
        for i in range(-12, 33, 2):
            R = [skirt((i + s * j) / 20, 0.10 + 0.88 * j / 12, 0.008 + 0.003 * ((i * 7 + j * 3) % 3)) for j in range(0, 13, 2) if 0 < i + s * j < 20]
            if len(R) > 2:
                runs.append(R)
    cords(a, runs, 0.0024, "net_cord")
    runs, cell = [], 0.052
    for x0, y0, g in ((0.20, -0.36, 0.35), (0.60, 0.10, 1.2)):  # corners of the net that slid off onto the deck
        e1, e2 = Vector((math.cos(g), math.sin(g), 0)), Vector((-math.sin(g + 0.35), math.cos(g + 0.35), 0))
        for A, B in ((e1, e2), (e2, e1)):
            for i in range(-3, 4):
                line = [Vector((x0, y0, 0)) + A * i * cell + B * j * cell for j in (-3, -1.5, 0, 1.5, 3)]
                line = [p + Vector((q.x, q.y, 0)) * 0.035 for p in line for q in [noise.noise_vector(p * 5)]]
                runs.append(rest(a, line, 0.0025, step=0.045, stiff=2))
    cords(a, runs, 0.0024, "net_cord")
    # head line with cork floats, laid over everything
    ctl = [(-0.40, 0.16), (-0.33, 0.07), (-0.36, -0.04), (-0.29, -0.15), (-0.20, -0.24), (-0.02, -0.27), (0.14, -0.20), (0.16, -0.04), (0.02, 0.10), (0.04, 0.25), (0.20, 0.31), (0.36, 0.20), (0.38, 0.02), (0.34, -0.16), (0.42, -0.30), (0.57, -0.34), (0.66, -0.24)]
    cork, gap = 0.030, 0.135
    flat = Path(smooth_pts([(x, y, 0) for x, y in ctl], 6))
    q = rest(a, flat.P, lambda s: cork * 0.93 if abs((s + gap / 2) % gap - gap / 2) < 0.030 and s < flat.len - 0.10 else 0.0075, step=0.018, stiff=4)
    rope(a, q, 0.0060, "line_orange", step=0.052, segs=5)
    for k in range(1, int((flat.len - 0.10) / gap) + 1):
        if k in (4, 9):  # lost
            continue
        i = round(k * gap / flat.len * (len(q) - 1))
        d = q[min(i + 1, len(q) - 1)] - q[max(i - 1, 0)]
        rr, hh = cork * a.rng.uniform(0.92, 1.08), a.rng.uniform(0.020, 0.026)
        turn(a, [(0.0062, -hh), (rr * 0.86, -hh), (rr * 1.01, -hh * 0.65), (rr * 1.01, hh * 0.65), (rr * 0.86, hh), (0.0062, hh)], q[i], "float_red" if k in (6, 12) else "cork_old", rot=around(d), segs=8)
    whip(a, q[-1], q[-1] - q[-3], 0.0062, fray=5)
    return a, dict(cam=(0.45, -1.0, 0.85)), [("near", (0.10, -0.08, 0.22), 0.40, (0.2, -0.8, 0.9)), ("back", (0, 0, 0.25), 0.62, (-0.75, 0.8, 0.75))]


BUILD = dict(Bollard=Bollard, RopeCoil=RopeCoil, TyreFender=TyreFender, CrabTraps=CrabTraps, FishCrates=FishCrates, NetHeap=NetHeap)


def mock_pier():
    """A piece of deck behind the fender, only for the picture."""
    m = bpy.data.materials.new("mock")
    m.use_nodes = True
    next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = lin("#7A664B")
    for loc, size in [((0, -0.076 - i * 0.153, -0.025), (2.2, 0.147, 0.05)) for i in range(6)] + [((0, -0.06, -0.16), (2.2, 0.10, 0.20))]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        bpy.context.object.scale = size
        bpy.context.object.data.materials.append(m)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tex = next((int(x[6:]) for x in argv if x.startswith("--tex=")), 1024)
    names = [x.replace("SM_", "").replace("Dorm_", "").replace("Pier_", "") for x in argv if not x.startswith("--")] or list(BUILD)
    base = {k: dict(v) for k, v in STYLES.items()}
    for nm in names:
        STYLES.clear()
        STYLES.update({k: dict(v) for k, v in base.items()})
        a, view, close = BUILD[nm]()
        ob = a.finish(tex=tex, preview=False)
        if view.pop("pier", False):
            mock_pier()
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        shoot(ob.name, (co.min(0), co.max(0)), size=(900, 680), **view)
        for tag, c, r, cam in close:
            v = Vector((r, r, r)) / math.sqrt(3)
            shoot("%s_%s" % (ob.name, tag), (Vector(c) - v, Vector(c) + v), cam, size=(900, 680))


if __name__ == "__main__":
    main()
