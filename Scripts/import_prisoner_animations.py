"""UE5 Editor Python script: imports 5 Mixamo animations onto SK_Prisoner_Skeleton and creates BS_Prisoner_Locomotion."""
import os
import unreal


def import_animations():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    src_dir = os.path.join(proj_dir, "Content", "Art", "Characters", "Prisoner", "Animations", "Source")
    dest_path = "/Game/Art/Characters/Prisoner/Animations"
    skeleton_path = "/Game/Art/Characters/Prisoner/SK_Prisoner_Skeleton"

    skeleton = unreal.EditorAssetLibrary.load_asset(skeleton_path)
    if not isinstance(skeleton, unreal.Skeleton):
        unreal.log_error(f"ROCKETYARD_ANIM_FAIL: Skeleton not found at {skeleton_path}")
        return

    anim_names = ["Anim_Idle", "Anim_Walk", "Anim_Run", "Anim_Jump", "Anim_Swim"]
    tasks = []

    for name in anim_names:
        fbx_path = os.path.join(src_dir, f"{name}.fbx")
        if not os.path.exists(fbx_path):
            unreal.log_error(f"ROCKETYARD_ANIM_FAIL: Missing {fbx_path}")
            continue

        task = unreal.AssetImportTask()
        task.filename = fbx_path
        task.destination_path = dest_path
        task.destination_name = name
        task.automated = True
        task.save = True
        task.replace_existing = True

        options = unreal.FbxImportUI()
        options.import_as_skeletal = True
        options.import_mesh = False
        options.import_animations = True
        options.import_materials = False
        options.import_textures = False
        options.skeleton = skeleton
        options.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        options.anim_sequence_import_data.convert_scene = True
        task.options = options
        tasks.append((name, task))

    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t for _, t in tasks])

    loaded_anims = {}
    for name in anim_names:
        anim = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/{name}")
        if isinstance(anim, unreal.AnimSequence):
            loaded_anims[name] = anim
            unreal.log(f"ROCKETYARD_ANIM_OK: {name} len={anim.get_play_length():.2f}s")
        else:
            unreal.log_error(f"ROCKETYARD_ANIM_FAIL: Could not load {dest_path}/{name}")

    # Create BS_Prisoner_Locomotion (BlendSpace1D)
    bs_path = f"{dest_path}/BS_Prisoner_Locomotion"
    if unreal.EditorAssetLibrary.does_asset_exist(bs_path):
        unreal.EditorAssetLibrary.delete_asset(bs_path)

    factory = unreal.BlendSpaceFactory1D()
    factory.set_editor_property("target_skeleton", skeleton)
    bs = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "BS_Prisoner_Locomotion", dest_path, unreal.BlendSpace1D, factory
    )
    if bs:
        try:
            params = bs.get_editor_property("blend_parameters")
            if params and len(params) > 0:
                params[0].set_editor_property("display_name", "Speed")
                params[0].set_editor_property("min", 0.0)
                params[0].set_editor_property("max", 600.0)
                bs.set_editor_property("blend_parameters", params)
        except Exception as exc:
            unreal.log_warning(f"BlendSpace axis config note: {exc}")

        for anim_key, speed in [("Anim_Idle", 0.0), ("Anim_Walk", 250.0), ("Anim_Run", 550.0)]:
            if anim_key in loaded_anims:
                bs.add_sample(loaded_anims[anim_key], unreal.Vector(speed, 0.0, 0.0))

        unreal.EditorAssetLibrary.save_asset(bs_path)
        unreal.log(f"ROCKETYARD_BS_OK: {bs_path}")

    unreal.EditorAssetLibrary.save_directory(dest_path, only_if_is_dirty=False, recursive=True)


if __name__ == "__main__":
    import_animations()
