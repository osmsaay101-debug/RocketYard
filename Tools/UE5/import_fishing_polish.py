"""
Import Step 3 fishing polish assets into UE5:
- Re-import SM_Tool_FishingRod (cleaned of static outer reel cap & crank)
- Import SM_FishingRod_Reel (+ materials) into /Game/Art/Tools/
- Import SM_Item_Tallow & SM_Item_FishMeat (+ materials) into /Game/Art/Fishing/
- Import T_Icon_FishMeat, T_UI_FishDialFrame, T_UI_FishDialNeedle into /Game/UI/Theme/ConceptC/
- Build M_UI_FishTensionDial (semi-circular Concept C speedometer tension arc shader)
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
TOOLS_DISK = os.path.join(CONTENT_DIR, "Art", "Tools")
FISH_DISK = os.path.join(CONTENT_DIR, "Art", "Fishing")
UI_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")

UE_TOOLS = "/Game/Art/Tools"
UE_FISH = "/Game/Art/Fishing"
UE_UI = "/Game/UI/Theme/ConceptC"


def build_import_task(filename, dest_path, dest_name, import_mats=False, gen_col=True):
    t = unreal.AssetImportTask()
    t.filename = filename
    t.destination_path = dest_path
    t.destination_name = dest_name
    t.replace_existing = True
    t.automated = True
    t.save = False
    if filename.lower().endswith(".fbx"):
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = import_mats
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = gen_col
        t.options = opts
    return t


def build_fish_tension_dial_mat(asset_tools):
    """Semi-circular 180-deg speedometer arc aligned to 512x288 T_UI_FishDialFrame (center UV 0.5, 244/288)."""
    mat_path = f"{UE_UI}/M_UI_FishTensionDial"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_UI_FishTensionDial", UE_UI, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -680, -140)
    tm = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -680, -20)

    p_needle = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -680, 100)
    p_needle.set_editor_property("parameter_name", unreal.Name("NeedleVal"))
    p_needle.set_editor_property("default_value", 0.5)

    p_danger = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -680, 220)
    p_danger.set_editor_property("parameter_name", unreal.Name("DangerPct"))
    p_danger.set_editor_property("default_value", 0.0)

    # G-92: the green part, wider with a better rod (AFishingBobber::GetBandLow / GetBandHigh)
    p_low = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -680, 340)
    p_low.set_editor_property("parameter_name", unreal.Name("BandLow"))
    p_low.set_editor_property("default_value", 0.32)
    p_high = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -680, 460)
    p_high.set_editor_property("parameter_name", unreal.Name("BandHigh"))
    p_high.set_editor_property("default_value", 0.68)

    hlsl = """
// Aligned to 512x288 Dial Frame (pivot at (256, 244) -> UV (0.5, 0.84722))
float2 p = float2((UV.x - 0.5) * 1.777778, UV.y - 0.847222);
float r = length(p);
float upper = 1.0 - smoothstep(0.0, 0.035, p.y);

// Angle 0 at left (-X, slow), 0.5 at top (-Y, sweet), 1 at right (+X, fast)
float rawAng = atan2(max(0.0, -p.y), p.x);
float t = saturate(1.0 - (rawAng / 3.14159265));

// Outer Gauge Arc Track: r in [0.515 .. 0.740] (matches 148..213 px out of 288)
float band = smoothstep(0.505, 0.520, r) * (1.0 - smoothstep(0.730, 0.745, r)) * upper;

// Sweet spot BandLow .. BandHigh
float slowMask  = 1.0 - smoothstep(BandLow - 0.007, BandLow + 0.007, t);
float fastMask  = smoothstep(BandHigh - 0.007, BandHigh + 0.007, t);
float sweetMask = saturate(1.0 - slowMask - fastMask);

// Zone colors
float3 slowCol  = float3(0.66, 0.14, 0.12);
float3 sweetCol = float3(0.16, 0.78, 0.34);
float3 fastCol  = float3(0.84, 0.24, 0.14);
float3 baseCol  = slowCol * slowMask + sweetCol * sweetMask + fastCol * fastMask;

// Crisp gold boundary dividers at both ends of it
float divL = exp(-abs(t - BandLow) * 160.0);
float divR = exp(-abs(t - BandHigh) * 160.0);
baseCol = lerp(baseCol, float3(1.0, 0.86, 0.30), saturate(divL + divR));

// Spotlight glow directly behind active needle angle
float beam = exp(-abs(t - NeedleVal) * 24.0);
bool bInSweet = (NeedleVal >= BandLow && NeedleVal <= BandHigh);
float3 activeTint = bInSweet ? float3(0.35, 1.0, 0.55) : float3(1.0, 0.32, 0.20);
float3 col = baseCol * 0.68 + activeTint * (beam * 0.72);

// Danger warning pulse along outer edge when Tension/DangerPct is high
float pulse = 0.55 + 0.45 * sin(TimeSec * 12.0);
float outerRimGlow = smoothstep(0.68, 0.74, r) * DangerPct * pulse * upper;
col = lerp(col, float3(1.0, 0.16, 0.12), saturate(outerRimGlow * 0.85));

// Subtle metallic gradient shading across radial thickness
float radShade = 0.85 + 0.15 * sin(((r - 0.515) / 0.225) * 3.14159);
col *= radShade;

float alpha = saturate(band * 0.92 + outerRimGlow * 0.35);
return float4(col, alpha);
"""
    cust = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -320, 0)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl.strip())

    in_uv = unreal.CustomInput(); in_uv.set_editor_property("input_name", unreal.Name("UV"))
    in_tm = unreal.CustomInput(); in_tm.set_editor_property("input_name", unreal.Name("TimeSec"))
    in_nd = unreal.CustomInput(); in_nd.set_editor_property("input_name", unreal.Name("NeedleVal"))
    in_dg = unreal.CustomInput(); in_dg.set_editor_property("input_name", unreal.Name("DangerPct"))
    in_lo = unreal.CustomInput(); in_lo.set_editor_property("input_name", unreal.Name("BandLow"))
    in_hi = unreal.CustomInput(); in_hi.set_editor_property("input_name", unreal.Name("BandHigh"))
    cust.set_editor_property("inputs", [in_uv, in_tm, in_nd, in_dg, in_lo, in_hi])

    mel.connect_material_expressions(uv, "", cust, "UV")
    mel.connect_material_expressions(tm, "", cust, "TimeSec")
    mel.connect_material_expressions(p_needle, "", cust, "NeedleVal")
    mel.connect_material_expressions(p_danger, "", cust, "DangerPct")
    mel.connect_material_expressions(p_low, "", cust, "BandLow")
    mel.connect_material_expressions(p_high, "", cust, "BandHigh")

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
    print(f"[DIAL_MAT_OK] {mat.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    tasks = [
        # Re-import cleaned rod keeping existing M_SM_Tool_FishingRod material
        build_import_task(os.path.join(TOOLS_DISK, "SM_Tool_FishingRod.fbx"), UE_TOOLS, "SM_Tool_FishingRod", import_mats=False, gen_col=False),
        # Import new spinning reel & crank with its materials
        build_import_task(os.path.join(TOOLS_DISK, "SM_FishingRod_Reel.fbx"), UE_TOOLS, "SM_FishingRod_Reel", import_mats=True, gen_col=False),
        # Import new 3D drop meshes
        build_import_task(os.path.join(FISH_DISK, "SM_Item_Tallow.fbx"), UE_FISH, "SM_Item_Tallow", import_mats=True, gen_col=True),
        build_import_task(os.path.join(FISH_DISK, "SM_Item_FishMeat.fbx"), UE_FISH, "SM_Item_FishMeat", import_mats=True, gen_col=True),
        # Import new Concept C UI PNGs
        build_import_task(os.path.join(UI_DISK, "T_Icon_FishMeat.png"), UE_UI, "T_Icon_FishMeat"),
        build_import_task(os.path.join(UI_DISK, "T_UI_FishDialFrame.png"), UE_UI, "T_UI_FishDialFrame"),
        build_import_task(os.path.join(UI_DISK, "T_UI_FishDialNeedle.png"), UE_UI, "T_UI_FishDialNeedle"),
    ]

    for t in tasks:
        if not os.path.exists(t.filename):
            raise RuntimeError(f"Missing import source file: {t.filename}")

    asset_tools.import_asset_tasks(tasks)

    # Restore SM_Tool_FishingRod existing material just in case
    sm_rod = unreal.EditorAssetLibrary.load_asset(f"{UE_TOOLS}/SM_Tool_FishingRod")
    m_rod = unreal.EditorAssetLibrary.load_asset(f"{UE_TOOLS}/M_SM_Tool_FishingRod")
    if sm_rod and m_rod:
        sm_rod.set_material(0, m_rod)
        unreal.EditorAssetLibrary.save_asset(sm_rod.get_path_name(), only_if_is_dirty=False)

    for p in [f"{UE_TOOLS}/SM_FishingRod_Reel", f"{UE_FISH}/SM_Item_Tallow", f"{UE_FISH}/SM_Item_FishMeat"]:
        sm = unreal.EditorAssetLibrary.load_asset(p)
        if not sm:
            raise RuntimeError(f"Failed to load imported mesh: {p}")
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
        print(f"[MESH_SAVED] {p} mats={len(sm.get_editor_property('static_materials'))}")

    for name in ["T_Icon_FishMeat", "T_UI_FishDialFrame", "T_UI_FishDialNeedle"]:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if not tex:
            raise RuntimeError(f"Failed to load texture: {UE_UI}/{name}")
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        print(f"[TEX_SAVED] {tex.get_path_name()}")

    build_fish_tension_dial_mat(asset_tools)

    unreal.EditorAssetLibrary.save_directory(UE_TOOLS, only_if_is_dirty=False, recursive=True)
    unreal.EditorAssetLibrary.save_directory(UE_FISH, only_if_is_dirty=False, recursive=True)
    unreal.EditorAssetLibrary.save_directory(UE_UI, only_if_is_dirty=False, recursive=True)
    print("[FISHING_POLISH_IMPORT_OK]")


if __name__ == "__main__":
    run()
