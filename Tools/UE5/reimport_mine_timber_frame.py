import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
FBX_PATH = os.path.join(CONTENT_DIR, "Art", "MineElevator", "SM_MineBlock_TimberFrame.fbx")
UE_DIR = "/Game/Art/MineElevator"


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    task = unreal.AssetImportTask()
    task.filename = FBX_PATH
    task.destination_path = UE_DIR
    task.destination_name = "SM_MineBlock_TimberFrame"
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    task.options = opts

    asset_tools.import_asset_tasks([task])

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/SM_MineBlock_TimberFrame")
    if not sm:
        raise RuntimeError("Failed to re-import SM_MineBlock_TimberFrame")

    # Re-bind existing Hurda-Pop wood & iron materials by slot name
    mat_map = {
        "M_MineSupport_Wood": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_Wood"),
        "M_MineSupport_Iron": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_Iron"),
        "M_MineSupport_WoodDk": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_WoodDk"),
    }
    slots = list(sm.get_editor_property("static_materials") or [])
    for idx, s in enumerate(slots):
        sname = str(s.get_editor_property("material_slot_name"))
        matched = mat_map.get(sname, mat_map["M_MineSupport_Wood"])
        if matched:
            sm.set_material(idx, matched)
    sm.modify()

    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    bounds = sm.get_bounds().box_extent
    unreal.log(f"[TIMBER_REIMPORT_OK] SM_MineBlock_TimberFrame half_extent=({bounds.x:.1f}, {bounds.y:.1f}, {bounds.z:.1f}) cm, slots={len(slots)}")


if __name__ == "__main__":
    run()
