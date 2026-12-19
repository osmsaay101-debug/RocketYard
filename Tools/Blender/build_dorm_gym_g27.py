"""
Dorm island (G-27): the simple outdoor gym and the dressing of the concrete yard in front of the cell building.

  blender --background --factory-startup --python Tools/Blender/build_dorm_gym_g27.py -- [--tex=512] [asset names...]

Without names every asset is built. Names may leave out "SM_Dorm_" (Gym_Bench, Yard_LampPost).
Built on dorm_detail_kit.py; this file adds the shapes the kit does not have (cast plates, chain links, straps, chipped
concrete, twisted rope, patches that follow a surface) and shader extras: worn / stained zones, knurling, printed paper,
cracks in leather, pits in concrete and the weave of sackcloth.
"""
import math
import os
import random
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import STYLES, Asset, lin, shoot, style

PI = math.pi
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ID = Matrix.Identity(4)

# -- styles ------------------------------------------------------------------------------------------------------
style("concrete", like="concrete", pits=0.8)
style("blue_faded", like="paint_blue", a="#7893A3", b="#56758C", wear=0.80, rust=0.46, rough=0.7, streaks=0.8)
style("grey_paint", like="paint_white", a="#8F9794", b="#757D7B", wear=0.5, rust=0.36, rough=0.6)
style("hazard", like="paint_yellow", wear=0.6, rust=0.4)
style("black_paint", kind="metal", a="#2B2A29", b="#1F1E1E", under="#7C776F", wear=0.5, rough=0.6)
style("gallow", like="paint_orange", a="#8E4A34", b="#6E3727", wear=0.6, rust=0.45)
style("weld", like="steel_dark", a="#5A5450", b="#3F3A37", bump=0.5, rust=0.4)
style("hook", like="steel_dark", a="#55524F", b="#403E3C", under="#A7A9A9", wear=0.8, rust=0.35)
style("chain", like="steel", a="#7C7F80", b="#5E6162", rust=0.42)
style("iron_plate", like="iron_cast", a="#38383A", b="#2A2A2B", under="#7A7672", wear=0.62, rust=0.46, bump=0.22)
style("iron_relief", like="iron_cast", a="#86837E", b="#6A6763", under="#A9A59F", rust=0.25)
style("shaft", like="steel", a="#8C9092", b="#74797B", under="#C2C6C7", rough=0.36, rust=0.30)
style("knurl", like="shaft", knurl=(0.0042, 22), rust=0.26, rough=0.42)
style("bright_cut", kind="bare", a="#A9ACAD", b="#8C9092", under="#D0D3D4", wear=0.4, rough=0.35, metal=0.9, rust=0.3)
style("brass", kind="bare", a="#957440", b="#5F4B2B", under="#D8B468", wear=0.6, rough=0.34, metal=0.9, rust=0.0)
style("tin_drum", like="paint_green", a="#4E6E72", b="#3C585C", wear=0.7, rust=0.55)
style("can_red", like="tin", a="#A0463A", b="#7E362D", rust=0.5, metal=0.3)
style("can_blue", like="tin", a="#4C6F8C", b="#3B566E", rust=0.5, metal=0.2)
style("duct_tape", kind="plain", a="#8E9294", b="#74787A", under="#5C5A55", wear=0.5, rough=0.5, bump=0.12)
style("grip_tape", kind="plain", a="#34302E", b="#262322", under="#6E6557", wear=0.5, rough=0.92, bump=0.3)
style("cloth_tape", kind="plain", a="#C9BFA6", b="#A2977D", under="#5E5140", wear=0.45, rough=0.95, bump=0.25)
style("foam", kind="plain", a="#D8B75C", b="#B08A38", under="#E7CE86", wear=0.4, rough=0.97, bump=1.0, grime=0.5)
style("leather_old", like="leather_black", a="#38322F", b="#272321", under="#8A7058", wear=0.62, rough=0.55, bump=0.5, cracks=70.0)
style("thread", kind="plain", a="#C9BB98", b="#A39572", wear=0.1, rough=0.95, bump=0.1, grime=0.4)
style("canvas_bag", like="cloth_canvas", a="#8F7F60", b="#6C5E45", wear=0.4, bump=0.6, weave=0.010)
style("canvas_patch", like="cloth_canvas", a="#5E6B58", b="#4A5546", bump=0.45)
style("sackcloth", like="cloth_canvas", a="#9C8558", b="#6F5D3C", bump=0.9, weave=0.012)
style("paint_hand", kind="plain", a="#D9D3C2", b="#B9B2A0", under="#8A857B", wear=0.6, rough=0.9, bump=0.1)
style("glass", kind="plain", a="#E8E6D4", b="#D6D3BD", under="#F4F2E6", wear=0.1, rough=0.12, bump=0.02, grime=0.12, streaks=0.15)
style("water", kind="plain", a="#33463A", b="#26372E", under="#33463A", wear=0.0, rough=0.06, bump=0.03, grime=0.2, streaks=0.0, dust=0.0)
style("drop", like="water", a="#9FB4B8", b="#8BA2A6", rough=0.04)
style("soap", kind="plain", a="#D8CBA6", b="#C4B58C", wear=0.1, rough=0.5, bump=0.1)
style("cork", kind="plain", a="#A9794A", b="#7A5431", under="#C99B68", wear=0.5, rough=0.97, bump=0.7, pits=0.55)
style("trough", like="concrete", a="#8C8A7E", b="#6A685E", bump=0.7, streaks=0.8, pits=0.8)
style("sand", kind="plain", a="#C2A877", b="#A08659", wear=0.1, rough=0.98, bump=0.9, grime=0.3)
style("mug", like="enamel_white", a="#D4D6CF", b="#BDBFB6", wear=0.45, rust=0.02, streaks=0.2)
style("mug_rim", kind="metal", a="#2F4A70", b="#263C5A", under="#2A2726", wear=0.4, rough=0.35)
style("leaf", kind="plain", a="#7C6A2E", b="#5A4A20", wear=0.1, rough=0.8, bump=0.1, streaks=0.0)
style("weed", kind="plain", a="#66793A", b="#48582A", wear=0.1, rough=0.8, bump=0.1, streaks=0.0, dust=0.25)

for _s in STYLES.values():
    _s.setdefault("under", _s["a"])

BRIGHT = dict(col="#C4C7C6", rough=0.24, metal=0.95, k=0.95)  # steel polished by hands
HAND_GRIME = dict(col="#3A3029", rough=0.55, metal=0.0, k=0.65)
ALGAE = dict(col="#3E4F27", rough=0.7, metal=0.0, k=0.9)


def zone(c, h, look, **kw):
    """A stained box in the finished asset: centre, half size, look. Used as style(..., zones=[...])."""
    return dict(look, c=c, h=h, **kw)


def _extras(m, s):
    """Puts zones, knurling and printed pictures on top of a material the kit made."""
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = next(x for x in N if x.type == "BSDF_PRINCIPLED")

    def n(t, ins=None, out=0, **props):
        x = N.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                L.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x.outputs[out]

    def M(op, a, b=0.0):
        return n("ShaderNodeMath", {0: a, 1: b}, operation=op)

    def ramp(v, lo, hi):
        return n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi})

    def cur(name):
        i = bs.inputs[name]
        v = i.default_value
        return i.links[0].from_socket if i.is_linked else (tuple(v) if hasattr(v, "__len__") else v)

    def blend(f, a, b, rgba, mode="MIX"):
        x = N.new("ShaderNodeMix")
        x.data_type = "RGBA" if rgba else "FLOAT"
        if rgba:
            x.blend_type = mode
        kind = "RGBA" if rgba else "VALUE"
        so = [i for i in x.inputs if i.type == kind]
        so = so if rgba else so[1:]
        for sock, v in ((x.inputs[0], f), (so[0], a), (so[1], b)):
            if hasattr(v, "is_output"):
                L.new(v, sock)
            else:
                sock.default_value = v
        return next(o for o in x.outputs if o.type == kind)

    def put(name, v):
        L.new(v, bs.inputs[name])

    pos = n("ShaderNodeNewGeometry")
    pc = n("ShaderNodeAttribute", attribute_name="pc", out=1)
    if "image" in s:
        im = bpy.data.images.new(m.name, s["image"].shape[1], s["image"].shape[0], float_buffer=True)
        im.pixels.foreach_set(s["image"].astype(np.float32).ravel())
        im.update()
        tx = N.new("ShaderNodeTexImage")
        tx.image, tx.extension = im, "EXTEND"
        L.new(pc, tx.inputs[0])
        blot = ramp(n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 16.0, "Detail": 6.0}), 0.48, 0.66)
        col = blend(M("MULTIPLY", blot, 0.45), tx.outputs[0], lin("#A98B55"), True, "MULTIPLY")
        put("Base Color", blend(0.16, col, cur("Base Color"), True))
    if "knurl" in s:
        pitch, around = s["knurl"]
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pc, sep.inputs[0])
        ang = M("MULTIPLY", M("ARCTAN2", sep.outputs[2], sep.outputs[1]), around / 2.0)
        run = M("MULTIPLY", sep.outputs[0], PI / pitch)
        h = M("MINIMUM", M("ABSOLUTE", M("SINE", M("ADD", ang, run))), M("ABSOLUTE", M("SINE", M("SUBTRACT", ang, run))))
        put("Base Color", blend(M("MULTIPLY", ramp(h, 0.32, 0.05), 0.75), cur("Base Color"), lin("#2A2420"), True))
        put("Normal", n("ShaderNodeBump", {"Strength": 1.0, "Distance": 0.0011, "Height": h, "Normal": cur("Normal")}))
    if "pits" in s:  # air bubbles in cast concrete
        v = N.new("ShaderNodeTexVoronoi")
        L.new(pos, v.inputs["Vector"])
        v.inputs["Scale"].default_value = 60.0
        f = M("MULTIPLY", ramp(v.outputs["Distance"], 0.20, 0.10), ramp(n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 9.0}), 0.48, 0.60))
        put("Base Color", blend(M("MULTIPLY", f, s["pits"]), cur("Base Color"), lin("#37332D"), True))
        put("Normal", n("ShaderNodeBump", {"Strength": 1.0, "Distance": 0.0015, "Height": M("SUBTRACT", 1.0, f), "Normal": cur("Normal")}))
    if "cracks" in s:  # dry leather: a net of fine lines where it was sat on
        warped = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 25.0}, out=1)}, operation="ADD")
        near = []
        for k in (1.0, 2.3):
            v = N.new("ShaderNodeTexVoronoi")
            v.feature = "DISTANCE_TO_EDGE"
            L.new(n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeVectorMath", {0: warped, 1: (0.03, 0.03, 0.03)}, operation="MULTIPLY")}, operation="ADD"), v.inputs["Vector"])
            v.inputs["Scale"].default_value = s["cracks"] * k
            near.append(ramp(v.outputs["Distance"], 0.09, 0.02))
        f = M("MULTIPLY", M("MAXIMUM", near[0], M("MULTIPLY", near[1], 0.6)), ramp(n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 7.0, "Detail": 5.0}), 0.44, 0.58))
        put("Base Color", blend(M("MULTIPLY", f, 0.75), cur("Base Color"), lin("#8C745C"), True))
        put("Normal", n("ShaderNodeBump", {"Strength": 1.0, "Distance": 0.0012, "Height": M("SUBTRACT", 1.0, f), "Normal": cur("Normal")}))
    if "weave" in s:
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(pos, sep.inputs[0])
        w = [M("ADD", M("MULTIPLY", M("SINE", M("MULTIPLY", sep.outputs[i], 2 * PI / s["weave"])), 0.5), 0.5) for i in range(3)]
        h = M("DIVIDE", M("ADD", M("ADD", w[0], w[1]), w[2]), 3.0)
        put("Base Color", blend(M("MULTIPLY", ramp(h, 0.55, 0.15), 0.40), cur("Base Color"), lin("#3F3423"), True))
        put("Normal", n("ShaderNodeBump", {"Strength": 0.8, "Distance": 0.0015, "Height": h, "Normal": cur("Normal")}))
    for zn in s.get("zones", ()):
        d = n("ShaderNodeVectorMath", {0: pos, 1: zn["c"]}, operation="SUBTRACT")
        d = n("ShaderNodeVectorMath", {0: d, 1: tuple(1.0 / max(v, 1e-3) for v in zn["h"])}, operation="MULTIPLY")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(d, sep.inputs[0])
        q = [M("ABSOLUTE", sep.outputs[i]) for i in range(3)]
        q = M("MAXIMUM", M("MAXIMUM", q[0], q[1]), q[2])
        for sc, w in ((zn.get("n", 22.0), 1.3), (90.0, 0.7)):
            q = M("ADD", q, M("MULTIPLY", M("SUBTRACT", n("ShaderNodeTexNoise", {"Vector": pos, "Scale": sc, "Detail": 7.0}), 0.5), w))
        f = M("MULTIPLY", ramp(q, 1.0, 0.72), zn["k"])
        put("Base Color", blend(f, cur("Base Color"), lin(zn["col"]), True))
        put("Roughness", blend(f, cur("Roughness"), zn["rough"], False))
        put("Metallic", blend(f, cur("Metallic"), zn["metal"], False))


_kit_material = kit._material


def _material(name):
    new = name not in bpy.data.materials
    m = _kit_material(name)
    if new and any(k in STYLES[name] for k in ("zones", "knurl", "image", "pits", "cracks", "weave")):
        _extras(m, STYLES[name])
    return m


kit._material = _material


# -- helpers: frames ------------------------------------------------------------------------------------------------
def frame(nrm, up=Z, loc=(0, 0, 0)):
    """Local Z looks along nrm, local Y goes up: for text and round things on a face."""
    z = Vector(nrm).normalized()
    x = Vector(up).cross(z).normalized()
    return Matrix.Translation(Vector(loc)) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def around(nrm, loc=(0, 0, 0)):
    """Like frame, for any axis."""
    return frame(nrm, Z if abs(Vector(nrm).normalized().z) < 0.9 else Y, loc)


def rotm(ax, deg):
    return Matrix.Rotation(math.radians(deg), 4, ax)


def move(x, y, z):
    return Matrix.Translation((x, y, z))


def circle(r, n, z=0.0):
    return [Vector((r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n), z)) for i in range(n)]


@contextmanager
def at(a, M):
    """Everything added inside goes through the transform M."""
    before = a.add

    def add(tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        R = rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()
        W = M @ Matrix.Translation(Vector(loc)) @ R.to_4x4()
        before(tmp, mat, W.translation, W.to_3x3().to_4x4(), smooth, pc)

    a.add = add
    try:
        yield
    finally:
        a.add = before


@contextmanager
def hard(a, ang=0.5):
    """Marks the creases of the smooth parts added inside as sharp, so the flat faces of turned parts stay flat."""
    n0 = len(a.bm.edges)
    yield
    for e in list(a.bm.edges)[n0:]:
        if len(e.link_faces) == 2 and all(f.smooth for f in e.link_faces) and e.calc_face_angle(0.0) > ang:
            e.smooth = False


class _Still:
    def uniform(self, *_):
        return 0.0

    def random(self):
        return 0.5


@contextmanager
def exact(a):
    """Parts added inside keep their local coordinates without the random offset (pictures, knurling)."""
    r, a.rng = a.rng, _Still()
    try:
        yield
    finally:
        a.rng = r


@contextmanager
def dens(a, d):
    o, a.density = a.density, d
    try:
        yield
    finally:
        a.density = o


# -- helpers: shapes ------------------------------------------------------------------------------------------------
def turn(a, prof, loc, mat, rot=(0, 0, 0), segs=24):
    with hard(a, 0.42):
        a.lathe(prof, loc, mat, rot, segs)


def loft(a, rings, mat, cap=True, smooth=True):
    t = bmesh.new()
    R = [[t.verts.new(p) for p in r] for r in rings]
    k = len(R[0])
    for A, B in zip(R, R[1:]):
        for j in range(k):
            t.faces.new((A[j], A[(j + 1) % k], B[(j + 1) % k], B[j])).smooth = smooth
    if cap:
        t.faces.new(R[0])
        t.faces.new(R[-1])
    a.add(t, mat)


def shell(a, fn, nu, nv, mat, uv=None):
    """A thin sheet with two faces: fn(u, v, w) gives the point, w = 0 the back and 1 the front.
    uv(point): picture coordinates of a point."""
    t, g = bmesh.new(), []
    for w in (0, 1):
        g.append([[t.verts.new(fn(i / nu, j / nv, w)) for i in range(nu + 1)] for j in range(nv + 1)])
    for lay in g:
        for j in range(nv):
            for i in range(nu):
                t.faces.new((lay[j][i], lay[j][i + 1], lay[j + 1][i + 1], lay[j + 1][i])).smooth = True
    rim = [((j, i), (j, i + 1)) for j in (0, nv) for i in range(nu)] + [((j, i), (j + 1, i)) for i in (0, nu) for j in range(nv)]
    for p, q in rim:
        t.faces.new((g[0][p[0]][p[1]], g[0][q[0]][q[1]], g[1][q[0]][q[1]], g[1][p[0]][p[1]]))
    if uv:
        with exact(a):
            a.add(t, mat, pc=lambda v: uv(v.co))
    else:
        a.add(t, mat)


def pipe(a, p, q, r, mat, segs=14):
    with hard(a, 1.2):
        a.tube([p, q], r, mat, segs=segs)


def beam(a, p, q, w, h, mat, up=Z, bevel=0.004):
    """A box bar from p to q; w across, h along `up`."""
    p, q = Vector(p), Vector(q)
    x = (q - p).normalized()
    y = Vector(up).cross(x).normalized()
    a.box(((q - p).length, w, h), (p + q) * 0.5, mat, rot=Matrix((x, y, x.cross(y))).transposed().to_4x4(), bevel=bevel)


def plate(a, pts, thick, mat, bevel=0.0015):
    """A flat cut plate through the outline pts, thick along its normal."""
    P = [Vector(p) for p in pts]
    mid = sum(P, Vector()) / len(P)
    nrm = Vector()
    for i in range(len(P)):
        nrm += (P[i] - mid).cross(P[(i + 1) % len(P)] - mid)
    R = around(nrm).to_3x3()
    t = bmesh.new()
    lo = [t.verts.new(R.transposed() @ (p - mid) - Z * thick / 2) for p in P]
    hi = [t.verts.new(R.transposed() @ (p - mid) + Z * thick / 2) for p in P]
    t.faces.new(lo)
    t.faces.new(hi)
    for i in range(len(P)):
        j = (i + 1) % len(P)
        t.faces.new((lo[i], lo[j], hi[j], hi[i]))
    if bevel:
        es = [e for e in t.edges if e.calc_face_angle(0.0) > 0.6]
        bmesh.ops.bevel(t, geom=es, offset=min(bevel, thick * 0.4), segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    a.add(t, mat, mid, R.to_4x4())


def gusset(a, c, d1, d2, s1, s2, mat, thick=0.006):
    """A triangle plate in the corner c between the directions d1 and d2, with cut tips."""
    c, d1, d2 = Vector(c), Vector(d1), Vector(d2)
    plate(a, [c, c + d1 * s1, c + d1 * s1 + d2 * 0.012, c + d2 * s2 + d1 * 0.012, c + d2 * s2], thick, mat)


def bead(a, pts, r=0.0035, closed=False):
    """A lumpy weld along pts."""
    P = [Vector(p) + Vector([a.rng.uniform(-1, 1) * r * 0.35 for _ in range(3)]) for p in pts]
    with dens(a, 0.7):
        a.tube(P, r, "weld", segs=5, closed=closed)


def weld_ring(a, c, nrm, rad, r=0.004, n=14):
    M = around(nrm, c)
    bead(a, [M @ p for p in circle(rad, n)], r, True)


def weld_line(a, p, q, r=0.003, step=0.014):
    p, q = Vector(p), Vector(q)
    n = max(2, int((q - p).length / step))
    bead(a, [p.lerp(q, i / n) for i in range(n + 1)], r)


def strap(a, pts, side, w, th, mat, closed=False):
    """A bent flat bar along pts; side: direction of its width."""
    P, S = [Vector(p) for p in pts], Vector(side).normalized()
    t, rings, c = bmesh.new(), [], len(P)
    for i, p in enumerate(P):
        d = P[(i + 1) % c] - P[i - 1] if closed else P[min(i + 1, c - 1)] - P[max(i - 1, 0)]
        nn = d.cross(S).normalized()
        rings.append([t.verts.new(p + S * w / 2 * u + nn * th / 2 * v) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for i in range(c if closed else c - 1):
        A, B = rings[i], rings[(i + 1) % c]
        for k in range(4):
            t.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k])).smooth = k in (0, 2)
    if not closed:
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
    with hard(a, 0.7):
        a.add(t, mat)


def wrap(a, p, q, r, mat, width=0.022, th=0.0011, n=14, tail=True):
    """Tape wound in a spiral round a pipe from p to q, each turn a bit over the last one."""
    p, q = Vector(p), Vector(q)
    M, ln = around(q - p, p), (q - p).length
    turns = max(1, int(ln / width))
    prof = [(0.0, 0.0)]
    for k in range(turns):
        prof += [(k * width + 0.0006, 0.8), ((k + 0.93) * width, 2.3)]
    prof += [(turns * width, 0.0)]
    t, G, seed = bmesh.new(), [], a.rng.uniform(0, 50)
    for i, (s, k) in enumerate(prof):
        ring = []
        for j in range(n + 1):
            g = 2 * PI * j / n
            rr = r + 0.0004 + th * k * (0.8 + 0.4 * noise.noise(Vector((s * 40, math.cos(g) * 2, math.sin(g) * 2 + seed))))
            z = s + (width * (j / n - 0.5) if 0 < i < len(prof) - 1 else 0)
            ring.append(t.verts.new(M @ Vector((math.cos(g) * rr, math.sin(g) * rr, max(0.0, min(ln, z))))))
        G.append(ring)
    for A, B in zip(G, G[1:]):
        for j in range(n):
            t.faces.new((A[j], A[j + 1], B[j + 1], B[j])).smooth = True
    with hard(a, 0.6):
        a.add(t, mat)
    if tail:  # the end that came loose
        e = (turns - 0.5) * width

        def fn(u, v, w):
            g, rr = 0.4 + 1.1 * u, r + th * 1.6 + 0.016 * u ** 2 + w * 0.0008
            return M @ Vector((math.cos(g) * rr, math.sin(g) * rr, e + (v - 0.5) * width * (1 - 0.15 * u)))
        shell(a, fn, 5, 1, mat)


def block(a, size, loc, mat="concrete", rot=(0, 0, 0), chips=4, rough=0.004, bevel=0.010, grid=0.06, chip=0.035):
    """Cast concrete: uneven faces, rounded edges, broken upper corners."""
    t = bmesh.new()
    bmesh.ops.create_cube(t, size=1.0)
    bmesh.ops.scale(t, vec=size, verts=t.verts)
    bmesh.ops.bevel(t, geom=[e for e in t.edges if e.calc_face_angle(0.0) > 0.6], offset=bevel, segments=2, affect="EDGES", profile=0.5)
    for i in range(3):
        n = max(1, round(size[i] / grid))
        for k in range(1, n):
            c, nn = Vector(), Vector()
            c[i], nn[i] = (k / n - 0.5) * size[i], 1
            bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=c, plane_no=nn)
    off = Vector([a.rng.uniform(0, 30) for _ in range(3)])
    for v in t.verts:
        v.co += Vector(noise.noise_vector(v.co * 9 + off)) * rough
    for f in t.faces:
        f.smooth = True
    for _ in range(chips):
        s = Vector((a.rng.choice((-1, 1)), a.rng.choice((-1, 1)), 1))
        nn = Vector([s[i] * a.rng.uniform(0.6, 1.0) for i in range(3)])
        nn[a.rng.choice((0, 1, 2, 2))] *= a.rng.uniform(0.15, 0.5)  # along this edge the chip runs longer
        nn.normalize()
        corner = Vector([s[i] * size[i] / 2 for i in range(3)])
        r = bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=corner - nn * a.rng.uniform(0.4, 1.0) * chip, plane_no=nn, clear_outer=True)
        cut = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_valid]
        if len(cut) >= 3:
            for f in bmesh.ops.holes_fill(t, edges=cut, sides=0)["faces"]:
                f.smooth = False
    a.add(t, mat, loc, rot)


def smooth_pts(pts, steps=6):
    P, Q, c = [Vector(p) for p in pts], [], len(pts)
    for i in range(c - 1):
        p0, p1, p2, p3 = (P[max(0, min(c - 1, k))] for k in (i - 1, i, i + 1, i + 2))
        for s in range(steps):
            u = s / steps
            Q.append(0.5 * ((2 * p1) + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    return Q + [P[-1]]


class Path:
    def __init__(self, pts):
        self.P, self.L = [Vector(p) for p in pts], [0.0]
        for p, q in zip(self.P, self.P[1:]):
            self.L.append(self.L[-1] + (q - p).length)
        self.len = self.L[-1]

    def on(self, s):
        s = min(max(s, 0.0), self.len)
        i = next((k for k in range(len(self.P) - 1) if self.L[k + 1] >= s), len(self.P) - 2)
        return self.P[i].lerp(self.P[i + 1], (s - self.L[i]) / max(self.L[i + 1] - self.L[i], 1e-6))

    def along(self, s, d=0.004):
        return (self.on(s + d) - self.on(s - d)).normalized()


def twisted_rope(a, pts, r, mat="rope", step=0.011, pitch=0.075, segs=9):
    """Three-strand rope as real geometry: the section is a three-lobed ring that turns along the path."""
    w, up, rings = Path(pts), None, []
    n = max(2, int(w.len / step))
    for i in range(n + 1):
        s = w.len * i / n
        d = w.along(s, 0.012)
        up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
        side, tw = d.cross(up), 2 * PI * s / pitch
        rings.append([w.on(s) + (up * math.cos(g + tw) + side * math.sin(g + tw)) * r * (1 + 0.11 * math.cos(3 * g)) for g in [2 * PI * k / segs for k in range(segs)]])
    loft(a, rings, mat)


def link(a, c, d, side, ln, w, r, mat, segs=6):
    """One chain link: long along d, flat towards side."""
    d, s = Vector(d).normalized(), Vector(side)
    s = (s - d * s.dot(d)).normalized()
    c, h, rr = Vector(c), ln / 2 - w / 2, w / 2 - r
    P = [c + d * (e * h + math.sin(g) * rr) + s * math.cos(g) * rr for e, g0 in ((1, 0), (-1, PI)) for g in [g0 + PI * i / 4 for i in range(5)]]
    a.tube(P, r, mat, segs=segs, closed=True)


def chain(a, pts, mat, ln=0.04, w=0.026, r=0.0035, segs=6):
    """Links that hang in each other along the path."""
    p = Path(smooth_pts(pts, 10) if len(pts) > 2 else pts)
    n = max(1, round(p.len / (ln - 2 * r)))
    s0 = None
    for i in range(n):
        s = p.len * (i + 0.5) / n
        d = p.along(s)
        s0 = d.orthogonal().normalized() if s0 is None else (s0 - d * s0.dot(d)).normalized()
        link(a, p.on(s), d, s0 if i % 2 else d.cross(s0), ln, w, r, mat, segs)


def relief(a, text, size, depth, mat, M):
    """Raised figures on the plane z = 0 of the frame M."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.resolution_u = text, size, depth / 2, 2
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    t = bmesh.new()
    t.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o)
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-5)
    for f in t.faces:
        f.smooth = False
    with at(a, M):
        a.add(t, mat, (0, 0, depth / 2 - 0.0004))


def rrect(w, h, r, n=3):
    """Outline of a rounded rectangle, counter-clockwise."""
    P = []
    for cx, cy, g0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, PI / 2), (-w / 2 + r, -h / 2 + r, PI), (w / 2 - r, -h / 2 + r, 1.5 * PI)):
        P += [(cx + r * math.cos(g0 + PI / 2 * i / n), cy + r * math.sin(g0 + PI / 2 * i / n)) for i in range(n + 1)]
    return P


def rag(a, p, along, w, l1, l2, mat="cloth_canvas", thick=0.0025, r=0.02):
    """A cloth that hangs over a rail of radius r; p: top of the rail, along: its direction."""
    p, d = Vector(p), Vector(along).normalized()
    s, ph, tot = d.cross(Z), a.rng.uniform(0, 6), l1 + l2

    def fn(u, v, k):
        t = v * tot - l1
        q, sg = min(1.0, abs(t) / r), math.copysign(1, t)
        fold = (0.011 * math.sin(u * 13 + ph) + 0.005 * math.sin(u * 27 + 3 * v + ph)) * min(1, max(0, abs(t) - r) / 0.06)
        hem = 0.012 * math.sin(u * 7 + ph) * (1 if v in (0, 1) else 0)
        x = (u - 0.5) * w * (1 - 0.18 * min(1, abs(t) / 0.15))
        nrm = (Z * (1 - q) + s * sg * q).normalized()
        top = p - Z * r + (Z * math.cos(q * PI / 2) + s * sg * math.sin(q * PI / 2)) * (r + 0.002)
        return top + d * x - Z * (max(0, abs(t) - r) + hem) + s * sg * (abs(fold)) + nrm * thick * k
    shell(a, fn, 12, 18, mat)


# -- cast plates and home-made weights (shared by several assets) ----------------------------------------------------
def iron_plate(a, R, t, label="", hole=0.026, ribs=4, segs=44, mat="iron_plate"):
    """A cast-iron disc on the local Z axis, both faces alike."""
    h, rec, hub, rim = t / 2, t * 0.24, max(hole + 0.016, R * 0.24), R - max(0.016, R * 0.13)
    side = [(hole, -h), (hub, -h), (hub + 0.004, -h + rec), (rim - 0.005, -h + rec), (rim, -h), (R - 0.004, -h), (R, -h + 0.004)]
    turn(a, side + [(r, -z) for r, z in reversed(side)] + [side[0]], (0, 0, 0), mat, segs=segs)
    m = (hub + rim) / 2
    for M in (ID, rotm("X", 180)):
        with at(a, M):
            for g in [math.radians(v) for v in {0: (), 2: (0, 180), 4: (28, -28, 152, 208)}[ribs]]:  # clear of the figures
                a.box((rim - hub + 0.004, max(0.006, R * 0.05), rec), (math.cos(g) * m, math.sin(g) * m, h - rec * 0.62), mat, rot=(0, 0, g), bevel=0.0015)
            if label:
                relief(a, label, R * 0.42, 0.004, "iron_relief", move(0, m + 0.004, h - rec))
                relief(a, "KG", R * 0.28, 0.004, "iron_relief", move(0, -m - 0.002, h - rec))


def tin_disc(a, R, t, label="", hole=0.026, segs=44):
    """Concrete cast in the lid of a drum: a tin ring with beads, rough faces, hand-painted figures."""
    h = t / 2
    turn(a, [(R - 0.006, -h + 0.004), (R - 0.003, -h), (R, -h + 0.003), (R, -h * 0.5), (R + 0.003, -h * 0.4), (R, -h * 0.3), (R, h * 0.3), (R + 0.003, h * 0.4),
             (R, h * 0.5), (R, h - 0.003), (R - 0.003, h), (R - 0.006, h - 0.004)], (0, 0, 0), "tin_drum", segs=segs)
    rr = [hole, hole + 0.022, R * 0.45, R * 0.7, R * 0.88, R - 0.0045]
    off, t_, rings = Vector([a.rng.uniform(0, 20) for _ in range(3)]), bmesh.new(), []
    for sg in (1, -1):
        for r in (rr if sg > 0 else rr[::-1]):
            amp, ring = 0.0 if r in (rr[0], rr[-1]) else 0.0035, []
            for p in circle(r, segs):
                ring.append(t_.verts.new((p.x, p.y, sg * (h - 0.006 + amp * (noise.noise(p * 22 + off * sg) + 0.5 * noise.noise(p * 60 + off))))))
            rings.append(ring)
    for i, A in enumerate(rings):
        if i == len(rr) - 1:
            continue  # the outer side is hidden behind the tin
        B = rings[(i + 1) % len(rings)]
        for k in range(segs):
            t_.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
    with hard(a, 0.8):
        a.add(t_, "concrete")
    turn(a, [(hole - 0.001, -h + 0.001), (hole + 0.004, -h + 0.001), (hole + 0.004, h - 0.001), (hole - 0.001, h - 0.001), (hole - 0.001, -h + 0.001)], (0, 0, 0), "steel_rusty", segs=14)
    if label:
        for M in (ID, rotm("Y", 180)):
            relief(a, label, R * 0.42, 0.0012, "paint_hand", M @ move(0, R * 0.70, h - 0.0052) @ rotm("Z", 6))


REPORT = []


def note(*x):
    REPORT.append(" ".join(str(i) for i in x))


# == gym ==============================================================================================================
def pole_foot(a, x, y, r, size=0.34, high=0.16, post="blue_faded"):
    """Chipped concrete foot (3 cm deep in the ground) with a bolted base plate and four ribs."""
    block(a, (size, size, high + 0.03), (x, y, high / 2 - 0.015), chips=4, chip=0.05)
    a.box((r * 4.4, r * 4.4, 0.010), (x, y, high + 0.005), post, bevel=0.002, rot=(0, 0, a.rng.uniform(-0.03, 0.03)))
    for sx in (1, -1):
        for sy in (1, -1):
            b = Vector((x + sx * r * 1.65, y + sy * r * 1.65, high + 0.010))
            a.cyl(0.011, 0.003, b + Z * 0.0015, "steel_rusty", segs=12)
            a.cyl(0.005, 0.030, b + Z * 0.012, "steel_rusty", segs=8)
            a.bolt(b + Z * 0.003, r=0.0085)
    weld_ring(a, (x, y, high + 0.012), Z, r + 0.001, 0.005)
    for d in (X, -X, Y, -Y):
        gusset(a, Vector((x, y, high + 0.010)) + d * (r - 0.002), d, Z, r * 1.1, 0.10, post)


def pull_up_bars():
    a = Asset("SM_Dorm_Gym_PullUpBars", seed=11)
    r, br, x0, hi, lo = 0.038, 0.017, 1.42, 2.35, 2.05
    style("bar_blue", like="blue_faded", zones=[
        zone((-0.98, 0, hi), (0.17, 0.1, 0.1), BRIGHT), zone((-0.42, 0, hi), (0.19, 0.1, 0.1), BRIGHT),
        zone((0.45, 0, lo), (0.17, 0.1, 0.1), BRIGHT), zone((1.00, 0, lo), (0.16, 0.1, 0.1), BRIGHT)])
    style("post_blue", like="blue_faded", zones=[
        zone((0, 0, 1.15), (0.2, 0.2, 0.22), BRIGHT, k=0.55), zone((-x0, 0, 1.2), (0.2, 0.2, 0.2), HAND_GRIME), zone((x0, 0, 1.1), (0.2, 0.2, 0.25), HAND_GRIME)])
    for x, top in ((-x0, hi + 0.09), (0.0, hi + 0.09), (x0, lo + 0.09)):
        pole_foot(a, x, 0, r, post="post_blue")
        pipe(a, (x, 0, 0.16), (x, 0, top), r, "post_blue", 18)
        turn(a, [(0, 0.010), (r * 0.6, 0.009), (r + 0.002, 0.003), (r + 0.002, -0.006), (0, -0.006)], (x, 0, top + 0.004), "post_blue", segs=18)
        weld_ring(a, (x, 0, top - 0.003), Z, r + 0.001, 0.0035)
    for xa, xb, z in ((-x0 - 0.13, 0.0, hi), (0.0, x0 + 0.07, lo)):  # the bars sag a little
        with dens(a, 1.5), hard(a, 1.2):
            a.tube([(xa + (xb - xa) * i / 12, 0.0, z - 0.007 * math.sin(PI * i / 12)) for i in range(13)], br, "bar_blue", segs=16)
    for x, z, dirs in ((-x0, hi, (1, -1)), (0, hi, (-1,)), (0, lo, (1,)), (x0, lo, (-1, 1))):
        for d in dirs:
            c, v = Vector((x, 0, z)), X * d
            a.cyl(br + 0.006, 0.030, c + v * (r + 0.008), "post_blue", rot=(0, PI / 2, 0), segs=16, bevel=0.002)
            weld_ring(a, c + v * (r + 0.001), X, br + 0.008, 0.005)
            weld_ring(a, c + v * (r + 0.024), X, br + 0.003, 0.003)
            if abs(x + d * 0.2) > x0 + 0.1:
                continue  # no plate under the short overhang
            c = c - Z * (br - 0.002) + v * (r - 0.002)
            gusset(a, c, v, -Z, 0.15, 0.17, "post_blue")
            for s in (0.005, -0.005):
                weld_line(a, c + Y * s + v * 0.025, c + Y * s + v * 0.15, 0.0028)
                weld_line(a, c + Y * s - Z * 0.02, c + Y * s - Z * 0.168, 0.0028)
    wrap(a, (0.63, 0, lo - 0.0065), (0.80, 0, lo - 0.0068), br, "grip_tape", width=0.024)
    wrap(a, (-0.76, 0, hi - 0.007), (-0.66, 0, hi - 0.007), br, "cloth_tape", width=0.024)
    # steps of rebar welded to the middle post, the upper one bent by years of boots
    for z, d, b in ((0.48, 1, 0.0), (0.80, -1, 0.02)):
        a.tube(smooth_pts([(d * (r - 0.004), 0, z), (d * 0.10, 0, z), (d * 0.155, 0, z - b), (d * 0.175, 0, z + 0.025)], 4), 0.009, "steel_rusty", segs=8)
        for k in range(5):
            weld_ring(a, (d * (0.055 + 0.018 * k), 0, z - (b * 0.4 if k > 3 else 0)), (1, 0.5, 0), 0.0085, 0.0016, 8)
        weld_ring(a, (d * (r + 0.002), 0, z), X, 0.011, 0.004, 10)
    # repair: the right post cracked and was splinted with angle iron and twisted wire
    for s in (1, -1):
        a.box((0.030, 0.005, 0.40), (x0, s * (r + 0.004), 1.02), "steel_rusty", bevel=0.001, rot=(0, 0.03 * s, 0))
        a.box((0.005, 0.024, 0.40), (x0 + 0.0135, s * (r + 0.011), 1.02), "steel_rusty", bevel=0.001, rot=(0, 0.03 * s, 0))
    for z in (0.88, 1.02, 1.16):
        for dz in (-0.005, 0.0, 0.005):
            P = []
            for i in range(20):
                g = 2 * PI * i / 20
                k = r + 0.004 + 0.021 * max(0, (abs(math.sin(g)) - 0.80) / 0.20) ** 0.5
                P.append((x0 + k * math.cos(g), k * math.sin(g), z + dz + 0.003 * math.sin(g + z * 9)))
            a.tube(P, 0.0024, "steel", segs=5, closed=True)
        a.tube([(x0 - 0.041, 0.006, z), (x0 - 0.050, 0.0, z + 0.006), (x0 - 0.059, -0.006, z - 0.004), (x0 - 0.070, 0.004, z - 0.012)], 0.0032, "steel", segs=5)
    # climbing rope tied to the overhang on the left
    xr, q = -x0 - 0.092, br + 0.011
    for k in range(4):
        a.tube([(xr - 0.033 + k * 0.022 + 0.004 * math.sin(g), q * math.cos(g), hi + q * math.sin(g)) for g in [2 * PI * i / 12 for i in range(12)]], 0.0115, "rope", segs=8, closed=True)
    a.tube(smooth_pts([(xr - 0.042, -0.026, hi - 0.004), (xr - 0.012, -0.040, hi - 0.012), (xr + 0.030, -0.036, hi + 0.004)], 4), 0.011, "rope", segs=8)
    rope = [(xr, -0.030, hi - 0.004), (xr - 0.002, -0.026, hi - 0.06), (xr + 0.004, -0.010, hi - 0.35), (xr - 0.004, 0.006, hi - 0.8), (xr + 0.004, 0.010, 0.94), (xr, 0.004, 0.72), (xr + 0.008, 0.0, 0.60)]
    twisted_rope(a, smooth_pts(rope, 8), 0.0135)
    for z in (1.52, 0.78):  # grip knots
        for k in range(3):
            a.tube([(xr + 0.002 + p.x, 0.007 + p.y, z + 0.016 * math.sin(2 * PI * (i / 12 + k / 3))) for i, p in enumerate(circle(0.017, 12))], 0.0115, "rope", segs=7, closed=True)
    wrap(a, (xr + 0.004, 0.002, 0.625), (xr + 0.002, 0.003, 0.672), 0.0150, "duct_tape", width=0.022, n=12, tail=False)
    for k in range(11):  # frayed end
        g, s = k * 2.4, 0.004 + 0.0011 * k
        c, d = Vector((xr + 0.008, 0, 0)), Vector((math.cos(g), math.sin(g), 0))
        a.tube([c + d * s * 0.6 + Z * 0.61, c + d * s * 1.4 + Z * 0.565, c + d * s * 2.4 + Z * (0.53 + 0.02 * math.sin(k * 5))], 0.0026, "rope", segs=4)
    note("PullUpBars: bar centres z", hi, "(x -1.55..0) and", lo, "(x 0..1.49), posts at x -1.42, 0, 1.42")
    return a, 2048, dict(cam=(0.55, -1.35, 0.3)), [("grip", (0.35, 0, 2.12), 0.42, (0.5, -1, -0.15)), ("feet", (0.0, 0, 0.45), 0.5, (0.6, -1, 0.45)),
                                                   ("rope", (-1.45, 0, 2.2), 0.35, (-0.5, -1, 0.2)), ("splint", (1.42, 0, 1.02), 0.28, (-0.8, -1, 0.2))]


def parallel_bars():
    a = Asset("SM_Dorm_Gym_ParallelBars", seed=12)
    r, pr, zc, yp, bx = 0.021, 0.026, 1.229, 0.82, 0.275
    style("par_bar", like="blue_faded", a="#5E7F78", b="#486660", zones=[z for s in (1, -1) for z in (
        zone((s * bx, -0.30, zc), (0.1, 0.22, 0.1), BRIGHT), zone((s * bx, 0.36, zc), (0.1, 0.16, 0.1), BRIGHT))])
    style("par_post", like="blue_faded", a="#5E7F78", b="#486660", zones=[zone((0, 0, 1.0), (1, 2, 0.1), HAND_GRIME, k=0.4)])
    pots = {(1, 1): "paint_white", (1, -1): "paint_orange", (-1, 1): "steel_rusty", (-1, -1): "tin"}
    for s in (1, -1):
        x = s * bx
        with dens(a, 1.5), hard(a, 1.2):
            a.tube([(x, -1.10 + 2.2 * i / 14, zc - 0.004 * math.sin(PI * i / 14)) for i in range(15)], r, "par_bar", segs=16)
        for e in (1, -1):
            end = frame((0, e, 0))
            if (s, e) == (1, -1):  # this cap is gone: the open end of the pipe
                turn(a, [(0, 0), (r - 0.004, 0), (r - 0.004, 0.005), (r + 0.0006, 0.005), (r + 0.0006, -0.002)], (x, e * 1.1003, zc), "steel_rusty", rot=end, segs=16)
                a.cyl(r - 0.0045, 0.001, (x, e * 1.1008, zc), "black_paint", rot=(PI / 2, 0, 0), segs=16)
            else:
                turn(a, [(r, -0.045), (r + 0.004, -0.044), (r + 0.004, 0.004), (r - 0.002, 0.009), (0, 0.010)], (x, e * 1.10, zc), "rubber", rot=end, segs=16)
            # a foot cast in an old paint bucket
            y, br, bh = e * yp, 0.135, 0.17
            turn(a, [(br - 0.018, -0.02), (br - 0.014, 0.01), (br - 0.006, bh * 0.45), (br - 0.002, bh * 0.5), (br - 0.005, bh * 0.55), (br, bh - 0.008), (br + 0.005, bh - 0.004),
                     (br + 0.003, bh), (br - 0.003, bh - 0.004), (br - 0.006, bh - 0.02)], (x, y, 0), pots[(s, e)], segs=20)
            rings, off = [], a.rng.uniform(0, 9)
            for rr, z in ((br - 0.012, bh - 0.06), (br - 0.003, bh - 0.016), (br * 0.7, bh - 0.011), (br * 0.4, bh - 0.006), (pr, bh - 0.001)):
                rings.append([(x + p.x, y + p.y, z + 0.006 * noise.noise(Vector((p.x * 25, p.y * 25, off)))) for p in circle(rr, 20)])
            loft(a, rings, "concrete")
            top = zc - r * 0.5
            pipe(a, (x, y, bh - 0.03), (x, y, top), pr, "par_post", 16)
            weld_ring(a, (x, y, top - 0.004), Z, pr + 0.001, 0.005)
            for d in (Y, -Y):
                c = Vector((x, y, zc - r + 0.002)) + d * (pr - 0.002)
                gusset(a, c, d, -Z, 0.085, 0.10, "par_post")
                for q in (0.005, -0.005):
                    weld_line(a, c + X * q + d * 0.02, c + X * q + d * 0.085, 0.0026)
                    weld_line(a, c + X * q - Z * 0.02, c + X * q - Z * 0.10, 0.0026)
        # cross of flat bar on the outside, bolted in the middle
        xo = x + s * (pr + 0.004)
        for k, (za, zb) in enumerate(((0.30, 0.98), (0.98, 0.30))):
            ox = xo + s * 0.006 * k
            beam(a, (ox, -yp - 0.03, za), (ox, yp + 0.03, zb), 0.005, 0.030, "steel_rusty" if (s, k) == (1, 1) else "par_post", bevel=0.001)
            sl = (zb - za) / (2 * yp + 0.06) * 0.03
            for y, z in ((-yp, za + sl), (yp, zb - sl)):
                a.bolt((ox + s * 0.0025, y, z), normal=(s, 0, 0), r=0.010)
        a.cyl(0.016, 0.004, (xo + s * 0.0095, 0, 0.64), "steel", rot=(0, PI / 2, 0), segs=14)
        a.bolt((xo + s * 0.0115, 0, 0.64), normal=(s, 0, 0), r=0.011)
        a.bolt((xo - s * 0.0025, 0, 0.64), normal=(-s, 0, 0), r=0.011)
    for e in (1, -1):  # low ties between the two sides
        pipe(a, (-bx, e * yp, 0.33), (bx, e * yp, 0.33), 0.015, "par_post", 12)
        for s in (1, -1):
            weld_ring(a, (s * (bx - pr), e * yp, 0.33), X, 0.017, 0.004, 10)
    # one tie cracked: a timber is lashed over it
    beam(a, (-0.35, yp + 0.048, 0.335), (0.34, yp + 0.048, 0.322), 0.042, 0.075, "wood_weathered", bevel=0.005)
    for s in (1, -1):
        for k in range(5):
            P = [(s * bx + x, yp + 0.0225 + y, 0.305 + 0.0115 * k + 0.004 * math.sin(i + k)) for i, (x, y) in enumerate(rrect(0.078, 0.108, 0.030, 3))]
            a.tube(P, 0.0055, "rope", segs=6, closed=True)
        a.tube(smooth_pts([(s * bx + 0.030, yp + 0.074, 0.335), (s * bx + 0.034, yp + 0.084, 0.30), (s * bx + 0.036, yp + 0.084, 0.24), (s * bx + 0.030, yp + 0.088, 0.20)], 4), 0.005, "rope", segs=6)
    wrap(a, (-bx, -0.08, zc - 0.004), (-bx, 0.12, zc - 0.004), r, "grip_tape", width=0.025)
    wrap(a, (bx, 0.05, zc - 0.004), (bx, 0.15, zc - 0.004), r, "cloth_tape", width=0.025, tail=False)
    rag(a, (bx, 0.64, zc + r - 0.003), Y, 0.20, 0.20, 0.26, r=r)
    note("ParallelBars: top of the bars z 1.25, bar centres x +-0.275, y -1.10..1.10, posts y +-0.82")
    return a, 2048, dict(cam=(1.0, -1.1, 0.6)), [("grip", (0.1, 0.0, 1.2), 0.45, (1, -1, 0.5)), ("foot", (0.1, 0.82, 0.3), 0.42, (0.5, 1, 0.45)), ("side", (0.27, 0.2, 0.75), 0.75, (1, -0.4, 0.2))]


BAR = Vector((0.0, 0.48, 0.98))  # middle of the barbell when it lies in the hooks
HOOK_X = 0.50


def bench():
    a = Asset("SM_Dorm_Gym_Bench", seed=13)
    style("frame", like="black_paint", a="#3B4A55", b="#2C3943", wear=0.7, rust=0.45)
    T = 0.050
    uy = BAR.y + 0.0175 + 0.003 + T / 2
    L0, L1, W, H, ztop = -0.62, 0.56, 0.29, 0.065, 0.455
    zc, off = ztop - H / 2, Vector((3.1, 7.7, 1.3))

    def crown(x, y, half):
        k = min(1.0, abs(x) / half)
        return 0.010 * (1 - k ** 2) - 0.014 * math.exp(-((y - 0.15) / 0.28) ** 2) * (1 - k ** 4) + 0.006 * noise.noise(Vector((x * 16, y * 16, 0)) + off)

    def sect(y, grow=0.0):
        """Outline of the padding at y: crowned, sat down in the middle, round at the ends."""
        e = min(1.0, (min(y - L0, L1 - y) + 0.0005) / 0.035)
        e = math.sqrt(max(0.0, 1 - (1 - e) ** 2))
        w, h = W - 0.05 * (1 - e), max(0.006, H * (0.35 + 0.65 * e))
        base, Q = rrect(w, h, min(0.022, h * 0.45), 3), []
        for i, (x, z) in enumerate(base):
            x2, z2 = base[(i + 1) % len(base)]
            m = 6 if abs(x2 - x) > 0.1 else 1
            Q += [(x + (x2 - x) * k / m, z + (z2 - z) * k / m) for k in range(m)]
        P = []
        for x, z in Q:
            d = Vector((x / w, 0, z / h * (1.6 if abs(x) < w * 0.45 else 1))).normalized()
            p = Vector((x + 0.003 * noise.noise(Vector((z * 20, y * 14, 5)) + off), y, zc + z))
            if z > 0:
                p.z += crown(x, y, w / 2) * min(1, z / (h / 2))
            P.append(p + d * grow)
        return P

    def top(x, y):
        P = sorted([(p.x, p.z) for p in sect(y) if p.z > zc + 0.012])
        for (xa, za), (xb, zb) in zip(P, P[1:]):
            if xa <= x <= xb and xb > xa:
                return za + (zb - za) * (x - xa) / (xb - xa)
        return P[0][1] if x < 0 else P[-1][1]

    ys = [L0, L0 + 0.008, L0 + 0.02, L0 + 0.038] + [L0 + 0.038 + (L1 - L0 - 0.076) * i / 22 for i in range(1, 22)] + [L1 - 0.038, L1 - 0.02, L1 - 0.008, L1]
    loft(a, [sect(y) for y in ys], "leather_old")
    for lev in (0.22, -0.27):  # piping round the edge
        P = [(max(p.x for p in sect(y)) - 0.001, y, zc + lev * H) for y in ys[2:-2]]
        P += [(min(p.x for p in sect(y)) + 0.001, y, zc + lev * H) for y in reversed(ys[2:-2])]
        a.tube(P, 0.0036, "leather_old", segs=6, closed=True)
    for s in (1, -1):  # stitches along it
        for k in range(58):
            y = L0 + 0.06 + k * 0.0185
            if abs(y + 0.36) < 0.09 and s > 0:
                continue
            x = s * (W / 2 - 0.026)
            a.box((0.0016, 0.0105, 0.0016), (x, y, top(x, y) + 0.0003), "thread", bevel=0, rot=(0, 0, a.rng.uniform(-0.1, 0.1)))
    for y0 in (-0.10, 0.28):  # cross seams
        a.tube([p + Z * 0.0002 for p in sect(y0, 0.0004)], 0.0026, "leather_old", segs=5, closed=True)
        for k in range(13):
            for dy in (0.008, -0.008):
                x = -0.115 + k * 0.019
                a.box((0.0105, 0.0016, 0.0016), (x, y0 + dy, top(x, y0 + dy) + 0.0003), "thread", bevel=0)
    # duct tape round the pad, two strips crossing near the head and one at the foot
    for y0, w, sk in ((0.43, 0.05, 0.0), (0.395, 0.048, 0.10), (-0.52, 0.05, -0.05)):
        rings = []
        for dy, g in ((-0.5, 0.0), (-0.48, 1.0), (-0.16, 1.0), (0.16, 1.0), (0.48, 1.0), (0.5, 0.0)):
            rings.append([Vector((p.x, p.y + sk * p.x, p.z)) for p in sect(y0 + dy * w, 0.0002 + g * (0.0030 if sk > 0 else 0.0016))])
        loft(a, rings, "duct_tape", cap=False)
    # the tear: foam swells out between ragged leather lips
    tx, ty, tr = 0.080, -0.36, 0.25
    foam = bmesh.new()
    bmesh.ops.create_icosphere(foam, subdivisions=3, radius=1.0)
    for v in foam.verts:
        v.co = Vector((v.co.x * 0.033, v.co.y * 0.072, v.co.z * 0.017)) * (1 + 0.35 * noise.noise(v.co * 2.6 + Vector((9, 2, 4))))
    a.add(foam, "foam", (tx, ty, top(tx, ty) + 0.0015), (0.0, 0.10, tr), smooth=True)
    lip = []
    for i in range(26):
        g = 2 * PI * i / 26
        k = 1 + 0.16 * (1 if i % 2 else -1) * a.rng.uniform(0.4, 1.2)
        p = rotm("Z", math.degrees(tr)) @ Vector((0.034 * math.cos(g) * k, 0.076 * math.sin(g) * k, 0))
        lip.append((tx + p.x, ty + p.y, top(tx + p.x, ty + p.y) + 0.002 + a.rng.uniform(0, 0.003)))
    a.tube(lip, 0.0042, "leather_old", segs=6, closed=True)
    for sx, sy in ((1, 0.2), (-1, -0.25)):
        def flap(u, v, w, sx=sx, sy=sy):
            x, y = tx + sx * (0.034 + 0.020 * u), ty + sy * 0.1 + (v - 0.5) * 0.055 * (1 - 0.7 * u)
            return Vector((x, y, top(x, y) + 0.003 + 0.012 * math.sin(u * 2.4) + 0.0018 * w))
        shell(a, flap, 4, 3, "leather_old")
    # plywood under the pad, spine, foot leg
    with dens(a, 0.6):
        a.box((W - 0.03, L1 - L0 - 0.04, 0.016), (0, (L0 + L1) / 2, zc - H / 2 - 0.008), "wood_pale", bevel=0.002)
    zs = zc - H / 2 - 0.016 - T / 2
    beam(a, (0, L0 + 0.06, zs), (0, uy, zs), T, T, "frame", bevel=0.005)
    for y in (-0.42, -0.02, 0.36):
        a.box((0.21, 0.034, 0.006), (0, y, zs + T / 2 - 0.003), "frame", bevel=0.001)
        for s in (1, -1):
            a.bolt((s * 0.085, y, zs + T / 2 - 0.006), normal=(0, 0, -1), r=0.009)
            gusset(a, (s * T / 2, y, zs + T / 2 - 0.006), (s, 0, 0), (0, 0, -1), 0.06, 0.035, "frame", 0.004)
    yf = L0 + 0.13
    beam(a, (0, yf - 0.03, 0.053), (0, yf, zs - T / 2 + 0.002), T, T, "frame", up=Y, bevel=0.005)
    beam(a, (-0.21, yf - 0.03, 0.030), (0.21, yf - 0.03, 0.030), T, T, "frame", bevel=0.005)
    for s in (1, -1):
        a.box((0.050, 0.060, 0.060), (s * 0.190, yf - 0.03, 0.030), "rubber", bevel=0.006)
        weld_line(a, (s * T / 2, yf - 0.055, 0.056), (s * T / 2, yf - 0.005, 0.056), 0.0035)
        weld_line(a, (-T / 2, yf + s * T / 2, zs - T / 2), (T / 2, yf + s * T / 2, zs - T / 2), 0.0035)
    gusset(a, (0, yf + T / 2 - 0.004, zs - T / 2 + 0.001), Y, -Z, 0.09, 0.09, "frame")
    # cross foot, middle stub and the two uprights
    zb = 0.030
    beam(a, (-HOOK_X - 0.11, uy, zb), (HOOK_X + 0.11, uy, zb), T, T, "frame", bevel=0.005)
    beam(a, (0, uy, zb + T / 2 - 0.002), (0, uy, zs + T / 2), T, T, "frame", up=Y, bevel=0.005)
    beam(a, (-HOOK_X, uy + T / 2 + 0.012, 0.30), (HOOK_X, uy + T / 2 + 0.012, 0.30), 0.026, 0.032, "steel_rusty", bevel=0.003)
    top_z = BAR.z + 0.16
    for s in (1, -1):
        x = s * HOOK_X
        beam(a, (x, uy, zb + T / 2 - 0.002), (x, uy, top_z), T, T, "frame", up=Y, bevel=0.005)
        a.box((T + 0.004, T + 0.004, 0.006), (x, uy, top_z + 0.003), "frame", bevel=0.002)
        for d in (1, -1):
            weld_line(a, (x + d * T / 2, uy - T / 2, zb + T / 2), (x + d * T / 2, uy + T / 2, zb + T / 2), 0.004)
            weld_line(a, (x - T / 2, uy + d * T / 2, zb + T / 2), (x + T / 2, uy + d * T / 2, zb + T / 2), 0.004)
            a.bolt((x + s * 0.078, uy + d * 0.048, 0.008), r=0.009)
        a.box((0.10, 0.14, 0.008), (x + s * 0.06, uy, 0.004), "frame", bevel=0.002)
        # back stay
        beam(a, (x, uy + 0.30, 0.020), (x, uy + 0.015, 0.62), 0.034, 0.034, "frame", up=Y, bevel=0.004)
        beam(a, (x, uy, 0.030), (x, uy + 0.30, 0.022), 0.028, 0.028, "frame", bevel=0.003)
        a.box((0.08, 0.10, 0.007), (x, uy + 0.305, 0.0035), "frame", bevel=0.002)
        weld_line(a, (x - 0.017, uy + T / 2 + 0.001, 0.636), (x + 0.017, uy + T / 2 + 0.001, 0.636), 0.004)
        # J hook bent from flat bar and a lower safety hook
        for hz, ln in ((BAR.z, 0.036), (BAR.z - 0.22, 0.026)):
            yy, R = BAR.y, 0.0175
            P = [(x, yy + R, hz + 0.10), (x, yy + R, hz + 0.05), (x, yy + R, hz)]
            P += [(x, yy + R * math.cos(g), hz - R * math.sin(g)) for g in [PI * i / 8 for i in range(1, 8)]]
            P += [(x, yy - R, hz), (x, yy - R, hz + ln * 0.6), (x, yy - R - 0.005, hz + ln), (x, yy - R - 0.014, hz + ln + 0.010)]
            strap(a, P, X, 0.046, 0.006, "hook")
            for d in (1, -1):
                weld_line(a, (x + d * 0.023, yy + R + 0.002, hz + 0.005), (x + d * 0.023, yy + R + 0.002, hz + 0.095), 0.0034)
            a.bolt((x, yy + R - 0.003, hz + 0.078), normal=(0, -1, 0), r=0.009)
            gusset(a, (x, yy + R + 0.003, hz - 0.014), -Y, -Z, 0.026, 0.040, "hook")
    rag(a, (-0.27, uy + T / 2 + 0.012, 0.316), X, 0.20, 0.17, 0.13, r=0.016)
    note("Bench: middle of the bar in the hooks", tuple(round(v, 4) for v in BAR), "hooks at x +-", HOOK_X, "pad top z", ztop)
    return a, 2048, dict(cam=(1.0, -1.15, 0.8)), [("pad", (0.0, -0.25, 0.45), 0.42, (0.6, -0.7, 0.9)), ("hook", (0.5, 0.5, 0.95), 0.2, (-0.9, -1, 0.45)), ("back", (0.0, 0.5, 0.45), 0.75, (-0.8, 1.1, 0.5))]


def barbell():
    a = Asset("SM_Dorm_Gym_Barbell", seed=14)
    for s in STYLES.values():
        s["dust"] = 0.12
    r, rs, segs = 0.014, 0.0245, 18

    def rod(x0, x1, mat):
        t, rings = bmesh.new(), []
        for i in range(5):
            rings.append([t.verts.new((x0 + (x1 - x0) * i / 4, p.x, p.y)) for p in circle(r, segs)])
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        with exact(a), dens(a, 2.4 if mat == "knurl" else 1.4):
            a.add(t, mat, pc=lambda v: v.co)
    # shaft: smooth centre, knurled grips with a smooth ring in them, smooth up to the collar
    cuts = (-0.66, -0.555, -0.395, -0.385, -0.17, -0.06, 0.06, 0.17, 0.385, 0.395, 0.555, 0.66)
    for i, (x0, x1) in enumerate(zip(cuts, cuts[1:])):
        rod(x0, x1, "knurl" if i % 2 else "shaft")
    wrap(a, (0.20, 0, 0), (0.30, 0, 0), r, "cloth_tape", width=0.023)
    R, L = frame(X), frame(-X)
    for M in (R, L):
        turn(a, [(r, 0.628), (r + 0.006, 0.628), (r + 0.008, 0.630), (r + 0.008, 0.636), (0.034, 0.640), (0.037, 0.642), (0.037, 0.655), (0.035, 0.657), (rs, 0.657)], (0, 0, 0), "shaft", rot=M, segs=24)
        turn(a, [(rs, 0.655), (rs, 0.80), (rs, 0.944), (rs - 0.003, 0.950), (0.010, 0.950), (0.008, 0.947), (0, 0.947)], (0, 0, 0), "shaft", rot=M, segs=20)
    # right: two cast plates and a screw collar
    with at(a, R @ move(0, 0, 0.681) @ rotm("Z", 14)):
        iron_plate(a, 0.205, 0.046, "20")
    with at(a, R @ move(0, 0, 0.7215) @ rotm("Z", -35)):
        iron_plate(a, 0.140, 0.033, "10", ribs=2)
    with at(a, R):
        turn(a, [(rs, 0.739), (0.040, 0.739), (0.043, 0.742), (0.043, 0.764), (0.040, 0.767), (rs, 0.767)], (0, 0, 0), "steel_dark", segs=20)
        a.tube([(0, 0.040, 0.753), (0, 0.066, 0.753)], 0.005, "steel", segs=8)
        a.tube([(-0.022, 0.066, 0.753), (0.022, 0.066, 0.753)], 0.0045, "steel", segs=8)
    # left: the concrete disc cast in a drum lid, a small iron plate, wire instead of a collar
    with at(a, L @ move(0, 0, 0.6895) @ rotm("Z", -20)):
        tin_disc(a, 0.202, 0.063, "20")
    with at(a, L @ move(0, 0, 0.7300) @ rotm("Z", 50)):
        iron_plate(a, 0.085, 0.016, "", ribs=0, segs=28)
    with at(a, L):
        for k in range(6):
            a.tube([p + Z * (0.742 + 0.0048 * k + 0.08 * p.y) for p in circle(rs + 0.003 + 0.001 * (k % 2), 16)], 0.0026, "steel_rusty", segs=5, closed=True)
        for s in (1, -1):
            a.tube([(s * 0.004 * math.cos(i * 1.3), rs + 0.002 + i * 0.0042, 0.755 + s * 0.004 * math.sin(i * 1.3)) for i in range(12)], 0.0025, "steel_rusty", segs=5)
    note("Barbell: along x, length 1.90, biggest radius 0.205, plates between |x| 0.658 and 0.739, grip radius 0.014")
    return a, 2048, dict(cam=(0.8, -1.3, 0.5)), [("iron", (0.75, 0, 0), 0.26, (1, -0.55, 0.25)), ("tin", (-0.75, 0, 0), 0.26, (-1, -0.7, 0.3)), ("knurl", (0.22, 0, 0), 0.10, (0.1, -1, 0.5))]


def dumbbells():
    a = Asset("SM_Dorm_Gym_Dumbbells", seed=15)
    style("rack", like="blue_faded", a="#6D6A5E", b="#55534A")
    zr, xr, r = 0.325, 0.075, 0.0145  # top of the rails, their distance from the middle, handle radius
    for s in (1, -1):  # angle iron rails on splayed legs
        a.box((0.005, 1.06, 0.034), (s * xr, 0, zr - 0.017), "rack", bevel=0.0012)
        a.box((0.030, 1.06, 0.005), (s * (xr - 0.0135), 0, zr - 0.0320), "rack", bevel=0.0012)
        for e in (1, -1):
            y = e * 0.49
            beam(a, (s * 0.165, y, 0.006), (s * xr, y, zr - 0.034), 0.030, 0.030, "rack", up=Y, bevel=0.003)
            weld_line(a, (s * xr - 0.014, y - e * 0.016, zr - 0.037), (s * xr + 0.014, y - e * 0.016, zr - 0.037), 0.0035)
            a.box((0.07, 0.07, 0.006), (s * 0.167, y, 0.003), "rack", bevel=0.0015)
            weld_ring(a, (s * 0.165, y, 0.008), Z, 0.021, 0.0035, 8)
        for y in (-0.31, -0.10, 0.115, 0.32):  # pegs of round bar keep the weights apart
            a.tube([(s * xr, y, zr - 0.012), (s * xr, y, zr + 0.022)], 0.004, "steel_rusty", segs=6)
            weld_ring(a, (s * xr, y, zr + 0.0005), Z, 0.0055, 0.0022, 7)
    for y in (-0.49, 0.49):
        a.box((0.27, 0.026, 0.005), (0, y, 0.125), "steel_rusty", bevel=0.001)
    beam(a, (0, -0.49, 0.137), (0, 0.49, 0.137), 0.030, 0.020, "steel_rusty", bevel=0.002)
    e0 = xr + 0.011  # inner side of the heads
    lie = lambda y, spin=0.0: move(0, y, zr + r) @ frame(X) @ rotm("Z", spin)

    def grip(mat, rad=r):
        with exact(a):
            turn(a, [(rad, -e0), (rad, -0.03), (rad, 0.03), (rad, e0)], (0, 0, 0), mat, segs=14)

    def ends():
        for s in (1, -1):
            with at(a, move(0, 0, s * e0) @ (ID if s > 0 else rotm("X", 180))):
                yield s
    # 1: cast hexagon
    with at(a, lie(-0.42, 10)):
        grip("knurl")
        for s in ends():
            d = 0.062
            a.cyl(0.058, d, (0, 0, d / 2), "iron_plate", segs=6, bevel=0.008)
            a.cyl(0.024, 0.006, (0, 0, -0.002), "iron_plate", segs=14, bevel=0.002)
            relief(a, "10", 0.05, 0.0035, "iron_relief", move(0, 0, d) @ rotm("Z", 80 * s))
    # 2: short bar with loose plates and a nut
    with at(a, lie(-0.205, 25)):
        grip("knurl")
        for s in ends():
            z = 0.0
            for R, t in ((0.076, 0.020), (0.076, 0.020), (0.056, 0.016)):
                with at(a, move(0, 0, z + t / 2) @ rotm("Z", 900 * z)):
                    iron_plate(a, R, t, "", hole=r, ribs=0, segs=24)
                z += t + 0.0005
            a.cyl(0.022, 0.014, (0, 0, z + 0.007), "steel", segs=6, bevel=0.002)
            a.cyl(r, 0.024, (0, 0, z + 0.012), "steel_rusty", segs=12)
    # 3: home-made, two food tins full of concrete
    with at(a, lie(0.005, -15)):
        grip("steel_rusty")
        for s in ends():
            R, d = 0.052, 0.105
            prof = [(r, 0.0005), (R - 0.004, 0.001), (R - 0.001, -0.002), (R + 0.002, 0.0), (R + 0.001, 0.005), (R - 0.001, 0.008)]
            for k in range(7):
                prof += [(R - 0.001, 0.026 + k * 0.008), (R - 0.0035, 0.030 + k * 0.008)]
            prof += [(R - 0.001, 0.086), (R - 0.001, d - 0.008), (R + 0.002, d - 0.004), (R + 0.0015, d), (R - 0.002, d), (R - 0.003, d - 0.010)]
            with at(a, rotm("X", 2.5)):
                turn(a, prof, (0, 0, 0), "tin" if s > 0 else "can_red", segs=22)
                a.cyl(R - 0.002, 0.006, (0, 0, d - 0.009), "concrete", segs=22)
                a.cyl(r - 0.002, 0.008, (0.001, 0, d - 0.004), "steel_rusty", segs=12)
                for g in (0.5, 2.7, 4.4):
                    a.sphere(0.006, (0.034 * math.cos(g), 0.034 * math.sin(g), d - 0.006), "concrete", scale=(1.2, 1, 0.5), u=8, v=5)
        wrap(a, (0, 0, -0.06), (0, 0, 0.06), r, "cloth_tape", width=0.022)
    # 4: home-made big: paint tins on a pipe, the handle wrapped in duct tape
    with at(a, lie(0.22, 30)):
        grip("steel_rusty")
        for s in ends():
            R, d = 0.076, 0.115
            with at(a, rotm("Y", -2)):
                turn(a, [(r, 0.001), (R - 0.004, 0.001), (R - 0.002, -0.002), (R + 0.002, 0.0), (R, 0.006), (R - 0.001, 0.02), (R - 0.004, 0.05), (R - 0.002, 0.08), (R, d - 0.010), (R + 0.003, d - 0.006),
                         (R + 0.002, d), (R - 0.004, d), (R - 0.006, d - 0.006), (R - 0.012, d - 0.006), (R - 0.013, d - 0.012)], (0, 0, 0), "paint_white" if s > 0 else "can_blue", segs=26)
                a.cyl(R - 0.011, 0.006, (0, 0, d - 0.011), "concrete", segs=26)
                relief(a, "8", 0.07, 0.001, "paint_hand", move(0, 0.026, d - 0.0085) @ rotm("Z", -20))
                a.tube([(0.0, -0.030, d - 0.012), (0.0, -0.030, d + 0.010), (0.008, -0.030, d + 0.016)], 0.005, "steel_rusty", segs=7)
        wrap(a, (0, 0, -0.065), (0, 0, 0.065), r, "duct_tape", width=0.026)
    # 5: old globe dumbbell
    with at(a, lie(0.42)):
        turn(a, [(r * 1.15, -e0), (r, -0.05), (r * 1.2, 0), (r, 0.05), (r * 1.15, e0)], (0, 0, 0), "shaft", segs=14)
        for s in ends():
            a.sphere(0.052, (0, 0, 0.046), "iron_plate", u=22, v=14)
            a.cyl(0.023, 0.012, (0, 0, 0.001), "iron_plate", segs=14, bevel=0.003)
            a.cyl(0.026, 0.004, (0, 0, 0.0945), "iron_plate", segs=18, bevel=0.001)
            relief(a, "6", 0.035, 0.0035, "iron_relief", move(0, 0, 0.0965) @ rotm("Z", 90 * s))
    rag(a, (0, 0.24, 0.1475), Y, 0.17, 0.10, 0.12, r=0.016)
    note("Dumbbells: handles at z", round(zr + r, 3), "y -0.42, -0.205, 0.005, 0.22, 0.42")
    return a, 1024, dict(cam=(1.0, -0.75, 0.7)), [("front", (0.1, 0.0, 0.3), 0.36, (1, 0.35, 0.45)), ("top", (0.0, 0.1, 0.33), 0.36, (-0.5, -0.6, 1.2))]


def plate_stack():
    a = Asset("SM_Dorm_Gym_PlateStack", seed=16)
    rp, ph = 0.030, 0.62
    block(a, (0.30, 0.30, 0.075), (0, 0, 0.0195), chips=4, chip=0.04, bevel=0.008)
    a.box((0.15, 0.15, 0.008), (0, 0, 0.061), "blue_faded", bevel=0.002)
    for sx in (1, -1):
        for sy in (1, -1):
            a.bolt((sx * 0.058, sy * 0.058, 0.065), r=0.009)
    pipe(a, (0, 0, 0.06), (0, 0, ph), rp, "blue_faded", 18)
    weld_ring(a, (0, 0, 0.066), Z, rp + 0.001, 0.005)
    turn(a, [(0, 0.012), (rp * 0.6, 0.010), (rp + 0.003, 0.002), (rp + 0.003, -0.012), (rp, -0.012)], (0, 0, ph), "blue_faded", segs=18)
    a.tube(smooth_pts([(0, -rp + 0.003, 0.54), (0, -0.06, 0.538), (0, -0.085, 0.555), (0, -0.088, 0.578)], 4), 0.0065, "steel_rusty", segs=8)
    weld_ring(a, (0, -rp - 0.001, 0.54), Y, 0.008, 0.0035, 9)
    wrap(a, (0, 0, 0.43), (0, 0, 0.50), rp, "cloth_tape", width=0.022, n=18)

    def lean(make, R, t, label, tilt, yaw, spin, z0=0.0):
        """A disc leaning back against the post: its upper back edge touches the pipe, its lower edge stands at z0."""
        n, u = Vector((0, -math.cos(tilt), math.sin(tilt))), Vector((0, math.sin(tilt), math.cos(tilt)))
        c = Vector((0, -rp - 0.001, 0)) - u * R + n * t / 2
        c.z = R * math.cos(tilt) + t / 2 * math.sin(tilt) + z0
        with at(a, rotm("Z", yaw) @ frame(n, Z, c) @ rotm("Z", spin)):
            make(a, R, t, label)
        return c, n, u
    # front: the 20 on the post, the 10 on the 20
    c, n, u = lean(iron_plate, 0.205, 0.046, "20", math.radians(20), 0, 12)
    R2, t2 = 0.150, 0.034
    c2 = c + n * (0.046 / 2 + t2 / 2 + 0.0005) + X * 0.055
    c2 += u * ((R2 * u.z + t2 / 2 * n.z - c2.z) / u.z)
    with at(a, frame(n, Z, c2) @ rotm("Z", -28)):
        iron_plate(a, R2, t2, "10", ribs=2)
    lean(tin_disc, 0.200, 0.062, "20", math.radians(24), 172, -10)
    lean(iron_plate, 0.115, 0.026, "5", math.radians(12), 90, 30, z0=0.058)
    # flat on the ground with a little one on it
    with at(a, move(-0.42, -0.10, 0.0215) @ rotm("Z", 35)):
        iron_plate(a, 0.180, 0.043, "15")
    with at(a, move(-0.405, -0.085, 0.043 + 0.0092) @ rotm("Z", -60)):
        iron_plate(a, 0.080, 0.018, "", ribs=0, segs=26)
    return a, 1024, dict(cam=(0.35, -1.35, 0.75)), [("back", (-0.05, 0.05, 0.22), 0.42, (-0.6, 1.1, 0.6)), ("side", (0.0, 0.0, 0.22), 0.42, (1.2, -0.3, 0.4))]


def sack(a, M, l, w, h, seed):
    """A filled sack lying on the plane z = 0 of M."""
    o, rings = Vector((seed, 3, 1)), []
    pw = lambda v, e: math.copysign(abs(v) ** e, v)
    for i in range(15):
        u = i / 14 * 2 - 1
        k, ring = max(0.16, (1 - abs(u) ** 3.2) ** 0.5), []
        for j in range(16):
            cx, cz = math.cos(2 * PI * j / 16), math.sin(2 * PI * j / 16)
            p = Vector((u * l / 2, pw(cx, 0.8) * w / 2 * (0.55 + 0.45 * k), h / 2 + pw(cz, 0.75) * h / 2 * k))
            p += Vector(noise.noise_vector(p * 11 + o)) * 0.012
            p += Vector((0, cx, cz)) * 0.010 * math.cos(5 * 2 * PI * j / 16 + seed) * max(0, abs(u) - 0.45)
            ring.append(M @ Vector((p.x, p.y, max(p.z, 0.0))))
        rings.append(ring)
    loft(a, rings, "sackcloth")
    a.tube([r[2] + (r[2] - sum(r, Vector()) / 16).normalized() * 0.001 for r in rings[1:-1]], 0.0035, "sackcloth", segs=5)  # side seam
    for e in (0, -1):  # sewn mouth with a rope end
        c = sum(rings[e], Vector()) / 16
        d = (c - sum(rings[1 if e == 0 else -2], Vector()) / 16).normalized()
        s = d.cross(M.to_3x3() @ Z).normalized()
        up = s.cross(d)
        shell(a, lambda u, v, k: c + d * (v * 0.030 - 0.006) + s * (u - 0.5) * w * 0.50 * (1 + 0.12 * v) + up * (0.006 * math.sin(u * 17 + seed) * v + 0.004 * k), 12, 2, "sackcloth")
        for k in range(11):
            q = c + d * 0.008 + s * (k / 10 - 0.5) * w * 0.46
            a.tube([q - up * 0.007 - d * 0.004, q + up * 0.011 + d * 0.004], 0.0016, "thread", segs=4)


def sandbag():
    a = Asset("SM_Dorm_Gym_Sandbag", seed=17)
    style("bag", like="canvas_bag", zones=[zone((0, -0.16, 1.32), (0.15, 0.09, 0.20), HAND_GRIME, k=0.55), zone((0, 0, 0.74), (0.5, 0.5, 0.07), dict(col="#6E5F45", rough=0.95, metal=0.0, k=0.6))])
    z0, z1, R, N = 0.72, 1.80, 0.180, 28
    off = Vector((4, 9, 2))

    def rad(g, z):
        u = (z - z0) / (z1 - z0)
        r = R * (1.04 - 0.07 * u + 0.05 * math.exp(-((u - 0.18) / 0.2) ** 2))  # the filling sank
        r -= 0.013 * math.exp(-((u - 0.62) / 0.05) ** 2) + 0.010 * math.exp(-((u - 0.30) / 0.04) ** 2)  # pinched under the tape
        p = Vector((math.cos(g) * 1.6, math.sin(g) * 1.6, z * 5))
        r += 0.012 * noise.noise(p * 1.1 + off) + 0.006 * noise.noise(p * 3.0 + off)
        r += 0.007 * math.cos(9 * g + 3 * noise.noise(p + off)) * max(0, (u - 0.86) / 0.14)  # gathers at the top
        r -= 0.030 * math.exp(-(math.sin((g + PI / 2) / 2) / 0.28) ** 2 - ((z - 1.34) / 0.12) ** 2)  # beaten hollow in front
        if u < 0.05:
            r -= 0.045 * (1 - u / 0.05) ** 2
        if u > 0.97:
            r -= 0.02 * ((u - 0.97) / 0.03) ** 2
        return r

    P = lambda g, z, d=0.0: Vector((math.cos(g) * (rad(g, z) + d), math.sin(g) * (rad(g, z) + d), z))
    zs = [z0, z0 + 0.012, z0 + 0.03, z0 + 0.054] + [z0 + 0.054 + (z1 - z0 - 0.09) * i / 24 for i in range(1, 25)] + [z1 - 0.018, z1]
    rings = [[P(2 * PI * k / N, z) for k in range(N)] for z in zs]
    loft(a, [[Vector((v.x * 0.5, v.y * 0.5, z0 - 0.010)) for v in rings[0]]] + rings + [[Vector((v.x * 0.5, v.y * 0.5, z1 - 0.012)) for v in rings[-1]]], "bag")
    # seams: one down the side, hems at top and bottom
    g0 = -PI / 2 + 0.75
    a.tube([P(g0, z, 0.0008) for z in zs[2:-1]], 0.0045, "bag", segs=6)
    for z in (z0 + 0.065, z1 - 0.075):
        a.tube([P(2 * PI * k / N, z, 0.0005) for k in range(N)], 0.0035, "bag", segs=5, closed=True)

    def stitch(p, q, w=0.0028):
        beam(a, p, q, w, w * 0.8, "thread", up=Vector((p.x, p.y, 0)).normalized(), bevel=0)
    for k in range(48):
        z = z0 + 0.06 + k * 0.0208
        stitch(P(g0 - 0.055, z, 0.0012), P(g0 + 0.055, z + 0.006, 0.0012))
    for z in (z0 + 0.080, z1 - 0.060):
        for k in range(44):
            g = 2 * PI * k / 44
            stitch(P(g, z, 0.001), P(g + 0.075, z, 0.001), 0.0022)
    # tape: two wound bands, a cross where the canvas burst, a sewn patch
    for zb, turns in ((z0 + 0.30 * (z1 - z0), 2), (z0 + 0.62 * (z1 - z0), 3)):
        for k in range(turns):
            z, tilt = zb + (k - turns / 2 + 0.5) * 0.036, a.rng.uniform(-0.012, 0.012)
            loft(a, [[P(2 * PI * j / N, z + dz + tilt * math.sin(2 * PI * j / N), d + 0.0009 * k) for j in range(N)]
                     for dz, d in ((-0.0255, -0.001), (-0.025, 0.0022), (0.0, 0.0026), (0.025, 0.0022), (0.0255, -0.001))], "duct_tape", cap=False)

    def patch(gc, zc, w, h, rot, mat, d, nu=6, nv=6, wob=0.0):
        def place(u, v):
            s, t = (u - 0.5) * w, (v - 0.5) * h
            if wob and (u in (0, 1) or v in (0, 1)):
                s += wob * noise.noise(Vector((u * 9, v * 9, gc)))
                t += wob * noise.noise(Vector((v * 9, u * 9, zc)))
            return gc + (s * math.cos(rot) - t * math.sin(rot)) / R, zc + s * math.sin(rot) + t * math.cos(rot)
        shell(a, lambda u, v, k: P(*place(u, v), d if k else -0.002), nu, nv, mat)
        return place
    for rot in (0.75, -0.6):
        patch(-PI / 2 - 0.35, 1.19, 0.17, 0.045, rot, "duct_tape", 0.0026 if rot > 0 else 0.0036, 6, 2)
    m = patch(-PI / 2 + 0.05, 1.63, 0.15, 0.13, 0.10, "canvas_patch", 0.003, wob=0.012)
    for k in range(8):
        e = 0.06 + k * 0.115
        for u0, v0, du, dv in ((e, 0.05, 0.07, 0), (e, 0.95, 0.07, 0), (0.05, e, 0, 0.07), (0.95, e, 0, 0.07)):
            stitch(P(*m(u0, v0), 0.0038), P(*m(u0 + du, v0 + dv), 0.0038))
    # sand trickled out of the bottom seam: a small heap below
    heap = bmesh.new()
    bmesh.ops.create_cone(heap, cap_ends=True, segments=18, radius1=0.15, radius2=0.02, depth=0.030)
    for v in heap.verts:
        v.co += Vector(noise.noise_vector(v.co * 20)) * 0.008
        v.co.z = max(v.co.z, -0.015)
    a.add(heap, "sand", (0.06, -0.05, 0.015), smooth=True)
    # hanger: four straps, four short chains, two rings, the long chain
    zr, ztop = 2.06, 2.36
    for k in range(4):
        g = PI / 4 + k * PI / 2
        c, s = Vector((math.cos(g), math.sin(g), 0)), Vector((-math.sin(g), math.cos(g), 0))
        q = [P(g, z1 - 0.12, 0.003), P(g, z1 - 0.06, 0.004), P(g, z1 - 0.004, 0.006), Z * (z1 + 0.030) + c * (R - 0.012), Z * (z1 + 0.024) + c * (R - 0.026), P(g, z1 - 0.004, -0.016) + Z * 0.006]
        strap(a, smooth_pts(q, 3), s, 0.034, 0.004, "leather_old")
        for z in (z1 - 0.105, z1 - 0.045):
            for d in (-1, 1):
                a.sphere(0.0055, P(g, z, 0.0055) + s * 0.009 * d, "steel", scale=(1, 1, 0.8), u=8, v=5)
        chain(a, [Z * (z1 + 0.020) + c * (R - 0.018), Z * (zr - 0.018) + c * 0.022], "chain", ln=0.038, w=0.025, r=0.0036, segs=5)
    a.tube([p + Z * (zr - 0.012) for p in circle(0.027, 16)], 0.005, "chain", segs=7, closed=True)
    a.tube([(p.x, 0, zr + p.y) for p in circle(0.026, 16)], 0.005, "chain", segs=7, closed=True)
    chain(a, [(0, 0, zr + 0.020), (0, 0, ztop - 0.092)], "chain", ln=0.050, w=0.032, r=0.0046, segs=6)
    # gallows
    py, T = 0.78, 0.065
    beam(a, (0, py, 0.05), (0, py, 2.40), T, T, "gallow", up=Y, bevel=0.006)
    a.box((T + 0.006, T + 0.006, 0.006), (0, py, 2.403), "gallow", bevel=0.002)
    beam(a, (0, py - T / 2 + 0.002, ztop), (0, -0.10, ztop), 0.055, 0.055, "gallow", bevel=0.006)
    a.box((0.061, 0.006, 0.061), (0, -0.102, ztop), "gallow", bevel=0.002)
    beam(a, (0, py - T / 2 + 0.004, 1.86), (0, 0.30, ztop - 0.027), 0.042, 0.042, "gallow", bevel=0.004)
    fy = py - T / 2 - 0.001
    for s in (1, -1):
        weld_line(a, (s * 0.0275, fy, ztop - 0.027), (s * 0.0275, fy, ztop + 0.027), 0.0045)
        weld_line(a, (-0.021, 0.30 + s * 0.030, ztop - 0.0285), (0.021, 0.30 + s * 0.030, ztop - 0.0285), 0.0045)
        weld_line(a, (s * 0.021, fy, 1.835), (s * 0.021, fy, 1.90), 0.0045)
        xs = s * 0.0345
        plate(a, [(xs, py + 0.028, ztop + 0.024), (xs, py - 0.17, ztop + 0.024), (xs, py - 0.17, ztop - 0.010), (xs, py - 0.02, ztop - 0.14), (xs, py + 0.028, ztop - 0.14)], 0.005, "gallow")
        for y, z in ((py, ztop - 0.10), (py, ztop), (py - 0.12, ztop)):
            a.bolt((s * 0.037, y, z), normal=(s, 0, 0), r=0.010)
        a.box((0.006, 0.050, 0.075), (s * 0.0305, 0, ztop - 0.005), "steel_dark", bevel=0.0015)  # saddle of the hook
        a.bolt((s * 0.0335, 0, ztop), normal=(s, 0, 0), r=0.011)
    a.box((0.066, 0.050, 0.006), (0, 0, ztop + 0.0305), "steel_dark", bevel=0.0015)
    a.tube(smooth_pts([(0, 0.0, ztop - 0.024), (0, 0.0, ztop - 0.045), (0, 0.018, ztop - 0.060), (0, 0.016, ztop - 0.085), (0, -0.002, ztop - 0.095), (0, -0.018, ztop - 0.082), (0, -0.017, ztop - 0.068)], 4), 0.007, "steel", segs=8)
    # feet: cross tube, two long legs forward, weights on them
    beam(a, (-0.60, py, 0.030), (0.60, py, 0.030), T - 0.005, 0.060, "gallow", bevel=0.005)
    for s in (1, -1):
        beam(a, (s * 0.50, py, 0.0275), (s * 0.56, -0.42, 0.0275), 0.055, 0.055, "gallow", bevel=0.005)
        a.box((0.059, 0.006, 0.058), (s * 0.5602, -0.4235, 0.029), "gallow", bevel=0.002, rot=(0, 0, s * 0.05))
        beam(a, (s * 0.36, py, 0.055), (s * 0.022, py, 0.62), 0.036, 0.036, "gallow", up=Y, bevel=0.004)
        weld_line(a, (s * T / 2, py - 0.018, 0.640), (s * T / 2, py + 0.018, 0.640), 0.004)
        weld_line(a, (s * 0.472, py - 0.031, 0.056), (s * 0.530, py - 0.031, 0.056), 0.004)
    block(a, (0.30, 0.20, 0.17), (0.505, py + 0.01, 0.145), chips=5, chip=0.05, rot=(0, 0, 0.06))
    a.tube(smooth_pts([(0.43, py + 0.01, 0.222), (0.43, py + 0.01, 0.265), (0.505, py + 0.012, 0.275), (0.58, py + 0.015, 0.265), (0.58, py + 0.015, 0.222)], 4), 0.007, "steel_rusty", segs=7)
    block(a, (0.28, 0.20, 0.15), (-0.51, py - 0.01, 0.135), chips=5, chip=0.05, rot=(0, 0, -0.10))
    sack(a, move(0.545, -0.12, 0.052) @ rotm("Z", 96) @ rotm("X", 3), 0.42, 0.25, 0.12, 2)
    sack(a, move(-0.540, -0.10, 0.052) @ rotm("Z", 82) @ rotm("X", -4), 0.42, 0.25, 0.12, 7)
    sack(a, move(-0.515, 0.02, 0.150) @ rotm("Z", 70), 0.38, 0.22, 0.10, 11)
    note("Sandbag: bag z", z0, "..", z1, "radius", R, "; post at (0,", py, "), legs to y -0.42 at x +-0.56")
    return a, 1024, dict(cam=(1.0, -1.2, 0.35), size=(900, 1000)), [("bag", (0, 0, 1.35), 0.62, (0.5, -1, 0.1)), ("top", (0, 0.05, 2.15), 0.32, (0.9, -0.9, 0.2)), ("feet", (0, 0.4, 0.15), 0.8, (0.8, -1, 0.7))]


# == yard =============================================================================================================
def yoke(a, piv, sx, half, zlo, bend, wide, n=4):
    """U-shaped bracket from the pivots at piv +- sx*half down to a bar at zlo."""
    P = [piv + sx * half + Z * 0.022, piv + sx * half - Z * 0.02, Vector((*(piv + sx * half).xy, zlo + bend))]
    P += [piv + sx * (half - bend * (1 - math.cos(g))) + Z * (zlo - piv.z + bend - bend * math.sin(g)) for g in [PI / 2 * i / n for i in range(1, n + 1)]]
    P += [p - sx * 2 * (p - piv).dot(sx) for p in reversed(P)]
    strap(a, P, Z.cross(sx), wide, 0.005, "steel_rusty")
    a.bolt((piv.x, piv.y, zlo + 0.003), r=0.012)


def lamp_post():
    a = Asset("SM_Dorm_Yard_LampPost", seed=18)
    style("pole", like="grey_paint", a="#6F7A74", b="#59635E", rust=0.62, wear=0.6)
    H, r0, r1 = 5.16, 0.088, 0.048
    R = lambda z: r0 + (r1 - r0) * z / H
    # footing, base plate with ribs and anchor bolts (one nut is missing)
    block(a, (0.58, 0.58, 0.13), (0, 0, 0.037), chips=6, chip=0.06, bevel=0.015)
    a.box((0.40, 0.40, 0.020), (0, 0, 0.112), "pole", bevel=0.003)
    for sx in (1, -1):
        for sy in (1, -1):
            b = Vector((sx * 0.155, sy * 0.155, 0.122))
            a.cyl(0.024, 0.005, b + Z * 0.0025, "steel_rusty", segs=14)
            a.cyl(0.011, 0.060, b + Z * 0.028, "steel_rusty", segs=10)
            a.cyl(0.020, 0.016, b + Z * 0.013, "steel_rusty", segs=6, bevel=0.002)
            if (sx, sy) != (1, -1):
                a.cyl(0.020, 0.014, b + Z * 0.0285, "steel_rusty", segs=6, bevel=0.002, rot=(0, 0, 0.5))
    for d in (X, Y, -X, -Y):
        gusset(a, Z * 0.122 + d * (r0 - 0.004), d, Z, 0.10, 0.19, "pole", 0.009)
    weld_ring(a, (0, 0, 0.124), Z, r0 + 0.001, 0.007, 20)
    # pole in lengths with welded sleeves
    cuts = (0.12, 1.0, 1.9, 2.6, 3.4, 4.25, H)
    for za, zb, d in zip(cuts, cuts[1:], (1, 1, 0.85, 0.6, 0.5, 0.5)):
        with dens(a, d):
            turn(a, [(R(za), za), (R((za + zb) / 2), (za + zb) / 2), (R(zb), zb)], (0, 0, 0), "pole", segs=20)
    for z in (1.9, 3.4):
        turn(a, [(R(z) + 0.001, z - 0.07), (R(z) + 0.008, z - 0.068), (R(z) + 0.007, z + 0.068), (R(z), z + 0.07)], (0, 0, 0), "pole", segs=20)
        for s in (1, -1):
            weld_ring(a, (0, 0, z + s * 0.071), Z, R(z) + 0.002, 0.005, 18)
    turn(a, [(0, 0.045), (0.018, 0.040), (0.040, 0.020), (r1 + 0.010, 0.0), (r1 + 0.010, -0.018), (r1 - 0.004, -0.018)], (0, 0, H), "pole", segs=18)
    for k in range(4):  # hazard bands, scraped by carts
        z = 0.42 + k * 0.10
        turn(a, [(R(z) - 0.002, z), (R(z) + 0.0008, z + 0.0006), (R(z + 0.1) + 0.0008, z + 0.0994), (R(z + 0.1) - 0.002, z + 0.10)], (0, 0, 0), ("hazard", "black_paint")[k % 2], segs=20)
    with at(a, frame(-Y, Z, (0, -R(1.02), 1.02))):  # hand hole with a crooked lid
        a.box((0.086, 0.18, 0.016), (0, 0, -0.004), "pole", bevel=0.004)
        a.box((0.074, 0.165, 0.006), (0.003, 0.002, 0.006), "steel_rusty", bevel=0.0015, rot=(0, 0, 0.035))
        for y in (-0.066, 0.068):
            a.bolt((0.003, y, 0.009), r=0.0075)
    with at(a, frame(-Y, Z, (0, -R(1.36) - 0.004, 1.36)) @ rotm("Z", -3)):  # lightning sign wired on
        plate(a, [(-0.085, -0.055, 0), (-0.080, -0.062, 0), (0.080, -0.062, 0), (0.085, -0.055, 0), (0.006, 0.090, 0), (-0.006, 0.090, 0)], 0.002, "hazard", 0.0005)
        for p, q in (((-0.077, -0.0555), (0.077, -0.0555)), ((0.079, -0.053), (0.003, 0.083)), ((-0.003, 0.083), (-0.079, -0.053))):
            beam(a, (*p, 0.0012), (*q, 0.0012), 0.006, 0.0012, "black_paint", bevel=0)
        plate(a, [(0.012, 0.050, 0.0014), (-0.020, -0.008, 0.0014), (-0.002, -0.008, 0.0014), (-0.012, -0.046, 0.0014), (0.022, 0.006, 0.0014), (0.004, 0.006, 0.0014)], 0.0012, "black_paint", 0)
        for s in (1, -1):
            a.tube([(s * 0.020, 0.02, -0.002), (s * 0.026, 0.022, 0.003), (s * 0.050, 0.022, -0.016), (s * 0.072, 0.022, -0.045), (s * 0.080, 0.022, -0.080)], 0.0018, "steel_rusty", segs=5)
    # junction box on the side
    bx = R(1.72)
    with at(a, frame(X, Z, (bx, 0, 1.70))):
        a.box((0.10, 0.20, 0.016), (0, 0, 0.002), "pole", bevel=0.002)
        a.box((0.17, 0.24, 0.085), (0, 0, 0.052), "grey_paint", bevel=0.006)
        a.box((0.182, 0.252, 0.014), (0, 0.001, 0.099), "grey_paint", bevel=0.005, rot=(0.0, 0.02, 0.0))
        for y in (-0.075, 0.075):
            a.cyl(0.007, 0.05, (-0.092, y, 0.094), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
        a.box((0.022, 0.030, 0.008), (0.066, 0, 0.108), "steel_dark", bevel=0.002)
        link(a, (0.066, -0.018, 0.118), Y, X, 0.036, 0.024, 0.003, "steel", 6)
        a.box((0.032, 0.026, 0.013), (0.066, -0.044, 0.119), "brass", bevel=0.003)
        for x, y in ((0.04, 0.127), (-0.03, -0.127), (0.03, -0.127)):
            a.cyl(0.015, 0.022, (x, y, 0.052), "steel_dark", rot=(PI / 2, 0, 0), segs=8)
    # cable up to the lamps and the supply cable down into the ground, with clamps
    up = [(bx + 0.052, 0.04, 1.825), (bx + 0.052, 0.04, 1.90), (bx + 0.020, 0.030, 2.02), (R(2.2) + 0.012, 0.016, 2.2)]
    up += [(R(z) + 0.013 + (0.010 if k % 2 else 0), 0.016 + 0.006 * math.sin(k * 2), z) for k, z in enumerate((2.6, 2.95, 3.3, 3.65, 4.0, 4.35, 4.6))]
    with dens(a, 0.7):
        a.tube(smooth_pts(up, 5), 0.009, "rubber", segs=8)
    low = smooth_pts([(bx + 0.052, -0.03, 1.575), (bx + 0.052, -0.03, 1.50), (bx + 0.012, -0.045, 1.38), (R(1.0) - 0.004, -0.055, 1.0), (R(0.5) - 0.004, -0.062, 0.5), (r0 + 0.02, -0.085, 0.22),
                      (0.16, -0.095, 0.132), (0.26, -0.11, 0.114), (0.305, -0.115, 0.05), (0.312, -0.118, -0.028)], 5)
    a.tube(low, 0.011, "rubber", segs=8)
    wrap(a, low[12], low[13], 0.0112, "duct_tape", width=0.02, n=10, tail=False)

    def clamp(z, g, lift):
        P = []
        for i in range(24):
            d = (2 * PI * i / 24 - g + PI) % (2 * PI) - PI
            q = R(z) + 0.0015 + lift * max(0.0, 1 - abs(d) / 0.42) ** 0.5
            P.append((q * math.cos(2 * PI * i / 24), q * math.sin(2 * PI * i / 24), z))
        strap(a, P, Z, 0.016, 0.0016, "steel_rusty", closed=True)
    with dens(a, 0.6):
        for z in (2.2, 2.6, 3.3, 4.0, 4.6):
            clamp(z, 0.25, 0.022)
    for z in (1.10, 0.82, 0.36):
        clamp(z, math.atan2(-0.058, R(z) - 0.004), 0.027)
    # climbing spikes, sawn off
    for k in range(8):
        z, d = 2.12 + k * 0.33, Vector(((1 if k % 2 else -1) * 0.82, 0.57, 0)).normalized()
        ln, c = a.rng.uniform(0.035, 0.065), d * (R(2.12 + k * 0.33) - 0.003) + Z * z
        a.tube([c, c + d * ln], 0.011, "steel_rusty", segs=8)
        a.cyl(0.0108, 0.0015, c + d * (ln + 0.0004), "bright_cut", rot=frame(d), segs=8)
        weld_ring(a, c + d * 0.005, d, 0.013, 0.0045, 9)
    # cross bar on U bolts
    zb, yb = 4.70, -0.092
    with dens(a, 0.8):
        beam(a, (-0.46, yb, zb), (0.46, yb, zb), 0.055, 0.055, "pole", bevel=0.005)
        a.box((0.16, 0.03, 0.16), (0, yb + 0.037, zb), "pole", bevel=0.003)
        q = R(zb) + 0.006
        for s in (1, -1):
            a.box((0.006, 0.06, 0.06), (s * 0.462, yb, zb), "steel_rusty", bevel=0.001)
            beam(a, (s * 0.30, yb + 0.004, zb - 0.025), (s * 0.02, yb + 0.028, zb - 0.28), 0.034, 0.008, "pole", up=Y, bevel=0.001)
            a.bolt((s * 0.295, yb - 0.0275, zb), normal=(0, -1, 0), r=0.010)
            z = zb + s * 0.055
            a.tube([(-q, yb + 0.010, z), (-q, 0, z)] + [(q * math.cos(g), q * math.sin(g), z) for g in [PI - PI * i / 8 for i in range(1, 8)]] + [(q, 0, z), (q, yb + 0.010, z)], 0.006, "steel_rusty", segs=7)
            for d in (1, -1):
                a.bolt((d * q, yb + 0.022, z), normal=(0, -1, 0), r=0.011)
        a.box((0.06, 0.05, 0.02), (0, yb + 0.032, zb - 0.285), "pole", bevel=0.002)
    # two floodlights in wire cages
    tilt, RR = math.radians(35), 0.155
    for s in (1, -1):
        yaw = math.radians(14) * s
        piv = Vector((s * 0.335, yb - 0.005, 4.985))
        d = Vector((math.sin(yaw) * math.cos(tilt), -math.cos(yaw) * math.cos(tilt), -math.sin(tilt)))
        sx = Vector((math.cos(yaw), math.sin(yaw), 0))
        M = frame(d, Z, piv)
        with at(a, M):
            turn(a, [(0, -0.165), (0.045, -0.163), (0.062, -0.150), (0.066, -0.100), (0.085, -0.080), (0.125, -0.045), (RR - 0.006, -0.005), (RR - 0.004, 0.040), (RR + 0.008, 0.046), (RR + 0.010, 0.066),
                     (RR, 0.070), (RR - 0.012, 0.066), (RR - 0.014, 0.052), (RR - 0.018, 0.050)], (0, 0, 0), "grey_paint", segs=26)
            for k in range(4):  # cooling ribs
                z = -0.146 + 0.014 * k
                turn(a, [(0.060, z - 0.002), (0.082, z - 0.002), (0.082, z + 0.002), (0.060, z + 0.002)], (0, 0, 0), "grey_paint", segs=18)
            turn(a, [(0, 0.0615), (0.08, 0.0585), (RR - 0.013, 0.053), (RR - 0.013, 0.050), (0, 0.050)], (0, 0, 0), "glass", segs=26)
            for k in range(3):
                g = 0.5 + k * 2 * PI / 3
                a.box((0.026, 0.018, 0.014), ((RR + 0.012) * math.cos(g), (RR + 0.012) * math.sin(g), 0.056), "steel_rusty", rot=(0, 0, g), bevel=0.002)
            dome = lambda t: 0.070 + 0.050 * max(0.0, math.cos(t * PI / 2)) ** 0.8
            for k in range(6):  # cage: domed wires and two rings
                g = PI * k / 6 + 0.02 * math.sin(k * 7)
                a.tube([((RR - 0.001) * t * math.cos(g), (RR - 0.001) * t * math.sin(g), dome(abs(t)) if abs(t) < 0.99 else 0.066) for t in [i / 5 - 1 for i in range(11)]], 0.0026, "steel_rusty", segs=5)
            for t in (0.4, 0.74):
                a.tube(circle((RR - 0.001) * t, 20, dome(t) + 0.003), 0.0026, "steel_rusty", segs=5, closed=True)
            for x in (1, -1):  # tilt pivots
                a.cyl(0.014, 0.028, (x * 0.152, 0, 0.0), "steel_dark", rot=(0, PI / 2, 0), segs=12)
                a.cyl(0.024, 0.010, (x * 0.171, 0, 0.0), "steel_rusty", rot=(0, PI / 2, 0), segs=8, bevel=0.002)
        yoke(a, piv, sx, 0.163, zb + 0.031, 0.06, 0.034)
        back = M @ Vector((0, 0, -0.163))
        a.cyl(0.012, 0.016, M @ Vector((0, 0, -0.168)), "steel_dark", rot=M.to_3x3().to_4x4(), segs=10)
        a.tube(smooth_pts([back, back + Vector((0, 0.05, 0.005)), back + Vector((-s * 0.03, 0.06, -0.07)), Vector((s * 0.19, 0.0, 4.74)), Vector((s * 0.085, 0.02, 4.80)), Vector((s * 0.052, 0.02, 4.72))], 4), 0.0065, "rubber", segs=6)
        note("LampPost: glass", "+x" if s > 0 else "-x", tuple(round(v, 3) for v in M @ Vector((0, 0, 0.060))), "looks along", tuple(round(v, 3) for v in d), "(the cage sticks out 0.06 more)")
    return a, 2048, dict(cam=(0.8, -1.3, 0.1), size=(760, 1100)), [("head", (0, -0.1, 4.92), 0.55, (0.5, -1, -0.35)), ("box", (0, 0, 1.4), 0.5, (0.9, -0.9, 0.15)), ("base", (0, 0, 0.3), 0.45, (0.7, -1, 0.5)), ("mast", (0, 0, 2.9), 1.0, (0.3, 1, 0.1))]


def loudspeaker():
    a = Asset("SM_Dorm_Yard_Loudspeaker", seed=19)
    for s in STYLES.values():
        s["dust"] = 0.1
    style("horn", like="grey_paint", a="#9BA19C", b="#7E8581", rust=0.40, wear=0.55)
    a.box((0.15, 0.010, 0.26), (0, -0.005, -0.13), "steel_rusty", bevel=0.002)
    for x in (1, -1):
        for z in (-0.025, -0.235):
            a.cyl(0.014, 0.003, (x * 0.055, -0.0115, z), "steel", rot=(PI / 2, 0, 0), segs=12)
            a.bolt((x * 0.055, -0.012, z), normal=(0, -1, 0), r=0.010)
    zb, yb = -0.185, -0.255
    beam(a, (0, -0.008, zb), (0, yb, zb), 0.036, 0.036, "horn", bevel=0.003)
    beam(a, (-0.26, yb, zb), (0.26, yb, zb), 0.036, 0.036, "horn", bevel=0.003)
    for s in (1, -1):
        a.box((0.005, 0.038, 0.038), (s * 0.2615, yb, zb), "steel_rusty", bevel=0.001)
        gusset(a, (s * 0.018, yb + 0.017, zb), (s, 0, 0), Y, 0.08, 0.08, "horn")
        weld_line(a, (s * 0.019, -0.012, zb - 0.018), (s * 0.019, -0.012, zb + 0.018), 0.004)
        weld_line(a, (s * 0.018, yb + 0.018, zb + 0.004), (s * 0.095, yb + 0.018, zb + 0.004), 0.003)
    strap(a, [(0, -0.013, -0.045), (0, -0.014, -0.060), (0, -0.200, zb + 0.026), (0, -0.215, zb + 0.0215), (0, -0.245, zb + 0.0205)], X, 0.030, 0.005, "steel_rusty")
    a.bolt((0, -0.0155, -0.052), normal=(0, -1, 0), r=0.008)
    a.bolt((0, -0.232, zb + 0.023), r=0.008)
    for s in (1, -1):
        yaw, tilt = math.radians(20) * s, math.radians(11)
        piv = Vector((s * 0.195, yb, 0.0))
        d = Vector((math.sin(yaw) * math.cos(tilt), -math.cos(yaw) * math.cos(tilt), -math.sin(tilt)))
        sx = Vector((math.cos(yaw), math.sin(yaw), 0))
        M = frame(d, Z, piv)
        with at(a, M):
            out = [(0.046 + 0.124 * (i / 8) ** 2.1, -0.035 + 0.235 * i / 8) for i in range(9)]  # the flare
            n0 = len(a.bm.verts)
            turn(a, [(0.046, -0.050)] + out + [(0.176, 0.202), (0.179, 0.207), (0.176, 0.212), (0.170, 0.211)] + [(r - 0.004, q + 0.002) for r, q in reversed(out)] + [(0, -0.030)], (0, 0, 0), "horn", segs=30)
            if s < 0:  # a dent in the rim of the left horn
                for v in list(a.bm.verts)[n0:]:
                    p = M.inverted() @ v.co
                    k = math.exp(-((math.atan2(p.y, p.x) - 0.9) / 0.28) ** 2) * max(0, (p.z - 0.10) / 0.11)
                    if k > 0.01:
                        v.co = M @ (p - Vector((p.x, p.y, 0)).normalized() * 0.024 * k - Z * 0.012 * k)
            turn(a, [(0.016, -0.031), (0.020, 0.03), (0.046, 0.085), (0.058, 0.118), (0.052, 0.134), (0.030, 0.144), (0, 0.147)], (0, 0, 0), "horn", segs=20)
            for k in range(3):  # spider that holds the cone
                g = PI / 2 + k * 2 * PI / 3
                a.box((0.034, 0.004, 0.018), (0.056 * math.cos(g), 0.056 * math.sin(g), 0.085), "horn", rot=(0, 0, g), bevel=0.001)
            # driver pot with ribs and screws
            turn(a, [(0.046, -0.036), (0.062, -0.040), (0.064, -0.044), (0.064, -0.056), (0.056, -0.059), (0.056, -0.112), (0.052, -0.124), (0.030, -0.130), (0, -0.130)], (0, 0, 0), "horn", segs=22)
            for q in (-0.074, -0.088, -0.102):
                turn(a, [(0.055, q - 0.003), (0.060, q - 0.002), (0.060, q + 0.002), (0.055, q + 0.003)], (0, 0, 0), "horn", segs=22)
            for k in range(6):
                g = PI / 6 + k * PI / 3
                a.bolt((0.0595 * math.cos(g), 0.0595 * math.sin(g), -0.0575), normal=(0, 0, -1), r=0.0045)
            a.cyl(0.011, 0.018, (0, -0.030, -0.136), "rubber", segs=10)
            turn(a, [(0.0465, -0.017), (0.072, -0.014), (0.072, 0.004), (0.050, 0.006)], (0, 0, 0), "steel_rusty", segs=22)
            for x in (1, -1):
                a.cyl(0.010, 0.050, (x * 0.084, 0, -0.005), "steel_dark", rot=(0, PI / 2, 0), segs=10)
                a.cyl(0.019, 0.008, (x * 0.1005, 0, -0.005), "steel_rusty", rot=(0, PI / 2, 0), segs=8, bevel=0.002)
        yoke(a, piv - d * 0.005, sx, 0.0935, zb + 0.0205, 0.04, 0.030)
        b = M @ Vector((0, -0.030, -0.144))
        a.tube(smooth_pts([b, b + Vector((-s * 0.010, 0.018, -0.012)), b + Vector((-s * 0.045, 0.022, -0.075)), (s * 0.065, -0.10, -0.150), (s * 0.040, -0.075, -0.146), (s * 0.016, -0.068, -0.150)], 5), 0.0050, "rubber", segs=6)
    # terminal box on the arm, cable back to the wall
    a.box((0.062, 0.060, 0.040), (0, -0.070, zb + 0.036), "horn", bevel=0.004)
    a.box((0.066, 0.064, 0.006), (0, -0.070, zb + 0.058), "steel_rusty", bevel=0.002)
    a.tube(smooth_pts([(0.028, -0.060, zb + 0.034), (0.046, -0.058, zb + 0.026), (0.052, -0.050, zb - 0.02), (0.050, -0.028, -0.262), (0.044, -0.012, -0.300), (0.042, -0.0055, -0.340)], 5), 0.0055, "rubber", segs=6)
    note("Loudspeaker: wall plane y 0, plate x +-0.075, z -0.26..0, horns look 20 deg outwards and 11 deg down")
    return a, 1024, dict(cam=(0.7, -1.2, 0.2)), [("side", (0, -0.2, -0.08), 0.36, (1.2, -0.1, 0.5)), ("back", (0, -0.2, -0.08), 0.38, (-0.7, 1, 0.4))]


class Ink:
    """A little canvas for the papers; x to the right, y up, both 0..1. Only shapes: no readable words."""

    def __init__(self, w, h, paper, seed):
        self.w, self.h, self.r = w, h, random.Random(seed)
        g = np.random.default_rng(seed)
        yy, xx = np.mgrid[0:h, 0:w]
        self.xx, self.yy, self.grain = (xx + 0.5) / w, (yy + 0.5) / h, g.random((h, w))
        self.im = np.ones((h, w, 4))
        e = np.minimum(np.minimum(self.xx, 1 - self.xx), np.minimum(self.yy, 1 - self.yy))
        self.im[..., :3] = np.array(lin(paper)[:3]) * (0.96 + 0.08 * g.random((h, w, 1))) * (0.78 + 0.22 * np.clip(e / 0.07, 0, 1))[..., None] ** np.array([0.6, 1.0, 1.7])

    def fill(self, mask, col, k=0.9):
        m = (mask * k * (0.75 + 0.25 * self.grain))[..., None]
        self.im[..., :3] = self.im[..., :3] * (1 - m) + np.array(lin(col)[:3]) * m

    def rect(self, x0, y0, x1, y1, col, k=0.9):
        self.fill((self.xx > x0) & (self.xx < x1) & (self.yy > y0) & (self.yy < y1), col, k)

    def frame(self, x0, y0, x1, y1, t, col):
        for q in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0, x0 + t, y1), (x1 - t, y0, x1, y1)):
            self.rect(*q, col)

    def line(self, x0, x1, y, hgt, col="#2B2723", k=0.85):
        """A line of unreadable writing: short blobs with gaps."""
        x, asp = x0, self.h / self.w
        while x < x1:
            for _ in range(self.r.randint(2, 7)):
                if x + hgt * 0.4 * asp > x1:
                    return
                dy = self.r.choice((0, 0, 0, hgt * 0.3, -hgt * 0.25))
                self.rect(x, y + min(dy, 0), x + hgt * 0.36 * asp, y + hgt * 0.62 + max(dy, 0), col, k * self.r.uniform(0.6, 1))
                x += hgt * 0.5 * asp
            x += hgt * 0.5 * asp

    def stamp(self, x, y, r, col="#A5302A"):
        dx, dy = (self.xx - x) * self.w / self.h, self.yy - y
        d = np.hypot(dx, dy)
        star = d < r * 0.5 * (0.62 + 0.38 * np.cos(5 * np.arctan2(dy, dx)))
        for m in (np.abs(d - r) < r * 0.07, np.abs(d - r * 0.74) < r * 0.05, star):
            self.fill(m & (self.grain > 0.25), col, 0.7)


def papers():
    out, ink, red, blue = {}, "#2B2723", "#7C211C", "#2C3E7A"
    p = Ink(420, 560, "#E3D5AE", 1)  # daily schedule: a table
    p.rect(0.08, 0.86, 0.92, 0.94, "#3A4A5C")
    p.line(0.20, 0.82, 0.885, 0.034, "#E3D5AE")
    p.frame(0.08, 0.10, 0.92, 0.83, 0.005, ink)
    for x in (0.30, 0.72):
        p.rect(x, 0.10, x + 0.005, 0.83, ink)
    for i in range(10):
        y = 0.10 + 0.073 * i
        p.rect(0.08, y, 0.92, y + 0.003, ink)
        p.line(0.11, 0.27, y + 0.022, 0.026)
        p.line(0.33, 0.69 - 0.05 * (i % 3), y + 0.022, 0.026)
        if i % 3 != 1:
            p.line(0.75, 0.89, y + 0.022, 0.026, red)
    p.rect(0.09, 0.394, 0.91, 0.462, "#D9A93B", 0.35)
    p.stamp(0.76, 0.16, 0.085)
    out["schedule"] = p.im
    p = Ink(380, 560, "#DCCFA9", 2)  # rules
    p.line(0.18, 0.84, 0.89, 0.045, red)
    p.rect(0.10, 0.865, 0.90, 0.870, red)
    for i in range(9):
        y = 0.80 - 0.080 * i
        p.rect(0.10, y + 0.002, 0.135, y + 0.022, ink)
        p.line(0.18, 0.90 - 0.03 * (i % 4), y, 0.024)
        p.line(0.18, 0.66 - 0.06 * (i % 4), y - 0.034, 0.024)
    p.line(0.12, 0.42, 0.055, 0.026, blue)
    p.stamp(0.74, 0.10, 0.075, blue)
    out["rules"] = p.im
    p = Ink(560, 700, "#D9B878", 3)  # torn poster: sunset, sea and a palm
    x, y = p.xx, p.yy
    inside = (x > 0.04) & (x < 0.96)
    p.rect(0.04, 0.34, 0.96, 0.96, "#D98A4A", 0.85)
    g = np.arctan2(y - 0.50, (x - 0.62) * 0.8)
    p.fill((np.sin(g * 16) > 0) & (y > 0.36) & (y < 0.96) & inside, "#E8B062", 0.7)
    p.fill(np.hypot((x - 0.62) * 0.8, y - 0.50) < 0.15, "#F0DDA0", 0.95)
    p.rect(0.04, 0.0, 0.96, 0.44, "#3F7C86", 0.9)
    for _ in range(22):
        yy, xx = p.r.uniform(0.05, 0.42), p.r.uniform(0.40, 0.75)
        p.rect(xx, yy, xx + p.r.uniform(0.04, 0.16), yy + 0.006, "#E8CE96", 0.7)
    p.fill((y < 0.16 + 0.10 * np.sin(x * 3.0 + 0.9)) & inside, "#C8A462", 0.95)
    p.fill((np.abs(x - 0.24 - 0.30 * (y - 0.2) ** 2) < 0.016) & (y > 0.15) & (y < 0.74), "#3B2A22", 0.95)
    for g in (-0.5, 0.15, 0.75, 1.6, 2.4, 3.0, 3.7):
        dx, dy = (x - 0.328) * 0.8, y - 0.74
        t = dx * math.cos(g) + dy * math.sin(g)
        s = -dx * math.sin(g) + dy * math.cos(g) + 1.5 * t * t * (1 if math.cos(g) > 0 else -1)
        p.fill((t > 0) & (t < 0.24) & (np.abs(s) < 0.026 * np.sin(np.clip(t / 0.24, 0, 1) * PI) ** 0.6 * (0.7 + 0.3 * np.sin(t * 220))), "#2F4A30", 0.95)
    p.line(0.36, 0.92, 0.865, 0.07, "#7C2A22")
    out["poster"] = p.im
    p = Ink(300, 360, "#CDBF97", 4)  # wanted picture: a face without features
    p.frame(0.05, 0.05, 0.95, 0.95, 0.008, ink)
    p.rect(0.12, 0.30, 0.88, 0.88, "#9A9484")
    for i in range(6):
        p.rect(0.12, 0.34 + i * 0.09, 0.88, 0.344 + i * 0.09, "#6E695D")
    d = np.hypot((p.xx - 0.5) * 0.9, (p.yy - 0.63) * 0.86)
    p.fill((np.hypot((p.xx - 0.5) / 0.36, (p.yy - 0.30) / 0.17) < 1) & (p.yy > 0.30), "#C46A2C", 0.9)
    p.rect(0.43, 0.42, 0.57, 0.54, "#A47E5E")
    p.fill(d < 0.125, "#B08A68", 0.95)
    p.fill((d < 0.135) & (p.yy > 0.67), "#33291F", 0.95)
    p.line(0.16, 0.84, 0.17, 0.07, red)
    p.line(0.20, 0.70, 0.09, 0.035)
    out["wanted"] = p.im
    for i, (nm, col) in enumerate((("note_blue", "#A9BFC4"), ("note_yellow", "#E0C865"), ("note_white", "#E6DFC8"))):
        p = Ink(260, 300, col, 6 + i)
        for k in range(8 - i):
            p.rect(0.06, 0.10 + k * 0.10, 0.94, 0.104 + k * 0.10, "#7C93A8", 0.5)
            p.line(0.10, 0.88 - 0.1 * ((k * 3) % 4), 0.112 + k * 0.10, 0.05, blue if i else ink)
        if i == 2:
            p.stamp(0.72, 0.24, 0.12)
        out[nm] = p.im
    return out


def notice_board():
    a = Asset("SM_Dorm_Yard_NoticeBoard", seed=20)
    for k, im in papers().items():
        style("pp_" + k, kind="plain", a="#D8C79C", b="#BBA878", under="#E8DCBC", wear=0.2, rough=0.92, bump=0.05, streaks=0.35, grime=0.6, image=im)
    px = 0.725
    for s in (1, -1):  # posts in stone and mortar, propped from behind
        a.box((0.085, 0.085, 1.80), (s * px, 0, 0.90), "wood_weathered", bevel=0.008, warp=0.005, cuts=6, rot=(0, 0.006 * s, 0))
        for k in range(7):
            g, o, t = k * 2 * PI / 7 + s, Vector((k, s, 3)), bmesh.new()
            bmesh.ops.create_icosphere(t, subdivisions=2, radius=a.rng.uniform(0.045, 0.065))
            for v in t.verts:
                v.co *= 1 + 0.28 * noise.noise(v.co * 14 + o)
                v.co.z *= 0.75
            a.add(t, "concrete", (s * px + 0.092 * math.cos(g), 0.092 * math.sin(g), 0.020), smooth=True)
        turn(a, [(0.10, -0.01), (0.092, 0.035), (0.070, 0.055), (0.040, 0.062)], (s * px, 0, 0), "concrete", segs=14)
        beam(a, (s * px, 0.36, 0.0), (s * px, 0.030, 0.80), 0.050, 0.032, "wood_dark", bevel=0.004)
        a.bolt((s * (px + 0.0425), 0.0, 0.79), normal=(s, 0, 0), r=0.010)
    # back boards with gaps, cork on them, frame
    z0, z1, n, yb = 0.80, 1.66, 6, -0.052
    with dens(a, 0.5):
        for k in range(n):
            h = (z1 - z0) / n
            a.box((1.56 + a.rng.uniform(-0.02, 0.02), 0.018, h - 0.007), (a.rng.uniform(-0.01, 0.01), yb, z0 + h * (k + 0.5)), "wood_weathered" if k % 3 else "wood_pale", bevel=0.003, warp=0.003, cuts=5)
    yc, off = yb - 0.0155, Vector((1, 5, 2))

    def cork(u, v, w):
        x, z = (u - 0.5) * 1.44, z0 + 0.04 + v * (z1 - z0 - 0.08)
        k = max(0, 1 - math.hypot(x + 0.66, z - 0.88) / 0.16)  # the lower left corner crumbles
        return Vector((x, yc + (0.006 if w == 0 else -0.004) + w * (0.0025 * noise.noise(Vector((x * 12, z * 12, 0)) + off) + 0.008 * k), z))
    shell(a, cork, 14, 9, "cork")
    ys = yc - 0.004  # face of the cork
    for p, q, w, m in (((-0.80, z1 - 0.012), (0.80, z1 - 0.004), 0.075, "wood_dark"), ((-0.79, z0 + 0.022), (0.80, z0 + 0.016), 0.075, "wood_dark"),
                       ((-0.755, z0 - 0.02), (-0.750, z1 + 0.03), 0.07, "wood_dark"), ((0.752, z0 - 0.025), (0.755, z1 + 0.02), 0.07, "wood_pale")):
        up = abs(p[0] - q[0]) < 0.1
        y = yc - (0.024 if up else 0.012)
        beam(a, (p[0], y, p[1]), (q[0], y, q[1]), 0.024, w, m, up=X if up else Z, bevel=0.004)
    for sx in (1, -1):
        for z, d in ((z0 + 0.034, 1), (z1 - 0.022, 1), (z0 + 0.008, -1), (z1 + 0.006, -1)):
            a.cyl(0.0055, 0.003, (sx * 0.753 + d * 0.018, yc - 0.0368, z), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
    beam(a, (-0.55, yc - 0.040, z0 - 0.022), (0.50, yc - 0.040, z0 - 0.026), 0.075, 0.018, "wood_weathered", bevel=0.003)  # shelf strip
    for x in (-0.42, 0.36):
        gusset(a, (x, yc + 0.006, z0 - 0.033), -Y, -Z, 0.070, 0.07, "steel_rusty", 0.004)

    def pin(x, z, y, mat="steel_rusty"):
        a.cyl(0.0012, 0.012, (x, y - 0.002, z), "steel", rot=(PI / 2, 0, 0), segs=5)
        a.sphere(0.0052, (x, y - 0.006, z), mat, scale=(1, 0.7, 1), u=10, v=6)

    def sheet(nm, x, z, w, h, rot, lift=0.0, curl=(0, 0, 0, 0), torn=False, pins=((0.5, 0.95),), head="steel_rusty", nu=8, nv=10):
        """A paper on the cork. curl: how far each corner (bottom left, bottom right, top left, top right) comes off."""
        M = frame(-Y, Z, (x, ys - 0.0030 - lift, z)) @ rotm("Z", rot)
        Mi, o = M.inverted(), Vector((x * 3, z * 3, 1))

        def fn(u, v, k):
            if torn:  # a ragged lower edge, deeper on the right
                cut = 0.05 + 0.30 * max(0, u - 0.35) + 0.09 * noise.noise(Vector((u * 9, 2, 1))) + 0.05 * noise.noise(Vector((u * 26, 7, 1)))
                v = v + max(0, cut) * (1 - v)
            d = 0.0015 * (1 + noise.noise(Vector((u * 3, v * 3, 0)) + o))
            for c, (cu, cv) in zip(curl, ((0, 0), (1, 0), (0, 1), (1, 1))):
                d += c * max(0, 1 - math.hypot((u - cu) * w, (v - cv) * h) / (0.42 * min(w, h))) ** 1.8
            return M @ Vector(((u - 0.5) * w, (v - 0.5) * h, d + 0.0005 * k))

        def uv(co):
            q = Mi @ co
            return q.x / w + 0.5, q.y / h + 0.5, 0.0
        with dens(a, 1.7):
            shell(a, fn, nu, nv, "pp_" + nm, uv)
        for u, v in pins:
            q = M @ Vector(((u - 0.5) * w, (v - 0.5) * h, 0.0025))
            pin(q.x, q.z, q.y, head)
    sheet("poster", -0.43, 1.255, 0.44, 0.55, 1.5, torn=True, curl=(0.02, 0.05, 0, 0.02), pins=((0.06, 0.95), (0.93, 0.94), (0.06, 0.16)), nu=24, nv=12)
    sheet("schedule", 0.035, 1.275, 0.33, 0.44, -1.2, curl=(0.0, 0.035, 0, 0), pins=((0.06, 0.95), (0.94, 0.95), (0.06, 0.06)), head="paint_red")
    sheet("rules", 0.385, 1.305, 0.27, 0.40, 1.8, curl=(0.03, 0.02, 0, 0.012), pins=((0.5, 0.95),))
    sheet("wanted", 0.610, 1.20, 0.17, 0.205, -4, lift=0.002, curl=(0, 0.02, 0, 0), pins=((0.5, 0.94),), head="paint_blue", nu=6, nv=6)
    sheet("note_yellow", -0.16, 0.985, 0.11, 0.125, 5, lift=0.002, curl=(0.02, 0.012, 0, 0), pins=((0.5, 0.92),), head="paint_red", nu=6, nv=6)
    sheet("note_blue", 0.24, 0.985, 0.13, 0.15, -6, lift=0.003, curl=(0.0, 0.03, 0, 0), pins=((0.5, 0.93),), nu=6, nv=6)
    sheet("note_white", 0.44, 1.005, 0.14, 0.165, 3, lift=0.003, curl=(0.02, 0.0, 0.0, 0.02), pins=((0.12, 0.93),), nu=6, nv=6)
    for x, z in ((0.61, 1.50), (0.56, 1.47), (-0.62, 0.955), (0.02, 0.965), (0.62, 1.04), (-0.175, 1.53), (0.215, 1.53)):  # pins of sheets long gone
        pin(x, z, ys, a.rng.choice(("steel_rusty", "steel_rusty", "paint_red", "paint_blue")))
    for x, z, g in ((0.61, 1.485, 0.4), (-0.175, 1.515, -0.3)):  # scraps still under a pin
        def scrap(u, v, k, x=x, z=z, g=g):
            p, q = (u - 0.5) * 0.045, (v - 0.35) * 0.035 * (1 + 0.8 * noise.noise(Vector((u * 8, x * 9, 1))))
            return Vector((x + p * math.cos(g) - q * math.sin(g), ys - 0.0035 - 0.004 * (1 - v) - 0.0005 * k, z + p * math.sin(g) + q * math.cos(g)))
        shell(a, scrap, 7, 3, "cloth_tape")
    # pencil on a string
    nail = Vector((0.66, yc - 0.0355, z0 + 0.02))
    a.cyl(0.003, 0.02, nail, "steel_rusty", rot=(PI / 2, 0, 0), segs=6)
    a.tube(smooth_pts([nail + Vector((0, -0.006, -0.003)), nail + Vector((0.006, -0.012, -0.12)), nail + Vector((0.004, -0.014, -0.232))], 6), 0.0014, "rope", segs=4)
    with at(a, Matrix.Translation(nail + Vector((0.001, -0.014, -0.28))) @ rotm("Y", 4)):
        a.cyl(0.0042, 0.10, (0, 0, 0), "paint_yellow", segs=6)
        turn(a, [(0.0042, -0.050), (0.0012, -0.064), (0, -0.068)], (0, 0, 0), "wood_pale", segs=6)
        a.cyl(0.0048, 0.006, (0, 0, 0.046), "rope", segs=8)
    # roof: rafters, purlins, four small tins with a ridge cap and a brick on it
    zr, sl = 1.945, math.radians(27)
    tn = math.tan(sl)
    for s in (1, -1):
        for e in (1, -1):
            beam(a, (s * px, 0.0, zr - 0.030), (s * px, e * 0.245, zr - 0.030 - 0.245 * tn), 0.040, 0.045, "wood_dark", bevel=0.004)
        a.box((0.07, 0.075, 0.16), (s * px, 0, 1.845), "wood_weathered", bevel=0.005)
    beam(a, (-0.80, 0, zr - 0.018), (0.80, 0, zr - 0.022), 0.040, 0.035, "wood_weathered", bevel=0.004)
    for e in (1, -1):
        for k, t in enumerate((0.11, 0.225)):
            beam(a, (-0.82, e * t, zr - 0.004 - t * tn), (0.82 - 0.03 * k, e * t, zr - 0.004 - t * tn), 0.030, 0.016, "wood_weathered", up=(0, e * math.sin(sl), math.cos(sl)), bevel=0.003)
        nn, l = Vector((0, e * math.sin(sl), math.cos(sl))), 0.315
        with dens(a, 0.8 if e < 0 else 0.6):
            for k, (x, m) in enumerate(((-0.43, "steel_rusty"), (0.406, "tin"))):  # eleven waves further, so the sheets nest
                c = Vector((x, e * (0.004 + l / 2 * math.cos(sl)), zr + 0.016 + 0.004 * k - l / 2 * math.sin(sl)))
                a.sheet((0.90, l), c, m, rot=(-e * sl, 0.0, 0.003 * (1 if k else -1)), amp=0.0075, bent=-0.018 if (k, e) == (1, -1) else 0.0, per=6, rows=5)
        for x in (-0.80, -0.50, -0.20, 0.10, 0.40, 0.70):
            p = Vector((x, e * 0.215, zr + 0.016 - 0.215 * tn)) + nn * 0.010
            a.cyl(0.012, 0.0025, p, "rubber", rot=frame(nn), segs=10)
            a.sphere(0.0065, p + nn * 0.002, "steel_rusty", scale=(1, 1, 0.7), u=8, v=5)
    strap(a, [(0, y, zr + z) for y, z in ((-0.055, 0.0055), (-0.030, 0.019), (-0.008, 0.032), (0.008, 0.032), (0.030, 0.019), (0.055, 0.0055))], X, 1.72, 0.0016, "steel_rusty")
    block(a, (0.17, 0.085, 0.055), (0.33, 0.0, zr + 0.059), chips=3, chip=0.02, rot=(0, 0, 0.2), bevel=0.006)
    note("NoticeBoard: paper face y", round(ys, 3), "board x +-0.79, z", z0, "..", z1, "props reach y +0.37")
    return a, 2048, dict(cam=(0.35, -1.35, 0.15)), [("papers", (0.05, -0.08, 1.23), 0.60, (0.05, -1, 0.05)), ("left", (-0.35, -0.08, 1.25), 0.36, (0.5, -1, 0.25)), ("roof", (0.2, 0, 1.75), 0.6, (0.7, -1, 0.8))]


def water_tap():
    a = Asset("SM_Dorm_Yard_WaterTap", seed=21)
    W, D, H, t, cy = 0.78, 0.46, 0.36, 0.062, -0.06  # trough
    fy = cy - D / 2
    style("trough_wet", like="trough", zones=[
        zone((0, cy, 0.335), (0.335, 0.17, 0.085), ALGAE, n=14.0), zone((0.0, fy, 0.16), (0.12, 0.04, 0.24), ALGAE, k=0.8, n=10.0),
        zone((0.30, fy, 0.02), (0.22, 0.06, 0.07), ALGAE, k=0.8), zone((-0.33, fy, 0.02), (0.16, 0.06, 0.05), ALGAE, k=0.7),
        zone((0.0, fy, 0.16), (0.05, 0.05, 0.16), dict(col="#4A4740", rough=0.35, metal=0.0, k=0.8)), zone((0.0, 0.17, 0.2), (0.2, 0.06, 0.25), ALGAE, k=0.7)])
    style("wet_pipe", like="steel", a="#7E8484", b="#666C6C", rust=0.55, zones=[zone((0, 0.2, 0.42), (0.1, 0.1, 0.12), ALGAE, k=0.8)])
    off = Vector((3, 1, 8))

    def ring(w, d, r, z, rough=0.005):
        P, out = [], rrect(w, d, r, 5)
        for i, (x, y) in enumerate(out):  # extra points on the straight runs
            x2, y2 = out[(i + 1) % len(out)]
            m = 5 if math.hypot(x2 - x, y2 - y) > 0.08 else 1
            for k in range(m):
                q = Vector((x + (x2 - x) * k / m, cy + y + (y2 - y) * k / m, z))
                P.append(q + Vector(noise.noise_vector(q * 7 + off)) * rough + Vector(noise.noise_vector(q * 25 + off)) * rough * 0.4)
        return P
    iw, id_ = W - 2 * t, D - 2 * t
    loft(a, [ring(W + 0.02, D + 0.02, 0.03, 0.0, 0), ring(W + 0.018, D + 0.018, 0.03, 0.05), ring(W + 0.01, D + 0.01, 0.03, 0.14), ring(W, D, 0.03, 0.24), ring(W - 0.004, D - 0.004, 0.03, H - 0.022, 0.004),
             ring(W - 0.010, D - 0.010, 0.028, H - 0.008, 0.003), ring(W - 0.026, D - 0.026, 0.024, H, 0.004), ring(iw + 0.038, id_ + 0.038, 0.030, H, 0.004), ring(iw + 0.022, id_ + 0.022, 0.032, H - 0.002, 0.003),
             ring(iw, id_, 0.034, H - 0.014, 0.003), ring(iw - 0.008, id_ - 0.008, 0.034, H - 0.05, 0.004), ring(iw - 0.03, id_ - 0.03, 0.040, H - 0.16, 0.004)], "trough_wet")
    # standpipe behind the trough, strapped to a stake
    py, r, zt = cy + D / 2 + 0.050, 0.0165, 0.885
    ty = py - 0.150  # where the tap is screwed on
    nose = Vector((0, ty - 0.105, zt - 0.072))
    a.box((0.080, 0.060, 1.12), (-0.004, py + r + 0.032, 0.555), "wood_weathered", bevel=0.007, warp=0.004, cuts=5)
    block(a, (0.24, 0.17, 0.07), (0, py + 0.028, 0.018), chips=3, chip=0.03, bevel=0.008)
    a.tube([(0, py, 0.02)] + smooth_pts([(0, py, zt - 0.045), (0, py - 0.003, zt - 0.018), (0, py - 0.018, zt - 0.003), (0, py - 0.045, zt)], 3) + [(0, ty, zt)], r, "wet_pipe", segs=14)
    for c, d in (((0, py, zt - 0.055), Z), ((0, py - 0.050, zt), Y), ((0, py, 0.50), Z)):  # malleable iron fittings
        turn(a, [(r, -0.019), (r + 0.0065, -0.017), (r + 0.0065, -0.009), (r + 0.003, -0.006), (r + 0.003, 0.006), (r + 0.0065, 0.009), (r + 0.0065, 0.017), (r, 0.019)], c, "iron_cast", rot=around(d), segs=16)
    for z in (0.30, 0.70):  # pipe straps on the stake
        q = r + 0.0018
        P = [(-0.038, py + r + 0.0005, z), (-0.022, py + r, z)] + [(-q * math.cos(g), py - q * math.sin(g), z) for g in [PI * i / 8 for i in range(9)]] + [(0.022, py + r, z), (0.034, py + r + 0.0005, z)]
        strap(a, P, Z, 0.020, 0.002, "steel_rusty")
        for x in (-0.031, 0.028):
            a.bolt((x, py + r - 0.001, z), normal=(0, -1, 0), r=0.0055)
    for k in range(4):  # wire from an older repair
        P = [((r + 0.002) * math.cos(g), py - (r + 0.002) * math.sin(g)) for g in [PI * (i + 0.5) / 8 for i in range(8)]]
        P += [(-0.0455, py + r + 0.004), (-0.0455, py + r + 0.062), (-0.040, py + r + 0.0655), (0.033, py + r + 0.0655), (0.0385, py + r + 0.062), (0.0385, py + r + 0.004)]
        a.tube([(x, y, 0.595 + 0.005 * k + 0.003 * math.sin(i + k)) for i, (x, y) in enumerate(P)], 0.0018, "steel_rusty", segs=4, closed=True)
    # water with rings under the drop, floating leaves
    wz, rim = H - 0.055, ring(iw - 0.006, id_ - 0.006, 0.034, H - 0.055, 0)
    wr = []
    for i in range(11):
        row = []
        for p in rim:
            q = Vector((0, nose.y, wz)).lerp(p, max(0.02, (i / 10) ** 1.4))
            d = math.hypot(q.x, q.y - nose.y)
            row.append(q + Z * 0.0035 * math.cos(d * 2 * PI / 0.034) * math.exp(-d / 0.05))
        wr.append(row)
    loft(a, wr + [[p - Z * 0.02 for p in rim]], "water")
    for k in range(6):
        M = move(a.rng.uniform(-0.27, 0.27), cy + a.rng.uniform(-0.11, 0.11), wz) @ rotm("Z", a.rng.uniform(0, 360))
        shell(a, lambda u, v, w: M @ Vector(((u - 0.5) * 0.045, (v - 0.5) * 0.018 * math.sin(0.1 + u * 2.9), 0.003 + 0.004 * (2 * u - 1) ** 2 + 0.0006 * w)), 6, 2, "leaf")
    # overflow spout in front, below it the stain
    a.cyl(0.019, 0.07, (0, fy - 0.014, H - 0.075), "steel_rusty", rot=(PI / 2 + 0.12, 0, 0), segs=14)
    with at(a, frame(-Y, Z, (0, fy, H - 0.075)) @ rotm("X", 7)):
        a.cyl(0.0145, 0.003, (0, 0, 0.0485), "black_paint", segs=14)
    turn(a, [(0.042, -0.006), (0.038, 0.004), (0.028, 0.010), (0.017, 0.012)], (0, fy, H - 0.0745), "trough_wet", rot=frame(-Y), segs=14)
    # brass bib tap; in this frame z is forwards and y is up
    up = Matrix.Rotation(-PI / 2, 4, "X")
    with at(a, frame(-Y, Z, (0, ty, zt))):
        a.cyl(0.0235, 0.016, (0, 0, 0.004), "brass", segs=6, bevel=0.002)
        turn(a, [(0.019, 0.010), (0.0205, 0.014), (0.0165, 0.020), (0.0165, 0.030), (0.021, 0.036), (0.0235, 0.048), (0.021, 0.060), (0.0165, 0.066), (0.0155, 0.072), (0, 0.072)], (0, 0, 0), "brass", segs=18)
        a.tube(smooth_pts([(0, 0, 0.056), (0, -0.003, 0.082), (0, -0.018, 0.100), (0, -0.052, 0.105)], 5), 0.0145, "brass", segs=14)
        turn(a, [(0.0, 0.004), (0.0115, 0.004), (0.0115, 0.0), (0.0175, 0.0), (0.0185, 0.004), (0.0185, 0.014), (0.0145, 0.020)], (0, -0.072, 0.105), "brass", rot=up, segs=16)
        a.cyl(0.0165, 0.014, (0, 0.028, 0.048), "brass", rot=(PI / 2, 0, 0), segs=6, bevel=0.002)
        a.cyl(0.0115, 0.022, (0, 0.042, 0.048), "brass", rot=(PI / 2, 0, 0), segs=14)
        a.cyl(0.0055, 0.026, (0, 0.062, 0.048), "brass", rot=(PI / 2, 0, 0), segs=10)
        with at(a, move(0, 0.072, 0.048) @ up @ rotm("Z", 24)):
            turn(a, [(0, 0.006), (0.009, 0.005), (0.011, 0.0), (0.009, -0.005), (0, -0.006)], (0, 0, 0), "brass", segs=12)
            for s in (1, -1):
                a.tube([(0, 0, 0), (s * 0.018, 0, 0.0005), (s * 0.034, 0, 0.002)], 0.0052, "brass", segs=8)
                a.sphere(0.0080, (s * 0.037, 0, 0.002), "brass", scale=(1, 1, 0.8), u=10, v=7)
    turn(a, [(0, 0.016), (0.0016, 0.010), (0.0042, 0.003), (0.0050, -0.002), (0.0036, -0.006), (0, -0.0075)], nose - Z * 0.010, "drop", segs=10)
    wrap(a, (0, ty + 0.036, zt), (0, ty + 0.012, zt), r, "cloth_tape", width=0.011, n=14)
    # enamel mug on a chain; it stands on the back rim of the trough
    hook = Vector((0.026, py + r + 0.004, 0.79))
    a.tube(smooth_pts([hook + Vector((0, 0.02, 0)), hook + Vector((0, -0.022, 0)), hook + Vector((0, -0.034, 0.010)), hook + Vector((0, -0.030, 0.022))], 4), 0.0028, "steel_rusty", segs=6)
    mc, mr, mh = Vector((0.225, cy + D / 2 - 0.034, H + 0.001)), 0.041, 0.080
    turn(a, [(0, 0.002), (mr - 0.006, 0.0), (mr - 0.001, 0.004), (mr, 0.010), (mr, mh - 0.004), (mr + 0.0025, mh - 0.001), (mr + 0.0015, mh + 0.0015), (mr - 0.001, mh), (mr - 0.002, mh - 0.006),
             (mr - 0.002, 0.010), (mr - 0.008, 0.004), (0, 0.004)], mc, "mug", segs=22)
    turn(a, [(mr + 0.0026, mh - 0.0035), (mr + 0.0036, mh), (mr + 0.0008, mh + 0.0028), (mr - 0.002, mh + 0.0004)], mc, "mug_rim", segs=22)
    hd = Vector((-0.80, -0.60, 0)).normalized()
    a.tube(smooth_pts([mc + hd * (mr + e) + Z * z for e, z in ((-0.001, 0.064), (0.020, 0.064), (0.028, 0.048), (0.022, 0.026), (-0.001, 0.020))], 4), 0.0042, "mug", segs=7)
    chain(a, [hook + Vector((0, -0.030, 0.004)), hook + Vector((0.022, -0.040, -0.16)), (0.075, py - 0.048, 0.49), (0.115, py - 0.060, 0.415), mc + hd * (mr + 0.026) + Z * 0.054], "chain", ln=0.020, w=0.0125, r=0.0017, segs=4)
    # soap in a tin lid on the front left rim
    sc = Vector((-0.24, fy + 0.034, H + 0.002))
    turn(a, [(0, 0.0), (0.036, 0.0), (0.039, 0.003), (0.040, 0.013), (0.038, 0.013), (0.037, 0.004), (0, 0.002)], sc, "tin", segs=20)
    a.box((0.048, 0.030, 0.016), sc + Vector((0.002, 0, 0.0105)), "soap", rot=(0.05, 0.04, 0.5), bevel=0.006, segs=3)
    # pebbles and weeds round the foot
    for k in range(9):
        q = a.rng.uniform(0.010, 0.022)
        a.sphere(q, (a.rng.uniform(-0.40, 0.40), fy - 0.022 - a.rng.uniform(0, 0.02), q * 0.35), "concrete", scale=(1.2, 1, 0.65), rot=(0, 0, a.rng.uniform(0, 3)), u=9, v=6)
    for k in range(26):
        x, y = ((-0.37, fy - 0.020), (0.36, fy - 0.022), (0.14, py + 0.03))[k % 3]
        x, y, g = x + a.rng.uniform(-0.03, 0.03), y + a.rng.uniform(-0.012, 0.012), a.rng.uniform(0, 6.28)
        h, b = a.rng.uniform(0.05, 0.13), a.rng.uniform(0.015, 0.05)
        d, s = Vector((math.cos(g), math.sin(g), 0)), Vector((-math.sin(g), math.cos(g), 0))
        with dens(a, 0.6):
            shell(a, lambda u, v, w: Vector((x, y, -0.002)) + d * (b * v * v + 0.0008 * w) + s * (u - 0.5) * 0.007 * (1 - 0.9 * v) + Z * h * v * (1 - 0.15 * v), 1, 4, "weed")
    note("WaterTap: nozzle", tuple(round(v, 3) for v in nose), "water z", round(wz, 3), "trough x +-0.39, y", round(fy, 3), "..", round(cy + D / 2, 3), "high", H)
    return a, 1024, dict(cam=(0.75, -1.2, 0.75)), [("tap", (0.05, 0.05, 0.80), 0.24, (0.8, -1, 0.45)), ("trough", (0.05, -0.05, 0.36), 0.42, (0.4, -0.8, 0.9))]


BUILD = dict(Gym_PullUpBars=pull_up_bars, Gym_ParallelBars=parallel_bars, Gym_Bench=bench, Gym_Barbell=barbell, Gym_Dumbbells=dumbbells, Gym_PlateStack=plate_stack,
             Gym_Sandbag=sandbag, Yard_LampPost=lamp_post, Yard_Loudspeaker=loudspeaker, Yard_NoticeBoard=notice_board, Yard_WaterTap=water_tap)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tex = next((int(x[6:]) for x in argv if x.startswith("--tex=")), None)
    names = [x.replace("SM_", "").replace("Dorm_", "") for x in argv if not x.startswith("--")] or list(BUILD)
    base = {k: dict(v) for k, v in STYLES.items()}
    for nm in names:
        STYLES.clear()
        STYLES.update({k: dict(v) for k, v in base.items()})
        a, full, view, close = BUILD[nm]()
        ob = a.finish(tex=tex or full, preview=False)
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        shoot(ob.name, (co.min(0), co.max(0)), **view)
        for tag, c, r, cam in close:
            v = Vector((r, r, r)) / math.sqrt(3)
            shoot("%s_%s" % (ob.name, tag), (Vector(c) - v, Vector(c) + v), cam, size=(900, 700))
    print("\n".join("[GYM] " + x for x in REPORT))


if __name__ == "__main__":
    main()
