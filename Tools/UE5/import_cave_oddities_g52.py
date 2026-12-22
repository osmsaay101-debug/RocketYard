"""G-52: creates/updates DT_CaveOddities (the absurd finds) from Content/Data/DT_CaveOddities.csv.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_oddities_g52.py"
"""
import os
import unreal

NAME = "DT_CaveOddities"
CSV = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data", NAME + ".csv")
path = "/Game/Data/" + NAME
table = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
if not table:
    factory = unreal.DataTableFactory()
    factory.struct = unreal.load_object(None, "/Script/RocketYard.CaveOddityRow")
    table = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, "/Game/Data", unreal.DataTable, factory)
lib = unreal.DataTableFunctionLibrary
ok = lib.fill_data_table_from_csv_file(table, CSV)
unreal.EditorAssetLibrary.save_loaded_asset(table, False)
unreal.log_warning("VV %s ok=%s" % (NAME, ok))
columns = ("Kind", "Value", "Size", "Pace", "HoldOffset", "Range", "Force", "Mesh")
values = [lib.get_data_table_column_as_string(table, c) for c in columns]
for i, row in enumerate(lib.get_data_table_row_names(table)):
    # The model's own size beside the body's, as soon as the model is there
    mesh_path = str(values[-1][i]).strip("'\"").split(".")[0]
    size = "-"
    if unreal.EditorAssetLibrary.does_asset_exist(mesh_path):
        box = unreal.load_asset(mesh_path).get_bounding_box()
        size = "%s .. %s" % (box.min.to_tuple(), box.max.to_tuple())
    unreal.log_warning("VV %s %s model %s" % (row, [str(v[i]) for v in values], size))
