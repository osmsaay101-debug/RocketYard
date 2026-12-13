import unreal

MAT_PATH = "/Game/Art/MineElevator/M_Shaft_GhostPreview"

def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    if unreal.EditorAssetLibrary.does_asset_exist(MAT_PATH):
        unreal.EditorAssetLibrary.delete_asset(MAT_PATH)

    mat = asset_tools.create_asset("M_Shaft_GhostPreview", "/Game/Art/MineElevator", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    # Soft rocket-teal translucent ghost hologram (~0.16 opacity so it's very see-through!)
    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(0.24, 0.72, 0.68, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 120)
    op.set_editor_property("r", 0.16)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    unreal.log("[GHOST_MAT_OK] M_Shaft_GhostPreview updated to subtle translucent opacity=0.16!")

if __name__ == "__main__":
    run()
