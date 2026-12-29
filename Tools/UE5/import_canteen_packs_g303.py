"""
G-303: invented names on the cigarette packs. Only what a player sees changed: the picture on the goods, the picture in the bag, the names in the table.
The rows of DT_Canteen and the meshes keep their first names, since save games and placed things know them:
Samsun = "Paslı Kürek", Maltepe = "Topal Martı", RoketGold = "Yamuk Roket", Mentol = "Zindan Mentol".

  /Game/Art/DormIsland/Canteen/T_CanteenGoods_BC   build_dorm_canteen_g115.py -- art goods  (the models and the other two textures come out as before)
  /Game/UI/Theme/IronBrass/T_Icon_IB_Cigarette     build_smoking_g126.py -- icon
  /Game/Data/DT_Canteen                            Content/Data/DT_Canteen.csv

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_canteen_packs_g303.py"
"""
import os

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
KEEP = ("srgb", "compression_settings", "lod_group", "mip_gen_settings", "max_texture_size", "address_x", "address_y", "filter", "never_stream")


def say(m):
    unreal.log_warning("VV [G303] " + m)


for src, dest in (("SourceArt/Art/DormIsland/Canteen/Textures/T_CanteenGoods_BC.png", "/Game/Art/DormIsland/Canteen"), ("SourceArt/UI/Theme/IronBrass/T_Icon_IB_Cigarette.png", "/Game/UI/Theme/IronBrass")):
    name = os.path.splitext(os.path.basename(src))[0]
    was = {k: unreal.load_asset(dest + "/" + name).get_editor_property(k) for k in KEEP}
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = ROOT + src, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    assert a and t.get_editor_property("imported_object_paths"), name
    for k, v in was.items():
        if a.get_editor_property(k) != v:
            a.set_editor_property(k, v)
    say("%s %dx%d saved=%s" % (name, a.blueprint_get_size_x(), a.blueprint_get_size_y(), EAL.save_loaded_asset(a, False)))

dt = unreal.load_asset("/Game/Data/DT_Canteen")
ok = F.fill_data_table_from_csv_file(dt, ROOT + "Content/Data/DT_Canteen.csv")
say("DT_Canteen ok=%s saved=%s" % (ok, EAL.save_loaded_asset(dt, False)))
for c in ("DisplayName", "Price", "Kind"):
    say("  %s: %s" % (c, list(zip([str(r) for r in F.get_data_table_row_names(dt)], F.get_data_table_column_as_string(dt, c)))))
