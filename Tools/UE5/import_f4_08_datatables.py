# Imports Content/Data/DT_MineCosts.csv and Content/Data/DT_WorkDrops.csv into /Game/Data/*.uasset
import unreal, os

repo = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
data_dir = os.path.join(repo, "Content", "Data")
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

def create_dt(csv_name, asset_name, struct_path):
    csv_path = os.path.join(data_dir, csv_name)
    row_struct = unreal.load_object(None, struct_path)
    if not row_struct:
        unreal.log_error("Row struct not found: " + struct_path)
        return False
    pkg_path = "/Game/Data/" + asset_name
    dt = unreal.EditorAssetLibrary.load_asset(pkg_path) if unreal.EditorAssetLibrary.does_asset_exist(pkg_path) else None
    if not dt:
        factory = unreal.DataTableFactory()
        factory.struct = row_struct
        dt = asset_tools.create_asset(asset_name, "/Game/Data", unreal.DataTable, factory)
    if not dt:
        unreal.log_error("Could not create DataTable: " + asset_name)
        return False
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, csv_path)
    unreal.EditorAssetLibrary.save_loaded_asset(dt)
    rows = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
    unreal.log("IMPORT_DT %s: ok=%s rows=%d" % (asset_name, ok, len(rows)))
    return bool(ok) and len(rows) > 0

create_dt("DT_MineCosts.csv", "DT_MineCosts", "/Script/RocketYard.MineCostRow")
create_dt("DT_WorkDrops.csv", "DT_WorkDrops", "/Script/RocketYard.WorkDropRow")
