"""
G-50: the new bodies (4 prisoners, the second guard, the ship traders) and DT_CharacterLooks.

  body [names]   SourceArt/Art/Characters/G50/SK_*.fbx on the shared V3 skeletons, their pictures, a material instance, far versions
  lengths        G-58: elbow, wrist and finger bones of the prisoners' skeleton take their length from the mesh, not from the clip
  arms           G-55: textures and material of the arm wrestling arms
  idle [names]   Anim_Trader_*_Idle.fbx
  table          DT_CharacterLooks from Tools/UE5/looks_g50.json

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_characters_g50.py body idle table"
"""
import glob
import json
import os
import sys

import unreal

EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.SystemLibrary.get_project_directory()
SRC, D, RIG = ROOT + "SourceArt/Art/Characters/G50/", "/Game/Art/Characters/G50", "/Game/Art/Characters/Rigged"


def log(m):
    unreal.log_warning("VV [G50] " + m)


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
        log("FAILED " + name)
        return None
    return a


def skeleton(name):
    return unreal.load_asset(RIG + ("/SK_Guard_V3_Clean" if "Guard" in name and "Trader" not in name else "/SK_Prisoner_V3_Clean")).get_editor_property("skeleton")


def master():
    path = D + "/M_Character_G50"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    m = TOOLS.create_asset("M_Character_G50", D, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    st = unreal.MaterialSamplerType
    first = "Prisoner_G50_1"
    for i, (k, kind) in enumerate((("BC", st.SAMPLERTYPE_COLOR), ("N", st.SAMPLERTYPE_NORMAL), ("ORM", st.SAMPLERTYPE_MASKS))):
        t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, 300 * i)
        t.set_editor_property("parameter_name", k)
        t.set_editor_property("texture", unreal.load_asset("%s/Textures/T_%s_%s" % (D, first, k)))
        t.set_editor_property("sampler_type", kind)
        for pin, prop in {"BC": (("RGB", P.MP_BASE_COLOR),), "N": (("RGB", P.MP_NORMAL),), "ORM": (("R", P.MP_AMBIENT_OCCLUSION), ("G", P.MP_ROUGHNESS), ("B", P.MP_METALLIC))}[k]:
            if k == "BC":
                # the arm wrestling table flushes bare skin (vertex colour red on its arm meshes) through "SkinTint"; white = nothing
                node = lambda c, x, y: MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), x, y)
                tint, mask, lerp, mul = node("VectorParameter", -900, -500), node("VertexColor", -900, -300), node("LinearInterpolate", -600, -400), node("Multiply", -300, -200)
                tint.set_editor_property("parameter_name", "SkinTint")
                tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
                lerp.set_editor_property("const_a", 1.0)
                ok = [MEL.connect_material_expressions(tint, "", lerp, "B"), MEL.connect_material_expressions(mask, "R", lerp, "Alpha"),
                      MEL.connect_material_expressions(t, "RGB", mul, "A"), MEL.connect_material_expressions(lerp, "", mul, "B")]
                if not all(ok) or not MEL.connect_material_property(mul, "", prop):
                    log("LINK FAILED SkinTint %s" % ok)
            elif not MEL.connect_material_property(t, pin, prop):
                log("LINK FAILED %s %s" % (k, pin))
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    return m


SKIN_TONE, SKIN_GLOW = (0.56, 0.50, 0.465, 1), (0.10, 0.030, 0.018, 1)


def do_mat(names):
    """G-54: bare skin (ORM alpha) lets a little light in; everything else stays the default surface. Links only, nothing is deleted."""
    m = master()
    node = lambda c, x, y: MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), x, y)
    if m.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_FROM_MATERIAL_EXPRESSION:
        orm = MEL.get_material_property_input_node(m, P.MP_ROUGHNESS)
        col = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
        lit, flesh, pick, zero = node("ShadingModel", -500, 900), node("ShadingModel", -500, 1000), node("If", -200, 900), node("Constant", -500, 800)
        lit.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        flesh.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_PREINTEGRATED_SKIN)
        zero.set_editor_property("r", 0.5)
        warm, sub, thick = node("Constant3Vector", -500, 1150), node("Multiply", -200, 1150), node("Constant", -200, 1300)
        warm.set_editor_property("constant", unreal.LinearColor(1.0, 0.34, 0.20, 1))
        thick.set_editor_property("r", 0.55)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_FROM_MATERIAL_EXPRESSION)
        ok = [MEL.connect_material_expressions(orm, "A", pick, "A"), MEL.connect_material_expressions(zero, "", pick, "B")]
        ok += [MEL.connect_material_expressions(flesh, "", pick, "A > B"), MEL.connect_material_expressions(lit, "", pick, "A == B"), MEL.connect_material_expressions(lit, "", pick, "A < B")]
        ok += [MEL.connect_material_expressions(col, "", sub, "A"), MEL.connect_material_expressions(warm, "", sub, "B")]
        # the shading model pin is not a MaterialProperty in Python: everything goes through one attributes node
        nrm, att = MEL.get_material_property_input_node(m, P.MP_NORMAL), node("MakeMaterialAttributes", 100, 300)
        for src, pin, to in ((col, "", "BaseColor"), (nrm, "RGB", "Normal"), (orm, "R", "AmbientOcclusion"), (orm, "G", "Roughness"), (orm, "B", "Metallic"),
                             (sub, "", "SubsurfaceColor"), (thick, "", "Opacity"), (pick, "", "ShadingModel")):
            ok.append(MEL.connect_material_expressions(src, pin, att, to))
        m.set_editor_property("use_material_attributes", True)
        ok.append(MEL.connect_material_property(att, "", P.MP_MATERIAL_ATTRIBUTES))
        log("skin links %s" % ok)
    # how bare skin meets the game's strong light: a darker, warmer skin keeps its pores and blush instead of going white
    names_ = [str(n) for n in MEL.get_vector_parameter_names(m)]
    if "SkinTone" not in names_:
        att = MEL.get_material_property_input_node(m, P.MP_MATERIAL_ATTRIBUTES)
        inputs = [e for e in MEL.get_inputs_for_material_expression(m, att) if e]
        base = [e for e in inputs if isinstance(e, unreal.MaterialExpressionMultiply)]          # base colour comes first
        tex = [e for e in inputs if isinstance(e, unreal.MaterialExpressionTextureSampleParameter2D)]
        orm = next(e for e in tex if str(e.get_editor_property("parameter_name")) == "ORM")
        tone, one, lerp, mul = node("VectorParameter", -500, -700), node("Constant3Vector", -500, -850), node("LinearInterpolate", -200, -700), node("Multiply", 0, -500)
        glow, gmul = node("VectorParameter", -500, 1450), node("Multiply", -100, 1400)
        tone.set_editor_property("parameter_name", "SkinTone")
        tone.set_editor_property("default_value", unreal.LinearColor(*SKIN_TONE))
        one.set_editor_property("constant", unreal.LinearColor(1, 1, 1, 1))
        glow.set_editor_property("parameter_name", "SkinGlow")
        glow.set_editor_property("default_value", unreal.LinearColor(*SKIN_GLOW))
        ok = [MEL.connect_material_expressions(one, "", lerp, "A"), MEL.connect_material_expressions(tone, "", lerp, "B"), MEL.connect_material_expressions(orm, "A", lerp, "Alpha"),
              MEL.connect_material_expressions(base[0], "", mul, "A"), MEL.connect_material_expressions(lerp, "", mul, "B"), MEL.connect_material_expressions(mul, "", att, "BaseColor"),
              MEL.connect_material_expressions(base[0], "", gmul, "A"), MEL.connect_material_expressions(glow, "", gmul, "B"), MEL.connect_material_expressions(gmul, "", att, "SubsurfaceColor")]
        log("skin tone links %s" % ok)
    else:
        for e in unreal.ObjectIterator(unreal.MaterialExpressionVectorParameter):
            if e.get_path_name().startswith(m.get_path_name()) and str(e.get_editor_property("parameter_name")) in ("SkinTone", "SkinGlow"):
                e.set_editor_property("default_value", unreal.LinearColor(*(SKIN_TONE if str(e.get_editor_property("parameter_name")) == "SkinTone" else SKIN_GLOW)))
    log("skin tone %s glow %s" % (MEL.get_material_default_vector_parameter_value(m, "SkinTone"), MEL.get_material_default_vector_parameter_value(m, "SkinGlow")))
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)


def bodies(names):
    return [f for f in sorted(glob.glob(SRC + "SK_*.fbx")) if not names or any(n in f for n in names)]


def do_tex(names):
    for n in [os.path.basename(f)[3:-4] for f in bodies(names)]:
        for k in ("BC", "N", "ORM"):
            t = task(SRC + "Textures/T_%s_%s.png" % (n, k), "T_%s_%s" % (n, k), D + "/Textures")
            if k != "BC":
                t.set_editor_property("srgb", False)
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            EAL.save_loaded_asset(t, only_if_is_dirty=False)


def do_body(names):
    do_tex(names)
    files = bodies(names)
    shorts = [os.path.basename(f)[3:-4] for f in files]
    m = master()
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    for f, n in zip(files, shorts):
        p = "%s/MI_%s" % (D, n)
        mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, m)
        for k in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset("%s/Textures/T_%s_%s" % (D, n, k)))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, only_if_is_dirty=False)
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = True, True, False, False, False
        o.mesh_type_to_import, o.skeleton, o.create_physics_asset = unreal.FBXImportType.FBXIT_SKELETAL_MESH, skeleton(n), False
        o.skeletal_mesh_import_data.set_editor_property("update_skeleton_reference_pose", False)
        o.skeletal_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        sk = task(f, "SK_" + n, D, o)
        if not sk:
            continue
        mats = sk.get_editor_property("materials")
        new = []
        for q in mats:                      # the array hands out copies: a new list, or the mesh stays grey
            q = q.copy()
            q.set_editor_property("material_interface", mi)
            new.append(q)
        sk.set_editor_property("materials", new)
        ok = sub.regenerate_lod(sk, 4, True, False)
        EAL.save_loaded_asset(sk, only_if_is_dirty=False)
        b = sk.get_bounds()
        log("SK_%s skeleton %s, slots %d, half size %s, far versions %s verts %s" % (n, sk.get_editor_property("skeleton").get_name(), len(mats), [round(v, 1) for v in b.box_extent.to_tuple()], ok,
            [q.get_editor_property("material_interface").get_name() for q in sk.get_editor_property("materials")] + [sub.get_num_verts(sk, i) for i in range(sub.get_lod_count(sk))]))


def do_lengths(_):
    """G-58: Koca's arms are longer than the ones the clips were made on. The clips stay as they are: they turn the bones, the mesh says how long they are."""
    sk = skeleton("Prisoner")
    pose = unreal.AnimPoseExtensions.get_reference_pose(sk)
    names = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(pose)]
    tree = sk.get_editor_property("bone_tree")
    if len(names) != len(tree):
        log("FAILED lengths: %d names, %d bones" % (len(names), len(tree)))
        return
    want = [i for i, n in enumerate(names) if "ForeArm" in n or "Hand" in n]
    for i in want:
        q = tree[i].copy()                      # the array hands out copies; writing the element back reaches the skeleton
        q.set_editor_property("translation_retargeting_mode", unreal.BoneTranslationRetargetingMode.SKELETON)
        tree[i] = q
    now = sk.get_editor_property("bone_tree")
    ok = [names[i] for i in range(len(names)) if now[i].get_editor_property("translation_retargeting_mode") == unreal.BoneTranslationRetargetingMode.SKELETON]
    log("lengths from the mesh %s: %d of %d bones, %s" % (len(ok) == len(want), len(ok), len(names), ok[:3]))
    if len(ok) == len(want):
        EAL.save_loaded_asset(sk, only_if_is_dirty=False)


def do_arms(_):
    """G-55: the arm wrestling arms (SK_ArmW_*) still have V3's UVs; Koca's G-54 sheet, smaller, stays for them alone."""
    n = "Koca_WrestleArms"
    p = "%s/MI_%s" % (D, n)
    mi = unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset("MI_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master())
    for k in ("BC", "N", "ORM"):
        t = task(SRC + "Textures/T_%s_%s.png" % (n, k), "T_%s_%s" % (n, k), D + "/Textures")
        if k != "BC":
            t.set_editor_property("srgb", False)
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
        EAL.save_loaded_asset(t, only_if_is_dirty=False)
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, only_if_is_dirty=False)
    log("MI_" + n)


def do_idle(names):
    for f in sorted(glob.glob(SRC + "Anim_*.fbx")):
        n = os.path.basename(f)[:-4]
        if names and not any(q in n for q in names):
            continue
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, skeleton(n)
        o.automated_import_should_detect_type = False
        a = task(f, n, D, o)
        if a:
            EAL.save_loaded_asset(a, only_if_is_dirty=False)
            log("%s %.2f s" % (n, a.get_play_length()))


def do_table(_):
    path = "/Game/Data/DT_CharacterLooks"
    dt = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if dt is None:
        f = unreal.DataTableFactory()
        f.set_editor_property("struct", unreal.load_object(None, "/Script/RocketYard.RYCharacterLookRow"))
        dt = TOOLS.create_asset("DT_CharacterLooks", "/Game/Data", unreal.DataTable, f)
    ref = lambda p: "%s.%s" % (p, p.rsplit("/", 1)[1]) if EAL.does_asset_exist(p) else "None"
    v = lambda p: dict(X=p[0], Y=p[1], Z=p[2])
    rows = []
    for name, q in json.load(open(ROOT + "Tools/UE5/looks_g50.json", encoding="utf8")).items():
        folder, body = q.get("folder", D), q["body"]
        row = dict(Name=name, Mesh=ref("%s/SK_%s" % (folder, body)), Material=ref(q.get("material") or "%s/MI_%s" % (folder, body)))
        if name.startswith("Prisoner"):
            row["ArmMaterial"] = ref(q["arm_material"]) if q.get("arm_material") else row["Material"]
            row["FirstPersonArms"] = ref("%s/SK_%s" % (folder, q.get("fp_arms", "Koca_FPArms")))
            row.update(CardAt=v(q["card_at"]), CardNormal=v(q["card_normal"]), CardUp=v(q["card_up"]), HeadlampShift=v(q.get("headlamp_shift", (0, 0, 0))), HeadlampScale=q.get("headlamp_scale", 1.0))
        rows.append(row)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_string(dt, json.dumps(rows))
    EAL.save_loaded_asset(dt, only_if_is_dirty=False)
    log("DT_CharacterLooks %s: %s" % (ok, [(r["Name"], r["Mesh"]) for r in rows]))


if __name__ == "__main__":
    steps = {"mat": do_mat, "tex": do_tex, "body": do_body, "arms": do_arms, "lengths": do_lengths, "idle": do_idle, "table": do_table}
    names = [w for w in sys.argv[1:] if w not in steps]
    for w in sys.argv[1:]:
        if w in steps:
            steps[w](names)
