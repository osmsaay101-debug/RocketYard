"""
Imports all 16 detailed 3D tool upgrade attachment FBX meshes into /Game/Art/Tools/Upgrades/
and creates rich PBR materials (DarkSteel, AntiqueBrass, LeatherGrip, EmissiveAmber, EmissiveCyan)
so they shine both in the 360-degree Upgrade Workbench and in the player's hand!
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
FBX_DIR = os.path.join(CONTENT_DIR, "Art", "Tools", "Upgrades")
UE_DIR = "/Game/Art/Tools/Upgrades"


def ensure_pbr_mat(asset_tools, name, base_rgb, metallic, roughness, emissive_rgb=None, emissive_mult=0.0):
    mat_path = f"{UE_DIR}/{name}"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        mat = asset_tools.create_asset(name, UE_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    c_base = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    c_base.set_editor_property("constant", unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    mel.connect_material_property(c_base, "", unreal.MaterialProperty.MP_BASE_COLOR)

    c_met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -20)
    c_met.set_editor_property("r", metallic)
    mel.connect_material_property(c_met, "", unreal.MaterialProperty.MP_METALLIC)

    c_rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 60)
    c_rgh.set_editor_property("r", roughness)
    mel.connect_material_property(c_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive_rgb and emissive_mult > 0.0:
        c_em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 160)
        c_em.set_editor_property("constant", unreal.LinearColor(
            emissive_rgb[0] * emissive_mult,
            emissive_rgb[1] * emissive_mult,
            emissive_rgb[2] * emissive_mult, 1.0))
        mel.connect_material_property(c_em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    mats = {
        "M_Upg_DarkSteel":    ensure_pbr_mat(asset_tools, "M_Upg_DarkSteel",    (0.08, 0.095, 0.115), 0.92, 0.32),
        "M_Upg_AntiqueBrass": ensure_pbr_mat(asset_tools, "M_Upg_AntiqueBrass", (0.68, 0.44, 0.12),   0.95, 0.26),
        "M_Upg_LeatherGrip":  ensure_pbr_mat(asset_tools, "M_Upg_LeatherGrip",  (0.14, 0.06, 0.025),  0.04, 0.76),
        "M_Upg_EmissiveAmber":ensure_pbr_mat(asset_tools, "M_Upg_EmissiveAmber",(0.98, 0.56, 0.08),   0.10, 0.18, (1.0, 0.55, 0.08), 6.0),
        "M_Upg_EmissiveCyan": ensure_pbr_mat(asset_tools, "M_Upg_EmissiveCyan", (0.10, 0.86, 0.92),   0.10, 0.18, (0.12, 0.90, 0.98), 6.0),
    }

    fbx_files = sorted([f for f in os.listdir(FBX_DIR) if f.lower().endswith(".fbx")])
    tasks = []
    names = []
    for fname in fbx_files:
        name = os.path.splitext(fname)[0]
        names.append(name)
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = False

        t = unreal.AssetImportTask()
        t.filename = os.path.join(FBX_DIR, fname)
        t.destination_path = UE_DIR
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        t.options = opts
        tasks.append(t)

    if tasks:
        asset_tools.import_asset_tasks(tasks)

    # Bind our crisp PBR materials cleanly to every mesh slot by material slot name
    for name in names:
        sm = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/{name}")
        if sm and isinstance(sm, unreal.StaticMesh):
            sm_mats = sm.get_editor_property("static_materials")
            for idx, sm_mat in enumerate(sm_mats):
                slot_name = str(sm_mat.material_slot_name)
                for mat_key, mat_obj in mats.items():
                    if mat_key in slot_name:
                        sm.set_material(idx, mat_obj)
                        break
            unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)

    unreal.log(f"[UPG_IMPORT_16_OK] count={len(names)}")


if __name__ == "__main__":
    run()
