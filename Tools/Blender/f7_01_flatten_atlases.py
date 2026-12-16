# F7-01, second pass - style guide path B on the AI atlases: every polygon of the model gets one flat colour, the
# median of the atlas texels it covers, baked back into the atlas. What is left of the light, shadow and dirt painted
# inside a face (the small edge shadows the first pass, f7_01_delight_atlases.py, could not take out) goes; the colour
# of each part stays. Texels no polygon uses are kept as they are.
# Not solved here: grime and painted shadow that cover whole faces along seams (dense AI meshes have small faces), e.g.
# the brown bands between the rocket's segments. Pulling same-hue faces of a UV island toward the island's brightness
# was tried and dropped: it left the bands (their hue differs) and darkened single triangles of flat panels.
#   blender -b --python Tools/Blender/f7_01_flatten_atlases.py -- <repo root> [--dry] [--only <substring>]
# Overwrites the BaseColor PNGs in SourceArt (the earlier versions stay in git history), then bring them in with
# Tools/UE5/f7_01_reimport_atlases.py. Writes <repo>/Saved/AssetAudit/f7_01_flatten.txt.
import bpy, os, sys
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
ROOT = argv[0]
DRY = "--dry" in argv
ONLY = argv[argv.index("--only") + 1] if "--only" in argv else ""
SA = os.path.join(ROOT, "SourceArt", "Art")
# atlas -> the models whose UVs use it
TARGETS = [
    ("Rocket/Textures/T_SM_Rocket_BaseColor.png", ["Rocket/SM_Rocket_Full.fbx"]),
    ("Rocket/Textures/T_SM_Rocket_Stage1_Frame_BaseColor.png", ["Rocket/SM_Rocket_Stage1_Frame.fbx"]),
    ("Rocket/Textures/T_SM_Rocket_Stage2_Hull_BaseColor.png", ["Rocket/SM_Rocket_Stage2_Hull.fbx"]),
    ("Rocket/Interior/Textures/T_SM_Cabin_Chair_BaseColor.png", ["Rocket/Interior/SM_Cabin_Chair.fbx"]),
    ("Rocket/Interior/Textures/T_SM_Cabin_Chair_Blue_BaseColor.png", ["Rocket/Interior/SM_Cabin_Chair.fbx"]),
    ("Rocket/Interior/Textures/T_SM_Cabin_Chair_Green_BaseColor.png", ["Rocket/Interior/SM_Cabin_Chair.fbx"]),
    ("Rocket/Interior/Textures/T_SM_Cabin_ControlConsole_BaseColor.png", ["Rocket/Interior/SM_Cabin_ControlConsole.fbx"]),
    ("Props/Textures/T_SM_Toilet_Chair_BaseColor.png", ["Props/SM_Toilet_Chair.fbx"]),
    ("Tools/Textures/T_SM_Tool_FishingRod_BaseColor.png", ["Tools/SM_Tool_FishingRod.fbx"]),
    ("Tools/Textures/T_SM_Tool_Flashlight_BaseColor.png", ["Tools/SM_Tool_Flashlight.fbx"]),
    ("Tools/Textures/T_SM_Tool_Hoe_BaseColor.png", ["Tools/SM_Tool_Hoe.fbx"]),
    ("Tools/Textures/T_SM_Tool_PickAxe_BaseColor.png", ["Tools/SM_Tool_PickAxe.fbx"]),
    ("Ships/Boat_Antique/Textures/T_SM_Boat_Antique_BaseColor.png", ["Ships/Boat_Antique/SM_Boat_Antique.fbx"]),
    ("Ships/Boat_BlackMarket/Textures/T_SM_Boat_BlackMarket_BaseColor.png", ["Ships/Boat_BlackMarket/SM_Boat_BlackMarket.fbx"]),
    # Boat_Casino is left out: the UVs of SourceArt's SM_Boat_Casino.fbx do not match its atlas (the bake came out as
    # a few big triangles over the whole texture), so it keeps the first pass only.
    ("Ships/Boat_Rich/Textures/T_SM_Boat_Rich_BaseColor.png", ["Ships/Boat_Rich/SM_Boat_Rich.fbx"]),
    ("Ships/Boat_StripClub/Textures/T_Boat_StripClub_BC.png", ["Ships/Boat_StripClub/SM_Boat_StripClub_Hull.fbx"]),
    ("Ships/Boat_Weed/Textures/T_SM_Boat_Weed_BaseColor.png", ["Ships/Boat_Weed/SM_Boat_Weed.fbx"]),
    ("Ships/GuardShip/Textures/T_SM_Boat_GuardShip_BaseColor.png", ["Ships/GuardShip/SM_Boat_GuardShip.fbx"]),
    ("Characters/Textures/T_SK_Guard_V3_BaseColor.png", ["Characters/Rigged/SK_Guard_V3_Clean.fbx"]),
]
N = 6   # barycentric sample grid per triangle: (N+1)(N+2)/2 points


def to_lin(s):
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def to_srgb(l):
    l = np.clip(l, 0.0, 1.0)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * np.power(l, 1.0 / 2.4) - 0.055)


def spread(rgb, m):
    L = (to_lin(rgb) * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1)
    return float(np.std(to_srgb(L)[m]))


G = np.array([((i + 0.33), (j + 0.33), (N - i - j + 0.33)) for i in range(N + 1) for j in range(N + 1 - i)], np.float32)
G /= G.sum(1, keepdims=True)


def flat_colours(obj, px):
    """Writes a corner colour attribute 'flat' (linear) holding each polygon's median atlas colour."""
    h, w = px.shape[:2]
    me = obj.data
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tl = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("loops", tl); tl = tl.reshape(nt, 3)
    tp = np.empty(nt, np.int32); me.loop_triangles.foreach_get("polygon_index", tp)
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    P = np.einsum("sk,tkc->tsc", G, uv[tl])
    x = np.clip((P[..., 0] % 1.0) * w, 0, w - 1).astype(np.int32)
    y = np.clip((P[..., 1] % 1.0) * h, 0, h - 1).astype(np.int32)
    C = px[y, x, :3]
    order = np.argsort(tp, kind="stable")
    Cs, tps = C[order], tp[order]
    starts = np.r_[0, np.flatnonzero(np.diff(tps)) + 1]
    ends = np.r_[starts[1:], len(tps)]
    pc = np.zeros((len(me.polygons), 3), np.float32)
    for s0, s1 in zip(starts, ends):
        pc[tps[s0]] = np.median(Cs[s0:s1].reshape(-1, 3), 0)
    ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_start", ls)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt)
    lp = np.repeat(np.arange(len(me.polygons)), lt)
    ca = me.color_attributes.new("flat", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", np.concatenate([to_lin(pc)[lp], np.ones((len(lp), 1), np.float32)], 1).ravel())
    return len(me.polygons)


lines = []
for rel, fbxs in TARGETS:
    if ONLY and ONLY not in rel:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = os.path.join(SA, rel)
    img = bpy.data.images.load(path); w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    for f in fbxs:
        bpy.ops.import_scene.fbx(filepath=os.path.join(SA, f))
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.data.uv_layers]
    mat = bpy.data.materials.new("bake"); mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    att = nodes.new("ShaderNodeAttribute"); att.attribute_name = "flat"
    em = nodes.new("ShaderNodeEmission"); out = nodes.new("ShaderNodeOutputMaterial")
    links.new(att.outputs["Color"], em.inputs["Color"]); links.new(em.outputs[0], out.inputs["Surface"])
    tgt = bpy.data.images.new("tgt", w, h, alpha=True)
    ti = nodes.new("ShaderNodeTexImage"); ti.image = tgt; nodes.active = ti
    for o in bpy.data.objects:
        o.select_set(False)
    polys = 0
    for o in objs:
        polys += flat_colours(o, px)
        o.data.materials.clear(); o.data.materials.append(mat)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1; sc.cycles.device = "CPU"
    sc.render.bake.margin = 6
    bpy.ops.object.bake(type="EMIT")
    b = np.empty(w * h * 4, np.float32); tgt.pixels.foreach_get(b); b = b.reshape(h, w, 4)
    cov = b[..., 3] > 0.5
    res = px.copy()
    res[cov, :3] = b[cov, :3]   # the bake writes the image's own (sRGB) values: same space as px
    lines.append("%s %dx%d polygons %d covered %.0f%% brightness spread %.3f -> %.3f, mean %.3f -> %.3f" % (
        rel, w, h, polys, 100 * cov.mean(), spread(px[..., :3], cov), spread(res[..., :3], cov),
        px[cov, :3].mean(), res[cov, :3].mean()))
    print(lines[-1])
    if not DRY:
        o = bpy.data.images.new("o", w, h, alpha=True); o.pixels.foreach_set(res.ravel())
        o.filepath_raw = path; o.file_format = "PNG"; o.save()
os.makedirs(os.path.join(ROOT, "Saved", "AssetAudit"), exist_ok=True)
open(os.path.join(ROOT, "Saved", "AssetAudit", "f7_01_flatten%s.txt" % ("_dry" if DRY else "")), "w").write("\n".join(lines) + "\n")
