"""Import all 17 Concept C Hurda-Pop HUD & Inventory icons into /Game/UI/Theme/ConceptC
and create the real-time radial Dual-Ring UI Material M_UI_DualRing (Left = Green Health, Right = Yellow Stamina).
"""

import glob
import os
import unreal

DISK_DIR = os.path.join(unreal.Paths.project_content_dir(), "UI", "Theme", "ConceptC")
UE_DIR = "/Game/UI/Theme/ConceptC"


def build_dual_ring_material():
    mat_path = f"{UE_DIR}/M_UI_DualRing"
    if unreal.EditorAssetLibrary.does_asset_exist(mat_path):
        unreal.EditorAssetLibrary.delete_asset(mat_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset("M_UI_DualRing", UE_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, -120)
    p_hp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 20)
    p_hp.set_editor_property("parameter_name", unreal.Name("HealthPct"))
    p_hp.set_editor_property("default_value", 1.0)

    p_st = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 140)
    p_st.set_editor_property("parameter_name", unreal.Name("StaminaPct"))
    p_st.set_editor_property("default_value", 1.0)

    # Custom HLSL node outputs RGBA (RGB = bright green left / mustard yellow right, A = crisp AA ring mask)
    hlsl = """
float2 p = UV - float2(0.5, 0.5);
float r = length(p);
float ring = smoothstep(0.265, 0.280, r) * (1.0 - smoothstep(0.375, 0.390, r));
// Vertical divider gap at x near 0
float gap = smoothstep(0.014, 0.022, abs(p.x));
// Progress from bottom (y=+0.5 -> t=0) to top (y=-0.5 -> t=1)
float t = clamp((0.39 - p.y) / 0.78, 0.0, 1.0);
float isRight = step(0.0, p.x);
float fill = lerp(step(t, HealthPct), step(t, StaminaPct), isRight);
float3 greenCol = float3(0.18, 0.78, 0.34);
float3 yellowCol = float3(0.95, 0.78, 0.14);
float3 bgCol = float3(0.10, 0.09, 0.08);
float3 activeCol = lerp(greenCol, yellowCol, isRight);
float3 finalCol = lerp(bgCol, activeCol, fill);
float alpha = ring * gap;
return float4(finalCol, alpha);
"""
    cust = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -320, 0)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl.strip())

    in_uv = unreal.CustomInput(); in_uv.set_editor_property("input_name", unreal.Name("UV"))
    in_hp = unreal.CustomInput(); in_hp.set_editor_property("input_name", unreal.Name("HealthPct"))
    in_st = unreal.CustomInput(); in_st.set_editor_property("input_name", unreal.Name("StaminaPct"))
    cust.set_editor_property("inputs", [in_uv, in_hp, in_st])

    mel.connect_material_expressions(uv, "", cust, "UV")
    mel.connect_material_expressions(p_hp, "", cust, "HealthPct")
    mel.connect_material_expressions(p_st, "", cust, "StaminaPct")

    # Mask RGB -> Final Color (MP_EMISSIVE_COLOR in MD_UI) and A -> Opacity
    mask_rgb = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -120, -60)
    mask_rgb.set_editor_property("r", True); mask_rgb.set_editor_property("g", True); mask_rgb.set_editor_property("b", True); mask_rgb.set_editor_property("a", False)
    mel.connect_material_expressions(cust, "", mask_rgb, "")
    mel.connect_material_property(mask_rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mask_a = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -120, 80)
    mask_a.set_editor_property("r", False); mask_a.set_editor_property("g", False); mask_a.set_editor_property("b", False); mask_a.set_editor_property("a", True)
    mel.connect_material_expressions(cust, "", mask_a, "")
    mel.connect_material_property(mask_a, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"[DUAL_RING_MAT_OK] {mat.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    pngs = sorted(glob.glob(os.path.join(DISK_DIR, "*.png")))
    imported = []
    for p in pngs:
        name = os.path.splitext(os.path.basename(p))[0]
        t = unreal.AssetImportTask()
        t.filename = p
        t.destination_path = UE_DIR
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        asset_tools.import_asset_tasks([t])
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_DIR}/{name}")
        if tex:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
            imported.append(name)

    build_dual_ring_material()
    print(f"[HUD_C_IMPORT_OK] Imported {len(imported)} UI textures + M_UI_DualRing!")


if __name__ == "__main__":
    run()
