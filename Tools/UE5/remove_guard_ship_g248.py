# G-248: takes the guard ship, its pier, their lanterns and its route off Map_Island_Main and its row out of DT_ShipFits. Run once.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/remove_guard_ship_g248.py" -nullrhi
import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
NAMES, STARTS = ("GuardShip", "BoatRoute_GuardShip", "MapV2_GuardShip_Pier"), ("NightGuide_GuardPier_", "NightGuide_GuardShip_")
unreal.EditorLevelLibrary.load_level(MAP)
for a in unreal.EditorLevelLibrary.get_all_level_actors():
    label = a.get_actor_label()
    if label in NAMES or label.startswith(STARTS):
        unreal.log_warning("VV gone: %s %s" % (label, unreal.EditorLevelLibrary.destroy_actor(a)))
for a in unreal.EditorLevelLibrary.get_all_level_actors():  # what else stands where the pier was
    o, e = a.get_actor_bounds(False)
    if 2200 < o.x < 3700 and -7300 < o.y < -6300 and max(e.x, e.y) < 1500:
        unreal.log_warning("VV still there: %s (%d,%d,%d)" % (a.get_actor_label(), o.x, o.y, o.z))
unreal.log_warning("VV map saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), MAP))
fits = unreal.load_asset("/Game/Data/DT_ShipFits")
unreal.DataTableFunctionLibrary.remove_data_table_row(fits, "GuardShip")
unreal.log_warning("VV rows %s %s" % (unreal.DataTableFunctionLibrary.get_data_table_row_names(fits), unreal.EditorAssetLibrary.save_loaded_asset(fits, False)))
