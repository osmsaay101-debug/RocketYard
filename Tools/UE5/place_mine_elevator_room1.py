"""Place AMineElevator (Concept A suspended cage + spinning pulley + stretching cable)
and AVoxelMineGrid (9X x 9X x X, 3 underground layers, timber shoring & cave-in physics)
into Room 1 of Map_Island_Main, AND swap Ocean_Water to SM_Ocean_WithMineCutout so
ZERO ocean water appears inside the underground mine!
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    # 1) Swap Ocean_Water mesh to SM_Ocean_WithMineCutout (preserves exact ocean material, removes water under volcano mine!)
    ocean_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/MineElevator/SM_Ocean_WithMineCutout")
    if ocean_sm:
        for a in actor_sys.get_all_level_actors():
            if a.get_actor_label() == "Ocean_Water":
                smc = a.get_component_by_class(unreal.StaticMeshComponent)
                if smc:
                    old_mat = smc.get_material(0)
                    a.modify()
                    smc.modify()
                    smc.set_static_mesh(ocean_sm)
                    if old_mat:
                        smc.set_material(0, old_mat)
                    smc.set_collision_profile_name("NoCollision")
                    a.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
                    print(f"[OCEAN_FIXED] Ocean_Water swapped to SM_Ocean_WithMineCutout (mat={old_mat.get_name() if old_mat else None}, dry cutout under mine!)")
                break

    # 2) Clean up previous elevator / shaft / rock / old popup mining node / layer lights
    removed = 0
    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("K1_MineElevator_", "K1_MineShaftModule_", "K1_MineShaftRock_", "K1_VoxelMineGrid_", "K1_MineLayerLight_")) or lbl == "K1_WorkNode_Mining":
            actor_sys.destroy_actor(a)
            removed += 1
    if removed:
        print(f"[MINE_PLACE] Removed {removed} previous elevator/mine/popup actors")

    elev_cls = unreal.load_class(None, "/Script/RocketYard.MineElevator")
    grid_cls = unreal.load_class(None, "/Script/RocketYard.VoxelMineGrid")
    if not elev_cls or not grid_cls:
        raise RuntimeError(f"Failed to load C++ classes: elev={elev_cls}, grid={grid_cls}")

    # Room 1 (Hall) center: (-1800, 3700, 260); Yaw = -90 so elevator open front faces -Y (Room 1 entry!)
    mine_loc = unreal.Vector(-1800.0, 3700.0, 260.0)
    mine_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0)

    elev = actor_sys.spawn_actor_from_class(elev_cls, mine_loc, mine_rot)
    elev.set_actor_label("K1_MineElevator_Main")
    elev.set_folder_path("WorkZones/Mine/Elevator")
    elev.set_editor_property("floor_spacing_cm", 520.0)
    elev.set_editor_property("max_unlocked_floor", 3)
    elev.set_editor_property("dug_depth_cm", 1560.0)

    grid = actor_sys.spawn_actor_from_class(grid_cls, mine_loc, unreal.Rotator(0.0, 0.0, 0.0))
    grid.set_actor_label("K1_VoxelMineGrid_Main")
    grid.set_folder_path("WorkZones/Mine/VoxelGrid")
    grid.set_editor_property("block_size_cm", 260.0)
    grid.set_editor_property("start_empty_hollow", True)
    grid.set_editor_property("linked_elevator", elev)

    elev.set_editor_property("linked_voxel_mine", grid)

    # Warm mine work lights inside each of the 3 empty 9x9xX underground layers so they are clearly visible!
    for idx, lz in enumerate((260.0 - 390.0, 260.0 - 910.0, 260.0 - 1430.0), start=1):
        for tag, ox, oy in (("C", 0.0, 0.0), ("E", 650.0, 0.0), ("W", -650.0, 0.0), ("N", 0.0, 650.0), ("S", 0.0, -650.0)):
            lt = actor_sys.spawn_actor_from_class(unreal.PointLight, unreal.Vector(-1800.0 + ox, 3700.0 + oy, lz + 60.0), unreal.Rotator(0.0, 0.0, 0.0))
            lt.set_actor_label(f"K1_MineLayerLight_L{idx}_{tag}")
            lt.set_folder_path("WorkZones/Mine/Lights")
            plc = lt.point_light_component
            plc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
            plc.set_editor_property("intensity", 600.0 if tag == "C" else 380.0)
            plc.set_editor_property("attenuation_radius", 1400.0)
            plc.set_editor_property("cast_shadows", False)
            plc.set_editor_property("light_color", unreal.Color(r=255, g=200, b=125, a=255))

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[VOXEL_MINE_PLACED] Concept A Elevator + 3 Empty 9x9xX Layers + Lights + Dry Ocean Cutout saved! SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
