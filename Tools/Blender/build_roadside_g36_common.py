"""
Shared parts for the roadside models of the main island (G-36): bridge, gate, checkpoint, poles, signs, small props.

Several models are built side by side, 40 m apart, and baked together into ONE texture set with dorm_detail_kit.py.
Afterwards every model is cut out of that bake and written to its own FBX; a piece may be used many times (planks, doors).

  s = Parts("Road_Gate")
  s.begin("door"); s.box(...)            every part until the next begin() belongs to "door", in the door's own frame
  s.bake(2048)
  s.export("SM_DormBridgeGate_DoorL", [("door", None)])

Output: SourceArt/Art/MainIsland/Roadside/<mesh>.fbx, Textures/T_<set>_BC/_N/_ORM.png and boxes_g36.json (collision boxes, cm, Unreal axes).
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import build_dorm_kitchen_g27 as kitchen  # noqa: E402  (more part shapes)
import build_dorm_pier_g28 as pier  # noqa: E402  (styles of old timber, colour layers)
import dorm_detail_kit as kit  # noqa: E402
import numpy as np  # noqa: E402
from dorm_detail_kit import Asset, lin, shoot, style  # noqa: E402,F401
from mathutils import Euler, Matrix, Vector  # noqa: E402

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland", "Roadside")
TEX = os.path.join(OUT, "Textures")
WORK = os.path.join(kit.ROOT, "Saved", "RoadsidePreview")
kit.OUT, kit.TEX = WORK, TEX
if "DORM_PREVIEW" not in os.environ:
    kit.PREVIEW = WORK
STEP = 40.0
for d in (OUT, TEX, WORK):
    os.makedirs(d, exist_ok=True)

style("steel_paint", like="paint_blue", a="#75807C", b="#5B6663", under="#8A7F74", wear=0.75, rough=0.6, rust=0.62, dust=0.3)
style("steel_paint_dark", like="paint_blue", a="#4A5250", b="#363D3C", under="#7C766E", wear=0.7, rough=0.6, rust=0.55, dust=0.3)
style("rusty", like="steel_rusty", rust=0.8, dust=0.3)
style("rust_bar", like="steel_rusty", a="#5E4334", b="#7A4A2C", rust=0.85, dust=0.2, edge=0.006)
style("bolt", like="steel_rusty", a="#5A4436", b="#70452B", rust=0.7, dust=0.0, edge=0.004)
style("sheet_teal", like="paint_blue", a="#3F8782", b="#2F6966", under="#8D8A84", wear=0.6, rough=0.6, rust=0.5, dust=0.0)
style("sheet_tin", like="tin", a="#8F9697", b="#737B7D", rust=0.6, dust=0.1)
style("sheet_rust", like="steel_rusty", a="#7A5640", b="#8C5733", rust=0.8, dust=0.0)
style("galv", like="steel", a="#8D9392", b="#737A7A", rough=0.5, rust=0.4, metal=0.8, dust=0.2)
style("black_rubber", like="rubber", dust=0.2)
style("lens", kind="plain", a="#E8E2D2", b="#D2CAB6", under="#F2EEE4", wear=0.1, rough=0.25, bump=0.02, dust=0.0, streaks=0.2, grime=0.5)
style("porcelain", kind="plain", a="#8A4B33", b="#6F3826", under="#B5785C", wear=0.15, rough=0.22, bump=0.03, dust=0.0, streaks=0.3)


def text_png(name, rows, size=(1024, 256), spacing=1.0):
    """White text on black -> path of a PNG; rows: [(text, height 0..1 of the picture, centre y 0..1)]. Call it before Parts()."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    w, h = size[0] / size[1], 1.0
    m = bpy.data.materials.new("t")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    for t, th, y in rows:
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.space_character, c.offset = t, th * 1.35, "CENTER", "CENTER", spacing, 0.012 * th
        ob = bpy.data.objects.new("t", c)
        sc.collection.objects.link(ob)
        bpy.context.view_layer.update()
        ob.location = (0, y - 0.5, 0)
        wide = ob.dimensions.x
        if wide > w * 0.94:
            ob.scale.x = w * 0.94 / wide
        c.materials.append(m)
    cam = bpy.data.cameras.new("c")
    cam.type, cam.ortho_scale = "ORTHO", w
    co = bpy.data.objects.new("c", cam)
    co.location = (0, 0, 5)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.world = bpy.data.worlds.new("w")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size
    p = os.path.join(WORK, "txt_%s.png" % name)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    return p


class Paint(pier.Layers):
    """Colour layers of a kit style, with decals and relief. org: where the piece stands in the bake scene."""

    def __init__(self, mat, org=(0, 0, 0)):
        super().__init__(mat)
        self.world = self.pos
        self.pos = self.n("ShaderNodeVectorMath", {0: self.world, 1: tuple(org)}, operation="SUBTRACT")
        s = self.n("ShaderNodeSeparateXYZ", {0: self.pos}).node
        self.x, self.y, self.z = s.outputs

    def mul(self, *f):
        r = f[0]
        for x in f[1:]:
            r = self.m("MULTIPLY", r, x)
        return r

    def absv(self, v):
        return self.m("ABSOLUTE", v)

    def relief(self, mask, depth):
        """depth in metres, positive = cut in"""
        b = next(x for x in self.nt.nodes if x.type == "BUMP")
        k = depth / b.inputs["Distance"].default_value
        old = b.inputs["Height"].links[0].from_socket
        self.nt.links.new(self.m("SUBTRACT", old, self.m("MULTIPLY", mask, k)), b.inputs["Height"])

    def metal(self, mask, v):
        s = self.bs.inputs["Metallic"]
        old = s.links[0].from_socket if s.is_linked else s.default_value
        x = self.n("ShaderNodeMix", data_type="FLOAT").node
        for sock, val in ((x.inputs[0], mask), (x.inputs[2], old), (x.inputs[3], v)):
            self.set(sock, val)
        self.nt.links.new(x.outputs[0], s)

    def decal(self, png, at, u, v, size, nrm, colour, rough=0.6, worn=0.5, depth=0.05):
        """Painted text: at = centre, u/v = directions of the picture, size = (w, h) metres"""
        rel = self.n("ShaderNodeVectorMath", {0: self.pos, 1: tuple(at)}, operation="SUBTRACT")
        dot = lambda d, src=rel: self.n("ShaderNodeVectorMath", {0: src, 1: tuple(d)}, out=1, operation="DOT_PRODUCT")
        uv = self.n("ShaderNodeCombineXYZ", {0: self.m("ADD", self.m("DIVIDE", dot(u), size[0]), 0.5), 1: self.m("ADD", self.m("DIVIDE", dot(v), size[1]), 0.5)})
        t = self.n("ShaderNodeTexImage", {0: uv}, extension="CLIP").node
        t.image = bpy.data.images.load(png, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        mask = self.mul(t.outputs[0], self.m("LESS_THAN", self.absv(dot(nrm)), depth), self.m("GREATER_THAN", dot(nrm, self.nor), 0.5))
        if worn:
            mask = self.mul(mask, self.ramp(self.noise(19.0, 8.0), 0.30 + 0.1 * worn, 0.36 + 0.1 * worn))
        self.put(mask, lin(colour), rough)
        self.metal(mask, 0.0)
        return mask


class Parts(kitchen.Kit):
    skin, timber = pier.Pier.skin, pier.Pier.timber

    def __init__(self, name, seed=1):
        super().__init__("SM_" + name, seed)
        self.tags, self.boxes = {}, {}

    # -- building ------------------------------------------------------------------------------------------------------
    def begin(self, tag):
        n = len(self.tags)
        self._end()
        off = Vector((STEP * (n % 8), STEP * (n // 8), 0.0))
        self.frame = Matrix.Translation(off)
        self.tags[tag] = [len(self.bm.faces), None, off]
        self.now = tag
        return off

    def _end(self):
        if self.tags:
            self.tags[self.now][1] = len(self.bm.faces)

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None, tone=None):
        n0 = len(self.bm.verts)
        super().add(tmp, mat, loc, rot, smooth, pc)
        if tone is not None:
            self.bm.verts.ensure_lookup_table()
            for v in self.bm.verts[n0:]:
                v[self.pr] = tone

    def plank(self, size, loc, mat, rot=(0, 0, 0), bevel=0.006, warp=0.0):
        """A board that only has its upper edges broken: 20 triangles. The long side is X or Y, the top is +Z."""
        x, y, z = (s * 0.5 for s in size)
        t = bmesh.new()
        b = bevel
        rings = [[(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z)], [(-x, -y, z - b), (x, -y, z - b), (x, y, z - b), (-x, y, z - b)],
                 [(-x + b, -y + b, z), (x - b, -y + b, z), (x - b, y - b, z), (-x + b, y - b, z)]]
        V = [[t.verts.new(p) for p in r] for r in rings]
        for a, c in zip(V, V[1:]):
            for i in range(4):
                t.faces.new((a[i], a[(i + 1) % 4], c[(i + 1) % 4], c[i]))
        t.faces.new(V[0][::-1])
        t.faces.new(V[2])
        if warp:
            for r in V:
                for i, v in enumerate(r):
                    v.co.z += warp * (1 if i in (0, 2) else -1)
        n0 = len(self.bm.faces)
        self.add(t, mat, loc, rot)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n0:]:                                               # the texture goes to the top, hardly any to the hidden bottom
            f.normal_update()
            f[self.td] = self.density * (0.12 if f.normal.z < -0.7 else 0.45 if abs(f.normal.z) < 0.3 else 1.0)

    def rivet(self, loc, normal, r=0.016, mat="bolt", segs=6, high=0.6):
        """A domed head without a back: cheap enough to use by the dozen."""
        q = Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix().to_4x4()
        t = bmesh.new()
        lo = [t.verts.new((r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), 0)) for k in range(segs)]
        hi = [t.verts.new((r * 0.62 * math.cos(2 * PI * k / segs), r * 0.62 * math.sin(2 * PI * k / segs), r * high)) for k in range(segs)]
        for k in range(segs):
            t.faces.new((lo[k], lo[(k + 1) % segs], hi[(k + 1) % segs], hi[k]))
        t.faces.new(hi)
        self.add(t, mat, loc, q)

    def bar(self, p0, p1, size, mat, up=(0, 0, 1), bevel=0.004, **kw):
        """A square bar from p0 to p1; size = (width, height)"""
        a, b = Vector(p0), Vector(p1)
        d = (b - a).normalized()
        side = Vector(up).cross(d)
        side = side.normalized() if side.length > 1e-4 else d.orthogonal().normalized()
        m = Matrix((d, side, d.cross(side))).transposed().to_4x4()
        self.box(((b - a).length, size[0], size[1]), (a + b) * 0.5, mat, rot=m, bevel=bevel, **kw)

    def hbeam(self, p0, p1, w, h, mat, t=0.018, up=(0, 0, 1)):
        """Rolled steel: two flanges and a web (w = flange width along the side, h = along `up`)"""
        a, b = Vector(p0), Vector(p1)
        d = (b - a).normalized()
        side = Vector(up).cross(d).normalized()
        u = d.cross(side)
        m = Matrix((d, side, u)).transposed().to_4x4()
        L, mid = (b - a).length, (a + b) * 0.5
        for s in (1, -1):
            self.box((L, w, t), mid + u * s * (h - t) * 0.5, mat, rot=m, bevel=0.004)
        self.box((L, t * 0.8, h - 2 * t), mid, mat, rot=m, bevel=0)

    # -- collision -----------------------------------------------------------------------------------------------------
    def solid(self, mesh, centre, size, rot_z=0.0):
        """A collision box, metres in Blender axes"""
        self.boxes.setdefault(mesh, []).append([round(centre[0] * 100, 2), round(-centre[1] * 100, 2), round(centre[2] * 100, 2),
                                                round(size[0] * 100, 2), round(size[1] * 100, 2), round(size[2] * 100, 2), round(-math.degrees(rot_z), 2)])

    # -- bake and cut --------------------------------------------------------------------------------------------------
    def bake(self, tex=2048, samples=24):
        self._end()
        self.ob = self.finish(tex=tex, samples=samples, preview=False)
        self.mat = self.ob.data.materials[0]
        self.ob.hide_render = True
        self.src = bmesh.new()
        self.src.from_mesh(self.ob.data)
        self.src.faces.ensure_lookup_table()
        area = {t: round(sum(f.calc_area() for f in self.src.faces[a:b]), 1) for t, (a, b, _) in self.tags.items()}
        print("[ROAD] faces and m2 per piece", {t: (b - a, area[t]) for t, (a, b, _) in self.tags.items()})

    def freeze(self):
        """The baked pieces as plain lists, so that they outlive the next Parts() and can be given to export(also=...)"""
        uv = self.src.loops.layers.uv.active
        self.src.verts.index_update()
        return dict(name=self.mat.name, tags={t: (a, b, tuple(o)) for t, (a, b, o) in self.tags.items()}, v=[tuple(v.co) for v in self.src.verts],
                    f=[([v.index for v in f.verts], [tuple(l[uv].uv) for l in f.loops], f.smooth) for f in self.src.faces])

    def export(self, mesh, items, extra=None, also=None, scale=(1, 1, 1), show=True, cam=(1.0, -1.35, 0.75), shots=()):
        """items: [(tag, Matrix or None)]; extra(bm, uv, first) adds faces with material_index >= first and returns their slot names."""
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        suv = self.src.loops.layers.uv.active
        slots = [self.mat.name]
        for tag, mx, *slot in items:                                               # (tag, matrix, "M_Other"): the same texture in a slot of its own
            for n in slot:
                if n not in slots:
                    slots.append(n)
            mi = slots.index(slot[0]) if slot else 0
            a, b, off = self.tags[tag]
            mx = (mx or Matrix()) @ Matrix.Translation(-off)
            flip = mx.determinant() < 0
            new = {}
            for f in self.src.faces[a:b]:
                vs = []
                for v in f.verts:
                    if v not in new:
                        new[v] = bm.verts.new(mx @ v.co)
                    vs.append(new[v])
                g = bm.faces.new(vs)
                for l0, l1 in zip(f.loops, g.loops):
                    l1[uv].uv = l0[suv].uv
                g.smooth, g.material_index = f.smooth, mi
                if flip:
                    g.normal_flip()
        if also:                                                                   # a second baked set in the next slot: (frozen, items)
            cold, its = also
            for tag, mx in its:
                a, b, off = cold["tags"][tag]
                mx = (mx or Matrix()) @ Matrix.Translation(-Vector(off))
                new = {}
                for vs, uvs, sm in cold["f"][a:b]:
                    for i in vs:
                        if i not in new:
                            new[i] = bm.verts.new(mx @ Vector(cold["v"][i]))
                    g = bm.faces.new([new[i] for i in vs])
                    for l, q in zip(g.loops, uvs):
                        l[uv].uv = q
                    g.smooth, g.material_index = sm, len(slots)
            slots.append(cold["name"])
        if extra:
            slots += extra(bm, uv, len(slots))
        me = bpy.data.meshes.new(mesh)
        if tuple(scale) != (1, 1, 1):
            bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for n in slots:
            me.materials.append(self.mat if n == self.mat.name else _flat(n))
        ob = bpy.data.objects.new(mesh, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, mesh + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                                 axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        print("[ROAD] %s: %d tris, slots %s, Unreal cm x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (
            mesh, sum(len(p.vertices) - 2 for p in me.polygons), slots, lo[0] * 100, hi[0] * 100, -hi[1] * 100, -lo[1] * 100, lo[2] * 100, hi[2] * 100))
        if mesh in self.boxes:
            p = os.path.join(OUT, "boxes_g36.json")
            for _ in range(20):                                                    # two builds may finish at the same time
                try:
                    d = json.load(open(p)) if os.path.exists(p) else {}
                    d[mesh] = [[c / s for c, s in zip(b[:3], scale)] + [c / s for c, s in zip(b[3:6], (1 / scale[0], 1, 1))] + b[6:] for b in self.boxes[mesh]] if tuple(scale) != (1, 1, 1) else self.boxes[mesh]
                    json.dump(d, open(p, "w"), indent=0)
                    break
                except ValueError:
                    pass
        if show:
            shoot(mesh, (lo, hi), cam)
            for n, c, target, r in shots:
                t = Vector(target)
                shoot(mesh + "_" + n, (t - Vector((r, r, r)), t + Vector((r, r, r))), c)
        ob.hide_render = True
        return ob


def _flat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    pic = os.path.join(TEX, "T_%s_BC.png" % name[2:])
    if os.path.exists(pic):                                                        # preview only
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(pic)
        m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
        if "ChainLink" in name:
            m.node_tree.links.new(t.outputs[1], b.inputs["Alpha"])
    if "Glow" in name:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1.0, 0.62, 0.26, 1), 6.0
    return m


def quad(bm, uv, pts, uvs, slot):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = slot
    for l, q in zip(f.loops, uvs):
        l[uv].uv = q
    return f


def tint(bm, uv, build, slot, uvxy=(0.5, 0.5)):
    """Extra geometry (lamp glass) in its own slot: build(t) fills a bmesh"""
    t = bmesh.new()
    build(t)
    new = {v: bm.verts.new(v.co) for v in t.verts}
    for f in t.faces:
        g = bm.faces.new([new[v] for v in f.verts])
        g.material_index, g.smooth = slot, True
        for l in g.loops:
            l[uv].uv = uvxy
    t.free()


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = dict(x.split("=", 1) for x in a if "=" in x)
    return [x for x in a if "=" not in x], float(o.get("q", 1.0))  # q: texture size factor while working


style("enamel_green", like="enamel_white", a="#3F5F4C", b="#2F4A3B", under="#1E1C1B", wear=0.35, rust=0.25, dust=0.0)
