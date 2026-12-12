"""Create translucent red 'GIRILMEZ' shaft barrier material M_Shaft_NoEntryBarrier in UE5."""

import unreal

UE_DIR = "/Game/Art/MineElevator"


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_path = f"{UE_DIR}/M_Shaft_NoEntryBarrier"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_Shaft_NoEntryBarrier", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -140)
    col.set_editor_property("constant", unreal.LinearColor(0.85, 0.06, 0.05, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 40)
    em.set_editor_property("constant", unreal.LinearColor(0.90, 0.09, 0.06, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 220)
    op.set_editor_property("r", 0.36)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"[BARRIER_MAT_OK] {mat.get_path_name()}")


if __name__ == "__main__":
    run()
