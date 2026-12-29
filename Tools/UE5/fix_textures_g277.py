# Rocket Yard - G-277: brings the repaired bark colours in (Tools/Blender/fix_bark_colour_g277.py) and lifts the baked shade of all leaves:
# in the heart of a bush it was 0, no light of the sky reached the leaf and it stayed a black spot. Editor commandlet, may be run again.
import unreal, os
EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/"
LEAST = 0.45          # the darkest shade a leaf may have

def log(s): unreal.log_warning("VV " + s)
for folder in ("MainIsland/Nature/Textures/T_Nature_Forest_BC", "DormIsland/Textures/T_Dorm_SeaTree_BC"):
    t = unreal.AssetImportTask(); path = "/Game/Art/" + folder
    old = unreal.load_asset(path); keep = {k: old.get_editor_property(k) for k in ("srgb", "compression_settings", "lod_group", "lod_bias", "max_texture_size")}
    t.filename, t.destination_path, t.destination_name = SRC + folder + ".png", os.path.dirname(path), os.path.basename(path)
    t.replace_existing, t.automated, t.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]); new = unreal.load_asset(path)
    for k, v in keep.items(): new.set_editor_property(k, v)
    EAL.save_asset(path, only_if_is_dirty=False); log("%s %d px" % (path, new.blueprint_get_size_x()))

m = unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Foliage")
n = MEL.get_material_property_input_node(m, P.MP_AMBIENT_OCCLUSION)
if not isinstance(n, unreal.MaterialExpressionLinearInterpolate):
    lerp = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -200, 700)
    MEL.connect_material_expressions(n, "R", lerp, "Alpha"); n = lerp
n.set_editor_property("const_a", LEAST); n.set_editor_property("const_b", 1.0)
MEL.connect_material_property(n, "", P.MP_AMBIENT_OCCLUSION); MEL.recompile_material(m)
EAL.save_asset(m.get_path_name(), only_if_is_dirty=False); log("leaves: shade at least %.2f" % LEAST)
