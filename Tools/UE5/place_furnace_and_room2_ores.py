"""Place Cave Room 1 Stone Smelting Furnace (with natural rock chimney) in the corner next to
the Mine Elevator, AND place 6 daily-respawning Rust-style Iron Ore Nodes in Cave Room 2!
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sys.load_level(MAP_PATH)

    # Clean previous furnace / iron ore nodes if re-running
    for a in list(actor_sys.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("K1_MineFurnace_", "K1_Room2_IronOre_")):
            actor_sys.destroy_actor(a)

    furnace_cls = unreal.load_class(None, "/Script/RocketYard.SmeltingFurnace")
    ore_cls = unreal.load_class(None, "/Script/RocketYard.MineOreNode")
    if not furnace_cls or not ore_cls:
        raise RuntimeError(f"Missing C++ classes: furnace={furnace_cls}, ore={ore_cls}")

    # 1) Place Stone Furnace + Natural Chimney in Room 1 corner right beside Mine Elevator (-1800, 3700, 260)
    furnace_loc = unreal.Vector(-1360.0, 4080.0, 260.0)
    furnace_rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=-135.0)
    furnace = actor_sys.spawn_actor_from_class(furnace_cls, furnace_loc, furnace_rot)
    furnace.set_actor_label("K1_MineFurnace_Room1")
    furnace.set_folder_path("WorkZones/Mine/Smelting")
    unreal.log(f"[FURNACE_PLACED] K1_MineFurnace_Room1 at ({furnace_loc.x}, {furnace_loc.y}, {furnace_loc.z})")

    # 2) Find Room 2 (Deep Chamber) floor anchor in Map_Island_Main or Map_Cave_Interior
    # Room 1 is around (-1800, 3700, 260); Room 2 extends North along +Y (~6100..7700, Z~120..260).
    # Scan existing Room 2 actors (Cave_ or VolcanoMine_) to snap Z cleanly onto Room 2 floor!
    room2_z = 120.0
    room2_center_x = -1800.0
    room2_center_y = 6900.0
    for a in actor_sys.get_all_level_actors():
        lbl = a.get_actor_label()
        p = a.get_actor_location()
        if ("Room2" in lbl or "Deep" in lbl or "SecretCrates" in lbl) and p.y > 5500.0 and p.y < 8500.0:
            room2_z = p.z
            unreal.log(f"[ROOM2_ANCHOR] Found {lbl} at ({p.x:.0f}, {p.y:.0f}, {p.z:.0f}) -> using Z={room2_z:.0f}")
            break

    # Spawn 6 Rust-style Iron Ore Nodes distributed naturally around Room 2!
    ore_spots = [
        (room2_center_x - 360.0, room2_center_y - 420.0,  20.0),
        (room2_center_x + 340.0, room2_center_y - 260.0, 115.0),
        (room2_center_x - 420.0, room2_center_y + 120.0, -55.0),
        (room2_center_x + 380.0, room2_center_y + 240.0, 160.0),
        (room2_center_x - 180.0, room2_center_y + 580.0,  75.0),
        (room2_center_x + 220.0, room2_center_y + 620.0, -130.0),
    ]

    for idx, (ox, oy, oyaw) in enumerate(ore_spots, start=1):
        node = actor_sys.spawn_actor_from_class(
            ore_cls,
            unreal.Vector(ox, oy, room2_z),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=oyaw),
        )
        node.set_actor_label(f"K1_Room2_IronOre_{idx:02d}")
        node.set_folder_path("WorkZones/Mine/Room2IronOres")
        node.set_editor_property("ore_item_id", unreal.Name("IronOre"))
        node.set_editor_property("drop_quantity", 2)
        node.set_editor_property("max_hits", 5)

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    unreal.log(f"[SMELT_MAP_OK] Placed Furnace + 6 Room 2 Iron Ore Nodes! SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
