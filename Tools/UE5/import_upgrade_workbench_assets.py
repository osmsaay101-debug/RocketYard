"""
Imports T_UI_IB_UpgradeBackdrop into /Game/UI/Theme/IronBrass/
and creates M_UI_ItemPreview3D (MD_UI, BLEND_TRANSLUCENT) that renders
AItemUpgradePreviewStage's SCS_SceneColorHDR RenderTarget2D with razor-sharp transparent alpha!
"""

import os
import shutil
import unreal

SRC_BG = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\upgrade_workbench_bg_1797154414763.jpg"
CONTENT_DIR = unreal.Paths.project_content_dir()
IB_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "IronBrass")
os.makedirs(IB_DISK, exist_ok=True)
DST_BG = os.path.join(IB_DISK, "T_UI_IB_UpgradeBackdrop.jpg")

UE_IB = "/Game/UI/Theme/IronBrass"


def build_item_preview_mat(asset_tools):
    mat_path = f"{UE_IB}/M_UI_ItemPreview3D"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_UI_ItemPreview3D", UE_IB, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    tex_param = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -560, 0)
    tex_param.set_editor_property("parameter_name", unreal.Name("PreviewRT"))
    tex_param.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    default_tex = unreal.EditorAssetLibrary.load_asset("/Engine/EngineResources/DefaultTexture")
    if not default_tex:
        default_tex = unreal.EditorAssetLibrary.load_asset(f"{UE_IB}/T_UI_IB_SlotNormal")
    if default_tex:
        tex_param.set_editor_property("texture", default_tex)
        print(f"[UPGRADE_MAT_DEFAULTTEX] {default_tex.get_path_name()}")

    # SCS_SceneColorSceneDepth writes RGB = lit HDR color, A = SceneDepth in cm!
    # Our 3D tool sits at ~50..250cm from camera; empty background has depth > 5000cm (65504).
    hlsl = """
float op = step(5.0, DepthCm) * (1.0 - smoothstep(420.0, 520.0, DepthCm));
float3 hdr = max(ColorRGB, 0.0);
float3 mapped = hdr / (hdr + 0.50);
mapped = pow(saturate(mapped * 1.45), 0.95);
return float4(mapped, op);
"""
    cust = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -280, 0)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl.strip())

    in_rgb = unreal.CustomInput()
    in_rgb.set_editor_property("input_name", unreal.Name("ColorRGB"))
    in_a = unreal.CustomInput()
    in_a.set_editor_property("input_name", unreal.Name("DepthCm"))
    cust.set_editor_property("inputs", [in_rgb, in_a])

    c1 = mel.connect_material_expressions(tex_param, "", cust, "ColorRGB")
    c2 = mel.connect_material_expressions(tex_param, "A", cust, "DepthCm")
    print(f"[UPGRADE_MAT_CONNECT] RGB={c1} A={c2}")

    mask_rgb = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -100, -60)
    mask_rgb.set_editor_property("r", True); mask_rgb.set_editor_property("g", True); mask_rgb.set_editor_property("b", True); mask_rgb.set_editor_property("a", False)
    mel.connect_material_expressions(cust, "", mask_rgb, "")
    mel.connect_material_property(mask_rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mask_a = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -100, 80)
    mask_a.set_editor_property("r", False); mask_a.set_editor_property("g", False); mask_a.set_editor_property("b", False); mask_a.set_editor_property("a", True)
    mel.connect_material_expressions(cust, "", mask_a, "")
    mel.connect_material_property(mask_a, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"[UPGRADE_MAT_OK] {mat.get_path_name()}")


def run():
    shutil.copy2(SRC_BG, DST_BG)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    t = unreal.AssetImportTask()
    t.filename = DST_BG
    t.destination_path = UE_IB
    t.destination_name = "T_UI_IB_UpgradeBackdrop"
    t.replace_existing = True
    t.automated = True
    t.save = False
    asset_tools.import_asset_tasks([t])

    tex = unreal.EditorAssetLibrary.load_asset(f"{UE_IB}/T_UI_IB_UpgradeBackdrop")
    if tex:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        print(f"[UPGRADE_BG_OK] {tex.get_path_name()}")

    build_item_preview_mat(asset_tools)
    print("[UPGRADE_ASSETS_ALL_OK]")


if __name__ == "__main__":
    run()
