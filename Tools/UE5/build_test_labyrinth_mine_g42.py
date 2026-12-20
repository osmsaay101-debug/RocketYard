"""G-42: Imports Snare Drum mesh & SFX, imports DT_LabyrinthMine / DT_LabyrinthLoot,
and creates the dedicated trial map /Game/Maps/TestMaps/Map_Test_LabyrinthMine."""
import os
import unreal

SCRATCH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch"
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
DATA_DIR = os.path.join(PROJECT_DIR, "Content", "Data")
MAP = "/Game/Maps/TestMaps/Map_Test_LabyrinthMine"

tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_asset(filename, dest_path, dest_name):
    task = unreal.AssetImportTask()
    task.filename = filename
    task.destination_path = dest_path
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    if filename.lower().endswith(".fbx"):
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = True
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts
    tools.import_asset_tasks([task])
    asset_path = f"{dest_path}/{dest_name}"
    loaded = unreal.load_asset(asset_path)
    unreal.log_warning(f"G42 IMPORT {asset_path} ok={loaded is not None}")
    return loaded


def import_table(name, struct_name):
    path = f"/Game/Data/{name}"
    dt = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if not dt:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, f"/Script/RocketYard.{struct_name}")
        dt = tools.create_asset(name, "/Game/Data", unreal.DataTable, factory)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_csv_file(dt, os.path.join(DATA_DIR, f"{name}.csv"))
    unreal.EditorAssetLibrary.save_loaded_asset(dt)
    rows = unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)
    unreal.log_warning(f"G42 TABLE {name} ok={ok} rows={[str(r) for r in rows]}")


def make_cave_pbr_mat(mat_name, diff_path, norm_path, rough_path):
    dest = "/Game/Art/Cave/Materials"
    full = f"{dest}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.log_warning(f"G42 MAT {full} already exists, keeping existing")
        return unreal.load_asset(full)
    factory = unreal.MaterialFactoryNew()
    mat = tools.create_asset(mat_name, dest, unreal.Material, factory)
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("two_sided", True)

    tex_d = unreal.load_asset(diff_path)
    tex_n = unreal.load_asset(norm_path)
    tex_r = unreal.load_asset(rough_path)

    samp_d = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -180)
    samp_d.set_editor_property("texture", tex_d)
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -420, 40)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    mult = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -160, -120)
    mel.connect_material_expressions(samp_d, "RGB", mult, "A")
    mel.connect_material_expressions(tint, "", mult, "B")
    mel.connect_material_property(mult, "", unreal.MaterialProperty.MP_BASE_COLOR)

    samp_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 260)
    samp_n.set_editor_property("texture", tex_n)
    samp_n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_property(samp_n, "RGB", unreal.MaterialProperty.MP_NORMAL)

    samp_r = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 500)
    samp_r.set_editor_property("texture", tex_r)
    samp_r.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    mel.connect_material_property(samp_r, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log_warning(f"G42 MAT {full} ok=True two_sided=True")
    return mat


# 1. Import Snare Drum FBX and WAV
import_asset(os.path.join(SCRATCH, "SM_Prop_SnareDrum.fbx"), "/Game/Art/CaveProps", "SM_Prop_SnareDrum")
import_asset(os.path.join(SCRATCH, "SFX_Prop_SnareDrum.wav"), "/Game/Audio/Radio", "SFX_Prop_SnareDrum")

# 1b. Build clean two-sided 2K PBR cave materials using Map_Island_Main's cave textures
make_cave_pbr_mat(
    "M_LabCave_Rock",
    "/Game/Art/Cave/Textures/T_CaveRock_2K_D",
    "/Game/Art/Cave/Textures/T_CaveRock_2K_N",
    "/Game/Art/Cave/Textures/T_CaveRock_2K_R",
)
make_cave_pbr_mat(
    "M_LabCave_Floor",
    "/Game/Art/Cave/Textures/T_CaveBedrock_2K_D",
    "/Game/Art/Cave/Textures/T_CaveBedrock_2K_N",
    "/Game/Art/Cave/Textures/T_CaveBedrock_2K_R",
)

# 2. Import DataTables
import_table("DT_LabyrinthMine", "LabyrinthMineRow")
import_table("DT_LabyrinthLoot", "LabyrinthLootRow")

# 3. Create / rebuild test map
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(MAP):
    levels.load_level(MAP)
    for a in list(actors.get_all_level_actors()):
        if a.get_actor_label().startswith("LabMine_"):
            actors.destroy_actor(a)
else:
    levels.new_level(MAP)


def put(cls, label, loc, rot=unreal.Rotator(0, 0, 0)):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), rot)
    a.set_actor_label("LabMine_" + label)
    return a


mine = put(unreal.DailyLabyrinthMine, "Mine", (0, 0, 0))

# 8 PlayerStart points in a clean open area of the spacious 960x960 hall (completely outside the cage)
for i in range(8):
    ang_row = i // 4
    col = i % 4
    put(unreal.PlayerStart, f"Start_{i + 1}", (-330 + 65 * ang_row, -165 + 110 * col, 110))

# Place a showcase Snare Drum on clear open floor in the spacious hall (zero overlap with cage/props)
drum = put(unreal.CaveAbsurdPropActor, "ShowcaseDrum", (240, 210, 2))
drum.set_editor_property("prop_type", unreal.CaveAbsurdPropType.SNARE_DRUM)

# Underground cave atmosphere: very gentle cool fill so warm lanterns & flashlights carry the contrast
sky = put(unreal.SkyLight, "Air", (0, 0, 320)).get_component_by_class(unreal.SkyLightComponent)
sky.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
sky.set_editor_property("cubemap", unreal.load_asset("/Engine/EngineResources/GrayLightTextureCube"))
sky.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
sky.set_editor_property("intensity", 0.38)
sky.set_editor_property("light_color", unreal.Color(r=140, g=168, b=210, a=255))

ppv = put(unreal.PostProcessVolume, "Exposure", (0, 0, 200))
ppv.set_editor_property("unbound", True)
s = ppv.get_editor_property("settings")
for k, v in (
    ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
    ("auto_exposure_bias", 0.0),
    ("auto_exposure_apply_physical_camera_exposure", False),
    ("vignette_intensity", 0.48),
):
    s.set_editor_property("override_" + k, True)
    s.set_editor_property(k, v)
ppv.set_editor_property("settings", s)

fog = put(unreal.ExponentialHeightFog, "Dust", (0, 0, 0)).get_component_by_class(unreal.ExponentialHeightFogComponent)
fog.set_editor_property("fog_density", 0.018)
fog.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.011, 0.009, 0.007, 1.0))

saved = levels.save_current_level()
unreal.log_warning(f"G42 MAP saved={saved} actors={len(actors.get_all_level_actors())}")
