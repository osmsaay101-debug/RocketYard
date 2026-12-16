"""Headless UE 5.8 FBX importer for SM_Rocket_CabinInterior."""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SRC_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Rocket\Interior\SM_Rocket_CabinInterior.fbx")
DEST_PATH = "/Game/Art/Rocket/Interior"


def ensure_dir(content_path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(content_path):
        unreal.EditorAssetLibrary.make_directory(content_path)


def make_static_options() -> unreal.FbxImportUI:
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = True
    ui.import_textures = False
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    return ui


def run_import() -> None:
    if not os.path.exists(SRC_FBX):
        unreal.log_error(f"[K3_Cabin] Missing FBX: {SRC_FBX}")
        return

    ensure_dir(DEST_PATH)
    task = unreal.AssetImportTask()
    task.filename = SRC_FBX
    task.destination_path = DEST_PATH
    task.destination_name = "SM_Rocket_CabinInterior"
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = make_static_options()

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    unreal.EditorAssetLibrary.save_directory(DEST_PATH, only_if_is_dirty=False, recursive=False)

    assets = unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=False, include_folder=False)
    unreal.log_warning(f"[K3_Cabin] Imported SM_Rocket_CabinInterior; assets in {DEST_PATH}: {len(assets)}")
    for ap in assets:
        unreal.log_warning(f"  - {ap}")


if __name__ == "__main__":
    run_import()
