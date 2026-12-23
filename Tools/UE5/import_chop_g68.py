"""
G-68: chips, leaf, axe mark, dust, spark and the cut tree of Tools/Blender/build_chop_g68.py into /Game/Art/MainIsland/Nature/Chop. Can run again.

  tex   T_Chop_FreshWood_BC (alpha: bark plates), _N
  mats  M_Chop_FreshWood, M_Chop_Leaf, M_Chop_Dust, M_Chop_Spark, M_Chop_TreeCut
  mesh  SM_Chop_ChipA / B / C, SM_Chop_Bark, SM_Chop_Leaf, SM_Chop_Scar

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_chop_g68.py [tex mats mesh]"

A material that is there already keeps its nodes, only its code changes. New nodes: `mats new` (not while C++ holds the material open).
"""
import sys

import unreal

EAL, MEL, TOOLS = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
P = unreal.MaterialProperty
DEST = "/Game/Art/MainIsland/Nature/Chop"
NATURE = "/Game/Art/MainIsland/Nature/Textures/"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/MainIsland/Nature/Chop/"
MESHES = {"SM_Chop_ChipA": "M_Chop_FreshWood", "SM_Chop_ChipB": "M_Chop_FreshWood", "SM_Chop_ChipC": "M_Chop_FreshWood", "SM_Chop_Bark": "M_Chop_FreshWood",
          "SM_Chop_Leaf": "M_Chop_Leaf", "SM_Chop_Scar": "M_Chop_FreshWood"}


def log(m):
    unreal.log_warning("VV [G68] " + m)


class Graph:
    def __init__(self, name, m=None, **props):
        self.path, self.y = DEST + "/" + name, -600
        self.m = m or (unreal.load_asset(self.path) if EAL.does_asset_exist(self.path) else TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew()))
        if not m:
            MEL.delete_all_material_expressions(self.m)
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

    def tex(self, path, kind, *links):
        return self.node("TextureSample", *links, texture=unreal.load_asset(path), sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))

    def par(self, name, v):
        if isinstance(v, tuple):
            return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*v))
        return self.node("ScalarParameter", parameter_name=name, default_value=v)

    def custom(self, code, size, outs, *links):
        kind = lambda n: getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n)
        c = self.node("Custom", code=code, output_type=kind(size))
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
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop

    def save(self):
        MEL.layout_material_expressions(self.m)
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)
        s = MEL.get_statistics(self.m)
        log("%s: pixel %d, vertex %d instructions, %d samplers" % (self.path.rsplit("/", 1)[-1], s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers))


# -- code --------------------------------------------------------------------------------------------------------------
# VC: r bark, g brightness (0 = the dark crease), b wetter heartwood (on bark: its red inner side). T.a: bark plates
WOOD = """
float lum = dot(T.rgb, float3(0.3, 0.5, 0.2));
float3 wood = T.rgb * lerp(float3(1.0, 1.0, 1.0), float3(0.98, 0.76, 0.46), VC.b);
float3 bark = lerp(float3(0.095, 0.062, 0.040), float3(0.300, 0.205, 0.135), saturate(lum * 1.5 - 0.15));
bark = lerp(float3(0.022, 0.014, 0.009), bark, saturate(T.a + 0.12));
bark = lerp(bark, float3(0.225, 0.120, 0.060) * (0.45 + lum), VC.b * 0.85);
float r = saturate(VC.r);
Rough = lerp(0.76 - 0.12 * VC.b, 0.93, r);
Normal = normalize(float3(Nrm.xy * lerp(1.0, 0.8, r), Nrm.z));
return lerp(wood, bark, r) * lerp(0.04, 1.0, saturate(VC.g));
"""
# six leaves lie in a row in the forest picture, 115.5 pixels apart
LEAF_UV = """
float i = floor(saturate(Rnd) * 5.999);
return UV + float2(115.5 * i, -5.0 * floor(i * 0.5)) / 2048.0;
"""
LEAF = """
float k = frac(Rnd * 7.31);
float3 c = BC * lerp(0.86, 1.18, k) * lerp(float3(1.0, 1.0, 1.0), float3(1.16, 1.0, 0.7), frac(Rnd * 3.7) * 0.5);
Through = c * float3(0.75, 0.80, 0.35);
return c;
"""
# a puff that frays at the rim and breaks up while it fades
DUST_UV = "return (UV - 0.5) * 0.42 + float2(Rnd * 7.13, Rnd * 3.71);"
DUST = """
float2 p = UV * 2.0 - 1.0;
float r = length(p), n = Macro.r * 0.55 + Macro.g * 0.45;
float full = 1.0 - r + (n - 0.5) * 0.80 * smoothstep(0.05, 0.75, r) - (1.0 - saturate(Fade)) * 0.22;
float a = smoothstep(0.02, 0.50, full) * lerp(0.78, 1.0, smoothstep(0.25, 0.7, n)) * smoothstep(1.0, 0.86, r);
Alpha = saturate(a * Fade * 0.95);
return Color.rgb * lerp(1.0, 1.55, saturate(n * 0.9 + (0.5 - UV.y) * 0.5 + 0.05));
"""
# a point of light: bright core, four thin rays, four short ones between them, faint halo
SPARK = """
float s, c, blink = 0.72 + 0.20 * sin(T * 5.3) + 0.14 * sin(T * 8.9 + 1.3), turn = 0.22 * sin(T * 0.9) + T * 0.25;
sincos(turn, s, c);
float2 p = UV * 2.0 - 1.0;
float r = length(p);
p = float2(p.x * c - p.y * s, p.x * s + p.y * c);
float2 q = abs(p), d = abs(float2(p.x + p.y, p.x - p.y)) * 0.7071;
float len = 0.62 + 0.34 * blink;
float2 a = saturate(1.0 - q / len), b = saturate(1.0 - d / (len * 0.42));
float rays = a.x * a.x * a.x * exp2(-pow(q.y / (0.004 + 0.030 * a.x), 2.0)) + a.y * a.y * a.y * exp2(-pow(q.x / (0.004 + 0.030 * a.y), 2.0));
float small = b.x * b.x * exp2(-pow(d.y / (0.003 + 0.022 * b.x), 2.0)) + b.y * b.y * exp2(-pow(d.x / (0.003 + 0.022 * b.y), 2.0));
float core = exp2(-r * r * 480.0), halo = pow(saturate(1.0 - r), 3.0);
float3 l = float3(1.0, 0.92, 0.72) * core * 5.0 + float3(1.0, 0.74, 0.32) * (rays * 2.4 + small * 0.8) + float3(1.0, 0.60, 0.18) * halo * 0.22;
return l * blink * Strength;
"""
# P: place in the mesh. Modes: 1 a wedge is out, 2 only the part above the cut stays, 3 only the stump stays
CUT = """
float3 p = P - CutO.xyz;
float x = dot(p.xy, CutF.xy), z = p.z, X = max(x, 0.0);
if (Mode < 0.5) return 1.0;
if (Mode < 1.5) return (x > 0.0 && z < x * TanU && z > -x * TanL) ? 0.0 : 1.0;
if (Mode < 2.5) return z < X * TanU ? 0.0 : 1.0;
return z > -X * TanL ? 0.0 : 1.0;
"""


# -- textures ----------------------------------------------------------------------------------------------------------
def textures():
    names = ["T_Chop_FreshWood_BC", "T_Chop_FreshWood_N"]
    tasks = []
    for n in names:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + "Textures/%s.png" % n, DEST, n
        t.replace_existing = t.automated = True
        tasks.append(t)
    TOOLS.import_asset_tasks(tasks)
    nrm = unreal.load_asset(DEST + "/" + names[1])
    nrm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    nrm.set_editor_property("srgb", False)
    for n in names:
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)


# -- materials ---------------------------------------------------------------------------------------------------------
def again(name, **codes):
    """there already: only the code changes. codes: material input -> new code of the Custom node that feeds it"""
    if NEW or not EAL.does_asset_exist(DEST + "/" + name):
        return False
    g = Graph.__new__(Graph)
    g.path, g.m = DEST + "/" + name, unreal.load_asset(DEST + "/" + name)
    for prop, code in codes.items():
        n = MEL.get_material_property_input_node(g.m, getattr(P, "MP_" + prop))
        if isinstance(n, unreal.MaterialExpressionEyeAdaptationInverse):
            n = MEL.get_inputs_for_material_expression(g.m, n)[0]
        n.set_editor_property("code", code)
    MEL.recompile_material(g.m)
    EAL.save_asset(g.path, only_if_is_dirty=False)
    s = MEL.get_statistics(g.m)
    log("%s: pixel %d, vertex %d instructions, %d samplers" % (name, s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers))
    return True


def m_wood():
    if again("M_Chop_FreshWood", BASE_COLOR=WOOD):
        return
    g = Graph("M_Chop_FreshWood", used_with_instanced_static_meshes=True)
    bc, n, vc = g.tex(DEST + "/T_Chop_FreshWood_BC", "COLOR"), g.tex(DEST + "/T_Chop_FreshWood_N", "NORMAL"), g.node("VertexColor")
    c = g.custom(WOOD, 3, (("Rough", 1), ("Normal", 3)), ("T", bc, "RGBA"), ("Nrm", n, "RGB"), ("VC", vc, ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "ROUGHNESS", "Rough")
    g.out(c, "NORMAL", "Normal")
    g.out(g.par("Specular", 0.3), "SPECULAR")
    g.save()


def m_leaf():
    if again("M_Chop_Leaf", BASE_COLOR=LEAF):
        return
    g = Graph("M_Chop_Leaf", used_with_instanced_static_meshes=True, two_sided=True, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    rnd = g.node("PerInstanceRandom")
    uv = g.custom(LEAF_UV, 2, (), ("UV", g.node("TextureCoordinate"), ""), ("Rnd", rnd, ""))
    bc, n = g.tex(NATURE + "T_Nature_Forest_BC", "COLOR", ("UVs", uv, "")), g.tex(NATURE + "T_Nature_Forest_N", "NORMAL", ("UVs", uv, ""))
    c = g.custom(LEAF, 3, (("Through", 3),), ("BC", bc, "RGB"), ("Rnd", rnd, ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "SUBSURFACE_COLOR", "Through")
    g.out(n, "NORMAL", "RGB")
    g.out(g.par("Roughness", 0.62), "ROUGHNESS")
    g.save()


def m_dust():
    if again("M_Chop_Dust", BASE_COLOR=DUST):
        return
    g = Graph("M_Chop_Dust", used_with_instanced_static_meshes=True, two_sided=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT,
              translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    fade = g.node("PerInstanceCustomData", const_default_value=1.0, data_index=0)
    rnd = g.node("PerInstanceCustomData", const_default_value=0.0, data_index=1)
    uv = g.node("TextureCoordinate")
    macro = g.tex("/Game/Art/DormIsland/Textures/T_Dorm_Macro", "MASKS", ("UVs", g.custom(DUST_UV, 2, (), ("UV", uv, ""), ("Rnd", rnd, "")), ""))
    c = g.custom(DUST, 3, (("Alpha", 1),), ("UV", uv, ""), ("Macro", macro, "RGB"), ("Fade", fade, ""), ("Color", g.par("Color", (0.55, 0.45, 0.32, 1.0)), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(g.node("DepthFade", ("Opacity", c, "Alpha"), fade_distance_default=14.0), "OPACITY")
    g.out(g.par("Roughness", 1.0), "ROUGHNESS")
    g.save()


def m_spark():
    if again("M_Chop_Spark", EMISSIVE_COLOR=SPARK):
        return
    g = Graph("M_Chop_Spark", used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    c = g.custom(SPARK, 3, (), ("UV", g.node("TextureCoordinate"), ""), ("T", g.node("Time"), ""), ("Strength", g.par("Strength", 1.0), ""))
    # the same on the screen by day and by night
    g.out(g.node("EyeAdaptationInverse", ("LightValueInput", c, "")), "EMISSIVE_COLOR")
    # a few cm towards the eye, so the round trunk does not cut it
    w = g.custom("return normalize(Eye - Pos) * Push;", 3, (), ("Eye", g.node("CameraPositionWS"), ""), ("Pos", g.node("WorldPosition"), ""), ("Push", g.par("PushToCamera", 5.0), ""))
    g.out(w, "WORLD_POSITION_OFFSET")
    g.save()


def m_cut():
    if again("M_Chop_TreeCut", OPACITY_MASK=CUT):
        return
    path = DEST + "/M_Chop_TreeCut"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = EAL.duplicate_asset("/Game/Art/DormIsland/Materials/M_Dorm_Foliage", path)
    g = Graph("M_Chop_TreeCut", m, blend_mode=unreal.BlendMode.BLEND_MASKED)
    g.y = 1800
    place = g.node("VertexInterpolator", ("", g.node("PreSkinnedPosition"), ""))
    c = g.custom(CUT, 1, (), ("P", place, ""), ("CutO", g.par("CutO", (0.0, 0.0, 0.0, 0.0)), ""), ("CutF", g.par("CutF", (1.0, 0.0, 0.0, 0.0)), ""),
                 ("TanU", g.par("CutTanU", 0.8), ""), ("TanL", g.par("CutTanL", 0.3), ""), ("Mode", g.par("CutMode", 0.0), ""))
    g.out(c, "OPACITY_MASK")
    g.save()


# -- meshes ------------------------------------------------------------------------------------------------------------
def meshes():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, mat in MESHES.items():
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + n + ".fbx", DEST, n
        t.replace_existing = t.automated = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        q = o.static_mesh_import_data
        q.combine_meshes, q.generate_lightmap_u_vs, q.auto_generate_collision = True, False, False
        q.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        q.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t.options = o
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(DEST + "/" + n)
        mesh.set_material(0, unreal.load_asset(DEST + "/" + mat))
        sm.remove_collisions(mesh)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %d slots %s" % (n, [round(q, 2) for q in b.min.to_tuple()], [round(q, 2) for q in b.max.to_tuple()], mesh.get_num_triangles(0),
                                              [s.material_interface.get_name() for s in mesh.static_materials]))


ARGS = [a for a in sys.argv[1:] if a in ("tex", "mats", "mesh", "new")]
NEW = "new" in ARGS
WANT = [a for a in ARGS if a != "new"] or ["tex", "mats", "mesh"]
if "tex" in WANT:
    textures()
if "mats" in WANT:
    for f in (m_wood, m_leaf, m_dust, m_spark, m_cut):
        f()
if "mesh" in WANT:
    meshes()
log("done")
