"""Import all 7 Bridge Security FBX meshes & materials into /Game/Art/Security/."""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
SEC_DISK = os.path.join(CONTENT_DIR, "Art", "Security")
UE_SEC = "/Game/Art/Security"

NAMES = [
    ("SM_DormBridgeGate_Frame", True),
    ("SM_DormBridgeGate_DoorL", True),
    ("SM_DormBridgeGate_DoorR", True),
    ("SM_DormBridgeGate_Chains", False),
    ("SM_XRay_FuseBox", True),
    ("SM_XRay_FuseLever", False),
    ("SM_GuardDropoffBox", True),
]


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for name, gen_col in NAMES:
        fbx = os.path.join(SEC_DISK, f"{name}.fbx")
        if not os.path.exists(fbx):
            raise RuntimeError(f"Missing FBX: {fbx}")
        t = unreal.AssetImportTask()
        t.filename = fbx
        t.destination_path = UE_SEC
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = True
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = gen_col
        t.options = opts
        tasks.append(t)

    asset_tools.import_asset_tasks(tasks)

    for name, _ in NAMES:
        sm = unreal.EditorAssetLibrary.load_asset(f"{UE_SEC}/{name}")
        if not sm:
            raise RuntimeError(f"Failed to load {UE_SEC}/{name}")
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
        print(f"[SEC_MESH_OK] {name} mats={len(sm.get_editor_property('static_materials'))}")

    unreal.EditorAssetLibrary.save_directory(UE_SEC, only_if_is_dirty=False, recursive=True)
    print("[SECURITY_IMPORT_OK]")


if __name__ == "__main__":
    run()
