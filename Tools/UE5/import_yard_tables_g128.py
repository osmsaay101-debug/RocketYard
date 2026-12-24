"""
G-128: the game tables of the dorm yard, the tea and the ashtray on them. No map is opened or saved. Can run again.

  /Game/Art/Props/YardTables   T_Yard_* (Tools/Blender/build_yard_tables_g128.py), MI_Yard_Table, MI_Yard_Cloth_Green, MI_Yard_Cloth_Red (parent M_Dorm_Baked),
                               M_Yard_Set (tea and ashtray, instances), M_Yard_Glass (instances), M_Yard_Wisp (steam and smoke, instances: data 0 = when it began, 1 = how grey, 2 = how thick),
                               SM_Yard_Table, SM_Yard_Tea, SM_Yard_Ashtray, SM_Yard_Wisp

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_yard_tables_g128.py [tex mat mesh check]"

The table wears the green cloth; AOkeyTable puts the red one on itself.
"""
import os
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
DEST = "/Game/Art/Props/YardTables"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.SystemLibrary.get_project_directory()) + "SourceArt/Art/Props/YardTables/"
BAKED = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
# name: far versions (part of the triangles, screen size), collision boxes in the file, slots
MESHES = {
    "SM_Yard_Table": (((1.0, 1.0), (0.45, 0.26), (0.16, 0.10), (0.05, 0.04)), 6, ("MI_Yard_Table", "MI_Yard_Cloth_Green")),
    "SM_Yard_Tea": (((1.0, 1.0), (0.40, 0.06), (0.14, 0.025)), 0, ("M_Yard_Set", "M_Yard_Glass")),
    "SM_Yard_Ashtray": (((1.0, 1.0), (0.40, 0.055), (0.14, 0.022)), 0, ("M_Yard_Set",)),
    "SM_Yard_Wisp": (None, 0, ("M_Yard_Wisp",)),
}


def log(m):
    unreal.log_warning("VV [G128] " + m)


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


def bring(path, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, DEST, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a or not t.get_editor_property("imported_object_paths"):
        raise RuntimeError("[G128] not imported: " + name)
    return a


def asset(n):
    return unreal.load_asset(n if n.startswith("/") else DEST + "/" + n)


def textures():
    C = unreal.TextureCompressionSettings
    for n in ("Table_BC", "Table_N", "Table_ORM", "Cloth_Green_BC", "Cloth_Green_N", "Cloth_Red_BC", "Cloth_Red_N", "Set_BC", "Set_N", "Set_ORM", "Wisp"):
        k = n.split("_")[-1]
        t = bring(SRC + "T_Yard_%s.png" % n, "T_Yard_" + n)
        t.set_editor_properties({"srgb": k == "BC", "compression_settings": {"N": C.TC_NORMALMAP, "ORM": C.TC_MASKS, "Wisp": C.TC_MASKS}.get(k, C.TC_BC7 if "Cloth" in n else C.TC_DEFAULT)})
        if "Cloth" in n:                                                                       # seen at a flat angle and very near: sharp mips
            t.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN2 if k == "BC" else unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        if n in ("Table_ORM", "Cloth_Green_N", "Cloth_Red_N"):
            t.set_editor_property("max_texture_size", 1024)
        save(t)
        log("%s %d x %d, %.1f MB" % (t.get_name(), t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.blueprint_get_memory_size() / 1048576.0))


def flat_masks():
    """What the cloth has instead of an ORM map: no hollows, dull, no metal"""
    path = SRC + "T_Yard_Cloth_ORM.png"
    if not os.path.exists(path):
        raise RuntimeError("[G128] no T_Yard_Cloth_ORM.png")
    t = bring(path, "T_Yard_Cloth_ORM")
    t.set_editor_properties({"srgb": False, "compression_settings": unreal.TextureCompressionSettings.TC_MASKS})
    save(t)
    return t


def baked(name, bc, n, orm, bright):
    path = DEST + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(BAKED))
    for k, t in (("BC", bc), ("N", n), ("ORM", orm)):
        MEL.set_material_instance_texture_parameter_value(mi, k, asset(t))
    MEL.set_material_instance_scalar_parameter_value(mi, "Brightness", bright)
    MEL.update_material_instance(mi)
    save(mi)


class Graph:
    """A material that is always made from nothing"""

    def __init__(self, name, **props):
        path = DEST + "/" + name
        if EAL.does_asset_exist(path) and not EAL.delete_asset(path):
            raise RuntimeError("[G128] %s could not be deleted" % name)
        self.m, self.y = TOOLS.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew()), -600
        self.m.set_editor_properties(props)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -1400 + 300 * min(len(links), 3), self.y)
        self.y += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(self, code, size, *links):
        c, ins = self.node("Custom", code=code.strip(), output_type=getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size)), []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, pin, prop):
        assert MEL.connect_material_property(n, pin, getattr(P, "MP_" + prop)), prop

    def done(self):
        MEL.layout_material_expressions(self.m)
        MEL.recompile_material(self.m)
        save(self.m)
        log("%s, instanced %s" % (self.m.get_name(), self.m.get_editor_property("used_with_instanced_static_meshes")))


# x along the strip, y up: it comes out of the source, sways more the higher it is, thins out at the edges and at the top
WISP = """
float Rise = Age * 0.17 + Seed * 7.3;
float Sway = (Tex2DSample(Noise, NoiseSampler, float2(UV.y * 0.35 - Rise, Seed)).r - 0.5) * 1.1 * saturate(UV.y * 1.6);
float X = (UV.x - 0.5) * 2 + Sway;
float Width = lerp(0.16, 0.62, saturate(UV.y * 1.3));
float Body = saturate(1 - abs(X) / Width);
Body *= Body * (3 - 2 * Body);
float Curl = Tex2DSample(Noise, NoiseSampler, float2(X * 0.22 + Seed, UV.y * 0.55 - Rise * 1.25)).g;
float Ends = smoothstep(0.0, 0.10, UV.y) * (1 - smoothstep(0.45, 1.0, UV.y));
return Body * Ends * smoothstep(0.28, 0.72, Curl);
"""


def materials():
    flat_masks()
    baked("MI_Yard_Table", "T_Yard_Table_BC", "T_Yard_Table_N", "T_Yard_Table_ORM", 1.0)
    baked("MI_Yard_Cloth_Green", "T_Yard_Cloth_Green_BC", "T_Yard_Cloth_Green_N", "T_Yard_Cloth_ORM", 1.0)
    baked("MI_Yard_Cloth_Red", "T_Yard_Cloth_Red_BC", "T_Yard_Cloth_Red_N", "T_Yard_Cloth_ORM", 1.0)

    g, S = Graph("M_Yard_Set", used_with_instanced_static_meshes=True), unreal.MaterialSamplerType
    for i, (k, kind) in enumerate((("BC", S.SAMPLERTYPE_COLOR), ("N", S.SAMPLERTYPE_NORMAL), ("ORM", S.SAMPLERTYPE_MASKS))):
        t = g.node("TextureSampleParameter2D", parameter_name=k, texture=asset("T_Yard_Set_" + k), sampler_type=kind)
        for pin, prop in {"BC": (), "N": (("RGB", "NORMAL"),), "ORM": (("R", "AMBIENT_OCCLUSION"), ("G", "ROUGHNESS"), ("B", "METALLIC"))}[k]:
            g.out(t, pin, prop)
        if k == "BC":
            # the ember glows, the tea a little: both are the only strongly orange things on this sheet. Under the lamps the tea needs to be as dark as strong tea is.
            g.out(g.custom("float Red = saturate((C.r - C.b * 4 - 0.02) * 8); float Ember = Red * smoothstep(0.55, 0.9, C.r); return C * lerp(1, float3(0.52, 0.17, 0.07), Red * (1 - Ember));", 3, ("C", t, "RGB")), "", "BASE_COLOR")
            hot = g.custom("float Red = saturate((C.r - C.b * 4 - 0.02) * 8); float Ember = Red * smoothstep(0.55, 0.9, C.r); return C * (Ember * EmberGlow + Red * TeaGlow);", 3, ("C", t, "RGB"),
                           ("EmberGlow", g.node("ScalarParameter", parameter_name="EmberGlow", default_value=0.9), ""), ("TeaGlow", g.node("ScalarParameter", parameter_name="TeaGlow", default_value=0.07), ""))
            g.out(g.node("EyeAdaptationInverse", ("LightValueInput", hot, "")), "", "EMISSIVE_COLOR")
    g.done()

    # as M_Club_Glass, for instances: clear in the middle, bright at the edge
    g = Graph("M_Yard_Glass", used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    rim = g.node("Fresnel", exponent=2.6, base_reflect_fraction=0.02)
    g.out(g.node("Constant3Vector", constant=unreal.LinearColor(0.55, 0.62, 0.64, 1.0)), "", "BASE_COLOR")
    g.out(g.node("Constant", r=0.05), "", "ROUGHNESS")
    g.out(g.node("Constant", r=0.6), "", "SPECULAR")
    g.out(g.node("LinearInterpolate", ("A", g.node("ScalarParameter", parameter_name="Middle", default_value=0.04), ""), ("B", g.node("ScalarParameter", parameter_name="Edge", default_value=0.55), ""), ("Alpha", rim, "")), "", "OPACITY")
    g.done()

    g = Graph("M_Yard_Wisp", used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True,
              shading_model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    tex = g.node("TextureObject", texture=asset("T_Yard_Wisp"), sampler_type=S.SAMPLERTYPE_MASKS)
    data = lambda i, v: g.node("PerInstanceCustomData", data_index=i, const_default_value=v)
    seed, grey, thick = data(0, 0.37), data(1, 1.0), data(2, 1.0)
    body = g.custom(WISP.replace("Tex2DSample(", "Texture2DSample("), 1, ("UV", g.node("TextureCoordinate"), ""), ("Age", g.node("Time"), ""), ("Seed", seed, ""), ("Noise", tex, ""))
    fade = g.custom("return Body * Thick * 0.42 * saturate((Far - 12) / 20) * saturate((700 - Far) / 250);", 1, ("Body", body, ""), ("Thick", thick, ""), ("Far", g.node("PixelDepth"), ""))
    g.out(fade, "", "OPACITY")
    g.out(g.custom("return lerp(float3(0.42, 0.45, 0.50), float3(0.82, 0.82, 0.80), Grey);", 3, ("Grey", grey, "")), "", "BASE_COLOR")
    g.out(g.node("Constant", r=1.0), "", "ROUGHNESS")
    g.out(g.node("Constant", r=0.0), "", "SPECULAR")
    g.done()


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def meshes():
    sm = editor()
    for n, (lods, boxes, slots) in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx, d.build_nanite = True, False, boxes > 0, True, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                               # a clean start: an import over a mesh keeps old slots and hulls
            EAL.delete_asset(DEST + "/" + n)
        s = bring(SRC + n + ".fbx", n, o)
        names = [str(x.material_slot_name) for x in s.static_materials]
        if len(names) != len(slots):
            raise RuntimeError("[G128] slots of %s: %s" % (n, names))
        for i, k in enumerate(slots):
            s.set_material(i, asset(k))
        if lods:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, z) for p, z in lods]
            sm.set_lods(s, opt)
            sm.set_lod_screen_sizes(s, [z for _, z in lods])
        if not boxes:
            sm.remove_collisions(s)
        s.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        save(s)


def check():
    sm = editor()
    for n, (_, boxes, slots) in MESHES.items():
        s = asset(n)
        b = s.get_bounding_box()
        got = ["%s=%s" % (q.material_slot_name, q.material_interface.get_name() if q.material_interface else None) for q in s.static_materials]
        ok = sm.get_convex_collision_count(s) + sm.get_simple_collision_count(s) == boxes and len(got) == len(slots)
        log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s hulls %d boxes %d slots %s%s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [s.get_num_triangles(i) for i in range(sm.get_lod_count(s))], sm.get_convex_collision_count(s), sm.get_simple_collision_count(s), got, "" if ok else "  WRONG"))


JOBS = (("tex", textures), ("mat", materials), ("mesh", meshes), ("check", check))
want = [a for a in sys.argv[1:] if a in dict(JOBS)] or [k for k, _ in JOBS]
for k, f in JOBS:
    if k in want:
        f()
log("done")
