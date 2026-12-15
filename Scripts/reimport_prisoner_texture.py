"""Re-imports repaired prisoner_diffuse.jpg into /Game/Art/Characters/Prisoner/prisoner_diffuse."""
import os
import unreal


def reimport_tex():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    tex_file = os.path.join(proj_dir, "Content", "Art", "Characters", "Prisoner", "SK_Prisoner_Mixamo.fbm", "prisoner_diffuse.jpg")
    dest_path = "/Game/Art/Characters/Prisoner"

    task = unreal.AssetImportTask()
    task.filename = tex_file
    task.destination_path = dest_path
    task.destination_name = "prisoner_diffuse"
    task.automated = True
    task.save = True
    task.replace_existing = True

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    unreal.EditorAssetLibrary.save_directory(dest_path, only_if_is_dirty=False, recursive=True)
    unreal.log("ROCKETYARD_TEX_REIMPORT_OK")


if __name__ == "__main__":
    reimport_tex()
