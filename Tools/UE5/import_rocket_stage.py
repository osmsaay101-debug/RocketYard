"""Headless UE 5.8 FBX importer for a single rocket construction stage (unique material & textures)."""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
ROCKET_SRC = os.path.join(_RY_ROOT, "SourceArt", r"Art\Rocket")
DEST_PATH = "/Game/Art/Rocket"


def ensure_dir(content_path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(content_path):
        unreal.EditorAssetLibrary.make_directory(content_path)


def make_static_options() -> unreal.FbxImportUI:
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = True
    ui.import_textures = True
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    return ui


def run_import() -> None:
    stage_name = os.environ.get("ROCKET_STAGE_NAME", "SM_Rocket_Stage1_Frame").strip()
    fbx_path = os.path.join(ROCKET_SRC, f"{stage_name}.fbx")
    if not os.path.exists(fbx_path):
        unreal.log_error(f"[K3_RocketStage] Missing FBX: {fbx_path}")
        return

    ensure_dir(DEST_PATH)
    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_PATH
    task.destination_name = stage_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = make_static_options()

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    unreal.EditorAssetLibrary.save_directory(DEST_PATH, only_if_is_dirty=False, recursive=False)

    assets = unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=False, include_folder=False)
    unreal.log_warning(f"[K3_RocketStage] Imported {stage_name}; assets in {DEST_PATH}: {len(assets)}")
    for ap in assets:
        unreal.log_warning(f"  - {ap}")


if __name__ == "__main__":
    run_import()
