"""
G-47: the new cellblock building, its surfaces and the surface of the yard.

  tex    T_DormB_* pictures            mat    M_DormB_Master and MI_DormB_*
  mesh   SM_Dorm_Cellblock over the old one, with its three far versions; number 3 is also the collision
  yard   SM_ConcreteYardPad keeps its mesh and gets the new slab material
  check  sizes, triangles, slots

The map is neither opened nor saved: it finds the meshes at their old paths. The old M_Dorm_* materials stay as they are.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dorm_cellblock_g47.py tex mat mesh yard check"
"""
import sys

import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
D = "/Game/Art/DormIsland"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/"
P = unreal.MaterialProperty
SETS = ("Plaster", "Dado", "Ext", "Floor", "Slab", "Brick", "Steel", "Sheet")
FLOOR_Z = 445.0
# instance: picture set, switches, numbers. Tile = metres one picture covers, Unit = metres of one UV step
INST = {
    "Plaster": ("Plaster", ("Bricks",), dict(Tile=2.5, DampAmt=0.85, DirtH=70, DirtAmt=0.0, MacroAmt=0.55)),
    "Dado": ("Dado", ("Bricks",), dict(Tile=2.5, PaintMask=1, DampAmt=0.75, DirtH=45, DirtAmt=0.75, MacroAmt=0.45)),
    "Ext": ("Ext", ("Bricks",), dict(Tile=3.0, DampAmt=0.8, DirtH=110, DirtAmt=0.85, MacroAmt=0.75, RunAmt=0.55)),
    "Floor": ("Floor", (), dict(Tile=2.4, DampAmt=0.8, MacroAmt=0.45)),
    "Concrete": ("Slab", (), dict(Tile=3.0, DirtH=60, DirtAmt=0.7, MacroAmt=0.6, RunAmt=0.35)),
    "Steel": ("Steel", (), dict(Tile=1.0, PaintMask=1, MetalAmt=1, DirtH=30, DirtAmt=0.5, MacroAmt=0.5)),
    "Sheet": ("Sheet", (), dict(Tile=2.0, PaintMask=1, MetalAmt=1, MacroAmt=0.6)),
    "YardSlab": ("Slab", ("Slabs",), dict(Tile=3.0, Unit=8.0, MacroAmt=0.7)),
    "YardPatch": ("Slab", ("Slabs",), dict(Tile=3.0, Unit=8.0, MacroAmt=0.5, Bright=1.18)),
    "YardSteel": ("Steel", (), dict(Tile=1.0, Unit=8.0, MetalAmt=1, MacroAmt=0.4, Bright=0.45)),
}
SLOT = {"DormB_Plaster": "Plaster", "DormB_Dado": "Dado", "DormB_Ext": "Ext", "DormB_Floor": "Floor", "DormB_Slab": "Concrete", "DormB_Steel": "Steel", "DormB_Sheet": "Sheet"}
YARD = {"M_Dorm_ConcreteDark": "YardSlab", "M_Dorm_ConcretePeeling": "YardPatch", "M_Dorm_RustyIron": "YardSteel", "M_Dorm_DirtySteel": "YardSteel"}
SCREENS = [1.0, 0.62, 0.30, 0.13]          # the house is 12 m in radius: from about 30, 65 and 150 m

SLAB_UV = """
#if SLABS
float2 c = floor((WP.xy - float2(10950.0, -18500.0)) / float2(400.0, 390.909));    // the cast slabs of the yard: each takes another part of the picture
float2 q = frac(sin(float2(dot(c, float2(12.99, 78.23)), dot(c, float2(39.35, 11.14)))) * 4375.5);
UV = q.x > 0.5 ? UV.yx : UV;
return UV + q * 7.0;
#else
return UV;
#endif
"""
LOOK = """
float3 col = BC.rgb;
float3 tint = lerp(float3(1, 1, 1), VC.rgb, lerp(1.0, BC.a, PaintMask));
col *= tint;
float3 n = N; float rough = ORM.g, ao = ORM.r;
float metal = ORM.b * MetalAmt;
#if BRICKS
// plaster broken off: the corners of the mesh say where, the pictures draw the ragged edge
float e = B.x + (M2.b - 0.5) * 0.30 + (ORM.b - 0.5) * 0.08;
float on = step(0.03, B.x);
float k = smoothstep(0.40, 0.425, e) * on;
float lip = smoothstep(0.335, 0.375, e) * (1.0 - k) * on;
float shade = 1.0 - (1.0 - smoothstep(0.40, 0.56, e)) * 0.62;
col = lerp(col, lerp(col, float3(0.50, 0.46, 0.38), 0.65), lip);
rough = lerp(rough, 0.92, lip);
float2 du = ddx(UV), dv = ddy(UV);
[branch] if (k > 0.0)                                                 // most of the wall never pays for the bricks
{
    float2 ku = UV / 1.5, kx = du / 1.5, ky = dv / 1.5;
    float3 kb = K_BC.SampleGrad(K_BCSampler, ku, kx, ky).rgb, ko = K_ORM.SampleGrad(K_ORMSampler, ku, kx, ky).rgb;
    float3 kn = UnpackNormalMap(K_N.SampleGrad(K_NSampler, ku, kx, ky)).xyz;
    col = lerp(col, kb * shade, k);
    n = lerp(n, kn, k); rough = lerp(rough, ko.g, k); ao = lerp(ao, ko.r * shade, k);
}
float he = ddx(e), hf = ddy(e), det = du.x * dv.y - du.y * dv.x;
float2 g = float2(he * dv.y - hf * du.y, hf * du.x - he * dv.x) * (det < 0 ? -1.0 : 1.0);
float rim = saturate(1.0 - abs(e - 0.41) / 0.03) * on * (1.0 - smoothstep(900.0, 1600.0, Dist));
n.xy += g / max(length(g), 1e-7) * rim * 0.75;
#endif
// large slow tones so that no two metres are the same
col *= 1.0 + ((M.r - 0.5) * 0.55 + (M2.b - 0.5) * 0.22) * MacroAmt;
col *= lerp(float3(1, 1, 1), float3(1.05, 1.0, 0.90), (M.b - 0.5) * 2.0 * MacroAmt);
float side = 1.0 - abs(VN.z);
col *= 1.0 - RunAmt * side * smoothstep(0.52, 0.85, M.g) * 0.75;
// damp
float w = B.y * (0.55 + 0.9 * M2.g) + (M2.b - 0.5) * 0.35 * step(0.02, B.y);
float wet = smoothstep(0.30, 0.62, w) * DampAmt, tide = saturate(1.0 - abs(w - 0.33) / 0.05) * step(0.02, B.y) * DampAmt;
col *= lerp(float3(1, 1, 1), float3(0.56, 0.54, 0.45), wet) * (1.0 - tide * float3(0.18, 0.25, 0.36));
rough = lerp(rough, rough * 0.72, wet);
// dirt splashed up from the ground
float up = saturate(1.0 - (WP.z - GroundZ) / max(DirtH, 1.0)) * step(0.5, DirtH);
float dirt = saturate(up * up * (0.55 + 1.1 * M2.b) + up * smoothstep(0.55, 0.9, M2.g) * 0.5) * DirtAmt * side;
col = lerp(col, col * float3(0.36, 0.31, 0.25) + float3(0.012, 0.010, 0.007), dirt);
rough = lerp(rough, 0.93, dirt * 0.7);
col *= lerp(0.45, 1.0, VC.a) * Bright;
Rough = saturate(rough); Occ = ao * VC.a; Metal = metal * (1.0 - dirt); Normal = normalize(n);
return saturate(col);
"""


def log(m):
    unreal.log_warning("VV [G47] " + m)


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
        log("FAILED %s" % name)
    return a


def do_tex(names=()):
    for n in ["T_DormB_%s_%s" % (s, k) for s in SETS for k in ("BC", "N", "ORM")] + ["T_DormB_Macro"]:
        if names and not any(q in n for q in names):
            continue
        t = task(SRC + "Textures/" + n + ".png", D + "/Textures", n)
        if not n.endswith("_BC"):
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if n.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        t.set_editor_property("never_stream", "_Brick_" in n)              # read inside the shader text: the streamer cannot see how large it is drawn
        EAL.save_asset(D + "/Textures/" + n, only_if_is_dirty=False)


def do_mat():
    path = D + "/Materials/M_DormB_Master"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset("M_DormB_Master", D + "/Materials", unreal.Material, unreal.MaterialFactoryNew())
    top = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
    if top and "fresh" not in sys.argv:  # built before: only the shader text changes (`mat fresh` builds the nodes again)
        both = [e for e in MEL.get_inputs_for_material_expression(m, top) if isinstance(e, unreal.MaterialExpressionCustom)]
        for e in both:
            old = str(e.get_editor_property("code"))
            e.set_editor_property("code", old.split("\n", 1)[0] + "\n" + LOOK)
        MEL.recompile_material(m)
        EAL.save_asset(path, only_if_is_dirty=False)
        log("master kept, %d texts renewed" % len(both))
        return do_instances(m)
    MEL.delete_all_material_expressions(m)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(name, v, i):
        return node("ScalarParameter", -1500, 900 + 90 * i, parameter_name=name, default_value=v)

    def custom(code, out, inputs, x, y, defines="", outs=()):
        c = node("Custom", x, y, output_type=out, code=defines + code)
        ins = []
        for name, _, _ in inputs:
            q = unreal.CustomInput()
            q.set_editor_property("input_name", name)
            ins.append(q)
        c.set_editor_property("inputs", ins)
        o = []
        for name, t in outs:
            q = unreal.CustomOutput()
            q.set_editor_property("output_name", name)
            q.set_editor_property("output_type", t)
            o.append(q)
        c.set_editor_property("additional_outputs", o)
        for name, src, pin in inputs:
            if not MEL.connect_material_expressions(src, pin, c, name):
                log("LINK FAILED %s" % name)
        return c
    F1, F2, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    num = {n: scalar(n, v, i) for i, (n, v) in enumerate(dict(Tile=2.5, Unit=1.0, MacroTile=7.7, PaintMask=0, MetalAmt=0, MacroAmt=0.5, RunAmt=0, DampAmt=0, DirtH=0, DirtAmt=0, GroundZ=FLOOR_Z, Bright=1).items())}

    def math(cls, a, b, x, y, ap="", bp=""):
        n = node(cls, x, y)
        MEL.connect_material_expressions(a, ap, n, "A")
        MEL.connect_material_expressions(b, bp, n, "B")
        return n
    wp = node("WorldPosition", -2300, 500)
    metres = math("Multiply", node("TextureCoordinate", -2300, 0), num["Unit"], -2100, 0)

    def switch(name, on, off, x, y, onp="", offp=""):
        s = node("StaticSwitchParameter", x, y, parameter_name=name, default_value=False)
        MEL.connect_material_expressions(on, onp, s, "True")
        MEL.connect_material_expressions(off, offp, s, "False")
        return s
    moved = custom(SLAB_UV, F2, [("UV", metres, ""), ("WP", wp, "")], -1900, 120, "#define SLABS 1\n")
    uv = switch("Slabs", moved, metres, -1700, 0)
    st = unreal.MaterialSamplerType

    def tex(name, picture, coord, kind, y):
        t = node("TextureSampleParameter2D", -1000, y, parameter_name=name, texture=unreal.load_asset(D + "/Textures/" + picture), sampler_type=kind,
                 sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        MEL.connect_material_expressions(coord, "", t, "UVs")
        return t
    tile = math("Divide", uv, num["Tile"], -1400, 0)
    bc, nr, orm = (tex(k, "T_DormB_Plaster_" + k, tile, s, 260 * i) for i, (k, s) in enumerate((("BC", st.SAMPLERTYPE_COLOR), ("N", st.SAMPLERTYPE_NORMAL), ("ORM", st.SAMPLERTYPE_MASKS))))
    far = tex("Macro", "T_DormB_Macro", math("Divide", metres, num["MacroTile"], -1400, 900), st.SAMPLERTYPE_MASKS, 800)
    near = tex("Macro2", "T_DormB_Macro", math("Divide", metres, node("Constant", -1600, 1100, r=1.9), -1400, 1050), st.SAMPLERTYPE_MASKS, 1060)
    k1, k2, k3 = (node("TextureObjectParameter", -1000, 1300 + 260 * i, parameter_name="Brick" + k, texture=unreal.load_asset(D + "/Textures/T_DormB_Brick_" + k), sampler_type=s) for i, (k, s) in enumerate((("BC", st.SAMPLERTYPE_COLOR), ("N", st.SAMPLERTYPE_NORMAL), ("ORM", st.SAMPLERTYPE_MASKS))))
    vc, vn = node("VertexColor", -1000, 2100), node("VertexNormalWS", -1000, 2250)
    vc4 = node("AppendVector", -800, 2100)
    MEL.connect_material_expressions(vc, "", vc4, "A")
    MEL.connect_material_expressions(vc, "A", vc4, "B")
    marks, dist = node("TextureCoordinate", -1000, 2400, coordinate_index=1), node("PixelDepth", -1000, 2500)
    base = [("BC", bc, "RGBA"), ("N", nr, "RGB"), ("ORM", orm, "RGB"), ("M", far, "RGB"), ("M2", near, "RGB"), ("VC", vc4, ""), ("VN", vn, ""), ("WP", wp, ""), ("B", marks, "")]
    base += [(n, num[n], "") for n in ("PaintMask", "MetalAmt", "MacroAmt", "RunAmt", "DampAmt", "DirtH", "DirtAmt", "GroundZ", "Bright")]
    outs = (("Rough", F1), ("Occ", F1), ("Metal", F1), ("Normal", F3))
    plain = custom(LOOK, F3, base, -300, 200, "#define BRICKS 0\n", outs)
    broken = custom(LOOK, F3, base + [("K_BC", k1, ""), ("K_N", k2, ""), ("K_ORM", k3, ""), ("UV", metres, ""), ("Dist", dist, "")], -300, 900, "#define BRICKS 1\n", outs)
    for i, (pin, prop) in enumerate((("return", P.MP_BASE_COLOR), ("Rough", P.MP_ROUGHNESS), ("Occ", P.MP_AMBIENT_OCCLUSION), ("Metal", P.MP_METALLIC), ("Normal", P.MP_NORMAL))):
        s = switch("Bricks", broken, plain, 200, 200 + 160 * i, pin, pin)
        if not MEL.connect_material_property(s, "", prop):
            log("LINK FAILED %s" % pin)
    MEL.connect_material_property(node("Constant", 200, 1100, r=0.32), "", P.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    s = MEL.get_statistics(m)
    log("master: %d pixel instructions" % s.num_pixel_shader_instructions)
    do_instances(m)


def do_instances(m):
    for name, (pic, switches, nums) in INST.items():
        p = D + "/Materials/MI_DormB_" + name
        mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_DormB_" + name, D + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.clear_all_material_instance_parameters(mi)
        MEL.set_material_instance_parent(mi, m)
        for k in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(D + "/Textures/T_DormB_%s_%s" % (pic, k)))
        for k in switches:
            MEL.set_material_instance_static_switch_parameter_value(mi, k, True)
        for k, v in nums.items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        MEL.update_material_instance(mi)
        EAL.save_asset(p, only_if_is_dirty=False)


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_mesh():
    sm = editor()
    n = "SM_Dorm_Cellblock"
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision, d.remove_degenerates = True, False, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    old = unreal.load_asset(D + "/" + n)
    sm.remove_lods(old)
    old.set_editor_property("static_materials", [])
    mesh = task(SRC + n + ".fbx", D, n, o)
    for i in (1, 2, 3):
        if sm.import_lod(mesh, i, SRC + "LOD/%s_LOD%d.fbx" % (n, i)) != i:
            log("LOD %d FAILED" % i)
    for i, s in enumerate(mesh.static_materials):
        slot = str(s.material_slot_name)
        mesh.set_material(i, unreal.load_asset(D + "/Materials/" + ("MI_DormB_" + SLOT[slot] if slot in SLOT else slot)))
    for i in range(4):
        b = sm.get_lod_build_settings(mesh, i)
        b.set_editor_property("use_full_precision_u_vs", True)             # the pictures lie in metres: 9.37 m needs more than a half float
        b.set_editor_property("generate_lightmap_u_vs", False)
        b.set_editor_property("recompute_normals", False)
        b.set_editor_property("remove_degenerates", False)
        sm.set_lod_build_settings(mesh, i, b)
        for q in range(mesh.get_num_sections(i)):
            sm.enable_section_collision(mesh, True, i, q)
            sm.enable_section_cast_shadow(mesh, True, i, q)
        if i == 0 and mesh.get_num_sections(0) == len(mesh.static_materials):              # the second import shifts the last slot of the near mesh
            for q in range(mesh.get_num_sections(0)):
                sm.set_lod_material_slot(mesh, q, 0, q)
    sm.set_lod_screen_sizes(mesh, SCREENS)
    sm.remove_collisions(mesh)
    mesh.set_editor_property("lod_for_collision", 3)
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    EAL.save_asset(D + "/" + n, only_if_is_dirty=False)


def do_yard():
    mesh = unreal.load_asset(D + "/SM_ConcreteYardPad")
    for i, s in enumerate(mesh.static_materials):
        slot = str(s.material_slot_name)
        if slot in YARD:
            mesh.set_material(i, unreal.load_asset(D + "/Materials/MI_DormB_" + YARD[slot]))
    EAL.save_asset(D + "/SM_ConcreteYardPad", only_if_is_dirty=False)


def do_check():
    sm = editor()
    for n in ("SM_Dorm_Cellblock", "SM_ConcreteYardPad"):
        m = unreal.load_asset(D + "/" + n)
        b = m.get_bounding_box()
        k = m.get_num_lods()
        log("%s min %s max %s" % (n, [round(q, 1) for q in b.min.to_tuple()], [round(q, 1) for q in b.max.to_tuple()]))
        log("%s tris %s sections %s screens %s collision from LOD %d" % (n, [m.get_num_triangles(i) for i in range(k)], [m.get_num_sections(i) for i in range(k)],
            [round(q, 3) for q in sm.get_lod_screen_sizes(m)], m.get_editor_property("lod_for_collision")))
        for i in range(k):
            log("  LOD%d slots %s" % (i, [sm.get_lod_material_slot(m, i, q) for q in range(m.get_num_sections(i))]))
        log("  %s" % [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else None) for s in m.static_materials])


if __name__ == "__main__":
    want = sys.argv[1:] or ["tex", "mat", "mesh", "yard", "check"]
    pics = [a[4:] for a in want if a.startswith("pic=")]
    for s in ("tex", "mat", "mesh", "yard", "check"):
        if s in want:
            {"tex": lambda: do_tex(pics), "mat": do_mat, "mesh": do_mesh, "yard": do_yard, "check": do_check}[s]()
