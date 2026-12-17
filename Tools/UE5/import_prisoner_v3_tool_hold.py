"""Import the tool-holding clips and the first-person arm built by Tools/Blender/build_prisoner_v3_tool_hold.py.

Run with the editor closed:
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_prisoner_v3_tool_hold.py
Set RY_TOOL_HOLD_KINDS=Flash to import only the flashlight clips (G-02); unset imports every clip and both arms.
"""

import os
import unreal

UE_RIG = "/Game/Art/Characters/Rigged"
# F7-03 moved the raw FBX files to SourceArt/
RIG_DIR = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "Art", "Characters", "Rigged"
)
ONLY = [k for k in os.environ.get("RY_TOOL_HOLD_KINDS", "").split(",") if k]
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


def anim_options(skeleton):
    opts = unreal.FbxImportUI()
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    opts.skeleton = skeleton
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
    skeleton = LIB.load_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean_Skeleton")
    for clip in ("Idle", "Walk", "Run", "Jump"):
        for kind in ("Hold", "Flash"):
            if ONLY and kind not in ONLY:
                continue
            name = f"Anim_Prisoner_V3_{clip}_{kind}"
            import_fbx(name, anim_options(skeleton))
            LIB.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
            unreal.log(f"[TOOL_HOLD_OK] {name}")

    for name in () if ONLY else ("SM_Prisoner_V3_FPArm", "SM_Prisoner_V3_FPArm_Flash"):
        arm = import_fbx(name, static_options())
        arm.set_material(0, LIB.load_asset(f"{UE_RIG}/M_SK_Prisoner_V3"))
        LIB.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
        unreal.log(f"[TOOL_HOLD_OK] {name}")


if __name__ == "__main__":
    run()
