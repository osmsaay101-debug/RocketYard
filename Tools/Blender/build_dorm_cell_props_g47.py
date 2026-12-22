"""
G-47: the furniture of the dorm cells, rebuilt in place (same names, pivots, footprints and heights as the first ones),
and the small meshes the game code uses: tap water, cell lamp and its pull cord,
G-57: the toilet paper that turns, hangs down and runs out.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_cell_props_g47.py -- [bed sink bucket tp lamp cord water paper]

Parts, bake and materials: dorm_detail_kit.py. Collision goes with the FBX as UCX_ boxes. Import: Tools/UE5/import_dorm_cell_props_g47.py
Blender (x, y, z) metres -> Unreal (x, -y, z).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import OUT, Asset, lin, style

C3 = lambda h: lin(h)

# -- styles ----------------------------------------------------------------------------------------------------------
style("cot_paint", like="paint_green", a="#66786C", b="#51625A", under="#7A6A5C", wear=0.72, rust=0.52, rough=0.5, bump=0.22)
style("enamel_old", like="enamel_white", a="#D9D6CB", b="#BDB8A8", under="#2F2622", wear=0.36, rust=0.30, rough=0.24, streaks=0.75, dust=0.0)
style("enamel_cup", like="enamel_white", a="#C9CFCB", b="#AEB6B2", wear=0.12, rust=0.1, dust=0.0, streaks=0.2)
style("tile_white", kind="plain", a="#CFCDC0", b="#B4B3A6", under="#E4E2D8", wear=0.2, rough=0.22, bump=0.05, grime=1.0, dust=0.0, streaks=0.5)
style("mortar", like="concrete", a="#7D776B", b="#5E584E", dust=0.0)
style("brass_old", kind="bare", a="#9A7B45", b="#7A6236", under="#D0B073", wear=0.6, rough=0.34, metal=0.5, rust=0.05, dust=0.0)
style("chrome_old", kind="bare", a="#B4B7B6", b="#949998", under="#D5D7D7", wear=0.4, rough=0.24, metal=0.45, rust=0.2, dust=0.0)
style("ticking", kind="plain", a="#D2C6A9", b="#B9AA88", under="#DDD3BA", wear=0.15, rough=0.96, bump=0.22, dust=0.0, streaks=0.0, grime=0.9)
style("ticking_seam", kind="plain", a="#9C8F74", b="#7E7259", under="#B9AD92", wear=0.2, rough=0.96, bump=0.25, dust=0.0, streaks=0.0)
style("pillow_case", kind="plain", a="#CBC3AE", b="#B4AA92", under="#DDD6C4", wear=0.1, rough=0.95, bump=0.3, dust=0.0, streaks=0.0)
style("wool", kind="plain", a="#5D5A4C", b="#48473C", under="#7A7664", wear=0.2, rough=0.98, bump=0.4, dust=0.0, streaks=0.0, grime=0.7)
style("mirror", kind="plain", a="#A9B4B3", b="#95A1A1", under="#A9B4B3", wear=0.0, rough=0.1, metal=0.85, bump=0.01, dust=0.0, streaks=0.25, grime=0.7)
style("soap", kind="plain", a="#C98F5A", b="#B27A49", under="#E2B98A", wear=0.4, rough=0.45, bump=0.1, dust=0.0, streaks=0.0)
style("paper_soft", kind="plain", a="#D8D3C6", b="#C6BFAE", under="#E6E2D8", wear=0.1, rough=0.95, bump=0.2, dust=0.0, streaks=0.1, grime=0.6)
style("galvanized", kind="bare", a="#8F9697", b="#757D7F", under="#B2B8B9", wear=0.4, rough=0.48, metal=0.4, rust=0.52, dust=0.6)
style("tin", like="tin", metal=0.4)
style("dirty_water", kind="plain", a="#3A3222", b="#2B2519", under="#3A3222", wear=0.0, rough=0.12, bump=0.02, dust=0.0, streaks=0.0)


class Layer:
    """More nodes on top of a finished kit material: stripes, stains, cracks."""

    def __init__(self, name):
        self.m = kit._material(name)
        self.nt = self.m.node_tree
        self.bs = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")
        self.pos = self.node("ShaderNodeNewGeometry").outputs["Position"]
        self.pc = self.node("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]

    def node(self, t, ins=None, **props):
        x = self.nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                self.nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x

    def m_(self, op, a, b=0.0, clamp=False):
        return self.node("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def ramp(self, v, lo, hi):
        return self.node("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi}).outputs[0]

    def xyz(self, v):
        return self.node("ShaderNodeSeparateXYZ", {0: v}).outputs

    def noise(self, scale, detail=5.0, rough=0.6, v=None, dist=0.0):
        return self.node("ShaderNodeTexNoise", {"Vector": v or self.pos, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs[0]

    def value(self, socket):
        s = self.bs.inputs[socket]
        return s.links[0].from_socket if s.is_linked else s.default_value

    def paint(self, mask, col, amount=1.0, mode="MIX"):
        x = self.node("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        cols = [i for i in x.inputs if i.type == "RGBA"]
        self.nt.links.new(self.m_("MULTIPLY", mask, amount, True), x.inputs[0])
        self.nt.links.new(self.value("Base Color"), cols[0])
        if hasattr(col, "is_output"):
            self.nt.links.new(col, cols[1])
        else:
            cols[1].default_value = lin(col)
        self.nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), self.bs.inputs["Base Color"])

    def level(self, socket, mask, v):
        old = self.value(socket)
        a = self.m_("MULTIPLY", self.m_("SUBTRACT", 1.0, mask, True), old)
        self.nt.links.new(self.m_("ADD", a, self.m_("MULTIPLY", mask, v)), self.bs.inputs[socket])


def stains(l, amount=0.6, scale=3.2, lo=0.56):
    n = l.noise(scale, 4.0, 0.55, dist=0.4)
    l.paint(l.ramp(n, lo, lo + 0.03), "#8C7448", amount * 0.55)
    ring = l.m_("MULTIPLY", l.ramp(n, lo - 0.012, lo + 0.008), l.ramp(n, lo + 0.05, lo + 0.012))
    l.paint(ring, "#5E4725", amount)


def lay_ticking():
    l = Layer("ticking")
    t = l.m_("FRACT", l.m_("DIVIDE", l.xyz(l.pc)[1], 0.082))
    fade = l.ramp(l.noise(7.0, 6.0, 0.7), 0.15, 0.6)
    band = lambda c, w: l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", t, c)), w)
    for c, w in ((0.5, 0.15), (0.24, 0.022), (0.76, 0.022)):
        l.paint(l.m_("MULTIPLY", band(c, w), fade), "#41536F", 0.82)
    stains(l, 0.75)


def lay_pillow():
    l = Layer("pillow_case")
    t = l.m_("FRACT", l.m_("DIVIDE", l.xyz(l.pc)[1], 0.10))
    l.paint(l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", t, 0.5)), 0.05), "#8F7F74", 0.4)
    stains(l, 0.45, 5.0, 0.57)


def lay_wool():
    l = Layer("wool")
    s = l.xyz(l.pc)[0]                                         # metres from the edge at the head side
    for c, w, h in ((0.075, 0.022, "#8C3B2C"), (0.125, 0.010, "#B9AA84")):
        l.paint(l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", s, c)), w), h, 0.85)
    weave = l.noise(420.0, 2.0, 0.5, v=l.pc)
    l.paint(l.ramp(weave, 0.45, 0.62), "#8B8671", 0.35)
    l.paint(l.ramp(l.noise(16.0, 7.0, 0.75), 0.60, 0.66), "#2E2B22", 0.35)


def lay_mirror():
    l = Layer("mirror")
    _, y, z = l.xyz(l.pos)
    lines = None
    for y0, z0, k, reach, seed in ((-0.21, 1.27, 5.0, 0.10, 8.0),):       # G-64: one broken corner, the middle stays free for the reflection
        dy, dz = l.m_("SUBTRACT", y, y0), l.m_("SUBTRACT", z, z0)
        d = l.m_("SQRT", l.m_("ADD", l.m_("MULTIPLY", dy, dy), l.m_("MULTIPLY", dz, dz)))
        a = l.m_("DIVIDE", l.m_("ARCTAN2", dy, dz), 2 * math.pi)
        wob = l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(5.0, 1.0, 0.5), 0.5), 0.10)
        f = l.m_("ABSOLUTE", l.m_("SUBTRACT", l.m_("FRACT", l.m_("ADD", l.m_("MULTIPLY", l.m_("ADD", a, wob), k), seed)), 0.5))
        w = l.m_("DIVIDE", l.m_("MULTIPLY", l.m_("MULTIPLY", f, 2 * math.pi), d), k)         # metres from the crack
        ray = l.m_("MULTIPLY", l.m_("LESS_THAN", w, 0.0009), l.m_("LESS_THAN", l.m_("ADD", d, l.m_("MULTIPLY", l.noise(6.0), 0.3)), reach + 0.12))
        ring = l.m_("LESS_THAN", l.m_("ABSOLUTE", l.m_("SUBTRACT", l.m_("ADD", d, l.m_("MULTIPLY", wob, 0.25)), 0.055)), 0.0007)
        hit = l.m_("LESS_THAN", d, 0.006)
        x = l.m_("MAXIMUM", l.m_("MAXIMUM", ray, ring), hit)
        lines = x if lines is None else l.m_("MAXIMUM", lines, x)
    # the silver has gone at the edges
    edge = l.m_("MAXIMUM", l.ramp(l.m_("ABSOLUTE", y), 0.21, 0.29), l.ramp(l.m_("ABSOLUTE", l.m_("SUBTRACT", z, 1.52)), 0.24, 0.325))
    dead = l.ramp(l.m_("ADD", l.m_("MULTIPLY", edge, 0.30), l.noise(13.0, 7.0, 0.72)), 0.66, 0.74)
    l.paint(dead, "#3A3128", 0.8)
    smear = l.ramp(l.noise(3.5, 6.0, 0.6, dist=1.4), 0.45, 0.75)
    l.level("Roughness", smear, 0.34)
    l.level("Roughness", dead, 0.6)
    l.level("Metallic", dead, 0.1)
    l.paint(lines, "#15181A", 0.95)
    l.level("Metallic", lines, 0.0)


LAYERS = {"ticking": lay_ticking, "pillow_case": lay_pillow, "wool": lay_wool, "mirror": lay_mirror}


# -- more part shapes ------------------------------------------------------------------------------------------------
def rrect(cx, cy, hx, hy, r, z, n=6):
    """A rounded rectangle, 4 * (n + 1) points."""
    r = min(r, hx, hy)
    out = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n + 1):
            a = math.pi / 2 * (q + i / n)
            out.append((cx + sx * (hx - r) + r * math.cos(a), cy + sy * (hy - r) + r * math.sin(a), z))
    return out


class Prop(Asset):
    def loft(self, loops, mat, cap0=True, cap1=True, smooth=True):
        t = bmesh.new()
        R = [[t.verts.new(p) for p in l] for l in loops]
        for A, B in zip(R, R[1:]):
            for k in range(len(A)):
                j = (k + 1) % len(A)
                t.faces.new((A[k], A[j], B[j], B[k])).smooth = smooth
        for r, c in ((R[0], cap0), (R[-1], cap1)):
            if c:
                t.faces.new(r)
        self.add(t, mat)

    def coil(self, a, b, r, wire, turns, mat, per=6, segs=4):
        a, b = Vector(a), Vector(b)
        d = (b - a)
        u = d.normalized().orthogonal().normalized()
        w = d.normalized().cross(u)
        n = int(turns * per)
        self.tube([a + d * (i / n) + (u * math.cos(2 * math.pi * i / per) + w * math.sin(2 * math.pi * i / per)) * r for i in range(n + 1)], wire, mat, segs=segs)

    def finish(self, boxes=(), **kw):
        for m in self.mats:
            if m in LAYERS:
                kit._material(m)
                LAYERS[m]()
        ob = Asset.finish(self, preview=False, **kw)
        export(ob, self.name, boxes)
        return ob


def export(ob, name, boxes=()):
    """boxes: (centre, size) in metres, become the simple collision"""
    bpy.ops.object.select_all(action="DESELECT")
    made = []
    for i, (c, s) in enumerate(boxes):
        me = bpy.data.meshes.new("UCX_%s_%02d" % (name, i))
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        bmesh.ops.scale(b, vec=s, verts=b.verts)
        bmesh.ops.translate(b, vec=c, verts=b.verts)
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        o.select_set(True)
        made.append(o)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    for o in made:
        bpy.data.objects.remove(o)
    print("[G47] %s: %d tris, %d collision boxes" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons), len(made)))


def look(ob, name, *cams):
    """cams: (direction, target or None, lens)"""
    vs = [v.co for v in ob.data.vertices]
    box = ([min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)])
    for i, (d, t, lens) in enumerate(cams):
        kit.shoot("%s_%d" % (name, i), box, d, target=t, lens=lens)


# -- bed -------------------------------------------------------------------------------------------------------------
TOP = 0.56


def mattress_z(x, y):
    """Height of the mattress top: flat where a body lies, a little lower in the middle, small dents at the buttons."""
    u, v = x / 0.91, y / 0.40
    z = TOP - 0.010 * math.exp(-2.0 * (u * u + v * v)) - 0.016 * max(abs(u) ** 14, abs(v) ** 8)
    for bx in (-0.60, -0.20, 0.20, 0.60):
        for by in (-0.2, 0.2):
            z -= 0.007 * math.exp(-((x - bx) ** 2 + (y - by) ** 2) / 0.0016)
    return z


def bed_blanket():
    """An old wool blanket thrown on the foot end: a real cloth fall, so the folds are real."""
    nx, ny, lx, ly = 28, 38, 0.80, 1.00
    me = bpy.data.meshes.new("blanket")
    vs, fs = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx) * lx, (j / ny - 0.5) * ly
            p = Vector((x * 3.6 + 3.1 + 1.6 * y, y * 3.2 - 1.2 * x, 0.7))
            z = 0.062 * max(-0.4, 1 - abs(noise.noise(p)) * 3.6) + 0.030 * noise.noise(p * 2.1)  # ridges: the folds it was dropped with
            vs.append((0.29 + x * 0.70 + 0.03 * noise.noise(Vector((y * 3, 5, x * 2))) + 0.05 * y, y * 0.90, 0.650 + z))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            fs.append((a, a + 1, a + nx + 2, a + nx + 1))
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new("blanket", me)
    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    # what it falls on: the mattress and the rails, a bit fatter than they are
    cm = bpy.data.meshes.new("col")
    b = bmesh.new()
    g = [[b.verts.new((-0.1 + 1.02 * i / 24, (j / 20 - 0.5) * 0.82, mattress_z(-0.1 + 1.02 * i / 24, (j / 20 - 0.5) * 0.80) + 0.004)) for i in range(25)] for j in range(21)]
    lowr = [[b.verts.new((v.co.x, v.co.y, 0.34)) for v in row] for row in g]
    for G in (g, lowr):
        for j in range(20):
            for i in range(24):
                b.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]))
    rim = [(0, i) for i in range(25)] + [(j, 24) for j in range(1, 21)] + [(20, i) for i in range(23, -1, -1)] + [(j, 0) for j in range(19, 0, -1)]
    for (a0, a1), (b0, b1) in zip(rim, rim[1:] + rim[:1]):
        b.faces.new((g[a0][a1], g[b0][b1], lowr[b0][b1], lowr[a0][a1]))
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(cm)
    b.free()
    col = bpy.data.objects.new("col", cm)
    sc.collection.objects.link(col)
    col.modifiers.new("c", "COLLISION")
    col.collision.thickness_outer, col.collision.cloth_friction = 0.006, 30.0
    bar = bpy.data.objects.new("bar", bpy.data.meshes.new("bar"))      # the foot end of the frame stops it
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.scale(b, vec=(0.05, 1.0, 0.6), verts=b.verts)
    bmesh.ops.translate(b, vec=(0.945, 0, 0.6), verts=b.verts)
    b.to_mesh(bar.data)
    b.free()
    sc.collection.objects.link(bar)
    bar.modifiers.new("c", "COLLISION")
    md = ob.modifiers.new("cloth", "CLOTH")
    s = md.settings
    s.quality, s.mass, s.air_damping = 8, 0.35, 2.0
    s.tension_stiffness = s.compression_stiffness = 12.0
    s.shear_stiffness, s.bending_stiffness, s.bending_damping = 5.0, 4.0, 1.0
    md.collision_settings.distance_min, md.collision_settings.use_self_collision, md.collision_settings.self_distance_min = 0.006, True, 0.006
    sc.frame_start, sc.frame_end = 1, 60
    md.point_cache.frame_start, md.point_cache.frame_end = 1, 60
    for f in range(1, 61):
        sc.frame_set(f)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = [Vector((min(v.co.x, 0.905), max(-0.438, min(0.438, v.co.y)), v.co.z)) for v in ev.data.vertices]
    for o in (ob, col, bar):
        bpy.data.objects.remove(o)
    sc.frame_set(1)
    print("[G47] blanket z %.3f..%.3f x %.3f..%.3f y %.3f..%.3f" % tuple(f(v[i] for v in out) for i in (2, 0, 1) for f in (min, max)))
    return out, nx, ny, lx, ly


def bed():
    a = Prop("SM_PrisonBed", seed=11)
    fall = bed_blanket()                                               # before the parts: it needs the empty scene
    P, W, B = "cot_paint", "steel_rusty", "steel_rusty"
    for s, arch, mid in ((-1, 0.88, 0.40), (1, 0.68, 0.40)):
        ex, z0 = s * 0.93, arch - 0.14
        pts = [(ex, -0.41, 0.03), (ex, -0.41, z0 * 0.55), (ex, -0.41, z0)] + [
            (ex, -0.41 * math.cos(math.pi * t / 10), z0 + 0.14 * math.sin(math.pi * t / 10) ** 0.8) for t in range(1, 10)] + [
            (ex, 0.41, z0), (ex, 0.41, z0 * 0.55), (ex, 0.41, 0.03)]
        a.tube(pts, 0.0235, P, segs=10)
        a.tube([(ex, -0.405, mid), (ex, 0.405, mid)], 0.016, P, segs=10)
        a.tube([(ex, -0.400, z0 - 0.02), (ex, 0.400, z0 - 0.02)], 0.012, P, segs=8)
        for y in (-0.26, -0.13, 0.0, 0.13, 0.26):
            t = math.acos(max(-1.0, min(1.0, -y / 0.41)))
            top = z0 + 0.14 * math.sin(t) ** 0.8 - 0.01
            bend = 0.012 if (s, y) == (1, 0.13) else 0.0                # one spindle was kicked
            a.tube([(ex, y, mid), (ex + bend, y + bend, (mid + top) / 2), (ex, y, top)], 0.0085, P, segs=8)
            a.sphere(0.0135, (ex, y, z0 - 0.02), P, u=8, v=6)
        for y in (-0.41, 0.41):
            a.lathe([(0.0, 0.0), (0.031, 0.0), (0.033, 0.012), (0.030, 0.045), (0.024, 0.05)], (ex, y, 0), "rubber", segs=12)
            a.lathe([(0.0235, -0.045), (0.032, -0.04), (0.034, 0.0), (0.032, 0.04), (0.0235, 0.045)], (ex, y, 0.36), P, segs=12)   # cast corner
            a.box((0.075, 0.012, 0.085), (ex - s * 0.05, y - math.copysign(0.022, y), 0.36), P, bevel=0.003)
            for dz in (-0.02, 0.02):
                a.bolt((ex - s * 0.062, y + math.copysign(-0.029, y), 0.36 + dz), W, normal=(0, -math.copysign(1, y), 0), r=0.009)
                a.bolt((ex - s * 0.062, y + math.copysign(0.004, y), 0.36 + dz), W, normal=(0, math.copysign(1, y), 0), r=0.009)
    for y in (-0.41, 0.41):                                            # angle iron rails
        q = math.copysign(1, y)
        a.box((1.80, 0.006, 0.062), (0, y, 0.36), P, bevel=0.0015, cuts=3)
        a.box((1.80, 0.040, 0.006), (0, y - q * 0.018, 0.332), P, bevel=0.0015)
        for i in range(12):
            a.bolt((-0.80 + i * 1.6 / 11, y + q * 0.003, 0.352), W, normal=(0, q, 0), r=0.006)
    for x in (-0.80, 0.80):
        a.box((0.03, 0.79, 0.006), (x, 0, 0.352), W, bevel=0.0015)
    for i in range(8):                                                 # flat link springs, a coil at each end
        y, sag = -0.33 + i * 0.66 / 7, a.rng.uniform(0.006, 0.02)
        a.tube([(x, y, 0.352 - sag * (1 - (x / 0.70) ** 2)) for x in (-0.70, -0.35, 0.0, 0.35, 0.70)], 0.0035, W, segs=5)
        for s in (-1, 1):
            a.coil((s * 0.70, y, 0.350), (s * 0.79, y, 0.352), 0.010, 0.0024, 4, W, per=5, segs=3)
    for i in range(6):
        x = -0.58 + i * 0.232
        a.tube([(x, -0.40, 0.347), (x + 0.02, -0.13, 0.338), (x - 0.01, 0.15, 0.337), (x, 0.40, 0.347)], 0.003, W, segs=4)

    # mattress
    nx, ny, nz = 30, 12, 4
    t, g = bmesh.new(), {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            for k in range(nz + 1):
                if i in (0, nx) or j in (0, ny) or k in (0, nz):
                    u, v, w = 2 * i / nx - 1, 2 * j / ny - 1, k / nz
                    pull = 1 - (2 * w - 1) ** 6
                    x = 0.905 * math.copysign(abs(u) ** 0.92, u) * (1 - 0.030 * abs(v) ** 12) - math.copysign(0.018 * (1 - pull) * abs(u) ** 6, u)
                    y = 0.405 * math.copysign(abs(v) ** 0.88, v) * (1 - 0.055 * abs(u) ** 16) - math.copysign(0.018 * (1 - pull) * abs(v) ** 6, v)
                    bulge = 0.010 * math.sin(math.pi * w) * noise.noise(Vector((x * 6, y * 6, 2.0)))
                    top, bot = mattress_z(x, y), 0.362 + 0.004 * noise.noise(Vector((x * 5, y * 5, 9)))
                    top += 0.0035 * noise.noise(Vector((x * 9, y * 9, 4)))
                    g[i, j, k] = t.verts.new((x + (bulge if i in (0, nx) else 0), y + (bulge if j in (0, ny) else 0), bot + (top - bot) * w))
    q = lambda *k: setattr(t.faces.new([g[c] for c in k]), "smooth", True)
    for i in range(nx):
        for j in range(ny):
            q((i, j, nz), (i + 1, j, nz), (i + 1, j + 1, nz), (i, j + 1, nz))
            q((i, j, 0), (i, j + 1, 0), (i + 1, j + 1, 0), (i + 1, j, 0))
    for k in range(nz):
        for j in range(ny):
            for i in (0, nx):
                q((i, j, k), (i, j, k + 1), (i, j + 1, k + 1), (i, j + 1, k))
        for i in range(nx):
            for j in (0, ny):
                q((i, j, k), (i + 1, j, k), (i + 1, j, k + 1), (i, j, k + 1))
    ring = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    rims = [[g[i, j, k].co.copy() for i, j in ring[::2]] for k in (nz, 0)]
    a.add(t, "ticking", pc=lambda v: (v.co.x, v.co.y + math.copysign(max(0.0, TOP - 0.02 - v.co.z), v.co.y), v.co.z))
    for r in rims:
        a.tube(r, 0.0065, "ticking_seam", segs=6, closed=True)
    for bx in (-0.60, -0.20, 0.20, 0.60):
        for by in (-0.2, 0.2):
            a.sphere(0.012, (bx, by, mattress_z(bx, by) + 0.0005), "ticking_seam", scale=(1, 1, 0.3), u=8, v=4)

    # pillow: thick in the middle, thin at the seam, with a hollow where the head was
    t, nu, nv, L = bmesh.new(), 14, 20, {}
    hx, hy, cx, cy = 0.185, 0.295, -0.685, 0.012
    for s in (1, -1):
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = 2 * i / nu - 1, 2 * j / nv - 1
                edge = i in (0, nu) or j in (0, nv)
                if edge and s < 0:
                    L[i, j, s] = L[i, j, 1]
                    continue
                h = 0.0 if edge else ((1 - u ** 4) * (1 - v ** 4)) ** 0.62
                px, py = u * hx * (1 - 0.05 * (1 - abs(v)) * abs(u) ** 3 * 2), v * hy * (1 - 0.05 * (1 - abs(u)) * abs(v) ** 3 * 2)
                z = 0.612 + 0.012 * noise.noise(Vector((u * 2, v * 2.5, 1)))
                if s > 0:
                    crease = 0.010 * noise.noise(Vector((u * 5, v * 3 + 0.8 * u, 5))) + 0.005 * noise.noise(Vector((u * 11, v * 7, 2)))
                    z += h * (0.066 - 0.036 * math.exp(-3.0 * ((u + 0.1) ** 2 + (v * 1.3) ** 2)) + crease)
                else:
                    z = max(mattress_z(cx + px, cy + py) + 0.002, z - h * 0.05)
                L[i, j, s] = t.verts.new((cx + px + 0.05 * py, cy + py - 0.05 * px, z))
        for i in range(nu):
            for j in range(nv):
                t.faces.new([L[i, j, s], L[i + 1, j, s], L[i + 1, j + 1, s], L[i, j + 1, s]]).smooth = True
    rim = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
    seam = [L[k + (1,)].co.copy() for k in rim[::2]]
    a.add(t, "pillow_case", pc=lambda v: (v.co.x, v.co.y, v.co.z))
    a.tube(seam, 0.004, "pillow_case", segs=5, closed=True)

    # blanket: the upper side, a turned edge, and the under side only where it can be seen
    out, nx, ny, lx, ly = fall
    t = bmesh.new()
    top = [t.verts.new(p) for p in out]
    idx = lambda i, j: j * (nx + 1) + i
    for j in range(ny):
        for i in range(nx):
            t.faces.new((top[idx(i, j)], top[idx(i + 1, j)], top[idx(i + 1, j + 1)], top[idx(i, j + 1)])).smooth = True
    t.normal_update()
    where = {v: (n % (nx + 1), n // (nx + 1)) for n, v in enumerate(top)}
    low = {}
    for n, v in enumerate(top):
        low[n] = t.verts.new(v.co - v.normal * 0.007)
        where[low[n]] = where[v]
    for j in range(ny):
        for i in range(nx):
            c = [idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)]
            if min(i, nx - 1 - i, j, ny - 1 - j) < 2:
                t.faces.new([low[k] for k in c]).smooth = True
    for e in ([(i, 0) for i in range(nx + 1)], [(nx, j) for j in range(ny + 1)], [(i, ny) for i in range(nx, -1, -1)], [(0, j) for j in range(ny, -1, -1)]):
        for p, q2 in zip(e, e[1:]):
            t.faces.new((top[idx(*p)], low[idx(*p)], low[idx(*q2)], top[idx(*q2)])).smooth = True
    bmesh.ops.delete(t, geom=[v for v in t.verts if not v.link_faces], context="VERTS")
    a.rng.uniform = (lambda f: lambda p, r: 0.0 if (p, r) == (0, 50) else f(p, r))(a.rng.uniform)   # no offset: the stripes sit at the edge
    a.add(t, "wool", pc=lambda v: (where[v][0] / nx * lx, (where[v][1] / ny - 0.5) * ly, 0.0) if v in where else (0, 0, 0))
    ob = a.finish(tex=2048, boxes=[((0, 0, 0.28), (1.84, 0.84, 0.55)), ((-0.935, 0, 0.43), (0.055, 0.86, 0.86)), ((0.935, 0, 0.33), (0.055, 0.86, 0.66))])
    look(ob, "bed", ((0.9, -1.2, 0.8), None, 45), ((0.25, -1.0, 0.7), (0.55, -0.15, 0.5), 110), ((0.6, -1.0, 0.9), (-0.65, 0, 0.6), 100))


# -- sink and mirror -------------------------------------------------------------------------------------------------
SPOUT = (0.215, 0.0, 1.025)


def sink():
    a = Prop("SM_PrisonSinkMirror", seed=5)
    E_, S, R = "enamel_old", "chrome_old", "steel_rusty"
    # tiles behind it
    a.box((0.036, 0.70, 0.36), (-0.002, 0, 0.88), "mortar", bevel=0.003)
    for r in range(3):
        for c in range(6):
            if (r, c) == (2, 5):
                continue                                                # one fell off
            y, z = -0.2875 + c * 0.115, 0.765 + r * 0.115
            tilt = (0.05, 0.02, 0.0) if (r, c) == (1, 5) else (a.rng.uniform(-0.008, 0.008), a.rng.uniform(-0.01, 0.01), 0)
            a.box((0.010, 0.110, 0.110), (0.020, y, z), "tile_white", rot=tilt, bevel=0.0025, segs=2)
    # basin: under side, rim, inside down to the drain
    o = lambda hx, hy, r, z: rrect(0.241, 0, hx, hy, r, z)
    i = lambda hx, hy, r, z, cx=0.283: rrect(cx, 0, hx, hy, r, z)
    a.loft([o(0.12, 0.18, 0.06, 0.712), o(0.165, 0.245, 0.07, 0.725), o(0.200, 0.298, 0.06, 0.775), o(0.213, 0.314, 0.05, 0.84), o(0.221, 0.322, 0.045, 0.876), o(0.223, 0.324, 0.045, 0.895),
            o(0.220, 0.321, 0.045, 0.908), o(0.212, 0.313, 0.042, 0.915), i(0.160, 0.272, 0.055, 0.915), i(0.152, 0.264, 0.055, 0.909), i(0.146, 0.256, 0.055, 0.890),
            i(0.134, 0.240, 0.060, 0.835), i(0.115, 0.215, 0.070, 0.808), i(0.07, 0.13, 0.07, 0.797), i(0.028, 0.028, 0.028, 0.793)], E_, cap1=False)
    a.lathe([(0.030, 0.0), (0.030, 0.004), (0.023, 0.005), (0.021, -0.004), (0.0, -0.006)], (0.283, 0, 0.7915), S, segs=16)
    for k in range(5):
        a.cyl(0.0035, 0.003, (0.283 + 0.011 * math.cos(k * 1.257), 0.011 * math.sin(k * 1.257), 0.787), "rubber", segs=6)
    a.tube([(0.112, 0.0, 0.895), (0.135, 0.012, 0.893), (0.146, 0.018, 0.875), (0.150, 0.016, 0.85), (0.172, 0.022, 0.813), (0.215, 0.028, 0.802)], 0.0022, S, segs=4, smooth_path=2)   # plug chain
    a.lathe([(0.0, 0.0), (0.021, 0.0), (0.019, 0.014), (0.006, 0.016), (0.0, 0.022)], (0.222, 0.036, 0.8015), "rubber", rot=(0.25, 0.1, 0), segs=12)
    # deck with the tap
    a.box((0.094, 0.636, 0.050), (0.066, 0, 0.918), E_, bevel=0.012, segs=3)
    a.lathe([(0.026, 0.0), (0.027, 0.006), (0.018, 0.012), (0.0145, 0.03), (0.0125, 0.04)], (0.075, 0, 0.943), S, segs=16)
    a.tube([(0.075, 0, 0.96), (0.075, 0, 1.03), (0.084, 0, 1.068), (0.118, 0, 1.092), (0.165, 0, 1.092), (0.200, 0, 1.074), (0.215, 0, 1.050), (0.215, 0, 1.030)], 0.0105, S, segs=12, smooth_path=3)
    a.lathe([(0.0, 0.004), (0.0085, 0.003), (0.0095, 0.0), (0.0135, 0.0), (0.0140, 0.014), (0.0115, 0.018)], SPOUT, "brass_old", segs=14)
    for s, cap in ((-1, "paint_red"), (1, "paint_blue")):
        y = s * 0.13
        a.lathe([(0.021, 0.0), (0.022, 0.005), (0.014, 0.010), (0.011, 0.034), (0.013, 0.038), (0.013, 0.046), (0.0, 0.048)], (0.073, y, 0.943), S, segs=14)
        for k in range(2):
            q = k * math.pi / 2 + s * 0.35
            d = Vector((math.cos(q), math.sin(q), 0)) * 0.033
            a.tube([Vector((0.073, y, 0.982)) - d, Vector((0.073, y, 0.984)), Vector((0.073, y, 0.982)) + d], 0.0058, S, segs=8)
            for e in (-1, 1):
                a.sphere(0.0085, Vector((0.073, y, 0.982)) + d * e, S, u=8, v=6)
        a.lathe([(0.0, 0.005), (0.009, 0.004), (0.011, 0.0)], (0.073, y, 0.9895), cap, segs=12)
    # soap in its dish, cup with a toothbrush and paste
    a.loft([rrect(0.066, 0.245, 0.024, 0.040, 0.02, 0.944, 4), rrect(0.066, 0.245, 0.033, 0.052, 0.028, 0.958, 4), rrect(0.066, 0.245, 0.030, 0.049, 0.026, 0.958, 4), rrect(0.066, 0.245, 0.022, 0.038, 0.018, 0.949, 4)], "tin")
    a.loft([rrect(0.066, 0.245, 0.019, 0.033, 0.014, 0.950, 4), rrect(0.066, 0.245, 0.023, 0.037, 0.016, 0.960, 4), rrect(0.067, 0.246, 0.022, 0.036, 0.016, 0.969, 4), rrect(0.067, 0.246, 0.014, 0.027, 0.012, 0.973, 4)], "soap")
    a.lathe([(0.0, 0.004), (0.030, 0.0), (0.034, 0.004), (0.036, 0.084), (0.038, 0.087), (0.0365, 0.088), (0.034, 0.084), (0.031, 0.008), (0.0, 0.007)], (0.068, -0.245, 0.943), "enamel_cup", segs=18)
    a.tube([(0.100, -0.258, 1.012), (0.116, -0.264, 1.010), (0.122, -0.266, 0.990), (0.115, -0.264, 0.968), (0.100, -0.258, 0.963)], 0.0045, "enamel_white", segs=7, smooth_path=2)
    a.tube([(0.056, -0.232, 0.955), (0.058, -0.262, 1.045), (0.059, -0.274, 1.088)], 0.0038, "plastic_blue", segs=6)
    a.box((0.012, 0.008, 0.030), (0.0665, -0.2745, 1.090), "plastic_white", rot=(0.27, 0, 0), bevel=0.002)
    a.box((0.024, 0.010, 0.095), (0.078, -0.226, 1.003), "paint_red", rot=(-0.20, 0.12, 0.4), bevel=0.004)
    a.cyl(0.0065, 0.014, (0.083, -0.216, 1.055), "plastic_white", rot=(-0.20, 0.12, 0.4), segs=8)
    # wall brackets, waste and supply pipes
    for y in (-0.255, 0.255):
        a.box((0.33, 0.034, 0.006), (0.165, y, 0.726), R, bevel=0.0015)
        a.box((0.028, 0.034, 0.27), (-0.007, y, 0.594), R, bevel=0.0015)
        a.tube([(0.008, y, 0.48), (0.27, y, 0.722)], 0.009, R, segs=8)
        for z in (0.50, 0.66):
            a.bolt((0.007, y, z), "steel", normal=(1, 0, 0), r=0.011)
    a.tube([(0.283, 0, 0.785), (0.283, 0, 0.60), (0.280, 0, 0.500), (0.255, 0, 0.452), (0.215, 0, 0.436), (0.175, 0, 0.452), (0.150, 0, 0.500), (0.146, 0, 0.560), (0.120, 0, 0.592), (0.080, 0, 0.600), (-0.03, 0, 0.600)], 0.021, "tin", segs=14, smooth_path=2)
    for p, n, r in (((0.283, 0, 0.700), (0, 0, 1), 0.036), ((0.282, 0, 0.560), (0, 0, 1), 0.030), ((0.147, 0, 0.530), (0, 0, 1), 0.030), ((-0.006, 0, 0.600), (1, 0, 0), 0.040)):
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
        a.lathe([(r * 0.72, -0.014), (r, -0.012), (r, 0.012), (r * 0.72, 0.014)], p, "brass_old", rot=q, segs=12)
    a.cyl(0.012, 0.02, (0.214, 0, 0.412), "brass_old", segs=8)
    for s in (-1, 1):
        y = s * 0.13
        a.tube([(0.078, y, 0.90), (0.078, y, 0.66), (0.078, y + s * 0.004, 0.55), (0.066, y + s * 0.005, 0.512), (0.030, y + s * 0.005, 0.500), (-0.03, y + s * 0.005, 0.500)], 0.0095, "brass_old" if s < 0 else "steel_rusty", segs=9, smooth_path=2)
        a.sphere(0.018, (0.078, y, 0.640), "brass_old", scale=(1, 1, 1.3), u=10, v=8)
        a.cyl(0.006, 0.030, (0.100, y, 0.640), "brass_old", rot=(0, math.pi / 2, 0), segs=8)
        a.box((0.006, 0.046, 0.014), (0.116, y, 0.640), "paint_red" if s < 0 else "paint_blue", rot=(0.3 * s, 0, 0), bevel=0.002)
        a.lathe([(0.013, 0.0), (0.030, 0.0), (0.026, 0.008), (0.013, 0.010)], (-0.020, y + s * 0.005, 0.500), S, rot=(0, math.pi / 2, 0), segs=12)
    # shelf: its top stays free at 1.164, the radio of cell 1 stands on it
    a.box((0.171, 0.48, 0.022), (0.0655, 0, 1.153), "wood_dark", bevel=0.004, segs=2)
    for y in (-0.18, 0.18):
        a.box((0.033, 0.022, 0.085), (-0.0035, y, 1.100), R, bevel=0.001)
        a.tube([(0.012, y, 1.070), (0.060, y, 1.092), (0.110, y, 1.139)], 0.0055, R, segs=7, smooth_path=2)
        a.box((0.115, 0.022, 0.004), (0.068, y, 1.140), R, bevel=0.001)
        a.bolt((0.013, y, 1.080), "steel", normal=(1, 0, 0), r=0.007)
    # mirror: painted steel frame, cracked glass, one piece gone
    y1, z0, z1 = 0.30, 1.191, 1.849
    for y in (-y1 + 0.022, y1 - 0.022):
        a.box((0.046, 0.044, z1 - z0), (0.026, y, (z0 + z1) / 2), "cot_paint", bevel=0.007, segs=2)
    for z in (z0 + 0.022, z1 - 0.022):
        a.box((0.044, 2 * y1 - 0.086, 0.044), (0.025, 0, z), "cot_paint", bevel=0.007, segs=2)
    a.box((0.026, 0.52, 0.58), (-0.007, 0, (z0 + z1) / 2), "wood_dark", bevel=0.0)     # packing between wall and frame
    a.density = 1.35
    a.box((0.006, 2 * y1 - 0.08, z1 - z0 - 0.08), (0.034, 0, (z0 + z1) / 2), "mirror", bevel=0.0)
    a.density = 1.0
    t = bmesh.new()
    P = [(-0.262, 1.229), (-0.262, 1.345), (-0.232, 1.318), (-0.205, 1.262), (-0.150, 1.252), (-0.128, 1.229)]
    f0, f1 = [t.verts.new((0.036, y, z)) for y, z in P], [t.verts.new((0.0385, y, z)) for y, z in P]
    t.faces.new(f0), t.faces.new(f1)
    for k in range(len(P)):
        t.faces.new((f0[k], f0[(k + 1) % len(P)], f1[(k + 1) % len(P)], f1[k]))
    a.add(t, "wood_dark")
    for y in (-y1 + 0.022, y1 - 0.022):
        for z in (z0 + 0.022, 1.52, z1 - 0.022):
            a.lathe([(0.0, 0.004), (0.006, 0.0035), (0.0085, 0.0)], (0.049, y, z), R, rot=(0, math.pi / 2, 0), segs=8)
    ob = a.finish(tex=2048, boxes=[((0.231, 0, 0.83), (0.462, 0.65, 0.26)), ((0.08, 0, 1.15), (0.145, 0.48, 0.03)), ((0.025, 0, 1.52), (0.05, 0.60, 0.66)), ((0.14, 0, 0.58), (0.28, 0.32, 0.30))])
    look(ob, "sink", ((1.0, -0.6, 0.35), None, 45), ((0.8, -0.5, 0.7), (0.15, 0, 0.95), 100), ((1.0, 0.5, -0.05), (0.1, 0, 0.62), 90), ((1.0, 0.15, 0.1), (0.05, 0, 1.52), 90))


def mirror_glass():
    """G-64: T_Dorm_MirrorGlass_BC, the baked glass seen from straight ahead (51.2 x 57 cm): M_Dorm_MirrorGlass reflects where it is bright"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_PrisonSinkMirror.fbx"))
    for o in list(bpy.data.objects):
        if o.type != "MESH" or o.name.startswith("UCX"):
            bpy.data.objects.remove(o)
            continue
        m = o.data.materials[0]
        m.use_nodes = True
        n = m.node_tree
        n.nodes.clear()
        t, e, u = (n.nodes.new("ShaderNode" + k) for k in ("TexImage", "Emission", "OutputMaterial"))
        t.image = bpy.data.images.load(os.path.join(OUT, "Textures", "T_PrisonSinkMirror_BC.png"))
        n.links.new(t.outputs[0], e.inputs[0])
        n.links.new(e.outputs[0], u.inputs[0])
    c = bpy.data.cameras.new("c")
    c.type, c.ortho_scale, c.clip_end = "ORTHO", 0.570, 1.0
    o = bpy.data.objects.new("c", c)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = (0.30, 0, 1.52), (math.pi / 2, 0, math.pi / 2)
    s = bpy.context.scene
    s.camera, s.render.engine, s.cycles.samples = o, "CYCLES", 8
    s.render.resolution_x, s.render.resolution_y = 460, 512               # 51.2 : 57
    s.view_settings.view_transform = "Standard"
    s.render.filepath = os.path.join(OUT, "Textures", "T_Dorm_MirrorGlass_BC.png")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(s.render.filepath)
    im.scale(512, 512)
    im.save()


# -- bucket, toilet paper --------------------------------------------------------------------------------------------
def bucket():
    a = Prop("SM_ToiletBucket", seed=3)
    G = "galvanized"
    rad = lambda z: 0.150 + (0.193 - 0.150) * z / 0.34
    outer = [(0.0, 0.012), (0.138, 0.012), (0.142, 0.0), (0.152, 0.0), (0.153, 0.02)]
    for z in (0.06, 0.100, 0.107, 0.113, 0.120, 0.170, 0.212, 0.219, 0.225, 0.232, 0.28, 0.325):
        outer.append((rad(z) + (0.0045 if z in (0.107, 0.113, 0.219, 0.225) else 0.0), z))
    outer += [(0.196, 0.329), (0.2005, 0.336), (0.199, 0.344), (0.193, 0.347), (0.187, 0.343), (0.185, 0.330), (rad(0.2) - 0.006, 0.20), (rad(0.075) - 0.006, 0.075)]
    a.lathe(outer, (0, 0, 0), G, segs=32)
    a.lathe([(rad(0.075) - 0.0055, 0.078), (0.0, 0.078)], (0, 0, 0), "dirty_water", segs=24)
    a.box((0.012, 0.004, 0.31), (-0.176, 0, 0.170), G, rot=(0, -0.126, 0), bevel=0.001)                # soldered seam
    for s in (-1, 1):
        a.box((0.046, 0.005, 0.060), (0, s * 0.193, 0.297), "steel_rusty", rot=(-s * 0.12, 0, 0), bevel=0.002)
        a.tube([(0, s * 0.196, 0.300), (0, s * 0.212, 0.300)], 0.008, "steel_rusty", segs=8)
        for x, z in ((-0.015, 0.279), (0.015, 0.279), (-0.015, 0.316), (0.015, 0.316)):
            a.bolt((x, s * 0.1965, z), "steel_rusty", normal=(0, s, 0), r=0.005)
    ends = [(0.0, -0.209, 0.300), (0.012, -0.2145, 0.285)]
    arc = [(0.022 + 0.196 * math.sin(math.pi * k / 12), -0.2145 * math.cos(math.pi * k / 12), 0.285 - 0.115 * math.sin(math.pi * k / 12)) for k in range(1, 12)]
    a.tube(ends + arc + [(0.012, 0.2145, 0.285), (0.0, 0.209, 0.300)], 0.004, "steel_rusty", segs=7)
    a.tube([arc[k] for k in (4, 5, 6)], 0.012, "wood_pale", segs=10, smooth_path=2)
    ob = a.finish(tex=1024, boxes=[((0, 0, 0.1735), (0.39, 0.39, 0.347))])
    look(ob, "bucket", ((1.0, -1.1, 0.9), None, 45))


def tp():
    """Only the holder: the roll and its sheet are meshes of their own, the game turns them and wears them down (paper(), G-57).
    The map holds it 10 cm inside the wall (the wall face is at local x = 0.10), so everything that shows stands in front of that."""
    a = Prop("SM_WallTPDispenser", seed=8)
    F = 0.100
    a.box((0.006, 0.200, 0.110), (F + 0.001, 0, 0.725), "cot_paint", bevel=0.0025, segs=2)
    a.box((F, 0.120, 0.080), (F / 2 - 0.002, 0, 0.725), "steel_rusty", bevel=0.0)
    for y in (-0.085, 0.085):
        for z in (0.690, 0.760):
            a.bolt((F + 0.004, y, z), "steel", normal=(1, 0, 0), r=0.007)
    X, Z = F + 0.072, 0.717                                        # the roller
    for s in (-1, 1):
        a.box((0.080, 0.004, 0.024), (F + 0.042, s * 0.078, Z), "cot_paint", bevel=0.0015)
        a.cyl(0.013, 0.006, (X, s * 0.080, Z), "cot_paint", rot=(math.pi / 2, 0, 0), segs=12, bevel=0.0015)
    a.cyl(0.008, 0.156, (X, 0, Z), "wood_pale", rot=(math.pi / 2, 0, 0), segs=10)
    ob = a.finish(tex=512, boxes=[((0.115, 0, 0.72), (0.23, 0.20, 0.13))])
    look(ob, "tp", ((1.0, -0.9, 0.5), (0.15, 0, 0.70), 60))


# -- lamp, cord, water -----------------------------------------------------------------------------------------------
BULB_Z = -0.262


def lamp():
    a = Prop("SM_Dorm_CellLamp", seed=21)
    a.lathe([(0.0, 0.0), (0.055, 0.0), (0.057, -0.004), (0.050, -0.016), (0.020, -0.026), (0.014, -0.034), (0.0, -0.034)], (0, 0, 0), "cot_paint", segs=20)
    for k in range(3):
        a.bolt((0.040 * math.cos(k * 2.094), 0.040 * math.sin(k * 2.094), -0.0185), "steel_rusty", normal=(0, 0, -1), r=0.006)
    a.tube([(0, 0, -0.02), (0, 0, -0.135)], 0.0085, "steel_rusty", segs=10)
    a.lathe([(0.0, 0.0), (0.012, -0.002), (0.022, -0.012), (0.028, -0.024), (0.095, -0.062), (0.118, -0.082), (0.121, -0.088), (0.117, -0.087), (0.092, -0.066), (0.028, -0.030), (0.0, -0.028)], (0, 0, -0.120), "enamel_white", segs=28)   # tin shade
    a.lathe([(0.0, 0.0), (0.021, -0.001), (0.023, -0.010), (0.021, -0.048), (0.016, -0.050), (0.0, -0.050)], (0, 0, -0.146), "leather_black", segs=16)
    R0, zc = 0.062, BULB_Z
    prof = [(0.046, -0.168), (R0, -0.205), (R0 + 0.004, zc), (0.050, -0.316), (0.020, -0.343), (0.0, -0.347)]
    for k in range(6):
        q = k * math.pi / 3
        a.tube([(r * math.cos(q), r * math.sin(q), z) for r, z in prof], 0.0026, "steel_dark", segs=5, smooth_path=2)
    for r, z in ((0.062, -0.205), (0.0665, zc), (0.0515, -0.314)):
        a.tube([(r * math.cos(2 * math.pi * k / 20), r * math.sin(2 * math.pi * k / 20), z) for k in range(20)], 0.0026, "steel_dark", segs=5, closed=True)
    a.lathe([(0.0, 0.0), (0.007, -0.001), (0.007, -0.006), (0.0, -0.008)], (0, 0, -0.344), "steel_dark", segs=8)
    ob = a.finish(tex=512)
    # the bulb is a slot of its own: the game sets its "Glow"
    b, prof = bmesh.new(), [(0.0155, -0.190), (0.0165, -0.205), (0.024, -0.224), (0.0325, -0.243), (0.0355, BULB_Z), (0.032, -0.282), (0.020, -0.295), (0.0, -0.300)]
    rings = [[b.verts.new((r * math.cos(2 * math.pi * k / 16), r * math.sin(2 * math.pi * k / 16), z)) for k in range(16)] if r else [b.verts.new((0, 0, z))] for r, z in prof]
    for A, B in zip(rings, rings[1:]):
        for k in range(16):
            j = (k + 1) % 16
            b.faces.new((A[k], A[j], B[j], B[k]) if len(B) > 1 else (A[k], A[j], B[0])).smooth = True
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    uv = b.loops.layers.uv.new(ob.data.uv_layers[0].name)
    for f in b.faces:
        for l in f.loops:
            l[uv].uv = (math.atan2(l.vert.co.y, l.vert.co.x) / (2 * math.pi) + 0.5, (l.vert.co.z + 0.300) / 0.110)
    me = bpy.data.meshes.new("Bulb")
    b.to_mesh(me)
    b.free()
    m = bpy.data.materials.new("Bulb")
    m.use_nodes = True
    s = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    s.inputs["Emission Color"].default_value, s.inputs["Emission Strength"].default_value = (1.0, 0.62, 0.28, 1), 4.0
    me.materials.append(m)
    bo = bpy.data.objects.new("Bulb", me)
    bpy.context.scene.collection.objects.link(bo)
    bpy.ops.object.select_all(action="DESELECT")
    bo.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    export(ob, "SM_Dorm_CellLamp")
    ob.location.z = 0.6
    kit.shoot("lamp", ((-0.12, -0.12, 0.25), (0.12, 0.12, 0.6)), (1.0, -1.2, -0.25))


def cord():
    a = Prop("SM_Dorm_CellLampCord", seed=4)
    a.tube([(0.0, 0, 0.0), (0.0015, 0.001, -0.35), (-0.001, 0.0015, -0.75), (0.001, -0.001, -1.10), (0.0, 0.0, -1.42)], 0.0022, "rope", segs=5, smooth_path=2)
    a.lathe([(0.0, 0.004), (0.0045, 0.002), (0.0055, -0.006), (0.0, -0.010)], (0, 0, -1.405), "rope", segs=7)       # knot
    a.lathe([(0.0, 0.0), (0.007, -0.001), (0.010, -0.010), (0.012, -0.022), (0.019, -0.042), (0.0205, -0.056), (0.016, -0.072), (0.007, -0.080), (0.0, -0.081)], (0, 0, -1.419), "wood_pale", segs=14)
    ob = a.finish(tex=256)
    look(ob, "cord", ((1.0, -1.2, 0.1), (0, 0, -1.44), 400))


def water():
    """A thin stream: narrower as it falls, a little twisted, with a small splash ring; V runs along the fall in 'turns' for the scrolling."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    L = SPOUT[2] - 0.8005
    b, segs, rows = bmesh.new(), 8, 9
    uv = b.loops.layers.uv.new("UVMap")
    R = []
    for i in range(rows + 1):
        t = i / rows
        r = 0.0068 * (1 - 0.42 * t ** 0.6) + (0.0025 if i == rows else 0)
        R.append([b.verts.new((r * math.cos(k * 2 * math.pi / segs) * (1 + 0.25 * math.sin(t * 9)), r * math.sin(k * 2 * math.pi / segs) * (1 - 0.25 * math.sin(t * 9)), -t * L)) for k in range(segs)])
    ring = [[b.verts.new((r * math.cos(k * 2 * math.pi / 12), r * math.sin(k * 2 * math.pi / 12), z - L)) for k in range(12)] for r, z in ((0.004, 0.0035), (0.018, 0.005), (0.040, 0.001))]

    def quad(A, B, k, n, v0, v1):
        f = b.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
        f.smooth = True
        for l, c in zip(f.loops, ((k / n, v0), ((k + 1) / n, v0), ((k + 1) / n, v1), (k / n, v1))):
            l[uv].uv = c
    for i in range(rows):
        for k in range(segs):
            quad(R[i], R[i + 1], k, segs, i / rows, (i + 1) / rows)
    for i in range(2):
        for k in range(12):
            quad(ring[i], ring[i + 1], k, 12, 1.0 + i * 0.25, 1.25 + i * 0.25)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    up = [f for f in b.faces if f.calc_center_median().z < -L + 0.006 and f.calc_center_median().xy.length > 0.008]
    if up and up[0].normal.z < 0:
        bmesh.ops.reverse_faces(b, faces=up)
    me = bpy.data.meshes.new("SM_Dorm_TapWater")
    b.to_mesh(me)
    b.free()
    me.materials.append(bpy.data.materials.new("M_Dorm_TapWater"))
    ob = bpy.data.objects.new("SM_Dorm_TapWater", me)
    bpy.context.scene.collection.objects.link(ob)
    print("[G47] water length %.3f" % L)
    export(ob, "SM_Dorm_TapWater")


# G-57, centimetres: the game (ADormFixture) and M_Dorm_ToiletPaper use the same ones
PAPER_R, WALL_R, PAPER_W, SHEET_W, TUBE_OUT, TUBE_IN, TUBE_W = 5.2, 1.8, 5.5, 5.2, 1.9, 1.72, 5.65


def paper():
    """
    The roll (axis = Y, at the origin) and one sheet, both without a picture: M_Dorm_ToiletPaper draws them from the second UV set and moves
    the points, so one mesh is every thickness and every length.
      UV0  roll: (turn 0..1, y cm)   sheet: (y cm, 0)
      UV1  x = what it is: 0 sheet, 1 paper round, 2 / 3 paper side at +y / -y, 4 tube outside, 5 tube inside, 6 / 7 tube rim at +y / -y
           y = roll: 0 at the tube .. 1 outermost layer   sheet: 0 at the roll .. 1 torn end, below 0 = radians it still lies on the roll
    An empty roll folds its paper into the tube's wall, out of sight.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def save(b, name):
        me = bpy.data.meshes.new(name)
        b.to_mesh(me)
        b.free()
        me.materials.append(bpy.data.materials.new("M_Dorm_ToiletPaper"))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        export(ob, name)

    def band(b, uvs, rows, segs, kind):
        """rows: (radius cm, y cm, UV1.y) from one edge of the strip to the other"""
        V = [[b.verts.new((r * 0.01 * math.cos(2 * math.pi * k / segs), y * 0.01, r * 0.01 * math.sin(2 * math.pi * k / segs))) for k in range(segs)] for r, y, _ in rows]
        for i in range(len(rows) - 1):
            for k in range(segs):
                j = (k + 1) % segs
                f = b.faces.new((V[i][k], V[i][j], V[i + 1][j], V[i + 1][k]))
                f.smooth = True
                f.normal_update()
                c = f.calc_center_median()
                want = {1: Vector((c.x, 0, c.z)), 4: Vector((c.x, 0, c.z)), 5: Vector((-c.x, 0, -c.z)), 2: Vector((0, 1, 0)), 6: Vector((0, 1, 0))}.get(kind, Vector((0, -1, 0)))
                if f.normal.dot(want) < 0:
                    f.normal_flip()
                at = {V[i][k]: (k, i), V[i][j]: (k + 1, i), V[i + 1][j]: (k + 1, i + 1), V[i + 1][k]: (k, i + 1)}
                for l in f.loops:
                    n, m = at[l.vert]
                    l[uvs[0]].uv = (n / segs, rows[m][1])
                    l[uvs[1]].uv = (kind, rows[m][2])

    b = bmesh.new()
    uvs = (b.loops.layers.uv.new("UVMap"), b.loops.layers.uv.new("Paper"))
    w, e = PAPER_W, 0.14
    band(b, uvs, [(PAPER_R, -w + e, 1.0), (PAPER_R, w - e, 1.0)], 40, 1)
    for s, kind in ((1, 2), (-1, 3)):
        edge = 1.0 - e / (PAPER_R - WALL_R)
        band(b, uvs, [(PAPER_R, s * (w - e), 1.0)] + [(WALL_R + (PAPER_R - WALL_R) * t, s * w, t) for t in (edge, 0.5, 0.0)], 40, kind)
        band(b, uvs, [(TUBE_IN, s * TUBE_W, 0.0), (TUBE_OUT, s * TUBE_W, 1.0)], 24, kind + 4)
    band(b, uvs, [(TUBE_OUT, -TUBE_W, 1.0), (TUBE_OUT, TUBE_W, 1.0)], 24, 4)
    band(b, uvs, [(TUBE_IN, -TUBE_W, 0.0), (TUBE_IN, TUBE_W, 0.0)], 24, 5)
    save(b, "SM_Dorm_PaperRoll")

    b = bmesh.new()
    uvs = (b.loops.layers.uv.new("UVMap"), b.loops.layers.uv.new("Paper"))
    ts, cols, full = [-0.9, -0.6, -0.3] + [k / 30 for k in range(31)], 6, 60.0                     # drawn 60 cm long: its bounds then hold every length
    place = lambda t: (PAPER_R * math.cos(-t), PAPER_R * math.sin(-t)) if t < 0 else (PAPER_R, -t * full)
    V = [[b.verts.new((place(t)[0] * 0.01, (2 * k / cols - 1) * SHEET_W * 0.01, place(t)[1] * 0.01)) for k in range(cols + 1)] for t in ts]
    for i in range(len(ts) - 1):
        for k in range(cols):
            f = b.faces.new((V[i][k], V[i][k + 1], V[i + 1][k + 1], V[i + 1][k]))
            f.smooth = True
            f.normal_update()
            if f.normal.x < 0:
                f.normal_flip()
            at = {V[i][k]: (k, i), V[i][k + 1]: (k + 1, i), V[i + 1][k + 1]: (k + 1, i + 1), V[i + 1][k]: (k, i + 1)}
            for l in f.loops:
                n, m = at[l.vert]
                l[uvs[0]].uv = ((2 * n / cols - 1) * SHEET_W, 0.0)
                l[uvs[1]].uv = (0.0, ts[m])
    save(b, "SM_Dorm_PaperSheet")


STEPS = {"bed": bed, "sink": sink, "mirror": mirror_glass, "bucket": bucket, "tp": tp, "lamp": lamp, "cord": cord, "water": water, "paper": paper}
if __name__ == "__main__":
    for s in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or list(STEPS):
        STEPS[s]()
