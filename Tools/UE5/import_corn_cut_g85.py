"""
G-85: the cut corn of the field, in /Game/Art/MapOverhaul/Farm. Can run again.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_corn_cut_g85.py [mat] [mesh] [sound]"      (nothing = all)

SM_Farm_CornStubble (LOD0 .. 1), SM_Farm_CornCutTop (LOD0 .. 2), SM_Farm_CornShred, SM_Farm_CornChip from Tools/Blender/build_corn_cut_g85.py.
Materials/M_Farm_CornCut: the pictures of the standing cluster (T_Farm_DenseCornCluster_*), but no wind: no world position offset at all. Fresh cut
faces (vertex colour R) and crumbs of soil (B) are painted by the shader. Leaves are lit from the sky whatever way the plant lies.
SW_Sickle_Swing_1..3, _Cut_1..4, _Cob_1..3 in /Game/Audio/Player from Tools/Audio/build_sickle_sounds_g85.py: one-shots, the sound class of the player's other
sounds as the chainsaw's; the attenuation (ATT_ToolHits) is given where they are played, as with all tools.
C++ holds the material: delete its .uasset before the run to lay the nodes again, otherwise only its code changes.
"""
import sys

import unreal

EAL, MEL, TOOLS, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
FARM = "/Game/Art/MapOverhaul/Farm"
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + "SourceArt/Art/MapOverhaul/Farm/"
MAT = FARM + "/Materials/M_Farm_CornCut"
MESHES = {"SM_Farm_CornStubble": (1.0, 0.10), "SM_Farm_CornCutTop": (1.0, 0.36, 0.13), "SM_Farm_CornShred": (1.0,), "SM_Farm_CornChip": (1.0,)}

LOOK = """
float cut = saturate(VC.r), soil = saturate(VC.b), g = VC.g;
// the cut stalk: pale wet pith with the ends of its fibres, a greener ring, the skin
float2 p = UV * 5.0 * 2.5;                                   // UV 1 = 5 cm; 2.5 fibres on a centimetre
p = float2(0.8 * p.x - 0.6 * p.y, 0.6 * p.x + 0.8 * p.y);
float2 cell = floor(p), h = frac(sin(float2(dot(cell, float2(12.9, 78.2)), dot(cell, float2(39.3, 11.1)))) * 4375.5);
float fibre = smoothstep(0.30, 0.10, length(frac(p) - 0.32 - 0.36 * h)) * smoothstep(0.90, 0.70, g);
float3 face = lerp(float3(0.86, 0.87, 0.56), float3(0.56, 0.70, 0.27), smoothstep(0.35, 0.84, g));
face = lerp(face, float3(0.16, 0.29, 0.055), smoothstep(0.87, 0.97, g)) * (1.0 - float3(0.30, 0.22, 0.42) * fibre);
float grain = frac(sin(dot(floor(UV * 23.0), float2(12.9, 78.2))) * 4375.5);
float3 earth = float3(0.105, 0.074, 0.046) * (0.80 + 0.4 * grain) * g * 1.15;
float3 col = lerp(lerp(BC.rgb * g, earth, soil), face, cut);
Rough = lerp(lerp(ORM.g, 0.95, soil), lerp(0.30, 0.5, fibre), cut);
AO = lerp(ORM.r, 1.0, max(cut, soil));
Spec = lerp(0.2, 0.45, cut);
Nrm = lerp(N.xyz, float3(0, 0, 1), max(cut, soil));
Through = col * 0.45 * (1.0 - soil) * (1.0 - 0.6 * cut);
Lean = 1.1 * (1.0 - cut) * (1.0 - soil);
return col;
"""


def log(m):
    unreal.log_warning("VV [G85] " + m)


def do_mat():
    if EAL.does_asset_exist(MAT):
        m = unreal.load_asset(MAT)
        n = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
        n.set_editor_property("code", LOOK)
    else:
        folder, name = MAT.rsplit("/", 1)
        m = TOOLS.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in dict(two_sided=True, used_with_instanced_static_meshes=True, used_with_niagara_mesh_particles=True, tangent_space_normal=False,
                         shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE).items():
            m.set_editor_property(k, v)

        def node(cls, x, y, **props):
            e = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
            for k, v in props.items():
                e.set_editor_property(k, v)
            return e
        c = node("Custom", -500, 0, code=LOOK, description="Cut corn", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        links = [("BC", node("TextureSampleParameter2D", -1000, -500, parameter_name="BC", texture=unreal.load_asset(FARM + "/Textures/T_Farm_DenseCornCluster_BC")), "RGB"),
                 ("N", node("TextureSampleParameter2D", -1000, -250, parameter_name="N", texture=unreal.load_asset(FARM + "/Textures/T_Farm_DenseCornCluster_N"),
                            sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL), "RGB"),
                 ("ORM", node("TextureSampleParameter2D", -1000, 0, parameter_name="ORM", texture=unreal.load_asset(FARM + "/Textures/T_Farm_DenseCornCluster_ORM"),
                              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS), "RGB"),
                 ("VC", node("VertexColor", -1000, 250), ""), ("UV", node("TextureCoordinate", -1000, 400), "")]
        ins, outs = [], []
        for n, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", n)
            ins.append(i)
        for n, size in (("Rough", 1), ("AO", 1), ("Spec", 1), ("Nrm", 3), ("Through", 3), ("Lean", 1)):
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", n)
            o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % size))
            outs.append(o)
        c.set_editor_property("inputs", ins)
        c.set_editor_property("additional_outputs", outs)
        for n, e, pin in links:
            assert MEL.connect_material_expressions(e, pin, c, n), n
        world = node("Transform", -150, 300, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT,
                     transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        sky = node("Multiply", -150, 480)
        add, one = node("Add", 50, 350), node("Normalize", 200, 350)
        for a, pin, b, to in ((c, "Nrm", world, ""), (node("Constant3Vector", -350, 520, constant=unreal.LinearColor(0, 0, 1, 0)), "", sky, "A"), (c, "Lean", sky, "B"),
                              (world, "", add, "A"), (sky, "", add, "B"), (add, "", one, "")):
            assert MEL.connect_material_expressions(a, pin, b, to), to
        for e, pin, to in ((c, "return", "BASE_COLOR"), (c, "Rough", "ROUGHNESS"), (c, "AO", "AMBIENT_OCCLUSION"), (c, "Spec", "SPECULAR"), (c, "Through", "SUBSURFACE_COLOR"), (one, "", "NORMAL")):
            assert MEL.connect_material_property(e, pin, getattr(P, "MP_" + to)), to
    MEL.recompile_material(m)
    EAL.save_asset(MAT, only_if_is_dirty=False)
    for a in (m, unreal.load_asset(FARM + "/Materials/M_Farm_CornGreen_Wind")):
        s = MEL.get_statistics(a)
        log("%s: pixel %d, vertex %d instructions, %d samplers, offset node %s" % (a.get_name(), s.num_pixel_shader_instructions, s.num_vertex_shader_instructions, s.num_samplers,
            MEL.get_material_property_input_node(a, P.MP_WORLD_POSITION_OFFSET) is not None))


def do_mesh():
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, screens in MESHES.items():
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.build_nanite = True, False, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name, t.options = SRC + n + ".fbx", FARM, n, o
        t.replace_existing, t.automated, t.save = True, True, False
        TOOLS.import_asset_tasks([t])
        mesh = unreal.load_asset(FARM + "/" + n)
        mesh.set_material(0, unreal.load_asset(MAT))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, screens[0])]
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
        EAL.save_asset(FARM + "/" + n, only_if_is_dirty=False)
    for n in ["SM_Farm_DenseCornCluster"] + list(MESHES):
        mesh = unreal.load_asset(FARM + "/" + n)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %s, %s, screens %s, nanite %s, collision %d" % (
            n, [round(q, 1) for q in b.min.to_tuple()], [round(q, 1) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            [s.material_interface.get_name() for s in mesh.static_materials], [round(q, 3) for q in sm.get_lod_screen_sizes(mesh)],
            sm.get_nanite_settings(mesh).enabled, sm.get_simple_collision_count(mesh) + sm.get_convex_collision_count(mesh)))


def do_sound():
    to = "/Game/Audio/Player"
    like = unreal.load_asset(to + "/SFX_ChainSaw_Cut_Loop")
    for n in ["SW_Sickle_%s_%d" % (k, i + 1) for k, c in (("Swing", 3), ("Cut", 4), ("Cob", 3)) for i in range(c)]:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC.split("Art/MapOverhaul")[0] + "Audio/Player/%s.wav" % n, to, n
        t.replace_existing, t.automated, t.save = True, True, False
        TOOLS.import_asset_tasks([t])
        w = unreal.load_asset(to + "/" + n)
        w.set_editor_property("looping", False)
        for k in ("sound_class_object", "attenuation_settings"):
            w.set_editor_property(k, like.get_editor_property(k))
        EAL.save_asset(to + "/" + n, only_if_is_dirty=False)
        log("%s %.2f s, class %s, attenuation %s" % (n, w.get_editor_property("duration"), w.get_editor_property("sound_class_object").get_name() if w.get_editor_property("sound_class_object") else None,
            w.get_editor_property("attenuation_settings")))


for want in [a for a in sys.argv[1:] if a in ("mat", "mesh", "sound")] or ["mat", "mesh", "sound"]:
    globals()["do_" + want]()
