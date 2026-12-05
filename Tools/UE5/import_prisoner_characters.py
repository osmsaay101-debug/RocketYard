"""Headless UE 5.8 FBX importer for Rocket Yard rigged characters and Idle/Walk/Run animations."""

import os
import unreal

SRC_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters\Rigged"
DEST_PATH = "/Game/Art/Characters/Rigged"


def ensure_dir(content_path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(content_path):
        unreal.EditorAssetLibrary.make_directory(content_path)


def make_sk_options() -> unreal.FbxImportUI:
    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = True
    ui.import_animations = False
    ui.import_materials = True
    ui.import_textures = True
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    ui.skeleton = None
    return ui


def make_anim_options(skeleton: unreal.Skeleton) -> unreal.FbxImportUI:
    ui = unreal.FbxImportUI()
    ui.import_mesh = False
    ui.import_as_skeletal = True
    ui.import_animations = True
    ui.import_materials = False
    ui.import_textures = False
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
    ui.skeleton = skeleton
    return ui


def find_skeleton_for(char_name: str) -> unreal.Skeleton | None:
    assets = unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=True, include_folder=False)
    for asset_path in assets:
        if f"SK_{char_name}" in asset_path:
            loaded = unreal.EditorAssetLibrary.load_asset(asset_path)
            if isinstance(loaded, unreal.Skeleton):
                return loaded
    return None


def run_import() -> None:
    ensure_dir(DEST_PATH)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    for char_name in ("Prisoner_Striped", "Prisoner_Orange"):
        sk_fbx = os.path.join(SRC_DIR, f"SK_{char_name}.fbx")
        if not os.path.exists(sk_fbx):
            unreal.log_error(f"[K3_Import] Missing FBX: {sk_fbx}")
            continue

        # 1. Import Skeletal Mesh + Skeleton + Materials/Textures
        sk_task = unreal.AssetImportTask()
        sk_task.filename = sk_fbx
        sk_task.destination_path = DEST_PATH
        sk_task.destination_name = f"SK_{char_name}"
        sk_task.replace_existing = True
        sk_task.automated = True
        sk_task.save = True
        sk_task.options = make_sk_options()
        asset_tools.import_asset_tasks([sk_task])

        skel = find_skeleton_for(char_name)
        if skel is None:
            unreal.log_error(f"[K3_Import] Could not locate Skeleton for SK_{char_name}")
            continue
        unreal.log(f"[K3_Import] Found Skeleton: {skel.get_path_name()}")

        # 2. Import Idle, Walk, Run animations bound to that Skeleton
        anim_tasks = []
        for anim_suffix in ("Idle", "Walk", "Run"):
            anim_fbx = os.path.join(SRC_DIR, f"Anim_{char_name}_{anim_suffix}.fbx")
            if not os.path.exists(anim_fbx):
                unreal.log_error(f"[K3_Import] Missing Anim FBX: {anim_fbx}")
                continue
            t = unreal.AssetImportTask()
            t.filename = anim_fbx
            t.destination_path = DEST_PATH
            t.destination_name = f"Anim_{char_name}_{anim_suffix}"
            t.replace_existing = True
            t.automated = True
            t.save = True
            t.options = make_anim_options(skel)
            anim_tasks.append(t)

        if anim_tasks:
            asset_tools.import_asset_tasks(anim_tasks)

    unreal.EditorAssetLibrary.save_directory(DEST_PATH, only_if_is_dirty=False, recursive=True)
    final_assets = unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=True, include_folder=False)
    unreal.log(f"[K3_Import] Imported {len(final_assets)} assets under {DEST_PATH}:")
    for ap in final_assets:
        unreal.log(f"  - {ap}")


if __name__ == "__main__":
    run_import()
