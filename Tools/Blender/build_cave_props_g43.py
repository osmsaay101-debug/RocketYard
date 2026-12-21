"""
Props of the daily cave (G-43): short and broken rail pieces, rail switch, gas vent, hanging notice board, pile of sacks.

No new textures: the parts wear the baked sets of the mine and the roadside. Two ways to get there:
  take()    a finished piece out of an older FBX (rail, sleeper, sack), its place in the texture comes along
  Swatch    a clean rectangle of an older texture (plank, rusty plate, red paint) that new parts are laid on, grain along the part
The gas vent has a rock material of its own (import_cave_props_g43.py) on the rock pictures of the mine; its vertex colour is
R = sulphur crust, G = open to hollow, and in the fissure R = how strongly it glows.

Axes: metres, Z up; Unreal gets (x, -y, z).
  blender --background --factory-startup --python Tools/Blender/build_cave_props_g43.py -- [rail broken lever vent sign sacks] [show]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import dorm_detail_kit as kit  # noqa: E402
from mathutils import Euler, Matrix, Vector, noise  # noqa: E402

PI = math.pi
ISLAND = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland")
OUT = os.path.join(ISLAND, "Mine")
PICS = {"M_Mine_Timber": os.path.join(OUT, "Textures", "T_Mine_Timber"), "M_Road_Props": os.path.join(ISLAND, "Roadside", "Textures", "T_Road_Props"),
        "M_Dorm_Gym_Sandbag": os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Textures", "T_Dorm_Gym_Sandbag")}
if "DORM_PREVIEW" not in os.environ:
    kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "MinePreview")
T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
S = lambda x, y, z: Matrix.Diagonal((x, y, z, 1))
PX = 1932.0                                                                        # the rectangles below were read off a picture of this size


class Swatch:
    """x0, y0, x1, y1 on the texture (y down); grain: "y" = runs up the picture, "x" = across; dens: picture points per metre"""

    def __init__(self, slot, x0, y0, x1, y1, grain="y", dens=230.0, size=PX):
        self.size = size
        self.slot, self.box, self.grain, self.dens = slot, (x0, y0, x1, y1), grain, dens
        self.long, self.wide = (y1 - y0, x1 - x0) if grain == "y" else (x1 - x0, y1 - y0)

    def uv(self, a, b):
        """a along the grain, b across, in points from the corner"""
        x0, y0, x1, y1 = self.box
        x, y = (x0 + b, y0 + a) if self.grain == "y" else (x0 + a, y1 - b)
        return x / self.size, 1.0 - y / self.size


TIM, PROP = "M_Mine_Timber", "M_Road_Props"
WOOD = [Swatch(TIM, 389, 1312, 457, 1720), Swatch(TIM, 466, 1332, 534, 1730), Swatch(TIM, 547, 1332, 610, 1735)]
DARK = [Swatch(TIM, 6, 1160, 66, 1412), Swatch(TIM, 86, 1178, 140, 1452), Swatch(TIM, 157, 1168, 220, 1412), Swatch(TIM, 5, 1440, 68, 1712)]
PLANK = [Swatch(TIM, 252, 512, 322, 594), Swatch(TIM, 643, 398, 690, 512), Swatch(TIM, 722, 398, 768, 512), Swatch(TIM, 858, 398, 915, 512)]
IRON = [Swatch(TIM, 940, 640, 1080, 850), Swatch(TIM, 975, 910, 1072, 1120), Swatch(TIM, 1275, 985, 1382, 1125)]
RUST = [Swatch(TIM, 675, 1020, 752, 1290), Swatch(TIM, 940, 345, 1080, 450)]
RED = [Swatch(TIM, 632, 540, 702, 700), Swatch(TIM, 1290, 1270, 1366, 1440)]
STEEL = [Swatch(TIM, 730, 1350, 765, 1900)]
P_ZINC = [Swatch(PROP, 232, 1412, 398, 1640)]
P_RUST = [Swatch(PROP, 930, 800, 1065, 975)]
P_STEEL = [Swatch(PROP, 447, 592, 508, 742), Swatch(PROP, 302, 592, 362, 740)]
P_WOOD = [Swatch(PROP, 960, 1476, 1016, 1660), Swatch(PROP, 1030, 1560, 1088, 1660)]
BAG = "M_Dorm_Gym_Sandbag"
B = lambda *a, **k: Swatch(BAG, *a, size=1024.0, **k)
CLOTH = [B(481, 497, 555, 690), B(569, 860, 641, 1018), B(574, 470, 641, 668), B(150, 467, 330, 540, "x"), B(481, 590, 555, 762), B(569, 742, 641, 905), B(262, 467, 432, 540, "x")]   # panels of sackcloth with seams, patches and stains
CORD = [B(123, 742, 155, 1012, dens=300)]


class Prop:
    def __init__(self, name, seed=1):
        self.name, self.bm, self.slots, self.rng = name, bmesh.new(), [], random.Random(seed)
        self.uv, self.col = self.bm.loops.layers.uv.new("UVMap"), self.bm.loops.layers.color.new("Col")
        self.frame = Matrix()

    def u(self, a, b):
        return self.rng.uniform(a, b)

    def slot(self, name):
        if name not in self.slots:
            self.slots.append(name)
        return self.slots.index(name)

    def face(self, vs, uvs, slot, smooth=False, col=(1, 1, 1, 1)):
        f = self.bm.faces.new(vs)
        f.material_index, f.smooth = self.slot(slot), smooth
        for i, (l, q) in enumerate(zip(f.loops, uvs)):
            l[self.uv].uv = q
            l[self.col] = col[i] if isinstance(col, list) else col
        return f

    # -- new parts on swatches ------------------------------------------------------------------------------------------
    def loft(self, rings, sw, loc=(0, 0, 0), rot=None, caps=(True, True), round_=False, closed=True, cap_sw=None, skip=(), dens=None, split=40):
        """Skin through rings of points, grain from ring to ring. round_: one piece of texture wraps round; otherwise each side is a board of its own.
        skip: sides without a face (hidden ones). The rings must turn counter-clockwise seen from the end they grow to."""
        m = self.frame @ T(loc) @ (rot if isinstance(rot, Matrix) else Euler(rot or (0, 0, 0)).to_matrix().to_4x4())
        sw = self.rng.choice(sw)
        d = dens or sw.dens
        n = len(rings[0])
        V = [[self.bm.verts.new(m @ Vector(p)) for p in r] for r in rings]
        mid = [sum((Vector(p) for p in r), Vector()) / n for r in rings]
        along = [0.0]
        for a, b in zip(mid, mid[1:]):
            along.append(along[-1] + max((b - a).length, 1e-4))
        big = max(rings, key=lambda r: sum((Vector(r[k]) - Vector(r[k - 1])).length for k in range(n)))
        side = [(Vector(big[(k + 1) % n]) - Vector(big[k])).length for k in range(n)]
        # the length of the loft may also come from the distance between the points (discs, cones)
        run = [0.0]
        for r0, r1 in zip(rings, rings[1:]):
            run.append(run[-1] + max(max((Vector(b) - Vector(a)).length for a, b in zip(r0, r1)), 1e-4))
        along = run if round_ else along
        ka = min(d, (sw.long - 2) / along[-1])
        a0 = self.u(0, sw.long - ka * along[-1])
        flip = self.rng.random() < 0.5
        A = [a0 + ka * (along[-1] - x if flip else x) for x in along]
        if round_:
            tot = sum(side)
            kb = min(d, (sw.wide - 2) / tot * (1 if tot * d < sw.wide * 1.6 else 2))   # a thick one goes there and back
            fold = tot * kb > sw.wide - 1
            acc, B = 0.0, [0.0]
            for s in side:
                acc += s * kb
                B.append(acc)
            tri = lambda x: x if not fold else (x if x <= acc / 2 else acc - x)
            b0 = self.u(0, max(0.0, sw.wide - (acc / 2 if fold else acc)))
        for k in range(n if closed else n - 1):
            if k in skip:
                continue
            j = (k + 1) % n
            if round_:
                q0, q1 = b0 + tri(B[k]), b0 + tri(B[k + 1])
            else:
                w = min(side[k] * d, sw.wide - 1)
                q0 = self.u(0, sw.wide - w)
                q1 = q0 + w
            for i in range(len(rings) - 1):
                a, b, c, e = V[i][k], V[i][j], V[i + 1][j], V[i + 1][k]
                self.face((a, b, c, e), [sw.uv(A[i], q0), sw.uv(A[i], q1), sw.uv(A[i + 1], q1), sw.uv(A[i + 1], q0)], sw.slot, round_)
        for end, on in ((0, caps[0]), (-1, caps[1])):
            if on:
                vs, r = V[end], [Vector(p) for p in rings[end]]
                if end == 0:
                    vs, r = vs[::-1], r[::-1]
                self.flat(vs, r, cap_sw or [sw], d)
        return V

    def flat(self, vs, pts, sw, d=None, smooth=False):
        """One flat face, laid on the swatch as it is"""
        sw = self.rng.choice(sw)
        d = d or sw.dens
        nrm = sum(((pts[i] - pts[0]).cross(pts[(i + 1) % len(pts)] - pts[0]) for i in range(1, len(pts) - 1)), Vector()).normalized()
        e = max(((pts[(i + 1) % len(pts)] - pts[i]) for i in range(len(pts))), key=lambda x: x.length).normalized()
        f = nrm.cross(e)
        a, b = [p.dot(e) for p in pts], [p.dot(f) for p in pts]
        k = min(d, (sw.long - 2) / max(max(a) - min(a), 1e-5), (sw.wide - 2) / max(max(b) - min(b), 1e-5))
        a0, b0 = self.u(0, sw.long - k * (max(a) - min(a))), self.u(0, sw.wide - k * (max(b) - min(b)))
        return self.face(vs, [sw.uv(a0 + k * (x - min(a)), b0 + k * (y - min(b))) for x, y in zip(a, b)], sw.slot, smooth)

    def bar(self, p0, p1, w, h, sw, up=(0, 0, 1), c=0.0, caps=(True, True), skip=(), cap_sw=None, dens=None, w1=None, h1=None):
        """Bar from p0 to p1, w wide and h high (w1, h1 at the end); c: broken edges on all four sides"""
        a, b = Vector(p0), Vector(p1)
        d = (b - a).normalized()
        s = Vector(up).cross(d)
        s = s.normalized() if s.length > 1e-4 else d.orthogonal().normalized()
        u = d.cross(s)

        def ring(p, w, h):
            x, y = w / 2, h / 2
            q = [(-x, -y), (x, -y), (x, y), (-x, y)] if not c else [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
            return [p + s * i + u * j for i, j in q]
        return self.loft([ring(a, w, h), ring(b, w1 or w, h1 or h)], sw, caps=caps, skip=skip, cap_sw=cap_sw, dens=dens)

    def timber(self, p0, p1, w, h, sw, n=5, rough=0.012, c=0.018, up=(0, 0, 1), torn=(0.0, 0.0), cap_sw=None, taper=None, no_bottom=False):
        """Hewn beam with wandering edges. torn: how far the splinters of each end reach. taper(t) -> size factor (rot eats it away)"""
        a, b = Vector(p0), Vector(p1)
        d = (b - a).normalized()
        s = Vector(up).cross(d).normalized()
        u = d.cross(s)
        x, y, rows = w / 2, h / 2, []
        seed = self.u(0, 99)
        for i in range(n):
            t = i / (n - 1)
            k = taper(t) if taper else 1.0
            r = []
            for j, (px, py) in enumerate([(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]):
                g = Vector((noise.noise((t * 3.1 + seed, j * 1.7, 0)), noise.noise((t * 3.1, j * 1.7 + seed, 5)), 0)) * rough * 1.6
                push = 0.0
                if i == 0 and torn[0]:
                    push = -self.u(0.0, 1.0) ** 1.4 * torn[0]
                if i == n - 1 and torn[1]:
                    push = self.u(0.0, 1.0) ** 1.4 * torn[1]
                yy = py if py < 0 else -y + (py + y) * k
                r.append(a.lerp(b, t) + s * (px * (0.5 + 0.5 * k) + g.x) + u * (yy + g.y) + d * push)
            rows.append(r)
        sk = (0,) if no_bottom else ()
        V = self.loft(rows, sw, caps=(not torn[0], not torn[1]), skip=sk, cap_sw=cap_sw)
        for end, k in ((0, torn[0]), (-1, torn[1])):                                # a torn end: splinters round a hollow
            if k:
                r = rows[end]
                mid = sum(r, Vector()) / 8 + d * (k * 0.55 if end == 0 else -k * 0.55)
                m = self.bm.verts.new(self.frame @ mid)
                for j in range(8):
                    q = (j + 1) % 8
                    tri, pts = [V[end][j], V[end][q], m], [r[j], r[q], mid]
                    if end == 0:
                        tri, pts = tri[::-1], pts[::-1]
                    self.flat(tri, pts, cap_sw or sw, 160)

    def tube(self, pts, r, sw, segs=6, caps=(True, True), dens=None, r1=None):
        P = [Vector(p) for p in pts]
        up, rows = None, []
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            s = d.cross(up)
            q = r + ((r1 if r1 is not None else r) - r) * i / (len(P) - 1)
            rows.append([p + (up * math.cos(2 * PI * k / segs) + s * math.sin(2 * PI * k / segs)) * q for k in range(segs)])
        return self.loft(rows, sw, round_=True, caps=caps, dens=dens)

    def ring(self, pts, r, sw, segs=3, turn=0.0):
        """Closed round bar (chain link, handle ring)"""
        P, n = [Vector(p) for p in pts], len(pts)
        nrm = sum(((P[i] - P[0]).cross(P[(i + 1) % n] - P[0]) for i in range(1, n - 1)), Vector()).normalized()
        turn, first = turn, len(self.bm.faces)
        sw = self.rng.choice(sw)
        V, per = [], []
        for i, p in enumerate(P):
            d = (P[(i + 1) % n] - P[i - 1]).normalized()
            s = nrm.cross(d)
            V.append([self.bm.verts.new(self.frame @ (p + (s * math.cos(2 * PI * k / segs + turn) + nrm * math.sin(2 * PI * k / segs + turn)) * r)) for k in range(segs)])
            per.append((P[(i + 1) % n] - p).length)
        a, b0, w = self.u(0, max(1.0, sw.long - sum(per) * sw.dens)), self.u(0, sw.wide * 0.6), 2 * PI * r * sw.dens / segs
        k0 = min(1.0, (sw.long - 2) / (sum(per) * sw.dens))
        for i in range(n):
            a1 = a + per[i] * sw.dens * k0
            for k in range(segs):
                j, l = (i + 1) % n, (k + 1) % segs
                self.face((V[i][k], V[j][k], V[j][l], V[i][l]), [sw.uv(a, b0 + k * w), sw.uv(a1, b0 + k * w), sw.uv(a1, b0 + (k + 1) * w), sw.uv(a, b0 + (k + 1) * w)], sw.slot, True)
            a = a1
        self.bm.faces.ensure_lookup_table()
        f = self.bm.faces[first]                                                    # out, not in
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - self.frame @ ((P[0] + P[1]) / 2)) < 0:
            for f in self.bm.faces[first:]:
                f.normal_flip()

    def head(self, at, nrm, r, sw, segs=5, high=0.7):
        """Bolt or rivet head without a back"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(nrm)).to_matrix().to_4x4()
        c = lambda r, z: [(r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z) for k in range(segs)]
        self.loft([c(r, 0), c(r * 0.72, r * high)], sw, at, q, caps=(False, True), round_=False, dens=300)

    def disc(self, at, nrm, r, centre, pix, slot, segs=14, thick=0.008, rim=None, hole=None):
        """Round plate with a round piece of the texture on each side: centre = [(x, y) front, (x, y) back], pix = their radii"""
        q = self.frame @ T(at) @ Vector((0, 0, 1)).rotation_difference(Vector(nrm)).to_matrix().to_4x4()
        rows = []
        for s in (1, -1):
            rows.append([self.bm.verts.new(q @ Vector((r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), s * thick / 2))) for k in range(segs)])
        for i, s in ((0, 1), (1, -1)):
            (cx, cy), p = centre[i], pix[i]
            uv = [((cx + p * math.cos(2 * PI * k / segs)) / PX, 1 - (cy - s * p * math.sin(2 * PI * k / segs)) / PX) for k in range(segs)]
            vs = rows[i]
            if s < 0:
                vs, uv = vs[::-1], uv[::-1]
            self.face(vs, uv, slot)
        w = 2 * PI * r / segs
        sw = (rim or IRON)[0]
        for k in range(segs):
            j = (k + 1) % segs
            a = 4 + k * w * sw.dens % (sw.long - w * sw.dens - 6)
            self.face((rows[1][k], rows[1][j], rows[0][j], rows[0][k]), [sw.uv(a, 4), sw.uv(a + w * sw.dens, 4), sw.uv(a + w * sw.dens, 4 + thick * sw.dens * 2), sw.uv(a, 4 + thick * sw.dens * 2)], sw.slot, True)

    # -- pieces of older models -----------------------------------------------------------------------------------------
    def put(self, piece, m=None, shape=None):
        """piece: bmesh from take(); shape(v) -> new place, before the matrix"""
        src, m = piece, self.frame @ (m or Matrix())
        uv0, new = src.loops.layers.uv.active, {}
        flip = m.determinant() < 0
        for f in src.faces:
            vs = []
            for v in f.verts:
                if v not in new:
                    new[v] = self.bm.verts.new(m @ (Vector(shape(v.co)) if shape else v.co))
                vs.append(new[v])
            uvs = [l[uv0].uv.copy() for l in f.loops]
            if flip:
                vs, uvs = vs[::-1], uvs[::-1]
            self.face(vs, uvs, src.loops.layers.uv.active.name if False else piece_slot[id(src)], f.smooth)

    # -- out ------------------------------------------------------------------------------------------------------------
    def save(self, limit, angle=38, show=(), box=None):
        bm = self.bm
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(angle):
                e.smooth = False
        inside_out(bm, self.name)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        for n in self.slots:
            me.materials.append(look(n))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        print("[G43] %s: %d tris%s, slots %s, Unreal cm x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (
            self.name, n, "  <-- MORE THAN %d" % limit if n > limit else "", self.slots, lo[0] * 100, hi[0] * 100, -hi[1] * 100, -lo[1] * 100, lo[2] * 100, hi[2] * 100))
        if "show" in sys.argv:
            for i, c in enumerate(show or ((1.0, -1.35, 0.75),)):
                kit.shoot("g43_%s%s" % (self.name[3:], i or ""), (lo, hi), c)
        ob.hide_render = True
        bpy.context.scene.collection.objects.unlink(ob)


def inside_out(bm, name):
    """Unreal hides the backs of faces: tells which closed parts look inwards"""
    bm.normal_update()
    seen = set()
    for v in bm.verts:
        if v in seen:
            continue
        st, vs = [v], []
        seen.add(v)
        while st:
            a = st.pop()
            vs.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    st.append(b)
        c = sum((a.co for a in vs), Vector()) / len(vs)
        fs = {f for a in vs for f in a.link_faces}
        vol = sum(f.calc_area() * f.normal.dot(f.calc_center_median() - c) for f in fs) / 3
        if vol < 0:
            print("[G43]   %s: part at %s with %d faces looks inwards" % (name, [round(x, 2) for x in c], len(fs)))


def look(name):
    """Preview material in Blender"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.8
    pic = PICS.get(name) or PICS["M_Mine_Timber"] if name != "M_CaveGas_Rock" else os.path.join(OUT, "Textures", "T_Mine_Rock")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(pic + "_BC.png", check_existing=True)
    col = t.outputs[0]
    if name in ("M_CaveGas_Rock", "M_CaveGas_Glow", "M_CaveDaySign_Paint"):
        a = nt.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Col"
        s = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(a.outputs[0], s.inputs[0])
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type = "RGBA"
        c = [i for i in x.inputs if i.type == "RGBA"]
        nt.links.new(col, c[0])
        c[1].default_value = {"M_CaveGas_Rock": (0.6, 0.48, 0.06, 1), "M_CaveGas_Glow": (0.35, 0.9, 0.1, 1), "M_CaveDaySign_Paint": (0.02, 0.02, 0.02, 1)}[name]
        if name == "M_CaveDaySign_Paint":
            x.inputs[0].default_value = 0.85
        else:
            nt.links.new(s.outputs[0], x.inputs[0])
        col = next(o for o in x.outputs if o.type == "RGBA")
        if name == "M_CaveGas_Glow":
            nt.links.new(s.outputs[0], b.inputs["Emission Strength"])
            b.inputs["Emission Color"].default_value = (0.45, 1.0, 0.12, 1)
    nt.links.new(col, b.inputs["Base Color"])
    return m


# -- pieces of older models -------------------------------------------------------------------------------------------
piece_slot, _files = {}, {}


def take(path, slot, i, back=None, merge=0.0, keep=None, bottom=True):
    """Loose part number i (from 1) of an FBX. back: matrix that brings it home; merge: closes small bevels; keep(face) filter"""
    if path not in _files:
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.import_scene.fbx(filepath=os.path.join(ISLAND, path + ".fbx"))
        ob = next(o for o in bpy.context.selected_objects if o.type == "MESH")
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        parts, seen = [], set()
        for v in bm.verts:
            if v in seen:
                continue
            st, vs = [v], []
            seen.add(v)
            while st:
                a = st.pop()
                vs.append(a)
                for e in a.link_edges:
                    b = e.other_vert(a)
                    if b not in seen:
                        seen.add(b)
                        st.append(b)
            parts.append(vs)
        for o in list(bpy.context.selected_objects):
            bpy.data.objects.remove(o)
        _files[path] = bm, parts
    bm, parts = _files[path]
    uv0 = bm.loops.layers.uv.active
    t = bmesh.new()
    uv, new = t.loops.layers.uv.new("UVMap"), {v: None for v in parts[i - 1]}
    for v in new:
        new[v] = t.verts.new(v.co)
    for f in {f for v in new for f in v.link_faces}:
        g = t.faces.new([new[v] for v in f.verts])
        g.smooth = f.smooth
        for a, b in zip(f.loops, g.loops):
            b[uv].uv = a[uv0].uv
    if merge:
        bmesh.ops.remove_doubles(t, verts=t.verts, dist=merge)
    if back:
        t.transform(back)
    t.normal_update()
    if not bottom:
        bmesh.ops.delete(t, geom=[f for f in t.faces if f.normal.z < -0.9], context="FACES")
    piece_slot[id(t)] = slot
    _files.setdefault("keep", []).append(t)                                         # keeps id() unique
    return t


def cut(piece, planes):
    """planes: [(point, normal pointing to what goes away or None to only split, capped)]"""
    for co, no, away in planes:
        geom = list(piece.verts) + list(piece.edges) + list(piece.faces)
        bmesh.ops.bisect_plane(piece, geom=geom, dist=1e-5, plane_co=co, plane_no=no, clear_outer=away)
    return piece


def fewer(piece, ratio):
    me = bpy.data.meshes.new("d")
    piece.to_mesh(me)
    ob = bpy.data.objects.new("d", me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new("d", "DECIMATE")
    mod.ratio = ratio
    dg = bpy.context.evaluated_depsgraph_get()
    t = bmesh.new()
    t.from_mesh(ob.evaluated_get(dg).to_mesh())
    bpy.data.objects.remove(ob)
    for f in t.faces:
        f.smooth = True
    piece_slot[id(t)] = piece_slot[id(piece)]
    _files["keep"].append(t)
    return t


# -- 1, 2: rails ------------------------------------------------------------------------------------------------------
RAILS = "Mine/SM_Cave_RailStraight"
L = 0.75
CAP_PX = [Swatch(TIM, 675, 1020, 752, 1290)]


def rail_piece(which, x0, x1, extra=()):
    """The stretch x0..x1 of one 3 m rail, moved so that its middle is x = 0"""
    t = take(RAILS, TIM, which, bottom=False)
    lo = min(v.co.x for v in t.verts)
    t.transform(T((-lo, 0, 0)))
    m = (x0 + x1) / 2
    cut(t, [((x0, 0, 0), (-1, 0, 0), True), ((x1, 0, 0), (1, 0, 0), True)] + [((m + x, 0, 0), (1, 0, 0), False) for x in extra])
    t.transform(T((-m, 0, 0)))
    return t


def cap_rail(p, t, x, sign, shape=None):
    """Closes a sawn rail end: head, web and foot, 6 triangles"""
    vs = [v.co.copy() for v in t.verts if abs(v.co.x - x) < 1e-4]
    yc = sum(v.y for v in vs) / len(vs)
    vs.sort(key=lambda v: v.z)
    side = lambda s: sorted((v for v in vs if (v.y - yc) * s > 0), key=lambda v: v.z)
    a, b = side(-1), side(1)
    if len(a) != len(b):
        return
    n = len(a)
    pick = [0, 2, 3, n - 3, n - 1] if n >= 6 else list(range(n))
    for i, j in zip(pick, pick[1:]):
        q = [a[i], b[i], b[j], a[j]]
        if sign < 0:
            q = q[::-1]
        q = [Vector(shape(v)) for v in q] if shape else q
        p.flat([p.bm.verts.new(p.frame @ v) for v in q], q, CAP_PX, 300)


def nest(v):
    """The +X end slips a little under and into the next piece, so nothing flickers where two pieces overlap"""
    if v.x < 0.70:
        return v
    yc = 0.52 if v.y > 0 else -0.52
    return Vector((v.x, yc + (v.y - yc) * 0.90, v.z - 0.004))


def tie_set(p, first, m, spikes=True, plates=(0, 1), shape=None):
    """Sleeper `first` of the long rail with its plates and spikes (parts first .. first + 6)"""
    c = Vector((-2.5 if first == 29 else -1.5, 0, 0))
    p.put(take(RAILS, TIM, first, T(-c), bottom=False), m, shape)
    for k in plates:
        p.put(take(RAILS, TIM, first + 1 + 3 * k, T(-c), merge=0.004, bottom=False), m)
        for q in (2, 3) if spikes else ():
            p.put(take(RAILS, TIM, first + q + 3 * k, T(-c), merge=0.0085, bottom=False), m)


def rail_short():
    p = Prop("SM_CaveRail_Short", 3)
    for which, x in ((1, 0.35), (15, 1.05)):
        t = rail_piece(which, x, x + 1.5, (0.70,))
        p.put(t, shape=nest)
        cap_rail(p, t, -L, -1)
        cap_rail(p, t, L, 1, shape=nest)
    tie_set(p, 29, T((-0.375, 0.01, 0)) @ R(0.02))
    tie_set(p, 36, T((0.375, -0.015, 0)) @ R(PI - 0.035))
    p.save(500, show=((0.7, -1.2, 0.8),))


def far_rail(p, pts, y):
    """A rail seen from afar: foot and head, no web; pts = [(x, dy, z of the foot, slope)]"""
    for w, z0, z1, sw in ((0.052, 0.050, 0.106, STEEL), (0.118, 0.0, 0.014, RUST)):
        rows = [[Vector((x - z * math.sin(a), y + dy + q, z_ + z * math.cos(a))) for q, z in ((-w / 2, z0), (w / 2, z0), (w / 2, z1), (-w / 2, z1))] for x, dy, z_, a in pts]
        p.loft(rows, sw, skip=(0,) if len(pts) == 2 else (), caps=(w < 0.1, w < 0.1), dens=170)


def rail_short_far():
    p = Prop("SM_CaveRail_Short_LOD2", 3)
    for y in (0.52, -0.52):
        far_rail(p, [(-L, 0, 0.114, 0), (L, 0, 0.112, 0)], y)
    for x, y in ((-0.375, 0.01), (0.375, -0.015)):
        p.bar((x, y - 0.70, 0.044), (x, y + 0.70, 0.044), 0.232, 0.136, DARK, skip=(0,), dens=170)
    p.save(120)


def rail_broken_far():
    p = Prop("SM_CaveRail_Broken_LOD2", 3)
    far_rail(p, [(-L, 0, 0.114, 0), (L, 0, 0.110, 0)], -0.52)
    far_rail(p, [(-L, 0, 0.114, 0), (-0.42, 0, 0.114, 0), (-0.12, 0.01, 0.160, 0.30), (0.16, 0.035, 0.285, 0.60), (0.46, 0.09, 0.560, 0.95)], 0.52)
    p.bar((-0.40, -0.70, 0.044), (-0.40, 0.70, 0.044), 0.232, 0.136, DARK, skip=(0,), dens=170)
    p.bar((0.32, -0.71, 0.044), (0.35, 0.08, 0.020), 0.232, 0.136, DARK, skip=(0,), dens=170, w1=0.16, h1=0.07)
    p.bar((0.52, 0.22, 0.030), (0.28, 0.44, 0.028), 0.15, 0.050, DARK, skip=(0,), dens=170)
    p.save(160)


def rail_broken():
    p = Prop("SM_CaveRail_Broken", 8)
    t = rail_piece(15, 0.6, 2.1, (-0.2, 0.25, 0.70))                               # the sound rail has sunk and stands a little crooked

    def sag(v):
        v = nest(v)
        k = max(0.0, 1 - (v.x / 0.7) ** 2)
        return Vector((v.x, v.y - 0.012 * k + (v.z - 0.114) * 0.10 * k, v.z - 0.014 * k))
    p.put(t, shape=sag)
    cap_rail(p, t, -L, -1)
    cap_rail(p, t, L, 1, shape=sag)
    cuts = (-0.32, -0.14, 0.05, 0.25, 0.48)                                         # the other one is torn off its spikes and stands up
    t = rail_piece(1, 0.5, 1.92, cuts)
    x_end = 0.71

    def bend(v):
        s = v.x + 0.04 - 0.08                                                      # starts at -0.75
        y, z = v.y - 0.52, v.z - 0.114
        x0 = -0.42
        k = max(0.0, s - x0)
        rad = 1.02
        a = min(k / rad, 0.98)
        px, pz = (s, 0.0) if k <= 0 else (x0 + rad * math.sin(a), rad * (1 - math.cos(a)))
        tw = a * 0.45                                                              # it also twisted and leans out
        y, z = y * math.cos(tw) - z * math.sin(tw), y * math.sin(tw) + z * math.cos(tw)
        if v.x > x_end - 0.01:                                                     # the tear: foot, web and head let go at different places
            s = {0: 0.0, 1: -0.040, 2: 0.025}[0 if v.z < 0.15 else 1 if v.z < 0.19 else 2]
            px, pz = px + s * math.cos(a) + 0.012 * math.sin(v.y * 400), pz + s * math.sin(a)
        return Vector((px - z * math.sin(a), 0.52 + y + 0.10 * a * a, 0.114 + pz + z * math.cos(a)))
    p.put(t, shape=bend)
    xs = sorted({round(v.co.x, 4) for v in t.verts})                               # it stands up: its underside shows and must be closed
    under = []
    for x in xs:
        vs = [v.co for v in t.verts if abs(v.co.x - x) < 2e-4]
        lo = min(v.z for v in vs)
        foot = sorted((v for v in vs if v.z < lo + 0.003), key=lambda v: v.y)
        under.append((bend(foot[0]), bend(foot[-1])))
    for (a, b), (c, d) in zip(under, under[1:]):
        q = [a, b, d, c]
        p.flat([p.bm.verts.new(v) for v in q], q, RUST, 230)
    cap_rail(p, t, -0.71, -1, shape=bend)
    cap_rail(p, t, x_end, 1, shape=bend)
    tie_set(p, 29, T((-0.40, 0.0, 0)) @ R(0.03), plates=(0, 1))
    # the rotten sleeper: eaten away towards the break, half of it is gone
    p.frame = T((0.33, 0, 0)) @ R(-0.06) @ R(0.03, "X")
    p.timber((0, -0.71, 0.045), (0, -0.02, 0.040), 0.235, 0.13, DARK, n=6, rough=0.020, c=0.022, torn=(0.02, 0.17), cap_sw=DARK, taper=lambda x: 1 - 0.50 * x ** 2.2, no_bottom=True)
    p.frame = Matrix()
    for k, (x, y, a) in enumerate(((0.02, -0.52, 0.0),)):                          # plate and one spike left on it
        p.put(take(RAILS, TIM, 33, T((2.512, 0.5215, 0)), merge=0.004, bottom=False), T((0.33 + x, y, 0.004)))
        p.put(take(RAILS, TIM, 34, T((2.512, 0.5215, 0)), merge=0.0085, bottom=False), T((0.33 + x, y, 0.004)))
    p.frame = T((0.40, 0.33, 0.012)) @ R(0.9)                                      # what is left of the other half
    p.timber((0, -0.16, 0.02), (0, 0.17, 0.018), 0.15, 0.055, DARK, n=3, rough=0.016, c=0.012, torn=(0.09, 0.08), no_bottom=True)
    p.frame = T((0.10, 0.36, 0.010)) @ R(-0.5)
    p.timber((0, -0.10, 0.008), (0, 0.12, 0.012), 0.05, 0.026, DARK, n=2, rough=0.008, c=0.006, torn=(0.05, 0.06), no_bottom=True)
    p.frame = Matrix()
    # the plate that flew off, a loose spike, a bolted joint plate hanging on the sound rail
    p.put(take(RAILS, TIM, 30, T((2.488, -0.5185, -0.1)), merge=0.004), T((0.62, 0.62, 0.012)) @ R(0.5) @ R(0.05, "Y"))
    for x, y, a in ((0.52, 0.12, 0.4), (0.02, 0.70, 2.2)):
        p.frame = T((x, y, 0.012)) @ R(a)
        p.bar((-0.06, 0, 0), (0.06, 0, 0.004), 0.016, 0.016, IRON, w1=0.006, h1=0.006, caps=(False, False))
        p.bar((-0.068, 0, 0.001), (-0.052, 0, 0.001), 0.034, 0.028, IRON)
    p.frame = Matrix()
    p.save(700, show=((0.7, -1.2, 0.8), (0.9, 1.2, 0.7)))


# -- 3: switch stand --------------------------------------------------------------------------------------------------
def lever():
    p = Prop("SM_CaveSwitch_Lever", 5)
    H = 0.13
    for sx in (1, -1):                                                             # two sleepers across, let into the floor
        p.timber((sx * 0.225, -0.50 + 0.02 * sx, H / 2 - 0.004), (sx * 0.225, 0.49 + 0.02 * sx, H / 2), 0.20, H, DARK, n=5, rough=0.010, c=0.018, no_bottom=True)
    z = H
    plate = lambda w, d: [(-w, -d), (w, -d), (w, d), (-w, d)]
    p.loft([[(x, y, z) for x, y in plate(0.335, 0.15)], [(x, y, z + 0.018) for x, y in plate(0.335, 0.15)], [(x, y, z + 0.024) for x, y in plate(0.327, 0.142)]], IRON, caps=(False, True), dens=200)
    z += 0.024
    for sx in (1, -1):
        for sy in (1, -1):
            p.head((sx * 0.265, sy * 0.105, z), (0, 0, 1), 0.024, RUST, segs=6, high=0.8)
    # cast stand: two cheeks with a foot flange, the lever between them
    prof = [(-0.135, 0.0), (0.135, 0.0), (0.128, 0.03), (0.055, 0.19), (0.042, 0.235), (-0.042, 0.235), (-0.055, 0.19), (-0.128, 0.03)]
    for sx in (1, -1):
        xi, xo = sx * 0.034, sx * 0.056
        a, b = [(xi, y, z + h) for y, h in prof], [(xo, y, z + h) for y, h in prof]
        p.loft([a, b] if sx > 0 else [b, a], IRON, caps=(True, True), skip=(0,))
        p.bar((sx * 0.084, -0.13, z + 0.009), (sx * 0.084, 0.13, z + 0.009), 0.058, 0.018, IRON, caps=(True, True), skip=(0,))
        for sy in (1, -1):
            p.head((sx * 0.086, sy * 0.09, z + 0.018), (0, 0, 1), 0.016, RUST)
    pz = z + 0.195
    p.tube([(-0.078, 0, pz), (0.078, 0, pz)], 0.021, RUST, segs=8)                 # pivot
    for sx in (1, -1):
        p.head((sx * 0.056, 0, pz), (sx, 0, 0), 0.036, IRON, segs=6, high=0.45)
    # notched quadrant beside the lever
    qx, r0, r1 = 0.066, 0.215, 0.262
    pts = []
    for q, low in ((-62, 0), (-48.2, 0), (-48, 1), (-40.2, 1), (-40, 0), (-20, 0), (-4.2, 0), (-4, 1), (4, 1), (4.2, 0), (20, 0), (40, 0), (40.2, 1), (48, 1), (48.2, 0), (62, 0)):
        pts.append((math.radians(q), r1 - 0.022 * low))
    rows = [[(x, r * math.sin(a), pz + r * math.cos(a)) for x, r in ((qx, r0), (qx + 0.012, r0), (qx + 0.012, r), (qx, r))] for a, r in pts]
    p.loft([list(reversed(q)) for q in rows], RUST, dens=230)
    for s in (1, -1):                                                              # its two stays
        a = math.radians(56 * s)
        p.bar((qx + 0.006, s * 0.085, z + 0.075), (qx + 0.006, 0.225 * math.sin(a), pz + 0.225 * math.cos(a)), 0.012, 0.030, IRON, up=(1, 0, 0), caps=(False, False))
    # the lever: lies over to +Y (Unreal -Y), flat bar, then a round shaft, weight and grip
    lean = math.radians(46)
    d = Vector((0, math.sin(lean), math.cos(lean)))
    o = Vector((0, 0, pz))
    p.bar(o - d * 0.13, o + d * 0.30, 0.030, 0.062, IRON, up=(1, 0, 0), c=0.006)
    p.tube([o + d * 0.28, o + d * 0.66], 0.018, RUST, segs=8, r1=0.016, caps=(False, False))
    p.tube([o + d * 0.66, o + d * 0.685, o + d * 0.80, o + d * 0.815], 0.0165, STEEL, segs=8, caps=(False, True))   # the grip, bare from hands
    w = o + d * 0.60                                                               # cast weight, screwed on
    ax = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    c = lambda r, h, n=12: [(r * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n), h) for k in range(n)]
    p.loft([c(0.030, -0.070, 14), c(0.072, -0.066, 14), c(0.080, -0.056, 14), c(0.080, 0.056, 14), c(0.072, 0.066, 14), c(0.030, 0.070, 14)], IRON, w, ax, round_=True, dens=200)
    for h in (0.0,):                                                               # a cast rib
        p.loft([c(0.080, h - 0.006, 14), c(0.0855, h - 0.003, 14), c(0.0855, h + 0.003, 14), c(0.080, h + 0.006, 14)], RUST, w, ax, round_=True, caps=(False, False))
    p.head(w + Vector((0.079, 0, 0)), (1, 0, 0), 0.015, RUST)
    p.ring([w + d * 0.05 + Vector((0.080 * 0, 0, 0)) + (Matrix.Rotation(k * PI / 4, 3, d) @ Vector((0.0, 0, 0))) for k in range(0)] or
           [o + d * 0.70 + (Matrix.Rotation(k * PI / 3, 3, d) @ (d.orthogonal().normalized() * 0.022)) for k in range(6)], 0.006, RUST)
    # connecting rod towards the track, on the other side
    p.bar(o - d * 0.12 + Vector((0, 0, -0.012)), Vector((0, -0.50, H + 0.040)), 0.022, 0.034, RUST, dens=230)
    p.bar((0, -0.43, H + 0.044), (0, -0.52, H + 0.040), 0.060, 0.050, IRON, c=0.0)
    p.tube([(0, -0.475, H + 0.005), (0, -0.475, H + 0.085)], 0.012, RUST, segs=6)
    # target: a round red plate on a rod
    tx, ty = -0.115, 0.0
    p.tube([(tx, ty, z), (tx, ty, 1.095)], 0.0125, RUST, segs=6, caps=(False, True))
    p.loft([c(0.036, 0, 8), c(0.030, 0.035, 8), c(0.016, 0.045, 8)], IRON, (tx, ty, z), round_=True, caps=(False, False))
    p.disc((tx + 0.017, ty, 0.955), (1, 0.02, 0.05), 0.135, [(1169, 287), (1025, 281)], [47, 47], TIM, segs=16, thick=0.007)
    for h in (0.895, 1.015):                                                       # clamps
        p.bar((tx - 0.018, ty - 0.032, h), (tx - 0.018, ty + 0.032, h), 0.012, 0.022, IRON, skip=())
        for s in (1, -1):
            p.head((tx + 0.021, ty + s * 0.024, h), (1, 0, 0), 0.009, RUST, segs=5)
    p.save(1200, show=((1.0, -1.35, 0.6), (-0.8, 1.2, 0.5)))


def lever_far():
    """The same stand from afar: every thin part is one bar"""
    p = Prop("SM_CaveSwitch_Lever_LOD2", 5)
    for sx in (1, -1):
        p.bar((sx * 0.225, -0.50 + 0.02 * sx, 0.063), (sx * 0.225, 0.49 + 0.02 * sx, 0.063), 0.20, 0.13, DARK, skip=(0,), dens=170)
    p.bar((-0.335, 0, 0.142), (0.335, 0, 0.142), 0.30, 0.024, IRON, skip=(0,), dens=170)
    p.bar((0, 0, 0.154), (0, 0, 0.389), 0.112, 0.256, IRON, up=(0, 1, 0), caps=(False, True), dens=170, w1=0.112, h1=0.084)
    pz = 0.349
    pts = [(0.072, 0.24 * math.sin(math.radians(q)), pz + 0.24 * math.cos(math.radians(q))) for q in (-62, -22, 22, 62)]
    pts = [(0.072, -0.085, 0.229)] + pts + [(0.072, 0.085, 0.229)]
    for a, b in zip(pts, pts[1:]):
        p.bar(a, b, 0.014, 0.040, RUST, up=(1, 0, 0), caps=(False, False), dens=170)
    d = Vector((0, math.sin(math.radians(46)), math.cos(math.radians(46))))
    o = Vector((0, 0, pz))
    p.bar(o - d * 0.02, o + d * 0.66, 0.036, 0.040, RUST, up=(1, 0, 0), caps=(False, False), dens=170)
    p.bar(o + d * 0.66, o + d * 0.815, 0.030, 0.030, STEEL, up=(1, 0, 0), caps=(False, True), dens=170)
    p.tube([o + d * 0.53, o + d * 0.67], 0.080, IRON, segs=6, dens=170)
    p.bar((0, 0, 0.255), (0, -0.52, 0.170), 0.030, 0.042, RUST, dens=170, caps=(False, True))
    p.bar((-0.115, 0, 0.15), (-0.115, 0, 1.095), 0.024, 0.024, RUST, up=(0, 1, 0), caps=(False, True), dens=170)
    p.disc((-0.098, 0, 0.955), (1, 0.02, 0.05), 0.135, [(1169, 287), (1025, 281)], [47, 47], TIM, segs=8, thick=0.007)
    p.save(260)


# -- 4: gas vent ------------------------------------------------------------------------------------------------------
def vent():
    p = Prop("SM_Cave_GasVent", 11)
    rock, glow, TILE = "M_CaveGas_Rock", "M_CaveGas_Glow", 2.6
    N = 34
    # centre line of the fissure, zigzag, and its two jagged lips
    spine = [Vector(q) for q in ((-0.36, -0.05), (-0.25, 0.045), (-0.13, -0.03), (0.0, 0.055), (0.12, -0.02), (0.24, 0.05), (0.37, -0.01))]

    def on(t):
        x = t * (len(spine) - 1)
        i = min(int(x), len(spine) - 2)
        return spine[i].lerp(spine[i + 1], x - i)
    lip = []
    for k in range(N):
        up = k < N // 2
        t = (k + 0.5) / (N // 2) if up else 1 - (k - N // 2 + 0.5) / (N // 2)
        w = 0.026 + 0.078 * math.sin(PI * t) ** 0.8 * (0.7 + 0.6 * p.rng.random())
        c = on(t)
        lip.append(Vector((c.x, c.y + (w if up else -w))))
    lip = lip[::-1]                                                                # counter-clockwise
    rnd = [p.rng.random() for _ in range(N)]
    crack = {k: 1.0 for k in (3, 9, 15, 21, 26, 31)}                               # cracks run down the slope
    steps = (0.0, 0.10, 0.26, 0.46, 0.70, 0.90, 1.0)
    top = [0.0, 0.0, -0.035, -0.10, -0.19, -0.26, -0.335]
    rows, cols = [], []
    for i, s in enumerate(steps):
        r, cc = [], []
        for k in range(N):
            a = lip[k]
            d = Vector((a.x * 0.55, a.y * 2.2)).normalized()
            ang = math.atan2(d.y, d.x)
            rim = 0.60 + 0.055 * math.sin(3 * ang + 1.0) + 0.05 * noise.noise((math.cos(ang) * 2, math.sin(ang) * 2, 3)) + 0.02 * (rnd[k] - 0.5)
            b = Vector((math.cos(ang) * rim * 1.04, math.sin(ang) * rim * 0.96))
            q = a.lerp(b, s)
            h0 = 0.280 + 0.050 * (rnd[k] - 0.5) + 0.07 * noise.noise((a.x * 4, a.y * 7, 1)) + (0.02 if k % 5 == 0 else 0)
            # the slope steps down over broken beds
            z = h0 * (1 - s) ** 1.15
            if 0 < i < len(steps) - 1:
                z += 0.050 * noise.noise((q.x * 4.5, q.y * 4.5, 7)) + 0.022 * (p.rng.random() - 0.5) + (0.028 if (i + k // 3) % 2 else -0.012)
                q += Vector((noise.noise((q.x * 6, q.y * 6, 2)), noise.noise((q.x * 6, q.y * 6, 4)))) * 0.045
                z -= 0.045 * crack.get(k, 0.0) * (1 - s * 0.6)
            if i == len(steps) - 1:
                z = -0.012
            z = max(z, -0.012)
            r.append(Vector((q.x, q.y, z)))
            crust = max(0.0, 1.0 - s * (1.5 + 2.0 * rnd[(k * 7) % N])) * (0.72 + 0.4 * rnd[(k * 5) % N])
            open_ = 1.0 - 0.55 * crack.get(k, 0.0) * (1 if 0 < i < len(steps) - 1 else 0) - (0.35 if i == len(steps) - 1 else 0)
            cc.append((min(1, crust), open_, 0, 1))
        rows.append(r)
        cols.append(cc)
    del top

    def uv_of(q, n):                                                               # laid on from the side the face looks to
        a = max(range(3), key=lambda i: abs(n[i]) * (1.25 if i == 2 else 1))
        u, v = ((q.y, q.z), (q.x, q.z), (q.x, q.y))[a]
        return u / TILE + 0.31, v / TILE + 0.17

    def tri(vs, cs, slot):
        n = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if n.length < 1e-9:
            return
        n.normalize()
        p.face(vs, [uv_of(v.co, n) for v in vs], slot, True, list(cs))

    def skin(A, B, ca, cb, slot):
        for k in range(len(A)):
            j = (k + 1) % len(A)
            if (A[k].co - B[j].co).length < (A[j].co - B[k].co).length:
                tri((A[k], B[k], B[j]), (ca[k], cb[k], cb[j]), slot)
                tri((A[k], B[j], A[j]), (ca[k], cb[j], ca[j]), slot)
            else:
                tri((A[k], B[k], A[j]), (ca[k], cb[k], ca[j]), slot)
                tri((A[j], B[k], B[j]), (ca[j], cb[k], cb[j]), slot)
    V = [[p.bm.verts.new(q) for q in r] for r in rows]
    for i in range(len(V) - 1):
        skin(V[i], V[i + 1], cols[i], cols[i + 1], rock)
    # inside: the throat, crusted above, glowing below
    down = []
    for f, z in ((0.84, 0.215), (0.52, 0.075)):
        down.append([Vector((q.x * (0.97 if f > 0.7 else 0.93), on((k + 0.5) / (N // 2) if k < N // 2 else 1 - (k - N // 2 + 0.5) / (N // 2)).y * 0 + q.y * f + 0.012 * (rnd[(k * 3) % N] - 0.5), z + 0.03 * (rnd[(k * 11) % N] - 0.5))) for k, q in enumerate(lip)])
    W = [[p.bm.verts.new(q) for q in r] for r in down]
    c1 = [(0.95, 0.42, 0, 1)] * N
    skin(W[0], V[0], c1, [(min(1, c[0] + 0.2), 0.8, 0, 1) for c in cols[0]], rock)
    g0 = [p.bm.verts.new(q) for q in down[0]]
    skin(W[1], g0, [(0.80 + 0.20 * rnd[k], 1, 1, 1) for k in range(N)], [(0.34 + 0.22 * rnd[k], 1, 1, 1) for k in range(N)], glow)
    half = N // 2
    for k in range(half - 1):                                                      # the floor of the throat, one strip between the two sides
        a, b, c, d = W[1][k], W[1][k + 1], W[1][N - 2 - k], W[1][N - 1 - k]
        tri((a, b, c), [(1, 1, 1, 1)] * 3, glow)
        tri((a, c, d), [(1, 1, 1, 1)] * 3, glow)

    def shard(at, size, rot, crust, open_=1.0):
        """Angular block: a cube cut by a few planes"""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co *= p.u(0.72, 1.12)
            v.co += Vector((p.u(-0.14, 0.14), p.u(-0.14, 0.14), p.u(-0.1, 0.1)))
        for _ in range(2):
            n = Vector((p.u(-1, 1), p.u(-1, 1), p.u(0.0, 1))).normalized()
            res = bmesh.ops.bisect_plane(t, geom=list(t.verts) + list(t.edges) + list(t.faces), plane_co=n * 0.43, plane_no=n, clear_outer=True)
            es = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if len(es) > 2:
                bmesh.ops.contextual_create(t, geom=es)
        m = T(at) @ Euler(rot).to_matrix().to_4x4() @ S(*size)
        t.transform(m)
        bmesh.ops.remove_doubles(t, verts=t.verts, dist=0.006)
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        bmesh.ops.delete(t, geom=[f for f in t.faces if f.normal.z < -0.85], context="FACES")
        bmesh.ops.triangulate(t, faces=t.faces)
        new = {v: p.bm.verts.new(v.co) for v in t.verts}
        lo, hi = min(v.co.z for v in t.verts), max(v.co.z for v in t.verts)
        for f in t.faces:
            k = lambda v: (max(0.0, min(1.0, crust * (0.6 + 0.7 * (v.co.z - lo) / (hi - lo)))), open_ * (0.55 + 0.45 * (v.co.z - lo) / (hi - lo)), 0, 1)
            tri([new[v] for v in f.verts], [k(v) for v in f.verts], rock)
        t.free()
    for k, sz, cr in ((2, 0.20, 0.40), (7, 0.24, 0.30), (12, 0.18, 0.45), (18, 0.23, 0.35), (23, 0.19, 0.42), (29, 0.25, 0.30)):   # slabs pushed up round the lip
        a, b = rows[1][k], rows[3][k]
        q = a.lerp(b, 0.35)
        yaw = math.atan2(b.y - a.y, b.x - a.x)
        shard((q.x, q.y, q.z - 0.012), (sz * 0.95, sz * 1.25, sz * 0.34), (p.u(-0.2, 0.2), 0.34 + p.u(-0.15, 0.15), yaw + p.u(-0.3, 0.3)), cr)
    for k, s, sz in ((0, 0.80, 0.13), (5, 0.92, 0.10), (10, 0.76, 0.15), (14, 0.97, 0.08), (17, 0.84, 0.12), (20, 0.95, 0.11), (25, 0.78, 0.14), (28, 0.98, 0.07), (32, 0.93, 0.10)):   # rubble on the slope
        a, b = rows[2][k], rows[6][k]
        q = a.lerp(b, s)
        z = 0.02 + 0.06 * (1 - s)
        shard((q.x, q.y, z), (sz, sz * p.u(0.7, 1.0), sz * p.u(0.55, 0.85)), (p.u(-0.4, 0.4), p.u(-0.4, 0.4), p.u(0, 6)), 0.12 if s < 0.85 else 0.0, 0.9)
    p.save(1100, angle=32, show=((1.0, -1.35, 0.9), (0.2, -0.9, 1.6)))


# -- 5: notice board --------------------------------------------------------------------------------------------------
def sign(lod=0):
    """lod 1: no bolts, four-cornered links; lod 2: the chain is one bar"""
    p = Prop("SM_CaveDaySign" + ("_LOD%d" % lod if lod else ""), 21)
    paint = "M_CaveDaySign_Paint"
    W, H = 1.50, 0.62
    # four weathered boards: their backs, ends and edges show round the iron; the front inside the frame is painted dark
    top, n, g = 0.395, 4, 0.006
    hs = [0.205, 0.190, 0.200, 0.195]
    z = top
    edges = []
    for k in range(n):
        z0, z1 = z - hs[k] + g, z
        z -= hs[k]
        edges.append((z0, z1))
        y0, y1 = -0.855 - p.u(0, 0.055), 0.855 + p.u(0, 0.055)
        t = p.u(-0.004, 0.004)
        xb = -0.036 + p.u(-0.004, 0.004)
        r = lambda y, e: [(xb, y, z1 - e + t), (-0.006, y, z1 - e + t), (-0.006, y, z0 + e), (xb, y, z0 + e)]
        p.loft([[(a[0], a[1], a[2]) for a in r(y0, 0.0)], r(y1, 0.0)], WOOD if k % 2 else DARK, dens=210)
    # the painted field: strips that carry the grain of the boards, all in one plane x = 0
    cuts = [H / 2] + [(a[0] + b[1]) / 2 for a, b in zip(edges, edges[1:])] + [-H / 2]
    for k in range(n):
        z1, z0 = cuts[k], cuts[k + 1]
        pts = [Vector((0, -W / 2, z0)), Vector((0, W / 2, z0)), Vector((0, W / 2, z1)), Vector((0, -W / 2, z1))]
        f = p.flat([p.bm.verts.new(q) for q in pts], pts, [WOOD[k % 3]], 210)
        f.material_index = p.slot(paint)
    # iron frame round it, with corner plates and bolts
    b, x0, x1 = 0.055, -0.004, 0.016
    for s in (1, -1):
        p.bar((0.006, -W / 2 - b, s * (H / 2 + b / 2)), (0.006, W / 2 + b, s * (H / 2 + b / 2)), b, x1 - x0, IRON, up=(1, 0, 0), dens=170)
        p.bar((0.006, s * (W / 2 + b / 2), -H / 2), (0.006, s * (W / 2 + b / 2), H / 2), b, x1 - x0, IRON, up=(1, 0, 0), caps=(False, False), dens=170)
        for sz in (1, -1) if lod < 2 else ():
            c = Vector((x1, s * (W / 2 + b * 0.5), sz * (H / 2 + b * 0.5)))
            e = 0.115
            q = [(0, 0.042), (0, -e), (-0.045, -e), (-e, -0.045), (-e, 0.042)]      # clipped corner plate
            pts = [c + Vector((0.006, s * y * 1.0, sz * zz)) for zz, y in ((0.034, 0.034), (-e, 0.034), (-e, -0.020), (-0.020, -0.020 - 0.0), (-0.020, -e), (0.034, -e))]
            if s * sz < 0:
                pts = pts[::-1]
            pts = pts[::-1]
            back = [v - Vector((0.006, 0, 0)) for v in pts]
            p.loft([back, pts], RUST, caps=(False, True), dens=230)
            for y, zz in ((0.006, 0.006), (0.006, -0.088), (-0.088, 0.006)) if not lod else ():
                p.head(c + Vector((0.006, s * y, sz * zz)), (1, 0, 0), 0.013, IRON, segs=5)
            del q
    for y in (-0.28, 0.28) if not lod else ():
        for s in (1, -1):
            p.head((x1, y, s * (H / 2 + b / 2)), (1, 0, 0), 0.012, RUST, segs=5)
    # straps over the top edge that the chains hang on, chains 70 cm up from there
    for s in (1, -1):
        y = s * 0.56
        p.bar((-0.0445, y, -0.30), (-0.0445, y, top + 0.02), 0.012, 0.050, IRON, up=(0, 1, 0), dens=170)
        p.bar((-0.015, y, top - 0.10), (-0.015, y, top + 0.075), 0.050, 0.014, IRON, up=(1, 0, 0), dens=230)
        z, k, link, r = top + 0.045, 0, 0.122, 0.0090
        if lod == 2:
            p.bar((-0.015, y, z), (-0.015, y, 1.108), 0.024, 0.024, RUST, up=(1, 0, 0), caps=(False, False), dens=170)
            continue
        lean = 0.0
        while k < 6:
            h = link + 2 * r
            c = Vector((-0.015 + lean, y, z + h / 2 - r))
            w = 0.026
            side = Vector((0, 1, 0)) if k % 2 else Vector((1, 0, 0))
            side = Matrix.Rotation(p.u(-0.25, 0.25), 3, "Z") @ side
            hh = h / 2 - r
            pts = [c + side * a + Vector((0, 0, q)) for a, q in ((w, -hh * 0.55), (w, hh * 0.55), (0, hh), (-w, hh * 0.55), (-w, -hh * 0.55), (0, -hh))]
            if lod:
                pts = [c + side * a + Vector((0, 0, q)) for a, q in ((w, -hh * 0.8), (w, hh * 0.8), (-w, hh * 0.8), (-w, -hh * 0.8))]
            p.ring(pts, r, [IRON, RUST][k % 2], segs=3, turn=PI)
            z += link - 2 * r + 0.004
            k += 1
    p.save((900, 600, 200)[lod], show=((1.0, -0.6, 0.25), (-1.0, 0.8, 0.3)))


# -- 6: sacks, bucket, pick -------------------------------------------------------------------------------------------
def home(at, rot):
    return (T(at) @ Euler(rot, "XYZ").to_matrix().to_4x4()).inverted()


def sacks():
    p = Prop("SM_CaveSack_Pile", 31)
    n = 16

    def sack(w, d, h, seed, cloth, shape, m):
        """Filled sack of four sewn panels: heavy below, folds that the cord gathers at the neck, an open frill above it"""
        prof = [(0.0, 0.74), (0.035, 0.93), (0.15, 1.05), (0.32, 1.05), (0.50, 0.98), (0.66, 0.83), (0.78, 0.60), (0.865, 0.27), (0.93, 0.36), (1.0, 0.50)]
        rows = []
        for f, s in prof:
            r = []
            for k in range(n):
                a = 2 * PI * (k + 0.5) / n
                c, q = math.cos(a), math.sin(a)
                fold = max(0.0, min(1.0, (f - 0.36) / 0.42)) * 0.115 + 0.012
                b = s * (1 + fold * (1 if (k + int(seed)) % 2 else -1) * (0.6 + 0.8 * abs(noise.noise((k * 1.7, seed, f)))) + 0.10 * noise.noise((c * 1.6 + seed, q * 1.6, f * 3)))
                sq = 1.0 / max(abs(c), abs(q)) ** 0.42                              # a little square, as a stitched bag is
                z = h * f + (0.022 * noise.noise((c * 2, q * 2, seed)) + 0.012 * (k % 2) if f > 0.9 else 0)
                r.append(m @ shape(Vector((w / 2 * b * c * sq, d / 2 * b * q * sq, z))))
            rows.append(r)
        V = [[p.bm.verts.new(q) for q in r] for r in rows]
        run = [0.0]
        for a, b in zip(rows, rows[1:]):
            run.append(run[-1] + sum((y - x).length for x, y in zip(a, b)) / n)
        for i in range(len(V) - 1):
            for k in range(n):
                sw, j, e = CLOTH[cloth[k // 4]], (k + 1) % n, k % 4
                A = [2 + (sw.long - 4) * x / run[-1] for x in (run[i], run[i + 1])]
                b0, b1 = 1 + (sw.wide - 2) * e / 4, 1 + (sw.wide - 2) * (e + 1) / 4
                p.face((V[i][k], V[i][j], V[i + 1][j], V[i + 1][k]), [sw.uv(A[0], b0), sw.uv(A[0], b1), sw.uv(A[1], b1), sw.uv(A[1], b0)], sw.slot, True)
        c = sum(rows[-1], Vector()) / n + (rows[-2][0] - rows[-1][0]).normalized() * 0.03   # the gathered mouth
        mid, sw = p.bm.verts.new(c), CLOTH[1]
        for k in range(0, n, 2):
            p.face((V[-1][k], V[-1][k + 1], V[-1][(k + 2) % n], mid), [sw.uv(100, 20), sw.uv(100, 30), sw.uv(100, 40), sw.uv(120, 30)], sw.slot, True, (1, 1, 1, 1))
        nk = rows[7]                                                               # cord, pulled tight
        c = sum(nk, Vector()) / n
        up = (sum(rows[8], Vector()) / n - c).normalized()
        out = [(q - c) for q in nk]
        far = [max((o.length for o in (out[k], out[(k + 1) % n]))) for k in range(0, n, 2)]
        p.ring([c + (out[k] + out[(k + 1) % n]).normalized() * (far[k // 2] + 0.003) + up * 0.005 * math.sin(k * 1.3) for k in range(0, n, 2)], 0.0085, CORD, segs=3)
        o = out[2].normalized()                                                    # its loose end
        a = c + o * (far[1] + 0.008)
        p.tube([a, a + o * 0.022 - up * 0.030, a + o * 0.028 - up * 0.095], 0.0065, CORD, segs=3, caps=(False, False))

    def lean(kx, ky, fold=0.0):
        return lambda v: Vector((v.x + kx * v.z * v.z, v.y + ky * v.z * v.z, max(0.0, v.z) * (1 - fold * max(0.0, v.z))))

    def lie(v):                                                                    # the third one fell over: flat where it lies
        q = Vector((v.z - 0.27, v.x, v.y * 0.88 + 0.150))
        if q.z < 0.06:
            q.y *= 1 + 0.9 * (0.06 - q.z)
            q.z = 0.06 - (0.06 - q.z) * 0.50
        k = max(0.0, q.x) ** 1.4
        return Vector((q.x + 0.015 * math.sin(q.y * 9), q.y, max(0.004, (q.z - 0.012) * (1 - 0.75 * k))))
    sack(0.40, 0.35, 0.665, 1.0, (2, 0, 1, 3), lean(0.14, -0.08), T((-0.13, 0.17, 0)) @ R(-1.0))
    sack(0.36, 0.31, 0.545, 4.0, (4, 6, 5, 0), lean(-0.30, 0.10, 0.05), T((-0.42, -0.02, 0)) @ R(2.2))
    sack(0.37, 0.33, 0.600, 7.0, (6, 2, 5, 1), lie, T((0.03, -0.24, 0)) @ R(-0.42))
    # dented bucket
    bx, by, n = 0.415, 0.045, 12
    tilt = R(0.05, "X") @ R(0.03, "Y")

    def ringb(r, z):
        out = []
        for k in range(n):
            a = 2 * PI * k / n
            dent = 1 - 0.17 * math.exp(-((a - 4.35) / 0.42) ** 2) * math.exp(-((z - 0.19) / 0.075) ** 2) - 0.06 * math.exp(-((a - 1.2) / 0.5) ** 2) * (z / 0.3)
            out.append((r * dent * math.cos(a), r * dent * math.sin(a), z + (0.010 * math.sin(2 * a + 0.6) if z > 0.25 else 0)))
        return out
    p.frame = T((bx, by, 0.0)) @ tilt
    p.loft([ringb(0.108, 0.0), ringb(0.112, 0.018), ringb(0.130, 0.11), ringb(0.146, 0.205), ringb(0.157, 0.285), ringb(0.167, 0.297), ringb(0.153, 0.298)], P_ZINC, round_=True, caps=(False, False), dens=230)
    p.loft([ringb(0.153, 0.298), ringb(0.139, 0.205), ringb(0.125, 0.085)], P_RUST, round_=True, caps=(False, False), dens=200)
    f = ringb(0.126, 0.100)                                                        # wet dirt and stones in it
    p.flat([p.bm.verts.new(p.frame @ Vector(q)) for q in f], [Vector(q) for q in f], P_RUST, 200)
    for s in (0, PI):                                                              # ears and the bail, fallen to one side
        q = Vector((0.156 * math.cos(s + 0.5), 0.156 * math.sin(s + 0.5), 0.262))
        o = Vector((math.cos(s + 0.5), math.sin(s + 0.5), 0))
        p.bar(q - Vector((0, 0, 0.030)), q + Vector((0, 0, 0.028)), 0.036, 0.008, P_STEEL, up=o, caps=(False, False), dens=300)
    a0 = Vector((math.cos(0.5), math.sin(0.5), 0))
    sd = Vector((-math.sin(0.5), math.cos(0.5), 0))
    p.tube([Vector((0, 0, 0.272)) + a0 * 0.170 * math.cos(t) + (sd * 0.98 - Vector((0, 0, 0.36))) * 0.178 * math.sin(t) for t in [PI * k / 7 for k in range(8)]], 0.0045, P_STEEL, segs=3, caps=(False, False))
    p.frame = Matrix()
    # the pick: head on the floor in front, handle over the rim of the bucket
    foot, head_up = Vector((0.330, -0.295, 0.050)), Vector((0.492, 0.165, 0.655))
    d = (head_up - foot).normalized()
    side = Vector((1, 0, 0)) - d * d.x
    side.normalize()
    fw = d.cross(side)

    def oval(t, a, b):
        c = foot.lerp(head_up, t) + fw * 0.010 * math.sin(t * PI * 1.3)
        return [c + side * a * math.cos(2 * PI * k / 7) + fw * b * math.sin(2 * PI * k / 7) for k in range(7)]
    p.loft([oval(-0.045, 0.017, 0.026), oval(0.08, 0.016, 0.025), oval(0.35, 0.0135, 0.020), oval(0.80, 0.014, 0.021), oval(0.95, 0.017, 0.026), oval(1.0, 0.015, 0.023)], P_WOOD, round_=True, dens=250)
    arc = []
    for t in (-1.0, -0.72, -0.38, -0.12, 0.12, 0.38, 0.72, 1.0):                    # both points bend back towards the handle
        c = foot + d * (0.020 + 0.105 * t * t) + side * 0.255 * t
        tan = (side * 0.255 + d * 0.21 * t).normalized()
        nn = tan.cross(fw)
        w = 0.030 if abs(t) < 0.2 else 0.023 * (1.04 - abs(t)) + 0.003
        h = 0.030 if abs(t) < 0.2 else 0.022 * (1.04 - abs(t)) + (0.016 if t < -0.9 else 0.004)
        arc.append([c + fw * x * w + nn * y * h for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    p.loft(arc, P_STEEL, dens=280)
    p.save(1500, angle=50, show=((0.6, -1.35, 0.7), (1.2, 0.5, 0.8)))


BUILD = dict(rail=lambda: (rail_short(), rail_short_far()), broken=lambda: (rail_broken(), rail_broken_far()), lever=lambda: (lever(), lever_far()), vent=vent, sign=lambda: [sign(i) for i in range(3)], sacks=sacks)

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k_, fn in BUILD.items():
        if k_ in a or not [x for x in a if x in BUILD]:
            fn()
