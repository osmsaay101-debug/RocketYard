"""
Re-import repaired watertight SM_Boat_Casino.fbx into /Game/Art/Ships/Boat_Casino/SM_Boat_Casino,
set two_sided=True on M_SM_Boat_Casino_PBR, create & bind MI_Casino_SealWood / MI_Casino_SealBrass
to the new watertight seal slots, and enforce CTF_USE_COMPLEX_AS_SIMPLE walkable collision.
"""
import unreal

ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EDITOR_ASSET = unreal.EditorAssetLibrary
MAT_EDIT = unreal.MaterialEditingLibrary

_RY_ROOT = __import__("os").path.normpath(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FBX_PATH = __import__("os").path.join(_RY_ROOT, "SourceArt", r"Art\Ships\Boat_Casino\SM_Boat_Casino.fbx")
PKG_DIR = "/Game/Art/Ships/Boat_Casino"


def make_solid_mat(name, rgb, metallic, roughness):
    path = f"{PKG_DIR}/{name}"
    if EDITOR_ASSET.does_asset_exist(path):
        mat = unreal.load_asset(path)
        MAT_EDIT.delete_all_material_expressions(mat)
    else:
        mat = ASSET_TOOLS.create_asset(name, PKG_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    c = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    c.constant = unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)
    MAT_EDIT.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 60)
    m.r = float(metallic)
    MAT_EDIT.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    r = MAT_EDIT.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 140)
    r.r = float(roughness)
    MAT_EDIT.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MAT_EDIT.recompile_material(mat)
    EDITOR_ASSET.save_loaded_asset(mat)
    return mat


def main():
    # 1. Ensure existing M_SM_Boat_Casino_PBR is two-sided so no thin wall ever backface-culls
    hull_mat = unreal.load_asset(f"{PKG_DIR}/M_SM_Boat_Casino_PBR")
    if hull_mat:
        hull_mat.set_editor_property("two_sided", True)
        MAT_EDIT.recompile_material(hull_mat)
        EDITOR_ASSET.save_loaded_asset(hull_mat)
        unreal.log("[MAT] Set M_SM_Boat_Casino_PBR two_sided=True")

    mat_wood = make_solid_mat("MI_Casino_SealWood", (0.18, 0.095, 0.045), 0.0, 0.52)
    mat_brass = make_solid_mat("MI_Casino_SealBrass", (0.72, 0.52, 0.18), 0.88, 0.28)

    # 2. Re-import repaired SM_Boat_Casino.fbx
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    opts.static_mesh_import_data.convert_scene = True

    task = unreal.AssetImportTask()
    task.filename = FBX_PATH
    task.destination_path = PKG_DIR
    task.destination_name = "SM_Boat_Casino"
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = opts
    ASSET_TOOLS.import_asset_tasks([task])

    mesh = unreal.load_asset(f"{PKG_DIR}/SM_Boat_Casino")
    if not mesh:
        unreal.log_error("[ERR] Failed to re-import SM_Boat_Casino")
        return

    # 3. Bind materials by slot name + enforce walkable complex collision
    sms = mesh.get_editor_property("static_materials")
    for i, sm in enumerate(sms):
        sname = str(sm.material_slot_name)
        if "SealBrass" in sname:
            mesh.set_material(i, mat_brass)
        elif "SealWood" in sname:
            mesh.set_material(i, mat_wood)
        elif hull_mat:
            mesh.set_material(i, hull_mat)
        unreal.log(f"[SLOT] {i}: {sname}")

    body_setup = mesh.get_editor_property("body_setup")
    if body_setup:
        body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    EDITOR_ASSET.save_loaded_asset(mesh)
    b = mesh.get_bounding_box()
    sz = b.max - b.min
    unreal.log(f"[DONE] SM_Boat_Casino repaired & saved! size=({sz.x:.1f},{sz.y:.1f},{sz.z:.1f})cm")


if __name__ == "__main__":
    main()
