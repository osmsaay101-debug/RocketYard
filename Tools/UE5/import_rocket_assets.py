"""Headless UE 5.8 FBX importer for RocketYard static rocket stages + rigged liftoff animation."""

import os
import unreal

ROCKET_SRC = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Rocket"
RIGGED_SRC = os.path.join(ROCKET_SRC, "Rigged")
DEST_STATIC = "/Game/Art/Rocket"
DEST_RIGGED = "/Game/Art/Rocket/Rigged"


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


def find_rocket_skeleton() -> unreal.Skeleton | None:
    assets = unreal.EditorAssetLibrary.list_assets(DEST_RIGGED, recursive=True, include_folder=False)
    for ap in assets:
        if "SK_Rocket_Launch" in ap:
            loaded = unreal.EditorAssetLibrary.load_asset(ap)
            if isinstance(loaded, unreal.Skeleton):
                return loaded
    return None


def run_import() -> None:
    ensure_dir(DEST_STATIC)
    ensure_dir(DEST_RIGGED)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    static_names = [
        "SM_Rocket_Full",
        "SM_Rocket_Stage1_Frame",
        "SM_Rocket_Stage2_Hull",
        "SM_Rocket_Stage3_Fuel",
        "SM_Rocket_Stage4_Engine",
        "SM_Rocket_Stage5_Full",
    ]
    static_tasks = []
    for sname in static_names:
        fbx = os.path.join(ROCKET_SRC, f"{sname}.fbx")
        if not os.path.exists(fbx):
            unreal.log_error(f"[K3_Rocket] Missing FBX: {fbx}")
            continue
        t = unreal.AssetImportTask()
        t.filename = fbx
        t.destination_path = DEST_STATIC
        t.destination_name = sname
        t.replace_existing = True
        t.automated = True
        t.save = True
        t.options = make_static_options()
        static_tasks.append(t)
    if static_tasks:
        asset_tools.import_asset_tasks(static_tasks)

    sk_fbx = os.path.join(RIGGED_SRC, "SK_Rocket_Launch.fbx")
    sk_task = unreal.AssetImportTask()
    sk_task.filename = sk_fbx
    sk_task.destination_path = DEST_RIGGED
    sk_task.destination_name = "SK_Rocket_Launch"
    sk_task.replace_existing = True
    sk_task.automated = True
    sk_task.save = True
    sk_task.options = make_sk_options()
    asset_tools.import_asset_tasks([sk_task])

    skel = find_rocket_skeleton()
    if skel is not None:
        unreal.log(f"[K3_Rocket] Found Skeleton: {skel.get_path_name()}")
        anim_task = unreal.AssetImportTask()
        anim_task.filename = os.path.join(RIGGED_SRC, "Anim_Rocket_Liftoff.fbx")
        anim_task.destination_path = DEST_RIGGED
        anim_task.destination_name = "Anim_Rocket_Liftoff"
        anim_task.replace_existing = True
        anim_task.automated = True
        anim_task.save = True
        anim_task.options = make_anim_options(skel)
        asset_tools.import_asset_tasks([anim_task])
    else:
        unreal.log_error("[K3_Rocket] Could not find SK_Rocket_Launch Skeleton!")

    unreal.EditorAssetLibrary.save_directory(DEST_STATIC, only_if_is_dirty=False, recursive=True)
    all_assets = unreal.EditorAssetLibrary.list_assets(DEST_STATIC, recursive=True, include_folder=False)
    unreal.log(f"[K3_Rocket] Total imported assets: {len(all_assets)}")
    for ap in all_assets:
        unreal.log(f"  - {ap}")


if __name__ == "__main__":
    run_import()
