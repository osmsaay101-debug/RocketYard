"""
Scales all 6 ships/boats in /Game/Maps/Main/Map_Island_Main to realistic character-matched
proportions (~1.80m prisoner height) with clean open-water spacing and natural waterline Z.
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"

# Target (scale_xyz, world_location_xyz) per boat actor label
BOAT_UPDATES = {
    "Dorm_Boat_Casino_CoveN":            ((2.15, 2.15, 2.15), (16750.0, -13850.0, 30.0)),
    "Dorm_Boat_Rich_Docked":             ((1.95, 1.95, 1.95), (16620.0, -15750.0, 30.0)),
    "Dorm_Boat_Antique_CoveNE":          ((1.85, 1.85, 1.85), (18250.0, -12950.0, 30.0)),
    "Dorm_Boat_Weed_CoveSE":             ((1.65, 1.65, 1.65), (17950.0, -16950.0, 32.0)),
    "Dorm_Boat_BlackMarket":             ((1.45, 1.45, 1.45), (13750.0, -20450.0, 28.0)),
    "Dorm_Boat_BlackMarket_LanternLight":((1.00, 1.00, 1.00), (13620.0, -20300.0, 470.0)),
    "Main_Boat_GuardShip":               ((1.25, 1.25, 1.25), (5650.0,  -6800.0,  24.0)),
}


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    updated = 0
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl in BOAT_UPDATES:
            sc, loc = BOAT_UPDATES[lbl]
            a.set_actor_scale3d(unreal.Vector(sc[0], sc[1], sc[2]))
            a.set_actor_location(unreal.Vector(loc[0], loc[1], loc[2]), False, False)
            updated += 1
            orig, ext = a.get_actor_bounds(False)
            unreal.log(f"[BOAT_SCALED] {lbl} -> scale={sc[0]:.2f}x size=({ext.x*2/100:.1f}m x {ext.y*2/100:.1f}m x {ext.z*2/100:.1f}m)")

    unreal.EditorLevelLibrary.save_current_level()
    unreal.log(f"[BOATS_SAVED_OK] updated={updated}")


if __name__ == "__main__":
    run()
