"""
G-284: the club's belly dancer. SourceArt/Art/Characters/G50 -> /Game/Art/Characters/G50, on a skeleton of her own.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_dancer_g284.py [tex] [veil] [body] [clips]"
Without words all. Safe to run again. Every line starts with VV [G284]; a problem says FAILED.
"""
import os
import sys

import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SRC, D = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/Characters/G50/", "/Game/Art/Characters/G50"
SHEETS = ("Head", "Body", "Outfit", "Hair", "Eyes")
CLIPS = {"Dance": 16.0, "Bored": 4.0, "Walk": 1.5, "Thanks": 2.0, "Huff": 1.6}
OLD = ["MI_Club_Dancer"] + ["Textures/T_Club_Dancer_" + k for k in ("BC", "N", "ORM")]


def say(m):
    unreal.log_warning("VV [G284] " + m)


def task(filename, name, dest=D, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    TOOLS.import_asset_tasks([t])
    a = unreal.load_asset(dest + "/" + name)
    if not a or not t.get_editor_property("imported_object_paths"):
        say("FAILED " + name)
        return None
    return a


def do_tex():
    master = unreal.load_asset(D + "/M_Character_G50")
    for n in SHEETS:
        p = "%s/MI_Club_Dancer_%s" % (D, n)
        mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_Club_Dancer_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, master)
        for k in ("BC", "N", "ORM"):
            q = "T_Club_Dancer_%s_%s" % (n, k)
            t = task(SRC + "Textures/%s.png" % q, q, D + "/Textures")
            if k != "BC":
                t.set_editor_property("srgb", False)
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            if n == "Outfit" and k == "ORM":
                t.set_editor_property("max_texture_size", 2048)
            EAL.save_loaded_asset(t, only_if_is_dirty=False)
            MEL.set_material_instance_texture_parameter_value(mi, k, t)
        if n == "Outfit":                                                                            # the skirt is one layer of cloth, seen from both sides
            o = mi.get_editor_property("base_property_overrides")
            o.set_editor_property("override_two_sided", True)
            o.set_editor_property("two_sided", True)
            mi.set_editor_property("base_property_overrides", o)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, only_if_is_dirty=False)
        say("MI_Club_Dancer_%s two sided %s" % (n, mi.get_editor_property("base_property_overrides").get_editor_property("two_sided")))


def do_veil():
    """The skirt's chiffon: the characters' material, masked and dithered. Lined to above the knee, sheer below, hem dense (the corners' green says where; denser than SHEER in build_dancer_g284.py, the dither eats some)."""
    p, node, P = D + "/M_Club_Dancer_Veil", MEL.create_material_expression, unreal.MaterialProperty
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    m = EAL.duplicate_asset(D + "/M_Character_G50", p)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("dither_opacity_mask", True)
    m.set_editor_property("opacity_mask_clip_value", .5)
    ex = lambda k, y: node(m, getattr(unreal, "MaterialExpression" + k), -900, 1000 + y)
    ok = []
    link = lambda a, o, b, i: ok.append(MEL.connect_material_expressions(a, o, b, i))
    col, fr, cu = ex("VertexColor", 0), ex("Fresnel", 300), ex("Custom", 400)
    fr.set_editor_property("exponent", 2.)
    fr.set_editor_property("base_reflect_fraction", 0.)
    ins = []
    for k in ("Dense", "Edge"):
        c = unreal.CustomInput()
        c.set_editor_property("input_name", k)
        ins.append(c)
    cu.set_editor_property("inputs", ins)
    cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    cu.set_editor_property("code", "return max(lerp(0.52, 0.90, saturate(Edge)), Dense);")
    link(col, "G", cu, "Dense"), link(fr, "", cu, "Edge")
    mk = MEL.get_material_property_input_node(m, P.MP_MATERIAL_ATTRIBUTES)                           # the characters' material goes through one bundle
    link(cu, "", mk, "OpacityMask")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)
    q = D + "/MI_Club_Dancer_Veil"
    mi = unreal.load_asset(q) if EAL.does_asset_exist(q) else TOOLS.create_asset("MI_Club_Dancer_Veil", D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, m)
    for k in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset("%s/Textures/T_Club_Dancer_Outfit_%s" % (D, k)))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, only_if_is_dirty=False)
    say("%schiffon, links %s" % ("" if all(ok) else "FAILED ", ok))


def do_body():
    for a in ["Anim_Club_Dancer_" + c for c in CLIPS] + ["SK_Club_Dancer", "SK_Club_Dancer_Skeleton"]:
        if EAL.does_asset_exist(D + "/" + a):
            EAL.delete_asset(D + "/" + a)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = True, True, False, False, False
    o.mesh_type_to_import, o.skeleton, o.create_physics_asset = unreal.FBXImportType.FBXIT_SKELETAL_MESH, None, False
    o.skeletal_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    o.skeletal_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    sk = task(SRC + "SK_Club_Dancer.fbx", "SK_Club_Dancer", D, o)
    new = []
    for q in sk.get_editor_property("materials"):
        q = q.copy()
        q.set_editor_property("material_interface", unreal.load_asset("%s/%s" % (D, str(q.get_editor_property("material_slot_name")))))
        new.append(q)
    sk.set_editor_property("materials", new)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    ok = sub.regenerate_lod(sk, 4, True, False)
    s = sk.get_editor_property("skeleton")
    EAL.save_loaded_asset(s, only_if_is_dirty=False)
    EAL.save_loaded_asset(sk, only_if_is_dirty=False)
    b = sk.get_bounds()
    say("SK_Club_Dancer on %s, middle %s half size %s, far versions %s, corners %s, %s" % (s.get_name(), [round(v, 1) for v in b.origin.to_tuple()], [round(v, 1) for v in b.box_extent.to_tuple()], ok,
        [sub.get_num_verts(sk, i) for i in range(sub.get_lod_count(sk))], [q.get_editor_property("material_interface").get_name() for q in sk.get_editor_property("materials") if q.get_editor_property("material_interface")]))


def do_clips():
    sk = unreal.load_asset(D + "/SK_Club_Dancer").get_editor_property("skeleton")
    for c, secs in CLIPS.items():
        n = "Anim_Club_Dancer_" + c
        o = unreal.FbxImportUI()
        o.set_editor_property("automated_import_should_detect_type", False)
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, sk
        a = task(SRC + n + ".fbx", n, D, o)
        if not a:
            continue
        a.set_editor_property("enable_root_motion", False)
        EAL.save_loaded_asset(a, only_if_is_dirty=False)
        h = unreal.AnimationLibrary.get_bone_pose_for_time(a, "Hips", 0., False).translation
        say("%s%s %.2f s, hips at (%.1f, %.1f, %.1f)" % ("" if abs(a.get_play_length() - secs) < .05 else "FAILED ", n, a.get_play_length(), h.x, h.y, h.z))


def do_old():
    for a in OLD:
        p = D + "/" + a
        if EAL.does_asset_exist(p):
            refs = [r for r in EAL.find_package_referencers_for_asset(p, False) if "MI_Club_Dancer" not in r]
            say("old %s used by %s, deleted %s" % (a, refs, EAL.delete_asset(p) if not refs else False))


words = [w for w in sys.argv[1:] if w in ("tex", "veil", "body", "clips", "old")] or ["tex", "veil", "body", "clips", "old"]
for w in words:
    {"tex": do_tex, "veil": do_veil, "body": do_body, "clips": do_clips, "old": do_old}[w]()
say("done")
