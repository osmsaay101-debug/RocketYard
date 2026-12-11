"""Place AMineElevator (Concept A suspended cage + spinning pulley + stretching cable)
and modular 1-floor AMineShaftFloorModule (12 separate buildable wooden pieces)
into Room 1 of the Volcano Mine on Map_Island_Main.
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    # Remove any previous K1_MineElevator / K1_MineShaftModule / K1_MineShaftRock actors
    removed = 0
    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("K1_MineElevator_", "K1_MineShaftModule_", "K1_MineShaftRock_")):
            actor_sys.destroy_actor(a)
            removed += 1
    if removed:
        print(f"[MINE_PLACE] Removed {removed} previous elevator/shaft/rock actors")

    elev_cls = unreal.load_class(None, "/Script/RocketYard.MineElevator")
    shaft_cls = unreal.load_class(None, "/Script/RocketYard.MineShaftFloorModule")
    rock_cls = unreal.load_class(None, "/Script/RocketYard.MineShaftRockLayer")
    if not elev_cls or not shaft_cls or not rock_cls:
        raise RuntimeError(f"Failed to load C++ classes: elev={elev_cls}, shaft={shaft_cls}, rock={rock_cls}")

    # Room 1 (Hall) center is along X = -1800, Y = +2500..+4900, Z = +260
    # Yaw = -90 so the elevator's +X open front faces -Y (straight toward players entering Room 1!)
    elev_loc = unreal.Vector(-1800.0, 3700.0, 260.0)
    elev_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0)

    elev = actor_sys.spawn_actor_from_class(elev_cls, elev_loc, elev_rot)
    elev.set_actor_label("K1_MineElevator_Main")
    elev.set_folder_path("WorkZones/Mine/Elevator")
    elev.set_editor_property("max_unlocked_floor", 1)  # Floor 1 ready to test ride immediately; Floor 2 unlocks via shaft build!
    elev.set_editor_property("floor_spacing_cm", 500.0)

    # Floor 1 Wooden Shaft Module (right around Room 1 / Floor 0-1 shaft, 12 separate attachable timber pieces!)
    mod1 = actor_sys.spawn_actor_from_class(shaft_cls, elev_loc, elev_rot)
    mod1.set_actor_label("K1_MineShaftModule_Floor1")
    mod1.set_folder_path("WorkZones/Mine/Elevator")
    mod1.set_editor_property("floor_index", 1)
    mod1.set_editor_property("built_piece_count", 0)
    mod1.set_editor_property("linked_elevator", elev)

    # Floor 2 Wooden Shaft Module directly beneath Floor 1 (-500cm) showing the modular stackable design
    mod2 = actor_sys.spawn_actor_from_class(shaft_cls, unreal.Vector(-1800.0, 3700.0, 260.0 - 500.0), elev_rot)
    mod2.set_actor_label("K1_MineShaftModule_Floor2")
    mod2.set_folder_path("WorkZones/Mine/Elevator")
    mod2.set_editor_property("floor_index", 2)
    mod2.set_editor_property("built_piece_count", 0)
    mod2.set_editor_property("linked_elevator", elev)

    # 8 stacked diggable rock layers directly beneath the elevator's exact 259x259cm footprint (10.0m total diggable depth!)
    slab_h = 125.0
    for idx in range(8):
        rz = 260.0 - (idx * slab_h)
        rock = actor_sys.spawn_actor_from_class(rock_cls, unreal.Vector(-1800.0, 3700.0, rz), elev_rot)
        rock.set_actor_label(f"K1_MineShaftRock_L{idx + 1:02d}")
        rock.set_folder_path("WorkZones/Mine/ShaftRock")
        rock.set_editor_property("layer_index", idx)
        rock.set_editor_property("slab_thickness_cm", slab_h)
        rock.set_editor_property("linked_elevator", elev)

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[MINE_ELEVATOR_PLACED] Elevator + 2 Modular Shaft Modules + 8 Exact-Width Diggable Rock Layers placed at (-1800, 3700, 260) | SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
