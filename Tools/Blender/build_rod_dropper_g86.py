"""
G-86: one more hook for the fishing rod: a short side line with a bead, a hook and a red and white tuft. The game hangs several of them on the rod's line and
below the float.

  SourceArt/Art/Tools/Levels/SM_Rod_Dropper.fbx, _LOD1, _LOD2; Textures/T_Rod_Dropper_BC/_N/_ORM (256)

Metres, Z up. Origin = the knot on the main line, everything hangs down along -Z, about 10 cm; the hook opens to +X. Materials and shapes are those of the rod
(tool_kit_g91.py, build_tool_rod_g91.py). The far models are the first one with fewer triangles, on the same pictures.

  blender --background --factory-startup --python Tools/Blender/build_rod_dropper_g86.py -- [bake] [look] [lod=1]        (nothing = a draft picture)
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit                                                                      # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
import build_tool_rod_g91 as rod                                                                   # noqa: E402
from tool_kit_g91 import Tool, style, words                                                        # noqa: E402

PI, V = math.pi, Vector
NAME = "SM_Rod_Dropper"
tk.OUT = kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "Levels")
kit.TEX = os.path.join(kit.OUT, "Textures")
tk.LOOK = kit.PREVIEW = os.environ.get("NET_PREVIEW", os.path.join(kit.ROOT, "Saved", "NetPreview"))
FAR = ((1, 0.55, 20), (2, 0.34, 10))                                                               # what is left of a part's triangles, and the fewest a part may have

_tiny = dict(edge=0.0007, wear=0.55)                                                               # worn edges of things this small
style("dr_steel", like="tk_steel", a="#A9B0B3", b="#858D91", under="#EEF1F2", rough=0.36, metal=0.60, rust=0.0, bump=0.05, **_tiny)
style("dr_point", like="tk_edge", a="#CDD3D5", b="#AEB6B9", under="#F4F6F6", metal=0.80, **_tiny)
style("dr_bead", like="tk_red", a="#CE3A26", b="#A52A1B", under="#EFA184", rough=0.30, metal=0.0, kind="plain", bump=0.02, **_tiny)
style("dr_red", like="rod_silk_red", a="#C93423", b="#962216", under="#E77A5C", rough=0.75, **_tiny)
style("dr_white", like="rod_white", a="#F1EBDC", b="#D3CAB4", under="#FFFBF0", rough=0.8, kind="plain", **_tiny)
style("dr_line", like="rod_line", a="#E0D2A9", b="#BBA878", under="#F2E9CB", **_tiny)


def build(a):
    """Knot, bead, line, eye, hook, tuft"""
    line = lambda pts, r, mat, sides, closed=False, step=0: rod.wire(a, pts, r, mat, sides, step, closed)
    # the knot: two slanted turns round the main line, which comes from above, and its cut end; the bead sits right below
    for z, lean in ((0.0013, 0.35), (-0.0013, -0.30)):
        line([(0.0023 * math.cos(t), 0.0023 * math.sin(t), z + 0.0023 * lean * math.cos(t)) for t in (2 * PI * k / 6 for k in range(6))], 0.0014, "dr_line", 3, True)
    line([(-0.0015, 0.0010, 0.0010), (-0.0058, 0.0024, 0.0030)], 0.0009, "dr_line", 3)
    rod.spun(a, [(0.0011, -0.0030), (0.0046, -0.0044), (0.0062, -0.0084), (0.0046, -0.0124), (0.0011, -0.0138)], "dr_bead", 8, angle=1.3)
    # the side line, with a little life in it
    eye = V((0.0, 0.0, -0.0630))
    line([(0, 0, -0.0130), (0.0016, 0.0004, -0.0270), (-0.0010, -0.0006, -0.0430), (0.0, 0.0, -0.0585)], 0.0011, "dr_line", 3)
    # the hook: eye, shank, a wide round bend, the point with its barb
    line([eye + V((0.0033 * math.sin(t), 0, 0.0036 * math.cos(t))) for t in (2 * PI * k / 6 for k in range(6))], 0.0012, "dr_steel", 3, True)
    R, top, low = 0.0086, -0.0664, -0.0880
    P = [(0.0, top), (0.0, low + 0.002)] + [(R - R * math.cos(t), low - R * 1.10 * math.sin(t)) for t in (PI * 0.20, PI * 0.40, PI * 0.60, PI * 0.80, PI)] + [(2 * R + 0.0004, low + 0.0050)]
    line([(x, 0, z) for x, z in P], 0.0019, "dr_steel", 5)
    tip = V((2 * R + 0.0006, 0, low + 0.0050))
    cone = [[tip + V((0.0019 * f * math.cos(t), 0.0019 * f * math.sin(t), z)) for t in (2 * PI * k / 4 for k in range(4))] for f, z in ((1.0, -0.0006), (0.05, 0.0074))]
    a.loft(cone, "dr_point", angle=0.9)
    b = tip + V((-0.0010, 0, 0.0022))                                                              # the barb looks down and inwards
    a.loft([[b + V((0, -0.0012, 0.0012)), b + V((0, 0.0012, 0.0012)), b + V((0.0002, 0, -0.0022))], [b + V((-0.0046, -0.0002, -0.0040)), b + V((-0.0046, 0.0002, -0.0040)), b + V((-0.0044, 0, -0.0046))]], "dr_point", angle=0.9)
    # the tuft: tied to the shank, red above, white and red feathers below
    rod.spun(a, [(0.0016, -0.0668), (0.0036, -0.0682), (0.0037, -0.0712), (0.0018, -0.0728)], "dr_red", 6, angle=1.3)
    for g, mat, long, out in ((0.35, "dr_white", 0.0170, 0.0062), (1.60, "dr_red", 0.0140, 0.0072), (2.75, "dr_white", 0.0185, 0.0070), (3.90, "dr_red", 0.0150, 0.0078), (5.10, "dr_white", 0.0160, 0.0066)):
        c, s = math.cos(g), math.sin(g)
        at = lambda r, w, z: V((c * r - s * w, s * r + c * w, z))
        z0 = -0.0708
        rows = [[at(0.0020, -0.0010, z0), at(0.0020, 0.0010, z0), at(0.0032, 0.0, z0)],
                [at(0.0018 + out * 0.72, -0.0030, z0 - long * 0.52), at(0.0018 + out * 0.72, 0.0030, z0 - long * 0.52), at(0.0034 + out * 0.72, 0.0, z0 - long * 0.48)],
                [at(0.0022 + out, -0.0001, z0 - long), at(0.0022 + out, 0.0001, z0 - long), at(0.0023 + out, 0.0, z0 - long)]]
        a.loft(rows, mat, angle=1.2)


def surfaces(a):
    """The feathers' fine ribs, and turns of thread on what is wound"""
    for name, step_ in (("dr_white", 0.0011), ("dr_red", 0.0009)):
        if name not in a.mats:
            continue
        nt = kit._material(name).node_tree
        N, L = nt.nodes, nt.links
        bs = next(x for x in N if x.type == "BSDF_PRINCIPLED")
        xyz, geo = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeNewGeometry")
        L.new(geo.outputs["Position"], xyz.inputs[0])
        k, sn, dark, m = N.new("ShaderNodeMath"), N.new("ShaderNodeMath"), N.new("ShaderNodeMapRange"), N.new("ShaderNodeMix")
        k.operation, sn.operation, m.data_type = "MULTIPLY", "SINE", "RGBA"
        k.inputs[1].default_value = 2 * PI / step_
        dark.inputs["From Min"].default_value, dark.inputs["From Max"].default_value, dark.inputs["To Max"].default_value = 0.2, -1.0, 0.42
        c = [i for i in m.inputs if i.type == "RGBA"]
        L.new(xyz.outputs[2], k.inputs[0]), L.new(k.outputs[0], sn.inputs[0]), L.new(sn.outputs[0], dark.inputs["Value"]), L.new(dark.outputs[0], m.inputs[0])
        L.new(bs.inputs["Base Color"].links[0].from_socket, c[0])
        c[1].default_value = kit.lin("#A89B80" if name == "dr_white" else "#5E150E")
        L.new(next(o for o in m.outputs if o.type == "RGBA"), bs.inputs["Base Color"])


def measure(ob):
    q = [ob.matrix_world @ v.co * 100 for v in ob.data.vertices]
    return "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (min(v.x for v in q), max(v.x for v in q), -max(v.y for v in q), -min(v.y for v in q), min(v.z for v in q), max(v.z for v in q))


def far(ob):
    """The two far models: fewer triangles on the same pictures. Part by part, because one pass over all of them eats the hook and leaves the knot"""
    for lod, part, least in FAR:
        o = ob.copy()
        o.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(o)
        pick([o])
        o.modifiers.new("w", "WELD").merge_threshold = 0.00001                                     # loose pieces at the hard edges would tear
        bpy.ops.object.modifier_apply(modifier="w")
        old = set(bpy.data.objects) - {o}
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")
        parts = [x for x in bpy.data.objects if x not in old]
        for x in parts:
            n = sum(len(p.vertices) - 2 for p in x.data.polygons)
            pick([x])
            d = x.modifiers.new("d", "DECIMATE")
            d.ratio, d.use_collapse_triangulate = min(1.0, max(part, least / n)), True
            bpy.ops.object.modifier_apply(modifier="d")
        pick(parts)
        bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = "%s_LOD%d" % (NAME, lod)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, "%s_LOD%d.fbx" % (NAME, lod)), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        print("[G86] %s: %d tris in %d parts, in Unreal: %s" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), len(parts), measure(o)))
        bpy.data.objects.remove(o)


def pick(some):
    bpy.ops.object.select_all(action="DESELECT")
    for o in some:
        o.select_set(True)
    bpy.context.view_layer.objects.active = some[0]


def pictures(lod=0):
    """The finished file from the side and from near, a hundred times as large so that the lamps suit it"""
    tag = "_LOD%d" % lod if lod else ""
    for name, eye, to, lens in (("side", (0.6, -30, 0.5), (0.45, 0, -4.8), 80), ("hook", (12, -14, -2), (0.7, 0, -8.1), 80)):
        rod.fresh()
        tk.OUT = kit.OUT
        for o in tk.baked(NAME) if not lod else loaded(lod):
            o.matrix_world = Matrix.Scale(100, 4) @ o.matrix_world
        tk.studio("Rod_Dropper%s_%s" % (tag, name), eye, to, (700, 1000), lens)


def loaded(lod):
    was = tk.baked(NAME)
    m = was[0].data.materials[0]
    for o in was:
        bpy.data.objects.remove(o)
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(kit.OUT, "%s_LOD%d.fbx" % (NAME, lod)))
    new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        o.data.materials[0] = m
    return new


if __name__ == "__main__":
    w = words()
    if not w or "bake" in w:
        a = Tool("Dropper", 1)
        a.name = NAME
        build(a)
        surfaces(a)
        ob = a.done(tex=256, samples=24, bake="bake" in w)
        print("[G86] %s: %d tris, in Unreal: %s" % (NAME, sum(len(p.vertices) - 2 for p in ob.data.polygons), measure(ob)))
        if "bake" in w:
            far(ob)
        else:
            ob.matrix_world = Matrix.Scale(100, 4)
            tk.studio("Rod_Dropper_draft", (0.6, -30, 0.5), (0.45, 0, -4.8), (700, 1000), 80)
    if "look" in w:
        pictures(next((int(x[4:]) for x in w if x.startswith("lod=")), 0))
