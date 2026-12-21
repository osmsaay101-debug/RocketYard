"""
The braked mine cart (G-45) in pieces: chassis, wheel set, brake lever, removable hopper, heap of ore, nugget.

No new textures: iron, rust, wood and red paint are swatches of T_Mine_Timber (as in build_cave_props_g43.py), the rope is cord of the
sandbag, heap and nugget wear the rock pictures of the mine (vertex colour G = open to hollow; on the nugget R = crystal).
Origins and sizes are a contract with the C++ code (metres here, Unreal gets (x, -y, z) in cm):
  chassis  origin 13 cm above the origin of SM_CaveRail_Short, whose top is then at z 0.09; the hopper rests at z 0.42
  wheels   origin = middle of the axle, at x +-0.52, z AXLE (0.23)
  brake    origin = pivot, on the chassis at Unreal (-78, 47, 44)
  hopper   origin = middle of its underside; heap: the same origin

  blender --background --factory-startup --python Tools/Blender/build_mine_cart_g45.py -- [chassis wheels brake hopper load nugget] [show] [cart]
     cart = only pictures of everything put together on a rail
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import build_cave_props_g43 as g43  # noqa: E402
from build_cave_props_g43 import CORD, DARK, IRON, PI, RED, RUST, STEEL, TIM, WOOD, Prop, R, Swatch, T, kit, take  # noqa: E402
from mathutils import Euler, Matrix, Vector, noise  # noqa: E402

PLATE = [Swatch(TIM, 966, 896, 1076, 1127), Swatch(TIM, 1276, 978, 1380, 1130), Swatch(TIM, 965, 1666, 1078, 1870)]
BROWN = [Swatch(TIM, 950, 650, 1070, 840)]
SOIL = [Swatch(TIM, 410, 690, 510, 830), Swatch(TIM, 1170, 690, 1275, 830)]
ROCK, NUG = "M_CaveGas_Rock", "M_MineCart_Nugget"
AXLE = 0.23                                                                        # height of the axle in the chassis
TOP = 0.42                                                                         # where the hopper rests
SIDE = -1                                                                          # the lever stands at Blender -y, Unreal +y


class Part(Prop):
    def __init__(self, name, seed, lod=0):
        super().__init__(name + ("_LOD%d" % lod if lod else ""), seed)
        self.lod = lod

    def knob(self, at, nrm, r, sw=RUST, segs=6, high=0.7):
        """Rivet or bolt: full, a pyramid, nothing"""
        if self.lod == 0 and r > 0.0125:
            self.head(at, nrm, r, sw, segs=segs, high=high)
        elif self.lod == 0 or self.lod == 1 and r > 0.008:                         # small ones are a cone of 5 with a soft normal
            m = 4 if self.lod else 5
            q = Vector((0, 0, 1)).rotation_difference(Vector(nrm)).to_matrix()
            p = [Vector(at) + q @ Vector((r * math.cos(2 * PI * k / m), r * math.sin(2 * PI * k / m), 0)) for k in range(m)]
            top, s = Vector(at) + q @ Vector((0, 0, r * high)), self.rng.choice(sw)
            t, vs = self.bm.verts.new(self.frame @ top), [self.bm.verts.new(self.frame @ v) for v in p]
            for k in range(m):
                self.face((vs[k], vs[(k + 1) % m], t), [s.uv(20, 10), s.uv(24, 10), s.uv(22, 14)], s.slot, True)

    def sweep(self, path, side, w, h, sw, caps=(True, True), c=0.0, dens=None):
        """Flat bar bent along a path in one plane; side = normal of that plane, w along it, h across. w, h: numbers or one for each point"""
        P, s, rows = [Vector(p) for p in path], Vector(side).normalized(), []
        n = len(P)
        for i, p in enumerate(P):
            d0, d1 = (P[i] - P[max(i - 1, 0)]), (P[min(i + 1, n - 1)] - P[i])
            d = ((d0.normalized() if i else Vector()) + (d1.normalized() if i < n - 1 else Vector())).normalized()
            u = d.cross(s)
            k = 1.0 / max(0.5, d.dot((d1 if i < n - 1 else d0).normalized()))
            x, y = (w[i] if isinstance(w, (list, tuple)) else w) / 2, (h[i] if isinstance(h, (list, tuple)) else h) / 2 * k
            q = [(-x, -y), (x, -y), (x, y), (-x, y)] if not c else [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
            rows.append([p + s * i_ + u * j for i_, j in q])
        return self.loft(rows, sw, caps=caps, dens=dens)

    def turned(self, prof, at, axis, sw, segs, caps=(False, False), dens=None):
        """Round part: prof = [(radius, along the axis)]"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix().to_4x4()
        return self.loft([[(r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z) for k in range(segs)] for r, z in prof], sw, at, q, round_=True, caps=caps, dens=dens)

    def object(self):
        for e in self.bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(self.angle):
                e.smooth = False
        g43.inside_out(self.bm, self.name)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        for n in self.slots:
            me.materials.append(look(n))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def out(self, limit, angle=38):
        """What the file is written with is Prop.save; this one only counts and exports"""
        self.angle = angle
        ob = self.object()
        me = ob.data
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(g43.OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo, hi = [min(v.co[i] for v in me.vertices) for i in range(3)], [max(v.co[i] for v in me.vertices) for i in range(3)]
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        print("[G45] %s: %d tris%s, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
            self.name, n, "  <-- MORE THAN %d" % limit if n > limit else "", self.slots, lo[0] * 100, hi[0] * 100, -hi[1] * 100, -lo[1] * 100, lo[2] * 100, hi[2] * 100))
        return ob, (lo, hi)


def look(name):
    """Preview materials; Unreal does not draw the backs of faces, here they shine magenta"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = g43.look(name) if name not in (ROCK, NUG) else rock_look(name)
    nt = m.node_tree
    out, bs = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    x, g, e = (nt.nodes.new(k) for k in ("ShaderNodeMixShader", "ShaderNodeNewGeometry", "ShaderNodeEmission"))
    e.inputs[0].default_value, e.inputs[1].default_value = (1, 0, 1, 1), 0.5
    for a, b in ((g.outputs["Backfacing"], x.inputs[0]), (bs.outputs[0], x.inputs[1]), (e.outputs[0], x.inputs[2]), (x.outputs[0], out.inputs[0])):
        nt.links.new(a, b)
    return m


def rock_look(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.75
    t, a, s = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeSeparateColor")
    t.image = bpy.data.images.load(os.path.join(g43.OUT, "Textures", "T_Mine_Rock_BC.png"), check_existing=True)
    a.layer_name = "Col"
    nt.links.new(a.outputs[0], s.inputs[0])

    def mix(mode, f, x, y):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", mode
        for i, v in zip([n.inputs[0]] + [i for i in n.inputs if i.type == "RGBA"], (f, x, y)):
            if isinstance(v, (tuple, float)):
                i.default_value = v
            else:
                nt.links.new(v, i)
        return next(o for o in n.outputs if o.type == "RGBA")
    c = mix("MULTIPLY", 1.0, t.outputs[0], (0.36, 0.35, 0.36, 1))
    g = nt.nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        nt.links.new(s.outputs[1], g.inputs[i])
    c = mix("MULTIPLY", 0.8, c, g.outputs[0])
    if name == NUG:
        c = mix("MIX", s.outputs[0], c, (0.95, 0.42, 0.05, 1))
        b.inputs["Emission Color"].default_value = (1.0, 0.45, 0.08, 1)
        k = nt.nodes.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        k.inputs[1].default_value = 0.12
        nt.links.new(s.outputs[0], k.inputs[0])
        nt.links.new(k.outputs[0], b.inputs["Emission Strength"])
    nt.links.new(c, b.inputs["Base Color"])
    return m


# -- chassis ----------------------------------------------------------------------------------------------------------
def chassis(lod=0):
    p = Part("SM_MineCart_Chassis", 45, lod)
    full, far = lod == 0, lod == 2
    for s in (1, -1):                                                              # sills: channels open to the outside
        if far:
            p.bar((-0.79, s * 0.335, 0.35), (0.79, s * 0.335, 0.35), 0.07, 0.14, IRON, caps=(False, False))
            continue
        prof = [(0.300, 0.28), (0.370, 0.28), (0.370, 0.291), (0.312, 0.294), (0.312, 0.406), (0.370, 0.409), (0.370, TOP), (0.300, TOP)]
        cuts = (-0.785, -0.38, 0.02, 0.42, 0.785) if full else (-0.785, 0.785)
        for a, b in zip(cuts, cuts[1:]):                                           # in lengths, so that the texture does not stretch
            rows = [[(x, s * y, z) for y, z in prof] for x in (a, b)]
            p.loft([r if s > 0 else r[::-1] for r in rows], IRON if a < 0 else RUST, caps=(False, False), dens=230)
        for x in (-0.28, -0.20, 0.20, 0.28) if not lod else ():
            for z in (0.325, 0.375):
                p.knob((x, s * 0.312, z), (0, s, 0), 0.010, RUST, segs=5)
    for sx in (1, -1):                                                             # end beams and timber bolsters between the sills
        p.bar((sx * 0.785, -0.456, 0.345), (sx * 0.785, 0.456, 0.345), 0.05, 0.146, IRON if sx > 0 else RUST, c=0.006 if full else 0)
        if far:
            p.bar((sx * 0.24, -0.30, 0.345), (sx * 0.24, 0.30, 0.345), 0.14, 0.12, DARK, caps=(False, False))
        else:
            p.timber((sx * 0.24, -0.301, 0.345), (sx * 0.24, 0.301, 0.345), 0.14, 0.118, DARK, n=4 if full else 2, rough=0.006, c=0.014)
            for y in (-0.23, 0.23):
                p.knob((sx * 0.24, y, 0.402), (0, 0, 1), 0.017, RUST, segs=6, high=0.6)
    if not far:
        p.tube([(-0.80, 0, 0.345), (-0.30, 0, 0.345)], 0.017, RUST, segs=6, caps=(False, False))   # draw bar from hook to hook
        p.tube([(-0.18, 0, 0.345), (0.18, 0, 0.345)], 0.017, RUST, segs=6, caps=(False, False))
        p.tube([(0.30, 0, 0.345), (0.80, 0, 0.345)], 0.017, RUST, segs=6, caps=(False, False))
        for s in (1, -1):                                                          # crossed flats below, one a little lower
            p.bar((-0.74, -s * 0.28, 0.277 - 0.009 * (s > 0)), (0.74, s * 0.28, 0.277 - 0.009 * (s > 0)), 0.045, 0.009, IRON, dens=160)
        p.knob((0, 0, 0.2815), (0, 0, 1), 0.017, RUST)
    # axle boxes in guard plates, a small leaf spring on each
    for sx in (1, -1):
        for s in (1, -1):
            x0 = sx * 0.52
            if far:
                p.bar((x0, s * 0.37, 0.26), (x0, s * 0.435, 0.26), 0.17, 0.22, IRON, caps=(False, True))
                continue
            plate = [(-0.125, 0.402), (-0.078, 0.150), (0.078, 0.150), (0.125, 0.402)]
            a, b = [(x0 + x, s * 0.368, z) for x, z in plate], [(x0 + x, s * 0.382, z) for x, z in plate]
            p.loft([a, b] if s < 0 else [a[::-1], b[::-1]], RUST, caps=(True, True))
            c = 0.012
            box = [(-0.062, 0.168 + c), (-0.062 + c, 0.168), (0.062 - c, 0.168), (0.062, 0.168 + c), (0.062, 0.292 - c), (0.062 - c, 0.292), (-0.062 + c, 0.292), (-0.062, 0.292 - c)]
            a, b, e = ([(x0 + x * k, s * y, AXLE + (z - AXLE) * k) for x, z in box] for y, k in ((0.382, 1.0), (0.428, 1.0), (0.436, 0.86)))
            p.loft([a, b, e] if s < 0 else [a[::-1], b[::-1], e[::-1]], IRON, caps=(False, True))
            p.turned([(0.040, 0), (0.036, 0.010)], (x0, s * 0.436, AXLE), (0, s, 0), RUST, 10 if full else 6, caps=(False, True))
            if full:
                p.bar((x0 - 0.020, s * 0.405, 0.294), (x0 + 0.020, s * 0.405, 0.294), 0.040, 0.012, RUST, skip=(0,))
                for x in (-0.098, 0.098):
                    p.knob((x0 + x, s * 0.382, 0.375), (0, s, 0), 0.012, IRON)
                for x in (-0.060, 0.060):
                    p.knob((x0 + x * 0.78, s * 0.432, AXLE + 0.047), (0, s, 0), 0.0085, RUST, segs=5)
                    p.knob((x0 + x * 0.78, s * 0.432, AXLE - 0.047), (0, s, 0), 0.0085, RUST, segs=5)
            for k, (l, z) in enumerate(((0.070, 0.312), (0.108, 0.325), (0.145, 0.338)) if full else ((0.135, 0.33),)):
                y = s * 0.408
                p.sweep([(x0 - l, y, z + l * 0.12), (x0, y, z), (x0 + l, y, z + l * 0.12)], (0, 1, 0), 0.040, 0.0105 if full else 0.03, RUST if k == 2 else IRON, dens=200)
            if full:                                                               # buckle, and shoes that hold the ends of the longest leaf
                p.bar((x0, s * 0.408, 0.300), (x0, s * 0.408, 0.350), 0.050, 0.030, RUST, up=(1, 0, 0))
                for x in (-0.142, 0.142):
                    p.bar((x0 + x, s * 0.368, 0.372), (x0 + x, s * 0.432, 0.372), 0.034, 0.022, IRON)
    # buffers: two blocks of timber at each end, the hook between them
    for sx in (1, -1):
        for s in (1, -1):
            if far:
                p.bar((sx * 0.875, s * 0.10, 0.34), (sx * 0.875, s * 0.46, 0.34), 0.135, 0.15, DARK)
                continue
            p.timber((sx * 0.871, s * 0.095, 0.341), (sx * 0.871, s * 0.460, 0.341), 0.122, 0.148, DARK, n=4 if full else 2, rough=0.004, c=0.013, cap_sw=[WOOD[0]] + DARK)
            z0, z1 = (0.290, 0.392) if sx > 0 else (0.285, 0.378)
            y = s * 0.285
            p.bar((sx * 0.938, y - 0.115, (z0 + z1) / 2), (sx * 0.938, y + 0.115, (z0 + z1) / 2), 0.008, z1 - z0, IRON, c=0.0)
            for dy in (-0.085, 0.085):
                p.knob((sx * 0.942, y + dy, (z0 + z1) / 2), (sx, 0, 0), 0.0145, RUST, segs=6, high=0.5)
            if full:                                                               # strap that ties the outer end to the end beam
                e = s * 0.425
                p.sweep([(sx * 0.80, e, 0.4195), (sx * 0.935, e, 0.4195)] if sx > 0 else [(-0.80, e, 0.4185), (-0.935, e, 0.4185)], (0, 1, 0), 0.040, 0.007, RUST)
        if not far:
            p.bar((sx * 0.805, 0, 0.345), (sx * 0.838, 0, 0.345), 0.165, 0.135, IRON, c=0.010 if full else 0)
            for y in (-0.055, 0.055):
                for z in (0.300, 0.390):
                    p.knob((sx * 0.838, y, z), (sx, 0, 0), 0.011, RUST, segs=5)
            p.turned([(0.034, 0), (0.030, 0.014)], (sx * 0.838, 0, 0.345), (sx, 0, 0), RUST, 6, caps=(False, True))
            hook = [(0.846, 0.345), (0.880, 0.343), (0.912, 0.330), (0.930, 0.342), (0.932, 0.368), (0.921, 0.390)]
            hook = hook if full else hook[::2] + hook[-1:]
            n = len(hook)
            p.loft([[Vector((sx * x, 0, z)) + (Vector((sx * -math.sin(a), 0, math.cos(a))) * math.cos(q) + Vector((0, 1, 0)) * math.sin(q) * -sx) * r for q in [2 * PI * k / (7 if full else 4) for k in range(7 if full else 4)]]
                    for (x, z), a, r in zip(hook, ((0, -0.2, 0.0, 1.1, 1.7, 2.1) if full else (0, 0.0, 1.7, 2.1)), ((0.016, 0.018, 0.019, 0.018, 0.015, 0.006) if full else (0.016, 0.018, 0.015, 0.006)))][::1],
                   IRON, round_=True, caps=(False, True))
            del n
    if full:                                                                       # three links hang from the rear hook
        z = 0.352
        for k in range(3):
            c, ax = Vector((-0.910 - 0.003 * k, 0.004 * k, z - 0.036)), Vector((0, 1, 0)) if k % 2 == 0 else Vector((1, 0, 0))
            h = 0.036
            p.ring([c + ax * a + Vector((0, 0, q)) for a, q in ((0.019, -h * 0.55), (0.019, h * 0.55), (0.0, h), (-0.019, h * 0.55), (-0.019, -h * 0.55), (0.0, -h))], 0.0065, [IRON, RUST][k % 2], segs=4)
            z -= 0.060
    # step of the brakeman: chequer plate over the rear end, folded down behind
    if far:
        p.bar((-0.945, 0, 0.426), (-0.62, 0, 0.426), 0.80, 0.013, RUST, dens=150)
    else:
        p.sweep([(-0.620, 0, 0.4265), (-0.780, 0, 0.4265), (-0.945, 0, 0.4265), (-0.945, 0, 0.388)] if full else [(-0.62, 0, 0.4265), (-0.945, 0, 0.4265), (-0.945, 0, 0.388)], (0, 1, 0), 0.80, 0.010, PLATE[:1], dens=138)
        if full:
            i = 0
            for a in range(6):
                for b in range(11):
                    x, y = -0.650 - a * 0.052, -0.360 + b * 0.072
                    l, w = (0.022, 0.007) if (a + b) % 2 else (0.007, 0.022)
                    z, sw = 0.4313, RUST[0] if (a * 7 + b * 3) % 5 < 2 else IRON[0]
                    q = [Vector((x - l, y, z)), Vector((x, y - w, z)), Vector((x + l, y, z)), Vector((x, y + w, z))]
                    t, vs = p.bm.verts.new((x, y, z + 0.0035)), [p.bm.verts.new(v) for v in q]
                    for k in range(4):
                        p.face((vs[k], vs[(k + 1) % 4], t), [sw.uv(30 + i % 90, 12), sw.uv(33 + i % 90, 12), sw.uv(31 + i % 90, 15)], TIM)
                    i += 7
        for y in (-0.335, 0.335):
            p.knob((-0.640, y, 0.4315), (0, 0, 1), 0.012, RUST, segs=6, high=0.4)
    # clamps for the hopper: a hook that swings over its lug, red handle
    for sx in (1, -1):
        for s in (1, -1):
            x0 = sx * 0.30
            if far:
                p.bar((x0, s * 0.44, 0.37), (x0, s * 0.44, 0.475), 0.03, 0.02, RED)
                continue
            for d in (-0.024, 0.024) if full else ():
                a = [(x0 + d - 0.004, s * y, z) for y, z in ((0.366, 0.325), (0.405, 0.340), (0.424, 0.372), (0.405, 0.404), (0.366, 0.412))]
                b = [(x + 0.008, y, z) for x, y, z in a]
                p.loft([a, b] if s > 0 else [a[::-1], b[::-1]], IRON, caps=(True, True))
                p.knob((x0 + d * 1.17, s * 0.400, 0.372), (1 if d > 0 else -1, 0, 0), 0.011, RUST)
            if lod == 1:
                p.bar((x0, s * 0.366, 0.37), (x0, s * 0.42, 0.37), 0.056, 0.08, IRON)
            arm = [(0.398, 0.362), (0.431, 0.396), (0.4445, 0.425), (0.4445, 0.452), (0.434, 0.466), (0.402, 0.4645)]
            p.sweep([(x0, s * y, z) for y, z in (arm if full else arm[::2] + arm[-1:])], (1, 0, 0), 0.032, [0.030, 0.026, 0.022, 0.022, 0.019, 0.012][: 6] if full else 0.02, IRON)
            grip = [(0.410, 0.372), (0.462, 0.352), (0.500, 0.356), (0.530, 0.376)]
            p.sweep([(x0, s * y, z) for y, z in (grip if full else grip[::3])], (1, 0, 0), [0.024, 0.024, 0.028, 0.030] if full else 0.026, [0.018, 0.014, 0.013, 0.012] if full else 0.013, RED, c=0.003 if full else 0)
    # brake: shoes behind the rear wheels, their beam, the crank that pulls them
    for s in (1, -1):
        arc = [math.radians(180 + q) for q in ((-30, -10, 10, 30) if full else (-30, 30))]
        rows = [[(-0.52 + r * math.cos(a), s * y, AXLE + r * math.sin(a)) for y, r in ((0.490, 0.1475), (0.546, 0.1475), (0.546, 0.176), (0.490, 0.176))] for a in arc]
        if not far:
            p.loft([r if s < 0 else r[::-1] for r in rows], IRON, dens=230)
            p.sweep([(-0.700, s * 0.518, 0.232), (-0.716, s * 0.505, 0.290), (-0.765, s * 0.440, 0.330)], (Vector((1, 0, 0)).cross(Vector((0, s * 0.8, 0.6)))), 0.012, 0.034, RUST)
    if not far:
        p.tube([(-0.713, -0.515, 0.232), (-0.713, 0.515, 0.232)], 0.012, RUST, segs=6)
        y = SIDE * 0.434
        p.tube([(-0.708, y, 0.236), (-0.708, y, 0.452)], 0.0075, IRON, segs=5, caps=(False, False))
        p.sweep([(-0.782, y, 0.440), (-0.700, y, 0.450)], (0, 1, 0), 0.012, [0.046, 0.026], RUST)
        p.knob((-0.708, y + SIDE * 0.006, 0.450), (0, SIDE, 0), 0.010, IRON)
    # quadrant with teeth beside the lever, its foot on beam and buffer
    yq, pz = SIDE * 0.451, 0.44
    if far:
        p.bar((-0.95, yq, 0.60), (-0.61, yq, 0.60), 0.012, 0.03, RUST)
        p.bar((-0.78, yq, 0.42), (-0.78, yq, 0.62), 0.012, 0.10, RUST, up=(1, 0, 0))
        return p
    p.bar((-0.905, SIDE * 0.424, 0.426), (-0.665, SIDE * 0.424, 0.426), 0.068, 0.012, IRON)
    for x in (-0.89, -0.68):
        p.knob((x, SIDE * 0.418, 0.432), (0, 0, 1), 0.012, RUST)
    a = [(-0.780 + x, yq - 0.006, z) for x, z in ((-0.095, 0.424), (0.095, 0.424), (0.030, 0.476), (-0.030, 0.476))]
    p.loft([[(x, y + 0.012, z) for x, y, z in a], a], IRON, caps=(True, True))
    ring, r0, r1 = [], 0.212, 0.246
    for k in range(-5, 5):
        for q, low in (((k * 8, 1), (k * 8 + 7.9, 0)) if full else ((k * 8, 0),)):
            ring.append((math.radians(q), r1 - 0.016 * low))
    ring = [(math.radians(-43), r1)] + ring + [(math.radians(40), r1 - 0.016 * full), (math.radians(43), r1)]
    if not full:
        ring = ring[::2]
    rows = [[(-0.780 + r * math.sin(a), y, pz + r * math.cos(a)) for y, r in ((yq - 0.006, r0), (yq + 0.006, r0), (yq + 0.006, r), (yq - 0.006, r))] for a, r in ring]
    p.loft(rows, RUST, dens=230)
    for s in (1, -1):
        e = math.radians(41 * s)
        p.bar((-0.780 + s * 0.080, yq, 0.430), (-0.780 + 0.224 * math.sin(e), yq, pz + 0.224 * math.cos(e)), 0.011, 0.026, IRON, up=(0, 1, 0), caps=(False, True))
        p.knob((-0.780 + 0.226 * math.sin(e), yq + SIDE * 0.006, pz + 0.226 * math.cos(e)), (0, SIDE, 0), 0.010, IRON, segs=5, high=0.4)
    p.turned([(0.015, 0), (0.015, 0.049)], (-0.780, SIDE * 0.425, pz), (0, SIDE, 0), STEEL, 8 if full else 5, caps=(False, True))   # pivot pin, the lever turns on it
    return p


# -- wheel set --------------------------------------------------------------------------------------------------------
def wheels(lod=0):
    p = Part("SM_MineCart_Wheels", 12, lod)
    n, full, far = (22, 14, 10)[lod], lod == 0, lod == 2
    for s in (1, -1):
        q = lambda y: s * y
        # tread rests on the rail head (y 0.49..0.55), the flange hangs down inside of it
        prof = [(0.104, 0.468), (0.161, 0.464), (0.165, 0.470), (0.164, 0.477), (0.1412, 0.485), (0.1385, 0.550), (0.133, 0.556), (0.108, 0.555), (0.104, 0.468)]
        if lod == 1:
            prof = [(0.104, 0.468), (0.163, 0.465), (0.163, 0.477), (0.1410, 0.485), (0.1385, 0.555), (0.106, 0.555), (0.104, 0.468)]
        if far:
            prof = [(0.0, 0.465), (0.163, 0.468), (0.141, 0.485), (0.1385, 0.553), (0.0, 0.545)]
        rows = [[(r * math.cos(2 * PI * k / n), q(y), r * math.sin(2 * PI * k / n)) for k in range(n)] for r, y in prof]
        # one skin round the ring; the running surface is bare steel, so it is a piece of its own
        tread = (4, 5) if full else (3, 4)
        parts = [(rows, IRON)] if far else [(rows[:tread[0] + 1], IRON), (rows[tread[0]:tread[1] + 1], STEEL), (rows[tread[1]:], RUST)]
        for rr, sw in parts:
            p.loft([r if s < 0 else r[::-1] for r in rr], sw, round_=True, caps=(False, False), dens=200)
        if far:
            continue
        for k in range(6):                                                         # spokes, a little curved, thick at the hub
            a = 2 * PI * k / 6 + 0.26
            c = lambda r, b: Vector((r * math.cos(a + b), 0, r * math.sin(a + b)))
            pts = [c(0.034, 0.0), c(0.072, 0.10), c(0.108, 0.02)] if full else [c(0.034, 0), c(0.108, 0.02)]
            yy = (0.505, 0.500, 0.508)
            p.sweep([v + Vector((0, q(yy[i if full else i * 2]), 0)) for i, v in enumerate(pts)], (0, 1, 0), [0.052, 0.038, 0.050][:len(pts)], [0.036, 0.024, 0.030][:len(pts)], IRON if k % 2 else RUST, caps=(False, False))
        hub = [(0.022, 0.450), (0.046, 0.456), (0.048, 0.540), (0.041, 0.550), (0.024, 0.553), (0.022, 0.566), (0.016, 0.571)] if full else [(0.02, 0.450), (0.048, 0.46), (0.046, 0.545), (0.018, 0.568)]
        m = 10 if full else 7
        rows = [[(r * math.cos(2 * PI * k / m), q(y), r * math.sin(2 * PI * k / m)) for k in range(m)] for r, y in hub]
        p.loft([r if s < 0 else r[::-1] for r in rows], RUST, round_=True, caps=(False, True), dens=260)
        if full:
            for k in range(3):
                a = 2 * PI * k / 3 + 0.4
                p.knob((0.033 * math.cos(a), q(0.551), 0.033 * math.sin(a)), (0, s, 0), 0.0065, STEEL, segs=5)
    p.tube([(0, 0.455, 0), (0, 0.16, 0), (0, 0.155, 0), (0, -0.155, 0), (0, -0.16, 0), (0, -0.455, 0)] if full else [(0, 0.455, 0), (0, -0.455, 0)], 0.026 if not far else 0.024, IRON, segs=(8, 6, 4)[lod], caps=(False, False), dens=230)
    if full:
        for y in (0.30, -0.30):
            p.turned([(0.026, -0.016), (0.034, -0.013), (0.034, 0.013), (0.026, 0.016)], (0, y, 0), (0, 1, 0), RUST, 8)
    return p


# -- brake lever ------------------------------------------------------------------------------------------------------
def brake(lod=0):
    p = Part("SM_MineCart_Brake", 7, lod)
    full, far, o = lod == 0, lod == 2, SIDE
    kink = [(0, -0.050), (0, 0.290), (0.090, 0.405), (0.090, 0.560)]               # past the rim of the hopper it runs further out
    P = lambda y, z, x=0.0: Vector((x, o * y, z))
    if far:
        p.sweep([P(y, z) for y, z in kink], (1, 0, 0), 0.040, 0.014, RUST, caps=(False, False))
        p.bar(P(0.090, 0.54), P(0.090, 0.78), 0.030, 0.030, RED, up=(1, 0, 0), caps=(False, True))
        return p
    p.sweep([P(0, -0.052), P(0, 0.0), P(0, 0.150), P(0, 0.285), P(0.012, 0.318)] if full else [P(0, -0.052), P(0, 0.285), P(0.012, 0.318)], (1, 0, 0), [0.040, 0.050, 0.046, 0.044, 0.043][:5] if full else 0.045, 0.014, IRON, c=0.003 if full else 0)
    p.sweep([P(0.012, 0.316), P(0.074, 0.384), P(0.090, 0.418), P(0.090, 0.580)] if full else [P(0.012, 0.316), P(0.090, 0.41), P(0.090, 0.580)], (1, 0, 0), [0.043, 0.041, 0.040, 0.036][:4] if full else 0.04, 0.014, RED, c=0.003 if full else 0)
    segs = 8 if full else 5
    p.turned([(0.031, -0.0125), (0.034, -0.009), (0.034, 0.009), (0.031, 0.0125)] if full else [(0.034, -0.0125), (0.034, 0.0125)], (0, 0, 0), (0, o, 0), RUST, 12 if full else 6, caps=(True, True))
    p.knob((0, o * 0.0125, 0), (0, o, 0), 0.021, STEEL, segs=6, high=0.55)
    # grip: bare where the hands go, a collar below and a ball on top
    g = [(0.020, 0.560), (0.021, 0.580), (0.0150, 0.584), (0.0155, 0.612), (0.0180, 0.660), (0.0185, 0.690), (0.0165, 0.735), (0.0150, 0.748)] if full else [(0.02, 0.56), (0.0165, 0.60), (0.018, 0.68), (0.0165, 0.745), (0.013, 0.78), (0, 0.7805)]
    q = 2 if full else 1
    p.turned([(r, z) for r, z in g[:q + 1]], P(0.090, 0), (0, 0, 1), RUST, segs, caps=(True, False))
    p.turned([(r, z) for r, z in g[q:]], P(0.090, 0), (0, 0, 1), WOOD, segs, caps=(False, False), dens=260)
    if full:
        p.turned([(0.0170, 0.744), (0.0205, 0.752), (0.0205, 0.768), (0.0110, 0.7805)], P(0.090, 0), (0, 0, 1), RUST, segs, caps=(False, True))
    # thumb latch in front of the grip, its rod, the pawl that drops into the quadrant
    p.sweep([P(0.090, 0.612, 0.018), P(0.090, 0.622, 0.036), P(0.090, 0.668, 0.047), P(0.090, 0.705, 0.040), P(0.090, 0.722, 0.047)] if full else [P(0.090, 0.612, 0.018), P(0.090, 0.622, 0.036), P(0.090, 0.72, 0.045)],
            (0, 1, 0), [0.012, 0.014, 0.017, 0.020, 0.020][:5] if full else 0.016, 0.007, RUST)
    rod = [P(0.090, 0.622, 0.031), P(0.090, 0.415, 0.031), P(0.076, 0.386, 0.031), P(0.008, 0.312, 0.031), P(0.0, 0.285, 0.026), P(0.0, 0.262, 0.026)]
    p.tube(rod if full else [rod[0], rod[1], rod[3], rod[5]], 0.0048, IRON, segs=5 if full else 3, caps=(False, False))
    for y, z in ((0.090, 0.530), (0.090, 0.440)) if full else ():                  # its eyes
        p.bar(P(y, z - 0.008, 0.027), P(y, z + 0.008, 0.027), 0.016, 0.022, IRON, up=(1, 0, 0))
        p.knob(P(y + 0.007, z, 0.004), (0, o, 0), 0.007, RUST, segs=5)
    p.bar(P(-0.019, 0.250, 0.014), P(-0.019, 0.278, 0.014), 0.013, 0.044, IRON, up=(1, 0, 0))   # pawl, reaches over to the quadrant
    p.bar(P(-0.019, 0.232, 0.002), P(-0.019, 0.252, 0.002), 0.012, 0.010, STEEL, up=(1, 0, 0), h1=0.018)
    if full:
        p.bar(P(-0.004, 0.264, 0.030), P(-0.012, 0.264, 0.030), 0.012, 0.012, IRON, up=(0, 0, 1))
        p.sweep([P(0.0078, 0.246), P(0.0078, 0.282)], (1, 0, 0), 0.052, 0.005, RUST)
        for x in (-0.018, 0.018):
            p.knob(P(0.010, 0.264, x), (0, o, 0), 0.0065, IRON, segs=5)
    return p


# -- hopper -----------------------------------------------------------------------------------------------------------
H, XB, YB, KX, KY, WALL = 0.58, 0.60, 0.38, 0.293, 0.207, 0.014                     # height, half length and width below, how much wider for each metre of height
DENTS = {"+y": ((0.31, 0.33, 0.13, -0.017), (-0.60, 0.40, 0.10, -0.012), (-0.10, 0.20, 0.10, 0.008)), "-y": ((-0.30, 0.25, 0.14, -0.018), (0.58, 0.42, 0.11, -0.010), (0.08, 0.42, 0.10, 0.008)),
         "+x": ((0.02, 0.24, 0.13, -0.014),), "-x": ((-0.05, 0.40, 0.12, 0.012), (0.03, 0.18, 0.10, -0.010))}


class Wall:
    """One side of the tub: at(u, h, out) = point u along it, h high, out before its outer skin (minus: inside)"""

    def __init__(self, name):
        self.name, self.s, self.end = name, 1 if name[0] == "+" else -1, name[1] == "x"
        k = KX if self.end else KY
        n = Vector((0, 1, -k)).normalized()
        self.n = Vector((self.s * n.y, 0, n.z)) if self.end else Vector((0, self.s * n.y, n.z))
        self.right = Vector((0, 0, 1)).cross(self.n).normalized()                  # u runs to the right hand of who looks along n

    def half(self, h):
        return (YB + KY * h) if self.end else (XB + KX * h)

    def dent(self, u, h):
        d = sum(a * max(0.0, 1 - ((u - x) ** 2 + (h - y) ** 2) / (r * r * 2.2)) ** 2 for x, y, r, a in DENTS[self.name])
        return d * min(1.0, max(0.0, (self.half(h) - abs(u)) / 0.05)) * min(1.0, max(0.0, (H - h) / 0.06)) * min(1.0, h / 0.05)

    def at(self, u, h, out=0.0):
        far = (XB + KX * h) if self.end else (YB + KY * h)
        base = Vector((self.s * far, u, h)) if self.end else Vector((u, self.s * far, h))
        return base + self.n * (out + self.dent(u, h))

    def inner(self, u, h):
        """The inner skin, moved in level so that the four walls meet exactly"""
        return self.at(u, h) - Vector((self.s * WALL, 0, 0) if self.end else (0, self.s * WALL, 0))


def hopper(lod=0):
    p = Part("SM_MineCart_Hopper", 58, lod)
    full, far = lod == 0, lod == 2
    W = {k: Wall(k) for k in ("+y", "-y", "+x", "-x")}

    def skin(w, inside):
        rows = ((0.036, 0.16, 0.30, 0.42, 0.56) if inside else (0.008, 0.15, 0.30, 0.42, 0.56)) if full else (0.036 if inside else 0.008, 0.56)
        halves = ((-1, 0), (0, 1)) if not w.end and not far else ((-1, 1),)
        for t0, t1 in halves:
            cols = (4 if not w.end else 5) if full else 1
            sw = p.rng.choice(PLATE if not inside else PLATE[1:] + BROWN)
            k = min(sw.wide - 3, 116) / 0.60
            if (t1 - t0) * w.half(0.56) * k > sw.long - 2:
                k = (sw.long - 2) / ((t1 - t0) * w.half(0.56))
            f, a0 = p.rng.random() < 0.5, p.u(0, max(0.0, sw.long - (t1 - t0) * w.half(0.56) * k - 1))
            V, Q = [], []
            for h in rows:
                hw = w.half(h) - (WALL if inside else 0)
                r, q = [], []
                for i in range(cols + 1):
                    u = (t0 + (t1 - t0) * i / cols) * hw
                    r.append(p.bm.verts.new(w.inner(u, h) if inside else w.at(u, h)))
                    x = (u - t0 * w.half(0.56)) * k
                    q.append(sw.uv(min(sw.long - 1, max(1, a0 + (x if f else (t1 - t0) * w.half(0.56) * k - x))), 1 + h * k))
                V.append(r)
                Q.append(q)
            for i in range(len(V) - 1):
                for j in range(cols):
                    a = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    v = [V[x][y] for x, y in a]
                    n = (v[1].co - v[0].co).cross(v[3].co - v[0].co)
                    if (n.dot(w.n) > 0) == inside:
                        a = a[::-1]
                    p.face([V[x][y] for x, y in a], [Q[x][y] for x, y in a], sw.slot, True)

    def strip(w, pts, wide, thick, sw, c=0.003, caps=(True, True)):
        """Flat iron lying on a wall, follows its dents; pts = [(u, h)]"""
        rows, P = [], [w.at(u, h) for u, h in pts]
        for i, (u, h) in enumerate(pts):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            n = w.n if thick > 0 else -w.n
            a, t = n.cross(d).normalized(), abs(thick)
            b = P[i] - (w.n * WALL if thick < 0 else Vector())
            rows.append([b - a * wide / 2, b + a * wide / 2, b + a * (wide / 2 - c) + n * t, b - a * (wide / 2 - c) + n * t])
        p.loft(rows, sw, skip=(0,), caps=caps)

    def rivet(w, u, h, r=0.0105, sw=RUST, thick=0.006, inside=False):
        n = -w.n if inside else w.n
        p.knob(w.at(u, h, (-WALL - thick) if inside else thick), n, r, sw, segs=5, high=0.62)
    for w in W.values():
        skin(w, False)
        skin(w, True)
    # floor: underside with two runners, inside two plates with a strap, irons in the corners, dirt that never comes out
    a = [Vector(((XB + 0.002) * x, (YB + 0.002) * y, 0.009)) for x, y in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    p.flat([p.bm.verts.new(v) for v in a], a, BROWN, 120)
    for y in (-0.334, 0.334):
        p.bar((-0.590, y, 0.0055), (0.590, y, 0.0055), 0.055, 0.011, IRON, dens=190)
    z, x1, y1 = 0.036, XB + KX * 0.036 - WALL, YB + KY * 0.036 - WALL
    for x0, x2 in ((-x1, 0.0), (0.0, x1)) if not far else ((-x1, x1),):
        a = [Vector((x, y, z)) for x, y in ((x0, -y1), (x2, -y1), (x2, y1), (x0, y1))]
        p.flat([p.bm.verts.new(v) for v in a], a, PLATE[::2], 150)
    if not far:
        p.bar((0, -y1, z + 0.003), (0, y1, z + 0.003), 0.055, 0.006, RUST, skip=(0,), caps=(False, False))
        for y in (-0.31, -0.16, 0.0, 0.16, 0.31) if full else ():
            p.knob((0.014 * (1 if y > 0 else -1), y, z + 0.006), (0, 0, 1), 0.0095, IRON, segs=5, high=0.4)
    if full:
        for s in (1, -1):
            p.bar((-x1, s * (y1 - 0.007), z + 0.010), (x1, s * (y1 - 0.007), z + 0.010), 0.034, 0.006, RUST, up=(0, -s * 0.75, 0.66), caps=(False, False), skip=(0,), dens=190)
            p.bar((s * (x1 - 0.007), -y1, z + 0.010), (s * (x1 - 0.007), y1, z + 0.010), 0.034, 0.006, RUST, up=(-s * 0.75, 0, 0.66), caps=(False, False), skip=(0,), dens=190)
        for cx, cy, rr in ((x1 - 0.02, y1 - 0.02, 0.20), (-x1 + 0.02, -y1 + 0.02, 0.24), (-0.18, y1 - 0.02, 0.13)):
            out, n = [], 9                                                         # a heap of dirt in a corner, thin at its edge
            for k in range(n):
                a = 2 * PI * k / n
                r = rr * p.u(0.80, 1.10)
                out.append(Vector((max(-x1, min(x1, cx + r * math.cos(a))), max(-y1, min(y1, cy + r * 0.8 * math.sin(a))), z - 0.0005)))
            c = Vector((cx * 0.97, cy * 0.95, z + rr * 0.20))
            sw = p.rng.choice(SOIL)
            uv = lambda v: sw.uv(sw.long / 2 + (v.x - cx) * 170, sw.wide / 2 + (v.y - cy) * 170)
            m, vs = p.bm.verts.new(c), [p.bm.verts.new(v) for v in out]
            for k in range(n):
                j = (k + 1) % n
                if (out[k] - out[j]).length > 0.004:
                    p.face((vs[k], vs[j], m), [uv(out[k]), uv(out[j]), uv(c)], sw.slot, True)
    # rim: one iron all round, bent where the tub got its knocks
    hx, hy, ch = 0.769, 0.499, 0.028
    side = lambda a, b, n: [a.lerp(b, k / n) for k in range(n)]
    c = [Vector(v) for v in ((-hx + ch, -hy), (hx - ch, -hy), (hx, -hy + ch), (hx, hy - ch), (hx - ch, hy), (-hx + ch, hy), (-hx, hy - ch), (-hx, -hy + ch))]
    m = (4, 1, 3, 1, 4, 1, 3, 1) if full else (1,) * 8
    if far:
        c, m = [Vector(v) for v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))], (1,) * 4
    loop = [v for k in range(len(c)) for v in side(c[k], c[(k + 1) % len(c)], m[k])]
    n, rows, zt = len(loop), [], H
    prof = [(-0.021, -0.045), (0.021, -0.045), (0.021, -0.006), (0.015, 0), (-0.015, 0), (-0.021, -0.006)] if full else [(-0.021, -0.045), (0.021, -0.045), (0.021, 0), (-0.021, 0)]
    for i, v in enumerate(loop):
        d0, d1 = (v - loop[i - 1]).normalized(), (loop[(i + 1) % n] - v).normalized()
        o0 = Vector((d0.y, -d0.x)) + Vector((d1.y, -d1.x))
        o_ = o0.normalized()
        o_ *= 1 / max(0.6, o_.dot(Vector((d1.y, -d1.x))))
        w_ = 0.003 * noise.noise((v.x * 4, v.y * 4, 3)) if full and abs(d0.dot(d1)) > 0.99 else 0
        sag = -0.007 * max(0.0, noise.noise((v.x * 3, v.y * 3, 9))) if full else 0
        rows.append([Vector((v.x + o_.x * (q + w_), v.y + o_.y * (q + w_), zt + e + sag)) for q, e in prof])
    for i in range(n):
        j = (i + 1) % n
        p.loft([rows[i][::-1], rows[j][::-1]], IRON if i % 3 else RUST, caps=(False, False), dens=210)
    # irons on the four upright corners
    for sx in (1, -1) if not far else ():
        for sy in (1, -1):
            rows, b, t = [], 0.052, 0.006
            for h in (0.012, 0.553):                                               # closed towards the inside: there it is the plate that rounds the corner off
                x, y = XB + KX * h, YB + KY * h
                rows.append([(sx * a, sy * c_, h) for a, c_ in ((x - b, y - 0.002), (x - b, y + t), (x + t - 0.003, y + t), (x + t, y + t - 0.003), (x + t, y - b), (x - 0.002, y - b))])
            p.loft([r if sx * sy < 0 else r[::-1] for r in rows], RUST, caps=(True, True), dens=230)
            for h in (0.07, 0.27, 0.47) if full else (0.07, 0.47):
                wy, wx = W["+y" if sy > 0 else "-y"], W["+x" if sx > 0 else "-x"]
                rivet(wy, sx * (wy.half(h) - 0.026), h, 0.0095)
                rivet(wx, sy * (wx.half(h) - 0.026), h, 0.0095)
    # ribs, seam straps
    lo = lambda *h: [0.012, 0.15, 0.30, 0.42, 0.536] if full else [0.012, 0.536]
    for k in ("+y", "-y"):
        w = W[k]
        for u in (-0.455, -0.155, 0.155, 0.455):
            strip(w, [(u, h) for h in lo()], 0.050, 0.013 if not far else 0.016, IRON if u * w.s > 0 else RUST, c=0.005, caps=(True, False))
            for h in (0.06, 0.28, 0.50) if not far else ():
                rivet(w, u, h, 0.0115, RUST if u * w.s > 0 else IRON, 0.013)
        if far:
            continue
        strip(w, [(0, h) for h in lo()], 0.062, 0.005, RUST, caps=(True, False))
        for h in (0.09, 0.22, 0.35) if full else ():
            for u in (-0.019, 0.019):
                rivet(w, u, h, 0.008, IRON, 0.005)
        strip(w, [(0, h) for h in ([0.040] + lo()[1:])], 0.062, -0.005, RUST, caps=(False, True))
        for h in (0.12, 0.28, 0.44) if full else ():
            for u in (-0.019, 0.019):
                rivet(w, u, h, 0.008, IRON, 0.005, True)
    for k in ("+x", "-x"):
        w = W[k]
        for u in (-0.13, 0.13) if not far else ():
            strip(w, [(u, h) for h in lo()], 0.050, 0.013, IRON, c=0.005, caps=(True, False))
            for h in (0.06, 0.28, 0.50):
                rivet(w, u, h, 0.0115, RUST, 0.013)
        # carrying bar on two brackets, rope round it where the hands go
        s = w.s
        bx, bz = s * 0.92, 0.40
        for y in (-0.33, 0.33) if not far else (-0.33, 0.33):
            if not far:
                strip(w, [(y, 0.135), (y, 0.445)], 0.066, 0.008, IRON, c=0.003)
                for h in (0.158, 0.300, 0.425) if full else ():
                    rivet(w, y + 0.020 * (1 if h != 0.300 else 0), h, 0.0095, RUST, 0.008)
                    if h != 0.300:
                        rivet(w, y - 0.020, h, 0.0095, RUST, 0.008)
            a, b = w.at(y, 0.415), w.at(y, 0.175)
            p.sweep([a, (bx - s * 0.022, y, bz + 0.004)], (0, 1, 0), 0.014, [0.044, 0.034], RUST, caps=(False, False))
            p.sweep([b, (bx - s * 0.034, y, bz - 0.016)] if not full else [b, b.lerp(Vector((bx - s * 0.034, y, bz - 0.016)), 0.55) + Vector((s * 0.012, 0, -0.012)), (bx - s * 0.030, y, bz - 0.014)], (0, 1, 0), 0.014, 0.030, IRON, caps=(False, False))
            if not far:
                p.turned([(0.021, -0.020), (0.027, -0.017), (0.027, 0.017), (0.021, 0.020)] if full else [(0.027, -0.018), (0.027, 0.018)], (bx, y, bz), (0, 1, 0), RUST, 8 if full else 5, caps=(not full, not full))
        p.tube([(bx, -0.45, bz), (bx, 0.45, bz)], 0.016, RUST if s > 0 else IRON, segs=(8, 5, 4)[lod], dens=230)
        for y in (-0.45, 0.45) if full else ():
            p.turned([(0.016, -0.010), (0.023, -0.006), (0.023, 0.006), (0.014, 0.012)], (bx, y, bz), (0, 1 if y > 0 else -1, 0), RUST, 8, caps=(False, True))
        for y in (-0.19, 0.19):
            L, turns = 0.19, 8
            if full:
                rows = []
                for i in range(turns * 2 + 1):                                     # turns of rope: thick, thin, a little askew
                    t = i / (turns * 2)
                    r = (0.0275 if i % 2 else 0.0225) if 0 < i < turns * 2 else 0.0165
                    rows.append([Vector((bx + r * math.sin(2 * PI * k / 6), y - L / 2 + L * t + 0.004 * math.sin(2 * PI * k / 6), bz + r * math.cos(2 * PI * k / 6))) for k in range(6)])
                p.loft(rows, CORD, round_=True, caps=(False, False), dens=300)
                e = y + L / 2 - 0.010                                              # the loose end
                p.tube([(bx + 0.024, e, bz), (bx + 0.027, e + 0.010, bz - 0.030), (bx + 0.022, e + 0.014, bz - 0.062)], 0.0055, CORD, segs=4)
            else:
                p.tube([(bx, y - L / 2, bz), (bx, y + L / 2, bz)], 0.0255, CORD, segs=6 if lod == 1 else 4, dens=300)
    # lugs for the clamps of the chassis, eye with a ring on each side
    for k in ("+y", "-y"):
        w = W[k]
        for x in (-0.30, 0.30):
            p.bar((x, w.s * 0.372, 0.022), (x, w.s * 0.428, 0.022), 0.078, 0.022, IRON, w1=0.060)
            if not far:
                strip(w, [(x, 0.030), (x, 0.112)], 0.096, 0.006, RUST)
                for u in (-0.032, 0.032):
                    rivet(w, x + u, 0.088, 0.0095, IRON)
        if far:
            continue
        strip(w, [(0, 0.415), (0, 0.515)], 0.076, 0.012, IRON, c=0.004)
        for u in (-0.024, 0.024) if full else ():
            rivet(w, u, 0.500, 0.0085, RUST, 0.012)
        e, o_ = w.at(0, 0.462, 0.012), w.n
        if full:
            p.tube([e + Vector((-0.017, 0, 0)), e + Vector((-0.015, 0, 0)) + o_ * 0.020, e + Vector((0.015, 0, 0)) + o_ * 0.020, e + Vector((0.017, 0, 0))], 0.0065, RUST, segs=5, caps=(False, False))
        c = e + o_ * 0.012 + Vector((0, 0, -0.034))
        r, m = 0.036, 10 if full else 6
        p.ring([c + Vector((r * math.sin(2 * PI * q / m), 0, r * math.cos(2 * PI * q / m))) + Vector((0, w.s * 0.006, 0)) for q in range(m)], 0.0065, IRON, segs=4 if full else 3)
    # repairs: a riveted patch, a welded one, one inside
    if not far:
        for k, u, h, a, b, tilt, sw, inside, weld in (("+y", -0.305, 0.215, 0.090, 0.075, 0.07, BROWN, False, False), ("-y", 0.310, 0.330, 0.085, 0.095, -0.10, IRON, False, True), ("-x", 0.30, 0.0, 0, 0, 0, None, False, None),
                                                      ("+x", -0.02, 0.30, 0.075, 0.080, 0.05, BROWN, True, False), ("-y", -0.42, 0.26, 0.10, 0.085, 0.06, PLATE, True, True)):
            if not sw:
                continue
            w, side_ = W[k], -1 if inside else 1
            q = [(u + x * math.cos(tilt) - y * math.sin(tilt), h + x * math.sin(tilt) + y * math.cos(tilt)) for x, y in ((-a, -b + 0.012), (-a + 0.012, -b), (a, -b), (a, b - 0.02), (a - 0.02, b), (-a, b))]
            lay = lambda out: [w.at(x, y, out if not inside else -WALL - out) for x, y in q]
            r0, r1 = lay(-0.004), lay(0.0065)
            nn = (r1[1] - r1[0]).cross(r1[2] - r1[0]).dot(w.n) * side_
            p.loft([r0, r1] if nn > 0 else [r0[::-1], r1[::-1]], sw, caps=(False, True), dens=230)
            if weld and full:
                L_ = []
                for i in range(6):                                                 # bead: a row of small humps
                    s0, s1 = Vector(r1[i]), Vector(r1[(i + 1) % 6])
                    m = max(1, int((s1 - s0).length / 0.045))
                    L_ += [s0.lerp(s1, t / m) - w.n * side_ * 0.004 for t in range(m)]
                p.ring(L_, 0.0075, IRON, segs=3, turn=PI / 2)
            elif full:
                for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, 1), (0, -1)):
                    rivet(w, u + x * (a - 0.018) * math.cos(tilt) - y * (b - 0.018) * math.sin(tilt), h + x * (a - 0.018) * math.sin(tilt) + y * (b - 0.018) * math.cos(tilt), 0.008, IRON if sw is BROWN else RUST, 0.0065, inside)
    return p


# -- ore --------------------------------------------------------------------------------------------------------------
def lay(p, tile, off=(0.31, 0.17)):
    """tri(verts, colours): rock picture laid on from the side the face looks to"""
    def tri(vs, cs, slot, off=off):
        n = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if n.length < 1e-10:
            return
        n.normalize()
        a = max(range(3), key=lambda i: abs(n[i]))
        uv = []
        for v in vs:
            q = v.co
            u, w = ((q.y, q.z), (q.x, q.z), (q.x, q.y))[a]
            uv.append((u / tile + off[0], w / tile + off[1]))
        p.face(vs, uv, slot, True, list(cs))
    return tri


def stone(rng, n=11):
    """Broken stone of size 1: hull of a few points, so it has flat breaks and sharp edges"""
    t = bmesh.new()
    pts = []
    while len(pts) < n:
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * 0.5
        if all((v - q).length > 0.34 for q in pts) or rng.random() < 0.02:
            pts.append(v * rng.uniform(0.86, 1.08))
    for v in pts:
        t.verts.new(v)
    r = bmesh.ops.convex_hull(t, input=list(t.verts))
    bmesh.ops.delete(t, geom=list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    return t


def room(z):
    """How far the heap may reach in x and y at height z: inside the walls now, and also when it is 34 cm lower and 0.86 as wide"""
    a = min(z, 0.535)
    f = lambda b, k, m: min(b + k * a - WALL, (b + k * (z - 0.34) - WALL) / 0.86) - m
    return f(XB, KX, 0.006), f(YB, KY, 0.005)


def load(lod=0):
    p = Part("SM_MineCart_Load", 71, lod)
    tri = lay(p, 2.1)
    rng = random.Random(9)
    E = 0.530                                                                      # height of the edge

    def top(x, y):
        X, Y = room(E)
        a, b = min(1.0, abs(x) / X), min(1.0, abs(y) / Y)
        return E + 0.150 * (1 - a ** 2.2) ** 0.9 * (1 - b ** 2.0) ** 0.8 + 0.016 * noise.noise((x * 7, y * 7, 2))
    # the bed the stones lie in: rubble too, so its points are pushed about
    nx, ny = ((15, 10), (8, 5), (6, 4))[lod]
    X, Y = room(E)
    G = [[None] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        for j in range(ny + 1):
            ei, ej = i in (0, nx), j in (0, ny)
            x = (2 * i / nx - 1) * X * 0.99 + (0 if ei else rng.uniform(-0.32, 0.32) * 2 * X / nx)
            y = (2 * j / ny - 1) * Y * 0.985 + (0 if ej else rng.uniform(-0.32, 0.32) * 2 * Y / ny)
            G[i][j] = p.bm.verts.new((x, y, top(x, y) - (rng.uniform(0.005, 0.040) if ei or ej else rng.uniform(0.0, 0.055))))
    dark = lambda v: (0, max(0.22, min(0.95, 0.85 + (v.co.z - top(v.co.x, v.co.y)) * 12)), 0, 1)
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]
            for t in ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d)):
                tri(t, [dark(v) for v in t], ROCK, (rng.random(), rng.random()))
    ring = [G[i][0] for i in range(nx)] + [G[nx][j] for j in range(ny)] + [G[i][ny] for i in range(nx, 0, -1)] + [G[0][j] for j in range(ny, 0, -1)]
    low = []
    for v in ring:                                                                 # it hangs down along the walls, so nobody looks under it
        x, y = room(0.40)
        low.append(p.bm.verts.new((v.co.x * x / X, v.co.y * y / Y, 0.40)))
    for k in range(len(ring)):
        j = (k + 1) % len(ring)
        tri((low[k], low[j], ring[j]), [(0, 0.25, 0, 1)] * 2 + [(0, 0.5, 0, 1)], ROCK)
        tri((low[k], ring[j], ring[k]), [(0, 0.25, 0, 1)] + [(0, 0.5, 0, 1)] * 2, ROCK)
    # stones: large ones first, small ones in the gaps, a row along the walls
    spots = []

    def place(count, lo, hi, gap, where=None):
        tries = got = 0
        while got < count and tries < 6000:
            tries += 1
            s = rng.uniform(lo, hi)
            x, y = where(rng) if where else (rng.uniform(-1, 1) * (X - s * 0.45), rng.uniform(-1, 1) * (Y - s * 0.45))
            if all((x - a) ** 2 + (y - b) ** 2 > ((s + c) * gap) ** 2 for a, b, c in spots):
                spots.append((x, y, s))
                got += 1
    place(15, 0.20, 0.27, 0.40)
    place(12, 0.13, 0.19, 0.38, lambda q: ((lambda t, e: (t * X, e * (Y - 0.055)) if q.random() < 0.6 else (e * (X - 0.055), t * Y))(q.uniform(-0.95, 0.95), q.choice((-1, 1)))))
    place(34, 0.12, 0.17, 0.36)
    place(26, 0.065, 0.10, 0.40)
    for i, (x, y, s) in enumerate(spots):
        if (lod == 1 and s < 0.11) or (lod == 2 and s < 0.18):
            stone(rng, 11).free()
            continue
        t = stone(rng, (13 if s > 0.18 else 10 if s > 0.11 else 8) if lod == 0 else 9 if lod == 1 else 7)
        m = T((x, y, top(x, y) - s * 0.03)) @ Euler((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 6.3))).to_matrix().to_4x4() @ Matrix.Diagonal((s, s * rng.uniform(0.70, 0.95), s * rng.uniform(0.55, 0.78), 1))
        t.transform(m)
        over = max(v.co.z for v in t.verts) - 0.738
        for v in t.verts:
            v.co.z -= max(0.0, over)
            rx, ry = room(v.co.z)
            v.co.x, v.co.y = max(-rx, min(rx, v.co.x)), max(-ry, min(ry, v.co.y))
        t.normal_update()
        bmesh.ops.delete(t, geom=[f for f in t.faces if max(v.co.z - top(v.co.x, v.co.y) for v in f.verts) < -0.050], context="FACES")
        new = {v: p.bm.verts.new(v.co) for v in t.verts if v.link_faces}
        shade, vein, off = rng.uniform(0.75, 1.0), 0.30 if i % 7 == 2 else 0.0, (rng.random(), rng.random())   # some stones carry a little yellow ore
        for f in t.faces:
            tri([new[v] for v in f.verts], [(vein, shade * max(0.30, min(1.0, 0.62 + (v.co.z - top(v.co.x, v.co.y)) * 7)), 0, 1) for v in f.verts], ROCK, off)
        t.free()
    return p


def nugget(lod=0):
    p = Part("SM_MineCart_Nugget", 5, lod)
    tri = lay(p, 0.62, (0.42, 0.55))
    rng = random.Random(23)
    t = stone(rng, 20)
    t.transform(Matrix.Diagonal((0.104, 0.092, 0.076, 1)))
    new = {v: p.bm.verts.new(v.co) for v in t.verts}
    for f in t.faces:
        q = [new[v] for v in f.verts]
        tri(q, [(0.12 + 0.12 * (noise.noise(v.co * 40) > 0), 0.90, 0, 1) for v in q], NUG)
    # crystals grow out of it on all sides, because the code lays it down turned any way; the thickest stand together on top
    for tx, ty, tz, r, h in ((-0.15, 0.12, 1.0, 0.0135, 0.046), (0.35, -0.22, 0.9, 0.0110, 0.040), (-0.60, -0.30, 0.75, 0.0095, 0.036), (0.15, 0.75, 0.70, 0.0090, 0.034), (0.95, 0.35, 0.25, 0.0095, 0.034), (0.75, -0.75, 0.05, 0.0080, 0.030),
                             (-0.20, -1.0, 0.10, 0.0095, 0.034), (-1.0, 0.25, 0.05, 0.0085, 0.030), (-0.35, 1.0, -0.15, 0.0085, 0.030), (0.25, 0.20, -1.0, 0.0110, 0.036), (-0.55, -0.40, -0.75, 0.0090, 0.032), (0.65, -0.35, -0.75, 0.0080, 0.030)):
        d = Vector((tx, ty, tz)).normalized()
        q = Vector((0, 0, 1)).rotation_difference(d).to_matrix() @ Matrix.Rotation(rng.uniform(0, 1), 3, "Z")
        hit = min((g.normal.dot(g.verts[0].co) / g.normal.dot(d) for g in t.faces if g.normal.dot(d) > 0.05), default=0.04)   # where this direction leaves the stone
        at = d * (hit - 0.35 * h)
        ring = lambda rr, zz, sk=0.0: [p.bm.verts.new(at + q @ Vector((rr * math.cos(PI * k / 3), rr * math.sin(PI * k / 3), zz + sk * math.cos(PI * k / 3)))) for k in range(6)]
        a, b = ring(r * 0.86, 0.0), ring(r, h * 0.66, r * 0.35)
        tip = p.bm.verts.new(at + q @ Vector((r * 0.25, 0, h)))
        ca, cb, ct = (0.55, 0.6, 0, 1), (0.92, 1, 0, 1), (1, 1, 0, 1)
        for k in range(6):
            j = (k + 1) % 6
            tri((a[k], a[j], b[j]), (ca, ca, cb), NUG)
            tri((a[k], b[j], b[k]), (ca, cb, cb), NUG)
            tri((b[k], b[j], tip), (cb, cb, ct), NUG)
    t.free()
    return p


# -- pictures ---------------------------------------------------------------------------------------------------------
def lamp(name, eye, to, size=(1200, 820), energy=170, lens=26):
    """In the dark, by the headlamp of a player"""
    sc = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    if sc.world and sc.world.use_nodes:
        for n in sc.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                n.inputs[1].default_value = 0.02
    l, c = bpy.data.lights.new("l", "SPOT"), bpy.data.cameras.new("c")
    l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = energy, (1, 0.92, 0.74), math.radians(75), 0.6, 0.02
    lo, co = bpy.data.objects.new("l", l), bpy.data.objects.new("c", c)
    c.lens = lens
    for o in (lo, co):
        sc.collection.objects.link(o)
        o.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    co.location, lo.location, sc.camera = eye, Vector(eye) + Vector((0.05, 0.05, 0.14)), co
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = os.path.join(kit.PREVIEW, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[KIT] picture", sc.render.filepath)


def cart():
    """All pieces in their places on two rail pieces"""
    sc = bpy.context.scene
    base = T((0, 0, 0.13 + 0.01))
    around = lambda c, d: (tuple(q - d / 1.7 for q in c), tuple(q + d / 1.7 for q in c))
    for x in (-0.75, 0.75):
        bpy.ops.import_scene.fbx(filepath=os.path.join(g43.OUT, "SM_CaveRail_Short.fbx"))
        for o in bpy.context.selected_objects:
            if o.type == "MESH":
                o.matrix_world = T((x, 0, 0.01)) @ o.matrix_world
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = look(TIM)
    ob = {}
    for k, fn, a in (("chassis", chassis, 38), ("wheels", wheels, 38), ("brake", brake, 38), ("hopper", hopper, 38), ("load", load, 24), ("nugget", nugget, 24)):
        q = fn()
        q.angle = a
        ob[k] = q.object()
    ob["chassis"].matrix_world = base
    ob["wheels"].matrix_world = base @ T((0.52, 0, AXLE))
    w2 = ob["wheels"].copy()
    sc.collection.objects.link(w2)
    w2.matrix_world = base @ T((-0.52, 0, AXLE)) @ R(0.5, "Y")
    ob["brake"].matrix_world = base @ T((-0.78, SIDE * 0.47, 0.44))
    hop = base @ T((0, 0, TOP))
    ob["hopper"].matrix_world = ob["load"].matrix_world = hop
    rng, nug = random.Random(3), []
    for x, y, z in ((0.10, 0.08, 0.745), (-0.25, -0.12, 0.720), (0.38, -0.05, 0.690), (-0.05, -0.28, 0.655), (0.22, 0.27, 0.660)):
        n = ob["nugget"].copy()
        sc.collection.objects.link(n)
        n.matrix_world = hop @ T((x, y, z)) @ Euler((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6))).to_matrix().to_4x4()
        nug.append(n)
    ob["nugget"].hide_render = True
    box = ((-0.95, -0.6, 0.0), (0.95, 0.6, 1.25))
    kit.shoot("cart_a", box, (1.0, -1.35, 0.75))
    kit.shoot("cart_b", box, (-1.25, -1.0, 0.55))
    kit.shoot("cart_side", box, (0.02, -1.0, 0.06), lens=60)
    for o in [ob["load"]] + nug:
        o.hide_render = True
    kit.shoot("cart_empty", box, (-0.9, -0.7, 1.25))
    ob["load"].hide_render = False
    ob["load"].matrix_world = hop @ T((0, 0, -0.34)) @ Matrix.Diagonal((0.86, 0.86, 1, 1))
    kit.shoot("cart_low", box, (0.9, 0.8, 1.35))
    ob["load"].hide_render = True
    ob["hopper"].hide_render = True
    kit.shoot("cart_nohopper", ((-0.95, -0.6, 0.0), (0.95, 0.6, 0.9)), (-1.0, -1.1, 0.9))
    kit.shoot("cart_brake", around((-0.72, -0.48, 0.85), 0.42), (-0.9, -1.1, 0.35))
    kit.shoot("cart_wheel", around((0.45, -0.48, 0.42), 0.32), (0.35, -1.2, 0.12))
    for o in [ob["load"], ob["hopper"]] + nug:
        o.hide_render = False
    ob["load"].matrix_world = hop
    kit.shoot("cart_near", around((-0.50, -0.40, 1.00), 0.40), (-0.35, -1.0, 0.7))
    kit.shoot("cart_clamp", around((0.30, -0.43, 0.62), 0.20), (0.5, -1.2, 0.35))
    kit.shoot("cart_grip", around((0.88, 0.0, 0.92), 0.40), (1.0, -0.7, 0.6))
    if "corner" in sys.argv:
        for o in [ob["load"]] + nug:
            o.hide_render = True
        kit.shoot("cart_corner", around((0.72, 0.45, 1.08), 0.16), (-0.6, -0.5, 0.7))
        kit.shoot("cart_corner2", around((-0.58, 0.36, 0.60), 0.20), (0.6, -0.5, 0.9))
        kit.shoot("cart_corner3", around((0.45, 0.45, 0.85), 0.30), (0.1, -0.7, 0.6))
        return
    kit.shoot("cart_top", around((0.0, 0.0, 1.15), 0.75), (0.5, -0.6, 1.3))
    lamp("cart_lamp_front", (2.35, 0.25, 1.68), (0.0, 0, 0.75))
    lamp("cart_lamp_step", (-1.55, -0.15, 1.70), (-0.35, 0, 0.75), energy=110)


BUILD = {"chassis": (chassis, (3700, 1500, 450), 38, ((1.0, -1.35, 0.9), (-1.0, -1.1, 0.9))), "wheels": (wheels, (1300, 520, 200), 38, ((0.8, -1.35, 0.4), (-1.0, 0.6, 0.6))), "brake": (brake, (750, 330, 90), 38, ((1.0, -1.0, 0.3), (-0.8, 1.2, 0.4))),
         "hopper": (hopper, (3700, 1500, 450), 38, ((1.0, -1.35, 0.8), (-0.9, 1.0, 1.4), (0.35, -0.3, 1.6))), "load": (load, (1600, 700, 260), 24, ((1.0, -1.35, 0.9), (-0.5, 0.6, 1.5))), "nugget": (nugget, (270, 270, 270), 24, ((1.0, -1.35, 0.9), (-1.0, 0.7, 0.8)))}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "cart" in args:
        cart()
        sys.exit()
    for name, (fn, limits, angle, cams) in BUILD.items():
        if [a for a in args if a in BUILD] and name not in args:
            continue
        for lod in (0, 1, 2) if name != "nugget" else (0,):
            ob, box = fn(lod).out(limits[lod], angle)
            if "show" in args and (lod == 0 or "lods" in args):
                ob.location.z = max(0.0, 0.05 - box[0][2]) if box[0][2] < 0 else 0
                box = [Vector(q) + ob.location for q in box]
                if name == "brake":
                    box = [box[0] - Vector((0.1, 0.1, 0.05)), box[1] + Vector((0.1, 0.1, 0.05))]
                for i, c in enumerate(cams if lod == 0 else cams[:1]):
                    kit.shoot("%s%s_%d" % (name, "_lod%d" % lod if lod else "", i), box, c)
            bpy.data.objects.remove(ob)
