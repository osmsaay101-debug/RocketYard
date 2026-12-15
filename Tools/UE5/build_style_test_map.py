# Rocket Yard - builds Content/Maps/TestMaps/Map_StyleTest (F0-07).
# The same props stand in three rows so the art directions can be compared side by side:
#   A - current materials (mixed: flat tiling textures + AI atlases with baked light)
#   B - stylised low-poly: one flat palette colour per material slot with a soft top-to-bottom gradient
#   C - current textures pulled toward the palette: desaturated, tinted, no normal map
# Run (editor closed):
#   UnrealEditor.exe RocketYard.uproject -ExecCmds="py Tools/UE5/build_style_test_map.py" -unattended -nosplash -nosound
# Re-running rebuilds the map and the StyleTest materials. Palette values come from docs/STIL_REHBERI.md.

import unreal, math

MAP = "/Game/Maps/TestMaps/Map_StyleTest"
MAT_DIR = "/Game/Art/StyleTest"
SHOT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "StyleTest"

PALETTE = {
    "deniz":   "#126AA5", "kum":    "#E1C589", "cimen":   "#449336", "yaprak": "#267A2E",
    "kabuk":   "#573723", "tahta":  "#84502C", "kaya":    "#6B7175", "toprak": "#553822",
    "misir":   "#D8A82A", "metal":  "#7C8790", "pas":     "#9A5B34", "mahkum": "#E0662A",
    "gardiyan": "#2F4B71", "ten":   "#C6906E", "beyaz":   "#E9E4D8", "kirmizi": "#B8322A",
}

# (asset, default palette colour). Slot names / material names override with keywords below.
# The first four stand close together for the detail screenshot.
PROPS = [
    ("/Game/Art/Characters/Rigged/SK_Prisoner_V3_Clean", "mahkum"),
    ("/Game/Art/Characters/Rigged/SK_Guard_V3_Clean", "gardiyan"),
    ("/Game/Art/Props/Gameplay/SM_TradeCrate", "tahta"),
    ("/Game/Art/DormIsland/SM_BurnBarrel", "pas"),
    ("/Game/Art/Rocket/Interior/SM_Cabin_Chair", "metal"),
    ("/Game/Art/MapOverhaul/SM_RoadSignpost", "tahta"),
    ("/Game/Art/MapOverhaul/Farm/SM_Farm_DenseCornCluster", "misir"),
    ("/Game/Art/DormIsland/SM_Dorm_PalmTree", "yaprak"),
    ("/Game/Art/DormIsland/SM_Dorm_CliffRock_A", "kaya"),
]
KEYWORDS = [
    (("leaf", "leaves", "frond", "foliage", "palm_l", "crown"), "yaprak"),
    (("bark", "trunk", "stem"), "kabuk"),
    (("rock", "stone", "cliff"), "kaya"),
    (("wood", "plank", "crate", "sign"), "tahta"),
    (("metal", "steel", "iron", "chair_frame"), "metal"),
    (("corn", "cob", "husk"), "misir"),
    (("skin", "head", "face", "hand"), "ten"),
]
MAX_PROP_SIZE = 650.0   # cm; bigger props are scaled down so every row fits
ROW_Y = {"A": -3200.0, "B": 0.0, "C": 3200.0}
ROW_TITLE = {
    "A": "A - MEVCUT (karisik: duz doku + AI atlas)",
    "B": "B - STILIZE LOW-POLY: duz palet rengi + hafif gradyan (onerilen)",
    "C": "C - MEVCUT DOKU, PALETE CEKILMIS, NORMAL YOK",
}

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(s):
    unreal.log("STYLE " + str(s))


def lin(hexstr, a=1.0):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return unreal.LinearColor(c[0], c[1], c[2], a)


def fresh_asset(name, cls, factory):
    path = MAT_DIR + "/" + name
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return AT.create_asset(name, MAT_DIR, cls, factory)


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def build_flat_master():
    m = fresh_asset("M_StyleTest_Flat", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    col = expr(m, unreal.MaterialExpressionVectorParameter, -900, -100, parameter_name="Color",
               default_value=unreal.LinearColor(0.5, 0.5, 0.5, 1))
    nrm = expr(m, unreal.MaterialExpressionVertexNormalWS, -900, 150)
    mask = expr(m, unreal.MaterialExpressionComponentMask, -700, 150, r=False, g=False, b=True, a=False)
    half = expr(m, unreal.MaterialExpressionMultiply, -550, 150, const_b=0.5)
    up = expr(m, unreal.MaterialExpressionAdd, -420, 150, const_b=0.5)
    sat = expr(m, unreal.MaterialExpressionSaturate, -300, 150)
    dark = expr(m, unreal.MaterialExpressionMultiply, -550, -200, const_b=0.78)
    light = expr(m, unreal.MaterialExpressionMultiply, -550, -60, const_b=1.08)
    lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -200, -100)
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -200, 250, parameter_name="Roughness", default_value=0.85)
    spec = expr(m, unreal.MaterialExpressionConstant, -200, 350, r=0.25)
    MEL.connect_material_expressions(nrm, "", mask, "")
    MEL.connect_material_expressions(mask, "", half, "A")
    MEL.connect_material_expressions(half, "", up, "A")
    MEL.connect_material_expressions(up, "", sat, "")
    MEL.connect_material_expressions(col, "", dark, "A")
    MEL.connect_material_expressions(col, "", light, "A")
    MEL.connect_material_expressions(dark, "", lerp, "A")
    MEL.connect_material_expressions(light, "", lerp, "B")
    MEL.connect_material_expressions(sat, "", lerp, "Alpha")
    MEL.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def build_toned_master():
    m = fresh_asset("M_StyleTest_Toned", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    tex = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, -100, parameter_name="BaseTex",
               texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    des_amt = expr(m, unreal.MaterialExpressionScalarParameter, -900, 150, parameter_name="Desaturate", default_value=0.55)
    des = expr(m, unreal.MaterialExpressionDesaturation, -650, -50)
    tint = expr(m, unreal.MaterialExpressionVectorParameter, -650, 150, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    mul = expr(m, unreal.MaterialExpressionMultiply, -450, 0)
    gain = expr(m, unreal.MaterialExpressionScalarParameter, -450, 200, parameter_name="Gain", default_value=1.0)
    mul2 = expr(m, unreal.MaterialExpressionMultiply, -280, 0)
    rough = expr(m, unreal.MaterialExpressionScalarParameter, -280, 250, parameter_name="Roughness", default_value=0.8)
    MEL.connect_material_expressions(tex, "RGB", des, "")
    MEL.connect_material_expressions(des_amt, "", des, "Fraction")
    MEL.connect_material_expressions(des, "", mul, "A")
    MEL.connect_material_expressions(tint, "", mul, "B")
    MEL.connect_material_expressions(mul, "", mul2, "A")
    MEL.connect_material_expressions(gain, "", mul2, "B")
    MEL.connect_material_property(mul2, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


MI_CACHE = {}


def flat_mi(master, key):
    name = "MI_StyleTest_Flat_" + key
    if name in MI_CACHE:
        return MI_CACHE[name]
    mi = fresh_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_vector_parameter_value(mi, "Color", lin(PALETTE[key]))
    EAL.save_loaded_asset(mi)
    MI_CACHE[name] = mi
    return mi


def toned_mi(master, tex, key, label):
    name = "MI_StyleTest_Toned_" + label
    mi = fresh_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    if tex:
        MEL.set_material_instance_texture_parameter_value(mi, "BaseTex", tex)
    c = lin(PALETTE[key])
    # Tint toward the palette colour but keep the texture's own light/dark detail.
    lum = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b
    k = 0.45
    tint = unreal.LinearColor(1 - k + k * c.r / max(lum, 0.02) * 0.5, 1 - k + k * c.g / max(lum, 0.02) * 0.5,
                              1 - k + k * c.b / max(lum, 0.02) * 0.5, 1)
    MEL.set_material_instance_vector_parameter_value(mi, "Tint", tint)
    MEL.set_material_instance_scalar_parameter_value(mi, "Gain", 1.05 if tex else 1.0)
    if not tex:
        MEL.set_material_instance_vector_parameter_value(mi, "Tint", c)
    EAL.save_loaded_asset(mi)
    return mi


def base_color_texture(material):
    try:
        texs = MEL.get_used_textures(material)
    except Exception:
        return None
    best = None
    for t in texs:
        n = t.get_name().lower()
        if any(s in n for s in ("normal", "_n", "orm", "rough", "metal", "ao", "mask")) and not any(
                s in n for s in ("basecolor", "_bc", "albedo", "diffuse", "color")):
            continue
        if any(s in n for s in ("basecolor", "_bc", "albedo", "diffuse", "color")):
            return t
        best = best or t
    return best


def is_opaque(material):
    try:
        base = material.get_base_material() if hasattr(material, "get_base_material") else material
        return base.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_OPAQUE
    except Exception:
        return True


def slot_colour(default_key, slot_name, mat):
    text = (str(slot_name) + " " + (mat.get_name() if mat else "")).lower()
    for words, key in KEYWORDS:
        if any(w in text for w in words):
            return key
    return default_key


def mesh_slots(asset):
    if isinstance(asset, unreal.StaticMesh):
        return [(s.get_editor_property("material_slot_name"), s.get_editor_property("material_interface"))
                for s in asset.get_editor_property("static_materials")]
    return [(s.get_editor_property("material_slot_name"), s.get_editor_property("material_interface"))
            for s in asset.get_editor_property("materials")]


def spawn_prop(asset, loc, scale):
    if isinstance(asset, unreal.StaticMesh):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc)
        comp = a.static_mesh_component
        comp.set_static_mesh(asset)
    else:
        a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, loc)
        comp = a.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(asset) if hasattr(comp, "set_skeletal_mesh_asset") else comp.set_skeletal_mesh(asset)
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    return a, comp


def label(text, loc, size=70.0, colour=(0.08, 0.1, 0.22)):
    t = eas.spawn_actor_from_class(unreal.TextRenderActor, loc, unreal.Rotator(0, 0, -90))
    tr = t.text_render
    tr.set_text(text)
    tr.set_editor_property("world_size", size)
    tr.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_LEFT)
    tr.set_text_render_color(unreal.Color(r=int(colour[0] * 255), g=int(colour[1] * 255), b=int(colour[2] * 255), a=255))
    return t


def lighting():
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.Rotator(0, -42, 35))
    sun.light_component.set_editor_property("intensity", 8.0)
    try:
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
    except Exception:
        pass
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    sky.light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))


def ground(flat_master):
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    sand = flat_mi(flat_master, "kum")
    for row, y in ROW_Y.items():
        g = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(2600, y, 0))
        g.static_mesh_component.set_static_mesh(plane)
        g.set_actor_scale3d(unreal.Vector(70, 22, 1))
        g.static_mesh_component.set_material(0, sand)
    sea = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(2600, 0, -5))
    sea.static_mesh_component.set_static_mesh(plane)
    sea.set_actor_scale3d(unreal.Vector(200, 200, 1))
    sea.static_mesh_component.set_material(0, flat_mi(flat_master, "deniz"))


def capture(world, eye, target, name):
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, eye, unreal.MathLibrary.find_look_at_rotation(eye, target))
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("fov_angle", 60.0)
    for _ in range(4):
        cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, SHOT_DIR, name + ".png")
    eas.destroy_actor(cap)
    log("screenshot " + SHOT_DIR + "/" + name + ".png")


def main():
    if not EAL.does_directory_exist(MAT_DIR):
        EAL.make_directory(MAT_DIR)
    flat = build_flat_master()
    toned = build_toned_master()
    if EAL.does_asset_exist(MAP):
        EAL.delete_asset(MAP)
    les.new_level(MAP)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    try:
        world.get_world_settings().set_editor_property("default_game_mode", unreal.GameModeBase)
    except Exception as e:
        log("game mode override skipped: %s" % e)
    lighting()
    ground(flat)

    x = 0.0
    placed_x = []
    for path, default_key in PROPS:
        asset = unreal.load_asset(path)
        if not asset:
            log("missing " + path)
            continue
        bounds = asset.get_bounds() if hasattr(asset, "get_bounds") else None
        ext = bounds.box_extent if bounds else unreal.Vector(100, 100, 100)
        size = 2.0 * max(ext.x, ext.y, ext.z)
        scale = min(1.0, MAX_PROP_SIZE / max(size, 1.0))
        width = 2.0 * max(ext.x, ext.y) * scale
        x += width * 0.5 + 150.0
        slots = mesh_slots(asset)
        for row, y in ROW_Y.items():
            a, comp = spawn_prop(asset, unreal.Vector(x, y, 0), scale)
            a.set_actor_label("Style%s_%s" % (row, asset.get_name()))
            for i, (slot_name, mat) in enumerate(slots):
                key = slot_colour(default_key, slot_name, mat)
                if row == "A" or (mat and not is_opaque(mat)):
                    continue   # A keeps the current look; masked / translucent slots keep their own material
                if row == "B":
                    comp.set_material(i, flat_mi(flat, key))
                else:
                    comp.set_material(i, toned_mi(toned, base_color_texture(mat) if mat else None, key,
                                                  "%s_%d" % (asset.get_name(), i)))
        for y in ROW_Y.values():
            label(asset.get_name().replace("SM_", "").replace("SK_", ""), unreal.Vector(x + width * 0.5, y - 450, 5), 34)
        placed_x.append(x)
        log("placed %s scale %.2f slots %d" % (asset.get_name(), scale, len(slots)))
        x += width * 0.5
    for row, y in ROW_Y.items():
        # Cameras look toward +Y, so +X is screen-left and text runs toward -X.
        label(ROW_TITLE[row], unreal.Vector(x * 0.5 + 1500, y - 900, 30), 80, (0.55, 0.05, 0.03))

    start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-900, 0, 120), unreal.Rotator(0, 0, 0))
    centre = unreal.Vector(x * 0.5, 0, 100)
    les.save_current_level()
    capture(world, unreal.Vector(x * 0.5 - 4200, -9000, 4200), centre, "style_overview")
    near = (placed_x[0] + placed_x[3]) * 0.5 if len(placed_x) >= 4 else x * 0.5
    for row, y in ROW_Y.items():
        capture(world, unreal.Vector(x * 0.5, y - 3300, 900), unreal.Vector(x * 0.5, y, 120), "style_row_" + row)
        capture(world, unreal.Vector(near, y - 900, 260), unreal.Vector(near, y, 95), "style_detail_" + row)
    log("done: %s, %d props, x extent %.0f" % (MAP, len(PROPS), x))


try:
    main()
except Exception:
    import traceback
    log("ERROR " + traceback.format_exc().replace("\n", " | "))
unreal.SystemLibrary.quit_editor()
