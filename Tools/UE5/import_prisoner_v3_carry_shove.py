"""Reimport only Anim_Prisoner_V3_Carry and Anim_Prisoner_V3_Shove onto the existing V3 skeleton.

Run with the editor closed:
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_prisoner_v3_carry_shove.py
"""

import os
import unreal

UE_RIG = "/Game/Art/Characters/Rigged"
RIG_DIR = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Art", "Characters", "Rigged"
)


def run():
    lib = unreal.EditorAssetLibrary
    skeleton = lib.load_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean_Skeleton")
    for name in ("Anim_Prisoner_V3_Carry", "Anim_Prisoner_V3_Shove"):
        opts = unreal.FbxImportUI()
        opts.import_mesh = False
        opts.import_as_skeletal = False
        opts.import_animations = True
        opts.import_materials = False
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        opts.skeleton = skeleton

        task = unreal.AssetImportTask()
        task.filename = os.path.join(RIG_DIR, f"{name}.fbx")
        task.destination_path = UE_RIG
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = False
        task.options = opts
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

        if not task.get_editor_property("imported_object_paths"):
            raise RuntimeError(f"Import failed: {name}")
        lib.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
        unreal.log(f"[CARRY_SHOVE_OK] {name}")


if __name__ == "__main__":
    run()
