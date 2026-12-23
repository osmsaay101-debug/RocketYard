"""
G-08: the Pişti table of dorm cell 3 and its stool, old coffee-house furniture. One shared texture set.

  blender -b --python-exit-code 1 --python Tools/Blender/build_card_table_g08.py                bake and export (about a minute)
      -- show [views]      pictures of the unbaked models, nothing is written
      -- baked [views]     the same pictures of the exported meshes with their textures

  SourceArt/Art/DormIsland/SM_Dorm_CardTable.fbx   74 x 74 cm, felt flat at z = 58.0 cm, rim at most 0.6 cm higher, box collision (UCX)
  SourceArt/Art/DormIsland/SM_Dorm_CardStool.fbx   34 x 34 cm, seat top at z = 32.0 cm, no collision
  SourceArt/Art/DormIsland/Textures/T_Dorm_CardTable_BC/_N/_ORM.png   2048, both meshes use it (slot M_Dorm_CardTable)

Origin of both: the middle, on the floor. Metres, Z up. Import: Tools/UE5/import_card_table_g08.py. Parts and bake: dorm_detail_kit.py.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from build_dorm_cell_props_g47 import LAYERS, Layer, Prop, export, stains
from dorm_detail_kit import Asset, lin, style

PI = math.pi
FELT, RIM = 0.580, 0.5848                     # tops of the felt and of the wooden rim (screws and the steel angle end at 0.586)
HALF, RIM_W, RIM_R = 0.370, 0.041, 0.043      # outer half size, rim width, corner radius
LEG = 0.305                                   # leg centre
SEAT = 0.320
STOOL = Vector((2.4, 0.0, 0.0))               # where the stool stands during the bake

V = dict(kind="wood", under="#8A6B49", wear=0.45, edge=0.004, grime=0.75, dust=0.35)
style("varnish", a="#573826", b="#332016", rough=0.42, bump=0.10, **V)
style("bare_wood", kind="wood", a="#80694A", b="#5E4A31", under="#9A835F", wear=0.4, rough=0.86, bump=0.22, edge=0.004, dust=0.3)
style("under_wood", kind="wood", a="#5C4B39", b="#3F3225", under="#75624A", wear=0.3, rough=0.9, bump=0.25, edge=0.004, dust=0.0)
style("felt", kind="plain", a="#1C3E2D", b="#163224", under="#3A5943", wear=0.0, rough=0.97, bump=0.10, dust=0.0, streaks=0.0, grime=0.55)
style("strip", kind="plain", a="#3B271B", b="#291B13", under="#735740", wear=0.55, rough=0.6, bump=0.10, dust=0.0, streaks=0.0, edge=0.002)
style("tack", kind="bare", a="#96763C", b="#745A2C", under="#C2A266", wear=0.7, rough=0.30, metal=0.6, rust=0.05, dust=0.0, streaks=0.0, edge=0.002, grime=0.5)
style("nail", kind="bare", a="#54514C", b="#403E3A", under="#84817B", wear=0.5, rough=0.5, metal=0.5, rust=0.35, dust=0.0, streaks=0.0, edge=0.002)
style("angle", kind="bare", a="#5C5D5A", b="#494A47", under="#8B8B85", wear=0.6, rough=0.45, metal=0.5, rust=0.62, dust=0.0, streaks=0.0, edge=0.002)
style("wire", kind="bare", a="#5E554B", b="#4A4037", under="#7F786D", wear=0.4, rough=0.55, metal=0.4, rust=0.45, dust=0.0, streaks=0.0, edge=0.001)
style("hole", kind="plain", a="#120D09", b="#0C0906", under="#120D09", wear=0.0, rough=1.0, bump=0.0, dust=0.0, streaks=0.0, grime=0.0)
style("hasir", kind="plain", a="#86724F", b="#66553A", under="#A5926C", wear=0.25, rough=0.92, bump=0.14, dust=0.0, streaks=0.0, grime=1.0, edge=0.002)
style("hasir_under", kind="plain", a="#33291A", b="#241C11", under="#33291A", wear=0.0, rough=1.0, bump=0.2, dust=0.0, streaks=0.0)
style("lash", kind="plain", a="#6B614D", b="#524938", under="#847963", wear=0.1, rough=0.97, bump=0.2, dust=0.1, streaks=0.0, edge=0.001)


# -- what the kit materials do not have ------------------------------------------------------------------------------
class Lay(Layer):
    def mul(self, v, k):
        return self.node("ShaderNodeVectorMath", {0: v, 1: k}, operation="MULTIPLY").outputs[0]

    def turn(self, v, a):
        return self.node("ShaderNodeVectorRotate", {"Vector": v, "Angle": a}, rotation_type="Z_AXIS").outputs[0]

    def times(self, *a):
        x = a[0]
        for b in a[1:]:
            x = self.m_("MULTIPLY", x, b)
        return x

    def add_(self, *a):
        x = a[0]
        for b in a[1:]:
            x = self.m_("ADD", x, b)
        return x

    def abs_(self, a, b=0.0):
        return self.m_("ABSOLUTE", self.m_("SUBTRACT", a, b))

    def less(self, a, b):
        return self.m_("LESS_THAN", a, b)

    def dist(self, a, b):
        return self.m_("SQRT", self.m_("ADD", self.m_("MULTIPLY", a, a), self.m_("MULTIPLY", b, b)))

    def mix(self, f, a, b):
        x = self.node("ShaderNodeMix", data_type="RGBA")
        c = [i for i in x.inputs if i.type == "RGBA"]
        self.nt.links.new(f, x.inputs[0])
        c[0].default_value, c[1].default_value = lin(a), lin(b)
        return next(o for o in x.outputs if o.type == "RGBA")

    def bump(self):
        return next(n for n in self.nt.nodes if n.type == "BUMP")

    def relief(self, mask, k):
        h = self.bump().inputs["Height"]
        self.nt.links.new(self.m_("ADD", h.links[0].from_socket, self.m_("MULTIPLY", mask, k)), h)

    def soften(self, r):
        """rounds the hard edges in the normal map"""
        self.nt.links.new(self.node("ShaderNodeBevel", {"Radius": r}, samples=8).outputs[0], self.bump().inputs["Normal"])

    def edges(self, r):
        b = self.node("ShaderNodeBevel", {"Radius": r}, samples=8).outputs[0]
        d = self.node("ShaderNodeVectorMath", {0: b, 1: self.node("ShaderNodeNewGeometry").outputs["Normal"]}, operation="DOT_PRODUCT").outputs["Value"]
        return self.ramp(d, 0.99, 0.86)

    def scratches(self, scale, reach, width=0.0007):
        """one straight scratch in a part of the cells: the cut of a random plane through the middle of the cell"""
        c = self.node("ShaderNodeTexVoronoi", {"Vector": self.pos, "Scale": scale})
        d = self.node("ShaderNodeVectorMath", {0: self.pos, 1: c.outputs["Position"]}, operation="SUBTRACT").outputs[0]
        n = self.node("ShaderNodeVectorMath", {0: c.outputs["Color"], 1: (0.5, 0.5, 0.5)}, operation="SUBTRACT").outputs[0]
        n = self.node("ShaderNodeVectorMath", {0: n}, operation="NORMALIZE").outputs[0]
        off = self.m_("ABSOLUTE", self.node("ShaderNodeVectorMath", {0: d, 1: n}, operation="DOT_PRODUCT").outputs["Value"])
        far = self.node("ShaderNodeVectorMath", {0: d}, operation="LENGTH").outputs["Value"]
        some = self.less(0.66, self.xyz(c.outputs["Color"])[2])
        return self.times(self.ramp(off, width, width * 0.35), self.ramp(far, reach, reach * 0.6), some)


def lay_varnish():
    """Old brown lacquer: gone at the edges, at the feet and where the arms lie; bare wood under it."""
    l = Lay("varnish")
    x, y, z = l.xyz(l.pos)
    e = l.edges(0.005)
    n = l.m_("ADD", l.m_("MULTIPLY", l.noise(30.0, 9.0, 0.72), 0.62), l.m_("MULTIPLY", l.noise(6.0, 4.0, 0.55), 0.38))
    foot = l.ramp(z, 0.17, 0.0)
    top = l.ramp(z, RIM - 0.0016, RIM - 0.0004)
    arm = l.m_("MAXIMUM", l.ramp(l.abs_(x), 0.24, 0.05), l.ramp(l.abs_(y), 0.24, 0.05))
    lip = l.times(l.ramp(l.m_("MAXIMUM", l.abs_(x), l.abs_(y)), HALF - 0.012, HALF - 0.003), l.ramp(z, 0.570, 0.580), l.less(l.abs_(x), 1.0))      # the outer lip of the rim
    rung = l.times(l.less(1.5, x), l.ramp(l.abs_(z, 0.105), 0.050, 0.010))                          # the stool's lower rungs: feet
    n = l.add_(n, l.m_("MULTIPLY", e, 0.18), l.m_("MULTIPLY", foot, 0.045), l.times(top, arm, 0.090), l.m_("MULTIPLY", lip, 0.055), l.m_("MULTIPLY", rung, 0.026))
    chip, halo = l.ramp(n, 0.604, 0.616), l.ramp(n, 0.566, 0.606)
    grain = l.ramp(l.noise(2.2, 9.0, 0.66, v=l.mul(l.pc, (1.3, 16.0, 16.0)), dist=0.9), 0.34, 0.68)
    l.level("Roughness", l.ramp(l.noise(8.0, 6.0, 0.65), 0.45, 0.7), 0.62)                         # hand grease and matt spots
    l.paint(halo, "#6E4A31", 0.55)                                                                # thin lacquer round a chip
    for scale, reach in ((13.0, 0.030), (21.0, 0.016)):
        s = l.scratches(scale, reach)
        l.paint(s, "#7F6247", 0.42)
        l.relief(s, -0.25)
    l.paint(chip, l.mix(grain, "#5A4430", "#917551"), 0.95)
    l.level("Roughness", chip, 0.88)
    l.relief(chip, -0.55)
    dirt = l.times(chip, l.ramp(l.noise(17.0, 7.0, 0.7), 0.42, 0.68))
    l.paint(dirt, "#33271B", 0.55)
    l.soften(0.0022)


def lay_felt():
    """Çuha: brushed nap, faded and threadbare where the cards slide, tea glass rings, a seam round the edge, one mended tear."""
    l = Lay("felt")
    x, y, z = l.xyz(l.pos)
    ax, ay = l.abs_(x), l.abs_(y)
    nap = l.noise(520.0, 3.0, 0.65)
    l.paint(l.ramp(nap, 0.50, 0.72), "#376049", 0.42)
    l.paint(l.ramp(nap, 0.48, 0.28), "#0C2217", 0.50)
    brushed = l.noise(5.0, 6.0, 0.62, v=l.mul(l.turn(l.pos, 0.5), (1.0, 5.0, 1.0)), dist=1.2)
    l.paint(l.ramp(brushed, 0.50, 0.72), "#2C5540", 0.34)
    l.paint(l.ramp(brushed, 0.48, 0.28), "#10291C", 0.40)
    # four places in front of the players and the pile in the middle
    use = l.m_("MAXIMUM", l.ramp(l.dist(l.m_("MULTIPLY", x, 0.75), l.m_("SUBTRACT", ay, 0.225)), 0.150, 0.02), l.ramp(l.dist(l.m_("MULTIPLY", y, 0.75), l.m_("SUBTRACT", ax, 0.225)), 0.150, 0.02))
    use = l.m_("MAXIMUM", use, l.m_("MULTIPLY", l.ramp(l.dist(x, y), 0.125, 0.01), 0.85))
    patch = l.noise(9.0, 6.0, 0.62)
    l.paint(l.times(use, l.ramp(patch, 0.25, 0.62)), "#486351", 0.36)
    bare = l.ramp(l.m_("ADD", l.m_("MULTIPLY", use, 0.17), l.noise(21.0, 8.0, 0.72)), 0.690, 0.745)
    k = 2 * PI / 0.0026
    weave = l.m_("ADD", 0.5, l.m_("MULTIPLY", l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", l.m_("ADD", x, y), k * 0.7071)), l.m_("SINE", l.m_("MULTIPLY", l.m_("SUBTRACT", x, y), k * 0.7071))), 0.5))
    l.paint(bare, "#5E644C", 0.55)
    l.paint(l.times(bare, weave), "#354330", 0.62)
    l.relief(bare, -0.5)
    l.relief(nap, 0.5)
    # lint and small pills
    l.paint(l.ramp(l.noise(150.0, 2.0, 0.5), 0.735, 0.76), "#6B806D", 0.55)
    # stains: spilled tea, and the rings of the glasses
    n = l.noise(4.3, 4.0, 0.55, dist=0.5)
    l.paint(l.ramp(n, 0.625, 0.655), "#101D14", 0.38)
    l.paint(l.times(l.ramp(n, 0.612, 0.632), l.ramp(n, 0.668, 0.640)), "#121A0F", 0.42)
    for cx, cy, r, s in ((0.232, 0.118, 0.0275, 0.65), (0.219, 0.150, 0.0275, 0.45), (-0.170, 0.246, 0.0275, 0.65), (0.120, -0.262, 0.0275, 0.50)):
        d = l.dist(l.m_("SUBTRACT", x, cx), l.m_("SUBTRACT", y, cy))
        ring = l.times(l.ramp(l.abs_(d, r), 0.0026, 0.0008), l.ramp(l.noise(24.0, 3.0, 0.5), 0.42, 0.62))
        l.paint(ring, "#14100A", s)
        l.paint(l.ramp(d, r, r * 0.7), "#131E12", 0.16 * s)
    # the seam next to the leather strip: two rows, a few stitches are gone
    along = l.m_("MINIMUM", ax, ay)
    along = l.node("ShaderNodeMix", {0: l.m_("GREATER_THAN", ax, ay)}, data_type="FLOAT")
    l.nt.links.new(x, along.inputs[2])
    l.nt.links.new(y, along.inputs[3])
    along = along.outputs[0]
    far = l.m_("MAXIMUM", ax, ay)
    gone = l.ramp(l.noise(6.5, 3.0, 0.6), 0.655, 0.64)
    for at_, off in ((0.3085, 0.0), (0.3045, 0.4)):
        t = l.m_("FRACT", l.m_("ADD", l.m_("DIVIDE", l.m_("ADD", along, 2.0), 0.0095), off))
        st = l.times(l.less(l.abs_(far, at_), 0.00085), l.less(l.abs_(t, 0.5), 0.33), gone)
        l.paint(l.less(l.abs_(far, at_), 0.0021), "#0D2418", 0.35)
        l.paint(st, "#938868", 0.85)
        l.relief(st, 1.2)
    # a tear, sewn up by hand
    c, s = math.cos(0.62), math.sin(0.62)
    dx, dy = l.m_("SUBTRACT", x, -0.150), l.m_("SUBTRACT", y, -0.085)
    u = l.m_("ADD", l.m_("MULTIPLY", dx, c), l.m_("MULTIPLY", dy, s))
    v = l.m_("ADD", l.m_("SUBTRACT", l.m_("MULTIPLY", dy, c), l.m_("MULTIPLY", dx, s)), l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", u, 60.0)), 0.0016))
    inside = l.less(l.abs_(u), 0.034)
    l.paint(l.times(inside, l.ramp(l.abs_(v), 0.0085, 0.002)), "#11291B", 0.45)
    l.paint(l.times(inside, l.less(l.abs_(v), 0.0010)), "#07120B", 0.9)
    lean = l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(45.0, 0.0, 0.0), 0.35), 1.5)
    q = l.m_("DIVIDE", l.add_(u, l.m_("MULTIPLY", v, lean), 1.0), 0.0064)
    rnd = l.node("ShaderNodeTexWhiteNoise", {"W": l.m_("FLOOR", q)}, noise_dimensions="1D").outputs["Value"]
    t = l.m_("FRACT", q)
    th = l.times(inside, l.less(l.abs_(t, 0.5), 0.12), l.less(l.abs_(l.m_("ADD", v, l.m_("MULTIPLY", l.m_("SUBTRACT", rnd, 0.5), 0.0022))), l.m_("ADD", 0.0032, l.m_("MULTIPLY", rnd, 0.0024))))
    l.paint(th, "#8C8471", 0.9)
    l.relief(th, 1.2)


def lay_strip():
    l = Lay("strip")
    l.paint(l.ramp(l.noise(60.0, 6.0, 0.7), 0.55, 0.72), "#5C4631", 0.45)
    l.soften(0.0010)


def lay_bare_wood():
    l = Lay("bare_wood")
    stains(l, 0.25, 9.0, 0.60)
    l.soften(0.0018)


def lay_hasir():
    """pc: metres along the cord, metres round it. Every cord is twisted from a few blades of straw."""
    l = Lay("hasir")
    run, arc, _ = l.xyz(l.pc)
    t = l.m_("FRACT", l.m_("DIVIDE", l.m_("ADD", run, l.m_("MULTIPLY", arc, 0.62)), 0.0074))
    groove = l.ramp(l.abs_(t, 0.5), 0.36, 0.50)
    blade = l.noise(1.0, 3.0, 0.6, v=l.mul(l.node("ShaderNodeCombineXYZ", {0: l.m_("ADD", run, l.m_("MULTIPLY", arc, 0.62)), 1: l.m_("SUBTRACT", arc, l.m_("MULTIPLY", run, 0.35)), 2: 0.0}).outputs[0], (1100.0, 90.0, 1.0)))
    l.paint(l.ramp(blade, 0.50, 0.74), "#A8966F", 0.55)
    l.paint(l.ramp(blade, 0.48, 0.28), "#473A24", 0.50)
    x, y, _ = l.xyz(l.pos)
    d = l.dist(l.m_("SUBTRACT", x, STOOL.x), y)
    l.paint(l.times(l.ramp(d, 0.150, 0.04), l.ramp(l.noise(9.0, 5.0, 0.6), 0.30, 0.65)), "#5C4F37", 0.38)      # where one sits
    l.paint(groove, "#1F170D", 0.78)
    l.relief(groove, -1.0)
    l.relief(blade, 0.35)


LAYERS.update({"varnish": lay_varnish, "felt": lay_felt, "strip": lay_strip, "bare_wood": lay_bare_wood, "hasir": lay_hasir})


# -- parts -----------------------------------------------------------------------------------------------------------
class Set(Prop):
    """The table and the stool in one bake; .g tells which of them a face belongs to."""

    def __init__(self):
        Asset.__init__(self, "SM_Dorm_CardTable", seed=8)
        self.grp = self.bm.faces.layers.int.new("grp")
        self.lay = self.bm.verts.layers.float.new("lay")             # 1 = the UV of this piece is its own pc (straight cords pack better than bent ones)
        self.o, self.g = Vector(), 0

    def start(self, g, o):
        self.g, self.o = g, Vector(o)
        self.density = 1.0

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None, out=None, back=None, lay=False):
        """out: for open pieces, face centre (own frame) -> the side that has to be seen. back: faces turned this way get half the texture."""
        n, k = len(tmp.faces), len(tmp.verts)
        Asset.add(self, tmp, mat, self.o + Vector(loc), rot, smooth, pc)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[-n:]:
            f[self.grp] = self.g
            if out:
                f.normal_update()
                if f.normal.dot(out(f.calc_center_median() - self.o)) < 0:
                    f.normal_flip()
            if back:
                f.normal_update()
                if any(f.normal.dot(q) > 0.9 for q in back):
                    f[self.td] = self.density * 0.45
        if lay:
            self.bm.verts.ensure_lookup_table()
            for v in self.bm.verts[-k:]:
                v[self.lay] = 1.0

    def screw(self, x, y, z, r=0.0042, mat="nail", q=None, n=(0, 0, 1), h=0.0008):
        M = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
        q = self.rng.uniform(0, 3.14) if q is None else q
        p, n = Vector((x, y, z)), Vector(n)
        t = bmesh.new()
        A = [[t.verts.new((k * math.cos(2 * PI * i / 9), k * math.sin(2 * PI * i / 9), hh)) for i in range(9)] for k, hh in ((r, -0.0004), (r * 0.94, h))]
        for i in range(9):
            t.faces.new((A[0][i], A[0][(i + 1) % 9], A[1][(i + 1) % 9], A[1][i]))
        t.faces.new(A[1])
        self.add(t, mat, p, M, out=lambda c: c - p + n * r)
        t = bmesh.new()
        t.faces.new([t.verts.new(Matrix.Rotation(q, 4, "Z") @ Vector((sx * r * 0.88, sy * r * 0.15, h + 0.00012))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        self.add(t, "hole", p, M, out=lambda c: n)

    def helix(self, M, hx, hy, r, turns, pitch, mat, per=8, segs=4, start=0.0):
        """a wire round a bar of half size hx, hy; M: the bar's frame, wound along its x"""
        P = []
        for i in range(int(turns * per) + 1):
            a = 2 * PI * i / per + start
            ca, sa = math.cos(a), math.sin(a)
            k = 1.0 / max(abs(ca) ** 6 + abs(sa) ** 6, 1e-9) ** (1 / 6.0)                             # a square with round corners
            P.append(M @ Vector((pitch * i / per + self.rng.uniform(-0.0003, 0.0003), ca * k * (hx + r * 0.8), sa * k * (hy + r * 0.8))))
        self.tube(P, r, mat, segs=segs)
        return P


def rim(a):
    """Four mitred strips, each with half of the two round corners."""
    prof = [(0.030, 0.549), (0.0045, 0.549), (0.0, 0.5525), (0.0, 0.5600), (0.0026, 0.5618), (0.0026, 0.5638), (0.0, 0.5655), (0.0, RIM - 0.0052),
            (0.0009, RIM - 0.0022), (0.0026, RIM - 0.0006), (0.0054, RIM), (0.0384, RIM), (0.0404, RIM - 0.0010), (0.0410, RIM - 0.0034), (0.0410, 0.5790)]
    top = 10                                                                                     # this face of the profile stays flat, only the edges are round
    c, nick = HALF - RIM_R, (7, 8, 9)
    for k in range(4):
        st = []
        for i in range(6):
            st.append((-1, PI / 4 * (1 - i / 5.0), 0.0))
        for i in range(1, 9):
            st.append((0, 0.0, -c + 2 * c * (i + a.rng.uniform(-0.2, 0.2)) / 9.0))
        for i in range(6):
            st.append((1, PI / 4 * i / 5.0, 0.0))
        loops = []
        for j, (side, th, x) in enumerate(st):
            hit = a.rng.random() < 0.30
            L = []
            for i, (d, z) in enumerate(prof):
                dd = 0.0
                if i in nick and hit:                                                            # knocks along the outer edge
                    dd = a.rng.uniform(0.0008, 0.0026) if i == 8 else a.rng.uniform(0.0002, 0.0012)
                    z -= dd * 0.6
                rr = RIM_R - d - dd
                p = Vector((side * (c + rr * math.sin(th)) if side else x, -(c + rr * math.cos(th)), z))
                if j in (0, len(st) - 1):
                    p.x -= side * 0.00025                                                         # the mitre shows as a fine line
                L.append(p)
            loops.append(L)
        t = bmesh.new()
        R = [[t.verts.new(p) for p in L] for L in loops]
        n = len(prof)
        for A, B in zip(R, R[1:]):
            for i in range(n):
                t.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i])).smooth = i != top
        t.faces.new(R[0]), t.faces.new(R[-1])
        a.add(t, "varnish", rot=Matrix.Rotation(k * PI / 2, 4, "Z"), pc=lambda v: tuple(v.co))


def strip_and_tacks(a):
    """Leather strip and brass tacks that hold the felt; all of it outside the inner 60 x 60 cm."""
    o, i_, h = HALF - RIM_W + 0.0005, 0.3150, 0.0012
    for k in range(4):
        t = bmesh.new()
        n, A = 8, []
        for j in range(n + 1):
            s = -1 + 2 * j / n
            row = []
            for y, z in ((o, FELT + h), (i_ + 0.0010, FELT + h), (i_, FELT + 0.0002)):
                w = 0.0007 * noise.noise(Vector((s * 5, k * 3, 1))) if y != o and 0 < j < n else 0.0
                row.append(t.verts.new((s * (y - 0.0002), -(y + w), z)))
            A.append(row)
        for P, Q in zip(A, A[1:]):
            for j in range(2):
                t.faces.new((P[j], Q[j], Q[j + 1], P[j + 1]))
        a.density = 1.5
        a.add(t, "strip", rot=Matrix.Rotation(k * PI / 2, 4, "Z"), out=lambda c: Vector((0, 0, 1)))
        a.density = 1.2
        y, n = (o + i_) / 2, 14
        for j in range(n):
            x = -y + 2 * y * j / n + (a.rng.uniform(-0.0022, 0.0022) if j else 0.0)
            p = Matrix.Rotation(k * PI / 2, 4, "Z") @ Vector((x, -y + a.rng.uniform(-0.0009, 0.0009), FELT + h))
            if (k, j) in ((0, 9), (1, 4), (3, 6)):                                               # lost: the hole is left
                t = bmesh.new()
                t.faces.new([t.verts.new((0.0016 * math.cos(q * PI / 3), 0.0016 * math.sin(q * PI / 3), 0.0001)) for q in range(6)])
                a.add(t, "hole", p, out=lambda c: Vector((0, 0, 1)))
                continue
            if (k, j) in ((1, 5), (2, 11)):                                                      # replaced by what was at hand
                a.screw(p.x, p.y, p.z, r=0.0052, h=0.0016)
                continue
            r, q = 0.0056 * a.rng.uniform(0.94, 1.05), a.rng.uniform(0, 1)
            t = bmesh.new()
            R = [[t.verts.new((rr * math.cos(2 * PI * (i + q) / 8), rr * math.sin(2 * PI * (i + q) / 8), zz)) for i in range(8)] for rr, zz in ((r, -0.0003), (r * 0.80, 0.0017))]
            top = t.verts.new((0, 0, 0.0027))
            for i in range(8):
                t.faces.new((R[0][i], R[0][(i + 1) % 8], R[1][(i + 1) % 8], R[1][i])).smooth = True
                t.faces.new((R[1][i], R[1][(i + 1) % 8], top)).smooth = True
            tilt = (a.rng.uniform(-0.1, 0.1), a.rng.uniform(-0.1, 0.1), 0)
            a.add(t, "tack", p, tilt, out=lambda c, p=p: c - p + Vector((0, 0, 0.003)))
    a.density = 1.0


def table():
    a = Set()
    a.start(1, (0, 0, 0))
    # -- top
    t = bmesh.new()
    s = HALF - RIM_W + 0.001
    t.faces.new([t.verts.new((x * s, y * s, FELT)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    a.density = 1.75
    a.add(t, "felt", out=lambda c: Vector((0, 0, 1)))
    a.density = 1.35
    rim(a)
    strip_and_tacks(a)
    a.density = 0.40
    for i in range(5):                                                                           # the boards under the felt, seen from below only
        t, y, b = bmesh.new(), (i - 2) * 0.1333, 0.0659
        V_ = [[t.verts.new((x, y + yy, z)) for yy, z in ((-b, 0.5700), (-b, 0.5515), (b, 0.5515), (b, 0.5700))] for x in (-0.333, 0.333)]
        for j in range(3):
            t.faces.new((V_[0][j], V_[0][j + 1], V_[1][j + 1], V_[1][j]))
        a.add(t, "under_wood", out=lambda c, y=y: Vector((0, c.y - y, -0.05)), pc=lambda v: tuple(v.co))
    # -- legs
    a.density = 1.0
    prof = [(0.0, 0.0), (0.0145, 0.0), (0.0172, 0.004), (0.0172, 0.014), (0.0158, 0.024), (0.0205, 0.066), (0.0222, 0.090), (0.0190, 0.097), (0.0190, 0.101), (0.0240, 0.106), (0.0240, 0.114),
            (0.0212, 0.120), (0.0212, 0.172), (0.0245, 0.178), (0.0245, 0.187), (0.0188, 0.193), (0.0184, 0.204), (0.0215, 0.262), (0.0252, 0.330), (0.0262, 0.372), (0.0232, 0.404), (0.0180, 0.415),
            (0.0180, 0.420), (0.0252, 0.426), (0.0262, 0.434), (0.0240, 0.441), (0.0, 0.441)]
    for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        p = [(r, max(z, 0.0075 + 0.0001 * j)) if i == 2 else (r, z) for j, (r, z) in enumerate(prof)]       # one leg is a little short ...
        a.lathe(p, (x * LEG, y * LEG, 0), "varnish", rot=(0, 0, a.rng.uniform(0, 1)), segs=12)
        a.box((0.054, 0.054, 0.109), (x * LEG, y * LEG, 0.4945), "varnish", bevel=0.0035)
        t = bmesh.new()                                                                          # glue block behind the corner
        q = [Vector((-x * 0.027, -y * 0.027)), Vector((-x * 0.080, -y * 0.020)), Vector((-x * 0.020, -y * 0.080))]
        A = [[t.verts.new((v.x, v.y, z)) for v in q] for z in (0.488, 0.545)]
        for j in range(3):
            t.faces.new((A[0][j], A[0][(j + 1) % 3], A[1][(j + 1) % 3], A[1][j]))
        t.faces.new(A[0]), t.faces.new(A[1])
        a.density = 0.5
        a.add(t, "under_wood", (x * LEG, y * LEG, 0))
        a.density = 1.0
    t = bmesh.new()                                                                              # ... with a wedge under it
    W = [[t.verts.new((x, y, z)) for x, z in ((-0.030, 0.0), (0.034, 0.0), (0.034, 0.0030), (-0.030, 0.0115))] for y in (-0.016, 0.016)]
    for j in range(4):
        t.faces.new((W[0][j], W[0][(j + 1) % 4], W[1][(j + 1) % 4], W[1][j]))
    t.faces.new(W[0]), t.faces.new(W[1])
    a.add(t, "bare_wood", (-LEG - 0.006, -LEG - 0.004, 0), (0, 0, 0.7))
    # -- apron boards, the lower edge cut in a shallow curve
    L, n = 2 * LEG - 0.054, 14
    for k in range(4):
        t, C = bmesh.new(), []
        for j in range(n + 1):
            u = -1 + 2 * j / n
            f = min(1.0, max(0.0, (0.80 - abs(u)) / 0.42))
            lo = 0.4705 + 0.021 * (f * f * (3 - 2 * f)) - 0.004 * math.exp(-(u / 0.10) ** 2)
            C.append([t.verts.new((u * L / 2, y, z)) for y, z in ((-0.010, lo), (-0.010, 0.549), (0.010, 0.549), (0.010, lo))])
        for A, B in zip(C, C[1:]):
            for j in range(4):
                t.faces.new((A[j], A[(j + 1) % 4], B[(j + 1) % 4], B[j]))
        t.faces.new(C[0]), t.faces.new(C[-1])
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        a.add(t, "varnish", Q @ Vector((0, -0.3165, 0)), Q, pc=lambda v: tuple(v.co), back=(Q.to_3x3() @ Vector((0, 1, 0)), Vector((0, 0, 1))))
        for s in (-1, 1):                                                                        # pegs of the joint, on the leg blocks
            a.cyl(0.0040, 0.0020, Q @ Vector((s * (LEG + 0.004), -LEG - 0.0272, 0.512 + 0.007 * s)), "bare_wood", rot=Q @ Matrix.Rotation(PI / 2, 4, "X"), segs=8)
    # -- crossed stretchers, one half is cracked: a batten and wire hold it
    Z, h, w = 0.146, 0.034, 0.021
    D = LEG * math.sqrt(2) - 0.018
    a.box((2 * D, w, h), (0, 0, Z), "varnish", rot=(0, 0, PI / 4), bevel=0.003, cuts=5, warp=0.0012)
    for s in (-1, 1):
        l0 = D - w / 2 - 0.0004
        Q = Matrix.Rotation(-PI / 4 + (PI if s < 0 else 0), 4, "Z")
        if s > 0:
            a.box((l0, w, h), Q @ Vector((w / 2 + 0.0004 + l0 / 2, 0, Z)), "varnish", rot=Q, bevel=0.003, cuts=3, warp=0.0010)
        else:                                                                                    # cracked: two pieces that do not quite meet
            t0 = 0.175
            a.box((t0, w, h), Q @ Vector((w / 2 + 0.0004 + t0 / 2, 0, Z)), "varnish", rot=Q, bevel=0.003)
            a.box((l0 - t0 - 0.002, w, h), Q @ Vector((w / 2 + 0.0024 + t0 + (l0 - t0 - 0.002) / 2, 0.0012, Z - 0.0014)), "varnish", rot=Q @ Matrix.Rotation(0.012, 4, "Z"), bevel=0.003)
            B = Q @ Matrix.Translation((w / 2 + t0 + 0.002, w / 2 + 0.0062, Z + 0.001)) @ Matrix.Rotation(0.02, 4, "Y")
            a.box((0.190, 0.0105, 0.027), B.to_translation(), "bare_wood", rot=B.to_3x3().to_4x4(), bevel=0.0018)
            for dx, tn in ((-0.066, 4.2), (0.045, 4.6)):
                M = Q @ Matrix.Translation((w / 2 + t0 + dx, 0.0054, Z))
                P = a.helix(M, w / 2 + 0.0056, h / 2 + 0.0008, 0.00115, tn, 0.0031, "wire", start=0.4)
                e = P[-1]
                a.tube([e, e + Q.to_3x3() @ Vector((0.003, 0.004, 0.006)), e + Q.to_3x3() @ Vector((0.002, 0.007, 0.013))], 0.0010, "wire", segs=4)
    a.cyl(0.0125, 0.0016, (0, 0, Z + h / 2 + 0.0008), "angle", segs=14)
    a.lathe([(0.0088, 0.0), (0.0084, 0.0022), (0.0056, 0.0046), (0.0, 0.0056)], (0, 0, Z + h / 2 + 0.0016), "nail", segs=10)
    a.cyl(0.0125, 0.0016, (0, 0, Z - h / 2 - 0.0008), "angle", segs=10)
    a.cyl(0.0080, 0.0055, (0, 0, Z - h / 2 - 0.0043), "nail", segs=6)
    # -- screws of the rim, a steel angle on one corner
    for sx, sy in ((1, 1), (-1, 1), (1, -1)):
        a.screw(sx * 0.3490, sy * 0.3120, RIM - 0.0002), a.screw(sx * 0.3120, sy * 0.3490, RIM - 0.0002)
    for sx, sy, d in ((1, 0, 0.02), (-1, 0, -0.03), (0, 1, 0.015), (0, -1, -0.02)):
        a.screw(sx * 0.3495 + (d if sy else 0), sy * 0.3495 + (d if sx else 0), RIM - 0.0002)
    t = bmesh.new()
    o, i_, e = 0.3585, 0.3410, 0.270
    c, q = HALF - RIM_R, RIM_R - 0.0110
    P = [(-c - q * math.sin(b), -c - q * math.cos(b)) for b in (PI / 2, PI * 0.36, PI / 4, PI * 0.14, 0.0)] + [(-e - 0.003, -o), (-e, -o + 0.003), (-e, -i_ - 0.003), (-e - 0.003, -i_), (-i_, -i_), (-i_, -e - 0.003), (-i_ - 0.003, -e), (-o + 0.003, -e), (-o, -e - 0.003)]
    A = [[t.verts.new((x, y, z)) for x, y in P] for z in (RIM - 0.0004, RIM + 0.0008)]
    for j in range(len(P)):
        t.faces.new((A[0][j], A[0][(j + 1) % len(P)], A[1][(j + 1) % len(P)], A[1][j]))
    t.faces.new(A[0]), t.faces.new(A[1])
    a.density = 1.4
    a.add(t, "angle")
    m = -(o + i_) / 2
    for x, y in ((-0.282, m), (-0.326, m), (m, -0.326), (m, -0.282)):
        a.screw(x, y, RIM + 0.0006, r=0.0037, h=0.0004)
    a.density = 1.0
    return a


def stool(a):
    a.start(2, STOOL)
    P = 0.1480
    prof = [(0.0, 0.0), (0.0118, 0.0), (0.0138, 0.003), (0.0130, 0.012), (0.0172, 0.044), (0.0182, 0.062), (0.0152, 0.068), (0.0152, 0.072), (0.0184, 0.077), (0.0184, 0.134), (0.0152, 0.140), (0.0152, 0.145),
            (0.0182, 0.151), (0.0172, 0.232), (0.0148, 0.238), (0.0182, 0.245), (0.0182, 0.304), (0.0168, 0.3135), (0.0105, 0.3190), (0.0, SEAT)]
    a.density = 1.0
    for x in (-1, 1):
        for y in (-1, 1):
            a.lathe(prof, (x * P, y * P, 0), "varnish", rot=(0, 0, a.rng.uniform(0, 1)), segs=10)
    for s in (-1, 1):
        for z, k in ((0.092, 1.0), (0.184, 0.9)):
            for ax, dz in (("X", 0.0), ("Y", 0.026)):
                r = [(0.0070, -0.133), (0.0078, -0.115), (0.0108 * k, -0.045), (0.0112 * k, 0.0), (0.0108 * k, 0.045), (0.0078, 0.115), (0.0070, 0.133)]
                a.lathe(r, (0, s * P, z + dz) if ax == "X" else (s * P, 0, z + dz), "varnish", rot=(0, PI / 2, 0) if ax == "X" else (PI / 2, 0, 0), segs=8)
        a.density = 0.6
        a.cyl(0.0105, 0.27, (0, s * P, 0.2955), "varnish", rot=(0, PI / 2, 0), segs=6, cap=False)
        a.cyl(0.0105, 0.27, (s * P, 0, 0.2955), "varnish", rot=(PI / 2, 0, 0), segs=6, cap=False)
        a.density = 1.0
    a.helix(Matrix.Translation((-P + 0.0195, -P, 0.092)), 0.0072, 0.0072, 0.0016, 5.0, 0.0034, "lash", per=6, segs=4)       # one rung is tied
    a.density = 0.35
    a.box((0.276, 0.276, 0.006), (0, 0, 0.2905), "hasir_under", bevel=0.0)
    # -- the seat: cords over the rail to the diagonal, four fans
    n = 25
    pitch = 2 * 0.1413 / n
    dish = lambda q: 0.0095 * (1 - min(1.0, q / 0.142) ** 2)
    t, m = bmesh.new(), 6                                                                        # straw between the layers, seen in the gaps
    G = [[t.verts.new((0.1525 * (2 * i / m - 1), 0.1525 * (2 * j / m - 1), SEAT - 0.0088 - dish(0.1525 * max(abs(2 * i / m - 1), abs(2 * j / m - 1))))) for i in range(m + 1)] for j in range(m + 1)]
    for j in range(m):
        for i in range(m):
            t.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i])).smooth = True
    a.density = 0.6
    a.add(t, "hasir", pc=lambda v: (v.co.x, v.co.y, 0), out=lambda c: Vector((0, 0, 1)))
    for k in range(4):
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        for i in range(n):
            s = (i - (n - 1) / 2) * pitch
            sag, hw, hh = a.rng.uniform(0.0, 0.0011), pitch * 0.58, 0.0043
            wob = a.rng.uniform(-0.0009, 0.0009)
            end = max(abs(s) - 0.0062, 0.0)                                                     # dips under the cord it meets
            rows = [(-0.1370, 0.2835, Vector((0, 0.35, -0.94))), (-0.1590, 0.2850, Vector((0, -0.72, -0.69))), (-0.1652, 0.2985, Vector((0, -1, 0.10))), (-0.1590, SEAT - 0.0092, Vector((0, -0.70, 0.71)))]
            top = [-0.1470] + ([-end - 0.0150] if end < 0.115 else []) + [-end]
            rows += [(y, SEAT - hh - dish(-y) - (sag if y > -0.147 else 0) - (0.0036 if j == len(top) - 1 else 0), Vector((0, -0.10 if j == 0 else 0, 1))) for j, y in enumerate(top)]
            t, R, run, at_ = bmesh.new(), [], 0.0, {}
            last = None
            for j, (y, z, nn) in enumerate(rows):
                c = Vector((s + wob * (j > 3), y, z))
                run += (c - last).length if last else 0.0
                last, nn = c, nn.normalized()
                row = []
                for m in range(4):
                    q = PI * m / 3
                    v = t.verts.new(c + Vector((-math.cos(q) * hw, 0, 0)) + nn * (hh * math.sin(q) / math.sin(PI / 3) if m in (1, 2) else 0.0))
                    at_[v] = (run, (m - 1.5) * 0.0058, 0.0)
                    row.append(v)
                R.append(row)
            for A, B in zip(R, R[1:]):
                for m in range(3):
                    t.faces.new((A[m], A[m + 1], B[m + 1], B[m])).smooth = True
            a.density = 1.25
            a.add(t, "hasir", rot=Q, pc=lambda v: at_[v], lay=True, out=lambda c, Q=Q: Vector((0, 0, 1)) if c.z > 0.304 else (lambda p: Q.to_3x3() @ Vector((0, p.y + 0.1485, p.z - 0.2955)))(Q.inverted() @ c))
    a.density = 1.0
    for i in range(14):                                                                          # broken blades stick out
        k, s = a.rng.randrange(4), a.rng.uniform(-0.12, 0.12)
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        if i % 3:
            b = Vector((s, -0.166, a.rng.uniform(0.284, 0.302)))
            d = Vector((a.rng.uniform(-0.8, 0.8), -0.45, a.rng.uniform(-1.0, 0.1))).normalized()
        else:
            b = Vector((s * 0.7, -abs(s * 0.7) - 0.004, 0.3095))
            d = Vector((a.rng.uniform(-1, 1), a.rng.uniform(-1, 1), 0.22)).normalized()
        l = a.rng.uniform(0.008, 0.019)
        pts = [b, b + d * l * 0.5, b + d * l + Vector((0, 0, -0.10 * l if i % 3 else 0.0))]
        pts = [Vector((p.x, p.y, min(p.z, SEAT - 0.0012))) for p in pts]
        a.tube([Q @ p for p in pts], 0.0008, "hasir", segs=3)


# -- bake and export -------------------------------------------------------------------------------------------------
BOXES = [((0, 0, 0.5645), (0.740, 0.740, 0.031)), ((0, 0, 0.5095), (0.664, 0.664, 0.079))] + [((x * LEG, y * LEG, 0.235), (0.054, 0.054, 0.470)) for x in (-1, 1) for y in (-1, 1)]


def split(ob):
    """one object a mesh, both at their own origin"""
    got = {}
    for n, g, o in (("SM_Dorm_CardTable", 1, Vector()), ("SM_Dorm_CardStool", 2, STOOL)):
        me = ob.data.copy()
        b = bmesh.new()
        b.from_mesh(me)
        l = b.faces.layers.int["grp"]
        bmesh.ops.delete(b, geom=[f for f in b.faces if f[l] != g], context="FACES")
        b.faces.layers.int.remove(b.faces.layers.int["grp"])
        bmesh.ops.translate(b, vec=-o, verts=b.verts)
        b.to_mesh(me)
        b.free()
        got[n] = (me, bpy.data.objects.new("part", me))
        bpy.context.scene.collection.objects.link(got[n][1])
    bpy.data.objects.remove(ob)
    for n, (me, o) in got.items():
        me.name = o.name = n
        print("[G08] %s x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % ((n,) + tuple(f(v.co[i] for v in me.vertices) for i in range(3) for f in (min, max))))
    return {n: o for n, (me, o) in got.items()}


class Straight:
    """Stands in for bpy inside the kit: after the kit has unwrapped, the cords get straight UV strips at the same scale."""

    def __init__(self, real, path=""):
        self.real, self.path = real, path

    def __getattr__(self, k):
        x, path = getattr(self.real, k), (self.path + "." + k).strip(".")
        return Straight(x, path) if path in ("ops", "ops.uv") else straighten if path == "ops.uv.average_islands_scale" else x


def straighten():
    bpy.ops.uv.average_islands_scale()
    ob = bpy.context.object
    b = bmesh.from_edit_mesh(ob.data)
    uv, lay, pc = b.loops.layers.uv.active, b.verts.layers.float["lay"], b.verts.layers.float_vector["pc"]
    f = max(b.faces, key=lambda f: f.calc_area())                                                # the felt tells the scale
    k = (f.loops[0][uv].uv - f.loops[1][uv].uv).length / f.edges[0].calc_length()
    for f in b.faces:
        if all(v[lay] > 0.5 for v in f.verts):
            for l in f.loops:
                l[uv].uv = l.vert[pc].xy * k
    bmesh.update_edit_mesh(ob.data)


def build():
    kit.bpy = Straight(bpy)
    a = table()
    stool(a)
    for m in a.mats:
        if m in LAYERS:
            kit._material(m)
            LAYERS[m]()
    got = split(Asset.finish(a, tex=2048, samples=32, preview=False))
    for n, o in got.items():
        export(o, n, BOXES if n == "SM_Dorm_CardTable" else ())
    return got


# -- pictures --------------------------------------------------------------------------------------------------------
VIEWS = {                                      # eye, target, lens (36 mm film), size
    "near": ((0.62, -0.78, 1.02), (0.02, 0.0, 0.50), 34, (1500, 1000)),
    "stand": ((0.35, -1.25, 1.60), (0.0, -0.05, 0.36), 26, (1500, 1000)),
    "seat": ((0.0, -0.66, 1.05), (0.0, 0.08, 0.50), 20, (1500, 1000)),
    "corner": ((-0.62, -0.60, 0.80), (-0.31, -0.30, 0.565), 60, (1500, 1000)),
    "felt": ((-0.10, -0.40, 0.95), (-0.12, -0.10, 0.58), 50, (1500, 1000)),
    "low": ((-0.95, -0.80, 0.42), (-0.05, -0.02, 0.27), 38, (1500, 1000)),
    "stool": ((0.38, -1.28, 0.72), (0.0, -0.68, 0.19), 45, (1500, 1000)),
    "stooltop": ((0.12, -1.00, 0.72), (0.0, -0.68, 0.31), 55, (1500, 1000)),
}


def scene(table_, stool_):
    sc = bpy.context.scene
    seats = [(0, -0.68, 0.06), (0.68, 0.0, PI / 2 - 0.1), (0.0, 0.68, PI + 0.15), (-0.68, 0.02, -PI / 2 - 0.05)]
    for i, (x, y, q) in enumerate(seats):
        o = stool_ if i == 0 else bpy.data.objects.new("stool%d" % i, stool_.data)
        if i:
            sc.collection.objects.link(o)
        o.location, o.rotation_euler = (x, y, 0), (0, 0, q)

    def plain(name, col, rough):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = lin(col), rough
        return m
    for loc, rot, mat in (((0, 0, 0), (0, 0, 0), plain("floor", "#6E604A", 0.8)), ((0, 2.1, 0), (PI / 2, 0, 0), plain("wall", "#7E9A68", 0.8)), ((-1.85, 0, 0), (0, PI / 2, 0), plain("wall2", "#7E9A68", 0.8))):
        bpy.ops.mesh.primitive_plane_add(size=9, location=loc, rotation=rot)
        bpy.context.object.data.materials.append(mat)
    for kind, at_, e, col, size, rot in (("POINT", (0.15, 0.15, 3.0), 95, (1.0, 0.80, 0.55), 0.06, (0, 0, 0)), ("AREA", (0.3, 1.9, 2.4), 45, (0.80, 0.90, 1.0), 1.0, (-1.1, 0, 0))):
        l = bpy.data.lights.new("l", kind)
        l.energy, l.color = e, col
        if kind == "POINT":
            l.shadow_soft_size = size
        else:
            l.size = size
        o = bpy.data.objects.new("l", l)
        o.location, o.rotation_euler = at_, rot
        sc.collection.objects.link(o)
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    N = sc.world.node_tree.nodes
    bg = next((n for n in N if n.type == "BACKGROUND"), None) or N.new("ShaderNodeBackground")
    out = next((n for n in N if n.type == "OUTPUT_WORLD"), None) or N.new("ShaderNodeOutputWorld")
    sc.world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.8, 0.85, 1.0, 1), 0.55


def pictures(tag, names):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 48, True
    os.makedirs(kit.PREVIEW, exist_ok=True)
    for n in names or VIEWS:
        eye, to, lens, size = VIEWS[n]
        c = bpy.data.cameras.new("c")
        c.lens, c.clip_start = lens, 0.02
        o = bpy.data.objects.new("c", c)
        sc.collection.objects.link(o)
        o.location, o.rotation_euler = eye, (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.camera = o
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(kit.PREVIEW, "%s_%s.png" % (tag, n))
        bpy.ops.render.render(write_still=True)


def show(names):
    a = table()
    stool(a)
    for m in a.mats:
        kit._material(m)
        if m in LAYERS:
            LAYERS[m]()
    me = bpy.data.meshes.new("both")
    a.bm.to_mesh(me)
    for m in a.mats:
        me.materials.append(kit._material(m))
    ob = bpy.data.objects.new("both", me)
    bpy.context.scene.collection.objects.link(ob)
    for g, n in ((1, "table"), (2, "stool")):
        print("[G08] %s: %d tris" % (n, sum(len(f.verts) - 2 for f in a.bm.faces if f[a.grp] == g)))
    got = split(ob)
    scene(got["SM_Dorm_CardTable"], got["SM_Dorm_CardStool"])
    pictures("show", names)


def baked(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    got = {}
    for n in ("SM_Dorm_CardTable", "SM_Dorm_CardStool"):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(kit.OUT, n + ".fbx"))
        for o in set(bpy.data.objects) - old:
            if o.name.startswith("UCX"):
                bpy.data.objects.remove(o)
            else:
                got[n] = o
    m = bpy.data.materials.new("baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    im = {}
    for k in ("BC", "N", "ORM"):
        im[k] = nt.nodes.new("ShaderNodeTexImage")
        im[k].image = bpy.data.images.load(os.path.join(kit.TEX, "T_Dorm_CardTable_%s.png" % k))
        im[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, g, inv, cb, nm = (nt.nodes.new("ShaderNode" + k) for k in ("SeparateColor", "SeparateColor", "Math", "CombineColor", "NormalMap"))
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    for p, q in ((im["BC"].outputs[0], bs.inputs["Base Color"]), (im["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"]), (im["N"].outputs[0], g.inputs[0]),
                 (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
        nt.links.new(p, q)
    for o in got.values():
        o.data.materials.clear()
        o.data.materials.append(m)
        o.data.update()
    scene(got["SM_Dorm_CardTable"], got["SM_Dorm_CardStool"])
    pictures("baked", names)


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if arg[:1] == ["show"]:
        show(arg[1:])
    elif arg[:1] == ["baked"]:
        baked(arg[1:])
    else:
        build()
