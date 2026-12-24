"""
G-103: fills DT_CaveOddities from its csv (new: the bought tools as they lie on the ground, columns ToolSlot and SecondMesh).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dropped_tools_g103.py"
"""
import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
LIB = unreal.DataTableFunctionLibrary

table = unreal.load_asset("/Game/Data/DT_CaveOddities")
ok = LIB.fill_data_table_from_csv_file(table, ROOT + "Content/Data/DT_CaveOddities.csv")
unreal.EditorAssetLibrary.save_loaded_asset(table, False)
names = [str(r) for r in LIB.get_data_table_row_names(table)]
for column in ("ToolSlot", "SecondMesh", "Mesh"):
    values = LIB.get_data_table_column_as_string(table, column)
    unreal.log_warning("VV [G103] ok=%s, %d rows, %s: %s" % (ok, len(names), column, [(n, str(v)) for n, v in zip(names, values) if n.startswith("Tool_")]))
