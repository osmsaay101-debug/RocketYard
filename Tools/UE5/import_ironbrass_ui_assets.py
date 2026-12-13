"""
Imports all 26 Iron & Brass AAA UI PNGs into /Game/UI/Theme/IronBrass/
with TC_EditorIcon, TEXTUREGROUP_UI, sRGB=True, TA_CLAMP.
Also builds M_UI_DualRing as the exact 270-degree floating concentric dual-arc gauge:
  - Sweeps 270 deg clockwise from 6 o'clock (bottom) -> 9 o'clock (left) -> 12 o'clock (top) -> 3 o'clock (right)
  - Bottom-right quadrant (3 o'clock -> 6 o'clock) is 100% OPEN & transparent so Slot 1 tucks right into it!
  - Outer Arc = Vibrant Green Health (HealthPct) in weathered dark-iron bezel
  - Inner Arc = Warm Golden-Yellow Stamina (StaminaPct) in weathered dark-iron bezel
  - Proper pow(srgb, 2.2) linear conversion so UE5 UI renders exact rich dark iron & vibrant arcs.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
IB_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "IronBrass")
UE_IB = "/Game/UI/Theme/IronBrass"
UE_CONCEPTC = "/Game/UI/Theme/ConceptC"


def build_270_dual_arc_mat(asset_tools):
    mat_path = f"{UE_CONCEPTC}/M_UI_DualRing"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_UI_DualRing", UE_CONCEPTC, unreal.Material, unreal.MaterialFactoryNew())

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

// UI UV: +X is right, +Y is down.
// Measure angle CLOCKWISE starting from 6 o'clock (0, +1):
//   6 o'clock (0, +1)  ->   0 deg
//   9 o'clock (-1, 0)  ->  90 deg
//  12 o'clock (0, -1)  -> 180 deg
//   3 o'clock (+1, 0)  -> 270 deg
//   Bottom-right quadrant (270..360 deg) is COMPLETELY OPEN & transparent!
float angCW = degrees(atan2(-p.x, p.y));
if (angCW < 0.0) angCW += 360.0;

// Arc spans 4 deg to 266 deg (262 deg clean sweep with flat crisp end-caps at 6 o'clock and 3 o'clock)
float aStart = 4.0;
float aEnd   = 266.0;
float t = saturate((angCW - aStart) / (aEnd - aStart));

// Housing angular mask (extends 3 deg beyond fill ends for dark iron end-caps)
float houseAng = smoothstep(aStart - 3.6, aStart - 2.4, angCW) * (1.0 - smoothstep(aEnd + 2.4, aEnd + 3.6, angCW));
float fillAng  = smoothstep(aStart - 0.8, aStart + 0.6, angCW) * (1.0 - smoothstep(aEnd - 0.6, aEnd + 0.8, angCW));

// Radial bands (concentric floating rings with dark iron frames and transparent gap in center):
// Outer Green Health Ring:   r in [0.382, 0.458], iron housing [0.362, 0.482]
// Inner Yellow Stamina Ring: r in [0.264, 0.336], iron housing [0.244, 0.358]
float outerHouse = smoothstep(0.360, 0.368, r) * (1.0 - smoothstep(0.478, 0.486, r)) * houseAng;
float innerHouse = smoothstep(0.244, 0.252, r) * (1.0 - smoothstep(0.354, 0.362, r)) * houseAng;
float housingMask = saturate(outerHouse + innerHouse);

// Outer dark outline on both rings for crisp painted contrast
float outerOutline = (smoothstep(0.470, 0.478, r) * (1.0 - smoothstep(0.484, 0.490, r))
                   +  smoothstep(0.238, 0.246, r) * (1.0 - smoothstep(0.252, 0.258, r))) * houseAng;

// Recessed dark tracks
float hpTrack = smoothstep(0.382, 0.389, r) * (1.0 - smoothstep(0.454, 0.461, r)) * fillAng;
float stTrack = smoothstep(0.266, 0.273, r) * (1.0 - smoothstep(0.332, 0.339, r)) * fillAng;

// Active fill masks (smooth anti-aliased tip)
float hpFill = hpTrack * (1.0 - smoothstep(HealthPct - 0.008, HealthPct + 0.003, t));
float stFill = stTrack * (1.0 - smoothstep(StaminaPct - 0.008, StaminaPct + 0.003, t));

// Metallic weathered dark-iron shading (sRGB space)
float sheen = 0.82 + 0.28 * saturate(0.5 - p.y * 1.1 - p.x * 0.4);
float3 srgbIron    = float3(0.22, 0.24, 0.26) * sheen;
float3 srgbDarkRim = float3(0.06, 0.07, 0.08);
float3 srgbTrack   = float3(0.09, 0.11, 0.12);

// Vibrant painted Emerald Green Health & Warm Golden-Yellow Stamina with radial highlight
float hpRadialHi = 0.86 + 0.24 * saturate(1.0 - abs((r - 0.422) / 0.036));
float stRadialHi = 0.86 + 0.24 * saturate(1.0 - abs((r - 0.300) / 0.032));
float3 srgbGreen  = lerp(float3(0.18, 0.68, 0.24), float3(0.44, 0.90, 0.34), t) * hpRadialHi;
float3 srgbYellow = lerp(float3(0.86, 0.56, 0.10), float3(0.99, 0.84, 0.26), t) * stRadialHi;

float3 srgb = srgbIron;
srgb = lerp(srgb, srgbTrack, saturate(hpTrack + stTrack));
srgb = lerp(srgb, srgbGreen, hpFill);
srgb = lerp(srgb, srgbYellow, stFill);
srgb = lerp(srgb, srgbDarkRim, saturate(outerOutline));

// Convert sRGB -> Linear accurately so UE5 Slate renders rich dark iron & vibrant green/gold!
float3 linearRgb = pow(saturate(srgb), 2.2);
float alpha = saturate(housingMask + outerOutline);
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
    print(f"[IB_DUALRING_270_OK] {mat.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    png_files = sorted([f for f in os.listdir(IB_DISK) if f.lower().endswith(".png")])
    tasks = []
    names = []
    for fname in png_files:
        name = os.path.splitext(fname)[0]
        names.append(name)
        t = unreal.AssetImportTask()
        t.filename = os.path.join(IB_DISK, fname)
        t.destination_path = UE_IB
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)

    if tasks:
        asset_tools.import_asset_tasks(tasks)

    for name in names:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_IB}/{name}")
        if tex:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
            tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
            unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
            print(f"[IB_TEX_SAVED] {name}")

    build_270_dual_arc_mat(asset_tools)
    print(f"[IRONBRASS_IMPORT_ALL_OK] count={len(names)}")


if __name__ == "__main__":
    run()
