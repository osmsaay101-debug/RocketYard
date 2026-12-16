# F7-02 - re-imports the tiling textures cleaned by Tools/Blender/f7_02_flatten_tiling.py into the /Game textures of the
# same name; each texture's settings (sRGB, compression, group, size, mips, streaming, address) are put back after.
# UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<abs>/Tools/UE5/f7_02_reimport_tiling.py" -unattended -nullrhi
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SA = os.path.join(ROOT, "SourceArt", "Art")
SOURCES = [
    "DormIsland/Textures/T_Dorm_CorrugatedOrg_BC.png", "DormIsland/Textures/T_Dorm_CorrugatedTeal_BC.png",
    "DormIsland/Textures/T_Dorm_CorrugatedYellow_BC.png", "DormIsland/Textures/T_Dorm_RustyIron_BC.png",
    "DormIsland/Textures/T_Dorm_DirtySteel_BC.png", "CaveProps/Textures/T_Cave_DirtySteel_BaseColor.png",
    "CaveProps/Textures/T_Cave_GasTank_BaseColor.png", "CaveProps/Textures/T_Cave_OilCan_BaseColor.png",
    "CaveProps/Textures/T_Cave_RedMetal_BaseColor.png", "CaveProps/Textures/T_Cave_TealMetal_BaseColor.png",
    "CaveProps/Textures/T_Cave_Gold_BaseColor.png", "CaveProps/Textures/T_Cave_IronOre_BaseColor.png",
    "WorkZones/Textures/T_Work_RedBarnWood_BC.png", "DormIsland/Textures/T_Dorm_ConcretePeeling_BC.png",
    "DormIsland/Textures/T_Dorm_EnamelSink_BC.png", "DormIsland/Textures/T_Dorm_Galvanized_BC.png",
    "DormIsland/Textures/T_Dorm_Mattress_BC.png", "DormIsland/Textures/T_Nature_Bark_BC.png",
]
KEEP = ["srgb", "compression_settings", "lod_group", "max_texture_size", "mip_gen_settings", "never_stream", "lod_bias",
        "address_x", "address_y"]
EAL = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
by_name = {}
for a in reg.get_assets_by_path("/Game", recursive=True):
    if str(a.asset_class_path.asset_name) == "Texture2D":
        by_name.setdefault(str(a.asset_name), []).append(str(a.package_name))
lines = []
for rel in SOURCES:
    name = os.path.splitext(os.path.basename(rel))[0]
    pkgs = by_name.get(name, [])
    if not pkgs:
        lines.append("NO ASSET for " + rel)
    for pkg in pkgs:
        old = EAL.load_asset(pkg)
        keep = {k: old.get_editor_property(k) for k in KEEP}
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SA, rel)
        t.destination_path = pkg.rsplit("/", 1)[0]
        t.destination_name = name
        t.replace_existing = True
        t.replace_existing_settings = False
        t.automated = True
        t.save = False
        tools.import_asset_tasks([t])
        tex = EAL.load_asset(pkg)
        for k, v in keep.items():
            tex.set_editor_property(k, v)
        EAL.save_asset(pkg, only_if_is_dirty=False)
        lines.append("reimported %s <- %s" % (pkg, rel))
open(os.path.join(ROOT, "Saved", "AssetAudit", "f7_02_reimport.txt"), "w").write("\n".join(lines) + "\n")
