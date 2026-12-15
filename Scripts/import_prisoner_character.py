"""UE5 Editor Python script: imports SK_Prisoner_Mixamo.fbx as SkeletalMesh + Skeleton + PhysicsAsset."""
import os
import unreal


def import_prisoner():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    fbx_path = os.path.join(proj_dir, "Content", "Art", "Characters", "Prisoner", "SK_Prisoner_Mixamo.fbx")
    dest_path = "/Game/Art/Characters/Prisoner"

    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = dest_path
    task.destination_name = "SK_Prisoner"
    task.automated = True
    task.save = True
    task.replace_existing = True

    options = unreal.FbxImportUI()
    options.import_as_skeletal = True
    options.import_mesh = True
    options.import_animations = False
    options.import_materials = True
    options.import_textures = True
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.skeletal_mesh_import_data.convert_scene = True
    task.options = options

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sk_mesh = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/SK_Prisoner")
    if sk_mesh:
        unreal.log(f"ROCKETYARD_IMPORT_OK: {sk_mesh.get_path_name()}")
        unreal.EditorAssetLibrary.save_directory(dest_path, only_if_is_dirty=False, recursive=True)
    else:
        unreal.log_error("ROCKETYARD_IMPORT_FAIL: SK_Prisoner failed to load")


if __name__ == "__main__":
    import_prisoner()
