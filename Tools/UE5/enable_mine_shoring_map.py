import unreal

MAP_PATH = "/Game/Maps/L_Island_Main"

def main():
    world = unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    if not world:
        unreal.log_error(f"[MINE_SHORING] Failed to load map: {MAP_PATH}")
        return

    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = actor_sub.get_all_level_actors()

    mine_grid = None
    elevator = None
    for a in actors:
        cls_name = a.get_class().get_name()
        if cls_name == "VoxelMineGrid":
            mine_grid = a
        elif cls_name == "MineElevator":
            elevator = a

    if not mine_grid:
        unreal.log_error("[MINE_SHORING] VoxelMineGrid actor not found in map!")
        return

    mine_grid.set_editor_property("start_empty_hollow", False)
    mine_grid.set_editor_property("require_wood_for_support", True)
    if elevator:
        mine_grid.set_editor_property("linked_elevator", elevator)
        elevator.set_editor_property("linked_voxel_mine", mine_grid)
        elevator.set_editor_property("dug_depth_cm", 0.0)
        unreal.log(f"[MINE_SHORING] Synced MineElevator ({elevator.get_name()}) dug_depth_cm=0.0")

    unreal.EditorLevelLibrary.save_current_level()
    unreal.log(f"[MINE_SHORING_OK] Enabled diggable blocks + timber shoring + cave-in on {mine_grid.get_name()} and saved {MAP_PATH}!")

if __name__ == "__main__":
    main()
