"""G-52: imports the tables of the diggable mine (Content/Data/*.csv).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_cave_tables_g52.py"
"""
import os
import unreal

DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data")
tools = unreal.AssetToolsHelpers.get_asset_tools()
for name, struct in (("DT_DailyCave", "DailyCaveRow"), ("DT_CaveDays", "CaveDayRow"), ("DT_CaveLuck", "CaveLuckRow"), ("DT_CaveTeam", "CaveTeamRow")):
    path = "/Game/Data/" + name
    dt = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if not dt:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard." + struct)
        dt = tools.create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    unreal.EditorAssetLibrary.save_loaded_asset(dt, False)
    unreal.log_warning("VV %s ok=%s rows=%s" % (name, ok, [str(r) for r in unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)]))
