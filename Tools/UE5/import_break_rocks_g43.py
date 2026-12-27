"""
G-43: the breakable rocks of the daily cave, from SourceArt/Art/DailyCave to /Game/Art/DailyCave.

  (no word)  textures, material M_BreakRock, meshes with LODs and collision hulls
  mats       textures and material only
  check      sizes, triangles, LODs, collision and the saved material flags

M_BreakRock: four pictures, no translucency. Scalar "Glow" (0 = off) and vector "GlowColor" light the cracks (blue of the ORM picture above 0.5).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_break_rocks_g43.py"
"""
import sys

import unreal

SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DailyCave/"
DEST = "/Game/Art/DailyCave"
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
# mesh: LODs (part of the triangles, screen size), number of hulls
S, M, L = ((1.0, 1.0), (0.40, 0.17), (0.12, 0.075)), ((1.0, 1.0), (0.40, 0.25), (0.12, 0.12)), ((1.0, 1.0), (0.40, 0.36), (0.12, 0.19))
MESHES = {"S1": (S, 1), "S2": (S, 1), "M1": (M, 1), "M2": (M, 1), "L1": (L, 3), "L2": (L, 3), "Shards": (((1.0, 1.0), (0.40, 0.12)), 0)}


def log(m):
    unreal.log_warning("VV [G43] " + m)


def task(filename, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, DEST, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(DEST + "/" + name)
    if not a:
        log("FAILED %s" % name)
    return a


def save(a):
    EAL.save_loaded_asset(a, only_if_is_dirty=False)


# -- material --------------------------------------------------------------------------------------------------------
CODE = """
float crack = smoothstep(0.55, 0.92, Orm.b), band = smoothstep(0.12, 0.48, Orm.b);
float speck = smoothstep(0.80, 0.97, Det.b) * band;
float grain = min(Det.b, 0.72) - 0.42;
float3 n = float3(Nrm.xy + (Det.xy * 2.0 - 1.0) * 0.55 * (1.0 - 0.6 * crack), Nrm.z);
Normal = normalize(n);
Rough = lerp(saturate(Orm.g - grain * 0.25), 0.30, speck);
Glowing = GlowColor.rgb * (Glow * (3.2 * crack + 0.30 * band * band));
float3 c = lerp(lerp(dot(Bc.rgb, float3(0.35, 0.45, 0.2)).xxx, Bc.rgb, 0.4) * (1.0 + grain * 1.5), float3(0.90, 0.88, 0.85), speck * 0.6) * float3(0.128, 0.128, 0.134);   // G-228: grey, so that a bed stands out; under the headlamp a lighter stone burns out to white
return c * (1.0 - band * lerp(0.15, 0.80, saturate(Glow))) * (1.0 - 0.45 * saturate(Glow));   // the stone steps back while its cracks shine
"""


def node(m, cls, x, y, **props):
    n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def material():
    tex = {}
    for k, c, srgb in (("BC", TSC.TC_DEFAULT, True), ("N", TSC.TC_NORMALMAP, False), ("ORM", TSC.TC_MASKS, False), ("Detail", TSC.TC_MASKS, False)):
        t = task(SRC + "Textures/T_BreakRock_%s.png" % k, "T_BreakRock_" + k)
        t.set_editor_property("compression_settings", c)
        t.set_editor_property("srgb", srgb)
        save(t)
        tex[k] = t
    path = DEST + "/M_BreakRock"
    if EAL.does_asset_exist(path):                                                 # clearing the nodes of a material in use crashes: change only the code
        m = unreal.load_asset(path)
        MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR).set_editor_property("code", CODE)
    else:
        m = TOOLS.create_asset("M_BreakRock", DEST, unreal.Material, unreal.MaterialFactoryNew())
        st, F = unreal.MaterialSamplerType, unreal.CustomMaterialOutputType
        uv = node(m, "TextureCoordinate", -1100, 300, u_tiling=34.0, v_tiling=34.0)
        n = {"Bc": node(m, "TextureSample", -800, -300, texture=tex["BC"], sampler_type=st.SAMPLERTYPE_COLOR),
             "Nrm": node(m, "TextureSample", -800, -50, texture=tex["N"], sampler_type=st.SAMPLERTYPE_NORMAL),
             "Orm": node(m, "TextureSample", -800, 200, texture=tex["ORM"], sampler_type=st.SAMPLERTYPE_MASKS),
             "Det": node(m, "TextureSample", -800, 450, texture=tex["Detail"], sampler_type=st.SAMPLERTYPE_MASKS),
             "Glow": node(m, "ScalarParameter", -800, 700, parameter_name="Glow", default_value=0.0),
             "GlowColor": node(m, "VectorParameter", -800, 800, parameter_name="GlowColor", default_value=unreal.LinearColor(1.0, 0.55, 0.16, 1.0))}
        assert MEL.connect_material_expressions(uv, "", n["Det"], "UVs")
        c = node(m, "Custom", -350, 0, code=CODE, output_type=F.CMOT_FLOAT3, description="BreakRock")
        ins, outs = [], []
        for k in n:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", k)
            ins.append(i)
        for k, t in (("Normal", F.CMOT_FLOAT3), ("Rough", F.CMOT_FLOAT1), ("Glowing", F.CMOT_FLOAT3)):
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", k)
            o.set_editor_property("output_type", t)
            outs.append(o)
        c.set_editor_property("inputs", ins)
        c.set_editor_property("additional_outputs", outs)
        for k, x in n.items():
            assert MEL.connect_material_expressions(x, "", c, k), k
        P = unreal.MaterialProperty
        for out, prop in (("return", P.MP_BASE_COLOR), ("Normal", P.MP_NORMAL), ("Rough", P.MP_ROUGHNESS), ("Glowing", P.MP_EMISSIVE_COLOR)):
            assert MEL.connect_material_property(c, out, prop), out
        assert MEL.connect_material_property(n["Orm"], "R", P.MP_AMBIENT_OCCLUSION)
        assert MEL.connect_material_property(node(m, "Constant", -350, 300, r=0.4), "", P.MP_SPECULAR)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("two_sided", False)
    MEL.recompile_material(m)
    save(m)
    return m


# -- meshes ----------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def meshes(mat):
    sm = editor()
    for k, (lods, hulls) in MESHES.items():
        n = "SM_BreakRock_" + k
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.one_convex_hull_per_ucx = True, False, hulls > 0, True   # auto = the UCX_ hulls of the file are read
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if EAL.does_asset_exist(DEST + "/" + n):                                   # a clean start: an import over a mesh keeps old hulls and settings
            EAL.delete_asset(DEST + "/" + n)
        mesh = task(SRC + n + ".fbx", n, o)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mat)
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        save(mesh)
    check()


def check():
    sm = editor()
    for k, (_, hulls) in MESHES.items():
        mesh = unreal.load_asset(DEST + "/SM_BreakRock_" + k)
        b = mesh.get_bounding_box()
        body = mesh.get_editor_property("body_setup")
        agg = body.get_editor_property("agg_geom")
        got = len(agg.get_editor_property("convex_elems"))
        other = sum(len(agg.get_editor_property(e)) for e in ("box_elems", "sphere_elems", "sphyl_elems"))
        log("%s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f tris %s verts %s screen %s hulls %d%s %s material %s" % (
            k, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            [sm.get_number_verts(mesh, i) for i in range(sm.get_lod_count(mesh))], [round(x, 3) for x in sm.get_lod_screen_sizes(mesh)], got,
            "" if got == hulls and not other else "  <-- LOOK (%d wanted, %d others)" % (hulls, other), str(body.get_editor_property("collision_trace_flag")).split(".")[-1].split(":")[0],
            [x.material_interface.get_name() for x in mesh.static_materials]))
    m = unreal.load_asset(DEST + "/M_BreakRock")
    st = MEL.get_statistics(m)
    log("M_BreakRock instanced %s, blend %s, two sided %s, texture samples %s, pixel instructions %s, parameters %s %s" % (
        m.get_editor_property("used_with_instanced_static_meshes"), m.get_editor_property("blend_mode"), m.get_editor_property("two_sided"), st.num_pixel_texture_samples,
        st.num_pixel_shader_instructions, MEL.get_scalar_parameter_names(m), MEL.get_vector_parameter_names(m)))


if __name__ == "__main__":
    if "check" in sys.argv:
        check()
    elif "mats" in sys.argv:
        material()
    else:
        meshes(material())
