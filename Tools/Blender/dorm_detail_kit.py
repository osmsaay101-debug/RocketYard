"""
Detail kit for the dorm island props (G-27 and later).

Every prop is built from parts with real bevels, shaded with procedural Cycles materials (worn edges, rust, grain, grime
in the corners, dirt from the ground up) and then BAKED into its own texture set, so the detail survives in Unreal:

  SourceArt/Art/DormIsland/<Asset>.fbx                        one mesh, one material slot "M_<Asset without SM_>"
  SourceArt/Art/DormIsland/Textures/T_<Asset>_BC/_N/_ORM.png  colour, normal (DirectX), occlusion-roughness-metallic

Axes: build in metres with Z up. The FBX import into Unreal flips Y: Blender (x, y, z) -> Unreal (x, -y, z).

  from dorm_detail_kit import *
  a = Asset("SM_Dorm_CrateStool")
  a.box((0.4, 0.03, 0.08), (0, 0, 0.4), "wood_pale", bevel=0.004)
  a.finish(tex=1024)

Each part stores its own local coordinates ("pc", X = its longest side) and a random number ("pr"), so wood grain runs
along every plank and no two planks have the same tone.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
TEX = os.path.join(OUT, "Textures")
PREVIEW = os.environ.get("DORM_PREVIEW", os.path.join(ROOT, "Saved", "DormPreview"))


def lin(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (1.0,)


# kind: wood | metal (painted steel: paint chips off at the edges to `under`, then rust) | bare (steel with rust) | plain
# a, b: the two tones; under: what shows where it is worn; wear 0..1; rough; metal; rust 0..1; bump: relief strength
STYLES = {
    "wood_weathered": dict(kind="wood", a="#8A7358", b="#5C4A37", under="#B79C78", wear=0.5, rough=0.86),
    "wood_pale":      dict(kind="wood", a="#B0905F", b="#7F613C", under="#D2B685", wear=0.5, rough=0.8),
    "wood_dark":      dict(kind="wood", a="#54402D", b="#33271C", under="#8D7150", wear=0.45, rough=0.85),
    "wood_charred":   dict(kind="wood", a="#2E2621", b="#171311", under="#4A3B30", wear=0.3, rough=0.92),
    "steel":          dict(kind="bare", a="#8D9396", b="#6C7275", under="#B9BEC0", wear=0.5, rough=0.42, metal=0.9),
    "steel_dark":     dict(kind="bare", a="#3B3D3F", b="#2A2B2D", under="#77797B", wear=0.6, rough=0.5, metal=0.85),
    "steel_rusty":    dict(kind="bare", a="#6B4A36", b="#84502C", under="#8D8A85", wear=0.35, rough=0.8, metal=0.45, rust=0.75),
    "iron_cast":      dict(kind="bare", a="#2B2B2C", b="#222122", under="#5B5856", wear=0.5, rough=0.62, metal=0.7),
    "tin":            dict(kind="bare", a="#9AA0A2", b="#7F8688", under="#C3C7C8", wear=0.35, rough=0.5, metal=0.75, rust=0.45),
    "paint_red":      dict(kind="metal", a="#B2362B", b="#8C2A22", under="#7C776F", wear=0.55, rough=0.55),
    "paint_blue":     dict(kind="metal", a="#35618F", b="#294B70", under="#7C776F", wear=0.55, rough=0.55),
    "paint_yellow":   dict(kind="metal", a="#D3A63A", b="#A98129", under="#7C776F", wear=0.55, rough=0.55),
    "paint_green":    dict(kind="metal", a="#4F7351", b="#3C5A3F", under="#7C776F", wear=0.55, rough=0.55),
    "paint_white":    dict(kind="metal", a="#D6D2C6", b="#B5AF9F", under="#7C776F", wear=0.6, rough=0.5),
    "paint_orange":   dict(kind="metal", a="#CF6A28", b="#A5521F", under="#7C776F", wear=0.55, rough=0.55),
    "concrete":       dict(kind="plain", a="#8F8B82", b="#6F6B63", under="#A9A59B", wear=0.4, rough=0.9, bump=0.5),
    "rubber":         dict(kind="plain", a="#2A2A2B", b="#1F1F20", under="#4A4948", wear=0.35, rough=0.85, bump=0.15),
    "plastic_blue":   dict(kind="plain", a="#2F6DA8", b="#275A8A", under="#7FA6C7", wear=0.35, rough=0.45, bump=0.06),
    "plastic_orange": dict(kind="plain", a="#D8732E", b="#B55E24", under="#E8A878", wear=0.35, rough=0.45, bump=0.06),
    "plastic_white":  dict(kind="plain", a="#D9D6CC", b="#BBB7AA", under="#EFEDE6", wear=0.3, rough=0.45, bump=0.06),
    "cloth_canvas":   dict(kind="plain", a="#9C8F74", b="#7B7059", under="#B9AD92", wear=0.25, rough=0.95, bump=0.25),
    "leather_black":  dict(kind="plain", a="#2C2826", b="#1F1C1B", under="#6A5A4C", wear=0.5, rough=0.6, bump=0.2),
    "leather_ball":   dict(kind="plain", a="#B5602B", b="#96501F", under="#C98B5F", wear=0.3, rough=0.75, bump=0.2),
    "rope":           dict(kind="plain", a="#A08B66", b="#7C6A4B", under="#BFAC88", wear=0.2, rough=0.95, bump=0.3),
    "enamel_white":   dict(kind="metal", a="#DAD8D0", b="#C2BFB4", under="#2A2726", wear=0.3, rough=0.3),
    "ceramic":        dict(kind="plain", a="#C9C3B4", b="#B3AC9B", under="#E0DCD0", wear=0.15, rough=0.35, bump=0.05),
    "fish":           dict(kind="plain", a="#A58C6B", b="#7A6249", under="#C9B597", wear=0.3, rough=0.6, bump=0.25),
    "ash":            dict(kind="plain", a="#7A756E", b="#3A3531", under="#A39E97", wear=0.3, rough=0.97, bump=0.8),
}


def style(name, **kw):
    """Add or change a style: style("paint_teal", like="paint_blue", a="#2F7E7A", b="#256461")"""
    base = dict(STYLES[kw.pop("like")]) if "like" in kw else dict(STYLES.get(name, {}))
    base.update(kw)
    STYLES[name] = base


def _material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    s = STYLES[name]
    kind, wear = s["kind"], s.get("wear", 0.4)
    rust = s.get("rust", {"metal": 0.35, "bare": 0.25}.get(kind, 0.0))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()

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

    def math_(op, a, b=0.0, clamp=True):
        return n("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def ramp(v, lo, hi):
        return n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi}).outputs[0]

    def noise(vec, scale, detail=6.0, rough=0.6, dist=0.0):
        return n("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs[0]

    def vmul(v, k):
        return n("ShaderNodeVectorMath", {0: v, 1: k}, operation="MULTIPLY").outputs[0]

    def mix(f, a, b, mode="MIX"):
        x = n("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        cols = [i for i in x.inputs if i.type == "RGBA"]
        for sock, v in ((x.inputs[0], f), (cols[0], a), (cols[1], b)):
            if hasattr(v, "is_output"):
                L.new(v, sock)
            else:
                sock.default_value = v
        return next(o for o in x.outputs if o.type == "RGBA")

    pc = n("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]
    pr = n("ShaderNodeAttribute", attribute_name="pr").outputs["Fac"]
    geo = n("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]

    # edges: where the rounded normal leaves the real one
    bev = n("ShaderNodeBevel", {"Radius": s.get("edge", 0.014)}, samples=8).outputs[0]
    dot = n("ShaderNodeVectorMath", {0: bev, 1: geo.outputs["Normal"]}, operation="DOT_PRODUCT").outputs["Value"]
    fine = noise(pos, 38.0, 8.0, 0.7)
    patch = noise(pos, 5.0, 5.0, 0.6)
    edge = math_("MULTIPLY", ramp(dot, 0.995, 0.90), ramp(fine, 0.58 - 0.30 * wear, 0.64 - 0.30 * wear))
    chips = math_("MULTIPLY", ramp(noise(pos, 14.0, 9.0, 0.72), 0.67 - 0.16 * wear, 0.685 - 0.16 * wear), ramp(patch, 0.40, 0.55))
    worn = math_("MAXIMUM", edge, chips if kind == "metal" else math_("MULTIPLY", chips, 0.35))

    if kind == "wood":
        st = vmul(pc, (1.3, 16.0, 16.0))
        grain = noise(st, 2.2, 9.0, 0.66, 0.9)
        fibre = noise(vmul(pc, (4.0, 130.0, 130.0)), 1.4, 3.0, 0.5)
        tone = math_("ADD", math_("MULTIPLY", grain, 0.75), math_("MULTIPLY", fibre, 0.25))
        col = mix(ramp(tone, 0.36, 0.66), lin(s["b"]), lin(s["a"]))
        crack = ramp(noise(st, 1.1, 4.0, 0.5, 1.6), 0.335, 0.30)
        col = mix(math_("MULTIPLY", crack, 0.8), col, lin("#1C1510"))
        knots = n("ShaderNodeTexVoronoi", {"Vector": vmul(pc, (1.0, 2.6, 2.6)), "Scale": 2.4}).outputs["Distance"]
        col = mix(math_("MULTIPLY", ramp(knots, 0.10, 0.04), 0.75), col, lin("#2E2118"))
        height = math_("SUBTRACT", math_("MULTIPLY", tone, 0.8), math_("MULTIPLY", crack, 0.8), clamp=False)
        bump = s.get("bump", 0.5)
    else:
        col = mix(ramp(patch, 0.35, 0.68), lin(s["a"]), lin(s["b"]))
        col = mix(math_("MULTIPLY", ramp(fine, 0.45, 0.7), 0.25), col, lin(s["b"]))
        height = math_("ADD", math_("MULTIPLY", fine, 0.5), math_("MULTIPLY", patch, 0.5))
        bump = s.get("bump", 0.08)
    # one tone per part
    grey = ramp(pr, -0.9, 1.1)
    col = mix(0.5, col, n("ShaderNodeCombineColor", {0: grey, 1: grey, 2: grey}).outputs[0], "OVERLAY")

    r = math_("ADD", s.get("rough", 0.8), math_("MULTIPLY", math_("SUBTRACT", fine, 0.5, clamp=False), 0.28, clamp=False))
    mt = s.get("metal", 0.0)
    col = mix(math_("MULTIPLY", worn, 0.9 if kind != "wood" else 0.7), col, lin(s["under"]))
    if kind == "metal":
        mt = math_("MULTIPLY", worn, 0.7)
        height = math_("SUBTRACT", height, math_("MULTIPLY", worn, 0.9), clamp=False)
        bump = s.get("bump", 0.18)

    ao = n("ShaderNodeAmbientOcclusion", {"Distance": 0.18}, samples=12).outputs["AO"]
    cav = math_("SUBTRACT", 1.0, ao)
    if rust > 0.0:
        rn = noise(pos, 9.0, 10.0, 0.68)
        rm = math_("ADD", rn, math_("ADD", math_("MULTIPLY", cav, 0.28), math_("MULTIPLY", worn, 0.12 if kind == "metal" else 0.0)))
        rm = ramp(rm, 0.76 - 0.36 * rust, 0.86 - 0.36 * rust)
        rcol = mix(ramp(noise(pos, 30.0, 6.0, 0.7), 0.35, 0.65), lin("#4A2616"), lin("#A0562A"))
        col = mix(math_("MULTIPLY", rm, 0.92), col, rcol)
        r = math_("MAXIMUM", r, math_("MULTIPLY", rm, 0.9))
        mt = math_("MULTIPLY", mt, math_("SUBTRACT", 1.0, rm))
        height = math_("ADD", height, math_("MULTIPLY", rm, 0.5), clamp=False)

    # water marks that ran down
    if kind != "wood":
        run = ramp(noise(vmul(pos, (11.0, 11.0, 0.8)), 1.6, 6.0, 0.62), 0.54, 0.72)
        side = math_("SUBTRACT", 1.0, math_("ABSOLUTE", n("ShaderNodeSeparateXYZ", {0: geo.outputs["Normal"]}).outputs[2]))
        run = math_("MULTIPLY", math_("MULTIPLY", run, side), s.get("streaks", 0.6))
        col = mix(run, col, lin("#5A3620" if rust > 0.0 else "#4A4238"))
        r = math_("MAXIMUM", r, math_("MULTIPLY", run, 0.85))

    # grime in the corners, dust from the ground up
    grime = math_("MULTIPLY", math_("MULTIPLY", cav, 1.25), ramp(noise(pos, 7.0, 6.0, 0.65), 0.2, 0.65))
    col = mix(math_("MULTIPLY", grime, s.get("grime", 0.8)), col, lin("#2B231B"))
    z = n("ShaderNodeSeparateXYZ", {0: pos}).outputs[2]
    dust = math_("MULTIPLY", ramp(z, 0.45, 0.0), ramp(noise(pos, 11.0, 7.0, 0.7), 0.35, 0.7))
    col = mix(math_("MULTIPLY", dust, s.get("dust", 0.55)), col, lin("#7A6A50"))
    r = math_("MAXIMUM", r, math_("MULTIPLY", math_("MAXIMUM", grime, dust), 0.85))

    bs = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": r, "Metallic": mt})
    b = n("ShaderNodeBump", {"Strength": 0.9, "Distance": 0.008 * max(bump, 0.01), "Height": height})
    L.new(b.outputs[0], bs.inputs["Normal"])
    L.new(bs.outputs[0], n("ShaderNodeOutputMaterial").inputs[0])
    return m


class Asset:
    def __init__(self, name, seed=1):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name, self.rng = name, random.Random(seed)
        self.bm = bmesh.new()
        self.pc = self.bm.verts.layers.float_vector.new("pc")
        self.pr = self.bm.verts.layers.float.new("pr")
        self.td = self.bm.faces.layers.float.new("td")
        self.mats = []
        self.density = 1.0  # texture density of the parts added next (0.5 = half: roofs, backs, undersides)

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        """Every part goes through here. tmp: a bmesh in the part's own frame. rot: Euler radians or a 4x4 Matrix."""
        if mat not in STYLES:
            raise KeyError(mat)
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        dims = [max((abs(v.co[i]) for v in tmp.verts), default=0.0) for i in range(3)]
        order = sorted(range(3), key=lambda i: -dims[i])  # the long side becomes the grain
        off = Vector((self.rng.uniform(0, 50), self.rng.uniform(0, 50), self.rng.uniform(0, 50)))
        tone = self.rng.random()
        xf = Matrix.Translation(Vector(loc)) @ (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4())
        new = {}
        for v in tmp.verts:
            w = self.bm.verts.new(xf @ v.co)
            p = Vector(pc(v)) if pc else Vector((v.co[order[0]], v.co[order[1]], v.co[order[2]]))
            w[self.pc] = p + off
            w[self.pr] = tone
            new[v] = w
        for f in tmp.faces:
            g = self.bm.faces.new([new[v] for v in f.verts])
            g.material_index, g.smooth, g[self.td] = mi, (f.smooth or smooth), self.density
        tmp.free()

    def box(self, size, loc, mat, rot=(0, 0, 0), bevel=0.004, segs=1, warp=0.0, cuts=0):
        """warp: metres of random bend (old planks); cuts: extra loops along the long side so the bend shows."""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        bmesh.ops.scale(t, vec=size, verts=t.verts)
        ax = max(range(3), key=lambda i: size[i])
        if cuts:
            es = [e for e in t.edges if abs((e.verts[0].co - e.verts[1].co)[ax]) > size[ax] * 0.9]
            bmesh.ops.subdivide_edges(t, edges=es, cuts=cuts, use_grid_fill=True)
        if warp:
            ph, k = self.rng.uniform(0, 6.28), self.rng.uniform(0.7, 1.6)
            oth = sorted((i for i in range(3) if i != ax), key=lambda i: size[i])
            for v in t.verts:
                u = v.co[ax] / size[ax]
                v.co[oth[0]] += warp * math.sin(ph + k * 3.14 * u)
                v.co[oth[1]] += 0.3 * warp * math.sin(2 + ph + k * 2.0 * u)
        if bevel > 0:
            es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6]
            bmesh.ops.bevel(t, geom=es, offset=min(bevel, min(size) * 0.45), segments=segs, affect="EDGES", profile=0.5, clamp_overlap=True)
        self.add(t, mat, loc, rot)

    def cyl(self, r, h, loc, mat, rot=(0, 0, 0), segs=20, r2=None, bevel=0.0, cap=True):
        """Along its own Z, centred on loc."""
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=cap, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=h)
        for f in t.faces:
            f.smooth = len(f.verts) == 4
        if bevel > 0 and cap:
            es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 1.0]
            bmesh.ops.bevel(t, geom=es, offset=bevel, segments=2, affect="EDGES", profile=0.5)
        self.add(t, mat, loc, rot)

    def sphere(self, r, loc, mat, scale=(1, 1, 1), rot=(0, 0, 0), u=20, v=12):
        t = bmesh.new()
        bmesh.ops.create_uvsphere(t, u_segments=u, v_segments=v, radius=r)
        bmesh.ops.scale(t, vec=scale, verts=t.verts)
        self.add(t, mat, loc, rot, smooth=True)

    def tube(self, pts, r, mat, segs=10, closed=False, smooth_path=0):
        """A round bar or rope through points; smooth_path > 0 rounds the corners (Catmull-Rom steps per span)."""
        P = [Vector(p) for p in pts]
        if smooth_path:
            Q, c = [], len(P)
            for i in range(c if closed else c - 1):
                g = (lambda k: P[k % c]) if closed else (lambda k: P[max(0, min(c - 1, k))])
                a, b, d, e = g(i - 1), g(i), g(i + 1), g(i + 2)
                for s in range(smooth_path):
                    u = s / smooth_path
                    Q.append(0.5 * ((2 * b) + (d - a) * u + (2 * a - 5 * b + 4 * d - e) * u * u + (3 * b - a - 3 * d + e) * u ** 3))
            P = Q if closed else Q + [P[-1]]
        t, rings, c = bmesh.new(), [], len(P)
        up, run, along = None, 0.0, {}
        for i, p in enumerate(P):
            if closed or 0 < i < c - 1:
                d = (P[(i + 1) % c] - P[i - 1]).normalized()
            else:
                d = (P[1] - P[0] if i == 0 else P[-1] - P[-2]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            side = d.cross(up)
            run += (p - P[i - 1]).length if i else 0.0
            ring = []
            for k in range(segs):
                a = 2 * math.pi * k / segs
                v = t.verts.new(p + (up * math.cos(a) + side * math.sin(a)) * r)
                along[v] = (run, math.cos(a) * r, math.sin(a) * r)
                ring.append(v)
            rings.append(ring)
        for i in range(c if closed else c - 1):
            A, B = rings[i], rings[(i + 1) % c]
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        if not closed:
            t.faces.new(rings[0])
            t.faces.new(rings[-1])
        self.add(t, mat, pc=lambda v: along[v])

    def lathe(self, profile, loc, mat, rot=(0, 0, 0), segs=24):
        """Spin (radius, z) points round Z: pots, bottles, plates. For something hollow give both walls in one run."""
        t, rings = bmesh.new(), []
        for rr, z in profile:
            rings.append([t.verts.new((rr * math.cos(2 * math.pi * k / segs), rr * math.sin(2 * math.pi * k / segs), z))
                          for k in range(segs)] if rr > 1e-5 else [t.verts.new((0, 0, z))])
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                j = (k + 1) % segs
                vs = [A[k % len(A)], A[j % len(A)], B[j % len(B)], B[k % len(B)]]
                vs = [v for i, v in enumerate(vs) if v not in vs[:i]]
                if len(vs) >= 3:
                    t.faces.new(vs).smooth = True
        self.add(t, mat, loc, rot)

    def sheet(self, size, loc, mat, rot=(0, 0, 0), pitch=0.076, amp=0.009, thick=0.0012, sag=0.0, bent=0.0, per=6, rows=6):
        """Corrugated sheet: size = (across the waves, along them). bent: metres the corners curl up."""
        w, l = size
        nx = max(4, int(w / pitch * per))
        t, ph, g = bmesh.new(), self.rng.uniform(0, 6.28), []
        for s in (1, -1):
            lay = []
            for j in range(rows + 1):
                y, row = (j / rows - 0.5) * l, []
                for i in range(nx + 1):
                    x = (i / nx - 0.5) * w
                    z = amp * math.sin(2 * math.pi * x / pitch) + s * thick * 0.5 - sag * math.cos(math.pi * y / l)
                    z += bent * (abs(2 * x / w) ** 6 * abs(2 * y / l) ** 4) + 0.15 * amp * math.sin(ph + 9 * x + 5 * y)
                    row.append(t.verts.new((x, y, z)))
                lay.append(row)
            g.append(lay)
        for lay in g:
            for j in range(rows):
                for i in range(nx):
                    t.faces.new((lay[j][i], lay[j][i + 1], lay[j + 1][i + 1], lay[j + 1][i])).smooth = True
        rim = [((j, i), (j, i + 1)) for j in (0, rows) for i in range(nx)] + [((j, i), (j + 1, i)) for i in (0, nx) for j in range(rows)]
        for a, b in rim:
            t.faces.new((g[0][a[0]][a[1]], g[0][b[0]][b[1]], g[1][b[0]][b[1]], g[1][a[0]][a[1]]))
        self.add(t, mat, loc, rot)

    def bolt(self, loc, mat="steel_rusty", normal=(0, 0, 1), r=0.008):
        q = Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix().to_4x4()
        self.cyl(r, r * 0.9, Vector(loc) + Vector(normal).normalized() * r * 0.35, mat, rot=q, segs=6)

    # -- unwrap, bake, export ------------------------------------------------------------------------------------
    def finish(self, tex=2048, samples=24, preview=True, cam=(1.0, -1.35, 0.75)):
        """Returns the finished object (still in the scene, so shoot() can take more pictures)."""
        import numpy as np
        sc = bpy.context.scene
        short = self.name[3:] if self.name.startswith("SM_") else self.name
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        td = [f[self.td] for f in self.bm.faces]
        self.bm.free()
        ob = bpy.data.objects.new(self.name, me)
        sc.collection.objects.link(ob)
        for mname in self.mats:
            me.materials.append(_material(mname))
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        tris = sum(len(p.vertices) - 2 for p in me.polygons)

        def in_uv(fn):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            fn()
            bpy.ops.object.mode_set(mode="OBJECT")

        def unwrap():
            bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0)
            bpy.ops.uv.select_all(action="SELECT")
            bpy.ops.uv.average_islands_scale()

        def pack():
            bpy.ops.uv.select_all(action="SELECT")
            bpy.ops.uv.pack_islands(margin=3.0 / tex, rotate=True)

        in_uv(unwrap)
        if any(abs(x - 1.0) > 1e-3 for x in td):
            uv = me.uv_layers.active.data
            for p, k in zip(me.polygons, td):
                for li in p.loop_indices:
                    uv[li].uv = uv[li].uv * k
        in_uv(pack)

        sc.render.engine = "CYCLES"
        _gpu(sc)
        sc.cycles.samples = samples
        sc.render.bake.margin = max(4, tex // 256)
        sc.world = sc.world or bpy.data.worlds.new("w")
        img = {}
        for k in ("BC", "N", "ORM", "R", "M", "AO"):
            img[k] = bpy.data.images.new("T_%s_%s" % (short, k), tex, tex)
            img[k].colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"

        def find(nt, kind):
            return next(x for x in nt.nodes if x.type == kind)

        def bake(kind, im, socket=None):
            undo = []
            for m in me.materials:
                nt = m.node_tree
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = im
                nt.nodes.active = t
                undo.append((nt, t))
                if socket:
                    s, em = find(nt, "BSDF_PRINCIPLED").inputs[socket], nt.nodes.new("ShaderNodeEmission")
                    if s.is_linked:
                        nt.links.new(s.links[0].from_socket, em.inputs[0])
                    else:
                        v = s.default_value
                        em.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1.0)
                    nt.links.new(em.outputs[0], find(nt, "OUTPUT_MATERIAL").inputs[0])
                    undo.append((nt, em))
            if kind == "NORMAL":
                bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z")
            else:
                bpy.ops.object.bake(type=kind)
            for nt, x in undo:
                nt.nodes.remove(x)
            for m in me.materials:
                m.node_tree.links.new(find(m.node_tree, "BSDF_PRINCIPLED").outputs[0], find(m.node_tree, "OUTPUT_MATERIAL").inputs[0])

        bake("EMIT", img["BC"], "Base Color")
        bake("EMIT", img["R"], "Roughness")
        bake("EMIT", img["M"], "Metallic")
        bake("NORMAL", img["N"])
        bake("AO", img["AO"])
        orm = np.ones((tex * tex, 4), dtype=np.float32)
        for c, k in enumerate(("AO", "R", "M")):
            x = np.empty(tex * tex * 4, dtype=np.float32)
            img[k].pixels.foreach_get(x)
            orm[:, c] = x.reshape(-1, 4)[:, 0]
        img["ORM"].pixels.foreach_set(orm.ravel())
        img["ORM"].update()
        os.makedirs(TEX, exist_ok=True)
        for k in ("BC", "N", "ORM"):
            img[k].filepath_raw = os.path.join(TEX, img[k].name + ".png")
            img[k].file_format = "PNG"
            img[k].save()

        # one slot with the baked set
        fin = bpy.data.materials.new("M_" + short)
        fin.use_nodes = True
        nt = fin.node_tree
        bs, tx = find(nt, "BSDF_PRINCIPLED"), {}
        for k in ("BC", "N", "ORM"):
            tx[k] = nt.nodes.new("ShaderNodeTexImage")
            tx[k].image = img[k]
        me.materials.clear()
        me.materials.append(fin)
        for p in me.polygons:
            p.material_index = 0
        for a in ("pc", "pr", "td"):
            if a in me.attributes:
                me.attributes.remove(me.attributes[a])
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)

        # preview material: the DirectX green is turned back for Blender
        sep, g = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeSeparateColor")
        inv, cb, nm = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeNormalMap")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        for a, b in ((tx["BC"].outputs[0], bs.inputs["Base Color"]), (tx["ORM"].outputs[0], sep.inputs[0]), (sep.outputs[1], bs.inputs["Roughness"]),
                     (sep.outputs[2], bs.inputs["Metallic"]), (tx["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]),
                     (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
            nt.links.new(a, b)
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        area = sum(p.area for p in me.polygons)
        print("[KIT] %s: %d tris, size %s..%s, about %.0f px/m, %d px" % (
            self.name, tris, [round(x, 2) for x in lo], [round(x, 2) for x in hi], tex * math.sqrt(0.6 / max(area, 1e-6)), tex))
        if preview:
            shoot(self.name, (lo, hi), cam)
        return ob


def _gpu(sc):
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                pr.compute_device_type = t
            except TypeError:
                continue
            pr.get_devices()
            if any(d.type == t for d in pr.devices):
                for d in pr.devices:
                    d.use = d.type == t
                sc.cycles.device = "GPU"
                return
    except Exception as e:  # no GPU: the CPU does it
        print("[KIT] CPU:", e)


def shoot(name, box, cam=(1.0, -1.35, 0.75), size=(1100, 760), lens=45, target=None):
    """Daylight picture of what is in the scene -> PREVIEW/<name>.png. cam: direction from the middle of the box."""
    sc = bpy.context.scene
    lo, hi = Vector(box[0]), Vector(box[1])
    mid, rad = (lo + hi) * 0.5 if target is None else Vector(target), (hi - lo).length * 0.5
    if "KitGround" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, min(0.0, lo.z) - 0.001))
        g = bpy.context.object
        g.name = "KitGround"
        gm = bpy.data.materials.new("g")
        gm.use_nodes = True
        b = next(x for x in gm.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.2, 0.19, 0.17, 1)
        b.inputs["Roughness"].default_value = 0.95
        g.data.materials.append(gm)
        bpy.ops.object.light_add(type="SUN", rotation=(0.75, 0.15, 0.6))
        bpy.context.object.data.energy = 3.2
        bpy.context.object.data.angle = 0.03
        sc.world = sc.world or bpy.data.worlds.new("w")
        sc.world.use_nodes = True
        bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
        if bg is None:
            bg = sc.world.node_tree.nodes.new("ShaderNodeBackground")
            o = sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
            sc.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.68, 0.9, 1), 0.8
    c = bpy.data.cameras.new("c")
    c.lens = lens
    o = bpy.data.objects.new("c", c)
    sc.collection.objects.link(o)
    d = Vector(cam).normalized()
    o.location = mid + d * rad * lens / 13.5
    o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    sc.render.engine = "CYCLES"
    _gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 32, True
    sc.render.resolution_x, sc.render.resolution_y = size
    os.makedirs(PREVIEW, exist_ok=True)
    sc.render.filepath = os.path.join(PREVIEW, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[KIT] picture", sc.render.filepath)
