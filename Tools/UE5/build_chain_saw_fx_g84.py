"""
G-84: what the chainsaw throws out of a trunk, in /Game/Art/Tools/ChainSaw, and its four sounds in /Game/Audio/Player. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/build_chain_saw_fx_g84.py [tex] [mats] [mesh] [sound]"      (nothing = all)

Sources: Tools/Blender/build_chain_saw_fx_g84.py (meshes, pictures), Tools/Audio/make_chain_saw_sounds_g84.py (sounds).
C++ holds the materials, so one that is there already keeps its nodes: only its code and the values its parameters start with change. To lay the nodes again
delete the .uasset before the run, then run `mats mesh`.

M_ChainSaw_Chip    a strip of the split wood's picture (G-68), darker at the rim and deep in the curl; each instance its own tone (PerInstanceRandom)
M_ChainSaw_Spray   Strength 0..1 all of it; Speed, Phase: its clock is Time * Speed + Phase, so a Speed that changes while it is seen makes the dust jump. Runs away
                   from the origin and breaks up on its way. The flecks keep their length when the mesh is stretched along X. Lit by the lamps (translucency volume,
                   at the points of the mesh): black where no light falls. DustColor.
M_ChainSaw_Pile    crumbs and shavings; the curls (vertex colour R) in plain fresh wood; masked, its rim crumbles away (vertex colour B). Color.
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST, SOUNDS, CHOP = "/Game/Art/Tools/ChainSaw", "/Game/Audio/Player", "/Game/Art/MainIsland/Nature/Chop"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Tools/ChainSaw/FX/"
MESHES = {"SM_ChainSaw_Chip": ("M_ChainSaw_Chip", (1.0,)), "SM_ChainSaw_Spray": ("M_ChainSaw_Spray", (1.0,)), "SM_ChainSaw_Pile": ("M_ChainSaw_Pile", (1.0, 0.12, 0.045))}
TEXTURES = {"T_ChainSaw_Dust": "TC_MASKS", "T_ChainSaw_Pile_BC": "TC_DEFAULT", "T_ChainSaw_Pile_N": "TC_NORMALMAP"}

# two looks at the picture, one beside the other: they run away from the narrow end (V rises) at different speeds and lean a little sideways
FLOW = """
float L = clamp(length(SX) / max(length(SZ), 0.001), 0.2, 6.0), t = Time * Speed + Phase, s = VC.r;
float w = UV.y * (0.70 + 0.30 * UV.y) * L;                    // shoots out of the cut, then the air brakes it
B = float2(UV.x * 2.0 - 0.10 * w + 0.05 * t + 0.31 * s, w * 1.75 - t * (3.9 + 0.7 * s));
return float2(UV.x + 0.16 * w + 0.08 * t + 0.43 * s, w * 1.20 - t * (2.9 + 0.5 * s));
"""
SPRAY = """
float v = UV.y;
float ends = smoothstep(0.0, 0.05, v) * smoothstep(1.0, 0.55, v);
// seen from the side its outline melts away; looked into along the stream every wall is nearly edge-on and has to stay
float across = length(cross(normalize(SX), Cam));
float edge = abs(dot(normalize(N), Cam)), rim = smoothstep(0.0, lerp(0.06, 0.55, across * across), edge);
float fray = across * (1.0 - smoothstep(0.1, 0.95, edge));
float near = saturate((Depth - 7.0) / 18.0);
// close and streaky where it leaves the cut, torn to clouds and single crumbs farther out
float b = A.g * 0.60 + B.g * 0.40, streak = max(A.r, B.r * 0.9);
float torn = lerp(0.17, 0.57, sqrt(v)) + 0.06 * (1.0 - across) + 0.46 * fray;      // its outline is streaks, not a line
float cloud = smoothstep(torn, torn + 0.42, b + 0.34 * streak * (1.0 - 0.6 * v)) * lerp(0.88, 0.46, v);
float crumb = saturate((max(A.b, B.b) - 0.62 * v * v * v - 0.40 * fray * v) * 1.7) * smoothstep(0.0, 0.15, v);      // fewer and smaller towards the end
float3 col = DustColor.rgb * lerp(0.66, 1.10, saturate(b * 1.9 - 0.45 + 0.35 * streak));
col = lerp(col, DustColor.rgb * lerp(float3(0.52, 0.40, 0.27), float3(1.08, 1.14, 1.20), step(0.45, frac(A.g * 7.0))), crumb * 0.9);
Alpha = saturate(saturate(Strength) * ends * rim * near * lerp(0.85, 1.0, across) * max(cloud, crumb * 0.95));
return col;
"""
SPRAY_START = {"Strength": 1.0, "Speed": 1.0, "Phase": 0.0, "DustColor": (1.0, 0.73, 0.39, 1.0)}
CHIP = """
float3 c = lerp(float3(0.76, 0.54, 0.29), T.rgb, 0.55) * lerp(float3(1.0, 1.0, 1.0), float3(0.70, 0.52, 0.36), VC.r * VC.r * 0.7) * lerp(0.42, 1.10, VC.g);
return c * lerp(float3(0.84, 0.78, 0.68), float3(1.12, 1.10, 1.08), Rnd) * Color.rgb;
"""
PILE = """
float3 wood = lerp(float3(0.76, 0.54, 0.29), T.rgb, 0.45);
Normal = normalize(float3(Nrm.xy * (1.0 - 0.8 * VC.r), Nrm.z));
Mask = 0.90 * saturate((T.g - 0.17) * 2.6) + 0.42 - VC.b * 1.35;       // the rim crumbles: the crumbs that lie on top stay longest
return lerp(T.rgb, wood, VC.r) * lerp(0.30, 1.06, VC.g) * Color.rgb;
"""


def log(m):
    unreal.log_warning("VV [G84] " + m)


def task(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if not a:
        log("FAILED " + name)
    return a


# -- materials ---------------------------------------------------------------------------------------------------------
class Graph:
    def __init__(self, name, **props):
        self.path, self.y = DEST + "/" + name, -600
        self.m = unreal.load_asset(self.path) if EAL.does_asset_exist(self.path) else TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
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
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(P, "MP_" + prop)), prop

    def save(self):
        MEL.layout_material_expressions(self.m)
        done(self.m, self.path)


def done(m, path):
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    log("%s: pixel %d, vertex %d instructions, %d samplers" % (path.rsplit("/", 1)[-1], s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers))


def again(name, codes, start):
    """there already: only the code of its Custom nodes and the values its parameters start with change"""
    path = DEST + "/" + name
    if not EAL.does_asset_exist(path):
        return False
    m = unreal.load_asset(path)
    left, todo = dict(codes), [MEL.get_material_property_input_node(m, p) for p in (P.MP_BASE_COLOR, P.MP_OPACITY)]
    while todo:
        n = todo.pop()
        if not n:
            continue
        if isinstance(n, unreal.MaterialExpressionCustom) and n.get_editor_property("description") in left:
            n.set_editor_property("code", left.pop(n.get_editor_property("description")))
        if isinstance(n, unreal.MaterialExpressionParameter) and str(n.get_editor_property("parameter_name")) in start:
            v = start[str(n.get_editor_property("parameter_name"))]
            n.set_editor_property("default_value", unreal.LinearColor(*v) if isinstance(v, tuple) else v)
        todo += list(MEL.get_inputs_for_material_expression(m, n))
    assert not left, left.keys()
    done(m, path)
    return True


def m_spray():
    if again("M_ChainSaw_Spray", {"Flow": FLOW, "Spray": SPRAY}, SPRAY_START):
        return
    g = Graph("M_ChainSaw_Spray", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True,
              translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL)
    uv, vc, par = g.node("TextureCoordinate"), g.node("VertexColor"), lambda n: g.par(n, SPRAY_START[n])

    def axis(x, z):
        c = g.node("Constant3Vector", constant=unreal.LinearColor(x, 0, z, 0))
        return g.node("Transform", ("", c, ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                      transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    along = axis(1, 0)
    f = g.custom("Flow", FLOW, 2, (("B", 2),), ("UV", uv, ""), ("VC", vc, ""), ("SX", along, ""), ("SZ", axis(0, 1), ""), ("Time", g.node("Time"), ""),
                 ("Speed", par("Speed"), ""), ("Phase", par("Phase"), ""))
    pic = [g.tex(DEST + "/T_ChainSaw_Dust", "MASKS", ("UVs", f, out)) for out in ("return", "B")]
    c = g.custom("Spray", SPRAY, 3, (("Alpha", 1),), ("UV", uv, ""), ("A", pic[0], "RGB"), ("B", pic[1], "RGB"), ("N", g.node("VertexNormalWS"), ""),
                 ("Cam", g.node("CameraVectorWS"), ""), ("SX", along, ""), ("Depth", g.node("PixelDepth"), ""), ("Strength", par("Strength"), ""),
                 ("DustColor", par("DustColor"), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(g.node("DepthFade", ("Opacity", c, "Alpha"), fade_distance_default=6.0), "OPACITY")
    g.out(g.par("Roughness", 1.0), "ROUGHNESS")
    g.out(g.par("Specular", 0.0), "SPECULAR")
    g.save()


def m_chip():
    if again("M_ChainSaw_Chip", {"Chip": CHIP}, {}):
        return
    g = Graph("M_ChainSaw_Chip", used_with_instanced_static_meshes=True, two_sided=True)
    c = g.custom("Chip", CHIP, 3, (), ("T", g.tex(CHOP + "/T_Chop_FreshWood_BC", "COLOR"), "RGB"), ("VC", g.node("VertexColor"), ""), ("Rnd", g.node("PerInstanceRandom"), ""),
                 ("Color", g.par("Color", (1.0, 1.0, 1.0, 1.0)), ""))
    g.out(c, "BASE_COLOR")
    g.out(g.par("Roughness", 0.78), "ROUGHNESS")
    g.out(g.par("Specular", 0.3), "SPECULAR")
    g.save()


def m_pile():
    if again("M_ChainSaw_Pile", {"Pile": PILE}, {}):
        return
    g = Graph("M_ChainSaw_Pile", two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, opacity_mask_clip_value=0.33)      # two sided for its curls
    c = g.custom("Pile", PILE, 3, (("Normal", 3), ("Mask", 1)), ("T", g.tex(DEST + "/T_ChainSaw_Pile_BC", "COLOR"), "RGB"), ("Nrm", g.tex(DEST + "/T_ChainSaw_Pile_N", "NORMAL"), "RGB"),
                 ("VC", g.node("VertexColor"), ""), ("Color", g.par("Color", (1.0, 1.0, 1.0, 1.0)), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "NORMAL", "Normal")
    g.out(c, "OPACITY_MASK", "Mask")
    g.out(g.par("Roughness", 0.9), "ROUGHNESS")
    g.out(g.par("Specular", 0.2), "SPECULAR")
    g.save()


# -- the rest ----------------------------------------------------------------------------------------------------------
def do_tex():
    for n, how in TEXTURES.items():
        t = task(SRC + n + ".png", DEST, n)
        t.set_editor_property("compression_settings", getattr(unreal.TextureCompressionSettings, how))
        t.set_editor_property("srgb", how == "TC_DEFAULT")
        t.set_editor_property("lod_group", getattr(unreal.TextureGroup, "TEXTUREGROUP_" + {"TC_MASKS": "EFFECTS", "TC_DEFAULT": "WORLD", "TC_NORMALMAP": "WORLD_NORMAL_MAP"}[how]))
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        log("%s %d" % (n, t.blueprint_get_size_x()))


def do_mats():
    m_chip()
    m_spray()
    m_pile()


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (mat, screens) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        mesh.set_material(0, unreal.load_asset(DEST + "/" + mat))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]            # a run before may have left LODs: back to one
        sm.set_lods(mesh, opt)
        for i in range(1, len(screens)):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        if len(screens) > 1:
            sm.set_lod_screen_sizes(mesh, list(screens))
        sm.remove_collisions(mesh)
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %s, %s, screens %s, nanite %s, collision %d" % (
            n, [round(q, 2) for q in b.min.to_tuple()], [round(q, 2) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            [s.material_interface.get_name() for s in mesh.static_materials], [round(q, 3) for q in sm.get_lod_screen_sizes(mesh)],
            sm.get_nanite_settings(mesh).enabled, sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh)))


def do_sound():
    like = unreal.load_asset(SOUNDS + "/SFX_Player_LandHard")                              # the same volume slider as the player's other sounds
    for k in ("Free_Loop", "Cut_Loop", "Start", "Stop"):
        n = "SFX_ChainSaw_" + k
        w = task(ROOT + "SourceArt/Audio/Player/%s.wav" % n, SOUNDS, n)
        w.set_editor_property("looping", k.endswith("Loop"))
        w.set_editor_property("sound_class_object", like.get_editor_property("sound_class_object"))
        EAL.save_asset(SOUNDS + "/" + n, only_if_is_dirty=False)
        log("%s %.2f s, looping %s, class %s" % (n, w.get_editor_property("duration"), w.get_editor_property("looping"), w.get_editor_property("sound_class_object")))


ALL = ["tex", "mats", "mesh", "sound"]
for want in [a for a in sys.argv[1:] if a in ALL] or ALL:
    globals()["do_" + want]()
