# F7-01 - brings the de-lit atlases (Tools/Blender/f7_01_delight_atlases.py) into the project and wires the new ORMs.
#  - every /Game texture named like one of the SourceArt files is re-imported from it; its settings (sRGB, compression,
#    group, max size, mips, streaming) are put back afterwards;
#  - T_SM_Boat_<X>_ORM is imported next to the ship's BaseColor (masks, linear) and its material's constant roughness
#    is replaced by the ORM: R ambient occlusion, G roughness, B metallic. The ship material is rebuilt from nothing each
#    run (BaseColor, ORM, Normal), so the script can run again.
# Full editor (material editing): UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/f7_01_reimport_atlases.py" -unattended -RenderOffscreen
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SA = os.path.join(ROOT, "SourceArt", "Art")
SOURCES = [
    "Rocket/Textures/T_SM_Rocket_BaseColor.png", "Rocket/Textures/T_SM_Rocket_Stage1_Frame_BaseColor.png",
    "Rocket/Textures/T_SM_Rocket_Stage2_Hull_BaseColor.png", "Rocket/Interior/Textures/T_SM_Cabin_Chair_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_Chair_Blue_BaseColor.png", "Rocket/Interior/Textures/T_SM_Cabin_Chair_Green_BaseColor.png",
    "Rocket/Interior/Textures/T_SM_Cabin_ControlConsole_BaseColor.png", "Props/Textures/T_SM_Toilet_Chair_BaseColor.png",
    "Tools/Textures/T_SM_Tool_FishingRod_BaseColor.png", "Tools/Textures/T_SM_Tool_Flashlight_BaseColor.png",
    "Tools/Textures/T_SM_Tool_Hoe_BaseColor.png", "Tools/Textures/T_SM_Tool_PickAxe_BaseColor.png",
    "Ships/Boat_Antique/Textures/T_SM_Boat_Antique_BaseColor.png", "Ships/Boat_BlackMarket/Textures/T_SM_Boat_BlackMarket_BaseColor.png",
    "Ships/Boat_Casino/Textures/T_SM_Boat_Casino_BaseColor.png", "Ships/Boat_Rich/Textures/T_SM_Boat_Rich_BaseColor.png",
    "Ships/Boat_StripClub/Textures/T_Boat_StripClub_BC.png", "Ships/Boat_Weed/Textures/T_SM_Boat_Weed_BaseColor.png",
    "Ships/GuardShip/Textures/T_SM_Boat_GuardShip_BaseColor.png", "Characters/Textures/T_SK_Guard_V3_BaseColor.png",
]
ORM_SHIPS = {"Antique": "Boat_Antique", "Casino": "Boat_Casino", "Rich": "Boat_Rich", "Weed": "Boat_Weed", "GuardShip": "GuardShip"}
KEEP = ["srgb", "compression_settings", "lod_group", "max_texture_size", "mip_gen_settings", "never_stream", "lod_bias"]

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
by_name = {}
for a in reg.get_assets_by_path("/Game", recursive=True):
    if str(a.asset_class_path.asset_name) == "Texture2D":
        by_name.setdefault(str(a.asset_name), []).append(str(a.package_name))
lines = []


def import_png(src, dest_dir, name):
    t = unreal.AssetImportTask()
    t.filename = src
    t.destination_path = dest_dir
    t.destination_name = name
    t.replace_existing = True
    t.replace_existing_settings = False
    t.automated = True
    t.save = False
    tools.import_asset_tasks([t])
    return EAL.load_asset(dest_dir + "/" + name)


for rel in SOURCES:
    src = os.path.join(SA, rel)
    name = os.path.splitext(os.path.basename(rel))[0]
    for pkg in by_name.get(name, []):
        old = EAL.load_asset(pkg)
        keep = {k: old.get_editor_property(k) for k in KEEP}
        tex = import_png(src, pkg.rsplit("/", 1)[0], name)
        for k, v in keep.items():
            tex.set_editor_property(k, v)
        EAL.save_asset(pkg, only_if_is_dirty=False)
        lines.append("reimported %s <- %s" % (pkg, rel))
    if not by_name.get(name):
        lines.append("NO ASSET for " + rel)

for ship, folder in ORM_SHIPS.items():
    bc = by_name.get("T_SM_Boat_%s_BaseColor" % ship, [None])[0]
    mat_path = "/Game/Art/Ships/%s/M_SM_Boat_%s_PBR" % (folder, ship)
    mat = EAL.load_asset(mat_path)
    if not bc or not mat:
        lines.append("MISSING %s (texture %s, material %s)" % (ship, bc, mat))
        continue
    orm_name = "T_SM_Boat_%s_ORM" % ship
    orm = import_png(os.path.join(SA, "Ships", folder, "Textures", orm_name + ".png"), bc.rsplit("/", 1)[0], orm_name)
    orm.set_editor_property("srgb", False)
    orm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    orm.set_editor_property("max_texture_size", 2048)
    EAL.save_asset(orm.get_path_name().split(".")[0], only_if_is_dirty=False)
    # the material is built again from nothing (same asset, so meshes keep it): BaseColor, ORM, Normal
    normal = EAL.load_asset(bc.replace("_BaseColor", "_Normal"))
    old_rough = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.delete_all_material_expressions(mat)
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -240)
    n.texture = EAL.load_asset(bc)
    MEL.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
    n.texture = orm
    n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
    MEL.connect_material_property(n, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n, "B", unreal.MaterialProperty.MP_METALLIC)
    if normal:
        n = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 300)
        n.texture = normal
        n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        MEL.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_asset(mat_path, only_if_is_dirty=False)
    lines.append("ORM %s -> %s (roughness was %s; normal %s)" % (
        orm.get_path_name(), mat_path, type(old_rough).__name__, bool(normal)))

out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_01_reimport.txt")
open(out, "w").write("\n".join(lines) + "\n")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
