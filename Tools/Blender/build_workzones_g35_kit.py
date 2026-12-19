"""
Shared part of the G-35 builders (work areas of the main island). Adds to the dorm island kit:

  part() / again()  a piece is baked once and placed many times (turned, mirrored, scaled, sawn off): sharp textures in small sets.
                    The copies stand in the scene during the bake, so the shade in the corners is right.
  glow              material names that go into a second slot "M_Glow"
  layer()           one more coat (paint, algae, sawn rings, bark) on a material of the kit, with colour and relief

Metres, Z up. Unreal gets (x, -y, z) in cm.
"""
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import dorm_detail_kit as kit
import build_dorm_kitchen_g27 as kitchen
from build_dorm_kitchen_g27 import T, TO_X, TO_Y, axes, circle
from dorm_detail_kit import STYLES, lin, shoot, style
from mathutils import Euler, Matrix, Vector, noise

PI = math.pi
WORK = os.path.join(kit.ROOT, "SourceArt", "Art", "WorkZones")
FARM = os.path.join(kit.ROOT, "SourceArt", "Art", "MapOverhaul", "Farm")


def rot4(rot):
    return rot.to_4x4() if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()


class _Still:
    def uniform(self, a, b):
        return 0.0

    def random(self):
        return 0.5


class Zone(kitchen.Kit):
    def __init__(self, name, seed=1, out=WORK):
        super().__init__(name, seed)
        kit.OUT, kit.TEX = out, os.path.join(out, "Textures")
        self.cg = self.bm.faces.layers.int.new("cg")
        self.parts, self.copies, self.glow, self.lift = {}, [], set(), 0.0

    # -- one piece, many places --------------------------------------------------------------------------------------
    @contextlib.contextmanager
    def part(self, name, loc=(0, 0, 0), rot=(0, 0, 0), keep=True):
        """Everything added inside is the piece. keep=False: it is only baked there, the finished mesh has the copies alone."""
        n0 = len(self.bm.faces)
        with self.at(loc, rot):
            self.parts[name] = (len(self.parts) + 1, self.frame.copy(), keep)
            yield
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n0:]:
            f[self.cg] = self.parts[name][0]

    def again(self, name, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), cuts=()):
        """The same piece once more. scale may be negative (mirrored). cuts: (point, direction) in the current frame: what lies
        in that direction is sawn off."""
        g, home, _ = self.parts[name]
        M = self.frame @ Matrix.Translation(Vector(loc)) @ rot4(rot) @ Matrix.Diagonal((*scale, 1.0))
        self.copies.append((g, M @ home.inverted(), [(self.frame @ Vector(p), self.frame.to_3x3() @ Vector(d)) for p, d in cuts]))

    def _copy(self, src, dst, g, M, cuts, uv):
        """Adds the faces of group g of src, moved by M, to dst (or returns them as a mesh)."""
        t = bmesh.new()
        luv = t.loops.layers.uv.new(src.loops.layers.uv.active.name) if uv else None
        m, flip = {}, M.determinant() < 0
        for i in self.groups[g]:
            f = src.faces[i]
            vs = []
            for v in f.verts:
                if v.index not in m:
                    m[v.index] = t.verts.new(M @ v.co)
                vs.append(m[v.index])
            n = t.faces.new(vs)
            n.smooth, n.material_index = f.smooth, f.material_index
            if uv:
                for a, b in zip(n.loops, f.loops):
                    a[luv].uv = b[uv].uv
        for p, d in cuts:
            r = bmesh.ops.bisect_plane(t, geom=list(t.verts) + list(t.edges) + list(t.faces), plane_co=p, plane_no=d, clear_outer=True)
            rim = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_boundary]
            if rim:
                new = bmesh.ops.holes_fill(t, edges=rim, sides=0)["faces"]
                for f in new if uv else ():  # the sawn end takes a small piece of the side's picture
                    k = next((l[luv].uv.copy() for v in f.verts for l in v.link_loops if l.face is not f), Vector((0, 0)))
                    for j, l in enumerate(f.loops):
                        l[luv].uv = k + Vector((0.0008 * (j % 2), 0.0008 * (j // 2 % 2)))
        if flip:
            bmesh.ops.reverse_faces(t, faces=list(t.faces))
        me = bpy.data.meshes.new("c")
        t.to_mesh(me)
        t.free()
        if dst is None:
            return me
        dst.from_mesh(me)
        bpy.data.meshes.remove(me)

    # -- small shapes ------------------------------------------------------------------------------------------------
    def dot(self, loc, normal=(0, 0, 1), r=0.007, mat="steel_rusty", n=5, h=0.0015):
        """Nail head of three triangles."""
        q = Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix()
        t = bmesh.new()
        t.faces.new([t.verts.new(c) for c in circle(r, n, h)])
        with self.raw_normals(), self.dens(max(self.density, 1.0)):
            self.add(t, mat, loc, q)

    @contextlib.contextmanager
    def raw_normals(self):
        """Open skins keep the side they were built with."""
        r, bmesh.ops.recalc_face_normals = bmesh.ops.recalc_face_normals, lambda *x, **y: None
        try:
            yield
        finally:
            bmesh.ops.recalc_face_normals = r

    def _looking(self, n0, normal):
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n0:]:
            f.normal_update()
            if f.normal.dot(Vector(normal)) > 0.8:
                yield f

    def inner(self, n0, normal, mat, dens):
        """Faces added since n0 that look along `normal` (world) get another material and texture density."""
        if mat not in self.mats:
            self.mats.append(mat)
        for f in self._looking(n0, normal):
            f.material_index, f[self.td] = self.mats.index(mat), dens

    def low(self, n0, normal, dens):
        """Less texture for the faces added since n0 that look along `normal`."""
        for f in self._looking(n0, normal):
            f[self.td] = dens

    @contextlib.contextmanager
    def exact(self):
        """Parts keep their own coordinates (rings of a log, veins of a leaf)."""
        r, self.rng = self.rng, _Still()
        try:
            yield
        finally:
            self.rng = r

    @contextlib.contextmanager
    def dens(self, d):
        o, self.density = self.density, d
        yield
        self.density = o

    def log(self, p0, p1, r0, r1, bark="bark", end="log_end", n=4, segs=12, wob=0.02, rough=0.16, ends=(True, True)):
        """A felled trunk: bark round it, sawn ends with rings."""
        p0, p1 = Vector(p0), Vector(p1)
        d, L = (p1 - p0).normalized(), (p1 - p0).length
        x = d.orthogonal().normalized()
        y, sd, t, rings, co = d.cross(x), self.u(0, 99), bmesh.new(), [], {}
        for j in range(n + 1):
            f = j / n
            c = p0.lerp(p1, f) + (x * noise.noise((sd, f * 2.2, 0)) + y * noise.noise((sd, f * 2.2, 7))) * wob * 2 * math.sin(PI * f)
            row = []
            for k in range(segs):
                g = 2 * PI * k / segs
                r = (r0 + (r1 - r0) * f) * (1 + rough * noise.noise((sd + 1.4 * math.cos(g), 1.4 * math.sin(g), f * 4)))
                v = t.verts.new(c + (x * math.cos(g) + y * math.sin(g)) * r)
                co[v] = (f * L, r * math.cos(g), r * math.sin(g))
                row.append(v)
            rings.append(row)
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        caps = [[(v.co.copy(), co[v]) for v in R] for R in ([rings[0][::-1]] if ends[0] else []) + ([rings[-1]] if ends[1] else [])]
        self.add(t, bark, pc=lambda v: co[v])
        for R in caps:
            t, cc = bmesh.new(), {}
            vs = []
            for p, q in R:
                v = t.verts.new(p)
                cc[v] = q
                vs.append(v)
            t.faces.new(vs)
            with self.exact(), self.raw_normals():
                self.add(t, end, pc=lambda v: cc[v])

    def blades(self, items, mat, w=0.004):
        """Straws and grass: flat strips with two faces. items: lists of points."""
        t, co = bmesh.new(), {}
        for P in items:
            P = [Vector(p) for p in P]
            d = (P[-1] - P[0]).normalized()
            s = d.cross(Vector((self.u(-1, 1), self.u(-1, 1), self.u(-1, 1)))).normalized() * w * 0.5
            sd = self.u(0, 9)
            for k in (1, -1):
                a = [t.verts.new(p + s) for p in P]
                b = [t.verts.new(p - s) for p in P]
                for i, (u, v) in enumerate(zip(a, b)):
                    co[u], co[v] = (sd + i * 0.05, w, sd), (sd + i * 0.05, 0, sd)
                for i in range(len(P) - 1):
                    q = (a[i], a[i + 1], b[i + 1], b[i])
                    t.faces.new(q if k > 0 else q[::-1])
        with self.raw_normals():
            self.add(t, mat, pc=lambda v: co[v])

    def leaf(self, pts, width, mat, fold=0.25, up=(0, 0, 1), sides=2, waves=0.0):
        """A grown leaf along pts; width(f), f from 0 to 1; fold: how deep the middle lies. One skin (two-sided material)."""
        P = [Vector(p) for p in pts]
        t, rows, co, run = bmesh.new(), [], {}, 0.0
        sd = self.u(0, 9)
        for i, p in enumerate(P):
            f = i / (len(P) - 1)
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            s = d.cross(Vector(up))
            s = s.normalized() if s.length > 1e-4 else d.orthogonal().normalized()
            nrm = s.cross(d)
            run += (p - P[i - 1]).length if i else 0.0
            w, row = width(f), []
            if w < 1e-4:
                v = t.verts.new(p)
                co[v] = (run, 0, 0)
                rows.append([v])
                continue
            for k in range(sides + 1):
                q = 2 * k / sides - 1
                v = t.verts.new(p + s * q * w / 2 + nrm * (fold * w * 0.5 * abs(q) + waves * w * math.sin(sd + 9 * f + 2 * q) * abs(q)))
                co[v] = (run, q * w / 2, 0)
                row.append(v)
            rows.append(row)
        for A, B in zip(rows, rows[1:]):
            for k in range(sides):
                q = [A[min(k, len(A) - 1)], A[min(k + 1, len(A) - 1)], B[min(k + 1, len(B) - 1)], B[min(k, len(B) - 1)]]
                q = list(dict.fromkeys(q))
                if len(q) > 2:
                    t.faces.new(q).smooth = True
        with self.exact(), self.raw_normals():
            self.add(t, mat, pc=lambda v: co[v])

    def text(self, txt, size, M, mat, depth=0.0015, bold=0.0, wob=0.0):
        """Painted letters: flat faces just above the board. M: local x to the right, y up, z out of the board."""
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.resolution_u, c.offset = txt, size, "CENTER", "CENTER", 2, bold
        o = bpy.data.objects.new("t", c)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(o)
        t = bmesh.new()
        t.from_mesh(me)
        bmesh.ops.dissolve_limit(t, angle_limit=0.09, verts=t.verts, edges=t.edges)
        bmesh.ops.triangulate(t, faces=t.faces)
        for f in t.faces:
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
        for v in t.verts:
            v.co.z = depth
            v.co.y += wob * math.sin(v.co.x * 3.0 / size)
        with self.at(M.translation, M.to_3x3()), self.raw_normals():
            self.add(t, mat)

    # -- bake and export ---------------------------------------------------------------------------------------------
    def finish(self, tex=1024, samples=16, preview=True, cam=(1.0, -1.35, 0.6), split=None):
        """split: {slot name: [styles]} puts the faces of these styles into slots of their own (same textures)."""
        split = dict(split or {})
        if self.glow:
            split["M_Glow"] = self.glow
        bm = self.bm
        bm.verts.index_update()
        bm.faces.index_update()
        bm.faces.ensure_lookup_table()
        self.groups, slots = {}, []
        for f in bm.faces:
            self.groups.setdefault(f[self.cg], []).append(f.index)
            slots.append(next((i + 1 for i, names in enumerate(split.values()) if self.mats[f.material_index] in names), 0))
        ghosts, dull = [], bpy.data.materials.new("ghost")
        for g, M, cuts in self.copies:
            me = self._copy(bm, None, g, M, cuts, None)
            me.materials.append(dull)
            me.polygons.foreach_set("material_index", [0] * len(me.polygons))
            o = bpy.data.objects.new("ghost", me)
            bpy.context.scene.collection.objects.link(o)
            ghosts.append(o)
        ob = super().finish(tex=tex, samples=samples, preview=False)
        for o in ghosts:
            bpy.data.objects.remove(o)
        me = ob.data
        src, dst = bmesh.new(), bmesh.new()
        src.from_mesh(me)
        src.faces.ensure_lookup_table()
        src.verts.index_update()
        for f, s in zip(src.faces, slots):
            f.material_index = s
        src.to_mesh(me)
        dst.from_mesh(me)
        gone = {i for g, _, keep in self.parts.values() if not keep for i in self.groups[g]}
        if gone:
            dst.faces.ensure_lookup_table()
            bmesh.ops.delete(dst, geom=[dst.faces[i] for i in gone], context="FACES")
        for g, M, cuts in self.copies:
            self._copy(src, dst, g, M, cuts, src.loops.layers.uv.active)
        for n in split:
            m = bpy.data.materials.new(n)
            me.materials.append(m)
            if n == "M_Glow":
                m.use_nodes = True
                b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
                b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1, 0.6, 0.25, 1), 4.0
        dst.to_mesh(me)
        src.free()
        dst.free()
        if "cg" in me.attributes:
            me.attributes.remove(me.attributes["cg"])
        if self.lift:  # thin leaves lit as a whole: their normals lean towards the sky
            up = Vector((0, 0, self.lift))
            me.normals_split_custom_set_from_vertices([(v.normal + up).normalized() for v in me.vertices])
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        self.export(ob)
        for i, n in enumerate(split):  # the preview shows the baked set in every slot
            if n != "M_Glow":
                me.materials[i + 1] = me.materials[0]
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        print("[KIT] WITH COPIES %s: %d tris, %d copies, size %s..%s" % (self.name, sum(len(p.vertices) - 2 for p in me.polygons), len(self.copies),
                                                                       [round(x, 3) for x in lo], [round(x, 3) for x in hi]))
        if preview:
            shoot(self.name, (lo, hi), cam)
        return ob

    def export(self, ob, name=None):
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, (name or self.name) + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def look(name, eye, target, lens=24):
    """A picture from an eye point."""
    d = Vector(eye) - Vector(target)
    r = d.length * 13.5 / lens / math.sqrt(3)
    shoot(name, ((-r, -r, -r), (r, r, r)), tuple(d), lens=lens, target=target)


# ---- more coats on a material ---------------------------------------------------------------------------------------
class Nodes:
    """Short names for building masks in a material of the kit."""

    def __init__(self, mat):
        self.nt = kit._material(mat).node_tree
        self.bs = next(x for x in self.nt.nodes if x.type == "BSDF_PRINCIPLED")
        geo = next(x for x in self.nt.nodes if x.type == "NEW_GEOMETRY")
        self.pos, self.nrm = geo.outputs["Position"], geo.outputs["Normal"]
        self.pc = self.n("ShaderNodeAttribute", "Vector", attribute_name="pc")
        self.pr = self.n("ShaderNodeAttribute", "Fac", attribute_name="pr")

    def n(self, t, out=0, ins=None, **props):
        x = self.nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                self.nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x.outputs[out]

    def m(self, op, a, b=0.0, clamp=False):
        return self.n("ShaderNodeMath", 0, {0: a, 1: b}, operation=op, use_clamp=clamp)

    def mul(self, *f):
        r = f[0]
        for x in f[1:]:
            r = self.m("MULTIPLY", r, x)
        return r

    def ramp(self, v, lo, hi, to=1.0):
        return self.n("ShaderNodeMapRange", 0, {"Value": v, "From Min": lo, "From Max": hi, "To Max": to})

    def vec(self, v, k):
        return self.n("ShaderNodeVectorMath", 0, {0: v, 1: k}, operation="MULTIPLY")

    def noise(self, v, scale, detail=5.0, rough=0.6, dist=0.0):
        return self.n("ShaderNodeTexNoise", 0, {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})

    def xyz(self, v):
        x = self.nt.nodes.new("ShaderNodeSeparateXYZ")
        self.nt.links.new(v, x.inputs[0])
        return x.outputs

    def cells(self, v, scale, feature="F1", out="Distance"):
        return self.n("ShaderNodeTexVoronoi", out, {"Vector": v, "Scale": scale}, feature=feature)

    def cur(self, name):
        i = self.bs.inputs[name]
        if i.is_linked:
            return i.links[0].from_socket
        v = i.default_value
        return tuple(v) if hasattr(v, "__len__") else v

    def mix(self, f, a, b, mode="MIX"):
        x = self.nt.nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", mode
        c = [i for i in x.inputs if i.type == "RGBA"]
        for s, v in ((x.inputs[0], f), (c[0], a), (c[1], b)):
            if hasattr(v, "is_output"):
                self.nt.links.new(v, s)
            else:
                s.default_value = v
        return next(o for o in x.outputs if o.type == "RGBA")

    def put(self, name, v):
        if hasattr(v, "is_output"):
            self.nt.links.new(v, self.bs.inputs[name])
        else:
            self.bs.inputs[name].default_value = v


def layer(mat, colour, mask, rough=None, metal=None, depth=0.0, keep=0.0):
    """mask(N) returns a 0..1 socket: there the material turns into colour. keep 0..1: how much of the light and dark
    below shows through. depth: metres the coat lies above (plus) or is cut in (minus)."""
    N = Nodes(mat)
    f = mask(N)
    old = N.cur("Base Color")
    new = lin(colour)
    if keep:
        grey = N.n("ShaderNodeRGBToBW", 0, {0: old})
        k = N.m("ADD", N.ramp(grey, 0.02, 0.22, 1.25 * keep), 1.0 - keep)
        new = N.mix(1.0, new, N.n("ShaderNodeCombineColor", 0, {0: k, 1: k, 2: k}), "MULTIPLY")
    N.put("Base Color", N.mix(f, old, new))
    for name, v in (("Roughness", rough), ("Metallic", metal)):
        if v is not None:
            o = N.cur(name)
            N.put(name, N.m("ADD", N.mul(N.m("SUBTRACT", 1.0, f), o), N.mul(f, v)))
    if depth:
        N.put("Normal", N.n("ShaderNodeBump", 0, {"Strength": 1.0, "Distance": abs(depth), "Height": f if depth > 0 else N.m("SUBTRACT", 1.0, f), "Normal": N.cur("Normal")}))


def paint(mat, colour, cover=0.6, keep=0.75):
    """Old paint on boards: gone in streaks along the grain and in big patches. cover 0..1."""
    def mask(N):
        a = N.noise(N.vec(N.pc, (1.6, 22.0, 22.0)), 1.5, 8.0, 0.68, 0.6)
        b = N.noise(N.pos, 2.1, 5.0, 0.6)
        s = N.m("ADD", N.mul(a, 0.62), N.mul(b, 0.38))
        lim = 0.5 + 0.22 * (cover - 0.5)
        return N.ramp(s, lim + 0.012, lim - 0.012)
    layer(mat, colour, mask, rough=0.72, depth=0.0011, keep=keep)


def band(mat, colour, z0, z1, k=0.9, scale=6.0, rough=None, depth=0.0, keep=0.3, spread=0.35):
    """A coat that is gone at z0 and full at z1, with a ragged border (algae, splashes, rust, dust)."""
    def mask(N):
        z = N.xyz(N.pos)[2]
        w = N.mul(N.m("SUBTRACT", N.noise(N.pos, scale, 7.0, 0.66), 0.5), 2.0 * spread)
        return N.ramp(N.m("ADD", z, w), z0, z1, k)
    layer(mat, colour, mask, rough=rough, depth=depth, keep=keep)


def moss(mat, colour="#5E6B34", k=0.75, scale=3.0, amount=0.5):
    def mask(N):
        up = N.ramp(N.xyz(N.nrm)[2], 0.1, 0.8)
        a = N.ramp(N.noise(N.pos, scale, 8.0, 0.7), 0.66 - 0.3 * amount, 0.74 - 0.3 * amount, k)
        return N.mul(up, a)
    layer(mat, colour, mask, rough=0.95, depth=0.002, keep=0.5)


# ---- the styles of the work areas ------------------------------------------------------------------------------------
style("bark", kind="plain", a="#86705A", b="#5E4C3C", under="#8A7560", wear=0.25, rough=0.95, bump=1.2, grime=0.7)
style("log_end", kind="plain", a="#C09A66", b="#A07B4C", under="#D2B080", wear=0.1, rough=0.9, bump=0.3, grime=0.35, streaks=0.1, edge=0.004)
style("wood_fresh", like="wood_pale", a="#C49A5E", b="#9E7642", under="#DDBB86", wear=0.2, dust=0.2, grime=0.45)
style("wood_grey", like="wood_weathered", a="#948778", b="#665B4E", under="#B5A892", wear=0.55)
style("barn", like="wood_weathered", a="#8C7F70", b="#5D5145", under="#A99A84", wear=0.4, bump=0.7)
style("barn2", like="barn", a="#7F7160", b="#544839")
style("teal_board", like="wood_weathered", a="#8F8371", b="#63594A", under="#B3A58D", wear=0.4, bump=0.6)
style("white_board", like="teal_board")
style("sign_board", like="wood_pale", a="#9C8058", b="#6E563A", wear=0.4)
style("ink_white", kind="plain", a="#D9D2BE", b="#BDB49C", under="#8F7A58", wear=0.75, rough=0.85, bump=0.1, dust=0.1, streaks=0.2, edge=0.002)
style("ink_dark", kind="plain", a="#2B2622", b="#1E1A17", under="#6B563C", wear=0.6, rough=0.85, bump=0.1, dust=0.1, streaks=0.1, edge=0.002)
style("tin_roof", like="tin", a="#8F9290", b="#74716A", rust=0.8, wear=0.4, streaks=0.8, rough=0.6)
style("tin_roof2", like="tin", a="#837565", b="#7C5A42", rust=0.8, wear=0.3, streaks=0.9, rough=0.75, metal=0.5)
style("sawdust", kind="plain", a="#C9A368", b="#A88048", under="#DDBD88", wear=0.2, rough=0.98, bump=1.0, grime=0.3, dust=0.0, streaks=0.0)
style("hay", kind="plain", a="#B89A55", b="#8A6E36", under="#D6BC7A", wear=0.3, rough=0.97, bump=0.9, dust=0.25, streaks=0.0, grime=0.7)
style("straw", kind="plain", a="#C9AC66", b="#9C7F42", under="#DCC68C", wear=0.2, rough=0.95, bump=0.1, dust=0.0, streaks=0.0, grime=0.3)
style("twine", kind="plain", a="#B5693A", b="#8E4E2A", under="#C99070", wear=0.0, rough=0.9, bump=0.1)
style("soil", kind="plain", a="#54402C", b="#382A1D", under="#7A6146", wear=0.3, rough=0.98, bump=1.2, dust=0.1, streaks=0.0)
style("lamp", like="bulb", a="#FFE2A0", b="#F2C878")
style("gravel", kind="plain", a="#857D70", b="#5D564B", under="#A39C8E", wear=0.4, rough=0.97, bump=1.6, dust=0.6)
style("tyre", like="rubber", a="#2E2D2C", b="#222120", bump=0.4)
style("pile", like="wood_weathered", a="#7D6C58", b="#4F4234", wear=0.35, bump=0.9)

_make = kit._material


def _material(name):
    new = name not in bpy.data.materials
    STYLES[name].setdefault("under", STYLES[name]["a"])
    m = _make(name)
    if new and name in COATS:
        COATS[name](name)
    return m


kit._material = _material


def _bark(m):
    """Long plates with dark gaps."""
    def mask(N):
        w = N.vec(N.n("ShaderNodeTexNoise", "Color", {"Vector": N.pos, "Scale": 9.0, "Detail": 4.0}), (2.2, 2.2, 2.2))
        w = N.n("ShaderNodeVectorMath", 0, {0: N.vec(N.pc, (5.0, 26.0, 26.0)), 1: w}, operation="ADD")
        return N.ramp(N.cells(w, 1.0, "DISTANCE_TO_EDGE"), 0.16, 0.02, 0.85)
    layer(m, "#2C2119", mask, depth=-0.009)
    moss(m, "#5C6638", 0.5, 2.6, 0.25)


def _rings(m):
    """Year rings, the darker heart and dry cracks of a sawn end."""
    def r(N):
        x = N.xyz(N.pc)
        q = N.mul(N.m("SUBTRACT", N.noise(N.pc, 7.0, 3.0), 0.5), 0.05)
        return N.m("ADD", N.m("SQRT", N.m("ADD", N.mul(x[1], x[1]), N.mul(x[2], x[2]))), q)
    layer(m, "#7C5730", lambda N: N.ramp(N.m("SINE", N.mul(r(N), 520.0)), 0.0, 0.9, 0.5), keep=0.4, depth=-0.0008)
    layer(m, "#8A5C34", lambda N: N.ramp(r(N), 0.12, 0.03, 0.45), keep=0.7)

    def crack(N):
        x = N.xyz(N.pc)
        g = N.m("ARCTAN2", x[2], x[1])
        s = N.m("ABSOLUTE", N.m("SINE", N.m("ADD", N.mul(g, 2.5), N.mul(N.noise(N.pc, 6.0), 2.2))))
        return N.mul(N.ramp(s, 0.05, 0.015), N.ramp(N.noise(N.pc, 4.0), 0.46, 0.56), 0.9)
    layer(m, "#33241A", crack, depth=-0.003)


def _hay(m):
    """Stalks lying every way."""
    for k, c, d in (((6.0, 90.0, 60.0), "#D8BE7C", 0.004), ((70.0, 8.0, 90.0), "#6F5628", -0.005), ((60.0, 100.0, 7.0), "#E2CB8E", 0.004)):
        layer(m, c, lambda N, k=k: N.ramp(N.noise(N.vec(N.pos, k), 1.0, 3.0, 0.6, 1.4), 0.55, 0.62, 0.75), depth=d, keep=0.5)


def _grains(c1, c2, s=70.0, d=0.004):
    def fn(m):
        layer(m, c1, lambda N: N.ramp(N.cells(N.pos, s), 0.30, 0.16, 0.7), depth=d, keep=0.4)
        layer(m, c2, lambda N: N.ramp(N.cells(N.pos, s * 0.43), 0.14, 0.06, 0.8), depth=-d, keep=0.3)
    return fn


def _rope(m):
    def mask(N):
        x = N.xyz(N.pc)
        g = N.m("ARCTAN2", N.m("SUBTRACT", x[2], N.mul(N.pr, 0.0)), x[1])
        return N.ramp(N.m("SINE", N.m("ADD", N.mul(x[0], 2 * PI / 0.03), N.mul(g, 3.0))), -0.2, -0.9, 0.7)
    layer(m, "#3B2F20", mask, depth=-0.004)


COATS = {
    "bark": _bark, "log_end": _rings, "hay": _hay, "sawdust": _grains("#E3C48D", "#7E5A2C", 120.0, 0.003), "soil": _grains("#6E563C", "#23190F", 55.0, 0.008),
    "gravel": _grains("#A39B8C", "#3C362D", 26.0, 0.015),
    "barn": lambda m: paint(m, "#7F3026", 0.72), "barn2": lambda m: paint(m, "#73302A", 0.42),
    "teal_board": lambda m: paint(m, "#4B6E80", 0.52), "white_board": lambda m: paint(m, "#C9C3B2", 0.6),
}


# ---- things more than one area has -----------------------------------------------------------------------------------
def board(a, length, width, thick, mat, nails=(), bevel=0.003, warp=0.003, cuts=0, back=None, back_dens=0.35, r=0.008):
    """A board in the current frame: x along it, y across, z out of the wall. back: style of the side that looks away."""
    n0, away = len(a.bm.faces), a.frame.to_3x3() @ Vector((0, 0, -1))
    a.box((length, width, thick), (0, 0, 0), mat, bevel=bevel, warp=warp, cuts=cuts)
    if back:
        a.inner(n0, away, back, back_dens)
    else:
        a.low(n0, away, back_dens)
    for x in nails:
        for s in (-0.28, 0.28):
            a.dot((x + a.u(-0.012, 0.012), s * width, thick / 2), r=r)


def lantern(a, paint_="paint_red"):
    """Storm lantern hanging by its handle from z = 0 (0.36 high). The glass glows."""
    z = -0.36
    a.lathe([(0, z), (0.062, z), (0.066, z + 0.012), (0.066, z + 0.05), (0.045, z + 0.066), (0, z + 0.066)], (0, 0, 0), paint_, segs=12)
    a.lathe([(0.034, z + 0.066), (0.048, z + 0.10), (0.046, z + 0.14), (0.03, z + 0.18)], (0, 0, 0), "lamp", segs=10)
    a.lathe([(0, z + 0.178), (0.05, z + 0.178), (0.04, z + 0.20), (0.036, z + 0.23), (0.044, z + 0.236), (0, z + 0.262)], (0, 0, 0), paint_, segs=12)
    for s in (1, -1):
        a.tube([(0, s * 0.058, z + 0.04), (0, s * 0.07, z + 0.12), (0, s * 0.05, z + 0.20)], 0.005, paint_, segs=5)
    a.tube([(0, 0.066, z + 0.20), (0, 0.055, z + 0.29), (0, 0, z + 0.35), (0, -0.055, z + 0.29), (0, -0.066, z + 0.20)], 0.003, "steel", segs=4)


def ring_tyre(a, R, r, mat="tyre", segs=18):
    t = bmesh.new()
    prof = [(R - r * 0.9, -r * 0.55), (R, -r * 0.95), (R + r * 0.8, -r * 0.75), (R + r, 0), (R + r * 0.8, r * 0.75), (R, r * 0.95), (R - r * 0.9, r * 0.55)]
    rows = [[t.verts.new((q * math.cos(2 * PI * k / segs), q * math.sin(2 * PI * k / segs), z)) for k in range(segs)] for q, z in prof]
    for A, B in zip(rows, rows[1:] + rows[:1]):
        for k in range(segs):
            t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
    a.add(t, mat)


def run(assets):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), None)
    for name in [x for x in args if "=" not in x] or list(assets):
        fn, tex = assets[name]
        fn(min(size, tex) if size else tex)
