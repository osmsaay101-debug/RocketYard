"""G-315: the handcuffs of the arrival (Tools/Blender/build_handcuffs_g315.py) and their steel. Can run again. Not with -nullrhi: that hides errors in materials.

  UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_handcuffs_g315.py"
"""
import unreal

EAL, MEL, TOOLS = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/Props/Handcuffs/"
TO = "/Game/Art/Props/Handcuffs"

path = TO + "/M_Handcuff_Steel"
mat = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_Handcuff_Steel", TO, unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(mat)
paint = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -500, 0)
dark = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 0)
dark.set_editor_property("const_b", 0.42)                                          # in the open sun plain steel looks like white plastic
MEL.connect_material_expressions(paint, "", dark, "A")
MEL.connect_material_property(dark, "", unreal.MaterialProperty.MP_BASE_COLOR)
for v, prop, y in ((1.0, unreal.MaterialProperty.MP_METALLIC, 200), (0.38, unreal.MaterialProperty.MP_ROUGHNESS, 300)):
    c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, y)
    c.set_editor_property("r", v)
    MEL.connect_material_property(c, "", prop)
MEL.recompile_material(mat)
EAL.save_loaded_asset(mat, only_if_is_dirty=False)

for name in ("SM_Handcuff", "SM_Handcuff_Link"):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = ROOT + name + ".fbx", TO, name, o
    t.replace_existing = t.automated = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    mesh = unreal.load_asset(TO + "/" + name)
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, mat)
    if name == "SM_Handcuff":
        unreal.load_module("StaticMeshEditor")
        sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
        o = unreal.StaticMeshReductionOptions()
        o.auto_compute_lod_screen_size = False
        R = unreal.StaticMeshReductionSettings
        o.reduction_settings = [R(1.0, 1.0), R(0.4, 0.06), R(0.12, 0.02)]
        sm.set_lods(mesh, o)
    EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    unreal.log_warning("VV [G315] %s %s .. %s lods %d materials %d" % (name, b.min.to_tuple(), b.max.to_tuple(), mesh.get_num_lods(), len(mesh.static_materials)))
