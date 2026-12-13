import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def load_cls(path):
    c = unreal.load_class(None, path)
    if not c:
        raise RuntimeError(f"Failed to load class: {path}")
    return c


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    # 1) Set DefaultGameMode = BP_GM_PrisonIsland_MVP (falls back to GM_PrisonIsland C++ with full HUD & DataTables)
    gm_bp = unreal.EditorAssetLibrary.load_blueprint_class("/Game/Blueprints/Core/BP_GM_PrisonIsland_MVP")
    gm_cls = gm_bp if gm_bp else load_cls("/Script/RocketYard.GM_PrisonIsland")
    world = unreal.EditorLevelLibrary.get_editor_world()
    ws = world.get_world_settings()
    ws.set_editor_property("default_game_mode", gm_cls)
    print(f"[WIRE] WorldSettings.DefaultGameMode = {gm_cls.get_name()}")

    # Clean previously wired K1 gameplay actors + collect landmark positions dynamically
    landmarks = {}
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()
        if lbl.startswith("K1_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            continue
        if isinstance(a, unreal.PlayerStart):
            unreal.EditorLevelLibrary.destroy_actor(a)
            continue
        for key in ("Checkpoint", "XRay", "GuardShip", "BlackMarket", "Boat_Rich", "Boat_Casino", "Boat_Weed", "Boat_Antique", "Sawmill", "Fishing", "Farm_Shed", "Mine"):
            if key.lower() in lbl.lower() and key not in landmarks:
                landmarks[key] = a.get_actor_location()

    def spawn(cls, label, loc, rot=(0.0, 0.0, 0.0), folder="Gameplay/K1"):
        actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
            cls, unreal.Vector(*loc), unreal.Rotator(*rot)
        )
        actor.set_actor_label(label)
        actor.set_folder_path(folder)
        return actor

    # 2) 8 PlayerStarts in Dorm Island Courtyard (1-8 Player Co-op)
    ps_coords = [
        (11900, -16200, 520), (12250, -16200, 520), (12600, -16200, 520), (12950, -16200, 520),
        (11900, -16900, 520), (12250, -16900, 520), (12600, -16900, 520), (12950, -16900, 520),
    ]
    for i, c in enumerate(ps_coords, 1):
        spawn(unreal.PlayerStart, f"PlayerStart_{i:02d}", c, (0.0, 0.0, 180.0), "Gameplay/Spawns")

    # 3) Bridge X-Ray Detector Gate
    det_cls = load_cls("/Script/RocketYard.BridgeDetectorGate")
    xray_loc = landmarks.get("Checkpoint") or landmarks.get("XRay") or unreal.Vector(4200.0, -12200.0, 410.0)
    spawn(det_cls, "K1_BridgeDetectorGate", (xray_loc.x, xray_loc.y, xray_loc.z + 40.0), (0.0, 0.0, 0.0))

    # 4) Daily Quota Dropoff Actor (near X-Ray / East Guard Pier) with visible interactable crate mesh!
    quota_cls = load_cls("/Script/RocketYard.QuotaDropoffActor")
    quota_actor = spawn(quota_cls, "K1_QuotaDropoff_Main", (xray_loc.x - 520.0, xray_loc.y + 420.0, 420.0))
    cube_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    if cube_mesh:
        dm = quota_actor.get_editor_property("dropoff_mesh")
        if dm:
            dm.set_static_mesh(cube_mesh)
            dm.set_relative_scale3d(unreal.Vector(1.4, 1.4, 1.1))
            dm.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)

    # 5) 4 Interactive K2 Blueprint WorkStations (Logging, Farm, Fishing, Mine -> open WBP_WorkMiniGame on [E]!)
    fallback_wn = load_cls("/Script/RocketYard.WorkNodeBase")
    work_spots = [
        ("K1_WorkNode_Logging", "/Game/Blueprints/WorkStations/BP_WoodNode",    (-2400.0, -3200.0, 480.0)),
        ("K1_WorkNode_Farming", "/Game/Blueprints/WorkStations/BP_FarmPlot",    (-6100.0, -10400.0, 420.0)),
        ("K1_WorkNode_Fishing", "/Game/Blueprints/WorkStations/BP_FishingSpot", (-8800.0, -6400.0, 180.0)),
        ("K1_WorkNode_Mining",  "/Game/Blueprints/WorkStations/BP_MineRock",    (-1800.0,    200.0, 540.0)),
    ]
    for lbl, bp_path, loc in work_spots:
        bp_cls = unreal.EditorAssetLibrary.load_blueprint_class(bp_path)
        spawn(bp_cls if bp_cls else fallback_wn, lbl, loc)

    # 6) 4 Night Pirate Boats + Black Market Ship
    pirate_cls = load_cls("/Script/RocketYard.PirateBoatBase")
    boat_spots = [
        ("K1_PirateBoat_Rich",    "Boat_Rich",    (-9800.0, -10200.0, 120.0)),
        ("K1_PirateBoat_Casino",  "Boat_Casino",  (-9600.0,  -4200.0, 120.0)),
        ("K1_PirateBoat_Weed",    "Boat_Weed",    ( 4600.0,  -4600.0, 120.0)),
        ("K1_PirateBoat_Antique", "Boat_Antique", ( 5400.0,  -9200.0, 120.0)),
    ]
    for lbl, lm_key, fallback in boat_spots:
        p = landmarks.get(lm_key)
        loc = (p.x, p.y, 140.0) if p else fallback
        spawn(pirate_cls, lbl, loc)

    bm_cls = load_cls("/Script/RocketYard.BlackMarketShipBase")
    bm_p = landmarks.get("BlackMarket")
    bm_loc = (bm_p.x, bm_p.y, 140.0) if bm_p else (13800.0, -20300.0, 140.0)
    spawn(bm_cls, "K1_BlackMarketShip", bm_loc)

    # 7) Rocket Site Base inside Volcanic Rocket Crater (-1800, +10000, +120)
    rocket_cls = load_cls("/Script/RocketYard.RocketSiteBase")
    spawn(rocket_cls, "K1_RocketSite_VolcanoCrater", (-1800.0, 10000.0, 140.0), (0.0, 0.0, 0.0), "RocketMineSilo")

    # 8) Underwater Volume covering ocean waters
    uw_cls = load_cls("/Script/RocketYard.UnderwaterVolume")
    uw = spawn(uw_cls, "K1_UnderwaterVolume_Ocean", (2000.0, -6000.0, -350.0))
    uw.set_actor_scale3d(unreal.Vector(280.0, 280.0, 12.0))

    # 9) 3 Animated Chubby Guard Patrols (SK_Guard_V2) spawned safely ABOVE ground (Z=660) so gravity lands them cleanly!
    guard_cls = load_cls("/Script/RocketYard.AI_GuardPatrol")
    guard_routes = [
        ("K1_GuardPatrol_Bridge",   (xray_loc.x + 250.0, xray_loc.y, 620.0), [
            unreal.Vector(xray_loc.x + 250.0, xray_loc.y, 520.0),
            unreal.Vector(xray_loc.x + 1800.0, xray_loc.y, 520.0),
            unreal.Vector(xray_loc.x - 800.0, xray_loc.y + 300.0, 520.0),
        ]),
        ("K1_GuardPatrol_DormYard", (12300.0, -15800.0, 680.0), [
            unreal.Vector(11600.0, -15800.0, 580.0),
            unreal.Vector(13000.0, -15800.0, 580.0),
            unreal.Vector(13000.0, -17000.0, 580.0),
            unreal.Vector(11600.0, -17000.0, 580.0),
        ]),
        ("K1_GuardPatrol_MainRoad", (-1800.0, -6800.0, 680.0), [
            unreal.Vector(-1800.0, -8400.0, 560.0),
            unreal.Vector(-1800.0, -3800.0, 560.0),
            unreal.Vector(-4200.0, -6400.0, 560.0),
        ]),
    ]
    for lbl, start_loc, waypoints in guard_routes:
        g = spawn(guard_cls, lbl, start_loc, (0.0, 0.0, 0.0), "Gameplay/Guards")
        g.set_editor_property("patrol_waypoints", waypoints)

    # 10) Force-save PersistentLevel Map_Island_Main.umap
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[WIRE_SAVED] All K1 gameplay actors placed (8 PlayerStarts, Detector, Quota, 4 WorkNodes, 4 PirateBoats, BlackMarket, RocketSite, Underwater, 3 Guards) | SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
