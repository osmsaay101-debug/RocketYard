"""
G-126: the smoking things, the clips of the body and the bar's picture (Tools/Blender/build_smoking_g126.py, build_smoking_anims_g126.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_smoking_g126.py [props] [clips] [icon] [check] [mats]"
  (nothing = all; mats = only the textures and materials)

  /Game/Art/Props/Smoking        SM_Cigarette, SM_Cigarette_Butt, SM_CigPack_{Samsun,Maltepe,RoketGold,Mentol}, SM_Lighter, SM_Lighter_Flame,
                                 M_Cigarette, MI_Cigarette_Butt, MI_Lighter (on M_Dorm_Baked), M_Lighter_Flame, their textures; the packs wear MI_Canteen_Goods
  /Game/Art/Characters/Rigged    Anim_Prisoner_V3_Smoke_*
  /Game/UI/Theme/IronBrass       T_Icon_IB_Cigarette

M_Cigarette, custom primitive data: 0 = left (1 new .. 0 only the filter and a rest), 1 = lit, 2 = draw. M_Lighter_Flame: 0 = size.
Everything is written over, never deleted: UCOMP_Smoking holds it. A material that stands already only gets the new code of its Custom nodes.
"""
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC, DEST = ROOT + "SourceArt/Art/Props/Smoking/", "/Game/Art/Props/Smoking"
RIG, UI = "/Game/Art/Characters/Rigged", "/Game/UI/Theme/IronBrass"
EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC, TG = unreal.TextureCompressionSettings, unreal.TextureGroup
BRANDS = ("Samsun", "Maltepe", "RoketGold", "Mentol")
# mesh: ((share of the triangles or None = a file of its own, size on the screen), ..)
MESHES = {"SM_Cigarette": ((1, 1.0), (None, .035), (None, .009)), "SM_Cigarette_Butt": ((1, 1.0), (.30, .020), (.10, .006)),
          "SM_Lighter": ((1, 1.0), (.35, .060), (.10, .018)), "SM_Lighter_Flame": ((1, 1.0), (None, .030))}
MESHES.update({"SM_CigPack_" + b: ((1, 1.0), (.40, .070), (.12, .020)) for b in BRANDS})
SECONDS = {"Hold": 3.0, "Draw": 2.0, "TakeOut": 1.0, "Light": 1.5, "Blow": 1.2, "Cough": 1.4, "Flick": .7}
SECONDS.update({k + "_Zargana": SECONDS[k] for k in ("Draw", "Light", "Blow", "Cough")})

# The paper is pulled down by its tip. Burn = UV1: x moves with the tip, y cm above 0.12 below the paper's end (the ash)
MOVE = """
float s = (1 - saturate(Left)) * 6.4 * (1 - Lies);
return float3(0, 0, -Burn.x * s - Burn.y * (1 - saturate(max(Lit, Lies))));
"""
# Where the picture is read, so that the paper burns away and is not squeezed; Along = cm from the burning end, Paper = cm from the filter's end
READ = """
float s = (1 - saturate(Left)) * 6.4 * (1 - Lies);
float wall = UV.y > 0.1975 ? 1 : 0;
float2 at = UV + float2(0, wall * Burn.x * s * 0.8 / 11.2);
float z0 = (1 - UV.y) / 0.8 * 11.2;
Paper = z0 - Burn.x * s;
Along = 11.2 - z0 - s * (1 - Burn.x);
float ash = Burn.y - 0.12;
Edge = wall > 0 ? float2(UV.x * 2, Paper * 0.32) : float2(UV.x * 2, ash * 0.55 + 0.37);
Creep = Edge * float2(1.5, 1.6) + float2(0.03, -0.09) * Time;
return at;
"""
FIRE = """
float wall = UV.y > 0.1975 ? 1 : 0;
float isAsh = (UV.y > 0.1 && UV.y <= 0.1975) || (UV.y <= 0.1 && UV.x > 0.48 && UV.x < 0.72) ? 1 : 0;
float disc = UV.y <= 0.1 && UV.x > 0.23 && UV.x < 0.47 ? 1 : 0;
float lit = saturate(Lit), draw = saturate(Draw), burnt = max(lit, Lies);
float e = Along - (Noise.r - 0.5) * 0.34;
float scorch = burnt * wall * pow(smoothstep(0.80, 0.02, e), 1.6), black = burnt * wall * smoothstep(0.17, 0.07, e);
float3 col = Base * lerp(float3(1, 1, 1), float3(0.42, 0.22, 0.09), scorch);
col = lerp(col, float3(0.012, 0.010, 0.009), max(black, disc * burnt * 0.9));
float h = max(Burn.y - 0.12, 0);
float a = h + (Noise.r - 0.5) * 0.30;
col = lerp(col, col * float3(0.16, 0.13, 0.12), isAsh * smoothstep(0.34, 0.02, a));
float cells = 0.35 + 0.65 * Cells.g, breath = 0.80 + 0.20 * sin(Time * 2.3) * Cells.b + 0.14 * draw * sin(Time * 17.0 + Cells.r * 9.0);
float coal = wall * smoothstep(0.075, 0.005, e) + isAsh * smoothstep(0.10 + 0.34 * draw, 0.0, a) * lerp(0.75, 1.0, draw);
float through = wall * draw * smoothstep(0.55, 0.05, e) * 0.10;
float3 hot = lerp(float3(1.0, 0.085, 0.012), float3(1.0, 0.17, 0.018), saturate(draw * cells * 1.25));
Glow = lit * hot * (coal * cells * (Idle + Drawn * draw) * breath + through * Drawn);
Rough = lerp(Orm.g, 0.97, max(max(black, scorch * 0.6), isAsh));
Metal = Orm.b * (1 - isAsh);
return col;
"""
SWAY = """
float t = saturate(1 - UV.y), s = saturate(Size);
float p = dot(Where, float3(0.13, 0.17, 0.05));
float high = 1 + 0.10 * sin(Time * 19 + p) + 0.07 * sin(Time * 31 + p * 2);
float3 to = float3(At.xy * s, At.z * s * high);
to.xy += s * t * t * float2(0.16 * sin(Time * 9 + p) + 0.07 * sin(Time * 23 - t * 4), 0.12 * sin(Time * 12.5 + 1 + p) + 0.06 * sin(Time * 27 - t * 5));
return to - At;
"""
BURN = """
float t = saturate(1 - UV.y);
float f = saturate(abs(dot(normalize(N), normalize(V))));
float core = smoothstep(0.30, 0.95, f) * smoothstep(0.10, 0.34, t) * smoothstep(1.0, 0.55, t);
float3 col = lerp(float3(1.0, 0.25, 0.03), float3(1.0, 0.72, 0.28), core);
float base = smoothstep(0.24, 0.02, t);
col = lerp(col * lerp(0.7, 1.0, core), float3(0.10, 0.22, 1.0) * 0.55, base);
Alpha = saturate(smoothstep(0.05, 0.55, f) * lerp(0.92, 0.42, base) * smoothstep(1.0, 0.86, t));
return col * Bright;
"""


def log(m):
    unreal.log_warning("VV [G126] " + m)


def bring(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    assert a and t.get_editor_property("imported_object_paths"), name
    return a


def picture(name):
    t = bring(SRC + "Textures/%s.png" % name, DEST, name)
    kind = name.rsplit("_", 1)[-1]
    srgb, how, group = {"BC": (True, TC.TC_DEFAULT, TG.TEXTUREGROUP_WORLD), "N": (False, TC.TC_NORMALMAP, TG.TEXTUREGROUP_WORLD_NORMAL_MAP)}.get(kind, (False, TC.TC_MASKS, TG.TEXTUREGROUP_WORLD))
    for k, v in (("srgb", srgb), ("compression_settings", how), ("lod_group", group)):
        t.set_editor_property(k, v)
    EAL.save_asset(DEST + "/" + name, only_if_is_dirty=False)
    return t


# ---- materials ------------------------------------------------------------------------------------------------------
class Graph:
    def __init__(self, name, **props):
        self.path, self.y = DEST + "/" + name, -600
        self.m = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -1200 + 260 * min(len(links), 3), self.y)
        self.y += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def data(self, i, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=v, use_custom_primitive_data=True, primitive_data_index=i)

    def tex(self, name, texture, kind, *links):
        return self.node("TextureSampleParameter2D", *links, parameter_name=name, texture=texture, sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))

    def custom(self, title, code, size, outs, *links):
        kind = lambda n: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)
        c = self.node("Custom", code=code, output_type=kind(size), description=title)
        ins, extra = [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind(n))
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), (title, name)
        return c

    def to_world(self, n):
        return self.node("Transform", ("", n, ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop

    def save(self):
        MEL.layout_material_expressions(self.m)
        done(self.m, self.path)
        return self.m


def done(m, path):
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    log("%s: pixel %d, vertex %d instructions, %d samplers" % (path.rsplit("/", 1)[-1], s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers))


def again(name, codes, start):
    """It stands already and the game's class holds it: only the code of its Custom nodes and the starting values change"""
    path = DEST + "/" + name
    if not EAL.does_asset_exist(path):
        return None
    m = unreal.load_asset(path)
    left, seen = dict(codes), set()
    todo = [MEL.get_material_property_input_node(m, p) for p in (P.MP_BASE_COLOR, P.MP_EMISSIVE_COLOR, P.MP_WORLD_POSITION_OFFSET)]
    while todo:
        n = todo.pop()
        if not n or n.get_path_name() in seen:
            continue
        seen.add(n.get_path_name())
        if isinstance(n, unreal.MaterialExpressionCustom) and n.get_editor_property("description") in left:
            n.set_editor_property("code", left.pop(n.get_editor_property("description")))
        if isinstance(n, unreal.MaterialExpressionParameter) and str(n.get_editor_property("parameter_name")) in start:
            n.set_editor_property("default_value", start[str(n.get_editor_property("parameter_name"))])
        todo += list(MEL.get_inputs_for_material_expression(m, n))
    assert not left, left.keys()
    done(m, path)
    return m


CIG_START, FLAME_START = {"Idle": 1.6, "Drawn": 6.0}, {"Bright": 9.0}


def m_cigarette(t):
    m = again("M_Cigarette", {"Move": MOVE, "Read": READ, "Fire": FIRE}, CIG_START)
    if m:
        return m
    g = Graph("M_Cigarette")
    uv, burn, time = g.node("TextureCoordinate", coordinate_index=0), g.node("TextureCoordinate", coordinate_index=1), g.node("Time")
    left, lit, draw = g.data(0, "Left", 1.0), g.data(1, "Lit", 0.0), g.data(2, "Draw", 0.0)
    lies = g.node("ScalarParameter", parameter_name="Lies", default_value=0.0)                     # 1: the butt on the ground, nothing moves
    read = g.custom("Read", READ, 2, (("Along", 1), ("Paper", 1), ("Edge", 2), ("Creep", 2)), ("UV", uv, ""), ("Burn", burn, ""), ("Left", left, ""), ("Lies", lies, ""), ("Time", time, ""))
    pic = {k: g.tex(k, t[k], kind, ("UVs", read, "return")) for k, kind in (("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))}
    ragged, cells = (g.node("TextureSample", ("UVs", read, pin), texture=t["Edge"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS) for pin in ("Edge", "Creep"))
    fire = g.custom("Fire", FIRE, 3, (("Glow", 3), ("Rough", 1), ("Metal", 1)), ("Base", pic["BC"], "RGB"), ("Orm", pic["ORM"], "RGB"), ("Noise", ragged, "RGB"), ("Cells", cells, "RGB"),
                    ("UV", uv, ""), ("Burn", burn, ""), ("Along", read, "Along"), ("Lit", lit, ""), ("Draw", draw, ""), ("Lies", lies, ""), ("Time", time, ""),
                    ("Idle", g.node("ScalarParameter", parameter_name="Idle", default_value=CIG_START["Idle"]), ""), ("Drawn", g.node("ScalarParameter", parameter_name="Drawn", default_value=CIG_START["Drawn"]), ""))
    g.out(fire, "BASE_COLOR", "return")
    g.out(fire, "EMISSIVE_COLOR", "Glow")
    g.out(fire, "ROUGHNESS", "Rough")
    g.out(fire, "METALLIC", "Metal")
    g.out(pic["ORM"], "AMBIENT_OCCLUSION", "R")
    g.out(pic["N"], "NORMAL", "RGB")
    g.out(g.to_world(g.custom("Move", MOVE, 3, (), ("Burn", burn, ""), ("Left", left, ""), ("Lit", lit, ""), ("Lies", lies, ""))), "WORLD_POSITION_OFFSET")
    return g.save()


def m_flame():
    m = again("M_Lighter_Flame", {"Sway": SWAY, "Burn": BURN}, FLAME_START)
    if m:
        return m
    g = Graph("M_Lighter_Flame", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    uv, time = g.node("TextureCoordinate"), g.node("Time")
    burn = g.custom("Burn", BURN, 3, (("Alpha", 1),), ("UV", uv, ""), ("N", g.node("VertexNormalWS"), ""), ("V", g.node("CameraVectorWS"), ""),
                    ("Bright", g.node("ScalarParameter", parameter_name="Bright", default_value=FLAME_START["Bright"]), ""))
    g.out(burn, "EMISSIVE_COLOR", "return")
    g.out(burn, "OPACITY", "Alpha")
    sway = g.custom("Sway", SWAY, 3, (), ("UV", uv, ""), ("At", g.node("LocalPosition"), ""), ("Size", g.data(0, "Size", 1.0), ""), ("Where", g.node("ObjectPositionWS"), ""), ("Time", time, ""))
    g.out(g.to_world(sway), "WORLD_POSITION_OFFSET")
    return g.save()


def instance(name, parent, textures, scalars):
    path = DEST + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, v in scalars.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


# ---- meshes ---------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def fbx_options():
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    return o


def mats():
    t = {k: picture("T_Cigarette_" + k) for k in ("BC", "N", "ORM")}
    t["Edge"] = picture("T_SmokeEdge")
    li = {k: picture("T_Lighter_" + k) for k in ("BC", "N", "ORM")}
    cig = m_cigarette(t)
    slots = {"M_Cigarette": cig, "M_Cigarette_Butt": instance("MI_Cigarette_Butt", cig, {}, {"Lies": 1.0}), "M_Lighter_Flame": m_flame(),
             "M_Lighter": instance("MI_Lighter", unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"), li, {}),
             "M_CanteenGoods": unreal.load_asset("/Game/Art/DormIsland/Canteen/MI_Canteen_Goods")}
    return slots


def props():
    slots, sm = mats(), editor()
    for n, lods in MESHES.items():
        mesh = bring(SRC + n + ".fbx", DEST, n, fbx_options())
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, slots[str(s.material_slot_name)])
        own = any(share is None for share, _ in lods)
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(share, size) for share, size in (lods[:1] if own else lods)]
        sm.set_lods(mesh, opt)
        for i in range(1, len(lods)) if own else ():
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("FAILED %s: LOD%d did not import" % (n, i))
            sm.set_lod_build_settings(mesh, i, sm.get_lod_build_settings(mesh, 0))                 # the default ones put a light map over UV1, what burns down
        sm.set_lod_screen_sizes(mesh, [size for _, size in lods])
        sm.remove_collisions(mesh)
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)


def check():
    sm = editor()
    for n in MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        if not mesh:
            log("FAILED %s is missing" % n)
            continue
        b, lods = mesh.get_bounding_box(), range(sm.get_lod_count(mesh))
        log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s sections %s screens %s uvs %d solids %d nanite %s %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in lods], [mesh.get_num_sections(i) for i in lods],
            [round(s, 3) for s in sm.get_lod_screen_sizes(mesh)], sm.get_num_uv_channels(mesh, 0), sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh),
            sm.get_nanite_settings(mesh).enabled, [m.material_interface.get_name() if m.material_interface else "-" for m in mesh.static_materials]))


# ---- clips and picture ----------------------------------------------------------------------------------------------
def clips():
    skeleton = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean").get_editor_property("skeleton")
    for short, seconds in SECONDS.items():
        name = "Anim_Prisoner_V3_Smoke_" + short
        o = unreal.FbxImportUI()
        o.set_editor_property("automated_import_should_detect_type", False)
        o.import_mesh, o.import_as_skeletal, o.import_animations = False, False, True
        o.import_materials, o.import_textures = False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, skeleton
        a = bring(os.path.join(ROOT, "SourceArt/Art/Characters/Rigged", name + ".fbx"), RIG, name, o)
        a.set_editor_property("enable_root_motion", False)
        EAL.save_loaded_asset(a, only_if_is_dirty=False)
        hips = unreal.AnimationLibrary.get_bone_pose_for_time(a, "Hips", 0.0, False).translation
        off = abs(a.get_play_length() - seconds) > .02
        log("%s%s %.3f s, hips at (%.1f, %.1f, %.1f)" % ("FAILED length " if off else "", name, a.get_play_length(), hips.x, hips.y, hips.z))


def icon():
    n = "T_Icon_IB_Cigarette"
    t, like = bring(ROOT + "SourceArt/UI/Theme/IronBrass/%s.png" % n, UI, n), unreal.load_asset(UI + "/T_Icon_IB_ChainSaw")
    for k in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "address_x", "address_y", "filter", "never_stream"):       # as its neighbours
        t.set_editor_property(k, like.get_editor_property(k))
    EAL.save_asset(UI + "/" + n, only_if_is_dirty=False)
    log("%s %dx%d, %s %s" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), t.get_editor_property("lod_group")))


if __name__ == "__main__":
    todo = {"props": props, "clips": clips, "icon": icon, "check": check, "mats": mats}
    for w in [a for a in sys.argv[1:] if a in todo] or ["props", "clips", "icon", "check"]:
        todo[w]()
    log("done")
