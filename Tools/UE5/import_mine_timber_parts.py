"""Import SM_MineTimber_Post & SM_MineTimber_Beam and rebuild M_Shaft_GhostPreview
as a true The Forest-style ultra-transparent Fresnel blueprint material with
UsedWithInstancedStaticMeshes = True!
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
MINE_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
UE_DIR = "/Game/Art/MineElevator"


def import_part(asset_tools, name, mat_map):
    fbx_path = os.path.join(MINE_DIR, f"{name}.fbx")
    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = UE_DIR
    task.destination_name = name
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

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/{name}")
    if not sm:
        raise RuntimeError(f"Failed to import {name}")

    slots = list(sm.get_editor_property("static_materials") or [])
    for idx, s in enumerate(slots):
        sname = str(s.get_editor_property("material_slot_name"))
        matched = mat_map.get(sname, mat_map["M_MineSupport_Wood"])
        if matched:
            sm.set_material(idx, matched)
    sm.modify()
    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[TIMBER_PART_UE5_OK] {name} slots={len(slots)}")


def rebuild_forest_ghost_material(asset_tools):
    mat_path = f"{UE_DIR}/M_Shaft_GhostPreview"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)

    mat = asset_tools.create_asset("M_Shaft_GhostPreview", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    # CRITICAL: allow this translucent material to render on UInstancedStaticMeshComponent!
    try:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    except Exception as e:
        unreal.log_warning(f"used_with_instanced_static_meshes warning: {e}")

    # Soft pale-cyan/white The Forest blueprint glow
    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -160)
    col.set_editor_property("constant", unreal.LinearColor(0.55, 0.88, 1.0, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    # Fresnel edge-only transparency: center=0.03 (nearly invisible), edges=0.22 (crisp ghost outline!)
    fres = mel.create_material_expression(mat, unreal.MaterialExpressionFresnel, -560, 120)
    fres.set_editor_property("exponent", 2.6)
    fres.set_editor_property("base_reflect_fraction", 0.02)

    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -260, 120)
    lerp.set_editor_property("const_a", 0.03)
    lerp.set_editor_property("const_b", 0.22)
    mel.connect_material_expressions(fres, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    unreal.log("[FOREST_GHOST_MAT_OK] M_Shaft_GhostPreview rebuilt (ISM=True, Fresnel opacity 0.03..0.22)!")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_map = {
        "M_MineSupport_Wood": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_Wood"),
        "M_MineSupport_Iron": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_Iron"),
        "M_MineSupport_WoodDk": unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/M_MineSupport_WoodDk"),
    }
    import_part(asset_tools, "SM_MineTimber_Post", mat_map)
    import_part(asset_tools, "SM_MineTimber_Beam", mat_map)
    rebuild_forest_ghost_material(asset_tools)


if __name__ == "__main__":
    run()
