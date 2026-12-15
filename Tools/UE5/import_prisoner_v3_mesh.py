"""Imports the prisoner V3 mesh (cleaned by Tools/Blender/texture_prisoner_from_reference.py) over the existing V3 assets.

SK_Prisoner_V3_Clean keeps its skeleton, so every Anim_Prisoner_V3_* clip, the character, the preview stage and
the arm-wrestling table keep working without a code change. The first-person arms
(Tools/Blender/build_prisoner_v3_tool_hold.py -> export_fp_arm) are cut from the body and reimported too.
The textures come in through import_prisoner_v3_textures.py, which runs at the end.

Run with the editor closed:
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_prisoner_v3_mesh.py
"""

import os

import unreal

UE_RIG = "/Game/Art/Characters/Rigged"
RIG_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Art", "Characters", "Rigged")
LIB = unreal.EditorAssetLibrary


def import_fbx(name, options):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(RIG_DIR, f"{name}.fbx")
    task.destination_path = UE_RIG
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = LIB.load_asset(f"{UE_RIG}/{name}")
    if not task.get_editor_property("imported_object_paths") or not asset:
        raise RuntimeError(f"Import failed: {name}")
    return asset


def skeletal_options(skeleton):
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    opts.skeleton = skeleton
    opts.create_physics_asset = False
    opts.skeletal_mesh_import_data.set_editor_property("update_skeleton_reference_pose", False)
    return opts


def static_options():
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    return opts


def run():
    material = LIB.load_asset(f"{UE_RIG}/M_SK_Prisoner_V3")
    skeleton = LIB.load_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean_Skeleton")
    sk = import_fbx("SK_Prisoner_V3_Clean", skeletal_options(skeleton))
    mats = sk.get_editor_property("materials")
    for m in mats:
        m.set_editor_property("material_interface", material)
    sk.set_editor_property("materials", mats)
    LIB.save_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean", only_if_is_dirty=False)
    unreal.log_warning(f"VV [MESH_OK] SK_Prisoner_V3_Clean skeleton={sk.get_editor_property('skeleton').get_name()} "
                       f"slots={len(mats)} bounds={sk.get_bounds().box_extent}")

    for name in ("SM_Prisoner_V3_FPArm", "SM_Prisoner_V3_FPArm_Flash"):
        arm = import_fbx(name, static_options())
        arm.set_material(0, material)
        LIB.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
        unreal.log_warning(f"VV [MESH_OK] {name}")

    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "import_prisoner_v3_textures.py")).read(), {"__name__": "__main__"})


run()
