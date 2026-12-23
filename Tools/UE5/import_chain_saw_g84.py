"""
G-84: the electric chainsaw, from SourceArt/Art/Tools/ChainSaw (made by Tools/Blender/build_chain_saw_g84.py) to /Game/Art/Tools/ChainSaw, and its picture for
the hot bar.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_chain_saw_g84.py [tex] [mat] [mesh] [icon] [check]"      (nothing = all)

SM_ChainSaw (MI_ChainSaw on M_Dorm_Baked, M_ChainSaw_Lamp), _Bar and _Link (M_ChainSaw_Steel), _Blur (M_ChainSaw_Blur); three models each, no collision, no
Nanite. Everything is written over, never deleted, because the game's classes hold these assets; the three M_ materials are only built when they are missing.
"check" measures the finished meshes.

What the game sets, through dynamic instances:
  M_ChainSaw_Steel  Trunk (world cm, a point on the trunk's axis) and TrunkRadius: pixels nearer to that upright axis are cut away; 0 cuts nothing
  M_ChainSaw_Blur   the same two, Shift (in repeats = pieces of chain, grows as the chain runs) and Strength (0 .. 1)
  M_ChainSaw_Lamp   Glow
"""
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC, DEST, UI = ROOT + "SourceArt/Art/Tools/ChainSaw/", "/Game/Art/Tools/ChainSaw", "/Game/UI/Theme/IronBrass"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
TC, KIND = unreal.TextureCompressionSettings, unreal.MaterialSamplerType
TEX = {"T_ChainSaw_BC": (True, TC.TC_DEFAULT), "T_ChainSaw_N": (False, TC.TC_NORMALMAP), "T_ChainSaw_ORM": (False, TC.TC_MASKS), "T_ChainSaw_Blur": (False, TC.TC_MASKS)}
SLOTS = {"M_ChainSaw": "MI_ChainSaw", "M_ChainSaw_Lamp": "M_ChainSaw_Lamp", "M_ChainSaw_Steel": "M_ChainSaw_Steel", "M_ChainSaw_Blur": "M_ChainSaw_Blur"}
# screen sizes follow the size of each mesh, so that body, bar and chain change at about the same distance
MESHES = {"SM_ChainSaw": (1.0, 0.16, 0.05), "SM_ChainSaw_Bar": (1.0, 0.145, 0.045), "SM_ChainSaw_Link": (1.0, 0.017, 0.0055), "SM_ChainSaw_Blur": (1.0, 0.14, 0.05)}


def log(m):
    unreal.log_warning("VV [G84] " + m)


def bring(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    assert a, name
    return a


def asset(name, cls, factory):
    path = DEST + "/" + name
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, DEST, cls, factory)


def do_tex():
    for n, (srgb, how) in TEX.items():
        t = bring(SRC + "Textures/" + n + ".png", DEST, n)
        t.set_editor_property("srgb", srgb)
        t.set_editor_property("compression_settings", how)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if how == TC.TC_NORMALMAP else unreal.TextureGroup.TEXTUREGROUP_WORLD)
        if n == "T_ChainSaw_Blur":                                                                          # repeats along the chain only
            t.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        log("%s %dx%d" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y()))


def missing(name):
    """The game's classes hold the finished materials, their nodes cannot be taken out: to build one anew, delete its .uasset first"""
    if EAL.does_asset_exist(DEST + "/" + name):
        log(name + " stands already")
        return False
    return True


class Graph:
    def __init__(self, name, **props):
        self.m, self.name, self.y = asset(name, unreal.Material, unreal.MaterialFactoryNew()), name, -600
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, x=-900, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), x, self.y)
        self.y += 120
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, a, b, pin="", out=""):
        assert MEL.connect_material_expressions(a, out, b, pin), (a.get_name(), b.get_name(), pin)
        return b

    def op(self, cls, a, b, ao="", bo=""):
        n = self.node(cls, -450)
        for src, pin, out in ((a, "A", ao), (b, "B", bo)):
            if isinstance(src, (int, float)):
                n.set_editor_property("const_" + pin.lower(), float(src))
            else:
                self.link(src, n, pin, out)
        return n

    def number(self, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=v)

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def beside_trunk(self):
        """1 outside of the upright cylinder Trunk / TrunkRadius, 0 inside"""
        at = self.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        axis = self.node("VectorParameter", parameter_name="Trunk", default_value=unreal.LinearColor(0, 0, 0, 0))
        flat = [self.link(n, self.node("ComponentMask", -700, r=True, g=True, b=False, a=False), "", o) for n, o in ((at, ""), (axis, ""))]
        gap = self.op("Subtract", self.op("Distance", *flat), self.number("TrunkRadius", 0.0))
        return self.link(self.op("Add", self.op("Multiply", gap, 12.0), 0.5), self.node("Saturate", -200))      # about a millimetre soft

    def save(self):
        MEL.layout_material_expressions(self.m)
        MEL.recompile_material(self.m)
        EAL.save_asset(DEST + "/" + self.name, only_if_is_dirty=False)
        s = MEL.get_statistics(self.m)
        log("%s: %d pixel instructions, %d pictures" % (self.name, s.num_pixel_shader_instructions, s.num_pixel_texture_samples))


def do_mat():
    mi = asset("MI_ChainSaw", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset("/Game/Art/DormIsland/Materials/M_Dorm_Baked"))
    for k in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(DEST + "/T_ChainSaw_" + k))
    MEL.update_material_instance(mi)
    EAL.save_asset(DEST + "/MI_ChainSaw", only_if_is_dirty=False)
    for name, make in (("M_ChainSaw_Steel", steel), ("M_ChainSaw_Blur", blur), ("M_ChainSaw_Lamp", lamp)):
        if missing(name):
            make(name)


def steel(name):
    """Bar and chain: the same baked set; what is inside the trunk is not drawn"""
    g = Graph(name, blend_mode=unreal.BlendMode.BLEND_MASKED)
    MEL.set_material_usage(g.m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    for k, kind, pins in (("BC", KIND.SAMPLERTYPE_COLOR, (("BASE_COLOR", "RGB"),)), ("N", KIND.SAMPLERTYPE_NORMAL, (("NORMAL", "RGB"),)),
                          ("ORM", KIND.SAMPLERTYPE_MASKS, (("AMBIENT_OCCLUSION", "R"), ("ROUGHNESS", "G"), ("METALLIC", "B")))):
        t = g.node("TextureSampleParameter2D", -700, parameter_name=k, texture=unreal.load_asset(DEST + "/T_ChainSaw_" + k), sampler_type=kind)
        for prop, pin in pins:
            g.out(t, prop, pin)
    g.out(g.beside_trunk(), "OPACITY_MASK")
    g.save()


def blur(name):
    """The running chain: dark streaks, lit in the cheapest way there is, so that they do not shine at night"""
    g = Graph(name, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    uv = g.node("TextureCoordinate")
    u = g.link(uv, g.node("ComponentMask", -800, r=True, g=False, b=False, a=False))
    v = g.link(uv, g.node("ComponentMask", -800, r=False, g=True, b=False, a=False))
    shift = g.link(g.number("Shift", 0.0), g.node("Frac", -800))
    t = g.node("TextureSample", -600, texture=unreal.load_asset(DEST + "/T_ChainSaw_Blur"), sampler_type=KIND.SAMPLERTYPE_MASKS)
    g.link(g.op("AppendVector", g.op("Subtract", u, shift), v), t, "UVs")
    lo, hi = (g.node("Constant3Vector", constant=unreal.LinearColor(c, c * 1.02, c * 1.05, 1)) for c in (0.006, 0.055))
    mix = g.node("LinearInterpolate", -300)
    for src, pin, o in ((lo, "A", ""), (hi, "B", ""), (t, "Alpha", "G")):
        g.link(src, mix, pin, o)
    g.out(mix, "BASE_COLOR")
    g.out(g.op("Multiply", g.op("Multiply", g.op("Multiply", t, g.number("Strength", 0.0), "R"), g.beside_trunk()), 1.25), "OPACITY")
    g.save()


def lamp(name):
    """Charge lamps of the battery: small green domes, darker towards their rim"""
    g = Graph(name, shading_model=unreal.MaterialShadingModel.MSM_UNLIT)
    eye = g.op("DotProduct", g.node("CameraVectorWS"), g.node("VertexNormalWS"))
    shade = g.op("Add", g.op("Multiply", g.op("Multiply", eye, eye), 0.75), 0.25)
    col = g.node("VectorParameter", parameter_name="Color", default_value=unreal.LinearColor(0.10, 1.0, 0.16, 1))
    g.out(g.op("Multiply", g.op("Multiply", col, shade), g.number("Glow", 1.4)), "EMISSIVE_COLOR")
    g.save()


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, screens in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = bring(SRC + n + ".fbx", DEST, n, o)
        for i, m in enumerate(mesh.static_materials):
            mesh.set_material(i, unreal.load_asset(DEST + "/" + SLOTS[str(m.material_slot_name)]))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]
        sm.set_lods(mesh, opt)
        for i in (1, 2):
            if sm.import_lod(mesh, i, SRC + "%s_LOD%d.fbx" % (n, i)) != i:
                log("%s: LOD%d did not import" % (n, i))
        sm.set_lod_screen_sizes(mesh, list(screens))
        sm.remove_collisions(mesh)
        nan = sm.get_nanite_settings(mesh)
        if nan.enabled:
            nan.enabled = False
            sm.set_nanite_settings(mesh, nan)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)


def do_icon():
    n = "T_Icon_IB_ChainSaw"
    t, like = bring(ROOT + "SourceArt/UI/Theme/IronBrass/%s.png" % n, UI, n), unreal.load_asset(UI + "/T_Icon_IB_SoilVacuum")
    for k in ("compression_settings", "lod_group", "mip_gen_settings", "srgb", "address_x", "address_y", "filter", "never_stream"):       # as its neighbours
        t.set_editor_property(k, like.get_editor_property(k))
    EAL.save_asset(UI + "/" + n, only_if_is_dirty=False)
    log("%s %dx%d, %s %s" % (n, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), t.get_editor_property("lod_group")))


def do_check():
    """Sizes and axes as the game sees them, from the vertices themselves"""
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n in MESHES:
        mesh = unreal.load_asset(DEST + "/" + n)
        b = mesh.get_bounding_box()
        slots = [str(m.material_slot_name) + "=" + (m.material_interface.get_name() if m.material_interface else "-") for m in mesh.static_materials]
        lods = range(sm.get_lod_count(mesh))
        log("%s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f tris %s sections %s screens %s collision %d nanite %s %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in lods], [mesh.get_num_sections(i) for i in lods], [round(s, 4) for s in sm.get_lod_screen_sizes(mesh)],
            sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh), sm.get_nanite_settings(mesh).enabled, slots))
        d = mesh.get_static_mesh_description(0)
        P = [d.get_vertex_position(unreal.VertexID(i)) for i in range(d.get_vertex_count())]

        def span(name, ok):
            q = [p for p in P if ok(p)]
            log("  %s: %s" % (name, " ".join("%s %.1f..%.1f" % (k, min(getattr(p, k) for p in q), max(getattr(p, k) for p in q)) for k in "xyz") if q else "nothing"))
        if n == "SM_ChainSaw":
            span("rear grip", lambda p: p.x < 1.9 and abs(p.z) < 5)
            span("front handle, sleeve", lambda p: 19 < p.x < 25 and p.z > 13.2 and -6 < p.y < 4)
            span("front handle, left arm", lambda p: 19 < p.x < 25 and p.y < -7.5)
            span("hand guard", lambda p: p.x > 26 and p.z > 10)
            span("spikes", lambda p: p.x > 31.05 and p.z < 6)
            span("battery", lambda p: p.z < -8.5)
            span("cover and nuts", lambda p: p.y > 6.2 and p.z < 6.2 and p.z > -5.5 and p.x > 16)


if __name__ == "__main__":
    for w in [a for a in sys.argv[1:] if a in ("tex", "mat", "mesh", "icon", "check")] or ["tex", "mat", "mesh", "icon", "check"]:
        globals()["do_" + w]()
