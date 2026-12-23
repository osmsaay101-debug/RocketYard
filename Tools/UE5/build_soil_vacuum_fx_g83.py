"""
G-83: the pull of the soil vacuum (funnel of air, flying lumps) in /Game/Art/Tools/SoilVacuum and its four sounds in /Game/Audio/Player. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/build_soil_vacuum_fx_g83.py [tex] [mats] [mesh] [sound]"      (nothing = all)

Sources: Tools/Blender/build_soil_vacuum_fx_g83.py (meshes, picture), Tools/Audio/make_soil_vacuum_sounds_g83.py (sounds).
C++ holds the materials, so one that is there already keeps its nodes: only its code and the values its parameters start with change. To lay the nodes again
delete the .uasset before the run, then run `mats mesh`.

M_SoilVacuum_Air   Strength 0..1 all of it; Soil 0..1 from faint streaks of air to brown dust with grains; Speed. The streaks keep their length when the mesh is
                   stretched along X. Its clock is Time * Speed + Phase, so a Speed that changes while it is seen makes the streaks jump: then hold Speed at 0 and
                   count Phase up. Lit by the lamps (translucency volume, at the points of the mesh): black where no light falls.
M_SoilVacuum_Clod  the mine's soil; each instance a little lighter or darker (PerInstanceRandom)
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST, SOUNDS, CAVE = "/Game/Art/Tools/SoilVacuum", "/Game/Audio/Player", "/Game/Art/DailyCave"
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = ROOT + "SourceArt/Art/Tools/SoilVacuum/FX/"
MESHES = {"SM_SoilVacuum_Air": ("M_SoilVacuum_Air", ((1.0, 1.0),)), "SM_SoilVacuum_Clod": ("M_SoilVacuum_Clod", ((1.0, 1.0), (0.45, 0.02)))}

# two looks at the picture, one beside the other: they run to the mouth (V falls) at different speeds and lean a little sideways
FLOW = """
float L = clamp(length(SX) / max(length(SZ), 0.001), 0.2, 6.0), t = Time * Speed + Phase, s = VC.r;
float w = UV.y * (0.62 + 0.38 * UV.y) * L;                    // the air gets faster on its way in
B = float2(UV.x * 2.0 - 0.10 * w + 0.03 * t + 0.31 * s, w * 1.05 + t * (2.6 + 0.5 * s));
return float2(UV.x + 0.24 * w + 0.07 * t + 0.43 * s, w * 0.75 + t * (1.8 + 0.4 * s));
"""
AIR = """
float v = UV.y, soil = saturate(Soil);
float ends = smoothstep(0.0, 0.10, v) * smoothstep(1.0, 0.86, v);
// seen from the side its outline melts away; looked into along the stream every wall is nearly edge-on and has to stay
float across = length(cross(normalize(SX), Cam));
float rim = smoothstep(0.0, lerp(0.05, 0.75, across * across), abs(dot(normalize(N), Cam)));
float near = saturate((Depth - 9.0) / 22.0);
// he who holds the machine sees it before the brightly lit wall: there only what is darker than the wall can be seen
float own = 1.0 - smoothstep(0.30, 0.75, across);
// air: pale streaks show before the dark, dark ones before the lit wall
float pale = saturate(A.r * 1.25 - 0.15), dark = saturate(B.r * 1.25 - 0.15) * (1.0 + own);
float3 air = lerp(AirColor.rgb, DustColor.rgb * lerp(0.22, 0.08, own), dark / (pale + dark + 0.02));
// dust: billows drawn out by the pull, dark grains in them
float b = A.g * 0.62 + B.g * 0.38;
float dust = saturate((b - 0.27) * 2.2) * 0.46 + max(pale, dark) * 0.22;
float grain = saturate(max(A.b, B.b * 0.85) * 1.25);
float3 col = DustColor.rgb * lerp(0.40, 1.35, saturate(b * 1.9 - 0.45 + 0.35 * (pale - dark)));
col = lerp(col * lerp(1.0, 0.46, own), DustColor.rgb * lerp(0.18, 0.06, own), grain);
Alpha = saturate(saturate(Strength) * ends * rim * near * lerp(max(pale, dark) * 0.80, max(dust, grain * 0.88), soil));
return lerp(air, col, saturate(soil * 1.6));
"""
AIR_START = {"Strength": 1.0, "Soil": 0.0, "Speed": 1.0, "Phase": 0.0, "AirColor": (0.95, 0.92, 0.86, 1.0), "DustColor": (0.66, 0.45, 0.28, 1.0)}
CLOD = """
float g = dot(BC.rgb, float3(0.35, 0.45, 0.2));
Rough = 0.9;
return lerp(BC.rgb, g * float3(1.30, 0.94, 0.66), 0.35) * float3(0.92, 0.88, 0.84) * lerp(0.7, 1.1, BC.a) * lerp(0.45, 1.12, VC.r) * lerp(0.55, 1.45, Rnd) * Color.rgb;
"""


def log(m):
    unreal.log_warning("VV [G83] " + m)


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


def m_air():
    if again("M_SoilVacuum_Air", {"Flow": FLOW, "Air": AIR}, AIR_START):
        return
    g = Graph("M_SoilVacuum_Air", blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True,
              translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL)
    uv, vc, par = g.node("TextureCoordinate"), g.node("VertexColor"), lambda n: g.par(n, AIR_START[n])

    def axis(x, z):
        c = g.node("Constant3Vector", constant=unreal.LinearColor(x, 0, z, 0))
        return g.node("Transform", ("", c, ""), transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                      transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    along = axis(1, 0)
    f = g.custom("Flow", FLOW, 2, (("B", 2),), ("UV", uv, ""), ("VC", vc, ""), ("SX", along, ""), ("SZ", axis(0, 1), ""), ("Time", g.node("Time"), ""),
                 ("Speed", par("Speed"), ""), ("Phase", par("Phase"), ""))
    pic = [g.tex(DEST + "/T_SoilVacuum_Air", "MASKS", ("UVs", f, out)) for out in ("return", "B")]
    c = g.custom("Air", AIR, 3, (("Alpha", 1),), ("UV", uv, ""), ("A", pic[0], "RGB"), ("B", pic[1], "RGB"), ("N", g.node("VertexNormalWS"), ""),
                 ("Cam", g.node("CameraVectorWS"), ""), ("SX", along, ""), ("Depth", g.node("PixelDepth"), ""), ("Strength", par("Strength"), ""), ("Soil", par("Soil"), ""),
                 ("AirColor", par("AirColor"), ""), ("DustColor", par("DustColor"), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(g.node("DepthFade", ("Opacity", c, "Alpha"), fade_distance_default=9.0), "OPACITY")
    g.out(g.par("Roughness", 1.0), "ROUGHNESS")
    g.out(g.par("Specular", 0.0), "SPECULAR")
    g.save()


def m_clod():
    if again("M_SoilVacuum_Clod", {"Clod": CLOD}, {}):
        return
    g = Graph("M_SoilVacuum_Clod", used_with_instanced_static_meshes=True)
    bc, n = g.tex(CAVE + "/T_CaveSoil_BC", "COLOR"), g.tex(CAVE + "/T_CaveSoil_N", "NORMAL")
    c = g.custom("Clod", CLOD, 3, (("Rough", 1),), ("BC", bc, "RGBA"), ("VC", g.node("VertexColor"), ""), ("Rnd", g.node("PerInstanceRandom"), ""),
                 ("Color", g.par("Color", (1.0, 1.0, 1.0, 1.0)), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "ROUGHNESS", "Rough")
    g.out(n, "NORMAL", "RGB")
    g.out(g.par("Specular", 0.2), "SPECULAR")
    g.save()


# -- the rest ----------------------------------------------------------------------------------------------------------
def do_tex():
    n = "T_SoilVacuum_Air"
    t = task(SRC + n + ".png", DEST, n)
    t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    t.set_editor_property("srgb", False)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
    log("%s %d" % (n, t.blueprint_get_size_x()))


def do_mats():
    m_air()
    m_clod()


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, (mat, lods) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        mesh = task(SRC + n + ".fbx", DEST, n, o)
        mesh.set_material(0, unreal.load_asset(DEST + "/" + mat))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.remove_collisions(mesh)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %s, %s" % (n, [round(q, 2) for q in b.min.to_tuple()], [round(q, 2) for q in b.max.to_tuple()],
                                         [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [s.material_interface.get_name() for s in mesh.static_materials]))


def do_sound():
    like = unreal.load_asset(SOUNDS + "/SFX_Player_LandHard")                              # the same volume slider as the player's other sounds
    for k in ("Motor_Loop", "Soil_Loop", "Start", "Stop"):
        n = "SFX_SoilVacuum_" + k
        w = task(ROOT + "SourceArt/Audio/Player/%s.wav" % n, SOUNDS, n)
        w.set_editor_property("looping", k.endswith("Loop"))
        w.set_editor_property("sound_class_object", like.get_editor_property("sound_class_object"))
        EAL.save_asset(SOUNDS + "/" + n, only_if_is_dirty=False)
        log("%s %.2f s, looping %s, class %s" % (n, w.get_editor_property("duration"), w.get_editor_property("looping"), w.get_editor_property("sound_class_object")))


ALL = ["tex", "mats", "mesh", "sound"]
for want in [a for a in sys.argv[1:] if a in ALL] or ALL:
    globals()["do_" + want]()
