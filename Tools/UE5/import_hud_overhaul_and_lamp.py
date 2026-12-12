"""Import SM_MineTimber_Lamp (+ M_MineLantern_Glow), import 7 new Concept C + A UI textures,
upgrade M_UI_DualRing to concentric Concept C arcs (Outer Green Health, Inner Yellow Stamina),
and build M_UI_RadialProgress for center crosshair shaft/ore progress.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
MINE_DISK_DIR = os.path.join(CONTENT_DIR, "Art", "MineElevator")
UI_DISK_DIR = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")

UE_MINE = "/Game/Art/MineElevator"
UE_UI = "/Game/UI/Theme/ConceptC"


def build_lantern_glow_mat(asset_tools):
    mat_path = f"{UE_MINE}/M_MineLantern_Glow"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_MineLantern_Glow", UE_MINE, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -100)
    col.set_editor_property("constant", unreal.LinearColor(1.0, 0.72, 0.25, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 80)
    em.set_editor_property("constant", unreal.LinearColor(4.5, 2.8, 0.75, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
    print(f"[LAMP_GLOW_MAT_OK] {mat.get_path_name()}")
    return mat


def import_lamp_mesh(asset_tools, glow_mat):
    fbx_path = os.path.join(MINE_DISK_DIR, "SM_MineTimber_Lamp.fbx")
    if not os.path.exists(fbx_path):
        raise RuntimeError(f"Missing lamp FBX: {fbx_path}")

    t = unreal.AssetImportTask()
    t.filename = fbx_path
    t.destination_path = UE_MINE
    t.destination_name = "SM_MineTimber_Lamp"
    t.replace_existing = True
    t.automated = True
    t.save = False

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    t.options = opts

    asset_tools.import_asset_tasks([t])

    sm_lamp = unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/SM_MineTimber_Lamp")
    if not sm_lamp:
        raise RuntimeError("Failed to load SM_MineTimber_Lamp")

    iron_mat = (
        unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/M_Shaft_RustyIron")
        or unreal.EditorAssetLibrary.load_asset(f"{UE_MINE}/M_Shaft_Steel")
    )
    slots = sm_lamp.get_editor_property("static_materials")
    for i, smat in enumerate(slots):
        sname = str(smat.get_editor_property("material_slot_name")).lower()
        mat = glow_mat if ("glow" in sname or i == 1) else iron_mat
        if mat:
            sm_lamp.set_material(i, mat)
            print(f"[LAMP_SLOT_{i}] {sname} -> {mat.get_name()}")

    unreal.EditorAssetLibrary.save_asset(sm_lamp.get_path_name(), only_if_is_dirty=False)
    print(f"[LAMP_UE5_OK] {sm_lamp.get_path_name()}")


def import_ui_textures(asset_tools):
    names = [
        "T_UI_RivetedPanel",
        "T_UI_HazardStamp",
        "T_UI_KeycapE",
        "T_Icon_Backpack",
        "T_Icon_Tallow",
        "T_Icon_Heart",
        "T_Icon_Bolt",
    ]
    tasks = []
    for name in names:
        png = os.path.join(UI_DISK_DIR, f"{name}.png")
        if not os.path.exists(png):
            raise RuntimeError(f"Missing UI PNG: {png}")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = UE_UI
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)

    asset_tools.import_asset_tasks(tasks)

    for name in names:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if tex:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
    print(f"[UI_TEX_OK] Imported {len(names)} textures")


def build_concentric_dual_ring_mat(asset_tools):
    """Exact Concept C Concentric Dual-Arc Ring:
      - Outer Green Arc  = HealthPct
      - Inner Yellow Arc = StaminaPct
      Both sweep 247 deg clockwise from bottom (6 o'clock) leaving bottom-right open for Heart & Bolt icons.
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
    p_st.set_editor_property("default_value", 1.0)

    hlsl = """
float2 p = UV - float2(0.5, 0.5);
float r = length(p);
float deg = degrees(atan2(p.y, p.x));
float cw = fmod(deg - 98.0 + 720.0, 360.0);
float arcSpan = 247.0;
float t = saturate(cw / arcSpan);

// Smooth angular mask for 247-degree arc
float angMask = smoothstep(0.0, 2.5, cw) * (1.0 - smoothstep(arcSpan - 2.5, arcSpan, cw));
// Dark steel rim caps at start/end of arc
float bezelMask = smoothstep(-2.0, 0.5, cw) * (1.0 - smoothstep(arcSpan - 0.5, arcSpan + 2.0, cw));

// Outer Health track + fill (r = 0.365 .. 0.452)
float outerFillRing = smoothstep(0.358, 0.368, r) * (1.0 - smoothstep(0.448, 0.458, r)) * angMask;
float outerBezel    = smoothstep(0.340, 0.350, r) * (1.0 - smoothstep(0.466, 0.476, r)) * bezelMask;

// Inner Stamina track + fill (r = 0.215 .. 0.300)
float innerFillRing = smoothstep(0.208, 0.218, r) * (1.0 - smoothstep(0.296, 0.306, r)) * angMask;
float innerBezel    = smoothstep(0.190, 0.200, r) * (1.0 - smoothstep(0.314, 0.324, r)) * bezelMask;

float hpActive = step(t, HealthPct);
float stActive = step(t, StaminaPct);

float3 steelCol  = float3(0.32, 0.35, 0.37);
float3 trackCol  = float3(0.11, 0.11, 0.12);
float3 greenCol  = lerp(float3(0.16, 0.72, 0.26), float3(0.32, 0.92, 0.36), t);
float3 yellowCol = lerp(float3(0.88, 0.65, 0.12), float3(0.98, 0.84, 0.20), t);

float3 outerCol = lerp(trackCol, greenCol, hpActive);
float3 innerCol = lerp(trackCol, yellowCol, stActive);

float alpha = saturate(max(outerBezel, innerBezel));
float3 rgb = steelCol * alpha;
rgb = lerp(rgb, outerCol, outerFillRing);
rgb = lerp(rgb, innerCol, innerFillRing);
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
    print(f"[DUAL_RING_CONCENTRIC_OK] {mat.get_path_name()}")


def build_radial_progress_mat(asset_tools):
    """Concept C center crosshair circular mustard-gold progress ring."""
    mat_path = f"{UE_UI}/M_UI_RadialProgress"
    mat = unreal.EditorAssetLibrary.load_asset(mat_path)
    if not mat or not isinstance(mat, unreal.Material):
        if mat:
            unreal.EditorAssetLibrary.delete_asset(mat_path)
        mat = asset_tools.create_asset("M_UI_RadialProgress", UE_UI, unreal.Material, unreal.MaterialFactoryNew())

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, -80)
    p_prog = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -640, 80)
    p_prog.set_editor_property("parameter_name", unreal.Name("ProgressPct"))
    p_prog.set_editor_property("default_value", 0.5)

    hlsl = """
float2 p = UV - float2(0.5, 0.5);
float r = length(p);
float bezel = smoothstep(0.325, 0.335, r) * (1.0 - smoothstep(0.465, 0.475, r));
float track = smoothstep(0.350, 0.360, r) * (1.0 - smoothstep(0.440, 0.450, r));

float deg = degrees(atan2(p.y, p.x));
float cw = fmod(deg + 90.0 + 720.0, 360.0) / 360.0;
float fillMask = step(cw, ProgressPct);

float3 steelCol = float3(0.36, 0.39, 0.41);
float3 trackCol = float3(0.11, 0.11, 0.12);
float3 goldCol  = lerp(float3(0.90, 0.68, 0.14), float3(1.00, 0.85, 0.24), cw);
float3 ringCol  = lerp(trackCol, goldCol, fillMask);
float3 rgb      = lerp(steelCol, ringCol, track);
return float4(rgb, bezel * 0.94);
"""
    cust = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -320, 0)
    cust.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl.strip())

    in_uv = unreal.CustomInput(); in_uv.set_editor_property("input_name", unreal.Name("UV"))
    in_pr = unreal.CustomInput(); in_pr.set_editor_property("input_name", unreal.Name("ProgressPct"))
    cust.set_editor_property("inputs", [in_uv, in_pr])

    mel.connect_material_expressions(uv, "", cust, "UV")
    mel.connect_material_expressions(p_prog, "", cust, "ProgressPct")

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
    print(f"[RADIAL_PROG_MAT_OK] {mat.get_path_name()}")


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    glow_mat = build_lantern_glow_mat(asset_tools)
    import_lamp_mesh(asset_tools, glow_mat)
    import_ui_textures(asset_tools)
    build_concentric_dual_ring_mat(asset_tools)
    build_radial_progress_mat(asset_tools)


if __name__ == "__main__":
    run()
