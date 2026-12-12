"""
Imports Concept 2 Industrial Steel & Frosted Glass UI textures + BarlowCondensed-SemiBold font
AND rebuilds M_UI_DualRing to match Concept 2's exact brushed-steel split circular gauge
(Left Cyan-Teal Health arc + Right Warm-Amber Stamina arc + frosted dark center disc).
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
UI_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")
FONT_TTF = os.path.join(UI_DISK, "Fonts", "BarlowCondensed-SemiBold.ttf")

UE_UI = "/Game/UI/Theme/ConceptC"
UE_FONTS = "/Game/UI/Theme/ConceptC/Fonts"

TEX_NAMES = [
    "T_UI_C2_SteelPanel",
    "T_UI_C2_SubFrame",
    "T_UI_C2_TealHeader",
    "T_UI_C2_CrimsonHeader",
]


def build_concept2_dual_ring_mat(asset_tools):
    """Concept 2 Split Dual-Arc Brushed-Steel Circular Gauge:
    - Left Arc  (Cyan-Teal #38CBD4): HealthPct, sweeps bottom-left -> top (12 o'clock)
    - Right Arc (Warm Amber #E8A63C): StaminaPct, sweeps bottom-right -> top (12 o'clock)
    - Sleek brushed gunmetal outer ring + frosted dark center circle
    """
    mat_path = f"{UE_UI}/M_UI_DualRing"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_UI_DualRing", UE_UI, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, -120)
    p_hp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 20)
    p_hp.set_editor_property("parameter_name", unreal.Name("HealthPct"))
    p_hp.set_editor_property("default_value", 1.0)

    p_st = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 140)
    p_st.set_editor_property("parameter_name", unreal.Name("StaminaPct"))
    p_st.set_editor_property("default_value", 0.85)

    hlsl = """
float2 p = UV - float2(0.5, 0.5);
float r = length(p);
// UI UV: +Y is down, -Y is up. Angle from bottom (6 o'clock, +Y):
// Left half has p.x < 0, Right half has p.x >= 0.
// Compute angle from bottom (0 deg at 6 o'clock, 180 deg at 12 o'clock)
float angFromBottom = degrees(atan2(abs(p.x), p.y)); // 0 at bottom, 90 at sides, 180 at top

// Arc spans from 34 deg (bottom gap for icons) up to 174 deg (top 12-o'clock gap)
float spanLo = 34.0;
float spanHi = 174.0;
float t = saturate((angFromBottom - spanLo) / (spanHi - spanLo));
float arcAngMask = smoothstep(spanLo - 1.5, spanLo + 1.5, angFromBottom) * (1.0 - smoothstep(spanHi - 1.5, spanHi + 1.5, angFromBottom));

// Radial zones
float outerDisc  = 1.0 - smoothstep(0.486, 0.496, r);
float steelRim   = smoothstep(0.432, 0.440, r) * outerDisc;
float outerEdge  = smoothstep(0.478, 0.488, r) * outerDisc;
float arcRing    = smoothstep(0.352, 0.362, r) * (1.0 - smoothstep(0.422, 0.432, r)) * arcAngMask;
float innerRim   = smoothstep(0.340, 0.348, r) * (1.0 - smoothstep(0.354, 0.360, r));
float centerDisc = 1.0 - smoothstep(0.340, 0.348, r);

// Metallic shading on outer bezel
float sheen = 0.80 + 0.25 * saturate(0.5 - p.y * 1.4);
float3 steelCol = float3(0.28, 0.33, 0.38) * sheen;
float3 darkEdge = float3(0.07, 0.09, 0.11);
float3 trackCol = float3(0.11, 0.14, 0.17);
float3 centerCol = float3(0.10, 0.13, 0.16);

// Left = Health (Cyan-Teal), Right = Stamina (Warm Amber)
float isLeft = step(p.x, 0.0);
float hpOn = step(t, HealthPct);
float stOn = step(t, StaminaPct);

float3 cyanCol  = lerp(float3(0.18, 0.72, 0.78), float3(0.36, 0.92, 0.96), t);
float3 amberCol = lerp(float3(0.84, 0.54, 0.16), float3(0.98, 0.76, 0.30), t);

float3 leftArcCol  = lerp(trackCol, cyanCol, hpOn);
float3 rightArcCol = lerp(trackCol, amberCol, stOn);
float3 arcCol = lerp(rightArcCol, leftArcCol, isLeft);

// Combine layers cleanly
float3 rgb = lerp(trackCol, steelCol, steelRim);
rgb = lerp(rgb, darkEdge, outerEdge);
rgb = lerp(rgb, centerCol, centerDisc);
rgb = lerp(rgb, float3(0.34, 0.40, 0.46), innerRim);
rgb = lerp(rgb, arcCol, arcRing);

float alpha = outerDisc * lerp(0.92, 0.98, steelRim);
return float4(rgb, alpha);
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
    print(f"[C2_DUALRING_OK] {mat.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []

    for name in TEX_NAMES:
        png = os.path.join(UI_DISK, f"{name}.png")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = UE_UI
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)

    if os.path.exists(FONT_TTF):
        ft = unreal.AssetImportTask()
        ft.filename = FONT_TTF
        ft.destination_path = UE_FONTS
        ft.destination_name = "FF_RocketYard_Clean"
        ft.replace_existing = True
        ft.automated = True
        ft.save = False
        tasks.append(ft)

    asset_tools.import_asset_tasks(tasks)

    for name in TEX_NAMES:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if tex:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
            tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
            unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
            print(f"[C2_TEX_SAVED] {name}")

    ff = unreal.EditorAssetLibrary.load_asset(f"{UE_FONTS}/FF_RocketYard_Clean")
    if ff:
        unreal.EditorAssetLibrary.save_asset(ff.get_path_name(), only_if_is_dirty=False)
        print(f"[C2_FONT_SAVED] {ff.get_path_name()}")

    build_concept2_dual_ring_mat(asset_tools)
    print("[CONCEPT2_IMPORT_OK]")


if __name__ == "__main__":
    run()
