"""
Lift and stations of the daily cave (G-45): wide lift cage with a track in its floor, its control lever, the upper platform, the stand that
empties the hopper of the mine cart and the tipping cradle on it.

No new textures: the parts wear the baked sets of the mine, the old cage and the roadside (see build_cave_props_g43.py for how).
Every mesh has three models of its own (LOD 0, 1, 2), because the reducer eats rods, mesh frames and springs.
The sizes and origins are a contract with the C++ code (cart 190 long stands with its middle at x = 0 of the cage, rail top as SM_CaveRail_Short lying at z 1).

Axes: metres, Z up; Unreal gets (x, -y, z).
  blender --background --factory-startup --python Tools/Blender/build_cave_elevator_g45.py -- [cage lever deck chute cradle] [show] [lods]
  ... -- scene      pictures of the finished FBX files together
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_cave_props_g43 as g43  # noqa: E402
from build_cave_props_g43 import *  # noqa: E402,F403
from build_cave_props_g43 import DARK, IRON, OUT, P_RUST, P_STEEL, PI, PROP, PX, R, RED, RUST, S, STEEL, T, TIM, WOOD, Matrix, Prop, Swatch, Vector, bmesh, bpy, kit, math, take  # noqa: E402

CAGE, GLOW, LINK = "M_Mine_Cage", "M_Dorm_LampGlow", "M_Road_ChainLink"
g43.PICS[CAGE] = os.path.join(OUT, "Textures", "T_Mine_Cage")
g43.PICS[LINK] = os.path.join(g43.ISLAND, "Roadside", "Textures", "T_Road_ChainLink")
C = lambda *a, **k: Swatch(CAGE, *a, **{"dens": 150.0, **k})
P = lambda *a, **k: Swatch(PROP, *a, **k)
# the old cage: boards between two uprights, rusty profiles, tread plate, tin, steel
C_BOARD = [C(a, y0, b, y1) for a, b in ((377, 408), (416, 450), (472, 496), (534, 566), (571, 602), (621, 652), (657, 688)) for y0, y1 in ((482, 579), (589, 693), (704, 799))]
C_LONG = [C(a, 482, b, 799) for a, b in ((377, 408), (416, 450), (621, 652), (657, 688))]
C_RUST = [C(780, 1590, 995, 1920), C(1120, 1215, 1500, 1535), C(1120, 1600, 1510, 1920)]
C_DEEP = [C(1692, 662, 1800, 782)]
C_TREAD = [C(453, 262, 512, 460), C(612, 262, 682, 462), C(698, 262, 758, 462), C(786, 262, 842, 462)]
C_TIN = [C(504, 1185, 622, 1530), C(504, 1558, 622, 1922), C(642, 1558, 768, 1922)]
C_BRIGHT = [C(944, 252, 964, 474)]
C_STEEL = [C(1140, 300, 1190, 478), C(1364, 508, 1384, 834), C(1391, 508, 1407, 834)]
C_HAZ = [C(181, 244, 196, 398)]
# mine timber, long boards
LONG = [Swatch(TIM, 8, 985, 66, 1920), Swatch(TIM, 86, 985, 138, 1920), Swatch(TIM, 160, 985, 218, 1920)]
PALE = [Swatch(TIM, 389, 1312, 453, 1740), Swatch(TIM, 469, 1332, 533, 1915), Swatch(TIM, 550, 1332, 608, 1915)]
# roadside
HAZ = (936, 997, 1075, 28.9)                                                       # black and yellow bars across, one pair every 28.9 points
GREEN, P_RED = [P(768, 800, 888, 960)], [P(1123, 1676, 1149, 1730)]
YEL, BLACK, CREAM = [P(185, 1655, 196, 1755)], [P(145, 545, 258, 690)], [P(1612, 892, 1680, 980)]
P_GREY, P_DEEP = [P(235, 1412, 398, 1640)], [P(552, 1205, 650, 1415), P(560, 1452, 660, 1655)]


def look(name, base=g43.look):
    """Preview materials; wire mesh and lamp glass as in Unreal"""
    m = bpy.data.materials.get(name)
    if m and m.get("mine"):
        return m
    if m:                                                                          # an empty one that came with an older FBX
        m.name = "old"
    m = made(name, base)
    m["mine"] = 1
    return m


def made(name, base):
    if name not in (GLOW, LINK):
        m = base(name)                                                             # backs of faces are not there, as in Unreal
        nt = m.node_tree
        g, k = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeMath")
        k.operation, k.inputs[0].default_value = "SUBTRACT", 1.0
        nt.links.new(next(x for x in g.outputs if x.name == "Backfacing"), k.inputs[1])
        nt.links.new(k.outputs[0], next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED").inputs["Alpha"])
        return m
    if name == LINK:
        m = base(name)
        nt = m.node_tree
        b, t = (next(x for x in nt.nodes if x.type == k) for k in ("BSDF_PRINCIPLED", "TEX_IMAGE"))
        nt.links.new(t.outputs[1], b.inputs["Alpha"])
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1.0, 0.72, 0.36, 1), 3.0
    return m


g43.look = look


class Kit(Prop):
    def __init__(self, name, lod, seed):
        super().__init__(name + ("_LOD%d" % lod if lod else ""), seed)
        self.lod, self.base = lod, seed

    def seed(self, *k):
        """The same part takes the same piece of the texture in every LOD"""
        self.rng.seed(repr((self.base,) + k))
        return self.rng

    def box(self, lo, hi, sw, c=0.0, skip="", dens=None, cap_sw=None, m=None):
        """Box, grain along its longest side. skip: faces left out, e.g. "z- x+" """
        lo, hi = Vector(lo), Vector(hi)
        size, mid = hi - lo, (lo + hi) / 2
        a = max(range(3), key=lambda i: size[i])
        up, w, h, names = {0: ((0, 0, 1), 1, 2, ("z-", "y+", "z+", "y-")), 1: ((0, 0, 1), 0, 2, ("z-", "x-", "z+", "x+")), 2: ((0, 1, 0), 0, 1, ("y-", "x+", "y+", "x-"))}[a]
        p0, p1 = mid.copy(), mid.copy()
        p0[a], p1[a] = lo[a], hi[a]
        skip = skip.split()
        n = [k for k in range(4) if names[k] in skip]
        ax = "xyz"[a]
        old = self.frame
        if m is not None:
            self.frame = old @ m
        self.bar(p0, p1, size[w], size[h], sw, up=up, c=c, skip=[2 * k for k in n] if c else n, caps=(ax + "-" not in skip, ax + "+" not in skip), dens=dens, cap_sw=cap_sw)
        self.frame = old

    def bolt(self, at, nrm, r, sw, segs=5, high=0.6, lod=0):
        if self.lod <= lod:
            self.head(at, nrm, r, sw, segs=segs, high=high)

    def quad(self, pts, uvs, slot):
        self.face([self.bm.verts.new(self.frame @ Vector(q)) for q in pts], uvs, slot)

    def one(self, pts, sw, dens=None):
        pts = [Vector(q) for q in pts]
        self.flat([self.bm.verts.new(self.frame @ q) for q in pts], pts, sw, dens)

    def link(self, pts, ax):
        """Wire mesh; ax: the axis along the wall"""
        self.quad(pts, [(q[ax] / 0.6, q[2] / 0.6) for q in pts], LINK)

    def hazard(self, p0, along, across, bars=5, slant=1.0, back=False):
        """Warning stripes from p0, `bars` pairs of bars along, leaning"""
        x0, y0, x1, per = HAZ
        a, b = Vector(along), Vector(across)
        d = per * bars / a.length
        lean = slant * b.length * d
        w = min(b.length * d, x1 - x0 - 2)
        q0 = x0 + 1 + self.u(0, x1 - x0 - 2 - w)
        P0 = Vector(p0)
        room = 6 * per - per * bars - abs(lean)
        s = 1.5 + max(0, -lean)
        assert room > -4, room
        uv = lambda i, j: ((q0 + w * j) / PX, 1 - (y0 + s + i * per * bars + lean * j) / PX)
        pts, uvs = [P0, P0 + a, P0 + a + b, P0 + b], [uv(0, 0), uv(1, 0), uv(1, 1), uv(0, 1)]
        self.quad(pts[::-1] if back else pts, uvs[::-1] if back else uvs, PROP)

    def lathe(self, prof, at, ax, sw, segs=12, caps=(False, True), dens=None):
        """prof: (radius, height along ax)"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(ax)).to_matrix().to_4x4()
        self.loft([[(r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), h) for k in range(segs)] for r, h in prof], sw, at, q, round_=True, caps=caps, dens=dens)

    def text(self, s, at, high, wide, sw, res=2):
        """Letters lying on a wall that looks to +X"""
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.space_character, c.offset, c.resolution_u = s, high * 1.35, "CENTER", "CENTER", 1.06, 0.016 * high, res
        ob = bpy.data.objects.new("t", c)
        bpy.context.scene.collection.objects.link(ob)
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
        kx, cx, cy = min(1.0, wide / (max(xs) - min(xs))), (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        sw = sw[0]
        d = (sw.long - 4) / ((max(xs) - min(xs)) * kx)
        db = min(d, (sw.wide - 4) / (max(ys) - min(ys)))
        vs = [self.bm.verts.new(self.frame @ (Vector(at) + Vector((0, (v.co.x - cx) * kx, v.co.y - cy)))) for v in me.vertices]
        for f in me.polygons:
            i = list(f.vertices)
            self.face([vs[k] for k in i], [sw.uv(2 + d * kx * (me.vertices[k].co.x - min(xs)), 2 + db * (me.vertices[k].co.y - min(ys))) for k in i], sw.slot)
        bpy.data.objects.remove(ob)

    def out(self, limit, show=()):
        """Saves; pictures: (name, direction, target, half size of what is seen)"""
        shows, kit.shoot = kit.shoot, lambda *a: None                              # the pictures come below
        self.save(limit, angle=40)
        kit.shoot = shows
        if "show" in sys.argv and (not self.lod or "lods" in sys.argv):
            ob = bpy.data.objects.new("show", self.last())
            bpy.context.scene.collection.objects.link(ob)
            for n, d, c, r in show:
                r /= math.sqrt(3)
                if "KitGround" in bpy.data.objects:
                    bpy.data.objects["KitGround"].hide_render = d[2] < 0
                    bpy.data.objects["KitGround"].location.z = min(v.co.z for v in ob.data.vertices) - 0.001
                kit.shoot("%s_%s" % (self.name[3:], n), ([c[i] - r for i in range(3)], [c[i] + r for i in range(3)]), d)
            bpy.data.objects.remove(ob)

    def last(self):
        return next(m for m in reversed(list(bpy.data.meshes)) if m.name.split(".")[0] == self.name)


# -- 1: the cage ------------------------------------------------------------------------------------------------------
OLD = "Mine/SM_MineElevator_Cage"
DX, DY = 0.435, 0.235                                                              # how far the corners of the old cage move out
WX, WY = 1.17 + DX, 1.17 + DY
RAIL_Y, RAIL_TOP = 0.52, 0.23


def rail(p, x0, x1, end0=False, end1=False):
    """The rail of build_cave_props_g43, in the metal of the cage, foot at z 0.12"""
    for sy in (1, -1):
        p.seed("rail", sy, x0)
        y = sy * RAIL_Y
        if p.lod == 2:
            p.box((x0, y - 0.03, 0.12), (x1, y + 0.03, RAIL_TOP), C_RUST, skip="z-" + ("" if end0 else " x-") + ("" if end1 else " x+"))
            continue
        half = [(0.062, 0.120), (0.062, 0.129), (0.014, 0.143), (0.014, 0.186), (0.030, 0.196), (0.030, 0.222)]
        top = [(0.030, 0.222), (0.022, RAIL_TOP), (-0.022, RAIL_TOP), (-0.030, 0.222)]
        ring = lambda q, x: [(x, y + a, z) for a, z in q]
        for q, sw in ((half, C_RUST), ([(-a, z) for a, z in half[::-1]], C_RUST), (top, C_BRIGHT)):
            p.loft([ring(q, x0), ring(q, x1)], sw, closed=False, caps=(False, False))
        for x, on in ((x0, end0), (x1, end1)):
            if on:
                for a, b in (((0.062, 0.120), (0.014, 0.143)), ((0.014, 0.143), (0.014, 0.186)), ((0.030, 0.186), (0.030, 0.225))):
                    q = [(x, y - a[0], a[1]), (x, y + a[0], a[1]), (x, y + b[0], b[1]), (x, y - b[0], b[1])]
                    p.one(q if x == x1 else q[::-1], C_DEEP)


def spring(p, a, b, r, wire, turns, sw):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = d.orthogonal().normalized()
    u = d.cross(s)
    n = turns * 7
    p.tube([a.lerp(b, k / n) + (s * math.cos(2 * PI * k / 7) + u * math.sin(2 * PI * k / 7)) * r for k in range(n + 1)], wire, sw, segs=3, caps=(False, False), dens=60)


def corrugated(p, x0, x1, y0, y1, z, sw, waves, amp=0.013):
    """Roof sheet, ridges along Y, seen from both sides"""
    sw = p.rng.choice(sw)
    n = waves * 4
    kx, ky = min(sw.dens, (sw.wide - 2) / (x1 - x0)), min(sw.dens, (sw.long - 2) / (y1 - y0))
    for s in (1, -1):
        rows = [[p.bm.verts.new(p.frame @ Vector((x0 + (x1 - x0) * i / n, y, z - (0.0 if s > 0 else 0.0025) + amp * math.sin(i * PI / 2)))) for i in range(n + 1)] for y in (y0, y1)]
        for i in range(n):
            q = [rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]]
            b0, b1 = 1 + kx * (x1 - x0) * i / n, 1 + kx * (x1 - x0) * (i + 1) / n
            uv = [sw.uv(1, b0), sw.uv(1, b1), sw.uv(1 + ky * (y1 - y0), b1), sw.uv(1 + ky * (y1 - y0), b0)]
            p.face(q if s > 0 else q[::-1], uv if s > 0 else uv[::-1], sw.slot, True)


def channel(p, lo, hi, out, sw=C_RUST, t=0.013):
    """Rolled channel, its web towards `out` ("x+", "y-" ...), flanges above and below"""
    a = "xy".index(out[0])
    if p.lod:
        p.box(lo, hi, sw)
        return
    l1, h0 = list(hi), list(lo)
    l1[2], h0[2] = lo[2] + t, hi[2] - t
    p.box(lo, l1, sw)
    p.box(h0, hi, sw)
    wl, wh = list(lo), list(hi)
    wl[2], wh[2] = lo[2] + t, hi[2] - t
    if out[1] == "+":
        wl[a], wh[a] = hi[a] - t - 0.006, hi[a] - 0.006
    else:
        wl[a], wh[a] = lo[a] + 0.006, lo[a] + t + 0.006
    p.box(wl, wh, sw, skip="z- z+")


def cage_floor(p):
    L0, far = p.lod == 0, p.lod == 2
    p.seed("under")
    for i, (x0, x1) in enumerate(((-1.60, -0.40), (-0.40, 0.40), (0.40, 1.66))):   # seen from below when the cage is up
        p.one([(x0, -1.40, 0.030), (x0, 1.40, 0.030), (x1, 1.40, 0.030), (x1, -1.40, 0.030)], [C_TIN[i]])
    if not far:
        p.one([(-1.60, -1.40, 0.052), (1.66, -1.40, 0.052), (1.66, 1.40, 0.052), (-1.60, 1.40, 0.052)], C_DEEP)
        for x in (-1.2, -0.4, 0.4, 1.2):
            p.seed("joist", x)
            p.box((x - 0.04, -1.37, 0.0), (x + 0.04, 1.37, 0.030), C_RUST, skip="z+")
    for sy in (1, -1):
        p.seed("stringer", sy)
        p.box((-1.56, sy * 0.52 - 0.080, 0.045), (1.70, sy * 0.52 + 0.080, 0.119), C_STEEL, skip="z-", dens=110)
        if far:
            a, b = sorted((sy * 0.60, sy * 1.36))
            p.one([(-1.57, a, 0.08), (1.59, a, 0.08), (1.59, b, 0.08), (-1.57, b, 0.08)], C_TREAD)
            continue
        for i in range(3):
            for j in range(2):
                p.seed("tread", sy, i, j)
                x0, y0 = -1.568 + i * 1.052, 0.606 + j * 0.380
                a, b = sorted((sy * y0, sy * (y0 + 0.374)))
                z = 0.080 - (0.0015 if (i + j) % 2 else 0.0)
                p.box((x0, a, 0.055), (x0 + 1.046, b, z), C_TREAD, skip="z-", dens=165)
                for x in (x0 + 0.045, x0 + 1.0):
                    for y in (a + 0.04, b - 0.04):
                        p.bolt((x, y, z), (0, 0, 1), 0.015, C_BRIGHT, high=0.35)
    if far:
        p.seed("mid")
        for i in range(3):
            x = -1.57 + i * 1.054
            p.one([(x, -0.44, 0.08), (x + 1.054, -0.44, 0.08), (x + 1.054, 0.44, 0.08), (x, 0.44, 0.08)], [C(377, 482, 408, 579), C(416, 589, 450, 693)])
    else:
        for i in range(17):                                                        # boards between the rails
            p.seed("board", i)
            x, dz = -1.566 + i * 0.1857, p.u(-0.003, 0.0)
            p.box((x, -0.436, 0.052), (x + 0.179, 0.436, 0.080 + dz), C_BOARD, c=0.006, skip="z- y- y+", dens=118, m=R(p.u(-0.004, 0.004)))
            for sy in (1, -1):
                p.bolt((x + 0.09 + p.u(-0.03, 0.03), sy * 0.385, 0.080 + dz), (0, 0, 1), 0.012, C_STEEL, segs=4, high=0.4)
    # edge at the open side, sloping down a little
    p.seed("nose")
    prof = [(1.700, 0.0), (1.700, 0.052), (1.690, 0.058), (1.588, 0.081), (1.588, 0.0)]
    p.loft([[(x, y, z) for x, z in prof] for y in (1.356, -1.356)], C_STEEL, skip=(3,), dens=100)
    if L0:
        for y in (-1.2, -0.75, -0.28, 0.28, 0.75, 1.2):
            p.bolt((1.635, y, 0.070), (0.22, 0, 1), 0.016, C_BRIGHT, high=0.35)
    # track
    if far:
        rail(p, -1.42, 1.70, end1=True)
    else:
        rail(p, -1.42, 0.198, end0=True)
        rail(p, 0.202, 1.70, end1=True)
        for sy in (1, -1):
            for s in (1, -1):
                y = sy * RAIL_Y + s * 0.020
                p.seed("fish", sy, s)
                p.box((0.02, y - 0.007, 0.146), (0.38, y + 0.007, 0.184), C_RUST, skip="y" + ("-" if s > 0 else "+"))
                for x in (0.07, 0.15, 0.25, 0.33):
                    p.bolt((x, y + s * 0.007, 0.165), (0, s, 0), 0.013, C_STEEL, high=0.8)
                for x in (1.45, 0.93, 0.52, -0.10, -0.58, -1.00):
                    q = sy * RAIL_Y + s * 0.062
                    p.box((x - 0.042, q - 0.016, 0.118), (x + 0.042, q + 0.016, 0.140), C_STEEL, skip="z-")
                    p.bolt((x, q, 0.140), (0, 0, 1), 0.014, C_BRIGHT, high=0.9)


def buffer_stop(p):
    far = p.lod == 2
    for sy in (1, -1):
        y = sy * 0.52
        p.seed("bufpost", sy)
        p.box((-1.555, y - 0.05, 0.08), (-1.495, y + 0.05, 0.62), C_RUST, c=0 if p.lod else 0.006, skip="z-")
        if not far:
            p.bar((-1.05, y + sy * 0.045, 0.135), (-1.47, y + sy * 0.045, 0.50), 0.014, 0.070, C_RUST, up=(0, 0, 1))         # stay down to the rail
            p.box((-1.13, y + sy * 0.045 - 0.007, 0.118), (-0.99, y + sy * 0.045 + 0.007, 0.182), C_RUST)
            for x, z in ((-1.09, 0.158), (-1.03, 0.158)):
                p.bolt((x, y + sy * 0.052, z), (0, sy, 0), 0.013, C_BRIGHT, high=0.8)
    p.seed("bufbeam")
    p.box((-1.495, -0.66, 0.30), (-1.345, 0.66, 0.545), C_BOARD, c=0 if far else 0.014, dens=80)
    p.seed("bufhaz")
    for i in range(1 if far else 2):
        w = 1.24 / (1 if far else 2)
        p.box((-1.346, -0.62 + i * w, 0.365), (-1.337, -0.62 + (i + 1) * w - 0.004, 0.480), C_HAZ, skip="x-", dens=130)
    for y in (0.52, -0.52):
        for z in (0.335, 0.512):
            p.bolt((-1.345, y, z), (1, 0, 0), 0.019, C_BRIGHT, segs=6, high=0.7)
    for y in (0.30, -0.30):
        p.seed("buf", y)
        z, n = 0.422, 6 if far else 12
        p.lathe([(0.082, 0.0), (0.082, 0.030), (0.074, 0.038)] if not far else [(0.08, 0), (0.08, 0.038)], (-1.338, y, z), (1, 0, 0), C_STEEL, n)
        if p.lod == 0:
            p.tube([(-1.31, y, z), (-1.06, y, z)], 0.024, C_BRIGHT, segs=7, caps=(False, False))
            spring(p, (-1.302, y, z), (-1.062, y, z), 0.050, 0.0105, 5, C_RUST)
        else:
            p.lathe([(0.052, 0.0), (0.052, 0.25)], (-1.31, y, z), (1, 0, 0), C_RUST, 5 if far else 8, caps=(False, False))
        p.lathe([(0.060, 0.0), (0.112, 0.012), (0.112, 0.032), (0.098, 0.044)] if not far else [(0.108, 0.0), (0.108, 0.044)], (-1.066, y, z), (1, 0, 0), C_STEEL, 14 if not far else 6, caps=(True, True))


def cage_walls(p):
    L0, far = p.lod == 0, p.lod == 2
    Z = [0.160 + 0.1772 * i for i in range(6)]
    walls = [("y", sy, 1.410, 1.575, (-0.79, 0.0, 0.79)) for sy in (1, -1)] + [("x", -1, 1.605, 1.365, (-0.69, 0.0, 0.69))]
    for ax, s, at, half, ups in walls:
        a = 1 if ax == "y" else 0

        def B(u0, u1, d0, d1, z0, z1, sw, skip="", **k):
            """u: along the wall, d: outwards from its middle; skip o / i: outside, inside, l / r: ends"""
            q0, q1 = sorted((s * (at + d0), s * (at + d1)))
            lo, hi = ((u0, q0, z0), (u1, q1, z1)) if ax == "y" else ((q0, u0, z0), (q1, u1, z1))
            o, i = (ax + "+", ax + "-") if s > 0 else (ax + "-", ax + "+")
            u = "xy"[1 - a]
            sk = " ".join({"o": o, "i": i, "l": u + "-", "r": u + "+"}.get(t, t) for t in skip.split())
            p.box(lo, hi, sw, skip=sk, **k)
        if far:                                                                    # five long boards, three pieces of mesh are enough
            for k in range(5):
                p.seed("plank", ax, s, k)
                B(-half, half, -0.013, 0.013, Z[k], Z[k + 1], C_LONG, "z- z+ l r", dens=100)
        edge = [-half] + list(ups) + [half]
        for i, (u0, u1) in enumerate(zip(edge, edge[1:])):
            for k in range(5):
                p.seed("plank", ax, s, i, k)
                if far:
                    continue
                j, w = p.u(-0.003, 0.003), p.u(0.0, 0.0010)                      # they overlap a little: no light through the wall
                B(u0, u1, -0.014 + j, 0.014 + j, Z[k] - 0.001, Z[k + 1] + 0.001 + w, C_BOARD, "l r", c=0.005 if L0 else 0.0, dens=125)
            z0, z1 = 1.090, 2.640
            c = s * at
            pts = [(u0, c, z0), (u1, c, z0), (u1, c, z1), (u0, c, z1)] if ax == "y" else [(c, u0, z0), (c, u1, z0), (c, u1, z1), (c, u0, z1)]
            p.link(pts, 1 - a)
        for z0, z1 in ((0.155, 0.200), (1.044, 1.098), (2.620, 2.724)):
            p.seed("rail", ax, s, z0)
            B(-half, half, -0.027, 0.027, z0, z1, C_RUST, "l r", c=0.004 if L0 else 0.0, dens=110)
        for u in ups:
            for d in (-1, 1):
                p.seed("up", ax, s, u, d)
                d0, d1 = sorted((d * 0.016, d * 0.031))
                B(u - 0.029, u + 0.029, d0, d1, 0.155, 2.70, C_RUST, ("i" if d > 0 else "o") + " z- z+", dens=125)
                for z in (0.25, 0.60, 0.95, 1.071) if L0 else ():
                    q = s * (at + d * 0.031)
                    p.bolt((u, q, z) if ax == "y" else (q, u, z), (0, s * d, 0) if ax == "y" else (s * d, 0, 0), 0.015, C_BRIGHT)
    if not far:
        for sy, x0, x1 in ((1, -1.32, 0.42), (-1, -1.32, 0.42)):                    # hand rails, the front third stays free for the controls
            p.seed("hand", sy)
            y = sy * 1.300
            p.tube([(x0, sy * 1.384, 1.05), (x0, y, 1.068), (x0 + 0.05, y, 1.070), (x1 - 0.05, y, 1.070), (x1, y, 1.068), (x1, sy * 1.384, 1.05)], 0.018, C_BRIGHT, segs=7 if L0 else 5, caps=(False, False), dens=110)
            for x in (x0, x1) if L0 else ():
                p.lathe([(0.036, 0.0), (0.036, 0.010)], (x, sy * 1.386, 1.05), (0, -sy, 0), C_STEEL, 8)
        for first, d in ((144, 1), (174, -1)):                                      # the old patches of tin on the outside
            for i in range(first, first + (5 if L0 else 1)):
                p.put(take(OLD, CAGE, i), T((d * -0.325, d * 0.2955, 0.03)))
    # plate for the control box on the right hand side (Unreal +Y)
    p.seed("panel")
    p.box((0.842, -1.392, 1.10), (1.545, -1.381, 1.76), [C(56, 244, 172, 400)], c=0.0 if far else 0.003, dens=165)
    for x in (0.875, 1.512):
        for z in (1.135, 1.43, 1.725):
            p.bolt((x, -1.381, z), (0, 1, 0), 0.016, C_BRIGHT)


def cage(lod=0):
    p = Kit("SM_CaveCage", lod, 45)
    L0, far = lod == 0, lod == 2
    # corners: angle iron, painted plates and bolts of the old cage
    for sx, sy, first in ((1, 1, 1), (1, -1, 20), (-1, 1, 39), (-1, -1, 58)):
        m = T((sx * DX, sy * DY, 0))
        if far:
            p.seed("post", sx, sy)
            p.box((sx * WX - 0.055, sy * WY - 0.055, 0), (sx * WX + 0.055, sy * WY + 0.055, 2.90), C_RUST, skip="z- z+")
        else:
            for i in range(3):
                p.put(take(OLD, CAGE, first + i), m, lambda v: Vector((v.x, v.y, (v.z - 0.10) * 2.90 / 2.42)))
        for k in range(4):                                                         # low y, low x, high y, high x
            if k == 1 and sx > 0:                                                  # would stand in the entrance
                continue
            f = first + 3 + 4 * k
            for i in range(f, f + (4 if L0 else 1)):
                if far and (k != 3 or sx < 0):
                    continue
                p.put(take(OLD, CAGE, i), m @ T((0, 0, -0.10 if k < 2 else 0.30)))
    # frames
    for sy in (1, -1):
        o = "y+" if sy > 0 else "y-"
        a, b = sorted((sy * (WY - 0.045), sy * (WY + 0.042)))
        for z0, z1 in ((0.0, 0.156), (2.72, 2.885)):
            p.seed("frame", sy, z0)
            channel(p, (-WX + 0.035, a, z0), (WX - 0.035, b, z1), o)
    for z0, z1 in ((0.0, 0.156), (2.72, 2.885)):
        p.seed("back", z0)
        channel(p, (-WX - 0.042, -WY + 0.035, z0), (-WX + 0.045, WY - 0.035, z1), "x-")
    p.seed("front")
    channel(p, (WX - 0.050, -WY + 0.035, 2.72), (WX + 0.030, WY - 0.035, 2.885), "x+")
    cage_floor(p)
    buffer_stop(p)
    cage_walls(p)
    # roof
    for x in (-1.2, -0.4, 0.4, 1.2) if not far else ():
        p.seed("roofbar", x)
        p.box((x - 0.025, -1.40, 2.835), (x + 0.025, 1.40, 2.886), C_RUST, c=0.004 if L0 else 0, skip="y- y+")
    for i in range(3):
        p.seed("roof", i)
        x0 = -1.665 + 1.095 * i
        z = 2.900 + 0.006 * (i % 2)
        if far:
            q = [(x0, -1.46, z), (x0 + 1.14, -1.46, z), (x0 + 1.14, 1.46, z), (x0, 1.46, z)]
            p.one(q, [C_TIN[i]])
            p.one(q[::-1], [C_TIN[i]])
        else:
            corrugated(p, x0, x0 + 1.14, -1.46, 1.46, z, [C_TIN[i]], 11 if L0 else 6)
        for y in (-1.38, -0.46, 0.46, 1.38) if L0 else ():
            for x in (x0 + 0.13, x0 + 0.96):
                p.bolt((x, y, z + 0.009), (0, 0, 1), 0.014, C_BRIGHT)
    # sign over the entrance, stripes on the posts
    n = lambda k, m: p.put(take(OLD, CAGE, k), m)
    if not far:
        n(218, T((DX, 0, 0.30)) @ S(1, 1.225, 1))
    n(219, T((DX, 0, 0.30 - 2.52 * 0.06)) @ S(1, 1.16, 1.06))
    for i, s in ((221, 1), (223, -1)):
        n(i, T((DX, s * 0.205, 0.30)))
    for i, s in ((220, 1), (222, -1)):
        if far:
            p.seed("posthaz", s)
            for z in (0.12, 1.17):
                p.box((WX + 0.056, s * WY - 0.042, z), (WX + 0.066, s * WY + 0.042, z + 1.045), C_HAZ, skip="x- z- z+ y- y+")
            continue
        for dz in (-0.345, 0.715):
            n(i, T((DX, s * DY, dz)))
    # lamp under the roof
    ml = T((-0.40, 0, 2.900)) @ S(0.8, 0.8, 0.8) @ T((0.35, 0, -2.415))
    for i in range(208 if L0 else 210, 218 if lod < 2 else 210):
        p.put(take(OLD, CAGE, i), ml)
    p.put(take(OLD, GLOW, 243), ml)
    if not far:
        p.seed("wire")
        p.tube([(-0.40, -0.03, 2.826), (-0.40, -1.33, 2.826), (-0.34, -1.372, 2.826), (1.14, -1.372, 2.826), (1.19, -1.372, 2.78), (1.19, -1.374, 1.75)], 0.011, C_STEEL, segs=5 if L0 else 3, caps=(False, False), dens=110)
        for x, z in ((1.19, 2.2), (1.19, 1.95)) if L0 else ():
            p.box((x - 0.030, -1.384, z), (x + 0.030, -1.358, z + 0.022), C_BRIGHT)
    # bridle
    eye = Vector((0, 0, 3.57))
    for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        m = T((sx * 0.40, sy * 0.25, 0.285))
        if lod < 2:
            for k in (224, 225):
                p.put(take(OLD, CAGE, k + 4 * i), m)
        p.seed("rope", i)
        c = Vector((sx * 1.50, sy * 1.35, 2.966))
        d = (eye - c).normalized()
        a, b = c + d * 0.05, eye - d * 0.055
        p.tube([a, b], 0.0145, C_STEEL, segs=(6, 4, 3)[lod], caps=(False, False), dens=150)
        if lod < 2:
            for q in (a, b - d * 0.20):
                p.tube([q, q + d * 0.02, q + d * 0.17, q + d * 0.20], 0.024, C_BRIGHT, segs=6 if L0 else 4, dens=150)
    if far:
        p.seed("hook")
        p.tube([(-0.065, 0, 3.66), (-0.060, 0, 3.765), (0.060, 0, 3.765), (0.065, 0, 3.66)], 0.020, C_STEEL, segs=3)
    for i in (240, 241, 242) if lod < 2 else (240,):
        p.put(take(OLD, CAGE, i), T((0, 0, 0.2085)))
    p.out((13500, 6000, 1300)[lod], (("front", (1.0, -0.9, 0.30), (0, 0, 1.75), 2.9), ("back", (-1.0, 0.8, 0.5), (0, 0, 1.75), 2.9), ("in", (1.0, 0.12, 0.10), (0, 0, 1.4), 1.9),
                                      ("floor", (0.75, 0.25, 0.75), (0.1, 0, 0.2), 1.6), ("under", (0.6, -0.5, -0.8), (0, 0, 0.6), 2.6), ("side", (-0.35, 1.0, 0.12), (0.3, 0, 0.5), 0.9), ("up", (0.4, 0.1, -0.5), (-0.3, 0, 2.6), 1.6)))


# -- 2: its lever -----------------------------------------------------------------------------------------------------
def arrow(p, x, z, up, w, h, sw):
    s = 1 if up else -1
    a, b, m = z - s * h / 2, z + s * h / 2, z + s * h * 0.02
    f = lambda q: q if up else q[::-1]
    p.one(f([(x, -w * 0.21, a), (x, w * 0.21, a), (x, w * 0.21, m), (x, -w * 0.21, m)]), sw)
    p.one(f([(x, -w / 2, m), (x, w / 2, m), (x, 0, b)]), sw)


def lever(lod=0):
    p = Kit("SM_CaveCage_Lever", lod, 7)
    L0, far = lod == 0, lod == 2
    p.seed("plate")
    p.box((0.0, -0.150, -0.225), (0.010, 0.150, 0.225), C_RUST, c=0.0 if far else 0.003, skip="x-", dens=150)
    # the painted box of the old cage
    m = T((0.008, 0, 0.0)) @ S(1.12, 0.735, 0.70) @ T((1.078, 0, -1.17))
    p.put(take(OLD, CAGE, 192), m)
    fx = 0.008 + 0.088 * 1.12
    p.seed("face")
    p.box((fx - 0.002, -0.098, -0.160), (fx + 0.007, 0.098, 0.160), C_STEEL[:1], c=0.0 if far else 0.002, skip="x-", dens=170)
    f = fx + 0.0072
    for y in (0.082, -0.082):
        for z in (0.144, -0.144):
            p.bolt((f, y, z), (1, 0, 0), 0.008, C_BRIGHT, segs=8, high=0.5)
    for y in (0.132, -0.132):
        for z in (0.205, -0.205):
            p.bolt((0.010, y, z), (1, 0, 0), 0.013, C_BRIGHT, segs=6, high=0.75)
            p.bolt((0.0098, y, z), (1, 0, 0), 0.0175, C_STEEL, segs=8, high=0.12)
    # arrows and the slot between them
    for up in (True, False):
        p.seed("arrow", up)
        arrow(p, f + 0.0012 * (1 + 2 * lod), 0.104 if up else -0.104, up, 0.096, 0.082, YEL)
    p.seed("slot")
    if not far:
        p.one([(f + 0.0008, -0.013, -0.054), (f + 0.0008, 0.013, -0.054), (f + 0.0008, 0.013, 0.054), (f + 0.0008, -0.013, 0.054)], BLACK)
        for y in (0.017, -0.017):                                                  # cheeks of the slot
            p.box((f - 0.001, y - 0.004, -0.060), (f + 0.014, y + 0.004, 0.060), C_BRIGHT, skip="x-")
    if L0:                                                                         # hinges and hasp of the box
        for z in (0.110, -0.110):
            p.seed("hinge", z)
            p.tube([(0.088, 0.1285, z - 0.026), (0.088, 0.1285, z + 0.026)], 0.0062, C_BRIGHT, segs=8)
            p.box((0.050, 0.1245, z - 0.021), (0.086, 0.1285, z + 0.021), C_STEEL, skip="y-")
            for q in (-0.011, 0.011):
                p.bolt((0.066, 0.1285, z + q), (0, 1, 0), 0.0045, C_BRIGHT)
        p.seed("hasp")
        p.box((0.045, -0.1295, -0.020), (0.098, -0.1245, 0.020), C_STEEL, skip="y+")
        p.ring([(0.074, -0.131 - 0.013 * math.sin(PI * k / 4) if k < 5 else -0.131, 0.012 * math.cos(PI * k / 4)) for k in range(5)], 0.0025, C_BRIGHT, segs=4)
    # the handle: hub, bent flat bar, shaft, red knob; stands in the middle, a little up
    a, b = Vector((f - 0.005, 0, 0.0)), Vector((0.196, 0, 0.020))
    p.tube([a, a.lerp(b, 0.35), b], 0.0105, C_BRIGHT, segs=(10, 5, 3)[lod], caps=(False, False), r1=0.0085)
    if L0:
        p.lathe([(0.019, 0.0), (0.019, 0.010), (0.013, 0.018)], a + (b - a) * 0.22, b - a, C_STEEL, 8, caps=(False, False))
    ax = (b - a).normalized()
    r, seg = 0.030, (18, 9, 5)[lod]
    ts = {0: (-1.15, -0.85, -0.55, -0.25, 0.05, 0.35, 0.65, 0.95, 1.25), 1: (-1.1, -0.4, 0.3, 1.0), 2: (-1.0, 0.0, 1.0)}[lod]
    c = b + ax * 0.023
    sw = Swatch(PROP, *P_RED[0].box, dens=200)
    p.lathe([(r * math.cos(t), r * math.sin(t)) for t in ts], c, ax, [sw], seg, caps=(True, True))
    # pilot light in a small cage on the head of the box, cable gland and pipe stub
    if not far:
        zt = 0.189
        p.lathe([(0.030, 0.0), (0.030, 0.012), (0.024, 0.016)], (0.055, 0.065, zt - 0.002), (0, 0, 1), C_STEEL, 10 if L0 else 6)
        q = T((0.055, 0.065, zt + 0.012))
        g = [[p.bm.verts.new(q @ Vector((r * math.cos(2 * PI * k / 8), r * math.sin(2 * PI * k / 8), h))) for k in range(8)] for r, h in ((0.019, 0.0), (0.019, 0.014), (0.011, 0.023))]
        for s, t in zip(g, g[1:]):
            for k in range(8):
                p.face((s[k], s[(k + 1) % 8], t[(k + 1) % 8], t[k]), [(0.5, 0.5)] * 4, GLOW, True)
        p.face(g[-1], [(0.5, 0.5)] * 8, GLOW, True)
        for k in range(2) if L0 else ():
            u = Vector((math.cos(k * PI / 2 + 0.4), math.sin(k * PI / 2 + 0.4), 0)) * 0.025
            o = Vector((0.055, 0.065, zt + 0.010))
            p.tube([o - u, o - u * 0.92 + Vector((0, 0, 0.016)), o + Vector((0, 0, 0.0255)), o + u * 0.92 + Vector((0, 0, 0.016)), o + u], 0.0022, C_BRIGHT, segs=3, caps=(False, False))
        p.tube([(0.050, -0.060, zt - 0.004), (0.050, -0.060, 0.225)], 0.012, C_STEEL, segs=8 if L0 else 5)
        p.lathe([(0.019, 0.0), (0.019, 0.014), (0.015, 0.018)], (0.050, -0.060, zt - 0.003), (0, 0, 1), C_BRIGHT, 6)
    p.out((1250, 520, 160)[lod], (("a", (1.0, 0.75, 0.35), (0.10, 0, 0), 0.30), ("b", (1.0, -0.15, 0.05), (0.10, 0, 0), 0.30), ("side", (0.2, -1.0, 0.3), (0.10, 0, 0), 0.30)))


# -- 3: the upper platform --------------------------------------------------------------------------------------------
def deck(lod=0):
    p = Kit("SM_CaveStation_Deck", lod, 19)
    L0, far = lod == 0, lod == 2
    X0, X1, Y, ZT = 1.76, 6.40, 3.30, 0.080
    p.seed("dark")
    p.one([(X0 + 0.02, -Y, 0.02), (X1, -Y, 0.02), (X1, Y, 0.02), (X0 + 0.02, Y, 0.02)], [Swatch(PROP, *BLACK[0].box, dens=20)])
    rows, w = 18, (X1 - 0.006 - (X0 + 0.146)) / 18
    for i in range(rows):
        x = X0 + 0.146 + i * w
        cut = [-Y + 0.02, -1.10, 1.10, Y - 0.02] if i % 2 else [-Y + 0.02, -2.20, 0.0, 2.20, Y - 0.02]
        if far:
            if i % 3 == 0:
                for y0, y1 in ((-Y, 0), (0, Y)):
                    p.seed("far", i, y0)
                    p.one([(x, y0, ZT), (x + 3 * w, y0, ZT), (x + 3 * w, y1, ZT), (x, y1, ZT)], LONG, dens=230)
            continue
        for j, (y0, y1) in enumerate(zip(cut, cut[1:])):
            p.seed("board", i, j)
            new = p.rng.random() < 0.16                                            # a few newer ones
            t, tilt, dz = 0.05, p.u(-0.010, 0.010), p.u(-0.005, 0.0)
            f = T((x + w / 2, 0, ZT - t / 2 + dz)) @ R(tilt * 0.8, "Y") @ R(p.u(-0.0015, 0.0015))
            old, p.frame = p.frame, f
            if L0:
                p.timber((0, y0 + 0.003, 0), (0, y1 - 0.003, 0), w - 0.007, t, PALE if new else LONG, n=2, rough=0.003, c=0.006, no_bottom=True)
            else:
                p.box((-w / 2 + 0.004, y0 + 0.003, -t / 2), (w / 2 - 0.004, y1 - 0.003, t / 2), PALE if new else LONG, skip="z- y- y+")
            for y in (y0 + 0.05, y1 - 0.05) if L0 else ():
                for sx in (1, -1):
                    q, r = Vector((sx * w * 0.30 + p.u(-0.02, 0.02), y + p.u(-0.012, 0.012), t / 2 + 0.0035)), 0.0085
                    p.one([q + Vector((r * math.cos(a), r * math.sin(a), 0)) for a in (0.3, 1.87, 3.44, 5.01)], [IRON[0]] if j % 2 else [RUST[0]], 300)
            p.frame = old
    # striped steel edge towards the shaft
    for i in range(7):
        p.seed("edge", i)
        y0, y1 = -Y + i * 2 * Y / 7, -Y + (i + 1) * 2 * Y / 7 - 0.003
        z = 0.086
        p.hazard((X0, y0, z), (0, y1 - y0, 0), (0.142, 0, 0), back=True)
        p.hazard((X0, y0, z), (0, y1 - y0, 0), (0, 0, -0.112), slant=-1.0)
        if not far:
            p.one([(X0 + 0.142, y0, z - 0.02), (X0 + 0.142, y1, z - 0.02), (X0 + 0.142, y1, z), (X0 + 0.142, y0, z)], RUST)
        for y in (y0 + 0.10, y1 - 0.10):
            p.bolt((X0 + 0.105, y, z), (0, 0, 1), 0.017, IRON, high=0.4)
    # beams under it, seen from the shaft and at the sides
    p.seed("beam")
    p.box((X0 + 0.012, -Y, -0.14), (X0 + 0.16, Y, 0.0), LONG, skip="z+", dens=140)
    # kerb on three sides, open in the middle of the far side
    for sy in (1, -1):
        for k in range(1 if far else 2):
            p.seed("kerb", sy, k)
            L = (X1 - X0 - 0.16) / (1 if far else 2)
            x0 = X0 + 0.16 + k * L
            a = (x0, sy * (Y - 0.07), 0.03)
            b = (x0 + L - 0.004, sy * (Y - 0.07), 0.03)
            if L0:
                p.timber(a, b, 0.128, 0.34, LONG, n=3, rough=0.006, c=0.016)
            else:
                p.bar(a, b, 0.14, 0.34, LONG, skip=(0,))
        p.seed("kerbx", sy)
        a, b = (X1 - 0.07, sy * 1.42, 0.03), (X1 - 0.07, sy * (Y - 0.141), 0.03)
        a, b = (a, b) if sy > 0 else (b, a)
        if L0:
            p.timber(a, b, 0.128, 0.34, LONG, n=3, rough=0.006, c=0.016)
        else:
            p.bar(a, b, 0.14, 0.34, LONG, skip=(0,))
        for x in (X0 + 0.42, X0 + 0.16 + (X1 - X0 - 0.16) / 2, X1 - 0.30) if L0 else ():       # iron straps over the kerb
            p.seed("strap", sy, x)
            y0, y1 = sorted((sy * (Y - 0.146), sy * (Y - 0.0005)))
            p.box((x - 0.030, y0, 0.07), (x + 0.030, y1, 0.209), IRON, skip="z-", dens=200)
            for q in (-0.036, 0.036):
                p.bolt((x, sy * (Y - 0.07) + q, 0.209), (0, 0, 1), 0.012, RUST)
            p.bolt((x, sy * (Y - 0.146), 0.14), (0, -sy, 0), 0.012, RUST)
    p.seed("sill")
    p.box((X1 - 0.10, -1.42, -0.14), (X1, 1.42, 0.074), LONG, skip="z-")
    # guard rails left and right of the entrance to the cage
    xr = X0 + 0.215
    for sy in (1, -1):
        ys = [1.450, 2.303, 3.155]
        for k, y in enumerate(ys):
            p.seed("post", sy, k)
            y *= sy
            h = 1.17 if k != 1 else 1.13
            if L0:
                p.timber((xr, y, 0.06), (xr, y, h), 0.105, 0.105, PALE, n=2, rough=0.004, c=0.012, up=(0, 1, 0))
            else:
                p.box((xr - 0.052, y - 0.052, 0.07), (xr + 0.052, y + 0.052, h), PALE, skip="z-")
            if not far:                                                            # shoe
                p.box((xr - 0.062, y - 0.062, 0.07), (xr + 0.062, y + 0.062, 0.215), IRON, skip="z-", dens=200)
                p.box((xr - 0.095, y - 0.095, 0.07), (xr + 0.095, y + 0.095, 0.094), IRON, skip="z-", dens=200)
            for s in (1, -1):
                p.bolt((xr + s * 0.062, y, 0.165), (s, 0, 0), 0.013, RUST)
                for t in (s,):
                    p.bolt((xr + s * 0.078, y + t * 0.078, 0.094), (0, 0, 1), 0.011, RUST)
        for z, r in ((1.075, 0.024), (0.67, 0.020)):
            p.seed("pipe", sy, z)
            p.tube([(xr, sy * (ys[0] - 0.075), z), (xr, sy * ys[1], z), (xr, sy * (ys[2] + 0.075), z)], r, RUST[:1], segs=(8, 5, 3)[lod], dens=140)
            for y in ys if L0 else ():
                for s in (1, -1):
                    p.lathe([(r + 0.013, 0.0), (r + 0.013, 0.012)], (xr, sy * y + s * 0.0525, z), (0, s, 0), IRON, 6)
        p.seed("toe", sy)
        a, b = sorted((sy * (ys[0] + 0.06), sy * (ys[2] - 0.06)))
        p.box((xr - 0.018, a, 0.095), (xr + 0.018, b, 0.29), PALE, c=0.006 if L0 else 0.0, skip="z- y- y+")
        # striped tin round the post at the entrance
        if not far:
            y = sy * ys[0]
            for (ox, oy), (ux, uy) in (((-1, -1), (1, 0)), ((1, -1), (0, 1)), ((1, 1), (-1, 0)), ((-1, 1), (0, -1))):
                e = 0.0565
                p.hazard((xr + ox * e, y + oy * e, 0.76), (0, 0, 0.27), (ux * 2 * e, uy * 2 * e, 0), bars=2, back=True)
    # patches of sheet iron on the worn places
    for k, (x, y, a, sx, sy, sw) in enumerate(((3.05, -0.55, 0.05, 0.62, 0.40, P_GREY), (4.62, 1.75, -0.09, 0.50, 0.66, P_DEEP), (5.35, -2.05, 0.30, 0.46, 0.36, P_GREY), (2.55, 2.15, -0.04, 0.38, 0.30, P_DEEP))):
        if far:
            break
        p.seed("patch", k)
        m = T((x, y, 0)) @ R(a)
        p.box((-sx / 2, -sy / 2, 0.06), (sx / 2, sy / 2, ZT + 0.0075), sw, skip="z-", m=m, dens=260)
        for i in (-1, 1):
            for j in (-1, 0, 1) if max(sx, sy) > 0.45 else (-1, 1):
                q = (i * (sx / 2 - 0.035), j * (sy / 2 - 0.035)) if sy > sx else (j * (sx / 2 - 0.035), i * (sy / 2 - 0.035))
                p.bolt(m @ Vector((q[0], q[1], ZT + 0.0075)), (0, 0, 1), 0.011, P_STEEL, high=0.4)
    p.out((4300, 1700, 420)[lod], (("cage", (-1.0, -0.55, 0.55), (3.9, 0, 0.2), 3.6), ("land", (1.0, 0.6, 0.6), (4.0, 0, 0.2), 3.6), ("near", (-0.7, 0.8, 0.6), (2.2, 2.0, 0.5), 1.3), ("toe", (-0.7, 0.8, 0.6), (1.9, 2.0, 0.1), 0.30), ("foot", (0.7, -0.8, 0.6), (2.0, 1.5, 0.1), 0.40), ("top", (-0.35, 0.1, 1.0), (3.0, -0.4, 0.1), 1.5)))


# -- 4: the stand that empties the hopper -----------------------------------------------------------------------------
AXIS = (-0.62, 0.0, 0.62)


def chute(lod=0):
    p = Kit("SM_CaveChute", lod, 31)
    L0, far = lod == 0, lod == 2

    def beam(tag, a, b, w, h, sw, up=(0, 0, 1), n=3, skip=()):
        p.seed(tag)
        if L0:
            p.timber(a, b, w, h, sw, n=n, rough=0.005, c=0.014, up=up)
        else:
            p.bar(a, b, w, h, sw, up=up, skip=skip)
    XB = -1.60                                                                     # the posts behind
    for sy in (1, -1):
        beam(("sill", sy), (XB - 0.10, sy * 0.72, 0.065), (0.65, sy * 0.72, 0.065), 0.15, 0.13, LONG, n=5, skip=(0,))
        beam(("top", sy), (-0.74, sy * 0.72, 0.485), (0.63, sy * 0.72, 0.485), 0.125, 0.115, PALE, n=4)
        for x in (-0.60, 0.56):
            beam(("leg", sy, x), (x, sy * 0.72, 0.12), (x, sy * 0.72, 0.435), 0.12, 0.12, PALE, up=(0, 1, 0), n=2)
        beam(("brace", sy), (-0.50, sy * 0.72, 0.14), (0.05, sy * 0.72, 0.43), 0.055, 0.080, LONG, n=2) if not far else None
        beam(("mast", sy), (XB, sy * 0.72, 0.12), (XB, sy * 0.72, 1.60), 0.115, 0.115, PALE, up=(0, 1, 0), n=4)
        if not far:                                                                # iron corners with bolts
            for x in (-0.60, 0.56):
                y0 = sy * 0.787
                for z0, z1 in ((0.05, 0.22), (0.36, 0.53)):
                    p.seed("iron", sy, x, z0)
                    a, b = sorted((sy * 0.779, sy * 0.795))
                    p.box((x - 0.055, a, z0), (x + 0.055, b, z1), IRON, skip="y" + ("-" if sy > 0 else "+"), dens=220)
                    for z in (z0 + 0.035, z1 - 0.035):
                        p.bolt((x, y0 + sy * 0.008, z), (0, sy, 0), 0.015, RUST)
            p.seed("strut", sy)
            p.bar((XB + 0.02, sy * 0.675, 1.02), (-0.72, sy * 0.675, 0.46), 0.012, 0.055, IRON, up=(0, 0, 1))           # flat iron from the mast to the frame
            for q in ((XB + 0.02, 0.985 + 0.02), (-0.745, 0.485)):
                p.bolt((q[0], sy * 0.669, q[1]), (0, -sy, 0), 0.014, RUST)
            p.seed("shoe", sy)                                                     # masts: iron shoes below, knees below the head
            p.box((XB - 0.066, sy * 0.72 - 0.066, 0.12), (XB + 0.066, sy * 0.72 + 0.066, 0.30), IRON, skip="z-", dens=200)
            for z in (0.165, 0.255):
                for nx, ny in ((1, 0), (0, sy)):
                    p.bolt((XB + nx * 0.066, sy * 0.72 + ny * 0.066, z), (nx, ny, 0), 0.015, RUST, segs=6)
            for z in (1.56, 1.635):
                p.bolt((XB + 0.066, sy * 0.72, z), (1, 0, 0), 0.016, RUST, segs=6)
        # bearing of the cradle
        x, _, z = AXIS
        p.seed("bearing", sy)
        a, b = sorted((sy * 0.665, sy * 0.775))
        p.box((x - 0.105, a, 0.538), (x + 0.105, b, 0.566), IRON, skip="z-", dens=220)
        if not far:
            prof = [(x - 0.070, 0.566), (x + 0.070, 0.566), (x + 0.056, 0.635), (x + 0.032, 0.668), (x - 0.032, 0.668), (x - 0.056, 0.635)]
            p.loft([[(u, a + 0.018, v) for u, v in prof[::-1]], [(u, b - 0.018, v) for u, v in prof[::-1]]], IRON, dens=220)
            for s in (1, -1):
                p.bolt((x + s * 0.086, sy * 0.72, 0.566), (0, 0, 1), 0.015, RUST, segs=6, high=0.9)
        p.tube([(x, sy * 0.565, z), (x, sy * (0.848 if sy > 0 else 0.80), z)], 0.023, STEEL if L0 else RUST, segs=(8, 6, 4)[lod], caps=(True, True))
    beam("front", (0.56, -0.655, 0.475), (0.56, 0.655, 0.475), 0.13, 0.125, PALE, n=4)
    beam("rear", (-0.60, -0.655, 0.455), (-0.60, 0.655, 0.455), 0.12, 0.12, PALE, n=3)
    beam("floor", (0.56, -0.645, 0.075), (0.56, 0.645, 0.075), 0.12, 0.11, LONG, n=3)
    if not far:
        for y in (-0.40, 0.40):                                                    # rubber the cradle comes down on
            p.seed("pad", y)
            p.box((0.505, y - 0.07, 0.536), (0.615, y + 0.07, 0.549), BLACK, skip="z-")
    for i in range(2):                                                             # stripes on the front
        p.seed("stripe", i)
        y0 = -0.62 + 0.62 * i
        x = 0.6345 if not far else 0.632
        p.hazard((x, y0, 0.435), (0, 0.616, 0), (0, 0, 0.085), bars=4)
        for q in ((x, y0 + 0.05, 0.435), (x, y0 + 0.566, 0.52)) if L0 else ():
            p.bolt((x, q[1], 0.4775), (1, 0, 0), 0.011, P_STEEL)
    # hand wheel on the shaft (Unreal -Y side)
    x, _, z = AXIS
    wy, wr, n = 0.832, 0.185, (22, 10, 6)[lod]
    p.seed("wheel")
    if not far:
        p.ring([(x + wr * math.cos(2 * PI * k / n), wy, z + wr * math.sin(2 * PI * k / n)) for k in range(n)], 0.0125, [Swatch(TIM, *RED[0].box, dens=140)], segs=5 if L0 else 3)
        p.lathe([(0.040, -0.024), (0.040, 0.024), (0.030, 0.032)], (x, wy, z), (0, 1, 0), RED, 8, caps=(True, True))
        for k in range(4):
            a = k * PI / 2 + 0.5
            d = Vector((math.cos(a), 0, math.sin(a)))
            p.bar(Vector((x, wy, z)) + d * 0.030, Vector((x, wy, z)) + d * (wr - 0.004), 0.013, 0.026, RED, up=(0, 1, 0), caps=(False, False), w1=0.011, h1=0.018)
        p.tube([(x + wr * math.cos(1.3), wy, z + wr * math.sin(1.3)), (x + wr * math.cos(1.3), wy + 0.017, z + wr * math.sin(1.3))], 0.010, STEEL, segs=6)
    # funnel: back higher than the front, walls with thickness
    lean = 0.301                                                                   # the sides are flat: y grows by this much with the height
    ys = lambda z: 0.36 + lean * (z - 0.05)
    rim = [(-0.705, ys(0.5), 0.500), (-1.525, ys(0.98), 0.980), (-1.525, -ys(0.98), 0.980), (-0.705, -ys(0.5), 0.500)]
    low = [(-0.930, 0.360, 0.050), (-1.360, 0.360, 0.050), (-1.360, -0.360, 0.050), (-0.930, -0.360, 0.050)]
    c = Vector((-1.12, 0, 0))
    inn = lambda q, t: [Vector((v[0] + (t if v[0] < c.x else -t), v[1] - math.copysign(t, v[1]), v[2])) for v in q]
    t = 0.014
    p.seed("fun")
    for k in range(4):
        j = (k + 1) % 4
        p.one([low[k], low[j], rim[j], rim[k]], P_GREY, 170)
    p.seed("fin")
    for k in range(4):
        j = (k + 1) % 4
        a, b = inn(low, t), inn(rim, t)
        p.one([a[j], a[k], b[k], b[j]], P_DEEP, 190)
    o, i_ = rim, inn(rim, t)
    if not far:
        for k in range(4):                                                         # rolled rim
            j = (k + 1) % 4
            p.seed("rim", k)
            a, b = (Vector(o[k]) + i_[k]) / 2, (Vector(o[j]) + i_[j]) / 2
            e = (b - a).normalized() * 0.014
            p.bar(a - e, b + e, 0.040, 0.030, RUST, up=(0, 0, 1), dens=170)
        for sy in (1, -1):                                                         # ribs on the sides
            for f in (0.30, 0.72):
                a, b = Vector(low[0]).lerp(Vector(low[1]), f), Vector(rim[0]).lerp(Vector(rim[1]), f)
                a.y, b.y = a.y * sy, b.y * sy
                nrm = Vector((0, sy, -lean)).normalized()
                p.seed("rib", sy, f)
                p.bar(a + nrm * 0.010, a.lerp(b, 0.955) + nrm * 0.010, 0.045, 0.022, IRON, up=nrm, dens=200)
                for h in (0.25, 0.55, 0.85):
                    p.bolt(a.lerp(b, h) + nrm * 0.021, nrm, 0.012, RUST)
        for y in (-0.30, 0.30):
            a, b = Vector((-1.360, y * 0.55, 0.05)), Vector((-1.525, y, 0.98))
            p.seed("ribb", y)
            p.bar(a + Vector((-0.010, 0, 0)), b + Vector((-0.010, 0, -0.02)), 0.045, 0.022, IRON, up=(-1, 0, 0), dens=200)
        p.seed("patch")                                                            # worn plate where the ore falls
        q0, q1 = inn(low, t), inn(rim, t)
        w = [Vector(q0[1]).lerp(Vector(q1[1]), 0.30), Vector(q0[2]).lerp(Vector(q1[2]), 0.30), Vector(q0[2]).lerp(Vector(q1[2]), 0.86), Vector(q0[1]).lerp(Vector(q1[1]), 0.86)]
        m = sum(w, Vector()) / 4
        w = [m + (v - m) * 0.88 + Vector((0.006, 0, 0)) for v in w]
        p.one([w[1], w[0], w[3], w[2]], STEEL, 160)
        for v in w:
            p.bolt(m + (v - m) * 0.92 + Vector((0.001, 0, 0)), (1, 0, 0.15), 0.013, RUST)
    # collar on the ground, darkness in it
    p.seed("collar")
    for lo, hi in (((-1.47, -0.47, 0.0), (-1.36, 0.47, 0.10)), ((-0.93, -0.47, 0.0), (-0.82, 0.47, 0.10)), ((-1.36, 0.36, 0.0), (-0.93, 0.47, 0.10)), ((-1.36, -0.47, 0.0), (-0.93, -0.36, 0.10))):
        p.box(lo, hi, IRON, skip="z-", dens=170)
    p.one([(-1.36, -0.36, 0.056), (-0.93, -0.36, 0.056), (-0.93, 0.36, 0.056), (-1.36, 0.36, 0.056)], [Swatch(PROP, *BLACK[0].box, dens=90)])
    # sign between the masts
    p.seed("sign")
    xs = XB + 0.066
    p.box((xs - 0.004, -0.70, 1.205), (xs + 0.012, 0.70, 1.515), GREEN, c=0.0 if far else 0.003, skip="", dens=150)
    for q in (-1, 1) if not far else ():                                           # frame of the plate
        p.box((xs + 0.010, -0.705, 1.360 + q * 0.150 - 0.010), (xs + 0.019, 0.705, 1.360 + q * 0.150 + 0.010), RUST, skip="x-", dens=150)
        p.box((xs + 0.010, q * 0.695 - 0.010, 1.21), (xs + 0.019, q * 0.695 + 0.010, 1.51), RUST, skip="x- z- z+", dens=150)
        for z in (1.25, 1.47):
            p.bolt((xs + 0.012, q * 0.655, z), (1, 0, 0), 0.014, P_STEEL)
    p.text("ORTAK KASA", (xs + 0.0145 + 0.002 * lod, 0, 1.360), 0.165, 1.18, CREAM, res=(5, 3, 1)[lod])
    # dial on top
    beam("head", (XB, -0.80, 1.635), (XB, 0.80, 1.635), 0.13, 0.10, PALE, n=4)
    dc, dr, seg = Vector((XB + 0.075, 0, 1.880)), 0.205, (24, 14, 8)[lod]
    p.seed("dial")
    p.lathe([(dr - 0.03, -0.135), (dr, -0.115), (dr, 0.004), (dr - 0.022, 0.006), (dr - 0.024, -0.010)] if not far else [(dr, -0.115), (dr, 0.002)], dc, (1, 0, 0), IRON, seg, caps=(True, False), dens=200)
    fr = dr if far else dr - 0.023
    pts = [dc + Vector((0.002 if far else -0.0095, fr * math.cos(2 * PI * k / seg), fr * math.sin(2 * PI * k / seg))) for k in range(seg)]
    p.one(pts, CREAM, 165)
    xf = dc.x - 0.0085 + (0.0035 * lod if not far else 0.0145)
    if not far:
        for k in range(13 if L0 else 5):                                           # marks from 0 to 12
            a = math.radians(225 - 270 * k / (12 if L0 else 4))
            e, s = Vector((0, math.cos(a), math.sin(a))), Vector((0, math.sin(a), -math.cos(a)))
            big = k % 3 == 0 or not L0
            r0, r1, h = (0.128 if big else 0.145), 0.168, (0.0055 if big else 0.003)
            q = Vector((xf, dc.y, dc.z))
            p.one([q + e * r0 + s * h, q + e * r1 + s * h, q + e * r1 - s * h, q + e * r0 - s * h], BLACK, 200)
        a = math.radians(225 - 270 * 0.22)
        e, s = Vector((0, math.cos(a), math.sin(a))), Vector((0, math.sin(a), -math.cos(a)))
        q = Vector((xf + 0.004, dc.y, dc.z))
        p.one([q - e * 0.045 + s * 0.011, q + e * 0.150, q - e * 0.045 - s * 0.011], P_RED, 300)
        p.lathe([(0.018, 0.0), (0.016, 0.010)], (xf, dc.y, dc.z), (1, 0, 0), IRON, 8)
        p.seed("neck")
        p.box((XB - 0.045, -0.055, 1.67), (XB + 0.045, 0.055, 1.71), IRON, skip="z-", dens=200)
        p.tube([(XB - 0.02, 0, 1.60), (XB - 0.02, 0, 1.00), (XB + 0.045, 0, 0.93)], 0.014, STEEL, segs=6 if L0 else 4)              # pull rod to the funnel
    p.out((4700, 2100, 560)[lod], (("front", (1.0, -0.8, 0.45), (-0.5, 0, 0.95), 1.45), ("back", (-1.0, -0.8, 0.45), (-0.5, 0, 0.95), 1.45), ("wheel", (0.6, 1.0, 0.7), (-0.6, 0, 0.7), 1.2), ("sign", (1, 0.0, 0.1), (-1.5, 0, 1.55), 0.85)))


def cradle(lod=0):
    p = Kit("SM_CaveChute_Cradle", lod, 37)
    L0, far = lod == 0, lod == 2
    n = 7
    if far:
        p.seed("bed")
        for i in range(2):
            p.box((0.02 + 0.60 * i, -0.47, -0.04), (0.62 + 0.60 * i, 0.47, 0.0), PALE, skip="x- x+ y- y+", dens=200)
    else:
        for i in range(n):                                                         # boards of the bed
            p.seed("board", i)
            x = 0.022 + i * 0.172
            p.box((x, -0.485, -0.036), (x + 0.167, 0.485, -0.004 - p.u(0.0, 0.002)), PALE if i % 3 else LONG, c=0.006 if L0 else 0, skip="" if L0 else "y- y+")
            for y in (-0.40, 0.40):
                p.bolt((x + 0.083, y, -0.0045), (0, 0, 1), 0.011, IRON, segs=5, high=0.35)
        for y in (-0.21, 0.21):                                                    # bare iron strips the hopper slides on
            p.seed("strip", y)
            p.box((0.02, y - 0.026, -0.006), (1.226, y + 0.026, 0.0), STEEL, skip="z-", dens=230)
            for x in (0.09, 0.44, 0.79, 1.14):
                p.bolt((x, y, 0.0), (0, 0, 1), 0.009, IRON, high=0.2)
    for sy in (1, -1):
        y = sy * 0.40
        p.seed("beam", sy)
        if L0:                                                                     # channel below
            a, b = sorted((sy * 0.36, sy * 0.44))
            p.box((0.02, a, -0.068), (1.225, b, -0.058), IRON, dens=170)
            p.box((0.02, sorted((sy * 0.36, sy * 0.372))[0], -0.058), (1.225, sorted((sy * 0.36, sy * 0.372))[1], -0.036), IRON, skip="z+ z-", dens=170)
        else:
            p.box((0.02, y - 0.04, -0.068), (1.225, y + 0.04, -0.036), IRON, skip="z+", dens=170)
        # cheeks: angle iron, its upper edge flares out so that the hopper finds its place
        p.seed("cheek", sy)
        prof = [(0.500, -0.066), (0.514, -0.066), (0.514, 0.050), (0.560, 0.098), (0.550, 0.108), (0.500, 0.058)]
        q = [[(x, sy * u, v) for u, v in prof] for x in (0.0, 1.235)]
        q = q if sy > 0 else [r[::-1] for r in q]
        p.loft(q, IRON[:1], dens=165) if not far else p.box((0.0, min(sy * 0.50, sy * 0.545), -0.066), (1.235, max(sy * 0.50, sy * 0.545), 0.10), IRON[:1], dens=165)
        for x in (0.20, 0.42, 0.90, 1.04, 1.19):
            p.bolt((x, sy * 0.514, -0.030), (0, sy, 0), 0.014, RUST, segs=6, high=0.6)
        for x in (0.30, 0.96) if not far else ():                                  # gussets that keep the flare from bending
            g = [(sy * 0.514, -0.010), (sy * 0.514, 0.050), (sy * 0.555, 0.093), (sy * 0.553, 0.080)]
            g = [[(x + dx, u, v) for u, v in g] for dx in (-0.004, 0.004)]
            p.loft(g if sy < 0 else [r[::-1] for r in g], IRON, dens=200)
        if not far:                                                                # hinge eyes round the shaft
            p.seed("eye", sy)
            pts = [(-0.040, -0.012), (-0.026, -0.036), (0.05, -0.062), (0.14, -0.062), (0.14, 0.0), (0.05, 0.026), (0.022, 0.042), (-0.022, 0.042), (-0.040, 0.020)]
            a, b = sorted((sy * 0.515, sy * 0.545))
            if not L0:
                pts = [(-0.036, -0.030), (0.14, -0.062), (0.14, 0.0), (0.0, 0.042)]
            p.loft([[(u, b, v) for u, v in pts][::-1], [(u, a, v) for u, v in pts][::-1]][::-1], IRON, dens=220)
            p.lathe([(0.036, 0.0), (0.036, 0.014), (0.030, 0.018)] if L0 else [(0.036, 0.0), (0.036, 0.014)], (0, sy * 0.545, 0), (0, sy, 0), RUST, 10 if L0 else 6)
            # hooks that hold the hopper when it tips
            y = sy * 0.26
            p.box((0.0, y - 0.045, -0.036), (0.016, y + 0.045, 0.062), IRON, dens=220)
            p.box((0.0, y - 0.045, 0.062), (0.034, y + 0.045, 0.074), IRON, dens=220)
            # clamps: a red hand lever each side
            x = 0.62
            p.box((x - 0.050, min(sy * 0.514, sy * 0.545), 0.010), (x + 0.050, max(sy * 0.514, sy * 0.545), 0.036), IRON, dens=220)
            p.bar((x + 0.02, sy * 0.540, 0.028), (x + 0.20, sy * 0.548, 0.052), 0.016, 0.024, P_RED, w1=0.012, h1=0.018)
    for x in (0.10, 1.13):
        p.seed("cross", x)
        p.box((x - 0.035, -0.50, -0.066), (x + 0.035, 0.50, -0.038), IRON, skip="z+ y- y+", dens=170) if x > 0.5 or not far else None
    if not far:                                                                    # bar to lift it by
        p.seed("grip")
        p.box((1.225, -0.50, -0.066), (1.237, 0.50, -0.002), IRON, dens=170)
        for y in (-0.22, 0.22):
            p.bolt((1.2365, y * 1.75, -0.034), (1, 0, 0), 0.0045, RUST, high=0.5)
    p.out((1700, 760, 180)[lod], (("top", (1.0, -0.9, 0.7), (0.6, 0, 0), 0.82), ("under", (-0.9, 0.8, -0.6), (0.6, 0, 0), 0.82), ("hinge", (-0.7, -1.0, 0.45), (0.15, -0.4, 0), 0.35)))


# -- pictures of everything together ----------------------------------------------------------------------------------
def scene():
    def load(n, m=None):
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n + ".fbx"))
        for ob in [o for o in bpy.context.selected_objects if o.type == "MESH"]:
            ob.matrix_world = (m or Matrix()) @ ob.matrix_world
            for i, s in enumerate(ob.material_slots):
                name = s.material.name.split(".")[0]
                s.material.name = "x"
                ob.material_slots[i].material = g43.look(name)
    U = lambda x, y, z: T((x / 100, -y / 100, z / 100))
    load("SM_CaveCage")
    load("SM_CaveStation_Deck")
    load("SM_Cave_Minecart", U(0, 0, 14))
    load("SM_CaveRail_Short", U(245, 0, 1))
    load("SM_CaveCage_Lever", U(119.4, 138.1, 143) @ R(PI / 2))
    far = T((0, 9, 0))
    load("SM_CaveChute", far)
    load("SM_CaveChute_Cradle", far @ T(AXIS))
    tip = T((0, 13, 0))
    load("SM_CaveChute", tip)
    load("SM_CaveChute_Cradle", tip @ T(AXIS) @ R(-PI / 3, "Y"))
    bpy.ops.mesh.primitive_cube_add(size=1)                                        # stands for the hopper
    ob = bpy.context.object
    for v in ob.data.vertices:
        top = v.co.z > 0
        v.co = ((0.79 if top else 0.60) * (1 if v.co.x > 0 else -1), (0.52 if top else 0.35) * (1 if v.co.y > 0 else -1), 0.58 if top else 0.0)
    ob.matrix_world = tip @ T(AXIS) @ R(-PI / 3, "Y") @ T((0.62, 0, 0))
    sh = lambda n, c, r, d: kit.shoot("scene_" + n, ([q - r for q in c], [q + r for q in c]), d)
    sh("cage", (0, 0, 1.5), 1.7, (1.0, -0.75, 0.25))
    sh("rider", (0.6, -0.6, 1.35), 0.55, (-0.6, 1.0, 0.25))
    sh("station", (1.8, 0, 0.9), 2.6, (1.0, 0.8, 0.6))
    sh("chute", (-0.3, 11, 0.8), 1.7, (1.0, -0.55, 0.35))
    sh("tipped", (-0.4, 13, 0.9), 1.0, (0.35, -1.0, 0.2))


BUILD = dict(cage=cage, lever=lever, deck=deck, chute=chute, cradle=cradle)

if __name__ == "__main__":
    a_ = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "scene" in a_:
        scene()
    for k_, fn in BUILD.items():
        if k_ in a_ or not [x for x in a_ if x in BUILD or x == "scene"]:
            for l_ in range(3):
                fn(l_)
