"""Re-import carved SM_MineElevator_Cage and import SM_MineElevator_FloorHatch into UE5.
Preserves M_MineElevator_Cage and CTF_USE_COMPLEX_AS_SIMPLE collision on the cage
so players can walk around the perimeter and look/dig straight down through the floor hatch!
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
DISK_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
UE_DIR = "/Game/Art/MineElevator"


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    cage_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineElevator_Cage")
    steel_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_Shaft_Steel") or cage_mat
    hazard_mat = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_Shaft_Hazard") or cage_mat

    print(f"[MATS] cage={bool(cage_mat)} steel={bool(steel_mat)} hazard={bool(hazard_mat)}")

    # 1) Re-import carved SM_MineElevator_Cage.fbx
    cage_task = unreal.AssetImportTask()
    cage_task.filename = os.path.join(DISK_DIR, "SM_MineElevator_Cage.fbx")
    cage_task.destination_path = UE_DIR
    cage_task.destination_name = "SM_MineElevator_Cage"
    cage_task.replace_existing = True
    cage_task.automated = True
    cage_task.save = False

    cage_opts = unreal.FbxImportUI()
    cage_opts.import_mesh = True
    cage_opts.import_as_skeletal = False
    cage_opts.import_animations = False
    cage_opts.import_materials = False
    cage_opts.import_textures = False
    cage_opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    cage_opts.static_mesh_import_data.combine_meshes = True
    cage_opts.static_mesh_import_data.auto_generate_collision = False
    cage_task.options = cage_opts

    # 2) Import new SM_MineElevator_FloorHatch.fbx
    hatch_task = unreal.AssetImportTask()
    hatch_task.filename = os.path.join(DISK_DIR, "SM_MineElevator_FloorHatch.fbx")
    hatch_task.destination_path = UE_DIR
    hatch_task.destination_name = "SM_MineElevator_FloorHatch"
    hatch_task.replace_existing = True
    hatch_task.automated = True
    hatch_task.save = False

    hatch_opts = unreal.FbxImportUI()
    hatch_opts.import_mesh = True
    hatch_opts.import_as_skeletal = False
    hatch_opts.import_animations = False
    hatch_opts.import_materials = False
    hatch_opts.import_textures = False
    hatch_opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    hatch_opts.static_mesh_import_data.combine_meshes = True
    hatch_opts.static_mesh_import_data.auto_generate_collision = True
    hatch_task.options = hatch_opts

    asset_tools.import_asset_tasks([cage_task, hatch_task])

    # Apply materials & ComplexAsSimple collision on Cage
    sm_cage = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/SM_MineElevator_Cage")
    if not sm_cage:
        raise RuntimeError("Failed to load SM_MineElevator_Cage after re-import")

    if cage_mat:
        slots = sm_cage.get_editor_property("static_materials")
        for i in range(len(slots)):
            sm_cage.set_material(i, cage_mat)

    bs_cage = sm_cage.get_editor_property("body_setup")
    if bs_cage:
        bs_cage.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs_cage.modify()
    unreal.EditorAssetLibrary.save_asset(sm_cage.get_path_name(), only_if_is_dirty=False)
    print(f"[CAGE_UE5_OK] slots={len(sm_cage.get_editor_property('static_materials'))}")

    # Apply materials & clean box collision on FloorHatch
    sm_hatch = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/SM_MineElevator_FloorHatch")
    if not sm_hatch:
        raise RuntimeError("Failed to load SM_MineElevator_FloorHatch after import")

    h_slots = sm_hatch.get_editor_property("static_materials")
    for i, smat in enumerate(h_slots):
        slot_name = str(smat.get_editor_property("material_slot_name")).lower()
        mat_to_use = hazard_mat if ("hazard" in slot_name or i == 1) else steel_mat
        if mat_to_use:
            sm_hatch.set_material(i, mat_to_use)
            print(f"[HATCH_SLOT_{i}] name={slot_name} -> {mat_to_use.get_name()}")

    bs_hatch = sm_hatch.get_editor_property("body_setup")
    if bs_hatch:
        bs_hatch.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        agg = bs_hatch.get_editor_property("agg_geom")
        if agg:
            for attr in ("sphere_elems", "sphyl_elems", "convex_elems"):
                if hasattr(agg, attr):
                    agg.set_editor_property(attr, [])
            box = unreal.KBoxElem()
            box.set_editor_property("center", unreal.Vector(69.0, 0.0, 3.5))
            box.set_editor_property("rotation", unreal.Rotator(0.0, 0.0, 0.0))
            box.set_editor_property("x", 138.0)
            box.set_editor_property("y", 138.0)
            box.set_editor_property("z", 8.0)
            agg.set_editor_property("box_elems", [box])
            bs_hatch.set_editor_property("agg_geom", agg)
        bs_hatch.modify()

    unreal.EditorAssetLibrary.save_asset(sm_hatch.get_path_name(), only_if_is_dirty=False)
    print(f"[HATCH_UE5_OK] {sm_hatch.get_path_name()}")


if __name__ == "__main__":
    run()
