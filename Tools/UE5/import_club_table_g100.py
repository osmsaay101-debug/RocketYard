"""G-100: Content/Data/DT_ClubDrinks.csv -> /Game/Data/DT_ClubDrinks (after import_club_g100.py: the rows point at its meshes).

UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_club_table_g100.py" -unattended -nosplash -nullrhi
"""
import unreal

EAL = unreal.EditorAssetLibrary
LIB = unreal.DataTableFunctionLibrary
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
PATH = "/Game/Data/DT_ClubDrinks"

table = unreal.load_asset(PATH) if EAL.does_asset_exist(PATH) else None
if not table:
    f = unreal.DataTableFactory()
    f.struct = unreal.load_object(None, "/Script/RocketYard.RYClubDrinkRow")
    table = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_ClubDrinks", "/Game/Data", unreal.DataTable, f)
ok = LIB.fill_data_table_from_csv_file(table, ROOT + "Content/Data/DT_ClubDrinks.csv")
EAL.save_loaded_asset(table, False)
names = [str(n) for n in LIB.get_data_table_row_names(table)]
unreal.log_warning("G100 DT_ClubDrinks ok=%s rows %s" % (ok, names))
for column in ("DisplayName", "Price", "Mesh", "Liquid", "GripHeight"):
    unreal.log_warning("G100 %s %s" % (column, [str(v) for v in LIB.get_data_table_column_as_string(table, column)]))
