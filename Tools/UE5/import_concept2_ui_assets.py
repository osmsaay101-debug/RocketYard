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
float angFromBottom = degrees(atan2(abs(p.x), p.y)); // 0 at bottom, 90 at sides, 180 at top

// Arc spans from 36 deg (bottom gap) up to 174 deg (top 12-o'clock gap)
float spanLo = 36.0;
float spanHi = 174.0;
float t = saturate((angFromBottom - spanLo) / (spanHi - spanLo));
float arcAngMask = smoothstep(spanLo - 1.2, spanLo + 1.2, angFromBottom) * (1.0 - smoothstep(spanHi - 1.2, spanHi + 1.2, angFromBottom));

// Radial zones matching Concept 2 proportions:
// Thick dark gunmetal outer housing + recessed track + sleek glowing arc + thin metallic inner ring + deep obsidian center disc
float outerDisc    = 1.0 - smoothstep(0.490, 0.498, r);
float outerRimDark = smoothstep(0.480, 0.490, r) * outerDisc;
float outerHiBevel = smoothstep(0.466, 0.476, r) * (1.0 - smoothstep(0.478, 0.486, r));
float steelHousing = smoothstep(0.422, 0.432, r) * outerDisc;
float trackZone    = smoothstep(0.354, 0.362, r) * (1.0 - smoothstep(0.424, 0.432, r));
float arcCore      = smoothstep(0.372, 0.380, r) * (1.0 - smoothstep(0.408, 0.416, r)) * arcAngMask;
float arcGlow      = exp(-pow((r - 0.394) / 0.032, 2.0)) * arcAngMask;
float innerRim     = smoothstep(0.344, 0.352, r) * (1.0 - smoothstep(0.356, 0.364, r));
float centerDisc   = 1.0 - smoothstep(0.344, 0.352, r);

// Metallic brushed sheen (top-left light source) in sRGB space
float sheen = 0.78 + 0.30 * saturate(0.55 - p.y * 1.15 - p.x * 0.45);
float3 srgbSteel   = float3(0.16, 0.195, 0.23) * sheen;
float3 srgbBevelHi = float3(0.36, 0.42, 0.48) * saturate(0.65 - p.y * 1.4);
float3 srgbDarkRim = float3(0.05, 0.065, 0.08);
float3 srgbTrack   = float3(0.065, 0.085, 0.105);
float3 srgbCenter  = float3(0.070, 0.092, 0.115) * (0.90 + 0.16 * saturate(0.4 - p.y));
float3 srgbInRim   = float3(0.24, 0.29, 0.34);

// Left = Health (Vibrant Cyan-Teal), Right = Stamina (Rich Warm Amber)
float isLeft = step(p.x, 0.0);
float hpOn = 1.0 - smoothstep(HealthPct - 0.012, HealthPct + 0.004, t);
float stOn = 1.0 - smoothstep(StaminaPct - 0.012, StaminaPct + 0.004, t);

float3 srgbCyan  = lerp(float3(0.14, 0.78, 0.82), float3(0.34, 0.95, 0.98), t);
float3 srgbAmber = lerp(float3(0.86, 0.52, 0.12), float3(0.98, 0.74, 0.24), t);

float activeMask = lerp(stOn, hpOn, isLeft);
float3 activeSrgb = lerp(srgbAmber, srgbCyan, isLeft);

// Combine in sRGB then convert accurately to Linear (pow 2.2) so UE5 UI renders exact Concept 2 dark gunmetal!
float3 srgb = lerp(srgbTrack, srgbSteel, steelHousing);
srgb = lerp(srgb, srgbBevelHi, outerHiBevel * 0.65);
srgb = lerp(srgb, srgbDarkRim, outerRimDark);
srgb = lerp(srgb, srgbCenter, centerDisc);
srgb = lerp(srgb, srgbInRim, innerRim);
// Soft neon glow inside track + crisp core arc
srgb += activeSrgb * (arcGlow * activeMask * 0.28 * trackZone);
srgb = lerp(srgb, activeSrgb, arcCore * activeMask);

float3 linearRgb = pow(saturate(srgb), 2.2);
float alpha = outerDisc * lerp(0.95, 0.99, steelHousing);
return float4(linearRgb, alpha);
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

    if os.path.exists(FONT_TTF) and not unreal.EditorAssetLibrary.does_asset_exist(f"{UE_FONTS}/FF_RocketYard_Clean"):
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
