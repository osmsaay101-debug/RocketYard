import os
import unreal

PROJECT_ROOT = r"C:\Users\NGT\.gemini\antigravity\scratch\RocketYard"
TEX_DIR = os.path.join(PROJECT_ROOT, "Content", "Art", "Characters", "Prisoner", "Textures")
DEST_PKG_PATH = "/Game/Art/Characters/Prisoner/Textures"
MAT_PKG_PATH = "/Game/Art/Characters/Prisoner"
MAT_NAME = "M_Prisoner_Master"
SK_PATH = "/Game/Art/Characters/Prisoner/SK_Prisoner"
UI_MAT_PKG_PATH = "/Game/UI"
UI_MAT_NAME = "M_UI_CharacterPreview"


def import_texture(file_name, asset_name, is_normal=False, is_srgb=True):
    src_file = os.path.join(TEX_DIR, file_name)
    if not os.path.exists(src_file):
        raise RuntimeError(f"Missing texture file: {src_file}")

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", src_file)
    task.set_editor_property("destination_path", DEST_PKG_PATH)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", True)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    asset_path = f"{DEST_PKG_PATH}/{asset_name}"
    tex = unreal.EditorAssetLibrary.load_asset(asset_path)
    if tex is None:
        raise RuntimeError(f"Failed to load imported texture: {asset_path}")

    if is_normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif not is_srgb:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("srgb", True)

    unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)
    return tex


def get_or_create_material(pkg_path, mat_name):
    full_path = f"{pkg_path}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
        unreal.MaterialEditingLibrary.delete_all_material_expressions(mat)
        return mat, full_path

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    factory = unreal.MaterialFactoryNew()
    mat = asset_tools.create_asset(mat_name, pkg_path, unreal.Material, factory)
    if mat is None:
        raise RuntimeError(f"Failed to create material: {full_path}")
    return mat, full_path


def setup_ui_preview_material(sample_rt_fallback):
    ui_mat, ui_mat_path = get_or_create_material(UI_MAT_PKG_PATH, UI_MAT_NAME)
    ui_mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    ui_mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)

    mel = unreal.MaterialEditingLibrary
    param = mel.create_material_expression(ui_mat, unreal.MaterialExpressionTextureSampleParameter2D, -300, 0)
    param.set_editor_property("parameter_name", "PreviewRT")
    param.texture = sample_rt_fallback
    mel.connect_material_property(param, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(ui_mat)
    unreal.EditorAssetLibrary.save_asset(ui_mat_path, only_if_is_dirty=False)
    unreal.log(f"ROCKETYARD_UI_MAT_OK path={ui_mat_path}")


def main():
    tex_base = import_texture("T_Prisoner_BaseColor.jpg", "T_Prisoner_BaseColor", is_normal=False, is_srgb=True)
    tex_normal = import_texture("T_Prisoner_Normal.jpeg", "T_Prisoner_Normal", is_normal=True, is_srgb=False)
    tex_rough = import_texture("T_Prisoner_Roughness.jpeg", "T_Prisoner_Roughness", is_normal=False, is_srgb=False)
    tex_metal = import_texture("T_Prisoner_Metallic.jpeg", "T_Prisoner_Metallic", is_normal=False, is_srgb=False)

    mat, mat_full_path = get_or_create_material(MAT_PKG_PATH, MAT_NAME)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    mel = unreal.MaterialEditingLibrary

    s_base = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, -300)
    s_base.texture = tex_base
    s_base.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mel.connect_material_property(s_base, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    s_metal = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, -50)
    s_metal.texture = tex_metal
    s_metal.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_property(s_metal, "R", unreal.MaterialProperty.MP_METALLIC)

    s_rough = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, 200)
    s_rough.texture = tex_rough
    s_rough.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_property(s_rough, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    s_nrm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, 450)
    s_nrm.texture = tex_normal
    s_nrm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mel.connect_material_property(s_nrm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat_full_path, only_if_is_dirty=False)

    setup_ui_preview_material(tex_base)

    sk_mesh = unreal.EditorAssetLibrary.load_asset(SK_PATH)
    if sk_mesh is None:
        raise RuntimeError(f"Failed to load skeletal mesh: {SK_PATH}")

    old_materials = sk_mesh.get_editor_property("materials")
    new_materials = []
    for old_slot in old_materials:
        slot_name = old_slot.get_editor_property("material_slot_name")
        new_slot = unreal.SkeletalMaterial()
        new_slot.set_editor_property("material_interface", mat)
        new_slot.set_editor_property("material_slot_name", slot_name)
        new_materials.append(new_slot)
    sk_mesh.set_editor_property("materials", new_materials)

    unreal.EditorAssetLibrary.save_asset(SK_PATH, only_if_is_dirty=False)

    verify_sk = unreal.EditorAssetLibrary.load_asset(SK_PATH)
    verify_mats = verify_sk.get_editor_property("materials")
    assigned = [m.get_editor_property("material_interface").get_path_name() for m in verify_mats]
    unreal.log(f"ROCKETYARD_PBR_OK slots={len(verify_mats)} assigned={assigned}")


if __name__ == "__main__":
    main()
