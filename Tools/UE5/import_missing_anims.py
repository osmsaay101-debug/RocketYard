"""F3-04: import the clips built by Tools/Blender/build_missing_anims.py onto the existing V3 skeleton.

Run with the editor closed:
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_missing_anims.py
"""

import os
import unreal

UE_RIG = "/Game/Art/Characters/Rigged"
RIG_DIR = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Art", "Characters", "Rigged"
)


CLIPS = [f"Anim_Prisoner_V3_{n}" for n in (
    "FallLoop", "Land", "Crouch_Idle", "Crouch_Walk", "Carry_Walk", "Faint", "Death", "HitReact", "Sit_Boat", "Sit_Rocket",
    "Dig", "Fish_Cast", "Fish_Wait", "Fish_Reel", "Lockpick", "ArmWrestle", "DiceThrow", "Swim")]


def run():
    lib = unreal.EditorAssetLibrary
    skeleton = lib.load_asset(f"{UE_RIG}/SK_Prisoner_V3_Clean_Skeleton")
    for name in CLIPS:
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
        anim = lib.load_asset(f"{UE_RIG}/{name}")
        anim.set_editor_property("enable_root_motion", False)
        lib.save_asset(f"{UE_RIG}/{name}", only_if_is_dirty=False)
        unreal.log(f"VV [MISSING_ANIM_OK] {name} length {anim.get_play_length():.2f} s, keys {anim.get_editor_property('number_of_sampled_keys') if hasattr(anim, 'number_of_sampled_keys') else '?'}")


if __name__ == "__main__":
    run()
