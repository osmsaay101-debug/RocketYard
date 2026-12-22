"""
G-47: SM_Dorm_CellDecor, the lived-in things of all 8 dorm cells in one mesh, in the building's own coordinates.

Every kind of thing is built ONCE on a shelf of its own ("library"), baked into one 2048 atlas, and then copied to its places,
so eight cells of clutter cost one texture set and one draw call. What stands where: CELLS at the end.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_cell_decor_g47.py        (papers first: build_dorm_cell_papers_g47.py)

Building frame (metres, Blender): cells start at x0 = -8.4, -4.4, -0.4, 3.6; cells 1-4 on the +Y side, 5-8 on the -Y side (Unreal flips Y).
In a cell: u = x - x0 (0.10 .. 3.90), v = |y| (bars at 1.6, outer wall face at 5.16). Bed u .16-2.08 v 4.22-5.10, toilet u 3.24 v 4.62, sink u .12-.58 v 2.40-3.10.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cell_props_g47 as pr
import dorm_detail_kit as kit
from build_dorm_cell_papers_g47 import PNG, TILES
from dorm_detail_kit import Asset, lin, style

PI = math.pi
NAME = "SM_Dorm_CellDecor"
for n, a, b in (("cloth_red", "#8E3A30", "#74302A"), ("cloth_blue", "#3D5670", "#314659"), ("cloth_green", "#4E5F45", "#3D4B37"), ("cloth_brown", "#6A4B33", "#523A28")):
    style(n, kind="plain", a=a, b=b, under="#B5A98C", wear=0.5, rough=0.8, bump=0.12, dust=0.0, streaks=0.0)
style("pages", kind="plain", a="#D3C8A8", b="#B9AB87", under="#D3C8A8", wear=0.0, rough=0.95, bump=0.1, dust=0.0, streaks=0.0)
style("army", like="paint_green", a="#55603F", b="#434C33", under="#7B5F43", wear=0.6, rust=0.2, dust=0.5)
style("shirt", kind="plain", a="#6E838C", b="#5A6E76", under="#A8B8BD", wear=0.1, rough=0.96, bump=0.3, dust=0.0, streaks=0.0, grime=0.8)
style("towel", kind="plain", a="#A79E88", b="#918770", under="#B8AF99", wear=0.1, rough=0.98, bump=0.6, dust=0.0, streaks=0.0, grime=0.7)
style("leaf", kind="plain", a="#4F7A34", b="#36592A", under="#7E9A45", wear=0.25, rough=0.6, bump=0.15, dust=0.0, streaks=0.0)
style("soil", kind="plain", a="#3A2A1C", b="#241A12", under="#4C3A28", wear=0.3, rough=1.0, bump=1.0, dust=0.0, streaks=0.0)
style("enamel_blue", like="enamel_white", a="#3F6C80", b="#325868", under="#1E1B1A", wear=0.45, rust=0.2, dust=0.0)
style("copper", kind="bare", a="#A8653C", b="#7E4A2C", under="#D08A58", wear=0.4, rough=0.4, metal=0.85, rust=0.0, dust=0.0)
style("tea", kind="plain", a="#8A2F12", b="#7A2810", under="#8A2F12", wear=0.0, rough=0.08, bump=0.0, dust=0.0, streaks=0.0)
style("glassy", kind="plain", a="#A9BDB8", b="#94A9A4", under="#D0DEDA", wear=0.1, rough=0.1, bump=0.01, dust=0.0, streaks=0.0)
style("chess_white", kind="plain", a="#D9C594", b="#C2AB78", under="#E8DAB4", wear=0.3, rough=0.5, bump=0.1, dust=0.0, streaks=0.0)
style("chess_black", kind="plain", a="#38241A", b="#281A13", under="#6B4A34", wear=0.3, rough=0.5, bump=0.1, dust=0.0, streaks=0.0)
style("saz_wood", like="wood_dark", a="#8A5328", b="#643A1B", under="#B98A55", wear=0.3, rough=0.4, bump=0.15, dust=0.2)
style("mop_yarn", kind="plain", a="#8F897B", b="#6C675B", under="#A9A393", wear=0.3, rough=1.0, bump=0.6, dust=0.2, streaks=0.0)
style("tape", kind="plain", a="#C9B988", b="#B3A271", under="#C9B988", wear=0.0, rough=0.5, bump=0.05, dust=0.0, streaks=0.0)
kit.STYLES["papers"] = dict(kind="papers")


def papers_material():
    m = bpy.data.materials.new("papers")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bs = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    if not any(n.type == "OUTPUT_MATERIAL" for n in N):
        L.new(bs.outputs[0], N.new("ShaderNodeOutputMaterial").inputs[0])
    at, tx = N.new("ShaderNodeAttribute"), N.new("ShaderNodeTexImage")
    at.attribute_name = "iuv"
    tx.image = bpy.data.images.load(PNG)
    L.new(at.outputs["Vector"], tx.inputs["Vector"])
    L.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value, bs.inputs["Metallic"].default_value = 0.88, 0.0
    b = N.new("ShaderNodeBump")
    b.inputs["Distance"].default_value, b.inputs["Strength"].default_value = 0.0012, 0.7
    L.new(b.outputs[0], bs.inputs["Normal"])
    l = pr.Layer("papers")
    l.paint(l.ramp(l.pos, -9.0, -8.0), "#BDB299", 1.0, "MULTIPLY")                                  # not whiter than the walls
    creases = l.noise(9.0, 5.0, 0.65)
    L.new(creases, b.inputs["Height"])
    l.paint(l.ramp(l.noise(5.0, 6.0, 0.62), 0.35, 0.8), "#9A7F4E", 0.38, "MULTIPLY")          # yellowed
    l.paint(l.ramp(l.noise(34.0, 8.0, 0.75), 0.60, 0.68), "#6B5636", 0.45)
    n = l.noise(3.1, 3.0, 0.5, dist=0.5)
    l.paint(l.m_("MULTIPLY", l.ramp(n, 0.60, 0.62), l.ramp(n, 0.655, 0.63)), "#7A5A2C", 0.5)   # a wet ring


def lay_shirt():
    l = pr.Layer("shirt")
    x, y, z = l.xyz(l.pc)
    for v, p in ((y, 0.075), (z, 0.075)):
        t = l.m_("FRACT", l.m_("DIVIDE", l.m_("ADD", v, 40.0), p))
        l.paint(l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", t, 0.5)), 0.12), "#4A5F6B", 0.5)
        l.paint(l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", t, 0.12)), 0.02), "#A8453A", 0.55)
    pr.stains(l, 0.3, 4.0, 0.60)


def lay_towel():
    l = pr.Layer("towel")
    s = l.xyz(l.pc)[2]                                                       # metres along the towel
    for c, w, h in ((0.07, 0.016, "#2F6272"), (0.115, 0.007, "#2F6272"), (0.79, 0.016, "#2F6272"), (0.745, 0.007, "#2F6272")):
        l.paint(l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", s, c)), w), h, 0.8)
    pr.stains(l, 0.35, 5.0, 0.60)


pr.LAYERS.update({"shirt": lay_shirt, "towel": lay_towel})


class Library(pr.Prop):
    """thing("name") opens a new shelf place; everything added after it belongs to that thing. z0: height it is baked at (dust comes from the floor)."""

    def __init__(self):
        Asset.__init__(self, NAME, seed=47)
        self.grp = self.bm.faces.layers.int.new("grp")
        self.iuv = self.bm.verts.layers.float_vector.new("iuv")
        self.things, self.o, self.g, self.tris = {}, Vector(), 0, {}
        self.keep_pc = False

    def thing(self, name, z0=1.0):
        self.g = len(self.things) + 1
        k = self.g - 1
        self.o = Vector((0, k * 1.6, z0))
        self.things[name] = (self.g, self.o.copy())
        self.density = 1.0

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None, iuv=None):
        n, vs = len(tmp.faces), list(tmp.verts)
        uvs = [iuv(v) for v in vs] if iuv else None
        k = len(vs)
        u = self.rng.uniform
        if self.keep_pc:
            self.rng.uniform = lambda p, r: 0.0 if (p, r) == (0, 50) else u(p, r)
        Asset.add(self, tmp, mat, self.o + Vector(loc), rot, smooth, pc)
        if self.keep_pc:
            del self.rng.uniform
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[-n:]:
            f[self.grp] = self.g
        if uvs:
            self.bm.verts.ensure_lookup_table()
            for v, q in zip(self.bm.verts[-k:], uvs):
                v[self.iuv] = q

    def paper(self, tile, w, loc=(0, 0, 0), rot=(0, 0, 0), curl=0.012, tape=True, n=(4, 5), density=1.5, bend=None):
        """A sheet that hangs on a wall: local x out of the wall, y to the reader's right... seen from +x the right side is +y."""
        x, y, pw, ph = TILES[tile]
        h = w * ph / pw
        t, g = bmesh.new(), []
        R = rot if isinstance(rot, Matrix) else __import__("mathutils").Euler(rot).to_matrix().to_4x4()
        uv = {}
        for j in range(n[1] + 1):
            row = []
            for i in range(n[0] + 1):
                a, b = i / n[0], j / n[1]
                e = max(abs(2 * a - 1), 0.0) ** 4 * abs(2 * b - 1) ** 4
                q = 0.002 + curl * e * (0.35 if b > 0.5 else 1.0) + 0.0025 * noise.noise(Vector((a * 3 + x, b * 4, y)))
                v = t.verts.new((max(0.001, q), (a - 0.5) * w, (b - 0.5) * h) if bend is None else bend(a, b, w, h))
                uv[v] = ((x + 1 + a * (pw - 2)) / 2048, 1 - (y + ph - 1 - b * (ph - 2)) / 2048, 0)
                row.append(v)
            g.append(row)
        fs = []
        for A, B in zip(g, g[1:]):
            for i in range(n[0]):
                f = t.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
                f.smooth = True
                fs.append(f)
        t.normal_update()
        old = self.density
        self.density = density
        self.flat_add(t, "papers", loc, R, iuv=lambda v: uv[v])
        if tape:
            for a, b in ((0, 1), (1, 1), (0, 0), (1, 0))[:4 if tape is True else tape]:
                t = bmesh.new()
                q = self.rng.uniform(0.5, 1.0) * (1 if a == b else -1)
                d = Vector((0, math.cos(q), math.sin(q)))
                s = Vector((0, -d.z, d.y))
                c = Vector((0.0065 + (curl * 0.35 if b else curl) * 0.8, (a - 0.5) * w * 0.97, (b - 0.5) * h * 0.98))
                P = [c + d * 0.024 * i + s * 0.008 * k for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                t.faces.new([t.verts.new(p) for p in P])
                self.density = 0.7
                self.flat_add(t, "tape", loc, R)
        self.density = old
        return h

    def flat_add(self, t, mat, loc, R, iuv=None):
        """An open sheet: kit.add would guess which side is out, so turn it to +x first and hold it."""
        t.normal_update()
        want = [f for f in t.faces if f.normal.dot(self.face_dir) < 0]
        if want:
            bmesh.ops.reverse_faces(t, faces=want)
        keep = bmesh.ops.recalc_face_normals
        bmesh.ops.recalc_face_normals = lambda *a, **k: None
        try:
            self.add(t, mat, loc, R, iuv=iuv)
        finally:
            bmesh.ops.recalc_face_normals = keep

    face_dir = Vector((1, 0, 0))


def patch_recalc():
    """bmesh.ops is read only on some versions: the kit gets its own switchable copy instead."""
    class Ops:
        def __getattr__(self, k):
            return getattr(bmesh.ops, k)
    ops = Ops()
    ops.recalc_face_normals = lambda t, faces: None if getattr(kit, "HOLD", False) else bmesh.ops.recalc_face_normals(t, faces=faces)

    class BM:
        ops_ = ops

        def __getattr__(self, k):
            return ops if k == "ops" else getattr(bmesh, k)
    kit.bmesh = BM()

    def flat_add(self, t, mat, loc, R, iuv=None):
        t.normal_update()
        want = [f for f in t.faces if f.normal.dot(self.face_dir) < 0]
        if want:
            bmesh.ops.reverse_faces(t, faces=want)
        kit.HOLD = True
        try:
            self.add(t, mat, loc, R, iuv=iuv)
        finally:
            kit.HOLD = False
    Library.flat_add = flat_add


patch_recalc()


# -- the things ------------------------------------------------------------------------------------------------------
def closed_cloth(a, loops, mat, pc=None, cap=False):
    t = bmesh.new()
    R = [[t.verts.new(p) for p in l] for l in loops]
    for A, B in zip(R, R[1:]):
        for k in range(len(A)):
            j = (k + 1) % len(A)
            t.faces.new((A[k], A[j], B[j], B[k])).smooth = True
    if cap:
        t.faces.new(R[0]), t.faces.new(R[-1])
    a.add(t, mat, pc=pc)


def book(a, x, y, z, w, h, d, mat, lean=0.0, flat=0.0, title=False):
    """standing with the back to +x (flat: lying, turned by that angle). w: thickness, h: height, d: depth"""
    M = Matrix.Translation((x, y, z)) @ (Matrix.Rotation(flat, 4, "Z") @ Matrix.Translation((0, 0, w / 2)) @ Matrix.Rotation(PI / 2, 4, "X") if flat else Matrix.Rotation(lean, 4, "X") @ Matrix.Translation((0, 0, h / 2)))
    for loc, s, m, bv in (((0, -w / 2 + 0.0015, 0), (d, 0.003, h), mat, 0.0), ((0, w / 2 - 0.0015, 0), (d, 0.003, h), mat, 0.0), ((d / 2 - 0.0015, 0, 0), (0.003, w, h), mat, 0.0008), ((-0.003, 0, 0), (d - 0.008, w - 0.005, h - 0.008), "pages", 0.0)):
        q = M @ Matrix.Translation(loc)
        a.box(s, q.to_translation(), m, rot=q.to_3x3().to_4x4(), bevel=bv)
    if not flat:
        for dz in (0.3, -0.32):
            q = M @ Matrix.Translation((d / 2 + 0.0002, 0, dz * h))
            a.box((0.0008, w * 0.96, 0.004), q.to_translation(), "brass_old", rot=q.to_3x3().to_4x4(), bevel=0.0)


def tin(a, x, y, z, r, h, tile=None, lid=True, turn=0.0):
    a.lathe([(0.0, 0.0), (r * 0.95, 0.0), (r, 0.002), (r, 0.006), (r * 0.975, 0.008), (r * 0.975, h - 0.008), (r, h - 0.006), (r, h - 0.001), (r * 0.94, h), (r * 0.92, h - 0.004)] + ([(0.0, h - 0.004)] if lid else [(r * 0.92, 0.006), (0.0, 0.006)]), (x, y, z), "tin", segs=12)
    if tile:
        tx, ty, tw, th = TILES[tile]
        t, seg, uv, span = bmesh.new(), 16, {}, 2 * PI
        G = [[t.verts.new((r * 0.985 * math.cos(turn + span * (i / seg - 0.5)), r * 0.985 * math.sin(turn + span * (i / seg - 0.5)), zz)) for i in range(seg + 1)] for zz in (0.010, h - 0.010)]
        for j, row in enumerate(G):
            for i, v in enumerate(row):
                uv[v] = ((tx + 1 + (tw - 2) * i / seg) / 2048, 1 - (ty + (th - 1 if j == 0 else 1)) / 2048, 0)
        for i in range(seg):
            t.faces.new((G[0][i], G[0][i + 1], G[1][i + 1], G[1][i])).smooth = True
        a.density = 1.3
        a.add(t, "papers", (x, y, z), iuv=lambda v: uv[v])
        a.density = 1.0


def library():
    a = Library()
    W = "wood_weathered"
    # -- walls: x out of the wall, y along it, z up; the origin lies on the wall
    for n, w in (("travel", 0.44), ("ball", 0.44), ("film", 0.42), ("rules", 0.27), ("rocket", 0.36), ("island", 0.34), ("news", 0.30), ("tally", 0.26), ("face", 0.21), ("letter", 0.21)):
        a.thing(n)
        a.paper(n, w, curl=0.016 if w > 0.4 else 0.010, tape=3 if n in ("ball", "news") else True, n=(4, 5) if w > 0.4 else (3, 4), density=1.45 if w > 0.4 else 1.7)
    a.thing("calendar")
    a.box((0.006, 0.262, 0.030), (0.004, 0, 0.168), "cloth_brown", bevel=0.001)
    a.paper("calendar", 0.25, tape=False, curl=0.014, density=1.7, n=(3, 5))
    a.cyl(0.003, 0.02, (0.008, 0, 0.176), "steel_rusty", rot=(0, PI / 2, 0), segs=6)
    a.thing("photos")
    for i, (n, y, z, r) in enumerate((("photo1", -0.10, 0.07, 0.06), ("photo2", 0.075, 0.085, -0.09), ("photo3", -0.085, -0.10, -0.05), ("photo4", 0.09, -0.085, 0.08))):
        a.paper(n, 0.13, (0.001 * i, y, z), rot=(r, 0, 0), curl=0.012, tape=2 if i % 2 else 1, n=(2, 3), density=1.9)
    a.thing("shelf")
    a.density = 0.85                                                          # z = 0: its top
    a.box((0.185, 0.62, 0.022), (0.094, 0, -0.011), W, bevel=0.003, warp=0.002, cuts=1)
    for y in (-0.22, 0.22):
        a.box((0.018, 0.030, 0.15), (0.010, y, -0.097), W, bevel=0.002)
        a.box((0.150, 0.028, 0.018), (0.094, y, -0.031), W, bevel=0.0)
        a.box((0.17, 0.024, 0.016), (0.078, y, -0.092), W, rot=(0, -0.76, 0), bevel=0.002)
        a.bolt((0.020, y, -0.150), "steel_rusty", normal=(1, 0, 0), r=0.006)
    a.thing("line")                                                           # clothes line, 2.0 m, z = 0 at its ends
    for y in (-1.0, 1.0):
        a.tube([(0.0, y, 0), (0.150, y, 0), (0.165, y, 0.006), (0.170, y, 0.022), (0.160, y, 0.034), (0.146, y, 0.030)], 0.0045, "steel_rusty", segs=6)
        a.cyl(0.018, 0.004, (0.002, y, 0), "steel_rusty", rot=(0, PI / 2, 0), segs=10)
        a.lathe([(0.0, -0.012), (0.009, -0.006), (0.009, 0.006), (0.0, 0.012)], (0.168, y * 0.992, 0.012), "rope", segs=6)
    a.tube([(0.168, y, 0.010 - 0.050 * (1 - y * y)) for y in [k / 6 - 1 for k in range(13)]], 0.0035, "rope", segs=5)

    # -- washing: hangs from z = 0 (the line), x across it
    a.thing("shirt", 1.4)
    cl = lambda y, z: 0.012 * math.sin(y * 26 + 2.0 + z * 4) * min(1.0, -z * 4) + 0.010 * noise.noise(Vector((y * 7, z * 4, 3)))
    loops = []
    for z, hw, th in ((-0.70, 0.235, 0.034), (-0.62, 0.232, 0.036), (-0.48, 0.226, 0.036), (-0.34, 0.220, 0.034), (-0.22, 0.216, 0.032), (-0.13, 0.214, 0.030), (-0.06, 0.206, 0.024), (-0.022, 0.170, 0.014), (0.004, 0.105, 0.007)):
        ring = []
        for k in range(20):
            q = 2 * PI * k / 20
            y = hw * math.copysign(abs(math.cos(q)) ** 0.75, math.cos(q))
            ring.append((th * math.sin(q) + cl(y, z), y, z + (0.012 * math.sin(y * 21) if z == -0.70 else 0) - (0.022 * (1 - (y / 0.08) ** 2) if abs(y) < 0.08 and z > -0.03 else 0)))
        loops.append(ring)
    a.keep_pc = True
    closed_cloth(a, loops, "shirt", pc=lambda v: (v.co.x, v.co.y, v.co.z), cap=True)
    for s in (-1, 1):
        L = []
        for t, w in ((0.0, 0.082), (0.25, 0.078), (0.5, 0.072), (0.75, 0.066), (1.0, 0.064)):
            c = Vector((0.006, s * (0.178 + 0.105 * t), -0.055 - 0.235 * t))
            d = Vector((0, s * 0.91, -0.41 + 0)) if t < 0.2 else Vector((0, 0.93, 0.36 * s))
            d = Vector((0, 0.92, 0.39 * s))
            L.append([tuple(c + d * (w * math.cos(2 * PI * k / 10)) + Vector((0.017 * math.sin(2 * PI * k / 10) + 0.006 * math.sin(k * 1.9 + t * 7), 0, 0))) for k in range(10)])
        closed_cloth(a, L, "shirt", pc=lambda v: (v.co.x, v.co.y, v.co.z), cap=True)
    a.keep_pc = False
    a.box((0.004, 0.030, 0.62), (0.038, 0.0, -0.36), "shirt", bevel=0.001, warp=0.004, cuts=4)
    for k in range(5):
        a.cyl(0.0055, 0.003, (0.041, 0.0, -0.10 - 0.125 * k), "plastic_white", rot=(0, PI / 2, 0), segs=8)
    a.box((0.005, 0.090, 0.100), (0.036, 0.105, -0.20), "shirt", rot=(0.02, 0.03, 0), bevel=0.001)
    for s in (-1, 1):
        a.box((0.004, 0.075, 0.030), (0.020, s * 0.036, -0.020), "shirt", rot=(s * 0.55, 0.25, 0), bevel=0.001)
        a.box((0.022, 0.011, 0.062), (0.004, s * 0.125, 0.008), "wood_pale", rot=(0.05 * s, 0, 0), bevel=0.002)
    a.thing("towel", 1.4)
    path = [(0.012, -0.52), (0.013, -0.42), (0.011, -0.30), (0.010, -0.18), (0.009, -0.07), (0.006, 0.002), (0.0, 0.006), (-0.006, 0.002), (-0.009, -0.07), (-0.010, -0.17), (-0.012, -0.30)]
    run, s = [0.0], 0.0
    for p, q in zip(path, path[1:]):
        s += math.dist(p, q)
        run.append(s)
    t, G, along = bmesh.new(), {}, {}
    ny = 9
    for side in (0, 1):
        for i, (x, z) in enumerate(path):
            nxt, prv = path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)]
            d = Vector((nxt[0] - prv[0], 0, nxt[1] - prv[1])).normalized()
            nrm = Vector((d.z, 0, -d.x))
            for j in range(ny + 1):
                y = (j / ny - 0.5) * 0.40
                w = 0.012 * math.sin(y * 34 + 1) * min(1.0, abs(z) * 5) * (1 if x > 0 else -0.8)
                p = Vector((x + w, y * (1 - 0.05 * min(1, abs(z) * 3)), z + (0.010 * math.sin(y * 13) if i in (0, len(path) - 1) else 0))) + nrm * (0.0035 if side else -0.0035)
                G[side, i, j] = v = t.verts.new(p)
                along[v] = (0.0, y, run[i])
    m = len(path) - 1
    for side in (0, 1):
        for i in range(m):
            for j in range(ny):
                t.faces.new((G[side, i, j], G[side, i + 1, j], G[side, i + 1, j + 1], G[side, i, j + 1])).smooth = True
    for i in range(m):
        for j in (0, ny):
            t.faces.new((G[0, i, j], G[0, i + 1, j], G[1, i + 1, j], G[1, i, j]))
    for j in range(ny):
        for i in (0, m):
            t.faces.new((G[0, i, j], G[0, i, j + 1], G[1, i, j + 1], G[1, i, j]))
    a.keep_pc = True
    a.add(t, "towel", pc=lambda v: along[v])
    a.keep_pc = False
    for y in (-0.15, 0.16):
        a.box((0.024, 0.011, 0.062), (0.0, y, 0.006), "wood_pale", rot=(0.06, 0, 0), bevel=0.002)

    # -- on the floor: x to the front, z = 0 the floor
    a.thing("locker", 0.0)
    a.density = 0.8
    D, Wd, H = 0.36, 0.76, 0.38
    a.box((D, Wd, H - 0.10), (0, 0, 0.03 + (H - 0.10) / 2), "army", bevel=0.004)
    a.box((D + 0.012, Wd + 0.012, 0.085), (0, 0, H - 0.0375), "army", bevel=0.007, segs=2)
    for y in (-0.30, 0.30):
        a.box((D - 0.04, 0.05, 0.03), (0, y, 0.015), W, bevel=0.003)
        a.box((0.003, 0.034, 0.27), (D / 2 + 0.001, y * 0.78, 0.166), "steel_rusty", bevel=0.0)
        a.box((D + 0.016, 0.034, 0.003), (0, y * 0.78, H + 0.006), "steel_rusty", bevel=0.0)
        a.box((0.003, 0.034, 0.080), (D / 2 + 0.0075, y * 0.78, H - 0.036), "steel_rusty", bevel=0.0)
        for z in (0.08, 0.25):
            a.bolt((D / 2 + 0.002, y * 0.78, z), "steel_dark", normal=(1, 0, 0), r=0.006)
    for y in (-1, 1):
        for x in (-1, 1):
            a.box((0.045, 0.045, 0.045), (x * (D / 2 - 0.014), y * (Wd / 2 - 0.014), H - 0.014), "brass_old", bevel=0.007)
        a.tube([(-0.055, y * (Wd / 2 + 0.002), 0.245), (-0.05, y * (Wd / 2 + 0.022), 0.225), (0, y * (Wd / 2 + 0.030), 0.205), (0.05, y * (Wd / 2 + 0.022), 0.225), (0.055, y * (Wd / 2 + 0.002), 0.245)], 0.007, "rope", segs=6, smooth_path=2)
    a.box((0.005, 0.045, 0.090), (D / 2 + 0.009, 0, H - 0.075), "steel", bevel=0.0012)
    a.box((0.018, 0.040, 0.034), (D / 2 + 0.018, 0, H - 0.135), "brass_old", bevel=0.004, segs=2)
    a.tube([(D / 2 + 0.018, -0.012, H - 0.120), (D / 2 + 0.018, -0.012, H - 0.098), (D / 2 + 0.018, 0.012, H - 0.098), (D / 2 + 0.018, 0.012, H - 0.120)], 0.0035, "steel", segs=6, smooth_path=2)
    a.thing("crate", 0.0)
    a.density = 0.7
    S, H = 0.42, 0.40
    for i in range(3):
        for s in (-1, 1):
            z = 0.062 + i * 0.138
            a.box((0.016, S, 0.112), (s * (S / 2 - 0.008), 0, z), W, bevel=0.003)
            a.box((S - 0.034, 0.016, 0.112), (0, s * (S / 2 - 0.010), z), W, bevel=0.003)
    for x in (-1, 1):
        for y in (-1, 1):
            a.box((0.034, 0.034, H - 0.022), (x * (S / 2 - 0.034), y * (S / 2 - 0.036), (H - 0.022) / 2), W, bevel=0.0)
            for i in (0, 2):
                a.bolt((x * (S / 2), y * (S / 2 - 0.036), 0.062 + i * 0.138), "steel_rusty", normal=(x, 0, 0), r=0.005)
    for i in range(4):
        a.box((0.100, S + 0.012, 0.018), (-S / 2 + 0.052 + i * 0.1055, 0, H - 0.009), W, bevel=0.003, warp=0.0015, cuts=1)
    a.thing("slippers", 0.0)
    for y, x, q in ((-0.065, 0.0, 0.12), (0.070, 0.045, -0.35)):
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(q, 4, "Z")
        for z0, z1, g, mt in ((0.002, 0.016, 0.0, "rubber"), (0.016, 0.022, 0.004, "plastic_blue")):
            sole = []
            for z, k in ((z0, g), (z1 - 0.002, g), (z1, g + 0.003))[0 if g == 0 else 1:]:
                sole.append([tuple(M @ Vector((0.133 * math.cos(2 * PI * i / 14) * (1 - k * 8), (0.044 + 0.008 * math.cos(2 * PI * i / 14)) * math.sin(2 * PI * i / 14) * (1 - k * 14), z))) for i in range(14)])
            a.loft(sole, mt)
        t, R = bmesh.new(), []
        for th in (0.0, 0.004):
            R.append([[t.verts.new(M @ Vector((x2 + 0.004 * math.cos(p), -(0.049 + 0.004 * (x2 > 0.05) - th) * math.cos(p), 0.012 + (hh - th) * math.sin(p)))) for p in [PI * i / 6 for i in range(7)]] for x2, hh in ((0.015, 0.050), (0.050, 0.046), (0.092, 0.032))])
        for g, G2 in enumerate(R):
            for A, B in zip(G2, G2[1:]):
                for i in range(6):
                    t.faces.new((A[i], A[i + 1], B[i + 1], B[i])).smooth = True
        for e in (0, 2):
            for i in range(6):
                t.faces.new((R[0][e][i], R[0][e][i + 1], R[1][e][i + 1], R[1][e][i]))
        a.add(t, "plastic_blue")
    a.thing("saz", 0.0)                                                       # leans back against a wall at x = 0
    M = Matrix.Translation((0.235, 0, 0.012)) @ Matrix.Rotation(-0.185, 4, "Y") @ Matrix.Rotation(0.05, 4, "X")
    body = []
    for z, w, dp in ((0.0, 0.018, 0.012), (0.02, 0.070, 0.050), (0.07, 0.112, 0.090), (0.14, 0.124, 0.104), (0.22, 0.104, 0.088), (0.30, 0.066, 0.060), (0.37, 0.034, 0.038), (0.42, 0.018, 0.026)):
        body.append([tuple(M @ Vector((0.0 if k in (0, 8) else -dp * math.sin(PI * k / 8), w * math.cos(PI * k / 8), z))) for k in range(9)] + [tuple(M @ Vector((0.003, -w * 0.6 + 0.6 * w * k, z))) for k in range(3)])
    a.loft(body, "saz_wood")
    fr = M.to_3x3().to_4x4()
    top = [[tuple(M @ Vector((0.003 + dx, w * math.cos(2 * PI * k / 20) * 0.94, 0.145 + h2 * math.sin(2 * PI * k / 20)))) for k in range(20)] for dx, w, h2 in ((-0.002, 0.108, 0.118), (0.003, 0.108, 0.118))]
    a.loft([l[:20] for l in top], "wood_pale", smooth=False)
    a.box((0.022, 0.026, 0.60), M @ Vector((0.002, 0, 0.70)), "saz_wood", rot=fr, bevel=0.004, segs=2)
    a.box((0.020, 0.030, 0.13), M @ Vector((-0.008, 0, 1.055)), "saz_wood", rot=fr @ Matrix.Rotation(-0.18, 4, "Y"), bevel=0.004)
    for i in range(3):
        for s in (-1, 1):
            q = M @ Vector((-0.006 - 0.006 * i, s * 0.028, 1.015 + 0.035 * i + 0.012 * s))
            a.cyl(0.0035, 0.036, q, "wood_pale", rot=fr @ Matrix.Rotation(PI / 2, 4, "X"), segs=6)
            a.sphere(0.008, M @ Vector((-0.006 - 0.006 * i, s * 0.048, 1.015 + 0.035 * i + 0.012 * s)), "chess_black", scale=(0.6, 1, 1), u=6, v=4)
    for i in range(10):
        a.tube([M @ Vector((0.0135, -0.0132, 0.50 + 0.048 * i)), M @ Vector((0.0142, 0.0132, 0.50 + 0.048 * i))], 0.0011, "rope", segs=3)
    for y in (-0.007, 0.0, 0.007):
        a.tube([M @ Vector((0.006, y, 0.05)), M @ Vector((0.018, y, 0.10)), M @ Vector((0.0165, y, 1.0))], 0.0008, "steel", segs=3)
    a.box((0.012, 0.050, 0.006), M @ Vector((0.012, 0, 0.10)), "saz_wood", rot=fr, bevel=0.001)
    a.thing("dumbbell", 0.0)
    a.cyl(0.013, 0.62, (0, 0, 0.082), "wood_pale", rot=(PI / 2, 0, 0), segs=10)
    for s in (-1, 1):
        q = (PI / 2, 0, 0)
        a.lathe([(0.0, -0.075), (0.078, -0.075), (0.081, -0.072), (0.081, -0.068), (0.078, -0.064), (0.078, 0.064), (0.081, 0.068), (0.081, 0.072), (0.074, 0.075), (0.072, 0.068), (0.0, 0.066)], (0, s * 0.245, 0.082), "tin", rot=(PI / 2 * s, 0, 0), segs=16)
        a.cyl(0.070, 0.012, (0, s * 0.245 - s * 0.066, 0.082), "concrete", rot=q, segs=14)
    a.thing("mop", 0.0)
    a.density = 0.8                                                       # stands in a corner, wall behind it at x = 0
    a.lathe([(0.0, 0.010), (0.105, 0.010), (0.110, 0.0), (0.118, 0.0), (0.146, 0.262), (0.153, 0.264), (0.155, 0.274), (0.147, 0.276), (0.142, 0.262), (0.128, 0.150), (0.0, 0.150)], (0.21, 0, 0), "paint_blue", segs=24)
    a.lathe([(0.0, 0.0), (0.129, 0.0)], (0.21, 0, 0.158), "dirty_water", segs=20)
    a.tube([(0.21, -0.150, 0.250), (0.24, -0.158, 0.21), (0.30, -0.10, 0.165), (0.325, 0.0, 0.150), (0.30, 0.10, 0.165), (0.24, 0.158, 0.21), (0.21, 0.150, 0.250)], 0.0035, "steel_rusty", segs=6, smooth_path=2)
    M = Matrix.Translation((0.245, 0.02, 0.165)) @ Matrix.Rotation(-0.165, 4, "Y") @ Matrix.Rotation(0.10, 4, "X")
    a.tube([M @ Vector((0, 0, 0.0)), M @ Vector((0, 0, 0.6)), M @ Vector((0, 0, 1.22))], 0.0115, "wood_pale", segs=9)
    a.lathe([(0.0, 0.05), (0.020, 0.045), (0.030, 0.02), (0.032, -0.01), (0.0, -0.012)], M @ Vector((0, 0, 0.055)), "steel_rusty", rot=M.to_3x3().to_4x4(), segs=10)
    for k in range(16):
        q, r = k * 2 * PI / 16, a.rng.uniform(0.055, 0.105)
        c, s = math.cos(q), math.sin(q)
        a.tube([(0.245 + 0.018 * c, 0.02 + 0.018 * s, 0.205), (0.24 + r * 0.7 * c, 0.02 + r * 0.7 * s, 0.200), (0.225 + r * c, 0.015 + r * s, 0.168)], 0.009, "mop_yarn", segs=5, smooth_path=2)

    # -- on a shelf or a crate: z = 0 the board, x to the front
    a.thing("books")
    y = -0.115
    for w, h, m, lean in ((0.030, 0.185, "cloth_red", 0), (0.022, 0.170, "cloth_blue", 0), (0.040, 0.200, "cloth_brown", 0), (0.026, 0.180, "cloth_green", 0), (0.024, 0.172, "cloth_red", 0.0), (0.030, 0.190, "cloth_blue", 0.21)):
        book(a, 0.0, y + w / 2 + (0.012 if lean else 0), 0.0, w, h, 0.125, m, lean=-lean * 0)if not lean else book(a, 0.0, y + w / 2 + 0.040, 0.004, w, h, 0.125, m, lean=lean)
        y += w + 0.001
    a.thing("bookpile")
    z = 0.0
    for w, h, m, q in ((0.040, 0.21, "cloth_brown", 1.62), (0.028, 0.19, "cloth_green", 1.45), (0.024, 0.18, "cloth_red", 1.86)):
        book(a, 0, 0, z, w, h, 0.135, m, flat=q)
        z += w + 0.0005
    q = Matrix.Rotation(1.86, 4, "Z")
    a.face_dir = Vector((0, 0, 1))
    a.paper("book", 0.118, (0, 0, z - 0.001), rot=q, tape=False, n=(2, 2), density=1.6, bend=lambda u, v, w, h: ((u - 0.5) * w * 1.02, (v - 0.5) * h, 0.002))
    a.face_dir = Vector((1, 0, 0))
    a.thing("tins")
    tin(a, 0.0, -0.095, 0.0, 0.038, 0.105, "label1")
    tin(a, -0.01, 0.0, 0.0, 0.040, 0.112, "label3", turn=0.25)
    tin(a, 0.012, 0.090, 0.0, 0.043, 0.052, "label2", turn=-0.2)
    tin(a, 0.006, 0.094, 0.0525, 0.043, 0.052, "label2", turn=0.35)
    a.thing("opentin")                                                        # spoons and a pencil in an old tin
    tin(a, 0, 0, 0, 0.037, 0.095, "label1", lid=False, turn=2.0)
    for x1, y1, x2, y2, m in ((0.01, -0.02, -0.020, 0.032, "steel"), (-0.015, 0.0, 0.024, -0.034, "steel"), (0.0, 0.02, 0.028, 0.030, "paint_yellow")):
        a.tube([(x1, y1, 0.010), (x2, y2, 0.125), (x2 * 1.2, y2 * 1.2, 0.150)], 0.0033, m, segs=6)
        if m == "steel":
            a.sphere(0.015, (x2 * 1.28, y2 * 1.28, 0.168), m, scale=(0.35, 0.8, 1.25), rot=(0.2, 0.1, math.atan2(y2, x2)), u=8, v=6)
    a.thing("jar")
    a.lathe([(0.0, 0.0), (0.036, 0.0), (0.040, 0.004), (0.040, 0.085), (0.034, 0.096), (0.034, 0.100), (0.0, 0.100)], (0, 0, 0), "glassy", segs=16)
    a.lathe([(0.037, 0.098), (0.038, 0.100), (0.038, 0.113), (0.035, 0.116), (0.0, 0.116)], (0, 0, 0), "paint_red", segs=16)
    a.thing("clock")
    q = Matrix.Rotation(PI / 2, 4, "Y")
    a.lathe([(0.0, -0.028), (0.044, -0.028), (0.050, -0.022), (0.050, 0.020), (0.053, 0.024), (0.050, 0.028), (0.045, 0.0265)], (0, 0, 0.064), "paint_green", rot=q, segs=20)
    tx, ty, tw, th = TILES["clock"]
    t = bmesh.new()
    vs = [t.verts.new((0.0245, 0.0465 * math.cos(k * PI / 8), 0.0465 * math.sin(k * PI / 8))) for k in range(16)]
    t.faces.new(vs)
    a.density = 1.8
    a.flat_add(t, "papers", (0, 0, 0.064), Matrix.Identity(4), iuv=lambda v: ((tx + 100 + v.co.y / 0.0465 * 96) / 2048, 1 - (ty + 100 - v.co.z / 0.0465 * 96) / 2048, 0))
    a.density = 1.0
    for s in (-1, 1):
        a.tube([(0.0, s * 0.026, 0.024), (0.0, s * 0.040, 0.004)], 0.004, "brass_old", segs=6)
        a.sphere(0.021, (0.0, s * 0.026, 0.119), "brass_old", scale=(1, 1, 0.75), rot=(-s * 0.4, 0, 0), u=10, v=6)
    a.tube([(0, -0.022, 0.13), (0, -0.016, 0.150), (0, 0.016, 0.150), (0, 0.022, 0.13)], 0.003, "brass_old", segs=5, smooth_path=2)
    a.thing("radio")                                                          # a set in pieces: chassis with valves, speaker, wires, screwdriver
    a.box((0.135, 0.230, 0.030), (0, -0.05, 0.017), "tin", bevel=0.002)
    for x, y, r, h in ((-0.030, -0.120, 0.016, 0.075), (-0.030, -0.070, 0.014, 0.062), (0.030, -0.095, 0.011, 0.050)):
        a.lathe([(r * 0.95, 0.0), (r * 0.95, 0.010), (0.0, 0.010)], (x, y, 0.032), "leather_black", segs=10)
        a.lathe([(r * 0.85, 0.010), (r, 0.020), (r, h * 0.75), (r * 0.6, h * 0.94), (0.004, h), (0.0, h * 1.06)], (x, y, 0.032), "glassy", segs=10)
        a.cyl(r * 0.45, h * 0.45, (x, y, 0.032 + h * 0.42), "steel_dark", segs=6)
    a.box((0.050, 0.055, 0.050), (-0.022, 0.005, 0.057), "steel_dark", bevel=0.003)
    a.box((0.034, 0.057, 0.034), (-0.022, 0.005, 0.057), "copper", bevel=0.004)
    a.lathe([(0.013, 0.0), (0.018, 0.002), (0.018, 0.045), (0.013, 0.047), (0.0, 0.047)], (0.033, 0.020, 0.032), "copper", segs=12)
    for i, (y, m) in enumerate(((-0.055, "paint_red"), (-0.040, "paint_yellow"), (-0.025, "brass_old"))):
        a.cyl(0.0045, 0.022, (0.045, y, 0.0375), m, rot=(0, PI / 2, 0.3 * i), segs=6)
    for p, m in (([(0.05, 0.03, 0.034), (0.09, 0.05, 0.040), (0.075, 0.09, 0.006), (0.045, 0.115, 0.030)], "paint_red"), ([(-0.03, -0.15, 0.034), (0.02, -0.18, 0.05), (0.085, -0.17, 0.004), (0.080, -0.09, 0.003)], "paint_blue"), ([(-0.022, 0.03, 0.08), (0.0, 0.06, 0.085), (0.0, 0.10, 0.045)], "rope")):
        a.tube(p, 0.0018, m, segs=4, smooth_path=3)
    a.lathe([(0.018, -0.024), (0.026, -0.022), (0.026, 0.0), (0.060, 0.026), (0.066, 0.027), (0.066, 0.030), (0.058, 0.029), (0.020, 0.006), (0.012, 0.012), (0.0, 0.014)], (0.0, 0.150, 0.066), "cloth_brown", rot=(0, PI / 2 - 0.35, 0), segs=18)
    a.cyl(0.010, 0.075, (0.085, 0.03, 0.0105), "paint_red", rot=(PI / 2, 0, 0.7), segs=8, bevel=0.002)
    a.cyl(0.003, 0.085, (0.085 + 0.052, 0.03 - 0.0615, 0.0105), "steel", rot=(PI / 2, 0, 0.7), segs=6)
    a.thing("chess")
    a.box((0.330, 0.330, 0.018), (0, 0, 0.009), "wood_dark", bevel=0.003)
    a.face_dir = Vector((0, 0, 1))
    a.paper("chess", 0.322, (0, 0, 0.0185), rot=(0, 0, 0), tape=False, n=(1, 1), density=1.2, bend=lambda u, v, w, h: ((u - 0.5) * w, (v - 0.5) * h, 0))
    a.face_dir = Vector((1, 0, 0))
    q = 0.322 / 400 * 45
    pawn = [(0.0, 0.0), (0.0115, 0.0), (0.011, 0.005), (0.006, 0.010), (0.0045, 0.022), (0.0085, 0.026), (0.0085, 0.032), (0.0, 0.037)]
    king = [(0.0, 0.0), (0.0135, 0.0), (0.013, 0.006), (0.007, 0.012), (0.0055, 0.040), (0.010, 0.045), (0.0115, 0.058), (0.004, 0.064), (0.004, 0.070), (0.0, 0.072)]
    rook = [(0.0, 0.0), (0.0130, 0.0), (0.012, 0.006), (0.0085, 0.012), (0.0080, 0.032), (0.0115, 0.035), (0.0115, 0.045), (0.0, 0.043)]
    for i, j, p, m in ((0, 1, pawn, 0), (1, 1, pawn, 0), (3, 3, pawn, 0), (5, 1, pawn, 0), (6, 2, pawn, 0), (0, 0, rook, 0), (4, 0, king, 0), (5, 3, rook, 0), (1, 6, pawn, 1), (2, 5, pawn, 1), (4, 4, pawn, 1), (6, 6, pawn, 1), (7, 6, pawn, 1), (4, 7, king, 1), (7, 7, rook, 1), (2, 7, king, 1)):
        a.lathe(p, ((i - 3.5) * q, (j - 3.5) * q, 0.0188), "chess_black" if m else "chess_white", segs=6)
    a.lathe(rook, (0.1, 0.185, 0.0115), "chess_white", rot=(PI / 2, 0, 0.8), segs=8)
    a.thing("cards")
    a.face_dir = Vector((0, 0, 1))
    for i, (n, x, y, r) in enumerate((("card1", 0.045, -0.075, 0.30), ("card2", 0.055, -0.030, 0.10), ("card3", 0.052, 0.020, -0.08), ("card4", 0.038, 0.070, -0.30), ("cardb", -0.075, 0.095, 0.5), ("cardb", -0.090, -0.050, -0.2))):
        a.paper(n, 0.064, (x, y, 0.0008 + 0.0009 * i), rot=Matrix.Rotation(PI / 2 + r, 4, "Z"), tape=False, n=(1, 1), density=1.6, bend=lambda u, v, w, h: ((u - 0.5) * w, (v - 0.5) * h, 0.0))
    a.box((0.090, 0.062, 0.016), (-0.082, 0.020, 0.008), "pages", rot=(0, 0, 0.1), bevel=0.0008)
    a.paper("cardb", 0.062, (-0.082, 0.020, 0.0164), rot=Matrix.Rotation(PI / 2 + 0.1, 4, "Z"), tape=False, n=(1, 1), density=1.6, bend=lambda u, v, w, h: ((u - 0.5) * w, (v - 0.5) * h, 0.0))
    a.face_dir = Vector((1, 0, 0))
    a.thing("tea")                                                            # two-storey teapot and a glass
    a.lathe([(0.0, 0.0), (0.058, 0.0), (0.066, 0.006), (0.070, 0.045), (0.060, 0.085), (0.046, 0.098), (0.046, 0.102), (0.0, 0.102)], (0, -0.06, 0), "enamel_blue", segs=20)
    a.lathe([(0.034, 0.0), (0.044, 0.006), (0.046, 0.034), (0.036, 0.058), (0.026, 0.066), (0.0, 0.074)], (0, -0.06, 0.100), "enamel_blue", segs=18)
    a.lathe([(0.0, -0.002), (0.005, 0.0), (0.009, 0.010), (0.0, 0.018)], (0, -0.06, 0.173), "leather_black", segs=8)
    a.tube([(0.060, -0.06, 0.030), (0.092, -0.06, 0.055), (0.108, -0.06, 0.092)], 0.009, "enamel_blue", segs=8, smooth_path=2)
    a.tube([(0.040, -0.06, 0.120), (0.062, -0.06, 0.134), (0.074, -0.06, 0.158)], 0.006, "enamel_blue", segs=7, smooth_path=2)
    a.tube([(-0.058, -0.06, 0.080), (-0.100, -0.06, 0.082), (-0.104, -0.06, 0.040), (-0.070, -0.06, 0.022)], 0.0055, "leather_black", segs=6, smooth_path=2)
    a.tube([(-0.038, -0.06, 0.150), (-0.072, -0.06, 0.150), (-0.072, -0.06, 0.118), (-0.044, -0.06, 0.112)], 0.0045, "leather_black", segs=6, smooth_path=2)
    a.lathe([(0.0, 0.002), (0.026, 0.0), (0.046, 0.008), (0.045, 0.010), (0.026, 0.004), (0.0, 0.004)], (0.055, 0.085, 0), "enamel_cup", segs=16)
    a.lathe([(0.0, 0.0), (0.020, 0.0), (0.024, 0.008), (0.0235, 0.022), (0.017, 0.040), (0.0195, 0.056), (0.0, 0.056)], (0.055, 0.085, 0.005), "tea", segs=14)
    a.lathe([(0.0193, 0.054), (0.025, 0.074), (0.0235, 0.074), (0.018, 0.0565)], (0.055, 0.085, 0.005), "glassy", segs=14)
    a.thing("plant")
    tin(a, 0, 0, 0, 0.062, 0.120, "label1", lid=False, turn=0.4)
    a.lathe([(0.057, 0.0), (0.03, 0.006), (0.0, 0.010)], (0, 0, 0.098), "soil", segs=12)
    t = bmesh.new()
    for s in range(6):
        q, r, h = s * 1.047 + 0.3, a.rng.uniform(0.035, 0.085), a.rng.uniform(0.15, 0.26)
        c, sn = math.cos(q), math.sin(q)
        P = [Vector((0.012 * c, 0.012 * sn, 0.100)), Vector((r * 0.6 * c, r * 0.6 * sn, 0.100 + h * 0.6)), Vector((r * c, r * sn, 0.100 + h))]
        a.tube(P, 0.0028, "leaf", segs=4, smooth_path=2)
        for k in range(8):
            f = 0.35 + 0.65 * k / 7
            base = P[0].lerp(P[1], f / 0.6) if f < 0.6 else P[1].lerp(P[2], (f - 0.6) / 0.4)
            g = q + k * 2.4
            d = Vector((math.cos(g), math.sin(g), a.rng.uniform(-0.1, 0.5))).normalized()
            w = d.cross(Vector((0, 0, 1))).normalized()
            l = a.rng.uniform(0.045, 0.072) * (1.1 - 0.35 * f)
            mid = base + d * l * 0.5
            up = Vector((0, 0, 0.006))
            for off in (0.0, -0.0008):
                o = Vector((0, 0, off))
                v = [t.verts.new(p + o) for p in (base, mid + w * l * 0.34 + up, base + d * l - Vector((0, 0, 0.012)), mid - w * l * 0.34 + up, mid)]
                fs = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
                for x in fs:
                    f2 = t.faces.new([v[i] for i in (x if off == 0 else x[::-1])])
                    f2.smooth = True
    t.normal_update()
    kit.HOLD = True
    a.add(t, "leaf")
    kit.HOLD = False
    return a


# -- where things stand ----------------------------------------------------------------------------------------------
def wall_l(n, v, z, roll=0.0, off=0.0):                                      # wall with the sink and the bed's head
    return ("L", n, v, z, roll, off)


def wall_h(n, v, z, roll=0.0, off=0.0):                                      # wall on the other side
    return ("H", n, v, z, roll, off)


def wall_o(n, u, z, roll=0.0, off=0.0):                                      # outer wall
    return ("O", n, u, z, roll, off)


def at(n, u, v, z=0.0, yaw=0.0):                                             # yaw 0 looks to the corridor
    return ("F", n, u, v, z, yaw)


def shelf(v, z, *things):                                                    # on the wall above the pillow; things: (name, metres along the shelf, turn)
    return [wall_l("shelf", v, z)] + [("L", n, v + d, z, 0.0, 0.095, t) for n, d, t in things]


def line(v, *things):
    return [wall_h("line", v, 2.08)] + [("H", n, v + d, 2.08 + 0.010 - 0.050 * (1 - d * d), 0.0, 0.168) for n, d in things]


CR = 0.40                                                                    # crate top
CELLS = {
    1: shelf(4.35, 1.50, ("radio", -0.12, 0), ("jar", 0.22, 0)) + [wall_o("travel", 1.86, 1.70, 0.02), wall_l("calendar", 3.52, 1.62), wall_h("news", 2.25, 1.55, -0.04), wall_h("island", 2.72, 1.62, 0.03),
        wall_h("photos", 3.35, 1.55), at("locker", 3.70, 2.75, 0, "in"), at("bookpile", 3.70, 2.55, 0.395, "in"), at("slippers", 1.25, 4.10, 0, 0.2)],
    2: shelf(4.35, 1.50, ("tins", -0.12, 0), ("clock", 0.17, 0.15)) + line(3.0, ("shirt", -0.35), ("towel", 0.42)) + [wall_o("ball", 1.95, 1.72, -0.02), wall_o("rules", 3.25, 1.83), wall_l("face", 3.50, 1.60, 0.04),
        at("crate", 1.55, 2.00, 0, 0.08), at("chess", 1.55, 2.00, CR, 0.2), at("slippers", 0.75, 4.12, 0, -0.5)],
    3: shelf(4.40, 1.50, ("books", -0.10, 0)) + [wall_o("film", 1.85, 1.70, 0.015), wall_o("letter", 3.20, 1.76, -0.05), wall_h("photos", 2.30, 1.60, 0.02), wall_h("tally", 2.95, 1.58, 0.03), at("saz", 0.10, 3.55, 0, "L"),
        at("locker", 3.70, 2.65, 0, "in"), at("tea", 3.70, 2.65, 0.395, "in"), at("slippers", 1.45, 4.12, 0, 0.1)],
    4: shelf(4.35, 1.50, ("plant", 0.17, 0), ("opentin", -0.12, 0)) + line(3.05, ("towel", -0.45), ("shirt", 0.30)) + [wall_o("rocket", 1.75, 1.72, -0.03), wall_o("photos", 2.28, 1.66, 0.03), wall_o("face", 3.20, 1.80, 0.02),
        wall_l("rules", 3.50, 1.62, 0.01), at("crate", 1.60, 2.00, 0, -0.10), at("cards", 1.60, 2.00, CR, 0.1), at("slippers", 0.85, 4.12, 0, 0.4)],
    5: shelf(4.35, 1.50, ("plant", -0.18, 1.0), ("bookpile", 0.10, 0)) + [wall_o("ball", 1.80, 1.70, 0.025), wall_l("calendar", 3.52, 1.62), wall_h("tally", 2.35, 1.60, -0.04), wall_h("rocket", 2.95, 1.62, 0.02),
        at("locker", 3.70, 2.70, 0, "in"), at("radio", 3.70, 2.75, 0.395, "in"), at("slippers", 1.35, 4.12, 0, -0.2)],
    6: shelf(4.35, 1.50, ("tins", 0.12, 0)) + line(3.0, ("towel", -0.30), ("towel", 0.30)) + [wall_o("travel", 1.95, 1.71, -0.02), wall_o("news", 3.22, 1.85, 0.03), wall_l("letter", 3.50, 1.58, -0.04),
        at("crate", 1.50, 2.00, 0, 0.05), at("tea", 1.50, 2.00, CR, 0.4), at("dumbbell", 2.15, 1.86, 0, 1.45)],
    7: shelf(4.40, 1.50, ("books", 0.10, 0), ("clock", -0.17, 0.2)) + [wall_o("film", 1.90, 1.70, -0.02), wall_o("island", 3.20, 1.78, -0.03), wall_h("news", 2.20, 1.62, 0.03), wall_h("face", 2.60, 1.55, -0.05), wall_h("photos", 3.05, 1.60), wall_l("rules", 3.50, 1.60),
        at("locker", 3.70, 2.65, 0, "in"), at("cards", 3.70, 2.60, 0.395, "in"), at("plant", 0.36, 2.02, CR, 0.7), at("crate", 0.36, 2.02, 0, 0.0), at("slippers", 1.05, 4.12, 0, 0.3)],
    8: shelf(4.35, 1.50, ("jar", -0.22, 0), ("books", 0.06, 0)) + line(3.0, ("shirt", 0.0)) + [wall_o("travel", 1.86, 1.70, 0.02), wall_o("rocket", 3.24, 1.79, 0.03), wall_l("letter", 3.48, 1.62, 0.05), at("saz", 0.10, 3.72, 0, "L"),
        at("crate", 1.55, 2.00, 0, 0.12), at("chess", 1.55, 2.00, CR, -0.3), at("slippers", 1.40, 4.12, 0, -0.3)],
}
FREE = [("mop", (-8.56, -1.18, 0.016), 0.0)]                                    # end of the corridor
FLOOR = 0.016                                                                # top of the floor tiles
SOLID = {"locker": (0.38, 0.78, 0.40), "crate": (0.42, 0.42, 0.40)}


def places():
    out = [(n, Matrix.Translation(p) @ Matrix.Rotation(q, 4, "Z")) for n, p, q in FREE]
    for c, items in CELLS.items():
        x0, s = (-8.4, -4.4, -0.4, 3.6)[(c - 1) % 4], 1 if c <= 4 else -1
        L = Matrix.Translation((x0 + 0.10, 0, 0))
        for it in items:
            k, n = it[0], it[1]
            if k == "F":
                u, v, z, yaw = it[2:]
                base = PI if yaw == "in" else 0.0 if yaw == "L" else -s * PI / 2 + yaw
                M = Matrix.Translation((x0 + u, s * v, z + FLOOR)) @ Matrix.Rotation(base, 4, "Z")
            else:
                p, z, roll, off = it[2:6]
                turn = it[6] if len(it) > 6 else 0.0
                if k == "L":
                    M = L @ Matrix.Translation((0, s * p, z))
                elif k == "H":
                    M = Matrix.Translation((x0 + 3.90, s * p, z)) @ Matrix.Rotation(PI, 4, "Z")
                else:
                    M = Matrix.Translation((x0 + p, s * 5.16, z)) @ Matrix.Rotation(-s * PI / 2, 4, "Z")
                M = M @ Matrix.Translation((off if off else 0.0025, 0, 0)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(roll, 4, "X")
            out.append((n, M))
    return out


def main():
    a = library()
    papers_material()
    things, name = a.things, NAME
    for m in a.mats:
        if m in pr.LAYERS:
            pr.LAYERS[m]()
    ob = Asset.finish(a, tex=2048, preview=False)
    src = ob.data
    lib = bmesh.new()
    lib.from_mesh(src)
    grp, uv = lib.faces.layers.int["grp"], lib.loops.layers.uv.active
    by = {}
    for f in lib.faces:
        by.setdefault(f[grp], []).append(f)
    if os.environ.get("DECOR_LIB"):
        for n, (g, o) in things.items():
            print("[G47]   %-10s %5d tris" % (n, sum(len(f.verts) - 2 for f in by[g])))
    out = bmesh.new()
    uo = out.loops.layers.uv.new("UVMap")
    boxes = []
    for n, M in places():
        g, o = things[n]
        X, new = M @ Matrix.Translation(-o), {}
        for f in by[g]:
            vs = []
            for v in f.verts:
                if v not in new:
                    new[v] = out.verts.new(X @ v.co)
                vs.append(new[v])
            q = out.faces.new(vs)
            q.smooth = f.smooth
            for l0, l1 in zip(f.loops, q.loops):
                l1[uo].uv = l0[uv].uv
        if n in SOLID:
            sx, sy, sz = SOLID[n]
            R = M.to_3x3()
            c = M @ Vector((0, 0, sz / 2))
            e = [abs(R[i][0]) * sx + abs(R[i][1]) * sy for i in (0, 1)]
            boxes.append((c, (min(e[0], sx + 0.02 if abs(R[0][0]) > 0.7 else sy + 0.02), min(e[1], sy + 0.02 if abs(R[0][0]) > 0.7 else sx + 0.02), sz)))
    lib.free()
    me = bpy.data.meshes.new(name)
    out.to_mesh(me)
    out.free()
    me.materials.append(src.materials[0])
    fin = bpy.data.objects.new("lib_" + name, me)
    bpy.context.scene.collection.objects.link(fin)
    ob.name = "library"
    fin.name = name
    pr.export(fin, name, boxes)
    # pictures: the library, then two cells with walls behind them
    fin.hide_render = True
    for n in [x for x in sys.argv if x in things]:                             # close pictures of single things
        c = things[n][1] + Vector((0.08, 0, 0.5 if n == "saz" else 0.12))
        kit.shoot("x_" + n, (c - Vector((0.25, 0.25, 0.25)), c + Vector((0.25, 0.25, 0.25))), (1, 0.35, 0.5), size=(700, 700), lens=40, target=c)
    if "lib" in sys.argv:
        for r in range(0, len(things), 3):
            mid = Vector((0, (r + 1) * 1.6, list(things.values())[min(r + 1, len(things) - 1)][1].z + (0.35 if r > 14 else 0.0) * (r < 21)))
            kit.shoot("lib%02d" % r, (mid - Vector((0, 2.0, 0.5)), mid + Vector((0.2, 2.0, 0.5))), (1, 0.0, 0.45 if r > 14 else 0.05), size=(1500, 520), lens=50, target=mid)
    ob.hide_render, fin.hide_render = True, False


if __name__ == "__main__":
    main()
