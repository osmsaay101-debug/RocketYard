"""
Rocket Yard - Wire AIslandAtmosphereController + Watchtower Searchlights + NightGlowLight Tags into Map_Island_Main.umap
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    actors = list(unreal.EditorLevelLibrary.get_all_level_actors())

    # 1) Clean previous controller / searchlights for idempotency
    for a in actors:
        lbl = a.get_actor_label()
        if lbl in ("MapV2_AtmosphereController", "MapV2_Searchlight_Hub", "MapV2_Searchlight_Logging"):
            unreal.EditorLevelLibrary.destroy_actor(a)

    actors = list(unreal.EditorLevelLibrary.get_all_level_actors())

    # 2) Ensure SunLight & SkyLight are Movable for smooth dynamic 12m/8m transitions!
    sun_actor = None
    sky_actor = None
    fog_actor = None
    wt_hub_pos = None
    wt_log_pos = None
    tagged_night_lights = 0

    for a in actors:
        cls = a.get_class().get_name()
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())

        if cls == "DirectionalLight":
            sun_actor = a
            a.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        elif cls == "SkyLight":
            sky_actor = a
            a.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        elif cls == "ExponentialHeightFog" and lbl == "HeightFog":
            fog_actor = a
        elif lbl == "MapV2_Watchtower_Hub":
            wt_hub_pos = a.get_actor_location()
        elif lbl == "MapV2_Watchtower_Logging":
            wt_log_pos = a.get_actor_location()
        elif cls == "PointLight":
            # Tag outdoor lights (Dorm, NightBoats, WorkZones, Mine Exterior) as NightGlowLight
            # Keep underground interior cave & RocketSilo lights always ON!
            if fld in ("DormIsland", "DormIsland/NightBoats", "DormIsland/Security", "WorkZones/Farm", "WorkZones/Logging", "WorkZones/Fishing") \
               or lbl.startswith(("VolcanoMine_Light_Ext", "Dorm_")):
                a.point_light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
                tags = list(a.tags)
                if unreal.Name("NightGlowLight") not in tags:
                    tags.append(unreal.Name("NightGlowLight"))
                    a.tags = tags
                tagged_night_lights += 1

    print(f"[ATMO] Tagged {tagged_night_lights} outdoor PointLights as 'NightGlowLight' (Movable)")

    # 3) Spawn 2 Sweeping Watchtower Searchlights (SpotLights mounted at Z + 800cm on each Watchtower!)
    def spawn_searchlight(lbl, base_pos, base_yaw):
        if not base_pos:
            return None
        sl = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.SpotLight,
            unreal.Vector(base_pos.x, base_pos.y, base_pos.z + 805.0),
            unreal.Rotator(roll=0.0, pitch=-24.0, yaw=base_yaw),
        )
        sl.set_actor_label(lbl)
        sl.set_folder_path("MainIsland/Atmosphere")
        sl.tags = [unreal.Name("WatchtowerSearchlight")]
        c = sl.spot_light_component
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_editor_property("intensity", 18000.0)
        c.set_editor_property("attenuation_radius", 4800.0)
        c.set_editor_property("inner_cone_angle", 12.0)
        c.set_editor_property("outer_cone_angle", 26.0)
        c.set_editor_property("light_color", unreal.Color(r=255, g=244, b=212, a=255))
        c.set_visibility(False)  # Off during bright daytime, turns ON & sweeps at Sunset/Night!
        print(f"[ATMO] Mounted {lbl} at ({base_pos.x:.0f}, {base_pos.y:.0f}, {base_pos.z+805:.0f}) yaw={base_yaw}")
        return sl

    spawn_searchlight("MapV2_Searchlight_Hub",     wt_hub_pos, -40.0)
    spawn_searchlight("MapV2_Searchlight_Logging", wt_log_pos,  30.0)

    # 4) Spawn AIslandAtmosphereController & wire references
    ctrl_cls = unreal.load_class(None, "/Script/RocketYard.IslandAtmosphereController")
    if not ctrl_cls:
        raise RuntimeError("Failed to load /Script/RocketYard.IslandAtmosphereController!")

    ctrl = unreal.EditorLevelLibrary.spawn_actor_from_class(
        ctrl_cls, unreal.Vector(0.0, 0.0, 1200.0), unreal.Rotator(0.0, 0.0, 0.0)
    )
    ctrl.set_actor_label("MapV2_AtmosphereController")
    ctrl.set_folder_path("MainIsland/Atmosphere")
    if sun_actor:
        ctrl.set_editor_property("sun_light", sun_actor)
    if sky_actor:
        ctrl.set_editor_property("sky_light", sky_actor)
    if fog_actor:
        ctrl.set_editor_property("height_fog", fog_actor)
    print("[ATMO] Spawned & wired MapV2_AtmosphereController (AutoRuntime 12m/8m sync + live Editor PreviewPreset!)")

    # 5) Force-save PersistentLevel Map_Island_Main.umap
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[ATMO SAVED] Map_Island_Main.umap SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
