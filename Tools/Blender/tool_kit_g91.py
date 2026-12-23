"""
G-91: what the new tools (pick, axe, rod, headlamp) share: their materials, shapes that follow a handle, a second material for what
glows, a picture of all five levels side by side, and the icons. The models themselves: build_tool_{pick,axe,rod,lamp}_g91.py

One mesh per level with one baked 1024 texture set (one draw call however high the level):
  SourceArt/Art/Tools/G91/SM_Tool_<Tool>_L<1..5>.fbx, Textures/T_Tool_<Tool>_L<n>_{BC,N,ORM}.png; pictures: Saved/ToolsG91

Metres, Z up. Handles run along Z from 0 upwards; Blender (x, y, z) becomes (x, -y, z) in Unreal.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit                                                                      # noqa: E402
from dorm_detail_kit import style                                                                  # noqa: E402

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "G91")
ICONS = os.path.join(kit.ROOT, "SourceArt", "UI", "Theme", "IronBrass")
LOOK = os.path.join(kit.ROOT, "Saved", "ToolsG91")
kit.OUT, kit.TEX, kit.PREVIEW = OUT, os.path.join(OUT, "Textures"), LOOK

# -- materials, from the poorest level to the best ---------------------------------------------------------------------------
_near = dict(edge=0.004, dust=0.0, streaks=0.0)                                                    # small things seen from near: thin worn edges, no dirt from the ground
style("tk_wood_old", kind="wood", a="#8B7253", b="#58452F", under="#BBA27A", wear=0.6, rough=0.86, bump=0.8, grime=0.6, **_near)    # L1: grey, cracked
style("tk_wood_ash", kind="wood", a="#C08F54", b="#8E6131", under="#E2BF87", wear=0.45, rough=0.66, bump=0.55, grime=0.45, **_near)  # L2, L3: clean ash
style("tk_wood_red", kind="wood", a="#8A4527", b="#592613", under="#BE7645", wear=0.4, rough=0.48, bump=0.45, grime=0.4, **_near)   # L4: oiled red
style("tk_wood_dark", kind="wood", a="#5A3420", b="#331B0F", under="#8F5C39", wear=0.35, rough=0.38, bump=0.4, grime=0.35, **_near)  # L5: polished walnut
style("tk_iron_rust", like="steel_rusty", a="#5E4A3F", b="#7A4B2C", under="#A19B92", wear=0.6, rough=0.78, metal=0.55, rust=0.55, bump=0.35, **_near)  # L1
style("tk_iron", like="iron_cast", a="#474A4D", b="#33363A", under="#8C9093", wear=0.6, rough=0.55, metal=0.8, rust=0.12, bump=0.25, **_near)         # forged
style("tk_steel", like="steel_dark", a="#5C6468", b="#454B4F", under="#A9B0B3", wear=0.6, rough=0.42, metal=0.88, rust=0.04, bump=0.14, **_near)
style("tk_blue", like="steel_dark", a="#3A4A5C", b="#2A3644", under="#9FACB8", wear=0.55, rough=0.34, metal=0.9, rust=0.0, bump=0.08, **_near)        # blued steel, L4/L5
style("tk_edge", like="steel", a="#C3C9CC", b="#A3AAAE", under="#EEF1F2", wear=0.5, rough=0.24, metal=0.95, rust=0.0, bump=0.05, **_near)              # ground bright
style("tk_brass", like="steel", a="#C2943F", b="#9A702C", under="#F0D489", wear=0.6, rough=0.3, metal=0.92, rust=0.0, bump=0.08, **_near)
style("tk_brass_old", like="steel", a="#8F7038", b="#6A5128", under="#CDAA62", wear=0.6, rough=0.5, metal=0.8, rust=0.0, bump=0.2, **_near)
style("tk_copper", like="steel", a="#A95D3A", b="#7E4127", under="#E39A6E", wear=0.6, rough=0.36, metal=0.9, rust=0.0, bump=0.1, **_near)
style("tk_leather", like="leather_black", a="#7A4826", b="#57321B", under="#B27C4A", wear=0.6, rough=0.62, bump=0.35, **_near)
style("tk_leather_red", like="leather_black", a="#7C2B20", b="#571C15", under="#B5583F", wear=0.55, rough=0.58, bump=0.35, **_near)
style("tk_leather_dark", like="leather_black", a="#3A2A20", b="#281C15", under="#7A5A40", wear=0.5, rough=0.55, bump=0.35, **_near)
style("tk_cloth", kind="plain", a="#A08F70", b="#786A50", under="#C6B78F", wear=0.4, rough=0.95, bump=0.5, **_near)
style("tk_cord", kind="plain", a="#C9B488", b="#9C8658", under="#E2D2A6", wear=0.3, rough=0.88, bump=0.4, **_near)
style("tk_thread", kind="plain", a="#D9C48F", b="#B39C66", under="#EFE2B8", wear=0.2, rough=0.8, bump=0.2, **_near)
style("tk_cork", kind="plain", a="#C79A66", b="#A17645", under="#E0BC8B", wear=0.35, rough=0.9, bump=0.7, **_near)
style("tk_rubber", kind="plain", a="#2C2C2E", b="#1E1E20", under="#565452", wear=0.4, rough=0.7, bump=0.2, **_near)
style("tk_red", like="paint_red", a="#A93227", b="#83241C", under="#8D8A85", wear=0.45, rough=0.42, metal=0.0, **_near)       # painted steel
style("tk_green", like="paint_green", a="#4C6B4A", b="#395238", under="#8D8A85", wear=0.5, rough=0.5, **_near)
style("tk_mirror", like="steel", a="#D5DADC", b="#C2C8CB", under="#F4F6F7", wear=0.2, rough=0.12, metal=1.0, rust=0.0, bump=0.02, **_near)  # reflector
style("tk_glass", kind="plain", a="#E9DDBB", b="#D8C795", under="#FFF6DA", wear=0.1, rough=0.12, bump=0.02, **_near)


def sharp(t, angle=0.62):
    """Smooth faces, but a real edge wherever two of them meet at more than this angle (radians)"""
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    for f in t.faces:
        f.smooth = True
    es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle]
    if es:
        bmesh.ops.split_edges(t, edges=es)
        t.faces.layers.int.get("sharp") or t.faces.layers.int.new("sharp")


def frame(x_dir, z_dir):
    """A turn that lays local X along x_dir and local Z as near to z_dir as it can"""
    x = Vector(x_dir).normalized()
    y = Vector(z_dir).cross(x).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_4x4()


class Shaft:
    """A handle: rows of (z, rx, ry[, cx, cy]); its section is round (square=2) to boxy (square=4). Everything that sits on it asks it where."""
    def __init__(self, rows, square=2.4):
        self.rows, self.square = [tuple(r) + (0.0,) * (5 - len(r)) for r in rows], square

    def row(self, z):
        R = self.rows
        if z <= R[0][0]:
            return R[0][1:]
        for i in range(len(R) - 1):
            a, b = R[i], R[i + 1]
            if z <= b[0]:
                p, q, u = R[max(0, i - 1)], R[min(len(R) - 1, i + 2)], (z - a[0]) / max(1e-9, b[0] - a[0])
                return tuple(0.5 * (2 * b1 + (c1 - a1) * u + (2 * a1 - 5 * b1 + 4 * c1 - d1) * u * u + (3 * b1 - a1 - 3 * c1 + d1) * u ** 3)
                             for a1, b1, c1, d1 in zip(p[1:], a[1:], b[1:], q[1:]))
        return R[-1][1:]

    def at(self, z, g, out=0.0):
        """The point on the surface at height z and angle g (0 = +x, pi/2 = +y), out metres above it"""
        rx, ry, cx, cy = self.row(z)
        c, s, e = math.cos(g), math.sin(g), 2.0 / self.square
        n = Vector((c / rx, s / ry, 0)).normalized()
        return Vector((cx + rx * math.copysign(abs(c) ** e, c), cy + ry * math.copysign(abs(s) ** e, s), z)) + n * out

    def normal(self, z, g):
        return (self.at(z, g, 0.01) - self.at(z, g)).normalized()


class Tool(kit.Asset):
    """kit.Asset with real hard edges, things turned round an axis, and faces that glow"""
    def __init__(self, tool, level):
        super().__init__("SM_Tool_%s_L%s" % (tool, level), 91 + sum(map(ord, "%s%s" % (tool, level))))
        self.glow = self.bm.faces.layers.int.new("glow")
        self.spin, self.lit = None, False

    class _Set:
        def __init__(self, a, **kw): self.a, self.kw = a, kw
        def __enter__(self):
            self.old = {k: getattr(self.a, k) for k in self.kw}
            for k, v in self.kw.items():
                setattr(self.a, k, v)
        def __exit__(self, *_):
            for k, v in self.old.items():
                setattr(self.a, k, v)

    def moved(self, m):
        """with a.moved(Matrix): what is added inside is moved by it (nests)"""
        return Tool._Set(self, spin=m if self.spin is None else self.spin @ m)

    def turned(self, g, axis="Z"):
        return self.moved(Matrix.Rotation(g, 4, axis))

    def glowing(self):
        """with a.glowing(): these faces get the second material, the lit one (lens, bulb)"""
        return Tool._Set(self, lit=True)

    def fine(self, k=2.0):
        """with a.fine(): k times the texture density (parts right before the eyes); k < 1 for what nobody sees"""
        return Tool._Set(self, density=k)

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        if self.spin is not None:
            r = rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()
            m = self.spin @ Matrix.Translation(Vector(loc)) @ r
            loc, rot = m.translation, m.to_3x3().to_4x4()
        n = len(self.bm.faces)
        # cut at its hard edges a mesh is loose pieces, and kit.Asset.add would guess the outside of each anew: they keep the side sharp() found
        way = [f.normal.copy() for f in tmp.faces] if tmp.faces.layers.int.get("sharp") else ()
        turn = (rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()).to_3x3()
        super().add(tmp, mat, loc, rot, smooth, pc)
        if way:
            self.bm.faces.ensure_lookup_table()
            for i, w in enumerate(way):
                f = self.bm.faces[n + i]
                f.normal_update()
                if f.normal.dot(turn @ w) < 0:
                    f.normal_flip()
        if self.lit:
            self.bm.faces.ensure_lookup_table()
            for i in range(n, len(self.bm.faces)):
                self.bm.faces[i][self.glow] = 1

    # -- shapes ---------------------------------------------------------------------------------------------------------------
    def loft(self, sections, mat, closed=False, caps=True, angle=0.62, bevel=0.0, along=None):
        """A skin over sections (lists of the same number of points, each a closed outline): heads, blades, spikes. The grain runs along."""
        t = bmesh.new()
        rows = [[t.verts.new(p) for p in s] for s in sections]
        n, m = len(rows), len(rows[0])
        for i in range(n if closed else n - 1):
            p, q = rows[i], rows[(i + 1) % n]
            for k in range(m):
                j = (k + 1) % m
                vs = [p[k], p[j], q[j], q[k]]
                keep = [v for x, v in enumerate(vs) if all((v.co - w.co).length > 1e-6 for w in vs[:x])]
                if len(keep) >= 3:
                    t.faces.new(keep)
        if caps and not closed:
            for r in (rows[0], rows[-1]):
                keep = [v for x, v in enumerate(r) if all((v.co - w.co).length > 1e-6 for w in r[:x])]
                if len(keep) >= 3:
                    t.faces.new(keep)
        at, run, mids = {}, 0.0, [sum((v.co for v in r), Vector()) / m for r in rows]
        for i, r in enumerate(rows):
            run += (mids[i] - mids[i - 1]).length if i else 0.0
            for v in r:
                d = v.co - mids[i]
                at[v] = (run, d.dot(Vector((0.36, 0.86, 0.36))), d.dot(Vector((-0.6, 0.1, 0.79))))
        bmesh.ops.remove_doubles(t, verts=[v for v in t.verts if v not in at], dist=1e-6)
        if bevel:
            bmesh.ops.recalc_face_normals(t, faces=t.faces)
            was = [(v.co.copy(), p) for v, p in at.items() if v.is_valid]
            es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle]
            bmesh.ops.bevel(t, geom=es, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
            at = {v: min(was, key=lambda q: (q[0] - v.co).length_squared)[1] for v in t.verts}
        co = {tuple(round(x, 6) for x in v.co): p for v, p in at.items() if v.is_valid}
        sharp(t, angle)
        self.add(t, mat, pc=lambda v: co.get(tuple(round(x, 6) for x in v.co), tuple(v.co)))

    def plate(self, pts, y0, y1, mat, bevel=0.0025, axis="Y"):
        """A flat piece: its outline in (x, z) for axis Y, (x, y) for axis Z, (y, z) for axis X, thick from y0 to y1"""
        lay = {"Y": lambda p, h: (p[0], h, p[1]), "Z": lambda p, h: (p[0], p[1], h), "X": lambda p, h: (h, p[0], p[1])}[axis]
        t = bmesh.new()
        f = t.faces.new([t.verts.new(lay(p, y0)) for p in pts])
        new = bmesh.ops.extrude_face_region(t, geom=[f])["geom"]
        bmesh.ops.translate(t, vec=lay((0, 0), y1 - y0), verts=[v for v in new if isinstance(v, bmesh.types.BMVert)])
        if bevel:
            bmesh.ops.recalc_face_normals(t, faces=t.faces)
            es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6]
            bmesh.ops.bevel(t, geom=es, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
        self.add(t, mat)

    def shaft(self, sh, mat, segs=16, step=0.03, z0=None, z1=None, out=0.0):
        """The handle itself, rounded at both ends"""
        z0, z1 = sh.rows[0][0] if z0 is None else z0, sh.rows[-1][0] if z1 is None else z1
        n = max(2, round((z1 - z0) / step))
        zs = [(z0 + 0.0, -0.007), (z0 + 0.003, -0.002), (z0 + 0.009, 0.0)] + [(z0 + (z1 - z0) * i / n, 0.0) for i in range(1, n)] + [(z1 - 0.009, 0.0), (z1 - 0.003, -0.002), (z1, -0.007)]
        self.loft([[sh.at(z, 2 * PI * k / segs, out + o) for k in range(segs)] for z, o in zs], mat, angle=0.9)

    def ring(self, sh, z0, z1, thick, mat, segs=18, lip=0.0, sink=0.002, tilt=0.0):
        """A collar round the handle from z0 to z1; lip: how much its ends stand out more; tilt: metres it leans along x"""
        b = min(0.0025, (z1 - z0) * 0.3, thick * 0.6)
        prof = [(z0, -sink), (z0, thick + lip - b), (z0 + b, thick + lip)]
        if lip:
            w = min(0.006, (z1 - z0) * 0.25)
            prof += [(z0 + w, thick + lip), (z0 + w + lip, thick), (z1 - w - lip, thick), (z1 - w, thick + lip)]
        prof += [(z1 - b, thick + lip), (z1, thick + lip - b), (z1, -sink)]
        rows = []
        for k in range(segs):
            g = 2 * PI * k / segs
            rows.append([sh.at(z, g, o) + Vector((0, 0, tilt * math.cos(g))) for z, o in prof])
        self.loft(rows, mat, closed=True, angle=0.7)

    def wrap(self, sh, z0, z1, mat, wide=0.026, thick=0.0045, gap=0.0, turns=None, segs=16, start=0.0, hand=1):
        """A strap wound round the handle, every turn lying over the edge of the one below"""
        turns = turns or max(1, round((z1 - z0 - wide) / (wide + gap)))
        n, rows = int(turns * segs), []
        for i in range(n + 1):
            u, g = i / n, start + hand * 2 * PI * turns * i / n
            z = z0 + wide / 2 + (z1 - z0 - wide) * u
            lo, hi = z - wide / 2, z + wide / 2
            rows.append([sh.at(lo, g, 0.0), sh.at(lo, g, thick * 1.25), sh.at(lo + wide * 0.18, g, thick * 1.45), sh.at(hi - wide * 0.15, g, thick * 0.95), sh.at(hi, g, thick * 0.55), sh.at(hi, g, 0.0)])
        self.loft(rows, mat, angle=0.95)

    def cord(self, sh, z0, z1, r, mat, segs=14, sides=6, start=0.0, hand=1, turns=None):
        """Thin cord wound tight round the handle"""
        turns = turns or max(1, round((z1 - z0) / (2.05 * r)))
        n = int(turns * segs)
        self.tube([sh.at(z0 + (z1 - z0) * i / n, start + hand * 2 * PI * turns * i / n, r * 0.72) for i in range(n + 1)], r, mat, segs=sides)

    def seam(self, pts, normals, mat="tk_thread", long=0.008, gap=0.006, r=0.0011):
        """Stitches along a line of points"""
        run, left = 0.0, 0.0
        for (p, q), n in zip(zip(pts, pts[1:]), normals):
            p, q = Vector(p), Vector(q)
            d, at = (q - p), left
            while at + long <= d.length + 1e-9:
                c = p + d.normalized() * (at + long / 2)
                self.box((long, r * 2, r * 1.6), c, mat, rot=frame(d, n), bevel=0.0)
                at += long + gap
            left = max(0.0, at - d.length)

    def rivet(self, p, n, mat="tk_brass", r=0.006, flat=0.55):
        """A round head on a surface"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
        self.lathe([(r, -0.0015), (r, r * 0.12), (r * 0.8, r * flat * 0.72), (r * 0.42, r * flat), (0, r * flat * 1.06)], p, mat, rot=q, segs=10)

    def nut(self, p, n, mat="tk_steel", r=0.008, washer=None):
        """Six sides, with a washer below and the bolt's end showing"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
        n = Vector(n).normalized()
        if washer:
            self.cyl(r * 1.45, r * 0.22, Vector(p) + n * r * 0.08, washer, rot=q, segs=14)
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=True, segments=6, radius1=r, radius2=r, depth=r * 0.85)
        es = [e for e in t.edges if e.calc_face_angle(0.0) > 1.2]
        bmesh.ops.bevel(t, geom=es, offset=r * 0.12, segments=1, affect="EDGES", profile=0.5)
        self.add(t, mat, Vector(p) + n * r * 0.5, q)
        self.cyl(r * 0.52, r * 0.3, Vector(p) + n * r * 1.0, mat, rot=q, segs=8)

    def screw(self, p, n, mat="tk_brass", r=0.006, turn=0.4):
        """A slotted screw head"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4() @ Matrix.Rotation(turn, 4, "Z")
        n = Vector(n).normalized()
        self.lathe([(r, -0.001), (r, r * 0.30), (r * 0.85, r * 0.46), (0, r * 0.50)], p, mat, rot=q, segs=12)
        self.box((r * 1.75, r * 0.26, r * 0.10), Vector(p) + n * r * 0.50, "tk_iron", rot=q, bevel=0.0)

    # -- the end of it --------------------------------------------------------------------------------------------------------
    def done(self, tex=1024, samples=10, bake=True):
        """Bakes and exports; bake=False: a quick look with the procedural materials only"""
        tris = sum(len(f.verts) - 2 for f in self.bm.faces)
        print("[G91] %s: %d tris%s" % (self.name, tris, "" if bake else " (draft)"))
        os.makedirs(kit.TEX, exist_ok=True)
        os.makedirs(LOOK, exist_ok=True)
        if not bake:
            me = bpy.data.meshes.new(self.name)
            self.bm.to_mesh(me)
            ob = bpy.data.objects.new(self.name, me)
            bpy.context.scene.collection.objects.link(ob)
            for m in self.mats:
                me.materials.append(kit._material(m))
            _light_up(ob)
            return ob
        ob = self.finish(tex=tex, samples=samples, preview=False)
        lit = _light_up(ob)
        if "glow" in ob.data.attributes:
            ob.data.attributes.remove(ob.data.attributes["glow"])
        if lit:                                                                                    # once more, now with its second slot
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                     axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        return ob


def _lens():
    m = bpy.data.materials.new("M_ToolLens")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (1.0, 0.86, 0.55, 1)
    b.inputs["Roughness"].default_value = 0.15
    b.inputs["Emission Color"].default_value = (1.0, 0.80, 0.45, 1)
    b.inputs["Emission Strength"].default_value = 2.5
    return m


def _light_up(ob):
    at = ob.data.attributes.get("glow")
    lit = [i for i, v in enumerate(at.data) if v.value] if at else []
    if lit:
        ob.data.materials.append(_lens())
        for i in lit:
            ob.data.polygons[i].material_index = len(ob.data.materials) - 1
    return bool(lit)


# -- pictures ----------------------------------------------------------------------------------------------------------------
def baked(name, at=(0, 0, 0), rot=(0, 0, 0)):
    """A finished model with its textures, for pictures"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"))
    obs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    short = name[3:]
    m = bpy.data.materials.new(short)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = {}
    for k in ("BC", "N", "ORM"):
        tx[k] = nt.nodes.new("ShaderNodeTexImage")
        tx[k].image = bpy.data.images.load(os.path.join(OUT, "Textures", "T_%s_%s.png" % (short, k)))
        if k != "BC":
            tx[k].image.colorspace_settings.name = "Non-Color"
    s, g = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeSeparateColor")
    inv, cb, nm = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeNormalMap")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    for a, c in ((tx["BC"].outputs[0], b.inputs["Base Color"]), (tx["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], b.inputs["Roughness"]), (s.outputs[2], b.inputs["Metallic"]),
                 (tx["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]),
                 (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"])):
        nt.links.new(a, c)
    xf = Matrix.Translation(Vector(at)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    for o in obs:
        o.data.materials[0] = m
        if len(o.data.materials) > 1:
            o.data.materials[1] = _lens()
        o.matrix_world = xf @ o.matrix_world
    return obs


def studio(name, eye, to, size=(1800, 900), lens=50, energy=1.0, samples=48):
    """A picture on a plain grey-brown ground with a warm key light, a cool one from the side and one from behind -> Saved/ToolsG91/<name>.png"""
    sc = bpy.context.scene
    obs = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("Studio")]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    mid, rad = (lo + hi) / 2, (hi - lo).length / 2
    for o in [o for o in bpy.data.objects if o.name.startswith("Studio")]:
        bpy.data.objects.remove(o)
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
    if bg is None:
        bg, o = sc.world.node_tree.nodes.new("ShaderNodeBackground"), sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
        sc.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.30, 0.27, 0.24, 1), 0.9
    for i, (e, power, wide, col) in enumerate((((-1.3, -1.7, 1.9), 60, 1.2, (1, 0.93, 0.82)), ((2.0, -1.0, 0.7), 26, 1.0, (0.8, 0.9, 1)), ((0.4, 2.0, 1.5), 70, 1.0, (1, 0.9, 0.75)))):
        l = bpy.data.objects.new("Studio_l%d" % i, bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.data.color = power * energy * rad * rad * 3.4, wide * rad, col
        sc.collection.objects.link(l)
        l.matrix_world = Matrix.Translation(mid + Vector(e) * rad * 1.5) @ Vector(e).to_track_quat("Z", "Y").to_matrix().to_4x4()
    c = bpy.data.objects.new("Studio_c", bpy.data.cameras.new("c"))
    c.data.lens = lens
    sc.collection.objects.link(c)
    d = Vector(eye) - Vector(to)
    c.matrix_world = Matrix.Translation(Vector(eye)) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.camera = c
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.render.filepath = os.path.join(LOOK, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[G91] picture", sc.render.filepath)


def icon(asset, obs, cam, up, wide, energy=1.0, line=4):
    """256 x 256 into SourceArt/UI/Theme/IronBrass/T_Icon_IB_<asset>.png: the model itself with a dark line round it, like the painted ones beside it"""
    import numpy as np
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    d = Vector(cam).normalized()
    turn = d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(up, 4, "Z")
    loc = [turn.inverted() @ p for p in pts]                                                       # the middle of what the camera sees
    lo, hi = (Vector([f(p[i] for p in loc) for i in range(3)]) for f in (min, max))
    mid = turn @ ((lo + hi) / 2)
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(c)
    sc.camera = c
    c.data.type, c.data.ortho_scale = "ORTHO", wide or max(hi.x - lo.x, hi.y - lo.y) * 1.08
    c.matrix_world = Matrix.Translation(mid + d * 3) @ turn
    k = c.data.ortho_scale
    for e, power, size in (((-1.2, -1.6, 2.0), 90, 1.2), ((1.8, -0.6, 0.8), 35, 1.0), ((0.5, 1.8, 1.4), 60, 0.8)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size = power * energy * k * k, size * k
        sc.collection.objects.link(l)
        l.matrix_world = Matrix.Translation(mid + Vector(e) * k) @ Vector(e).to_track_quat("Z", "Y").to_matrix().to_4x4()
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 1.1
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 64, True
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 512
    path = os.path.join(ICONS, "T_Icon_IB_%s.png" % asset)
    sc.render.filepath = path
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = np.array(im.pixels[:], dtype=np.float32).reshape(512, 512, 4)
    al, near = px[..., 3], px[..., 3].copy()
    for dy in range(-line, line + 1):
        for dx in range(-line, line + 1):
            if dx * dx + dy * dy <= line * line:
                near = np.maximum(near, np.roll(np.roll(al, dy, 0), dx, 1))
    dark = np.array((0.13, 0.075, 0.04), dtype=np.float32)
    rgb = px[..., :3] * al[..., None] + dark * (1 - al[..., None])
    pre = np.dstack([rgb * near[..., None], near]).reshape(256, 2, 256, 2, 4).mean((1, 3))
    small = np.dstack([pre[..., :3] / np.maximum(pre[..., 3:], 1e-4), pre[..., 3]])
    res = bpy.data.images.new("icon", 256, 256, alpha=True)
    res.pixels[:] = np.clip(small, 0, 1).ravel().tolist()
    res.filepath_raw, res.file_format = path, "PNG"
    res.save()
    print("[G91] icon", path)


def words():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
