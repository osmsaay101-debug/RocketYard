"""
Rocket Yard - Import 6 Island Ambient & Rocket SFX WAVs + Build Launch VFX Materials + Wire into Map_Island_Main.umap
"""

import os
import unreal

AUDIO_DISK = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Audio\Environment"
AUDIO_UE   = "/Game/Audio/Environment"
VFX_UE     = "/Game/Art/MapOverhaul/VFX"
MAP_PATH   = "/Game/Maps/Main/Map_Island_Main"


def make_mat(asset_tools, mat_factory, mel, name, rgb, unlit=True):
    full = f"{VFX_UE}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)
    m = asset_tools.create_asset(name, VFX_UE, unreal.Material, mat_factory)
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    c.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    if unlit:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 140)
        r.set_editor_property("r", 0.95)
        mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    return m


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    # 1) Import all 6 WAVs into /Game/Audio/Environment/
    wav_files = [
        ("AMB_Ocean_Waves",        True),
        ("AMB_Forest_Wind",        True),
        ("AMB_Campfire_Crackle",   True),
        ("AMB_Volcano_MineEcho",   True),
        ("SFX_Guard_EveningSiren", False),
        ("SFX_Rocket_LaunchRoar",  False),
    ]
    tasks = []
    for name, _ in wav_files:
        p = os.path.join(AUDIO_DISK, f"{name}.wav")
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

    sounds = {}
    for name, is_loop in wav_files:
        sw = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/{name}")
        if sw:
            sw.set_editor_property("looping", is_loop)
            sounds[name] = sw
    unreal.EditorAssetLibrary.save_directory(AUDIO_UE, only_if_is_dirty=False, recursive=True)
    print(f"[AUDIO] Imported & configured {len(sounds)} SoundWaves in {AUDIO_UE}")

    # 2) Build Rocket Launch VFX Materials
    m_inner = make_mat(asset_tools, mat_factory, mel, "M_VFX_RocketFlameInner", (22.0, 16.0, 5.0), unlit=True)
    m_outer = make_mat(asset_tools, mat_factory, mel, "M_VFX_RocketFlameOuter", (16.0, 4.5, 0.8), unlit=True)
    m_smoke = make_mat(asset_tools, mat_factory, mel, "M_VFX_RocketSmoke",      (0.76, 0.74, 0.70), unlit=False)
    unreal.EditorAssetLibrary.save_directory(VFX_UE, only_if_is_dirty=False, recursive=True)

    # 3) Open Map_Island_Main & clean previous Audio/LaunchFX actors
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    rocket_actor = None
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("MapV2_Amb_", "MapV2_RocketLaunchFX")):
            unreal.EditorLevelLibrary.destroy_actor(a)
        elif lbl == "RocketSilo_Rocket_Preview":
            rocket_actor = a

    # 4) Spawn 11 Spatialized Island AmbientSound Emitters
    def spawn_amb(lbl, sound_key, loc, vol, inner_r, falloff_d):
        sw = sounds.get(sound_key)
        if not sw:
            return
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.AmbientSound, unreal.Vector(*loc), unreal.Rotator(0.0, 0.0, 0.0)
        )
        a.set_actor_label(lbl)
        a.set_folder_path("MainIsland/Audio")
        ac = a.audio_component
        ac.set_sound(sw)
        ac.set_editor_property("volume_multiplier", vol)
        ac.set_editor_property("override_attenuation", True)
        att = ac.get_editor_property("attenuation_overrides")
        att.set_editor_property("attenuation_shape_extents", unreal.Vector(inner_r, 0.0, 0.0))
        att.set_editor_property("falloff_distance", falloff_d)
        ac.set_editor_property("attenuation_overrides", att)

    amb_spots = [
        # Ocean waves along coasts
        ("MapV2_Amb_Ocean_WestCove",   "AMB_Ocean_Waves",      (-9600, -7000, 180),  0.42, 2200.0, 5200.0),
        ("MapV2_Amb_Ocean_EastCove",   "AMB_Ocean_Waves",      ( 4800, -7000, 180),  0.42, 2200.0, 5200.0),
        ("MapV2_Amb_Ocean_DormStrait", "AMB_Ocean_Waves",      (11500,-15200, 180),  0.40, 2600.0, 5800.0),
        # Forest wind & birds
        ("MapV2_Amb_Forest_Left",      "AMB_Forest_Wind",      (-6200, -2800, 480),  0.38, 1800.0, 4200.0),
        ("MapV2_Amb_Forest_Right",     "AMB_Forest_Wind",      ( 2200, -2600, 480),  0.38, 1800.0, 4200.0),
        ("MapV2_Amb_Forest_SWFarm",    "AMB_Forest_Wind",      (-6200,-11200, 440),  0.30, 1800.0, 4000.0),
        # Campfire / burn barrel crackles
        ("MapV2_Amb_Fire_DormYard",    "AMB_Campfire_Crackle", (12150,-16650, 470),  0.55,  320.0, 1300.0),
        ("MapV2_Amb_Fire_DormPier",    "AMB_Campfire_Crackle", (15580,-14760, 180),  0.50,  280.0, 1100.0),
        ("MapV2_Amb_Fire_Logging",     "AMB_Campfire_Crackle", (-1420, -3180, 500),  0.50,  280.0, 1100.0),
        # Volcano Mine & Rocket Crater cavern resonance
        ("MapV2_Amb_Mine_Entrance",    "AMB_Volcano_MineEcho", (-1800,   400, 540),  0.48,  700.0, 2400.0),
        ("MapV2_Amb_Mine_Crater",      "AMB_Volcano_MineEcho", (-1800, 10000, 260),  0.55, 1100.0, 2800.0),
    ]
    for args in amb_spots:
        spawn_amb(*args)
    print(f"[AUDIO] Placed {len(amb_spots)} spatialized AmbientSound emitters across both islands!")

    # 5) Spawn ARocketLaunchFXController inside the Volcanic Rocket Crater (-1800, +10000, +120)
    fx_cls = unreal.load_class(None, "/Script/RocketYard.RocketLaunchFXController")
    if not fx_cls:
        raise RuntimeError("Failed to load /Script/RocketYard.RocketLaunchFXController!")

    fx = unreal.EditorLevelLibrary.spawn_actor_from_class(
        fx_cls, unreal.Vector(-1800.0, 10000.0, 120.0), unreal.Rotator(0.0, 0.0, 0.0)
    )
    fx.set_actor_label("MapV2_RocketLaunchFX")
    fx.set_folder_path("RocketMineSilo")
    if rocket_actor:
        rocket_actor.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        fx.set_editor_property("target_rocket_actor", rocket_actor)
        print("[VFX] Set RocketSilo_Rocket_Preview Mobility=MOVABLE so it lifts off cleanly!")
    if "SFX_Rocket_LaunchRoar" in sounds:
        fx.set_editor_property("launch_roar_sound", sounds["SFX_Rocket_LaunchRoar"])
    if "SFX_Guard_EveningSiren" in sounds:
        fx.set_editor_property("evening_siren_sound", sounds["SFX_Guard_EveningSiren"])
    fx.set_editor_property("flame_inner_material", m_inner)
    fx.set_editor_property("flame_outer_material", m_outer)
    fx.set_editor_property("smoke_cloud_material", m_smoke)
    print("[VFX] Spawned & wired MapV2_RocketLaunchFX in Volcanic Crater (-1800, 10000, 120)!")

    # 6) Force-save PersistentLevel Map_Island_Main.umap!
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[AUDIO/VFX SAVED] Map_Island_Main.umap SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
