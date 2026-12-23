"""
G-91: the fishing rod and its reel, five levels, from a peeled branch with a wooden spool to split cane with a brass reel.

  blender --background --factory-startup --python Tools/Blender/build_tool_rod_g91.py -- [1..5] [rod] [reel] [bake] [check] [near] [look] [icon]
      no word but levels: a draft picture of each; bake: SM_Tool_Rod_L<n> (1024) and SM_Tool_Reel_L<n> (512); check: may the reel turn freely, and the measures

The rod stands along +Z from 0 to the middle of its tip ring (z 1.60); the player looks at it from -X. The reel turns round X at (y 0, z 0.443), its own
origin lies at x -0.090. Reel and frame are drawn as the player sees them: u to the right, v up, w towards the player (the matrix FACE).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit                                                                      # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from tool_kit_g91 import Shaft, Tool, baked, frame, icon, studio, style, words                     # noqa: E402

PI = math.pi
AXIS_Z, REEL_X, KNOB, KNOB_W = 0.443, -0.090, 0.112, 0.060
FACE = Matrix(((0, 0, -1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
SEAT = Matrix.Translation((REEL_X, 0, AXIS_Z)) @ FACE
FRONT = PI                                                                                         # the side of the handle that looks at the player
LINE_R, LINE_W = 0.080, -0.006                                                                     # the wound line: its radius and its middle
SIDE = PI * 1.39                                                                                   # where the lure is parked: right of the rod, a little to the front

style("rod_silk_red", like="tk_thread", a="#9A2C20", b="#701C15", under="#C2604C", rough=0.5)
style("rod_silk_green", like="tk_thread", a="#3E6147", b="#2A4532", under="#7E9C7C", rough=0.55)
style("rod_silk_black", like="tk_thread", a="#2B2725", b="#1C1918", under="#5E554D", rough=0.5)
style("rod_white", like="paint_white", a="#E4DDCB", b="#C9C0AA", under="#8D8A85", wear=0.35, rough=0.45, edge=0.003, dust=0.0, streaks=0.0)
style("rod_cane", like="tk_wood_dark", a="#6E3F22", b="#40230F", under="#A06B40", rough=0.32, bump=0.25)
style("rod_line", like="tk_cord", a="#D8CBA6", b="#B5A37A", under="#EFE6C8")
style("rod_cord", like="tk_cord")
style("rod_twine", like="tk_cord")
style("rod_plank", like="tk_wood_old", a="#AE9063", b="#7F6442", under="#D0B485", rough=0.82, bump=0.7)


STRIPES = {"rod_twine": (2, 0.0050), "rod_silk_red": (2, 0.0047), "rod_silk_green": (2, 0.0047), "rod_silk_black": (2, 0.0047), "rod_line": (0, 0.0040), "rod_cord": (0, 0.0062)}    # axis, how far apart


def surfaces(a):
    """What the kit's surfaces lack: the turns of the thread, the pores of the cork"""
    for name in a.mats:
        if name not in STRIPES and name not in ("tk_cork", "tk_cloth"):
            continue
        nt = kit._material(name).node_tree
        N, L = nt.nodes, nt.links
        def n(t, ins=None, **props):
            x = N.new(t)
            for k, v in props.items():
                setattr(x, k, v)
            for k, v in (ins or {}).items():
                if hasattr(v, "is_output"):
                    L.new(v, x.inputs[k])
                else:
                    x.inputs[k].default_value = v
            return x
        bs, bump = (next(x for x in N if x.type == t) for t in ("BSDF_PRINCIPLED", "BUMP"))
        pos = n("ShaderNodeNewGeometry").outputs["Position"]
        if name in STRIPES:
            ax, step = STRIPES[name]
            xyz = n("ShaderNodeSeparateXYZ", {0: pos})
            at = xyz.outputs[ax]
            if ax == 0:                                                                            # on the spool: along its axis, and outwards on its side
                r = n("ShaderNodeVectorMath", {0: n("ShaderNodeCombineXYZ", {1: xyz.outputs[1], 2: xyz.outputs[2]}).outputs[0]}, operation="LENGTH").outputs["Value"]
                at = n("ShaderNodeMath", {0: at, 1: r}, operation="ADD").outputs[0]
            wave = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: at, 1: 2 * PI / step}, operation="MULTIPLY").outputs[0]}, operation="SINE").outputs[0]
            dark = n("ShaderNodeMapRange", {"Value": wave, "From Min": 0.1, "From Max": -1.0, "To Max": 0.62}).outputs[0]
            col = "#1E1712"
            L.new(n("ShaderNodeMath", {0: bump.inputs["Height"].links[0].from_socket, 1: wave}, operation="ADD").outputs[0], bump.inputs["Height"])
            bump.inputs["Distance"].default_value = step * 0.16
        elif name == "tk_cloth":                                                                   # coarse sacking
            along = n("ShaderNodeSeparateXYZ", {0: n("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]})
            a1, a2 = (n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: along.outputs[k], 1: 2 * PI / 0.0052}, operation="MULTIPLY").outputs[0]}, operation="SINE").outputs[0] for k in (0, 1))
            wave = n("ShaderNodeMath", {0: a1, 1: a2}, operation="MULTIPLY").outputs[0]
            dark = n("ShaderNodeMapRange", {"Value": wave, "From Min": 0.0, "From Max": -1.0, "To Max": 0.20}).outputs[0]
            col = "#4A3B28"
            soft = n("ShaderNodeMath", {0: wave, 1: 0.22}, operation="MULTIPLY").outputs[0]
            L.new(n("ShaderNodeMath", {0: bump.inputs["Height"].links[0].from_socket, 1: soft}, operation="ADD").outputs[0], bump.inputs["Height"])
        else:
            v = n("ShaderNodeTexVoronoi", {"Vector": n("ShaderNodeVectorMath", {0: pos, 1: (1.0, 1.0, 1.9)}, operation="MULTIPLY").outputs[0], "Scale": 125.0}).outputs["Distance"]
            f = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 60.0}).outputs[0]
            dark = n("ShaderNodeMapRange", {"Value": n("ShaderNodeMath", {0: v, 1: f}, operation="SUBTRACT").outputs[0], "From Min": -0.25, "From Max": -0.33, "To Max": 0.62}).outputs[0]
            col = "#5C3A1F"
        m = n("ShaderNodeMix", data_type="RGBA")
        c = [i for i in m.inputs if i.type == "RGBA"]
        L.new(dark, m.inputs[0])
        L.new(bs.inputs["Base Color"].links[0].from_socket, c[0])
        c[1].default_value = kit.lin(col)
        L.new(next(o for o in m.outputs if o.type == "RGBA"), bs.inputs["Base Color"])


# -- shapes ------------------------------------------------------------------------------------------------------------------
def rivet(a, p, n, mat="tk_brass", r=0.006, flat_=0.55, segs=8):
    """A round head, cheaper than the kit's"""
    q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
    spun(a, [(r, -0.0012), (r * 0.94, r * flat_ * 0.45), (r * 0.55, r * flat_ * 0.92), (0, r * flat_)], mat, segs, p, q, 1.2)


def spun(a, prof, mat, segs=24, loc=(0, 0, 0), rot=(0, 0, 0), angle=0.6, inner=False):
    """(radius, height) points turned round Z, with real edges; what is left open is taken for solid up to the axis (inner: a ring, seen from inside too)"""
    t, rings = bmesh.new(), []
    for r, z in prof:
        rings.append([t.verts.new((r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z)) for k in range(segs)] if r > 1e-5 else [t.verts.new((0, 0, z))])
    lids = [] if inner else [r for r in (rings[0], rings[-1]) if len(r) > 1]
    for A, B in list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if inner else []):
        for k in range(segs):
            j, vs = (k + 1) % segs, []
            for v in (A[k % len(A)], A[j % len(A)], B[j % len(B)], B[k % len(B)]):
                if v not in vs:
                    vs.append(v)
            if len(vs) > 2:
                t.faces.new(vs)
    lids = [t.faces.new(r) for r in lids]                                                          # closed for a moment, so that it knows its outside
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    if lids:
        bmesh.ops.delete(t, geom=lids, context="FACES_ONLY")
    out(a, t, mat, loc, rot, angle)


def out(a, t, mat, loc=(0, 0, 0), rot=(0, 0, 0), angle=0.6):
    """Like the kit's sharp(), but the sides of the faces are known already"""
    for f in t.faces:
        f.smooth = True
    es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle]
    if es:
        bmesh.ops.split_edges(t, edges=es)
    t.faces.layers.int.get("sharp") or t.faces.layers.int.new("sharp")                             # tells Tool.add to keep them
    a.add(t, mat, loc, rot)


def belt(a, rows, mat, angle=0.6):
    """A strip that closes round the axis, open at the side nobody sees; every row runs the same way across it"""
    t, n = bmesh.new(), len(rows)
    vs = [[t.verts.new(p) for p in r] for r in rows]
    for i in range(n):
        for k in range(len(rows[0]) - 1):
            t.faces.new((vs[i][k], vs[(i + 1) % n][k], vs[(i + 1) % n][k + 1], vs[i][k + 1]))
    t.normal_update()
    low = Vector((0, 0, rows[0][0].z))
    if sum(f.normal.dot(f.calc_center_median() - low) * f.calc_area() for f in t.faces) < 0:
        bmesh.ops.reverse_faces(t, faces=t.faces)
        t.normal_update()
    out(a, t, mat, angle=angle)


def hoop(a, r0, r1, w0, w1, mat, segs=36, b=0.0015, back=True, gs=None):
    """A flat ring round Z; r1 may be a function of the angle (lobes, teeth), gs: the angles to cut it at; back: does one ever see that side"""
    rim, rows = r1 if callable(r1) else (lambda g: r1), []
    for g in gs or [2 * PI * k / segs for k in range(segs)]:
        o = rim(g)
        sec = [(r0, w0), (r0, w1), (o - b, w1), (o, w1 - b), (o, w0)]
        rows.append([Vector((r * math.cos(g), r * math.sin(g), w)) for r, w in sec])
    if back:
        a.loft(rows, mat, closed=True, angle=0.6)
    else:
        belt(a, rows, mat)


def flat(a, pts, w0, w1, mat, bevel=0.0015, pc=None):
    """A flat piece in u, v from w0 to w1 (pc: which way its grain runs, else along its long side); its faces are cut into triangles here, so hollow outlines survive the export"""
    t = bmesh.new()
    f = t.faces.new([t.verts.new((x, y, w0)) for x, y in pts])
    new = bmesh.ops.extrude_face_region(t, geom=[f])["geom"]
    bmesh.ops.translate(t, vec=(0, 0, w1 - w0), verts=[v for v in new if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    if bevel:
        top = [e for e in t.edges if all(v.co.z > max(w0, w1) - 1e-6 for v in e.verts)]
        bmesh.ops.bevel(t, geom=top, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    bmesh.ops.triangulate(t, faces=[f for f in t.faces if len(f.verts) > 4])
    a.add(t, mat, pc=pc)


def ears(n, base, high, wide, turn=PI / 2, more=3):
    """An outline with n round ears for the posts, and the angles that draw it well"""
    near = lambda g: abs(math.remainder(g - turn, 2 * PI / n))
    gs = []
    for i in range(n):
        gs += [turn + 2 * PI * i / n + wide * q for q in (-1.0, -0.72, -0.42, 0.0, 0.42, 0.72)]
        gs += [turn + 2 * PI * i / n + wide + (2 * PI / n - 2 * wide) * q / more for q in range(more)]
    return (lambda g: base + high * (0.5 + 0.5 * math.cos(PI * min(1.0, near(g) / wide)))), gs


def web(a, n, hole, r0, r1, w0, w1, mat, m=16, turn=0.0, rc=None):
    """The face of a wheel between two radii with n holes in it; hole(angle) = the hole's radius that way (0 = outwards)"""
    rc = rc or (r0 + r1) / 2
    half = PI / n
    corners = [math.atan2(s * half * rc, r - rc) for r in (r0, r1) for s in (-1, 1)]
    ths = [-PI + 2 * PI * (k + 0.5) / m for k in range(m)]
    for c in corners:
        i = min(range(m), key=lambda k: abs(math.remainder(ths[k] - c, 2 * PI)))
        ths[i] = c
    t = bmesh.new()
    for s in range(n):
        g0, loops = turn + 2 * PI * s / n, []
        for th in ths:
            c, q, h = math.cos(th), math.sin(th), hole(th)
            k = min((r1 - rc) / c if c > 1e-6 else 9, (r0 - rc) / c if c < -1e-6 else 9, half * rc / abs(q) if abs(q) > 1e-6 else 9)
            rr, g = rc + k * c, g0 + k * q / rc
            x, y = rc + h * c, h * q
            p = (x * math.cos(g0) - y * math.sin(g0), x * math.sin(g0) + y * math.cos(g0))
            loops.append([t.verts.new((rr * math.cos(g), rr * math.sin(g), w1)), t.verts.new((*p, w1)), t.verts.new((*p, w0))])
        for k in range(m):
            p, q = loops[k], loops[(k + 1) % m]
            for i in (0, 1):
                t.faces.new((p[i], q[i], q[i + 1], p[i + 1]))
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-6)
    t.normal_update()
    out(a, t, mat)


def arm(a, path, w0, w1, mat, b=0.0014):
    """A flat bar along (u, v, half its width)"""
    P, rows = [Vector((u, v, 0)) for u, v, _ in path], []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        s, h = Vector((d.y, -d.x, 0)), path[i][2]
        rows.append([p + s * x + Vector((0, 0, w)) for x, w in ((-h, w0), (-h, w1 - b), (b - h, w1), (h - b, w1), (h, w1 - b), (h, w0))])
    a.loft(rows, mat, angle=0.6)


def wire(a, pts, r, mat, sides=6, step=0, closed=False):
    a.tube(pts, r, mat, segs=sides, smooth_path=step, closed=closed)


def slot(a, p, n, mat="tk_brass", r=0.006, turn=0.4, dark="tk_blue"):
    """A slotted screw head, cheaper than the kit's"""
    q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4() @ Matrix.Rotation(turn, 4, "Z")
    spun(a, [(r, -0.001), (r, r * 0.30), (r * 0.80, r * 0.50), (0, r * 0.50)], mat, 10, p, q)
    a.box((r * 1.7, r * 0.28, r * 0.10), Vector(p) + Vector(n).normalized() * r * 0.50, dark, rot=q, bevel=0.0)


def binding(a, sh, z0, z1, mat, thick=0.0024, segs=12, bump=0.0, at=FRONT):
    """Thread wound tight round the blank, over the foot of a guide (bump: how much that lifts it)"""
    e, rows, segs = min(0.0012, (z1 - z0) * 0.3), [], getattr(sh, "sides", segs)
    prof = [(z0, -0.0006), ((z0 + z1) / 2, thick), (z1, -0.0006)] if z1 - z0 < 0.0045 else [(z0, -0.0006), (z0 + e, thick), (z1 - e, thick), (z1, -0.0006)]
    for k in range(segs):
        g = 2 * PI * k / segs
        up = bump * math.exp(-(math.remainder(g - at, 2 * PI) / 0.5) ** 2)
        rows.append([sh.at(z, g, o + up * (o > 0)) for z, o in prof])
    belt(a, rows, mat, 1.2)


def stack(a, sh, z0, z1, n, mat="tk_cork", segs=20):
    """Cork rings glued one on the other"""
    h = (z1 - z0) / n
    r = lambda z: sh.row(z)[0]
    for i in range(n):
        p, q, c = z0 + h * i, z0 + h * (i + 1), 0.0014
        spun(a, [(r(p) - c, p), (r(p + c), p + c)] + ([(r(p + h / 2), p + h / 2)] if h > 0.036 else []) + [(r(q - c), q - c), (r(q) - c, q)], mat, segs, angle=0.7)


def stitches(a, sh, g, z0, z1, n, wide, out, mat="tk_thread", r=0.0011):
    """Crossed stitches up a seam, with the row of holes they come out of"""
    h = (z1 - z0) / n
    for i in range(n):
        z = z0 + h * (i + 0.5)
        for s in (-1, 1):
            p, q = sh.at(z - s * h * 0.36, g - wide, out), sh.at(z + s * h * 0.36, g + wide, out)
            c = (p + q) / 2
            c = sh.at(z, g, out + (0.0006 if s > 0 else 0.0))
            a.box(((q - p).length, r * 2, r * 1.8), c, mat, rot=frame(q - p, sh.normal(z, g)), bevel=0.0)
    for s in (-1, 1):
        a.tube([sh.at(z0 + (z1 - z0) * i / 4, g + s * wide * 0.12, out - 0.0002) for i in range(5)], 0.0010, "tk_leather_dark", segs=4)


# -- the rod's pieces ----------------------------------------------------------------------------------------------------------
class Blank(Shaft):
    """The thin part, and everything that is measured along it: where the line runs, where the guides stand. top, thick: the icon has a short, stout one"""
    def __init__(self, guides, top=1.600, thick=1.0, square=2.0, wild=0.0, sides=0):
        self.top, self.guides = top, [0.60 + (z - 0.60) * (top - 0.60) / 1.0 for z in guides]
        r = lambda z: (0.024 - 0.017 * (z - 0.56) / 1.025) * (1 + (thick - 1) * min(1, max(0, (z - 0.50) / 0.1)))
        rng, rows = random.Random(5), [(0.26, 0.0295, 0.0295), (0.45, 0.0262, 0.0262)]
        n = 16 if wild else 4
        for i in range(n + 1):
            z = 0.56 + (top - 0.012 - 0.56) * i / n
            zr = 0.56 + 1.025 * i / n
            w = wild * (1 - 0.6 * i / n)
            rows.append((z, r(zr) * (1 + 3 * w * rng.uniform(-1, 1)), r(zr) * (1 + 3 * w * rng.uniform(-1, 1)), w * 0.06 * rng.uniform(-1, 1) if i < n else 0, w * 0.06 * rng.uniform(-1, 1) if i < n else 0))
        super().__init__(rows, square)
        if sides:
            self.sides = sides
        self.tip, self.start = Vector((-0.010, 0, top)), Vector((REEL_X - LINE_W, 0, AXIS_Z + 0.03))
        self.r = lambda z: self.row(z)[0]

    def line(self, z):
        """Where the line runs at this height"""
        return self.start.lerp(self.tip, (z - self.start.z) / (self.tip.z - self.start.z))

    def lay(self, spool):
        """The first piece of the line: it leaves the spool at its side"""
        first = self.line(self.guides[0])
        r = spool + 0.001
        th = math.acos(r / (first.z - AXIS_Z))
        return Vector((REEL_X - LINE_W, r * math.sin(th), AXIS_Z + r * math.cos(th))), first

    def build(self, a, mat, breaks, segs=12, step=0.35, knots=()):
        """In lengths, so that it can be laid out on the texture; the joints lie under ferrules and thread"""
        cuts = [self.rows[0][0]] + list(breaks) + [self.top - 0.012]
        for z0, z1 in zip(cuts, cuts[1:]):
            a.rng.seed(11)                                                                         # the same tone for all of them
            n = max(1, round((z1 - z0) / step))
            zs = sorted([z0 + (z1 - z0) * i / n for i in range(n + 1)] + [z + d for z, _ in knots for d in (-0.012, 0, 0.012) if z0 < z + d < z1])
            fat = lambda z, g: sum(0.0042 * math.exp(-((z - k) / 0.008) ** 2) * (0.6 + 0.6 * max(0, math.cos(g - kg))) for k, kg in knots)
            a.loft([[self.at(z, 2 * PI * k / segs, fat(z, 2 * PI * k / segs)) for k in range(segs)] for z in zs], mat, caps=False, angle=0.75)
        a.rng.seed(int(cuts[1] * 977) + segs)


def guide(a, b, z, metal, thread, wire_r=0.0024, liner=None, plain=False, edge=None):
    """A ring on two feet, bound to the blank with thread; plain: bent from one piece of wire and tied with cord"""
    c, base = b.line(z), b.at(z, FRONT)
    gap = abs(c.x - base.x)
    R = max(0.0058, 0.52 * gap)
    n = Vector((0.32, 0, 0.947))
    e1, e2 = Vector((0.947, 0, -0.32)), Vector((0, 1, 0))
    on = lambda t, r=R: c + (e1 * math.cos(t) + e2 * math.sin(t)) * r
    segs, sides = (16, 5) if R > 0.0135 else (10, 4)
    round_ = 12 if z < 1.0 else 9 if z < 1.25 else 7
    d, long = gap * 0.62 + 0.008, 0.012 + 0.45 * R
    foot = lambda s, q, o=0.0012: b.at(z + s * (d + long * q), FRONT, o)
    if plain:
        turns = [on(t) + n * (t / PI - 1) * wire_r for t in (0.35 + (2 * PI + 0.35) * i / segs for i in range(segs + 1))]
        wire(a, [foot(-1, 1.25), foot(-1, 0.6), foot(-1, 0.0, 0.002)] + turns + [foot(1, 0.0, 0.002), foot(1, 0.6), foot(1, 1.25)], wire_r, metal, sides=5 if R > 0.0135 else 4)
    else:
        wire(a, [on(2 * PI * k / segs) for k in range(segs)], wire_r, metal, sides=sides, closed=True)
        if liner:                                                                                  # a bright ring set into it, where the line runs
            hoop_at(a, c, n, R - wire_r * 1.5, R - wire_r * 0.2, wire_r * 1.25, liner, segs)
        for s in (-1, 1):
            wire(a, [on(s * PI * 0.5), on(s * PI * 0.34).lerp(foot(-1, 0, 0.003), 0.55) + Vector((-gap * 0.08, 0, 0)), foot(-1, 0.02, 0.0016) + Vector((0, s * 0.0016, 0)), foot(-1, 0.3, 0.001)], wire_r * 0.82, metal, sides=4)
        wire(a, [on(0), on(0).lerp(foot(1, 0), 0.5) + Vector((-gap * 0.10, 0, 0)), foot(1, 0.02, 0.0016), foot(1, 0.3, 0.001)], wire_r * 0.95, metal, sides=4)
        for s in (-1, 1):                                                                          # its feet
            w = min(0.0052, b.r(z) * 0.5)
            a.loft([[foot(s, q, o) + Vector((0, y * k, 0)) for y, o in ((-w, -0.001), (-w * 0.8, h), (w * 0.8, h), (w, -0.001))] for q, k, h in ((0.05, 0.75, 0.0026), (0.35, 1, 0.0022), (1.18, 0.55, 0.0008))], metal)
    for s in (-1, 1):
        lo, hi = sorted((z + s * (d + long * 0.12), z + s * (d + long * 1.02)))
        binding(a, b, lo, hi, thread, 0.0036 if plain else 0.0021, round_, bump=0.0022 if plain else 0.0016)
        if edge:                                                                                   # a thin band beside the thread
            for e in (lo - 0.0030, hi + 0.0030):
                binding(a, b, e - 0.0019, e + 0.0019, edge, 0.0024, round_, bump=0.0016)


def hoop_at(a, c, n, r0, r1, h, mat, segs):
    with a.moved(Matrix.Translation(c) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()):
        spun(a, [(r1, -h), (r0, 0), (r1, h)], mat, segs, angle=1.3, inner=True)


def tip_top(a, b, metal, liner=None, cap=None, wire_r=0.0026):
    """The ring at the end; the line goes on from here in the game"""
    R, n, z = 0.0112, Vector((0.42, 0, 0.907)), b.top
    e1, e2 = Vector((0.907, 0, -0.42)), Vector((0, 1, 0))
    r = b.r(z - 0.02)
    on = lambda t: b.tip + (e1 * math.cos(t) + e2 * math.sin(t)) * R
    if cap:                                                                                        # the tube it is soldered to
        spun(a, [(r - 0.001, z - 0.062), (r + 0.0024, z - 0.060), (r + 0.0024, z - 0.055), (r + 0.0010, z - 0.053), (r + 0.0010, z - 0.016), (0, z - 0.009)], cap, 10)
    wire(a, [on(2 * PI * k / 12) for k in range(12)], wire_r, metal, sides=5, closed=True)
    if liner:
        hoop_at(a, b.tip, n, R - wire_r * 1.6, R - wire_r * 0.3, wire_r * 1.2, liner, 12)
    for s in (-1, 1):
        wire(a, [on(s * PI * 0.55), on(s * PI * 0.42) + Vector((0.004, s * 0.001, -0.014)), Vector((-0.2 * r, s * r * 1.05, z - 0.036)), Vector((-0.2 * r, s * r * 1.05, z - 0.052))], wire_r * 0.75, metal, sides=4)


def line(a, b, lure_eye=None, spool=LINE_R):
    """From the side of the spool through the guides to the tip, and back down to the parked lure"""
    start, first = b.lay(spool)
    with a.fine(0.35):
        pts = [start, first] + [b.line(z) for z in b.guides[1:]] + [b.tip]
        for p, q in zip(pts, pts[1:]):
            a.tube([p, q], 0.0012, "tk_thread", segs=4)
        if lure_eye:
            d = Vector((math.cos(SIDE), math.sin(SIDE), 0))
            a.tube([b.tip, b.tip + d * 0.006 + Vector((0, 0, 0.005)), b.tip + d * 0.0145 + Vector((0, 0, 0.001)), b.tip + d * 0.0155 - Vector((0, 0, 0.012))], 0.0012, "tk_thread", segs=4)
            p, q = b.tip + d * 0.0155 - Vector((0, 0, 0.012)), Vector(lure_eye)
            for i in range(3):
                a.tube([p.lerp(q, i / 3), p.lerp(q, (i + 1) / 3)], 0.0012, "tk_thread", segs=4)


def hook(a, x, z, long, r, mat, wire_r=0.0014, turn=0.0):
    """A shank from (x, z + long) down to z and a bend with its point"""
    c, s = math.cos(turn), math.sin(turn)
    P = [(0, long), (0, 0)] + [(r - r * math.cos(t), -r * math.sin(t)) for t in (PI * 0.33, PI * 0.66, PI)] + [(2 * r + 0.0012, r * 1.3)]
    wire(a, [(x + u * c, u * s, z + v) for u, v in P], wire_r, mat, sides=4)
    a.loft([[(x + u * c + 0.0, u * s + k, z + v) for k in (-0.0007, 0.0007)] + [(x + (u - 0.0004) * c, (u - 0.0004) * s, z + v - 0.001)] for u, v in ((2 * r + 0.0012, r * 1.2), (2 * r - 0.0022, r * 0.75))], mat)


def park(a, b, z, kind, metal, thread):
    """The keeper ring with the hook in it and the lure above; returns the lure's eye"""
    rk = b.r(z) + 0.0068
    M = Matrix.Translation((rk * math.cos(SIDE), rk * math.sin(SIDE), z)) @ Matrix.Rotation(SIDE, 4, "Z")
    with a.moved(M):                                                                               # x outwards, z up
        wire(a, [(0.0048 * math.cos(t), 0.0048 * math.sin(t), 0.0) for t in (2 * PI * k / 10 for k in range(10))], 0.0015, metal, sides=5, closed=True)
        wire(a, [(-0.0052, 0, 0), (-0.0066, 0, -0.004), (-0.0068, 0, -0.012)], 0.0014, metal, sides=5)
        if kind == "cork":                                                                         # a cork with a peg through it, a bent nail for a hook
            hook(a, 0.0, -0.012, 0.030, 0.0075, "tk_iron_rust", 0.0016)
            wire(a, [(0, 0, 0.018), (0.006, 0, 0.028), (0.012, 0, 0.034)], 0.0012, "tk_thread", 4)
            spun(a, [(0, 0.034), (0.0095, 0.034), (0.0130, 0.038), (0.0135, 0.056), (0.0110, 0.066), (0, 0.067)], "tk_cork", 12, (0.0125, 0, 0))
            spun(a, [(0, 0.026), (0.0024, 0.026), (0.0026, 0.076), (0, 0.078)], "tk_wood_old", 6, (0.0125, 0, 0))
            top = (0.0125, 0, 0.078)
        elif kind == "float":                                                                      # red and white, on a peg
            hook(a, 0.0, -0.012, 0.030, 0.0075, "tk_steel")
            wire(a, [(0, 0, 0.018), (0.006, 0, 0.026), (0.0135, 0, 0.032)], 0.0012, "tk_thread", 4)
            x = (0.0140, 0, 0)
            spun(a, [(0.0022, 0.028), (0.0028, 0.036), (0.0100, 0.042), (0.0142, 0.052), (0.0148, 0.058)], "rod_white", 14, x)
            spun(a, [(0.0148, 0.058), (0.0138, 0.066), (0.0092, 0.074), (0.0030, 0.079), (0.0026, 0.090), (0, 0.091)], "tk_red", 14, x)
            top = (0.0140, 0, 0.091)
        elif kind == "spoon":                                                                      # a beaten spoon with three hooks
            for t in (0.0, 2.1, -2.1):
                hook(a, 0.0, -0.013, 0.026, 0.0065, "tk_steel", 0.0013, t)
            wire(a, [(0.0035 * math.sin(t), 0, 0.0155 + 0.0035 * math.cos(t)) for t in (2 * PI * k / 7 for k in range(7))], 0.0010, "tk_steel", 3, closed=True)
            rows = []
            for i in range(9):
                u = i / 8
                w = 0.0150 * math.sin(PI * min(1, 0.06 + 0.92 * u) ** 0.72) + 0.0012
                x = 0.005 + 0.0065 * math.sin(PI * u)
                rows.append([(x + dx, y, 0.018 + 0.058 * u) for y, dx in ((-w, -0.0032 * w / 0.015), (0, 0.0014), (w, -0.0032 * w / 0.015), (0, -0.0006))])
            a.loft(rows, "tk_brass" if metal == "tk_brass" else "tk_edge", angle=1.2)
            spun(a, [(0, 0.077), (0.0032, 0.078), (0.0046, 0.0825), (0.0032, 0.087), (0, 0.088)], "tk_red", 10, (0.005, 0, 0))
            top = (0.005, 0, 0.088)
        else:                                                                                      # a carved minnow
            for t in (0.0, 2.1, -2.1):
                hook(a, 0.0, -0.012, 0.024, 0.0065, "tk_edge", 0.0013, t)
            body = [(0.012, 0.0030, 0.0026), (0.020, 0.0042, 0.0034), (0.034, 0.0092, 0.0060), (0.050, 0.0128, 0.0082), (0.064, 0.0118, 0.0084), (0.075, 0.0080, 0.0064), (0.082, 0.0032, 0.0030)]
            for lo, hi, mat in ((0, 4, "rod_white"), (4, 6, "tk_red")):
                a.loft([[(0.0125 + rx * math.cos(2 * PI * k / 12), ry * math.sin(2 * PI * k / 10), z0) for k in range(10)] for z0, rx, ry in body[lo:hi + 1]], mat, angle=1.0)
            a.plate([(0.004, 0.020), (0.000, 0.006), (0.0075, 0.012), (0.0125, 0.009), (0.0175, 0.012), (0.025, 0.006), (0.021, 0.020), (0.0125, 0.025)], -0.0009, 0.0009, "tk_brass", 0.0)
            for s in (-1, 1):
                a.plate([(0.0085, 0.046), (0.0165, 0.040), (0.0150, 0.056), (0.0110, 0.056)], s * 0.0078, s * 0.0092, "tk_brass", 0.0)
                rivet(a, (0.0150, s * 0.0078, 0.0665), (0, s, 0), "tk_brass", 0.0026)
            wire(a, [(0.0125, 0, 0.081), (0.0125, 0, 0.087)], 0.0014, "tk_brass", 5)
            top = (0.0125, 0, 0.087)
    binding(a, b, z - 0.0145, z - 0.0055, thread, 0.0024, 12, bump=0.0016, at=SIDE)
    return M @ Vector(top)


# -- the reel's seat and frame ---------------------------------------------------------------------------------------------------
def foot(a, r, z0, z1, wide, thick, mat, back=0.049):
    """What the frame stands on: thin under the clamps, thick behind the frame"""
    lo, hi = AXIS_Z - 0.085, AXIS_Z + 0.085
    row = lambda z, w, h, b=0.002: [(-(r - 0.004), y, z) if x is None else (-x, y, z) for x, y in ((None, -w), (h - b, -w), (h, b - w), (h, w - b), (h - b, w), (None, w))]
    a.loft([row(z0, wide * 0.72, r + thick), row(z0 + 0.022, wide * 0.85, r + thick), row(lo - 0.006, wide, r + thick * 1.3), row(lo + 0.012, wide * 1.15, back), row(hi - 0.012, wide * 1.15, back),
            row(hi + 0.006, wide, r + thick * 1.3), row(z1 - 0.022, wide * 0.85, r + thick), row(z1, wide * 0.72, r + thick)], mat, angle=0.5)


def clamp(a, r, z0, z1, wide, thick, over, mat, lip=0.0, segs=20):
    """A band round the rod and the foot; over: how far the foot stands out below it"""
    def shell(g):
        d = abs(math.remainder(g - FRONT, 2 * PI))
        x, tx = (r + over) / max(0.2, math.cos(d)) if d < 1.2 else 0, wide / max(1e-3, math.sin(d)) if d > 0.01 else 9
        return max(r, min(x, tx)) + thick
    b = min(0.0022, thick * 0.6)
    prof = [(z0, None), (z0, lip - b), (z0 + b, lip)] + ([(z0 + 0.0055, lip), (z0 + 0.0055 + lip * 0.5, 0), (z1 - 0.0055 - lip * 0.5, 0), (z1 - 0.0055, lip)] if lip else []) + [(z1 - b, lip), (z1, lip - b), (z1, None)]
    at = lambda g, o: r - 0.002 if o is None else shell(g) + o                                      # its ends reach down to the rod
    rows = [[Vector((at(g, o) * math.cos(g), at(g, o) * math.sin(g), z)) for z, o in prof] for g in (2 * PI * k / segs for k in range(segs))]
    belt(a, rows, mat, 0.5)


def around(n, r, turn=PI / 2):
    """n points on a circle, the first one on top"""
    return [(r * math.cos(turn + 2 * PI * i / n), r * math.sin(turn + 2 * PI * i / n)) for i in range(n)]


def head(a, u, v, w, r, mat, h=0.55, sides=6):
    spun(a, [(r, w - 0.0015), (r, w + r * h * 0.72), (r * 0.82, w + r * h), (0, w + r * h)], mat, sides, (u, v, 0))


# -- the reel's pieces -----------------------------------------------------------------------------------------------------------
def pack(a, mat="rod_line", r=LINE_R, w0=-0.026, w1=0.011, segs=28):
    """The wound line; its flat side shows through the holes of the wheel"""
    spun(a, [(0.016, w1), (r - 0.0015, w1), (r, w1 - 0.002), (r + 0.0006, (w0 + w1) / 2), (r - 0.0004, w0)], mat, segs, angle=1.0)


def rear(a, r, mat, w0=-0.032, w1=-0.026, segs=28):
    spun(a, [(0.012, w0), (r - 0.0015, w0), (r, w0 + 0.0015), (r, w1 - 0.0015), (r - 0.0015, w1), (0.060, w1)], mat, segs)


def knob(a, parts, segs=16):
    """parts: (material, [(radius, w)...]); its middle is the point the fingers hold"""
    for mat, prof in parts:
        spun(a, prof, mat, segs, (0, KNOB, 0))


def spindle(a, mat, r=0.0045):
    spun(a, [(r, 0.031), (r, 0.0385)], mat, 8, (0, KNOB, 0))


# -- level 1: a branch, cloth, cord and nails --------------------------------------------------------------------------------------
KNOTS = ((0.645, 2.2), (0.868, 5.4), (1.045, 1.9), (1.235, 4.3), (1.405, 0.8))


def rod1(a, **kw):
    b = Blank((0.765, 0.97, 1.16, 1.33, 1.475), wild=0.05, **kw)
    k = [(0.60 + (z - 0.60) * (b.top - 0.6), g) for z, g in KNOTS]
    b.build(a, "tk_wood_old", [b.guides[0] + 0.038, b.guides[2] + 0.02], 10, 0.10, k)
    for z, g in k:                                                                                 # where twigs were cut off
        n = (b.normal(z, g) + Vector((0, 0, 0.75))).normalized()
        s = b.r(z) / 0.022
        q = Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
        spun(a, [(0.0085 * s, -0.008), (0.0070 * s, 0.006 * s + 0.003), (0.0066 * s, 0.009 * s + 0.003)], "tk_wood_old", 8, b.at(z, g, -0.001), q)
        spun(a, [(0.0066 * s, 0.009 * s + 0.003), (0, 0.0098 * s + 0.003)], "tk_wood_ash", 8, b.at(z, g, -0.001), q)
    grip = Shaft([(0.0, 0.0405, 0.0400), (0.035, 0.0425, 0.0415), (0.06, 0.0405, 0.0410), (0.15, 0.0402, 0.0405), (0.25, 0.0400, 0.0400), (0.30, 0.0365, 0.0370), (0.33, 0.0335, 0.0335), (0.45, 0.0320, 0.0320), (0.545, 0.0310, 0.0315), (0.60, 0.0245, 0.0245)], 2.0)
    with a.fine(1.3):
        a.shaft(grip, "tk_wood_old", 14, 0.08)
        cloth = Shaft([(z, x + 0.0004 + 0.0008 * math.sin(40 * z), y + 0.0004) for z, x, y, *_ in grip.rows], 2.0)
        a.wrap(cloth, 0.013, 0.306, "tk_cloth", 0.046, 0.0042, gap=-0.004, segs=12)
        for z0, z1, t in ((0.057, 0.071, 2), (0.252, 0.266, 2)):
            a.cord(Shaft([(z, x + 0.0045, y + 0.0045) for z, x, y, *_ in grip.rows], 2.0), z0, z1, 0.0034, "tk_cord", segs=13, sides=4, turns=t)
        for s, g, z in ((1, 3.95, 0.259), (-1, 3.7, 0.259)):                                       # the knot and its ends
            p = grip.at(z, g, 0.0085)
            o = grip.normal(z, g)
            wire(a, [p, p + o * 0.004 + Vector((0, 0, -0.008)), p + o * 0.0015 + Vector((0, -0.005 * s, -0.022)), p - o * 0.0005 + Vector((0, -0.008 * s, -0.040 - 0.006 * s))], 0.0026, "tk_cord", 5, 3)
        a.sphere(0.0062, grip.at(0.259, 3.83, 0.0102), "tk_cord", (1, 1.15, 0.9), u=8, v=6)
        tail = [(0.258, 0.0075, 0.012), (0.238, 0.0086, 0.0140), (0.216, 0.0066, 0.0150), (0.196, 0.0080, 0.0145)]   # the end of the cloth hangs out
        rows = []
        for z, o, w in tail:
            p, n = grip.at(z, 2.0, o), grip.normal(z, 2.0)
            t = n.cross(Vector((0, 0, 1)))
            rows.append([p - t * w - n * 0.004, p + n * 0.0018, p + t * w - n * 0.004, p + t * w - n * 0.0062, p - n * 0.0012, p - t * w - n * 0.0062])
        a.loft(rows, "tk_cloth", angle=1.0)
    with a.moved(SEAT):                                                                            # a forked branch carries the spool
        c = -0.0475
        a.tube([(0.002, -0.136, c - 0.003), (0.0, -0.105, c), (0.001, -0.060, c), (0, -0.030, c)], 0.0112, "tk_wood_old", segs=10, smooth_path=2)
        for s, tip in ((-1, (-0.092, 0.080)), (1, (0.088, 0.086))):
            a.tube([(s * 0.001, -0.045, c), (s * 0.018, -0.018, c), (s * 0.052, 0.024, c), (s * 0.078, 0.052, c), (tip[0], tip[1], c)], 0.0098, "tk_wood_old", segs=9, smooth_path=2)
            u, v = s * 0.079, 0.0665                                                              # a bent nail on each prong keeps the line on the spool
            wire(a, [(u, v, c - 0.012), (u, v, 0.006), (u * 0.985, v * 0.985, 0.0155), (u * 0.955, v * 1.05, 0.0200), (u * 0.90, v * 1.16, 0.0205)], 0.0032, "tk_iron_rust", 6)
            spun(a, [(0, -0.0015), (0.0072, -0.0015), (0.0066, 0.0015), (0, 0.0022)], "tk_iron_rust", 8, (u, v, c + 0.0105))
        wire(a, [(0, -0.107, c), (0, -0.107, 0.010), (0, -0.105, 0.0185), (0.003, -0.1000, 0.0210)], 0.0032, "tk_iron_rust", 6)
        spun(a, [(0.0050, c), (0.0050, 0.026)], "tk_iron_rust", 8)                                  # the nail it turns on
    lash = Shaft([(0.30, 0.0345, 0.0345), (0.345, 0.0345, 0.0335), (0.42, 0.0325, 0.0320), (0.56, 0.0325, 0.0320)], 2.0)
    for z0, z1, turns in ((0.314, 0.337, 4), (0.398, 0.410, 2)):                                   # cord round both, and across
        rows, n = [], turns * 12
        for i in range(n + 1):
            g = 2 * PI * i / 12
            d = abs(math.remainder(g - FRONT, 2 * PI))
            rows.append(lash.at(z0 + (z1 - z0) * i / n, g, 0.0014 + (0.0195 if z0 < 0.35 else 0.0150) * math.exp(-(d / 0.62) ** 4)))
        a.tube(rows, 0.0033, "tk_cord", segs=4)
    a.cord(b, 0.574, 0.598, 0.0033, "tk_cord", segs=12, sides=4)                                    # a whipping where the branch has split
    a.loft([[b.at(z, g, o) for g, o in ((1.95, w * 0.2), (2.05 + w * 10, 0.0005), (2.15 + w * 20, w * 0.2), (2.05 + w * 10, -0.003))] for z, w in ((0.600, 0.006), (0.625, 0.004), (0.655, 0.0005))], "tk_wood_dark")
    for i, z in enumerate(b.guides):
        guide(a, b, z, "tk_iron_rust", "rod_twine", 0.0026 if i < 3 else 0.0021, plain=True)
    m = (b.guides[1] + b.guides[2]) / 2 + 0.003                                                     # a splint over a crack
    a.loft([[b.at(z, g, o) for g, o in ((PI * 0.30 - w, 0.0005), (PI * 0.30 - w * 0.7, h), (PI * 0.30 + w * 0.7, h), (PI * 0.30 + w, 0.0005))] for z, w, h in ((m - 0.050, 0.25, 0.002), (m - 0.040, 0.45, 0.0065), (m + 0.038, 0.45, 0.0065), (m + 0.046, 0.25, 0.002))], "tk_wood_ash")
    for z in (m - 0.030, m + 0.020):
        binding(a, Shaft([(z - 0.01, b.r(z) + 0.0028, b.r(z) + 0.0036, 0.0012, 0.0024), (z + 0.02, b.r(z) + 0.0028, b.r(z) + 0.0036, 0.0012, 0.0024)], 2.0), z, z + 0.012, "rod_twine", 0.0026, 11)
    binding(a, b, b.top - 0.060, b.top - 0.036, "rod_twine", 0.0030, 9)
    tip_top(a, b, "tk_iron_rust", wire_r=0.0024)
    line(a, b, park(a, b, 0.690 if b.top > 1.2 else 0.66, "cork", "tk_iron_rust", "rod_twine") if b.top > 1.2 else None, 0.0665)
    return b.lay(0.0665)


def reel1(a):
    rng = random.Random(3)
    slab = lambda r, n, rough: [((r + rng.uniform(-rough, rough)) * math.cos(2 * PI * i / n), (r + rng.uniform(-rough, rough)) * math.sin(2 * PI * i / n)) for i in range(n)]
    with a.moved(FACE):
        pack(a, "rod_cord", 0.0665, -0.022, 0.009, 20)
        for s in (0, PI):                                                                          # two boards make the wheel
            with a.turned(s):
                flat(a, [(0.0850 + rng.uniform(-0.0016, 0.0016)) * Vector((math.cos(t), math.sin(t))) + Vector((0, 0.0009)) for t in (PI * i / 10 for i in range(11))], 0.0085, 0.0195 - 0.0008 * (s > 0), "rod_plank", 0.0026, lambda v: v.co)
        with a.moved(Matrix.Translation((0, 0, -0.0215)) @ Matrix.Rotation(PI, 4, "Y")):
            flat(a, slab(0.0850, 20, 0.0016), 0.0, 0.0100, "tk_wood_old", 0.0025)
        a.box((0.150, 0.024, 0.0075), (0, -0.002, 0.0222), "tk_wood_old", rot=(0, 0, 0.62), bevel=0.0018)   # a batten holds its two boards together
        for d in (-0.056, 0.050):
            rivet(a, (d * math.cos(0.62) + 0.001, d * math.sin(0.62) - 0.002, 0.0258), (0, 0, 1), "tk_iron_rust", 0.0050, 0.4)
        with a.turned(2.55):                                                                       # and a scrap of tin the crack
            flat(a, [(0.040, -0.013), (0.075, -0.015), (0.077, 0.004), (0.073, 0.014), (0.042, 0.012)], 0.0190, 0.0208, "tk_iron_rust", 0.0005)
            for x, y in ((0.046, -0.008), (0.069, -0.010), (0.069, 0.008), (0.047, 0.007)):
                rivet(a, (x, y, 0.0206), (0, 0, 1), "tk_iron", 0.0026, 0.5)
        loop = [(0.0105 * math.cos(t), 0.0105 * math.sin(t), 0.0300 + 0.0022 * t / PI) for t in (-PI * 1.35 + PI * 1.85 * i / 5 for i in range(6))]
        wire(a, loop + [(0.004, 0.032, 0.0322), (-0.003, 0.064, 0.0318), (0.002, 0.095, 0.0320), (0, 0.108, 0.0330), (0, KNOB, 0.0380), (0, KNOB, 0.084), (0.001, KNOB + 0.004, 0.0868), (0.002, KNOB + 0.010, 0.0866)], 0.0040, "tk_iron_rust", 6, 2)
        flat(a, [(-0.012, -0.011), (0.011, -0.013), (0.013, 0.010), (-0.010, 0.012)], 0.0262, 0.0282, "tk_iron_rust", 0.0005)
        spun(a, [(0.0062, 0.026), (0.0062, 0.0352), (0.0108, 0.0356), (0.0100, 0.0385), (0, 0.0400)], "tk_iron", 9)
        knob(a, [("tk_wood_old", [(0.004, 0.0375), (0.0115, 0.0378), (0.0150, 0.0420), (0.0165, 0.0480), (0.0176, 0.0580), (0.0184, 0.0680), (0.0170, 0.0770), (0.0118, 0.0822), (0.004, 0.0825)])], 9)


# -- level 2: ash, cork and iron ---------------------------------------------------------------------------------------------------
def rod2(a, guides=(0.765, 0.97, 1.16, 1.33, 1.475), **kw):
    b = Blank(guides, **kw)
    b.build(a, "tk_wood_ash", [b.guides[0] + 0.044, b.guides[2] + 0.024], 12)
    grip = Shaft([(0.0, 0.0455, 0.0455), (0.10, 0.0465, 0.0465), (0.20, 0.0465, 0.0465), (0.27, 0.0440, 0.0440), (0.30, 0.0420, 0.0420)], 2.0)
    with a.fine(1.3):
        spun(a, [(0, 0.0), (0.040, 0.0), (0.0480, 0.0060), (0.0500, 0.0100), (0.0500, 0.0360), (0.0480, 0.0385), (0.0440, 0.0385)], "tk_iron", 24)
        for i in range(4):
            g = PI / 4 + i * PI / 2
            rivet(a, (0.0500 * math.cos(g), 0.0500 * math.sin(g), 0.024), (math.cos(g), math.sin(g), 0), "tk_steel", 0.0058)
        stack(a, grip, 0.0385, 0.268, 7)
        spun(a, [(0.040, 0.268), (0.0465, 0.268), (0.0475, 0.2705), (0.0475, 0.2795), (0.0440, 0.2830), (0.0375, 0.2960), (0.0350, 0.2985), (0.030, 0.2985)], "tk_iron", 24)
        spun(a, [(0.0322, 0.296), (0.0322, 0.590)], "tk_wood_ash", 16)
        foot(a, 0.0322, 0.303, 0.583, 0.0135, 0.0050, "tk_iron")
        for z0 in (0.304, 0.562):
            clamp(a, 0.0322, z0, z0 + 0.020, 0.0125, 0.0036, 0.0050, "tk_iron")
            for s in (-1, 1):
                rivet(a, (-0.004, s * 0.0357, z0 + 0.010), (0, s, 0), "tk_steel", 0.0055)
            rivet(a, (-0.0406, 0, z0 + 0.010), (-1, 0, 0), "tk_steel", 0.0060)
        spun(a, [(0.0295, 0.588), (0.0350, 0.590), (0.0350, 0.5985), (0.0300, 0.6040), (0.0275, 0.6160), (0.0262, 0.6175), (0.020, 0.6175)], "tk_iron", 20)
        with a.moved(SEAT):                                                                        # three arms and a hoop
            for u, v in around(3, 1.0, -PI / 2):
                arm(a, [(0, 0, 0.018), (u * 0.05, v * 0.05, 0.0115), (u * 0.088, v * 0.088, 0.0080), (u * 0.099, v * 0.099, 0.0100), (u * 0.106, v * 0.106, 0.0104), (u * 0.112, v * 0.112, 0.0076), (u * 0.1150, v * 0.1150, 0.0030)], -0.0415, -0.0360, "tk_iron")
                spun(a, [(0.0052, -0.038), (0.0052, 0.016)], "tk_iron", 8, (u * 0.1040, v * 0.1040, 0))
                spun(a, [(0.0085, -0.0365), (0.0085, -0.0325), (0.0044, -0.0300)], "tk_iron", 10, (u * 0.1040, v * 0.1040, 0))
                rivet(a, (u * 0.1040, v * 0.1040, 0.0215), (0, 0, 1), "tk_steel", 0.0066)
            spun(a, [(0, -0.0355), (0.020, -0.0355), (0.020, -0.0425), (0, -0.0425)], "tk_iron", 14)
            hoop(a, 0.0975, 0.1105, 0.0145, 0.0215, "tk_iron", 36)
            spun(a, [(0.0055, -0.040), (0.0055, 0.015)], "tk_steel", 8)
    for i, z in enumerate(b.guides):
        guide(a, b, z, "tk_iron", "rod_silk_black", 0.0027 if i < 2 else 0.0022)
    m = (b.guides[1] + b.guides[2]) / 2
    for z in (m - 0.010, m + 0.010):
        binding(a, b, z - 0.006, z + 0.006, "rod_silk_black", 0.0018)
    tip_top(a, b, "tk_iron", cap="tk_iron")
    line(a, b, park(a, b, 0.668, "float", "tk_iron", "rod_silk_black") if b.top > 1.2 else None, 0.0720)
    return b.lay(0.0720)


def reel2(a):
    with a.moved(FACE):
        pack(a, r=0.0720)
        web(a, 4, lambda t: 0.0112, 0.012, 0.0830, 0.0104, 0.0195, "tk_wood_ash", 14, 0.0, 0.0520)
        spun(a, [(0.068, 0.0103), (0.0825, 0.0103), (0.0825, 0.0112)], "tk_wood_ash", 28)               # its back, above the line
        spun(a, [(0.012, -0.032), (0.0830, -0.032), (0.0830, -0.024), (0.066, -0.024)], "tk_wood_ash", 28)
        for w0, w1 in ((0.0095, 0.0200), (-0.0325, -0.0235)):
            hoop(a, 0.0815, 0.0868, w0, w1, "tk_iron", 32, 0.0012)
        for u, v in around(4, 1.0, PI / 4):                                                        # an iron cross holds it
            arm(a, [(0, 0, 0.0130), (u * 0.035, v * 0.035, 0.0082), (u * 0.062, v * 0.062, 0.0078), (u * 0.076, v * 0.076, 0.0052)], 0.0190, 0.0226, "tk_iron", 0.0010)
            rivet(a, (u * 0.066, v * 0.066, 0.0224), (0, 0, 1), "tk_steel", 0.0050)
        spun(a, [(0.0200, 0.0185), (0.0200, 0.0240), (0.0180, 0.0262), (0.0120, 0.0292)], "tk_iron", 18)
        arm(a, [(0, -0.030, 0.0085), (0, -0.018, 0.0110), (0, 0, 0.0135), (0, 0.020, 0.0100), (0, 0.060, 0.0080), (0, 0.095, 0.0088), (0, KNOB, 0.0112), (0, 0.1225, 0.0070)], 0.0290, 0.0350, "tk_iron")
        head(a, 0, 0, 0.0350, 0.0098, "tk_steel")
        spun(a, [(0.0042, 0.038), (0.0042, 0.0430), (0, 0.0436)], "tk_steel", 8)
        spindle(a, "tk_steel")
        knob(a, [("tk_iron", [(0.0045, 0.0375), (0.0125, 0.0375), (0.0135, 0.0385), (0.0135, 0.0440), (0.0110, 0.0442)]),
                 ("tk_wood_ash", [(0.0130, 0.0440), (0.0138, 0.0480), (0.0178, 0.0560), (0.0192, 0.0640), (0.0186, 0.0730), (0.0140, 0.0800), (0.0070, 0.0822)]),
                 ("tk_steel", [(0.0078, 0.0808), (0.0062, 0.0835), (0, 0.0842)])])


# -- level 3: steel, leather, a joint in the middle ------------------------------------------------------------------------------------
def rod3(a, **kw):
    b = Blank((0.770, 0.930, 1.150, 1.290, 1.410, 1.505), **kw)
    m = (b.guides[1] + b.guides[2]) / 2 + 0.006
    b.build(a, "tk_wood_ash", [m, b.guides[3] + 0.022], 12)
    grip = Shaft([(0.0, 0.0500, 0.0500), (0.05, 0.0495, 0.0495), (0.10, 0.0440, 0.0440), (0.17, 0.0435, 0.0435), (0.23, 0.0455, 0.0455), (0.27, 0.0440, 0.0440), (0.30, 0.0420, 0.0420)], 2.0)
    with a.fine(1.3):
        spun(a, [(0, 0.0), (0.042, 0.0), (0.0520, 0.0070), (0.0545, 0.0120), (0.0545, 0.0310), (0.0520, 0.0335), (0.0520, 0.0400), (0.0540, 0.0420), (0.0540, 0.0475), (0.0510, 0.0500), (0.046, 0.0500)], "tk_steel", 24)
        for i in range(6):
            g = PI / 6 + i * PI / 3
            rivet(a, (0.0545 * math.cos(g), 0.0545 * math.sin(g), 0.021), (math.cos(g), math.sin(g), 0), "tk_brass_old", 0.0060)
        a.shaft(grip, "tk_leather", 18, 0.036, 0.048, 0.196, out=0.0022)
        stitches(a, grip, FRONT - 0.25, 0.060, 0.188, 9, 0.17, 0.0030)
        spun(a, [(0.042, 0.1935), (0.0488, 0.1935), (0.0498, 0.1950), (0.0498, 0.2015), (0.0488, 0.2030), (0.042, 0.2030)], "tk_brass_old", 24)
        stack(a, grip, 0.203, 0.272, 3)
        spun(a, [(0.040, 0.272), (0.0470, 0.272), (0.0480, 0.2745), (0.0480, 0.2830), (0.0450, 0.2855), (0.0390, 0.2950), (0.0365, 0.2975), (0.030, 0.2975)], "tk_steel", 24)
        spun(a, [(0.0322, 0.296), (0.0322, 0.590)], "tk_wood_dark", 16)
        foot(a, 0.0322, 0.301, 0.587, 0.0150, 0.0055, "tk_steel")
        for z0 in (0.302, 0.562):                                                                  # split clamps, drawn together by bolts
            clamp(a, 0.0322, z0, z0 + 0.024, 0.0135, 0.0042, 0.0055, "tk_steel")
            for s in (-1, 1):
                a.box((0.0085, 0.0150, 0.0200), (0.010, s * 0.0400, z0 + 0.012), "tk_steel", bevel=0.0018)
                a.box((0.0085, 0.0150, 0.0200), (-0.003, s * 0.0400, z0 + 0.012), "tk_steel", bevel=0.0018)
                spun(a, [(0.0066, -0.001), (0.0066, 0.0032), (0.0052, 0.0044), (0, 0.0044)], "tk_brass_old", 6, (-0.0070, s * 0.0415, z0 + 0.012), (0, -PI / 2, 0))
                rivet(a, (0.0140, s * 0.0415, z0 + 0.012), (1, 0, 0), "tk_brass_old", 0.0052)
        spun(a, [(0.0295, 0.5865), (0.0360, 0.588), (0.0360, 0.5980), (0.0340, 0.6000)], "tk_steel", 20)
        spun(a, [(0.0342, 0.5992), (0.0320, 0.6060), (0.0280, 0.6180), (0.0265, 0.6200), (0.020, 0.6200)], "tk_brass_old", 20)
        with a.moved(SEAT):
            spun(a, [(0.0, -0.0365), (0.1110, -0.0365), (0.1130, -0.0385), (0.1130, -0.0420), (0.1110, -0.0440), (0.086, -0.0440), (0.083, -0.0425), (0, -0.0425)], "tk_steel", 36)
            for u, v in around(4, 0.1062, PI / 2):
                spun(a, [(0.0055, -0.037), (0.0055, 0.015)], "tk_steel", 8, (u, v, 0))
                for w in (-0.0365, 0.0085):
                    spun(a, [(0.0086, w - 0.0003), (0.0086, w + 0.0035), (0.0046, w + 0.0055)] if w < 0 else [(0.0046, w), (0.0086, w + 0.0025), (0.0086, w + 0.0060)], "tk_brass_old", 8, (u, v, 0))
                head(a, u, v, 0.0205, 0.0074, "tk_brass_old", 0.52)
                with a.moved(Matrix.Translation((u, v, -0.0440)) @ Matrix.Rotation(PI, 4, "Y")):
                    head(a, 0, 0, 0, 0.0070, "tk_brass_old", 0.6)
            lobe, gs = ears(4, 0.1090, 0.0075, 0.20, more=5)
            hoop(a, 0.0975, lobe, 0.0140, 0.0205, "tk_steel", gs=gs)
            spun(a, [(0.0055, -0.040), (0.0055, 0.015)], "tk_steel", 8)
        s = 0.022                                                                                   # the joint: one tube into the other
        r = b.r(m)
        spun(a, [(r, m - 0.048), (r + 0.0024, m - 0.047), (r + 0.0024, m - 0.041), (r + 0.0014, m - 0.039), (r + 0.0014, m - 0.004), (r + 0.0036, m - 0.002), (r + 0.0036, m + 0.006), (r + 0.0020, m + 0.008), (r - 0.001, m + 0.008)], "tk_steel", 16)
        spun(a, [(r + 0.0006, m + 0.006), (r + 0.0006, m + 0.036), (r + 0.0020, m + 0.037), (r + 0.0020, m + 0.042), (r - 0.002, m + 0.043)], "tk_edge", 16)
    for z in (m - 0.054, m + 0.048):
        binding(a, b, z - 0.005, z + 0.005, "rod_silk_green", 0.0021)
    for i, z in enumerate(b.guides):
        guide(a, b, z, "tk_steel", "rod_silk_green", 0.0029 if i < 3 else 0.0023, liner="tk_edge" if i < 3 else None)
    tip_top(a, b, "tk_steel", cap="tk_steel")
    line(a, b, park(a, b, 0.668, "spoon", "tk_steel", "rod_silk_green") if b.top > 1.2 else None, 0.0770)
    return b.lay(0.0770)


def reel3(a):
    with a.moved(FACE):
        pack(a, r=0.0770)
        rear(a, 0.0880, "tk_steel")
        web(a, 6, lambda t: 0.0142, 0.022, 0.082, 0.0104, 0.0175, "tk_steel", 16, PI / 2, 0.0545)
        hoop(a, 0.0775, 0.0880, 0.0105, 0.0200, "tk_edge", 36)
        hoop(a, 0.0195, 0.0290, 0.0165, 0.0195, "tk_brass_old", 24, back=False)
        for u, v in around(6, 0.0243, PI / 2):
            rivet(a, (u, v, 0.0193), (0, 0, 1), "tk_steel", 0.0030)
        spun(a, [(0.0200, 0.0165), (0.0200, 0.0215), (0.0180, 0.0235), (0.0130, 0.0295)], "tk_steel", 20)
        arm(a, [(0, -0.048, 0.0080), (0, -0.030, 0.0085), (0, -0.014, 0.0125), (0, 0, 0.0145), (0, 0.016, 0.0118), (0, 0.045, 0.0085), (0, 0.092, 0.0085), (0, 0.103, 0.0110), (0, KNOB, 0.0120), (0, 0.1210, 0.0090), (0, 0.1250, 0.0050)], 0.0295, 0.0355, "tk_edge")
        spun(a, [(0, 0.0290), (0.0110, 0.0290), (0.0150, 0.0310), (0.0150, 0.0400), (0.0125, 0.0425), (0, 0.0430)], "tk_steel", 16, (0, -0.052, 0))
        head(a, 0, -0.052, 0.0428, 0.0062, "tk_brass_old", 0.45)
        spun(a, [(0.0130, 0.0350), (0.0130, 0.0368), (0.0120, 0.0374), (0.0050, 0.0374)], "tk_brass_old", 16)
        head(a, 0, 0, 0.0370, 0.0092, "tk_steel")
        spun(a, [(0.0042, 0.040), (0.0042, 0.0448), (0, 0.0455)], "tk_steel", 8)
        spindle(a, "tk_steel")
        knob(a, [("tk_brass_old", [(0.0045, 0.0375), (0.0130, 0.0375), (0.0142, 0.0388), (0.0142, 0.0430), (0.0128, 0.0445)]),
                 ("tk_wood_ash", [(0.0128, 0.0440), (0.0148, 0.0485), (0.0186, 0.0560), (0.0198, 0.0640), (0.0188, 0.0720), (0.0150, 0.0780), (0.0100, 0.0782)]),
                 ("tk_brass_old", [(0.0140, 0.0775), (0.0142, 0.0800), (0.0118, 0.0825), (0, 0.0838)])])


# -- level 4: red lacquer, blued steel, brass -------------------------------------------------------------------------------------------
def groups(a, b, z, mat, edge, n=1, wide=0.010):
    """Bands of thread close together, a thin bright one at each end"""
    for i in range(n):
        c = z + (i - (n - 1) / 2) * (wide + 0.005)
        binding(a, b, c - wide / 2, c + wide / 2, mat, 0.0019, 10)
    h = (n * (wide + 0.005)) / 2 + 0.002
    for e in (z - h, z + h):
        binding(a, b, e - 0.0017, e + 0.0017, edge, 0.0024, 10)


def rod4(a, **kw):
    b = Blank((0.800, 0.965, 1.115, 1.255, 1.380, 1.492), **kw)
    k = (b.top - 0.6) / 1.0
    b.build(a, "tk_wood_red", [b.guides[1] + 0.036, b.guides[3] + 0.022], 12)
    grip = Shaft([(0.030, 0.0500, 0.0500), (0.060, 0.0560, 0.0560), (0.085, 0.0545, 0.0545), (0.125, 0.0450, 0.0450), (0.155, 0.0440, 0.0440), (0.205, 0.0485, 0.0485), (0.240, 0.0475, 0.0475), (0.275, 0.0410, 0.0410), (0.295, 0.0385, 0.0385)], 2.0)
    with a.fine(1.3):
        spun(a, [(0, 0.0), (0.020, 0.0008), (0.0360, 0.0050), (0.0480, 0.0130), (0.0540, 0.0230), (0.0555, 0.0290), (0.0555, 0.0340), (0.0530, 0.0365), (0.048, 0.0365)], "tk_brass", 28, angle=0.7)
        spun(a, [(0, -0.0), (0.0100, 0.0), (0.0100, 0.0012)], "tk_blue", 12)
        stack(a, grip, 0.0365, 0.0905, 2, segs=20)
        spun(a, [(0.052, 0.0905), (0.0537, 0.0910), (0.0528, 0.0960), (0.0505, 0.1010), (0.048, 0.1010)], "tk_wood_red", 24)
        stack(a, grip, 0.1010, 0.280, 6, segs=20)
        spun(a, [(0.038, 0.2795), (0.0432, 0.2795), (0.0445, 0.2815), (0.0445, 0.2885), (0.0425, 0.2905), (0.0375, 0.2960), (0.0360, 0.2985), (0.030, 0.2985)], "tk_brass", 24)
        spun(a, [(0.0322, 0.296), (0.0322, 0.592)], "tk_wood_red", 18)
        foot(a, 0.0322, 0.300, 0.586, 0.0150, 0.0055, "tk_blue")
        clamp(a, 0.0322, 0.2985, 0.3250, 0.0135, 0.0042, 0.0055, "tk_brass", lip=0.0022)
        clamp(a, 0.0322, 0.5560, 0.5745, 0.0135, 0.0042, 0.0055, "tk_brass", lip=0.0020)
        for z in (0.3118, 0.5652):
            slot(a, (-0.0420, 0, z), (-1, 0, 0), "tk_blue", 0.0062, 0.5, "tk_iron")
        hoop_z(a, 0.030, lambda g: 0.0412 + (0.0017 if math.cos(16 * g) > 0 else 0), 0.5765, 0.5895, "tk_brass", 32)     # the screwed ring that holds the foot
        fore = Shaft([(0.590, 0.0385, 0.0385), (0.610, 0.0395, 0.0395), (0.650, 0.0330, 0.0330), (0.685, 0.0290, 0.0290)], 2.0)
        stack(a, fore, 0.5895, 0.6800, 3, segs=18)
        spun(a, [(0.027, 0.6795), (0.0310, 0.6795), (0.0318, 0.6815), (0.0318, 0.6860), (0.0285, 0.6890), (0.0255, 0.7000), (0.0245, 0.7015), (0.018, 0.7015)], "tk_brass", 20)
        with a.moved(SEAT):
            spun(a, [(0.0, -0.0360), (0.1120, -0.0360), (0.1145, -0.0380), (0.1145, -0.0410), (0.1125, -0.0435), (0.092, -0.0435), (0.089, -0.0420), (0, -0.0420)], "tk_blue", 36)
            lobe, gs = ears(5, 0.1095, 0.0090, 0.26, more=3)
            hoop(a, 0.0975, lobe, 0.0140, 0.0205, "tk_blue", gs=gs)
            wire(a, [(0.1032 * math.cos(2 * PI * i / 40), 0.1032 * math.sin(2 * PI * i / 40), 0.0203) for i in range(40)], 0.0013, "tk_brass", 3, closed=True)
            for u, v in around(5, 0.1062, PI / 2):                                                 # turned posts
                spun(a, [(0.0085, -0.0365), (0.0085, -0.0325), (0.0049, -0.0285), (0.0049, -0.0180), (0.0076, -0.0110), (0.0049, -0.0040), (0.0049, 0.0085), (0.0085, 0.0125), (0.0085, 0.0145)], "tk_brass", 7, (u, v, 0), angle=1.1)
                spun(a, [(0.0085, 0.0200), (0.0085, 0.0220), (0.0062, 0.0245), (0, 0.0252)], "tk_brass", 12, (u, v, 0))
                with a.moved(Matrix.Translation((u, v, -0.0435)) @ Matrix.Rotation(PI, 4, "Y")):
                    rivet(a, (0, 0, 0), (0, 0, 1), "tk_brass", 0.0072)
            spun(a, [(0.0055, -0.040), (0.0055, 0.015)], "tk_steel", 8)
    for z in (0.60 + 0.283 * k, 0.60 + 0.445 * k):
        groups(a, b, z, "rod_silk_black", "tk_brass", 3, 0.007)
    for i, z in enumerate(b.guides):
        guide(a, b, z, "tk_blue", "rod_silk_black", 0.0030 if i < 3 else 0.0024, liner="tk_brass" if i < 3 else None, edge="tk_brass" if i < 4 else None)
    tip_top(a, b, "tk_blue", liner="tk_brass", cap="tk_brass")
    line(a, b, park(a, b, 0.727, "spoon", "tk_brass", "rod_silk_black") if b.top > 1.2 else None, LINE_R)
    return b.lay(LINE_R)


def hoop_z(a, r0, r1, z0, z1, mat, segs):
    """A milled ring round the rod"""
    rows = []
    for g in (2 * PI * k / segs for k in range(segs)):
        rows.append([Vector((r * math.cos(g), r * math.sin(g), z)) for r, z in ((r0, z0), (r1(g) - 0.0012, z0), (r1(g), (z0 + z1) / 2), (r1(g) - 0.0012, z1), (r0, z1))])
    belt(a, rows, mat, 0.5)


def reel4(a):
    def window(t):                                                                                 # a rounded opening, wider outwards
        across = 0.0150 + 0.0042 * math.cos(t)
        return (abs(math.cos(t) / 0.0195) ** 3.4 + abs(math.sin(t) / across) ** 3.4) ** (-1 / 3.4)
    with a.moved(FACE):
        pack(a, r=0.0800, segs=30)
        rear(a, 0.0915, "tk_blue", segs=32)
        web(a, 7, window, 0.024, 0.084, 0.0104, 0.0175, "tk_blue", 20, PI / 2, 0.0550)
        hoop(a, 0.0790, 0.0915, 0.0105, 0.0200, "tk_brass", 40)
        spun(a, [(0.0320, 0.0170), (0.0320, 0.0195), (0.0300, 0.0212), (0.0240, 0.0212), (0.0225, 0.0225), (0.0215, 0.0250), (0.0180, 0.0265), (0.0140, 0.0295)], "tk_brass", 26)
        for u, v in around(7, 0.0272, PI / 2 + PI / 7):
            rivet(a, (u, v, 0.0211), (0, 0, 1), "tk_blue", 0.0029, segs=6)
        arm(a, [(0, -0.052, 0.0070), (0, -0.034, 0.0070), (0, -0.017, 0.0120), (0, 0, 0.0155), (0, 0.017, 0.0120), (0, 0.036, 0.0076), (0, 0.066, 0.0072), (0, 0.092, 0.0085), (0, 0.103, 0.0120), (0, KNOB, 0.0132), (0, 0.1210, 0.0100), (0, 0.1260, 0.0050)], 0.0295, 0.0355, "tk_blue")
        arm(a, [(0, 0.030, 0.0012), (0, 0.036, 0.0030), (0, 0.066, 0.0028), (0, 0.090, 0.0034), (0, 0.097, 0.0012)], 0.0350, 0.0362, "tk_brass", 0.0004)
        spun(a, [(0, 0.0275), (0.0090, 0.0280), (0.0150, 0.0315), (0.0172, 0.0360), (0.0150, 0.0410), (0.0090, 0.0445), (0.0055, 0.0452), (0.0048, 0.0475), (0, 0.0485)], "tk_brass", 18, (0, -0.056, 0), angle=0.8)
        spun(a, [(0.0140, 0.0350), (0.0140, 0.0370), (0.0125, 0.0385), (0.0100, 0.0390), (0.0090, 0.0420), (0.0060, 0.0440), (0, 0.0446)], "tk_brass", 20)
        spindle(a, "tk_brass", 0.0050)
        knob(a, [("tk_brass", [(0.0045, 0.0375), (0.0135, 0.0375), (0.0148, 0.0388), (0.0148, 0.0415), (0.0118, 0.0435), (0.0128, 0.0455)]),
                 ("tk_wood_red", [(0.0128, 0.0450), (0.0152, 0.0490), (0.0192, 0.0565), (0.0204, 0.0640), (0.0190, 0.0715), (0.0145, 0.0770), (0.0100, 0.0772)]),
                 ("tk_brass", [(0.0138, 0.0765), (0.0138, 0.0785), (0.0110, 0.0815), (0.0060, 0.0828), (0, 0.0832)])], 18)


# -- level 5: split cane, brass and blued steel, red leather ------------------------------------------------------------------------------
def rod5(a, **kw):
    b = Blank((0.835, 0.985, 1.120, 1.240, 1.345, 1.435, 1.515), sides=6, **kw)
    k = (b.top - 0.6) / 1.0
    m = (b.guides[2] + b.guides[3]) / 2
    b.build(a, "rod_cane", [b.guides[1] - 0.036, m], 6)
    grip = Shaft([(0.030, 0.0460, 0.0460), (0.060, 0.0550, 0.0550), (0.092, 0.0495, 0.0495), (0.115, 0.0436, 0.0436), (0.155, 0.0428, 0.0428), (0.205, 0.0445, 0.0445), (0.235, 0.0440, 0.0440), (0.262, 0.0415, 0.0415), (0.298, 0.0385, 0.0385)], 2.0)
    with a.fine(1.3):
        spun(a, [(0, 0.0), (0.0130, 0.0010), (0.0185, 0.0055), (0.0185, 0.0085), (0.0150, 0.0125), (0.0240, 0.0145), (0.0430, 0.0210), (0.0540, 0.0310), (0.0570, 0.0400), (0.0555, 0.0480), (0.0515, 0.0510), (0.0515, 0.0530),
                 (0.0560, 0.0550), (0.0560, 0.0600), (0.0520, 0.0615)], "tk_brass", 24, angle=0.75)
        spun(a, [(0.0520, 0.0612), (0.0570, 0.0625), (0.0590, 0.0680), (0.0580, 0.0750), (0.0525, 0.0840), (0.0505, 0.0880), (0.0515, 0.0915), (0.0495, 0.0940)], "tk_cork", 24, angle=0.9)
        spun(a, [(0.044, 0.0930), (0.0512, 0.0932), (0.0524, 0.0955), (0.0512, 0.0985), (0.044, 0.0992)], "tk_brass", 24, angle=0.8)
        a.shaft(grip, "tk_leather_red", 18, 0.030, 0.096, 0.258, out=0.0024)
        stitches(a, grip, FRONT - 0.25, 0.104, 0.250, 11, 0.16, 0.0031)
        spun(a, [(0.040, 0.2530), (0.0462, 0.2532), (0.0474, 0.2566), (0.0460, 0.2602), (0.040, 0.2604)], "tk_brass", 24, angle=0.8)
        spun(a, [(0.0450, 0.2602), (0.0478, 0.2640), (0.0476, 0.2700), (0.0432, 0.2765), (0.0422, 0.2800), (0.0432, 0.2838), (0.0415, 0.2872)], "tk_cork", 22, angle=0.9)
        spun(a, [(0.036, 0.2870), (0.0418, 0.2872), (0.0428, 0.2915), (0.0405, 0.2960), (0.0360, 0.2985)], "tk_brass", 22, angle=0.8)
        spun(a, [(0.0325, 0.296), (0.0325, 0.592)], "tk_wood_dark", 18)
        foot(a, 0.0325, 0.300, 0.582, 0.0155, 0.0055, "tk_blue")
        clamp(a, 0.0325, 0.2985, 0.3270, 0.0140, 0.0045, 0.0055, "tk_brass", lip=0.0024)
        clamp(a, 0.0325, 0.5510, 0.5700, 0.0140, 0.0045, 0.0055, "tk_brass", lip=0.0020)
        for z in (0.3128, 0.5605):
            slot(a, (-0.0426, 0, z), (-1, 0, 0), "tk_blue", 0.0064, 0.5, "tk_iron")
        hoop_z(a, 0.030, lambda g: 0.0418 + (0.0019 if math.cos(18 * g) > 0 else 0), 0.5715, 0.5845, "tk_brass", 36)
        spun(a, [(0.0345, 0.5840), (0.0385, 0.5860), (0.0360, 0.5890), (0.0390, 0.5915), (0.0370, 0.5921)], "tk_brass", 20)
        spun(a, [(0.0385, 0.5912), (0.0425, 0.5955), (0.0425, 0.6020), (0.0400, 0.6085), (0.0380, 0.6100)], "tk_cork", 20, angle=0.9)
        spun(a, [(0.030, 0.6092), (0.0392, 0.6097), (0.0402, 0.6123), (0.0385, 0.6150), (0.030, 0.6155)], "tk_brass", 20, angle=0.8)
        fore = Shaft([(0.612, 0.0360, 0.0360), (0.635, 0.0352, 0.0352), (0.675, 0.0305, 0.0305), (0.700, 0.0285, 0.0285)], 2.0)
        a.shaft(fore, "tk_leather_red", 16, 0.04, 0.608, 0.692, out=0.0020)
        spun(a, [(0.026, 0.6880), (0.0318, 0.6882), (0.0328, 0.6920), (0.0300, 0.6968), (0.0275, 0.7050), (0.0294, 0.7082), (0.0262, 0.7122), (0.0245, 0.7200), (0.020, 0.7215)], "tk_brass", 18, angle=0.7)
        with a.moved(SEAT):
            shape = lambda r, k: [((r + k * math.cos(5 * (g - PI / 2))) * math.cos(g), (r + k * math.cos(5 * (g - PI / 2))) * math.sin(g)) for g in (PI / 2 + 2 * PI * i / 40 for i in range(40))]
            with a.moved(Matrix.Translation((0, 0, -0.0360)) @ Matrix.Rotation(PI, 4, "Y")):       # its back plate, the edge broken at the back
                flat(a, shape(0.1150, 0.0050), 0, 0.0075, "tk_blue", 0.0020)
                spun(a, [(0.0880, 0.0072), (0.0835, 0.0094), (0.0790, 0.0072)], "tk_brass", 30, angle=1.3, inner=True)
            lobe = lambda g: 0.1125 + 0.0085 * math.cos(5 * (g - PI / 2))
            hoop(a, 0.0995, lobe, 0.0135, 0.0200, "tk_blue", 45)
            wire(a, [(x, y, 0.0199) for x, y in shape(0.1088, 0.0082)], 0.0014, "tk_brass", 3, closed=True)
            a.loft([[Vector((r * math.cos(g), r * math.sin(g), w)) for r, w in ((0.0972, 0.0125), (0.0972, 0.0212), (0.1006, 0.0212), (0.1006, 0.0125))] for g in (2 * PI * i / 36 for i in range(36))], "tk_brass", closed=True, angle=0.6)
            for u, v in around(5, 0.1085, PI / 2):
                spun(a, [(0.0100, -0.0365), (0.0100, -0.0325), (0.0050, -0.0280), (0.0050, -0.0180), (0.0086, -0.0110), (0.0050, -0.0040), (0.0050, 0.0080), (0.0100, 0.0120), (0.0100, 0.0140)], "tk_brass", 8, (u, v, 0), angle=1.1)
                slot(a, (u, v, 0.0198), (0, 0, 1), "tk_brass", 0.0078, u * 25 + 0.6)
                with a.moved(Matrix.Translation((u, v, -0.0435)) @ Matrix.Rotation(PI, 4, "Y")):
                    rivet(a, (0, 0, 0), (0, 0, 1), "tk_brass", 0.0078)
            spun(a, [(0.0055, -0.040), (0.0055, 0.015)], "tk_steel", 8)
    r = b.r(m)                                                                                      # the joint
    spun(a, [(r - 0.002, m - 0.030), (r + 0.0024, m - 0.028), (r + 0.0010, m - 0.024), (r + 0.0010, m - 0.002), (r + 0.0034, m), (r + 0.0034, m + 0.006), (r + 0.0010, m + 0.009), (r + 0.0008, m + 0.024), (r + 0.0020, m + 0.027), (r - 0.002, m + 0.030)], "tk_brass", 12)
    for i, z in enumerate((0.60 + 0.310 * k, 0.60 + 0.452 * k)):                                    # fine rings
        for d in (-0.012, -0.005, 0.005, 0.012):
            binding(a, b, z + d - 0.0016, z + d + 0.0016, "tk_brass", 0.0022)
        binding(a, b, z - 0.0030, z + 0.0030, "rod_silk_red", 0.0020)
    for i, z in enumerate(b.guides):
        guide(a, b, z, "tk_brass", "rod_silk_red", 0.0031 if i < 3 else 0.0024, liner="tk_edge" if i < 3 else None, edge="tk_brass" if i < 5 else None)
    tip_top(a, b, "tk_brass", liner="tk_edge", cap="tk_brass")
    line(a, b, park(a, b, 0.748, "minnow", "tk_brass", "rod_silk_red") if b.top > 1.2 else None, LINE_R)
    return b.lay(LINE_R)


def reel5(a):
    with a.moved(FACE):
        pack(a, r=0.0800, segs=30)
        rear(a, 0.0920, "tk_brass", segs=36)
        hoop(a, 0.0760, 0.0830, 0.0105, 0.0185, "tk_blue", 36)
        hoop(a, 0.0820, 0.0920, 0.0105, 0.0200, "tk_brass", 44, 0.0022)
        for i in range(7):                                                                         # bent spokes
            with a.turned(2 * PI * i / 7):
                arm(a, [(0.0, 0.024, 0.0078), (0.0055, 0.036, 0.0050), (0.0075, 0.050, 0.0040), (0.0045, 0.064, 0.0046), (-0.0030, 0.0780, 0.0085)], 0.0120, 0.0182, "tk_brass", 0.0012)
        spun(a, [(0.0330, 0.0090), (0.0330, 0.0180), (0.0315, 0.0195), (0.0100, 0.0195)], "tk_blue", 26)
        hoop(a, 0.0150, lambda g: 0.0295 if math.cos(18 * g) > 0 else 0.0262, 0.0190, 0.0232, "tk_edge", 36, 0.0006, back=False)    # the click wheel
        spun(a, [(0.0205, 0.0225), (0.0205, 0.0255), (0.0190, 0.0270), (0.0140, 0.0295)], "tk_brass", 24)
        S = lambda v: 0.0125 * math.sin(PI * v / KNOB) * math.cos(PI * v / KNOB) * 2 if v > 0 else 0.010 * math.sin(PI * v / 0.056)
        widths = ((-0.052, 0.0062), (-0.040, 0.0066), (-0.026, 0.0080), (-0.013, 0.0125), (0.0, 0.0160), (0.013, 0.0125), (0.026, 0.0086), (0.042, 0.0074), (0.058, 0.0070), (0.074, 0.0074), (0.090, 0.0086), (0.102, 0.0122), (KNOB, 0.0138), (0.1212, 0.0104), (0.1265, 0.0050))
        arm(a, [(S(min(v, KNOB)), v, h) for v, h in widths], 0.0295, 0.0355, "tk_blue")
        arm(a, [(S(v), v, h) for v, h in ((0.024, 0.0010), (0.032, 0.0026), (0.046, 0.0030), (0.058, 0.0030), (0.072, 0.0030), (0.086, 0.0026), (0.094, 0.0010))], 0.0350, 0.0363, "tk_brass", 0.0004)
        spun(a, [(0, 0.0265), (0.0100, 0.0270), (0.0165, 0.0305), (0.0192, 0.0362), (0.0165, 0.0415), (0.0105, 0.0443), (0.0085, 0.0470), (0, 0.0492)], "tk_brass", 18, (0, -0.058, 0), angle=0.7)
        spun(a, [(0.0148, 0.0350), (0.0148, 0.0372), (0.0132, 0.0386), (0.0112, 0.0390), (0.0112, 0.0410), (0.0085, 0.0440), (0.0045, 0.0455), (0, 0.0460)], "tk_brass", 22, angle=0.7)
        spindle(a, "tk_brass", 0.0052)
        knob(a, [("tk_brass", [(0.0045, 0.0375), (0.0140, 0.0375), (0.0154, 0.0388), (0.0154, 0.0412), (0.0118, 0.0430), (0.0132, 0.0452)]),
                 ("tk_wood_dark", [(0.0130, 0.0450), (0.0155, 0.0480), (0.0194, 0.0550), (0.0204, 0.0610)]),
                 ("tk_brass", [(0.0203, 0.0605), (0.0209, 0.0613), (0.0209, 0.0637), (0.0203, 0.0645)]),
                 ("tk_wood_dark", [(0.0204, 0.0638), (0.0193, 0.0705), (0.0150, 0.0768), (0.0100, 0.0770)]),
                 ("tk_brass", [(0.0144, 0.0762), (0.0144, 0.0785), (0.0112, 0.0812), (0.0060, 0.0826), (0, 0.0832)])], 18)


RODS, REELS = {1: rod1, 2: rod2, 3: rod3, 4: rod4, 5: rod5}, {1: reel1, 2: reel2, 3: reel3, 4: reel4, 5: reel5}


# -- measures --------------------------------------------------------------------------------------------------------------------------------
def points(ob, step=0.0025):
    """Points all over a mesh"""
    import numpy as np
    me, out = ob.data, []
    me.calc_loop_triangles()
    co = np.array([v.co[:] for v in me.vertices])
    for t in me.loop_triangles:
        A, B, C = co[list(t.vertices)]
        n = int(min(60, max(np.linalg.norm(B - A), np.linalg.norm(C - A), np.linalg.norm(C - B)) / step)) + 1
        u, v = np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n)
        k = u + v <= 1 + 1e-9
        out.append(A + u[k][:, None] * (B - A) + v[k][:, None] * (C - A))
    return np.concatenate(out)


def check(lv, rod, reel, lay):
    """The whole reel turns round X, so it is enough to compare (x, distance from the axis)"""
    import numpy as np
    r = np.hypot(rod[:, 1], rod[:, 2] - AXIS_Z)
    x = rod[:, 0]
    s = np.stack([reel[:, 0] + REEL_X, np.hypot(reel[:, 1], reel[:, 2])], 1)
    s = np.unique(np.round(s * 2000) / 2000, axis=0)
    p, q = (np.array(v[:]) for v in lay)                                                           # the line itself may lie on the spool
    t = np.clip(((rod - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
    thread = np.linalg.norm(rod - p - t[:, None] * (q - p), axis=1) < 0.0016
    near = np.unique(np.round(np.stack([x, r], 1)[(r < 0.20) & (r > 0.0070) & (x < -0.02) & ~thread] * 2000) / 2000, axis=0)
    gap, where = 9.0, None
    for i in range(0, len(near), 4000):
        d = np.sqrt(((near[i:i + 4000, None] - s[None]) ** 2).sum(2)).min(1)
        if d.min() < gap:
            gap, where = d.min(), near[i:i + 4000][d.argmin()]
    print("[ROD] L%d reel sweep: nearest %.1f mm at x %.4f radius %.4f" % (lv, gap * 1000, *where))
    a = (x < -0.118) & (r < 0.14)
    b = (x > -0.125) & (x < -0.055) & (r < 0.095) & (r > 0.0070) & ~thread
    print("[ROD] L%d in the crank's way: %d points; between the plates: %d points %s" % (lv, a.sum(), b.sum(), rod[b][:3].round(4).tolist() if b.sum() else ""))
    print("[ROD] L%d reel: x %.4f..%.4f, radius %.4f; spool radius %.4f" % (lv, reel[:, 0].min(), reel[:, 0].max(), s[:, 1].max(), s[s[:, 0] > REEL_X - 0.0205][:, 1].max()))
    k = np.hypot(reel[:, 1], reel[:, 2] - KNOB) < 0.024
    k &= reel[:, 0] < -0.0374
    q = reel[k]
    print("[ROD] L%d knob: x %.4f..%.4f, middle y %.4f z %.4f, radius %.4f" % (lv, q[:, 0].min(), q[:, 0].max(), (q[:, 1].min() + q[:, 1].max()) / 2, (q[:, 2].min() + q[:, 2].max()) / 2, np.hypot(q[:, 1], q[:, 2] - KNOB).max()))
    h = rod[(rod[:, 2] > 0.15) & (rod[:, 2] < 0.25) & (np.hypot(rod[:, 0], rod[:, 1]) < 0.07)]
    print("[ROD] L%d hand: x %.4f..%.4f y %.4f..%.4f; rod z %.4f..%.4f" % (lv, h[:, 0].min(), h[:, 0].max(), h[:, 1].min(), h[:, 1].max(), rod[:, 2].min(), rod[:, 2].max()))


def done(a, **kw):
    surfaces(a)
    return a.done(**kw)


# -- pictures --------------------------------------------------------------------------------------------------------------------------------
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def turned_over():
    """Flat grey, and magenta where one sees the back of a face: Unreal would show a hole there"""
    m = bpy.data.materials.new("over")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    geo, look, dim, mix, good, bad, end = (nt.nodes.new(t) for t in ("ShaderNodeNewGeometry", "ShaderNodeLayerWeight", "ShaderNodeMapRange", "ShaderNodeMixShader", "ShaderNodeEmission", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
    dim.inputs["To Min"].default_value, dim.inputs["To Max"].default_value = 0.6, 0.12
    bad.inputs[0].default_value = (1, 0, 1, 1)
    for a, b in ((look.outputs["Facing"], dim.inputs[0]), (dim.outputs[0], good.inputs[1]), (geo.outputs["Backfacing"], mix.inputs[0]), (good.outputs[0], mix.inputs[1]), (bad.outputs[0], mix.inputs[2]), (mix.outputs[0], end.inputs[0])):
        nt.links.new(a, b)
    bpy.context.view_layer.material_override = m


def culling(lv):
    """The turned-over look from six sides, with the number of magenta points in each"""
    import numpy as np
    turned_over()
    for tag, eye, to in (("over", (-0.86, -0.50, 0.66), (-0.045, 0, 0.345)), ("over_left", (-0.75, 0.75, 0.55), (-0.045, 0, 0.40)), ("over_back", (0.95, -0.65, 0.40), (-0.045, 0, 0.38)),
                         ("over_low", (-0.70, -0.45, 0.02), (-0.045, 0, 0.42)), ("over_high", (-0.45, -0.35, 1.15), (-0.045, 0, 0.45)), ("over_top", (-0.95, -0.62, 0.95), (-0.03, 0, 1.13))):
        name = "near_rod_%d_%s" % (lv, tag)
        studio(name, eye, to, (1000, 1200), 50, samples=8)
        im = bpy.data.images.load(os.path.join(tk.LOOK, name + ".png"))
        px = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], -1)
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        y, x = np.nonzero((np.minimum(r, b) - g > 0.18))
        spots = sorted({(int(p) // 25 * 25, (im.size[1] - int(q)) // 25 * 25) for p, q in zip(x, y)})
        print("[ROD] L%d %s: %d points turned over %s" % (lv, tag, len(x), spots[:12]))


def near(lv, tag=""):
    studio("near_rod_%d%s" % (lv, tag), (-0.86, -0.50, 0.66), (-0.045, 0, 0.345), (1100, 1300), 50, samples=40)


def upper(lv):
    studio("near_rod_%d_top" % lv, (-0.95, -0.62, 0.95), (-0.03, 0, 1.13), (800, 1400), 42, samples=40)


if __name__ == "__main__":
    w = words()
    levels = [int(x) for x in w if x in "12345"]
    make = [k for k in ("rod", "reel") if k in w] or ["rod", "reel"]
    os.makedirs(tk.LOOK, exist_ok=True)
    if levels and not {"near", "turns"} & set(w):
        for lv in levels:
            got, lay = {}, None
            if "bake" not in w:                                                                    # both in one draft
                a = Tool("RodDraft", lv)
                if "rod" in make:
                    RODS[lv](a)
                    print("[ROD] rod L%d: %d tris" % (lv, sum(len(f.verts) - 2 for f in a.bm.faces)))
                n = len(a.bm.faces)
                if "reel" in make:
                    with a.moved(Matrix.Translation((REEL_X, 0, AXIS_Z))):
                        REELS[lv](a)
                    print("[ROD] reel L%d: %d tris" % (lv, sum(len(f.verts) - 2 for i, f in enumerate(a.bm.faces) if i >= n)))
                done(a, bake=False)
                near(lv, "_draft")
                if "top" in w:
                    studio("near_rod_%d_top_draft" % lv, (-0.95, -0.62, 0.95), (-0.03, 0, 1.13), (800, 1400), 42, samples=32)
            for k, fns, tex in (("rod", RODS, 1024), ("reel", REELS, 512)):
                if k in make and ("bake" in w or "check" in w):
                    a = Tool(k.capitalize(), lv)
                    lay = fns[lv](a) or lay
                    got[k] = points(done(a, tex=tex, samples=10, bake="bake" in w))
            if len(got) == 2:
                check(lv, got["rod"], got["reel"], lay)
    if "near" in w:
        for lv in levels or (1, 2, 3, 4, 5):
            fresh()
            baked("SM_Tool_Rod_L%d" % lv)
            baked("SM_Tool_Reel_L%d" % lv, at=(REEL_X, 0, AXIS_Z))
            near(lv)
            upper(lv)
            if "over" in w:
                culling(lv)
    if "turns" in w:                                                                               # the crank at three places
        for lv in levels or (1, 2, 3, 4, 5):
            for deg in (0, 120, 240):
                fresh()
                baked("SM_Tool_Rod_L%d" % lv)
                baked("SM_Tool_Reel_L%d" % lv, at=(REEL_X, 0, AXIS_Z), rot=(math.radians(deg), 0, 0))
                studio("turn_rod_%d_%d" % (lv, deg), (-0.62, -0.62, 0.60), (-0.075, 0, 0.443), (640, 640), 62, samples=24)
    if "look" in w:
        fresh()
        for lv in range(1, 6):
            x = (lv - 3) * 0.44
            turn = PI / 2                                                                          # all of them show the camera the side the player sees
            baked("SM_Tool_Rod_L%d" % lv, at=(x, 0, 0), rot=(0, 0, turn))
            baked("SM_Tool_Reel_L%d" % lv, at=(x, REEL_X, AXIS_Z), rot=(0, 0, turn))
        studio("lineup_rod", (-1.1, -8.6, 1.75), (0, 0, 0.80), (1600, 1160), 125, samples=48)
    if "icon" in w:                                                                                # short and stout, and a float hangs from it
        a, top = Tool("RodIcon", 2), 1.08
        rod2(a, (0.80, 1.09, 1.36), top=top, thick=1.7)
        with a.moved(Matrix.Translation((REEL_X, 0, AXIS_Z)) @ Matrix.Rotation(1.45, 4, "X")):
            reel2(a)
        turn, cam = 0.82, Vector((-1.0, -0.42, 0.12)).normalized()
        down = -(cam.to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(turn, 3, "Z") @ Vector((0, 1, 0)))    # what is down in the picture
        side = down.cross(cam)
        tip = Vector((-0.010, 0, top))
        p = [tip, tip + down * 0.05 + side * 0.012, tip + down * 0.15 + side * 0.016, tip + down * 0.27]
        wire(a, p, 0.0030, "tk_thread", 6, 3)
        with a.moved(Matrix.Translation(p[-1]) @ Matrix((side.cross(-down), side, -down)).transposed().to_4x4() @ Matrix.Scale(3.4, 4) @ Matrix.Translation((0, 0, -0.091))):
            spun(a, [(0, 0.020), (0.0022, 0.021), (0.0028, 0.036), (0.0100, 0.042), (0.0142, 0.052), (0.0148, 0.058)], "rod_white", 24)
            spun(a, [(0.0148, 0.058), (0.0138, 0.066), (0.0092, 0.074), (0.0030, 0.079), (0.0026, 0.090), (0, 0.091)], "tk_red", 24)
        icon("FishingRod", [done(a, bake=False)], cam, turn, 0, 1.5)
