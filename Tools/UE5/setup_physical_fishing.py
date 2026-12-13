"""Import fishing SFX and remove the old popup K1_WorkNode_Fishing station from Map_Island_Main."""

import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
AUDIO_DIR = os.path.join(unreal.Paths.project_content_dir(), "Audio", "Environment")
AUDIO_UE = "/Game/Audio/Environment"
SFX_NAMES = ("SFX_Fish_Splash", "SFX_Fish_Bite", "SFX_Fish_Catch")


def import_fishing_sfx():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for name in SFX_NAMES:
        p = os.path.join(AUDIO_DIR, f"{name}.wav")
        if os.path.exists(p):
            t = unreal.AssetImportTask()
            t.filename = p
            t.destination_path = AUDIO_UE
            t.destination_name = name
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)
    for name in SFX_NAMES:
        sw = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/{name}")
        if sw:
            sw.set_editor_property("looping", False)
            unreal.EditorAssetLibrary.save_asset(sw.get_path_name(), only_if_is_dirty=False)
    print(f"[FISHING_SFX] Imported {len(SFX_NAMES)} fishing sound effects!")


def run():
    import_fishing_sfx()

    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()
        if lbl == "K1_WorkNode_Fishing" or "WorkNode_Fishing" in lbl:
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
            print(f"[FISHING] Removed old popup fishing node: {lbl}")

    ok1 = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    ok2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[FISHING_DONE] removed_nodes={removed} saved=({ok1},{ok2})")


if __name__ == "__main__":
    run()
