"""
Night ships (G-09): shared parts for the gangplanks, counters and night looks. Built on dorm_detail_kit.py.

Output: SourceArt/Art/Ships/Interior/<Asset>.fbx (slot M_<Asset>, optional second slot M_ShipGlow with vertex colours,
UCX_ boxes as simple collision) and Textures/T_<Asset>_BC/_N/_ORM.png.

Hull frame: the hull actor's axes without its scale; here in metres with Blender's y = -(Unreal y).
export(scale=...) divides by the actor's scale, so that the mesh fits when it is attached to the scaled hull.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
import build_dorm_pier_props_g28 as props
from build_dorm_gym_g27 import PI, X, Y, Z, Path, around, at, beam, chain, circle, dens, frame, hard, loft, move, plate, rotm, shell, smooth_pts, strap, turn
from build_dorm_pier_props_g28 import cords, nail, rope, whip
from dorm_detail_kit import STYLES, Asset, lin, shoot, style

kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Ships", "Interior")
kit.TEX = os.path.join(kit.OUT, "Textures")

CLEAN = dict(dust=0.0)
style("lacquer", kind="wood", a="#5A2C1A", b="#37180E", under="#8C5132", wear=0.22, rough=0.30, bump=0.12, edge=0.008, grime=0.6, **CLEAN)
style("lacquer_hi", like="lacquer", a="#743B22", b="#4B2213", under="#A4653E")
style("brass", kind="bare", a="#A47F41", b="#775729", under="#DDBB70", wear=0.6, rough=0.30, metal=0.92, rust=0.0, grime=0.9, **CLEAN)
style("brass_old", like="brass", a="#86693B", b="#594426", under="#C5A261", rough=0.42, wear=0.45)
style("carpet_red", kind="plain", a="#7E1D20", b="#591315", under="#A2443E", wear=0.35, rough=0.97, bump=0.5, streaks=0.0, **CLEAN)
style("rope_red", like="rope", a="#8E1A22", b="#5E0F16", under="#B4564F", lay=0.11, deep=0.004, streaks=0.0, **CLEAN)
style("carpet_trim", like="carpet_red", a="#B08A3C", b="#8A6828", under="#CDAE67")
style("black_wood", kind="wood", a="#2B2320", b="#181311", under="#5C4A3E", wear=0.35, rough=0.45, bump=0.25, edge=0.008, **CLEAN)
style("teak", kind="wood", a="#A47A4C", b="#77532F", under="#CBA473", wear=0.4, rough=0.65, bump=0.45, **CLEAN)
style("drift", like="wood_weathered", a="#A39680", b="#6E6250", under="#C9BCA3", wear=0.6, bump=0.9, **CLEAN)
style("drift_warm", like="wood_weathered", a="#A5855C", b="#6E5436", under="#CBAE82", wear=0.55, bump=0.8, **CLEAN)
style("oak_old", like="wood_dark", a="#7A5737", b="#4C331E", under="#AB8558", wear=0.5, bump=0.6, rough=0.75, **CLEAN)
style("oak_dark", like="wood_dark", a="#5A3B24", b="#362112", under="#8F6841", wear=0.45, bump=0.5, rough=0.6, **CLEAN)
style("rough_board", like="wood_weathered", a="#7D6B55", b="#4C3F31", under="#A8957A", wear=0.6, bump=1.0, **CLEAN)
style("rough_dark", like="wood_dark", a="#594735", b="#34281C", under="#8A755C", wear=0.55, bump=0.9, **CLEAN)
style("bamboo", kind="wood", a="#B79B5C", b="#87703B", under="#D8C187", wear=0.3, rough=0.55, bump=0.25, **CLEAN)
style("bamboo_knot", like="bamboo", a="#7D6535", b="#5A4724")
style("iron_ship", like="iron_cast", a="#3B3938", b="#2A2827", under="#77726C", wear=0.6, rust=0.5, bump=0.3, **CLEAN)
style("pipe_rust", like="steel_rusty", a="#6F5040", b="#83512F", rust=0.65, **CLEAN)
style("nail_rust", like="steel_rusty", rust=0.7, **CLEAN)
style("drum_blue", like="paint_blue", a="#4E6E82", b="#3C5868", wear=0.7, rust=0.55, **CLEAN)
style("rope_ship", like="rope", a="#B49F79", b="#8A7654", lay=0.11, deep=0.005, streaks=0.1, **CLEAN)
style("rope_white", like="rope", a="#D8CFBA", b="#B3A88F", under="#EEE7D6", lay=0.11, deep=0.004, streaks=0.1, **CLEAN)
style("tarp_green", kind="plain", a="#4E5A41", b="#39432F", under="#77806A", wear=0.5, rough=0.8, bump=0.35, streaks=0.5, **CLEAN)
style("chain_ship", like="steel", a="#6E6A66", b="#4F4B48", rust=0.6, **CLEAN)
for _k, _c in (("red", "#A8402F"), ("yellow", "#C79A3C"), ("green", "#4F7A44"), ("blue", "#4A6F86"), ("cream", "#CFC3A4")):
    style("cloth_" + _k, kind="plain", a=_c, b=_c, under="#D8CDB4", wear=0.35, rough=0.95, bump=0.35, streaks=0.2, **CLEAN)
for _s in STYLES.values():
    _s.setdefault("under", _s["a"])


def layer(a):
    """A second set of parts beside asset a: glowing things, styles made by glow()."""
    g = object.__new__(Asset)
    g.name, g.rng, g.bm, g.mats, g.density = a.name + "_glow", a.rng, bmesh.new(), [], 1.0
    g.pc, g.pr, g.td = (g.bm.verts.layers.float_vector.new("pc"), g.bm.verts.layers.float.new("pr"), g.bm.faces.layers.float.new("td"))
    return g


def glow(name, colour, k=1.0):
    """colour: sRGB hex; k: how strong against the brightest part (0..1)"""
    STYLES["glow_" + name] = dict(kind="plain", a=colour, b=colour, under=colour, glow=[c * k for c in lin(colour)[:3]])
    return "glow_" + name


def box_hull(c, size, rot=None):
    """Eight corners of a collision box"""
    M = Matrix.Translation(Vector(c)) @ (rot or Matrix.Identity(4))
    return [M @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def _hull_object(name, pts):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def glow_object(g, uv):
    """The glowing layer as an object with one material; the colours become vertex colours."""
    me = bpy.data.meshes.new("glow")
    cols = [STYLES[m]["glow"] for m in g.mats]
    g.bm.to_mesh(me)
    m = bpy.data.materials.new("M_ShipGlow")
    m.use_nodes = True
    N = m.node_tree
    b = next(x for x in N.nodes if x.type == "BSDF_PRINCIPLED")
    vc = N.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    N.links.new(vc.outputs[0], b.inputs["Emission Color"])
    N.links.new(vc.outputs[0], b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = 1.5
    me.materials.append(m)
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for p in me.polygons:
        for li in p.loop_indices:
            ca.data[li].color = (*cols[p.material_index], 1.0)
        p.material_index = 0
    me.uv_layers.new(name=uv)
    for k in ("pc", "pr", "td"):
        me.attributes.remove(me.attributes[k])
    o = bpy.data.objects.new("glow", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def export(a, tex, g=None, hulls=(), scale=1.0, samples=24, offset=None):
    """Bakes asset a, joins the glowing layer, adds the collision and writes the FBX. offset: a matrix put on everything
    (for a mesh whose actor already stands somewhere)."""
    ob = a.finish(tex=tex, samples=samples, preview=False)
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if g and len(g.bm.faces):
        go = glow_object(g, ob.data.uv_layers.active.name)
        oc = ob.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for d in oc.data:
            d.color = (0, 0, 0, 1)
        bpy.ops.object.select_all(action="DESELECT")
        go.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
    M = Matrix.Scale(1.0 / scale, 4) @ (offset or Matrix.Identity(4))
    back = ob.data.copy()
    ob.data.transform(M)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    ucx = [_hull_object("UCX_%s_%02d" % (a.name, i), [M @ Vector(p) for p in pts]) for i, pts in enumerate(hulls)]
    for h in ucx:
        h.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, a.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", object_types={"MESH"})
    for o in ucx:
        bpy.data.objects.remove(o)
    ob.data = back
    print("[G09] %s: %d tris, %d with glow, %d collision boxes" % (a.name, n, sum(len(p.vertices) - 2 for p in ob.data.polygons), len(hulls)))
    return ob


def pictures(ob, views, prefix="g09_"):
    """views: {tag: (eye, target, lens)} in metres of the model"""
    for tag, (eye, target, lens) in views.items():
        eye, target = Vector(eye), Vector(target)
        r = (eye - target).length * 13.5 / lens / math.sqrt(3)
        q = Vector((r, r, r))
        shoot(prefix + ob.name.replace("SM_", "") + "_" + tag, (target - q, target + q), eye - target, size=(1100, 720), lens=lens)


def run(build):
    """build: {name: function(tex)}; arguments after --: names and --tex=512"""
    v = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    tex = next((int(x[6:]) for x in v if x.startswith("--tex=")), None)
    base = {k: dict(s) for k, s in STYLES.items()}
    for n in [x for x in v if not x.startswith("--")] or list(build):
        STYLES.clear()
        STYLES.update({k: dict(s) for k, s in base.items()})
        build[n](tex)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        for m in list(bpy.data.materials):
            bpy.data.materials.remove(m)
