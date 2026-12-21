"""G-43: imports the tables of the daily cave and builds the trial map /Game/Maps/TestMaps/Map_Test_DailyCave.
The cave actor builds the day's cave when play starts, so the map only holds the actor, the spawn points and the air.
[E] on the elevator goes on to the next day's cave (trial map only)."""
import os
import unreal

MAP = "/Game/Maps/TestMaps/Map_Test_DailyCave"
DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Data")
tools = unreal.AssetToolsHelpers.get_asset_tools()


def table(name, struct):
    path = "/Game/Data/" + name
    dt = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if not dt:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard." + struct)
        dt = tools.create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, os.path.join(DATA, name + ".csv"))
    unreal.EditorAssetLibrary.save_loaded_asset(dt)
    rows = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
    unreal.log_warning("VV %s ok=%s rows=%s" % (name, ok, [str(r) for r in rows]))


table("DT_DailyCave", "DailyCaveRow")
table("DT_CaveDays", "CaveDayRow")
table("DT_CaveLuck", "CaveLuckRow")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(MAP):
    levels.load_level(MAP)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("DCave_"):
            actors.destroy_actor(a)
else:
    levels.new_level(MAP)


def put(cls, label, loc, rot=unreal.Rotator(0, 0, 0)):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), rot)
    a.set_actor_label("DCave_" + label)
    return a


put(unreal.DailyCave, "DailyCave", (0, 0, 0)).set_editor_property("elevator_skips_day", True)
for i in range(8):
    # Two rows in front of the cage, looking at it
    put(unreal.PlayerStart, "Start_%d" % (i + 1), (-300 + 95 * (i // 4), (-135 + 90 * (i % 4)) * (1 + 0.55 * (i // 4)), 110))

# Deep underground: only a breath of cold light, so the lanterns and the flashlight carry the picture
sky = put(unreal.SkyLight, "Air", (0, 0, 300)).get_component_by_class(unreal.SkyLightComponent)
sky.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky.set_editor_property("cubemap", unreal.load_asset("/Engine/EngineResources/GrayLightTextureCube"))
sky.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
sky.set_editor_property("intensity", 0.5)
sky.set_editor_property("light_color", unreal.Color(r=150, g=175, b=215, a=255))
ppv = put(unreal.PostProcessVolume, "Exposure", (0, 0, 200))
ppv.set_editor_property("unbound", True)
s = ppv.get_editor_property("settings")
for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", 0.0),
             ("auto_exposure_apply_physical_camera_exposure", False), ("vignette_intensity", 0.5)):
    s.set_editor_property("override_" + k, True)
    s.set_editor_property(k, v)
ppv.set_editor_property("settings", s)
fog = put(unreal.ExponentialHeightFog, "Dust", (0, 0, 0)).get_component_by_class(unreal.ExponentialHeightFogComponent)
fog.set_editor_property("fog_density", 0.02)
fog.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.012, 0.009, 0.006, 1))

unreal.log_warning("VV saved=%s actors=%d" % (levels.save_current_level(), len(actors.get_all_level_actors())))
