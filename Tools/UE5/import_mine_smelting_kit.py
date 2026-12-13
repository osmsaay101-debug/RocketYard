"""Import SM_MineFurnace, SM_MineOreNode_Iron, SM_MineTimber_MetalBrace, SM_MineSoilChunk
+ T_Icon_IronOre & T_Icon_MetalSupport into UE5 with clean Hurda-Pop materials.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
MINE_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
UI_DIR = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")
UE_MINE = "/Game/Art/MineElevator"
UE_UI = "/Game/UI/Theme/ConceptC"


def make_mat(asset_tools, name, color, metallic=0.0, roughness=0.85, emissive=None):
    path = f"{UE_MINE}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    mat = asset_tools.create_asset(name, UE_MINE, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    try:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    except Exception:
        pass
    c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    c.set_editor_property("constant", unreal.LinearColor(*color))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    m.set_editor_property("r", metallic)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 140)
    r.set_editor_property("r", roughness)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emissive:
        e = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 260)
        e.set_editor_property("constant", unreal.LinearColor(*emissive))
        mel.connect_material_property(e, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    return mat


def import_mesh(asset_tools, name, mat_map):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(MINE_DIR, f"{name}.fbx")
    task.destination_path = UE_MINE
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

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/{name}")
    if not sm:
        raise RuntimeError(f"Failed to import {name}")
    slots = list(sm.get_editor_property("static_materials") or [])
    for idx, s in enumerate(slots):
        sname = str(s.get_editor_property("material_slot_name"))
        m = mat_map.get(sname)
        if m:
            sm.set_material(idx, m)
    sm.modify()
    unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
    unreal.log(f"[SMELT_UE5_OK] {name} slots={len(slots)}")


def import_ui_icon(asset_tools, name):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(UI_DIR, f"{name}.png")
    task.destination_path = UE_UI
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    asset_tools.import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
    if tex:
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("srgb", True)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        unreal.log(f"[SMELT_ICON_OK] {name}")


def run():
    at = unreal.AssetToolsHelpers.get_asset_tools()
    mat_map = {
        "M_Furnace_Stone":   make_mat(at, "M_Furnace_Stone",   (0.24, 0.22, 0.21, 1.0), 0.05, 0.92),
        "M_Furnace_StoneDk": make_mat(at, "M_Furnace_StoneDk", (0.15, 0.14, 0.13, 1.0), 0.06, 0.94),
        "M_Furnace_Iron":    make_mat(at, "M_Furnace_Iron",    (0.18, 0.16, 0.15, 1.0), 0.80, 0.48),
        "M_Furnace_Ember":   make_mat(at, "M_Furnace_Ember",   (0.95, 0.34, 0.05, 1.0), 0.0,  0.40, (2.4, 0.78, 0.08, 1.0)),
        "M_OreNode_Rock":    make_mat(at, "M_OreNode_Rock",    (0.20, 0.19, 0.19, 1.0), 0.08, 0.90),
        "M_OreNode_Iron":    make_mat(at, "M_OreNode_Iron",    (0.62, 0.42, 0.26, 1.0), 0.85, 0.34, (0.38, 0.20, 0.06, 1.0)),
        "M_MineSupport_Iron":   unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/M_MineSupport_Iron"),
        "M_MineSupport_WoodDk": unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/M_MineSupport_WoodDk"),
        "M_MineBlock_Dirt":     unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/M_MineBlock_Dirt"),
    }
    for name in ("SM_MineFurnace", "SM_MineOreNode_Iron", "SM_MineTimber_MetalBrace", "SM_MineSoilChunk"):
        import_mesh(at, name, mat_map)
    for icon in ("T_Icon_IronOre", "T_Icon_MetalSupport"):
        import_ui_icon(at, icon)
    unreal.log("[SMELT_KIT_ALL_IMPORTED]")


if __name__ == "__main__":
    run()
