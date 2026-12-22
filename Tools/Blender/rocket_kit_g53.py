"""
G-53, the scrap rocket: shared shapes, worn styles and the eight-chair set. Built on the dorm kitchen's Kit, so every part can
be baked with Asset.finish() like the dorm props. Metres, Z up, the pad's surface at z = 0, the door faces -Y.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import dorm_detail_kit as kit
from build_dorm_kitchen_g27 import Kit, axes, overlay
from dorm_detail_kit import style
from mathutils import Euler, Matrix, Vector, noise

PI, TAU = math.pi, 2 * math.pi
UP = Vector((0, 0, 1))

# old paint: hardly any of it left whole
for n_, a_, b_, r_ in (("ship_white", "#A39C89", "#6F6757", 0.50), ("ship_navy", "#2C3B4A", "#1F2A35", 0.62), ("ship_red", "#7E3227", "#5A241C", 0.70),
                       ("ship_green", "#5E6E57", "#434F3E", 0.66), ("van_blue", "#48626B", "#334850", 0.58), ("sign_yellow", "#94752F", "#6A5220", 0.62),
                       ("drum_blue", "#30495C", "#223542", 0.60), ("drum_green", "#4C5F47", "#36452F", 0.66), ("cell_door", "#73806F", "#535F50", 0.58),
                       ("chair_green", "#5D7263", "#44554A", 0.5)):
    style(n_, like="paint_white", a=a_, b=b_, under="#6E6259", wear=0.95, rust=r_, rough=0.72, streaks=0.9)
style("tin_old", like="tin", a="#84898A", b="#686E70", rust=0.70, streaks=0.95, rough=0.6)
style("tin_roof", like="tin", a="#666A6A", b="#4D5153", rust=0.80, streaks=0.95, rough=0.72)
style("tin_dead", like="steel_rusty", a="#574236", b="#5C3A28", rust=0.85, streaks=0.8)
style("rail", like="steel_rusty", a="#5B4336", b="#6E452C", rust=0.8)
style("primer_old", like="paint_red", a="#74382B", b="#54291F", under="#5F554C", wear=0.95, rust=0.72, rough=0.8, streaks=0.8)
style("weld", like="steel_dark", a="#4A4139", b="#2F2A26", under="#8A8078", rust=0.35)
style("wood_grey", like="wood_weathered", a="#7E7363", b="#4F473C", under="#9C8F7B", wear=0.6)
style("ply", like="wood_pale", a="#A07E4E", b="#745833", under="#C5A677")
style("chalk", kind="metal", a="#C9C2AE", b="#A39C88", under="#5C4A37", wear=1.0, rust=0.0, rough=0.9, bump=0.02)
style("mattress", like="cloth_canvas", a="#A79D88", b="#7F7563", under="#C2B9A4", bump=0.35)
style("blanket", like="cloth_canvas", a="#5B5F55", b="#43473F", under="#7E8276", bump=0.5)
style("foam", kind="plain", a="#B59A58", b="#8E743D", under="#CBB47A", wear=0.3, rough=0.97, bump=0.7)
style("tape_grey", kind="plain", a="#8B8E8E", b="#6B6E6F", under="#A9ABAB", wear=0.4, rough=0.5, bump=0.12)
style("plastic_old", like="plastic_white", a="#B9B4A3", b="#8F8976", under="#D8D4C6", streaks=0.8, grime=1.0, rough=0.6)
style("copper_old", like="steel", a="#8A5637", b="#4F6B5C", under="#B9764C", rust=0.1, rough=0.5, streaks=0.5)
style("buoy", like="paint_red", a="#5A1F17", b="#36140F", under="#4E4038", wear=0.8, rust=0.74, rough=0.85, streaks=0.9)
style("tyre", like="rubber", a="#262525", b="#1A1919", under="#55504A", dust=0.8, rough=0.95, bump=0.4)
style("leather_strap", like="leather_black", a="#4A3222", b="#332217", under="#7E5F45")
style("hose_old", like="rubber", a="#3C4A3C", b="#28332A", under="#6F7A68", rough=0.7)
style("glass_dirty", like="glass_green", a="#5E6E6B", b="#3F4B49", under="#8B9A95", rough=0.2, grime=0.9, streaks=0.8)


_AGED = set()
# parts that have not stood in salt air for years keep the dorm kit's look
_YOUNG = ("wood_", "ply", "chalk", "mattress", "blanket", "foam", "tape_grey", "glass_", "rope", "cloth_", "rubber", "tyre", "hose", "leather", "plastic", "slab", "rock",
          "ground", "stripe", "dummy", "screen_on", "lamp_on", "button_red", "soot", "brass")


def aged(name):
    """The kit's material, older: brown-black rust in big fields with small ones round them, soot and oil running down."""
    m = kit._material(name)
    if name in _AGED or name.startswith(_YOUNG):
        return m
    _AGED.add(name)
    nt = m.node_tree
    for x in nt.nodes:
        if x.type == "MIX" and x.data_type == "RGBA":
            for i in x.inputs:
                if i.type == "RGBA" and not i.is_linked:
                    for old, new in (("#4A2616", "#2A1812"), ("#A0562A", "#6B3A20")):
                        if all(abs(u - v) < 1e-4 for u, v in zip(i.default_value, kit.lin(old))):
                            i.default_value = kit.lin(new)
    seed = float(sum(map(ord, name)) % 97)

    def shifted(n, pos, k):
        return n("ShaderNodeVectorMath", {0: n("ShaderNodeVectorMath", {0: pos, 1: k}, operation="MULTIPLY"), 1: (seed, seed * 0.7, 0)}, operation="ADD")

    def fields(n, pos):  # whole areas gone to rust
        v = n("ShaderNodeTexNoise", {"Vector": shifted(n, pos, (1, 1, 1)), "Scale": 1.7, "Detail": 12.0, "Roughness": 0.72})
        return n("ShaderNodeMapRange", {"Value": v, "From Min": 0.54, "From Max": 0.60, "To Max": 0.80})

    def runs(n, pos):  # soot and oil
        v = n("ShaderNodeTexNoise", {"Vector": shifted(n, pos, (6.0, 6.0, 0.45)), "Scale": 1.5, "Detail": 9.0, "Roughness": 0.68})
        return n("ShaderNodeMapRange", {"Value": v, "From Min": 0.50, "From Max": 0.74, "To Max": 0.82})

    def bloom(n, pos):  # brighter new rust inside it
        v = n("ShaderNodeTexNoise", {"Vector": shifted(n, pos, (1, 1, 1)), "Scale": 6.5, "Detail": 10.0, "Roughness": 0.75})
        return n("ShaderNodeMapRange", {"Value": v, "From Min": 0.60, "From Max": 0.68, "To Max": 0.45})
    overlay(name, "#40261A", fields)
    overlay(name, "#7E4526", bloom)
    overlay(name, "#1B1613", runs)
    return m


def Asset_lathe(a, *args):
    kit.Asset.lathe(a, *args)


class Part(Kit):
    """A Kit that joins the open scene instead of starting an empty one; done() makes the object."""

    lite = 0  # 1 = the game's version: ropes, chains and bolts with fewer faces; 2 = the bought parts: also sheets without a back (their material is two-sided)

    def __init__(self, name, seed=1):
        self.name, self.rng = name, random.Random(seed)
        self.lod = 0.75 if self.lite else 1.0
        self.bm = bmesh.new()
        self.pc = self.bm.verts.layers.float_vector.new("pc")
        self.pr = self.bm.verts.layers.float.new("pr")
        self.td = self.bm.faces.layers.float.new("td")
        self.mats, self.density = [], 1.0
        self.frame = Matrix.Identity(4)

    def done(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(aged(m))
        ob = bpy.data.objects.new(self.name, me)
        ob["tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def bake(self, tex=1024, hulls=(), folder="Rocket/Scrap", **kw):
        """Texture set and FBX for the game. hulls: point lists, each becomes one convex collision body. Nothing else may be in the scene."""
        kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", *folder.split("/"))
        kit.TEX = os.path.join(kit.OUT, "Textures")
        os.makedirs(kit.TEX, exist_ok=True)
        for m in self.mats:
            aged(m)
        ob = kit.Asset.finish(self, tex=tex, preview=False, **kw)
        bpy.ops.object.select_all(action="DESELECT")
        made = []
        for i, pts in enumerate(hulls):
            b = bmesh.new()
            for p in pts:
                b.verts.new(p)
            bmesh.ops.convex_hull(b, input=b.verts)
            me = bpy.data.meshes.new("UCX_%s_%02d" % (self.name, i))
            b.to_mesh(me)
            b.free()
            o = bpy.data.objects.new(me.name, me)
            bpy.context.scene.collection.objects.link(o)
            o.select_set(True)
            made.append(o)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        for o in made:
            bpy.data.objects.remove(o)
        print("[G53] %s: %d hulls" % (self.name, len(hulls)))
        return ob

    def box(self, size, loc, mat, rot=(0, 0, 0), bevel=0.004, **kw):
        if self.lite and bevel < 0.0035:
            bevel = 0  # nobody sees a 2 mm edge, the wear at the edges is in the texture
        super().box(size, loc, mat, rot, bevel, **kw)

    def sheet(self, fn, us, vs, mat, hole=None, closed=False):
        """A skin on fn(u, v) without thickness. Its front is where du x dv points. closed: the last column is the first one, as on a drum."""
        t = bmesh.new()
        g = [[t.verts.new(fn(u, v)) for u in (us[:-1] if closed else us)] for v in vs]
        if closed:
            g = [r + r[:1] for r in g]
        for j in range(len(vs) - 1):
            for i in range(len(us) - 1):
                if not (hole and hole((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2)):
                    t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
        for v in [v for v in t.verts if not v.link_faces]:
            t.verts.remove(v)
        n = len(t.faces)
        t.faces.ensure_lookup_table()
        t.faces[0].normal_update()
        want = (self.frame.to_3x3() @ t.faces[0].normal).normalized()
        self.add(t, mat)
        self.bm.faces.ensure_lookup_table()
        new = self.bm.faces[-n:]
        new[0].normal_update()
        if new[0].normal.dot(want) < 0:
            for f in new:
                f.normal_flip()

    def nail(self, loc, normal=(0, 0, 1), r=0.007, mat="steel_rusty"):
        if self.lite < 2:
            return super().nail(loc, normal, r, mat)
        t = bmesh.new()
        ring, top = [t.verts.new((r * math.cos(i * TAU / 6), r * math.sin(i * TAU / 6), -0.0025)) for i in range(6)], t.verts.new((0, 0, 0.0045))
        for i in range(6):
            t.faces.new((ring[i], ring[(i + 1) % 6], top)).smooth = True
        t.faces.new(ring[::-1])  # closed only so that the front is found
        self.add(t, mat, loc, Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix())
        self.bm.faces.ensure_lookup_table()
        self.bm.faces.remove(self.bm.faces[-1])

    def cyl(self, r, h, loc, mat, rot=(0, 0, 0), segs=20, r2=None, bevel=0.0, cap=True):
        if self.lite > 1:
            segs, bevel = max(8, round(segs * 0.72)), bevel if bevel > 0.005 else 0.0
        super().cyl(r, h, loc, mat, rot, segs, r2, bevel, cap)

    def bolt(self, loc, mat="steel_rusty", normal=(0, 0, 1), r=0.008):
        if not self.lite:
            return super().bolt(loc, mat, normal, r)
        t = bmesh.new()
        lo, hi = ([t.verts.new((k * r * math.cos(i * TAU / 6), k * r * math.sin(i * TAU / 6), z)) for i in range(6)] for k, z in ((1.0, -0.002), (0.9, r * 0.8)))
        for i in range(6):
            t.faces.new((lo[i], lo[(i + 1) % 6], hi[(i + 1) % 6], hi[i]))
        t.faces.new(hi)
        self.add(t, mat, loc, Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix())

    def lash(self, c, axis, r, turns=3, rr=0.006, mat="rope", pitch=2.1):
        if not self.lite:
            return super().lash(c, axis, r, turns, rr, mat, pitch)
        # one sleeve with the rope's ridges: a third of the faces of a wound rope
        n, q = turns, Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix()
        prof = [(r * 0.96, -n * rr * pitch / 2)]
        for i in range(n):
            z = (i + 0.5 - n / 2) * rr * pitch
            prof += [(r + rr * 0.9, z), (r + rr * 0.1, z + rr * pitch / 2)]
        Asset_lathe(self, prof, c, mat, q, 9)

    def lash_post(self, c, hx, hy, ang, turns=5, rr=0.0075, mat="rope", pitch=2.1):
        """Rope round an upright square post (half sizes hx, hy, turned by ang): it lies flat on the sides and bends at the corners."""
        c, R, k = Vector(c), Matrix.Rotation(ang, 3, "Z"), 0.012
        flat = [(hx, -hy + k), (hx, hy - k), (hx - k, hy), (-hx + k, hy), (-hx, hy - k), (-hx, -hy + k), (-hx + k, -hy), (hx - k, -hy)]
        prof = [(-0.004, -turns * rr * pitch / 2)]
        for i in range(turns):
            z = (i + 0.5 - turns / 2) * rr * pitch
            prof += [(rr * 1.7, z), (rr * 0.7, z + rr * pitch / 2)]
        prof.append((-0.004, prof[-1][1]))
        t, G = bmesh.new(), []
        for o, z in prof:
            G.append([t.verts.new(c + R @ Vector((x + math.copysign(o, x) * (1 if i % 4 in (0, 1) else 0.6), y + math.copysign(o, y) * (1 if i % 4 in (2, 3) else 0.6),
                                                  z + (i / 8 - 0.5) * rr * 0.8))) for i, (x, y) in enumerate(flat)])
        for A, B in zip(G, G[1:]):
            for i in range(8):
                t.faces.new((A[i], A[(i + 1) % 8], B[(i + 1) % 8], B[i])).smooth = True
        self.add(t, mat)

    # -- what scrap is held together with
    def weld(self, pts, r=0.008, mat="weld", step=0.035):
        """A home-made weld: a lumpy bead along the points."""
        P, out = [Vector(p) for p in pts], []
        for a, b in zip(P, P[1:]):
            k = max(1, int((b - a).length / (step * (1.6 if self.lite > 1 else 1))))
            out += [a.lerp(b, i / k) for i in range(k)]
        out.append(P[-1])
        t, rings, sd, e = bmesh.new(), [], self.u(0, 99), 3 if self.lite > 1 else 4
        up = None
        for i, p in enumerate(out):
            d = (out[min(i + 1, len(out) - 1)] - out[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            s, rr = d.cross(up), r * (0.75 + 0.75 * abs(noise.noise((sd, i * 0.9, 0)))) * (1.25 if i % 2 else 0.85)
            rings.append([t.verts.new(p + (up * math.cos(k * TAU / e) + s * math.sin(k * TAU / e)) * rr) for k in range(e)])
        for A, B in zip(rings, rings[1:]):
            for k in range(e):
                t.faces.new((A[k], A[(k + 1) % e], B[(k + 1) % e], B[k])).smooth = True
        self.add(t, mat)

    def angle(self, p0, p1, w, mat, d1, d2, t=0.008):
        """Angle iron: two flanges from the edge p0-p1 towards d1 and d2."""
        for d, o in ((d1, d2), (d2, d1)):
            d, o = Vector(d).normalized(), Vector(o).normalized()
            self.beam(Vector(p0) + d * w / 2, Vector(p1) + d * w / 2, w, t, mat, up=o, bevel=0.002)

    def ibeam(self, p0, p1, w, h, mat, up, t=0.011):
        up = Vector(up).normalized()
        for s in (-1, 1):
            self.beam(Vector(p0) + up * s * h / 2, Vector(p1) + up * s * h / 2, w, t, mat, up=up, bevel=0.002)
        self.beam(p0, p1, t, h, mat, up=up, bevel=0.0)

    def spring(self, p0, p1, r, wire, turns, mat):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        x = d.orthogonal().normalized()
        y = d.cross(x)
        e = 8 if self.lite > 1 else 10
        n = turns * e
        self.tube([p0.lerp(p1, i / n) + (x * math.cos(i * TAU / e) + y * math.sin(i * TAU / e)) * r for i in range(n + 1)], wire, mat, segs=4 if self.lite > 1 else 5)

    def wrap(self, p, axis, r, w=0.05, mat="tape_grey"):
        """Tape or a cloth strip wound round a bar."""
        q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix()
        if self.lite > 1:
            return Asset_lathe(self, [(r * 0.98, -w / 2), (r + 0.005, -w / 2), (r + 0.004, w / 2), (r * 0.98, w / 2)], p, mat, q, 8)
        self.lathe([(r * 0.98, -w / 2), (r + 0.004, -w / 2), (r + 0.006, -w * 0.1), (r + 0.003, w * 0.1), (r + 0.005, w / 2), (r * 0.98, w / 2)], p, mat, rot=q, segs=10)

    def chain(self, p0, p1, sag=0.0, link=0.045, r=0.0055, mat="steel_rusty", seg=0):
        p0, p1 = Vector(p0), Vector(p1)
        n = max(2, int((p1 - p0).length / (link * 0.78)))
        for i in range(n):
            f0, f1 = i / n, (i + 1) / n
            a = p0.lerp(p1, f0) - UP * sag * 4 * f0 * (1 - f0)
            b = p0.lerp(p1, f1) - UP * sag * 4 * f1 * (1 - f1)
            d = (b - a).normalized()
            x = d.orthogonal().normalized()
            if i % 2:
                x = d.cross(x)
            c = (a + b) / 2
            e = seg or (6 if self.lite else 8)
            kit.Asset.tube(self, [c + d * link * 0.5 * math.cos(k * TAU / e) * 1.1 + x * link * 0.3 * math.sin(k * TAU / e) for k in range(e)], r, mat, 3 if self.lite else 4, True)

    def wheel_valve(self, c, n, r=0.09, mat="ship_red"):
        n = Vector(n).normalized()
        x = n.orthogonal().normalized()
        y = n.cross(x)
        c = Vector(c)
        self.tube([c + (x * math.cos(k * TAU / 14) + y * math.sin(k * TAU / 14)) * r for k in range(14)], 0.010, mat, segs=6, closed=True)
        for k in range(3):
            d = x * math.cos(k * PI / 3) + y * math.sin(k * PI / 3)
            self.tube([c - d * r, c + d * r], 0.006, mat, segs=5)
        self.tube([c - n * 0.07, c + n * 0.02], 0.012, "steel_rusty", segs=7)


# ---- the chairs: ordinary loose chairs, 0..3. Origin on the floor under the seat, the sitter looks along +Y ----------------------
def wood_chair(a, k=0):
    w = "wood_weathered" if k % 2 == 0 else "wood_dark"
    for s in (-1, 1):
        a.beam((s * 0.185, 0.19, 0.0), (s * 0.178, 0.178, 0.43), 0.036, 0.036, w, up=(0, 1, 0), bevel=0.004)
        for p, q in (((s * 0.19, -0.215, 0.0), (s * 0.18, -0.185, 0.44)), ((s * 0.18, -0.185, 0.44), (s * 0.175, -0.265, 0.90))):
            a.beam(p, q, 0.034, 0.038, w, up=(0, 1, 0), bevel=0.004)
        a.beam((s * 0.183, -0.17, 0.375), (s * 0.18, 0.17, 0.375), 0.02, 0.055, w)
        a.tube([(s * 0.188, -0.20, 0.17), (s * 0.183, 0.185, 0.18)], 0.011, w, segs=7)
        a.tube([(s * 0.188, -0.20, 0.28), (s * 0.183, 0.183, 0.285)], 0.010, w, segs=7)
    for y in (0.178, -0.186):
        a.beam((-0.17, y, 0.375), (0.17, y, 0.375), 0.02, 0.055, w)
    a.tube([(-0.186, 0.187, 0.22), (0.186, 0.187, 0.225)], 0.011, w, segs=7)
    y = -0.2
    for i, (bw, m) in enumerate(((0.108, w), (0.098, w), (0.112, "ply"), (0.09, w))):  # one seat board is newer
        a.box((0.43 - 0.012 * (i == 2), bw - 0.005, 0.019), (0.004 * (-1) ** i, y + bw / 2, 0.445), m, bevel=0.004, warp=0.002, cuts=2, rot=(0, 0, a.u(-0.01, 0.01)))
        for s in (-1, 1):
            a.nail((s * 0.182, y + bw / 2 + a.u(-0.02, 0.02), 0.4555))
        y += bw
    for z, h, dy in ((0.60, 0.05, -0.215), (0.71, 0.05, -0.235)):
        a.box((0.33, 0.014, h), (0, dy, z), w, bevel=0.003, rot=(0.17, 0, a.u(-0.012, 0.012)))
    a.box((0.40, 0.018, 0.085), (0, -0.258, 0.85), w, bevel=0.006, rot=(0.17, 0, 0.0))
    a.box((0.31, 0.012, 0.04), (0.0, -0.222, 0.714), "wood_pale", bevel=0.003, rot=(0.17, 0.05, 0))  # nailed over a cracked slat
    for x, z in ((-0.13, 0.7205), (0.13, 0.7075)):
        a.nail((x, -0.2155, z), (0, 1, 0.17))
    a.lash((0.183, 0.186, 0.225), (0, 0, 1), 0.026, turns=4, rr=0.005)
    a.lash((-0.182, -0.19, 0.40), (0, 0.1, 1), 0.027, turns=3, rr=0.005)


def folding_chair(a, k=0):
    m = ("chair_green", "ship_red")[k % 2]
    for s in (-1, 1):
        x = s * 0.205
        a.tube([(x, 0.23, 0.012), (x, -0.06, 0.45), (x, -0.20, 0.66), (x, -0.235, 0.84)], 0.0115, m, segs=9, smooth_path=3)
        a.tube([(x - s * 0.024, -0.24, 0.012), (x - s * 0.024, 0.19, 0.435)], 0.0115, m, segs=9)
        a.cyl(0.008, 0.045, (x - s * 0.012, 0.018, 0.268), "steel_rusty", rot=(0, PI / 2, 0), segs=8)
        a.wrap((x, 0.232, 0.018), (0, -0.55, 0.83), 0.0125, 0.035, "rubber")
        a.wrap((x - s * 0.024, -0.236, 0.018), (0, 0.7, 0.7), 0.0125, 0.035, "rubber")
    a.tube([(-0.205, -0.235, 0.84), (-0.17, -0.238, 0.875), (0.17, -0.238, 0.875), (0.205, -0.235, 0.84)], 0.0115, m, segs=9, smooth_path=3)
    for y, z, w_ in ((0.17, 0.10, 0.205), (-0.19, 0.06, 0.181)):
        a.tube([(-w_, y, z + 0.003), (w_, y, z)], 0.0095, m, segs=8)
    sd = a.u(0, 99)

    def seat(u, v):
        x, y = (u - 0.5) * 0.385, -0.185 + 0.385 * v
        e = max(abs(2 * u - 1), abs(2 * v - 1))
        return x, y, 0.452 - 0.012 * (1 - e ** 3) - 0.014 * max(0, e - 0.9) / 0.1 - 0.012 * noise.noise((u * 3 + sd, v * 3, 0)) - 0.02 * max(0, 2 * v - 1.75) / 0.25
    a.shell(seat, 12, 12, 0.0022, m)

    def back(u, v):
        x = (u - 0.5) * 0.385
        return x, -0.205 - 0.028 * v - 0.03 * (1 - (2 * u - 1) ** 2) + 0.012 * noise.noise((u * 3, v * 2, sd)), 0.64 + 0.19 * v
    a.shell(back, 12, 6, 0.0022, "tin_dead" if k % 2 == 0 else m)
    for s in (-1, 1):
        for z in (0.67, 0.80):
            a.bolt((s * 0.183, -0.202 - 0.1 * (z - 0.64), z), normal=(0, 1, 0.1), r=0.007)
    a.wrap((0.205, -0.13, 0.555), (0, -0.55, 0.83), 0.0125, 0.09, "tape_grey")
    a.weld([(-0.18, 0.19, 0.440), (-0.12, 0.196, 0.437)], 0.006)


def plastic_chair(a, k=0):
    m = "plastic_old"

    def prof(v):  # front lip, seat, bend, back
        P = ((0.235, 0.405), (0.225, 0.435), (0.10, 0.437), (-0.08, 0.425), (-0.175, 0.435), (-0.215, 0.50), (-0.245, 0.65), (-0.275, 0.79), (-0.29, 0.84))
        f = v * (len(P) - 1)
        i = min(len(P) - 2, int(f))
        t = f - i
        return P[i][0] + (P[i + 1][0] - P[i][0]) * t, P[i][1] + (P[i + 1][1] - P[i][1]) * t

    def fn(u, v):
        y, z = prof(v)
        w = 0.455 - 0.05 * max(0, v - 0.55) / 0.45
        x, e = (u - 0.5) * w, abs(2 * u - 1)
        if v < 0.55:
            return x, y, z + 0.020 * e ** 4 - 0.004
        top = 0.05 * (1 - e ** 2) * max(0, (v - 0.9) / 0.1)
        return x, y + 0.045 * e ** 2, z + top

    def hole(u, v):
        return (0.70 < v < 0.93 and abs(math.sin((u - 0.5) * 6 * PI)) > 0.80 and abs(2 * u - 1) < 0.82) or (0.18 < v < 0.40 and abs((u * 7) % 1 - 0.5) < 0.1 and 0.2 < u < 0.8)
    a.shell(fn, *((24, 22) if a.lite else (42, 32)), 0.005, m, hole=hole)
    for s in (-1, 1):
        for y0, y1, z1 in ((0.262, 0.205, 0.425), (-0.285, -0.185, 0.43)):
            sg = 1 if y0 > 0 else -1
            rings = []
            for f in (0.0, 0.5, 1.0):
                cx, cy, w = s * (0.255 - 0.045 * f), y0 + (y1 - y0) * f, 0.024 + 0.022 * f
                rings.append([(cx - s * w, cy, z1 * f), (cx, cy, z1 * f), (cx, cy - sg * w, z1 * f), (cx - s * 0.006, cy - sg * w, z1 * f), (cx - s * 0.006, cy - sg * 0.006, z1 * f),
                              (cx - s * w, cy - sg * 0.006, z1 * f)])
            a.loft(rings, m, smooth=False)
        a.tube([(s * 0.222, 0.205, 0.425), (s * 0.245, 0.20, 0.60), (s * 0.25, 0.14, 0.645), (s * 0.243, -0.10, 0.645), (s * 0.215, -0.215, 0.655)], 0.017, m, segs=8, smooth_path=3)
    a.wrap((0.243, 0.10, 0.646), (0, 1, 0), 0.0175, 0.11)  # a broken arm rest, taped and wired
    for y in (0.055, 0.145):
        a.lash((0.243, y, 0.646), (0, 1, 0), 0.021, turns=2, rr=0.0022, mat="steel_rusty")
    a.tube([(-0.05, -0.243, 0.82), (-0.06, -0.225, 0.74), (-0.045, -0.215, 0.66)], 0.0022, "steel_rusty", segs=4)
    for i in range(4):
        a.tube([(-0.075, -0.222 - i * 0.004, 0.68 + i * 0.03), (-0.035, -0.219 - i * 0.004, 0.695 + i * 0.03)], 0.0018, "steel_rusty", segs=4)


def school_chair(a, k=0):
    m = "tin_dead" if k % 2 else "steel_rusty"
    for s in (-1, 1):
        x = s * 0.19
        a.tube([(x * 1.08, 0.215, 0.012), (x, 0.19, 0.41), (x, 0.14, 0.432), (x, -0.13, 0.432), (x, -0.185, 0.47), (x, -0.235, 0.82)], 0.011, m, segs=9, smooth_path=3)
        a.tube([(x * 1.08, -0.235, 0.012), (x, -0.10, 0.425)], 0.011, m, segs=9)
        a.weld([(x, -0.115, 0.420), (x, -0.085, 0.424)], 0.008)
        for y in (0.216, -0.236):
            a.cyl(0.015, 0.024, (x * 1.08, y, 0.012), "rubber", segs=9, bevel=0.002)
    a.tube([(-0.195, 0.202, 0.24), (0.195, 0.202, 0.24)], 0.009, m, segs=8)
    a.tube([(-0.2, -0.17, 0.205), (0.2, -0.17, 0.21)], 0.009, m, segs=8)

    def seat(u, v):
        x, y = (u - 0.5) * 0.40, -0.17 + 0.385 * v
        return x, y, 0.452 + 0.016 * abs(2 * u - 1) ** 2 - 0.03 * max(0, v - 0.75) ** 2 * 16 * 0.6 - 0.006
    a.shell(seat, 10, 10, 0.011, "ply")

    def back(u, v):
        x = (u - 0.5) * 0.41
        return x, -0.222 - 0.018 * v - 0.028 * (1 - (2 * u - 1) ** 2), 0.665 + 0.165 * v
    a.shell(back, 10, 5, 0.011, "ply")
    for s in (-1, 1):
        for y in (-0.10, 0.12):
            a.bolt((s * 0.165, y, 0.4645), r=0.007)
        for z in (0.70, 0.79):
            a.bolt((s * 0.178, -0.214 - 0.1 * (z - 0.665), z), normal=(0, 1, 0), r=0.007)
    sd = a.u(0, 99)

    def pad(u, v):  # a torn piece of foam under a blanket scrap, taped down
        x, y = (u - 0.5) * 0.35, -0.145 + 0.30 * v
        e = 1 - max(abs(2 * u - 1), abs(2 * v - 1)) ** 5
        return x + 0.012 * noise.noise((v * 5, sd, 1)), y + 0.012 * noise.noise((u * 5, sd, 2)), 0.462 + e * (0.034 + 0.012 * noise.noise((u * 4 + sd, v * 4, 0)))
    a.shell(pad, *((9, 9) if a.lite else (14, 14)), 0.004, "blanket" if k % 2 == 0 else "cloth_red", hole=lambda u, v: math.hypot(u - 0.72, (v - 0.3) * 1.2) < 0.13 + 0.05 * noise.noise((u * 14, v * 14, sd)))
    a.box((0.13, 0.12, 0.022), (0.075, -0.05, 0.474), "foam", bevel=0.006)
    for y in (-0.03, 0.07):
        a.shell(lambda u, v, y=y: ((u - 0.5) * 0.39, y + 0.048 * (v - 0.5) + 0.004 * math.sin(9 * u), 0.5 - 0.034 * abs(2 * u - 1) ** 6), 14, 2, 0.0015, "tape_grey")


CHAIRS = (wood_chair, folding_chair, plastic_chair, school_chair)


def chair(name, i, loc=(0, 0, 0), yaw=0.0, seed=None):
    a = Part(name, seed if seed is not None else 40 + i)
    with a.at(loc, (0, 0, yaw)):
        CHAIRS[i % 4](a, i // 4)
    return a.done()
