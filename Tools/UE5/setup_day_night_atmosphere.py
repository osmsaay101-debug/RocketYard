"""
Rocket Yard - Full Celestial Day/Night Atmosphere Setup in Map_Island_Main.umap:
- Builds Unlit Emissive materials: M_Sky_Sun, M_Sky_Moon, M_Sky_Stars
- Imports SM_Sky_StarDome (420 glowing stars)
- Spawns MoonLight (DirectionalLight w/ AtmosphereSunLight=False so SkyAtmosphere goes TRUE DARK NIGHT!)
- Spawns visible orbiting CelestialSun, CelestialMoon & NightStarDome
- Mounts 2 sweeping Watchtower Searchlights & tags 23 outdoor PointLights as NightGlowLight
- Wires all 7 references into MapV2_AtmosphereController & force-saves Map_Island_Main.umap!
"""

import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SKY_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\MapOverhaul\Sky")
SKY_UE   = "/Game/Art/MapOverhaul/Sky"


def make_emissive_mat(asset_tools, mat_factory, mel, name, rgb, two_sided=False):
    full = f"{SKY_UE}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)
    m = asset_tools.create_asset(name, SKY_UE, unreal.Material, mat_factory)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    if two_sided:
        m.set_editor_property("two_sided", True)
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    c.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    return m


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    # 1) Create emissive Sun, Moon & Star materials + import StarDome FBX
    m_sun   = make_emissive_mat(asset_tools, mat_factory, mel, "M_Sky_Sun",   (16.0, 11.0, 4.5), False)
    m_moon  = make_emissive_mat(asset_tools, mat_factory, mel, "M_Sky_Moon",  (3.6,  4.0,  4.8), False)
    m_stars = make_emissive_mat(asset_tools, mat_factory, mel, "M_Sky_Stars", (3.2,  3.6,  4.6), True)

    t = unreal.AssetImportTask()
    t.filename = os.path.join(SKY_DISK, "SM_Sky_StarDome.fbx")
    t.destination_path = SKY_UE
    t.destination_name = "SM_Sky_StarDome"
    t.replace_existing = True
    t.automated = True
    t.save = False
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    t.options = opts
    asset_tools.import_asset_tasks([t])

    star_sm = unreal.EditorAssetLibrary.load_asset(f"{SKY_UE}/SM_Sky_StarDome")
    if star_sm:
        star_sm.set_material(0, m_stars)
    unreal.EditorAssetLibrary.save_directory(SKY_UE, only_if_is_dirty=False, recursive=True)

    # 2) Open Map_Island_Main & clean previous atmosphere actors
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    clean_names = {
        "MapV2_AtmosphereController", "MapV2_Searchlight_Hub", "MapV2_Searchlight_Logging",
        "MapV2_MoonLight", "MapV2_CelestialSun", "MapV2_CelestialMoon", "MapV2_NightStarDome",
    }
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if a.get_actor_label() in clean_names:
            unreal.EditorLevelLibrary.destroy_actor(a)

    actors = list(unreal.EditorLevelLibrary.get_all_level_actors())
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

        if cls == "DirectionalLight" and lbl == "SunLight":
            sun_actor = a
            a.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            a.light_component.set_editor_property("atmosphere_sun_light", True)
        elif cls == "SkyLight" and lbl == "SkyLight":
            sky_actor = a
            a.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        elif cls == "ExponentialHeightFog" and lbl == "HeightFog":
            fog_actor = a
        elif lbl == "MapV2_Watchtower_Hub":
            wt_hub_pos = a.get_actor_location()
        elif lbl == "MapV2_Watchtower_Logging":
            wt_log_pos = a.get_actor_location()
        elif cls == "PointLight":
            if fld in ("DormIsland", "DormIsland/NightBoats", "DormIsland/Security", "WorkZones/Farm", "WorkZones/Logging", "WorkZones/Fishing") \
               or lbl.startswith(("VolcanoMine_Light_Ext", "Dorm_")):
                a.point_light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
                tags = list(a.tags)
                if unreal.Name("NightGlowLight") not in tags:
                    tags.append(unreal.Name("NightGlowLight"))
                    a.tags = tags
                tagged_night_lights += 1

    # 3) Spawn separate MoonLight (AtmosphereSunLight=False so SkyAtmosphere turns TRUE DARK NIGHT!)
    moon_light = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0.0, 0.0, 2200.0), unreal.Rotator(0.0, -44.0, 130.0)
    )
    moon_light.set_actor_label("MapV2_MoonLight")
    moon_light.set_folder_path("MainIsland/Atmosphere")
    moon_light.tags = [unreal.Name("MoonLight")]
    mlc = moon_light.light_component
    mlc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    mlc.set_editor_property("atmosphere_sun_light", False)
    mlc.set_editor_property("intensity", 0.0)
    mlc.set_editor_property("light_color", unreal.Color(r=122, g=174, b=255, a=255))
    mlc.set_visibility(False)

    # 4) Spawn visible Celestial Sun, Celestial Moon & 420-Star Dome!
    sphere_sm = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Sphere")

    def spawn_celestial(sm, mat, lbl, loc, scale, visible):
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(0.0, 0.0, 0.0)
        )
        a.set_actor_label(lbl)
        a.set_folder_path("MainIsland/Atmosphere")
        a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        smc = a.static_mesh_component
        smc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        if mat:
            smc.set_material(0, mat)
        smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        smc.set_editor_property("cast_shadow", False)
        smc.set_visibility(visible)
        a.set_actor_hidden_in_game(not visible)
        return a

    cel_sun   = spawn_celestial(sphere_sm, m_sun,   "MapV2_CelestialSun",  (18000, -24000, 26000), 34.0, True)
    cel_moon  = spawn_celestial(sphere_sm, m_moon,  "MapV2_CelestialMoon", (-18000, 18000, 22000), 26.0, False)
    star_dome = spawn_celestial(star_sm,   m_stars, "MapV2_NightStarDome", (0, -4000, 200),         1.0, False)

    # 5) Mount 2 Sweeping Watchtower Searchlights
    def spawn_searchlight(lbl, base_pos, base_yaw):
        if not base_pos:
            return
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
        c.set_editor_property("intensity", 24000.0)
        c.set_editor_property("attenuation_radius", 5200.0)
        c.set_editor_property("inner_cone_angle", 12.0)
        c.set_editor_property("outer_cone_angle", 26.0)
        c.set_editor_property("light_color", unreal.Color(r=255, g=244, b=212, a=255))
        c.set_visibility(False)

    spawn_searchlight("MapV2_Searchlight_Hub",     wt_hub_pos, -40.0)
    spawn_searchlight("MapV2_Searchlight_Logging", wt_log_pos,  30.0)

    # 6) Spawn & wire AIslandAtmosphereController
    ctrl_cls = unreal.load_class(None, "/Script/RocketYard.IslandAtmosphereController")
    ctrl = unreal.EditorLevelLibrary.spawn_actor_from_class(
        ctrl_cls, unreal.Vector(0.0, 0.0, 1200.0), unreal.Rotator(0.0, 0.0, 0.0)
    )
    ctrl.set_actor_label("MapV2_AtmosphereController")
    ctrl.set_folder_path("MainIsland/Atmosphere")
    if sun_actor:
        ctrl.set_editor_property("sun_light", sun_actor)
    ctrl.set_editor_property("moon_light", moon_light)
    if sky_actor:
        ctrl.set_editor_property("sky_light", sky_actor)
    if fog_actor:
        ctrl.set_editor_property("height_fog", fog_actor)
    ctrl.set_editor_property("celestial_sun", cel_sun)
    ctrl.set_editor_property("celestial_moon", cel_moon)
    ctrl.set_editor_property("night_star_dome", star_dome)

    print(f"[ATMO2] Wired Sun, MoonLight, CelestialSun, CelestialMoon, 420-StarDome, 2 Searchlights & {tagged_night_lights} NightLights!")

    # 7) Force-save PersistentLevel Map_Island_Main.umap
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[ATMO2 SAVED] Map_Island_Main.umap SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
