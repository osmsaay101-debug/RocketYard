"""
G-161: the shared body, everything it can wear, and the tables of the character editor.

  mat                M_Avatar, the one material of body and clothes (tints, skin tone, stubble, scar, freckles)
                     (to build it again, delete Content/Art/Characters/Avatar/M_Avatar.uasset first: the guard class keeps the old one rooted)
  ui                 the glass and the backdrop of the character editor's picture (the stage class keeps the backdrop rooted: delete it first)
  lods               the recipe for the far versions; they keep the shapes, or a fat man would be thin from afar
  body [names]       SourceArt/Art/Characters/Avatar/SK_Av_*.fbx, their pictures and material instances. No name: all of them
  clips              the guard's clips on the shared skeleton (SourceArt/Art/Characters/Avatar/Anim_Av_*.fbx)
  npc                what guards and traders need: sockets of the canteen's keeper, the guards' walk, the traders of DT_ShipFits
  wrestle            G-167: the drawn arms of the arm wrestling table (SK_ArmW_*), M_Avatar on skin, sleeve and bare upper arm
  tables             DT_AvatarParts from rows/*.json and Tools/UE5/avatar_g161.json, DT_AvatarColors, DT_AvatarPresets

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_avatar_g161.py mat lods body tables"
"""
import glob
import json
import os
import sys

import unreal

EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
ROOT = unreal.SystemLibrary.get_project_directory()
SRC, D = ROOT + "SourceArt/Art/Characters/Avatar/", "/Game/Art/Characters/Avatar"
RIG = "/Game/Art/Characters/Rigged/SK_Prisoner_V3_Clean"
SMALL = ("Brows", "Glasses", "Moustache", "Extra")          # no shadow of their own, two far versions


def log(m):
    unreal.log_warning("VV [G161] " + str(m))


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


def asset(name, folder, cls, factory):
    p = folder + "/" + name
    return unreal.load_asset(p) if EAL.does_asset_exist(p) else TOOLS.create_asset(name, folder, cls, factory)


# ---------------------------------------------------------------------------------------------------- material
class Graph:
    def __init__(self, m):
        self.m, self.y = m, 0

    def node(self, cls, **props):
        self.y += 150
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -300 - 250 * (self.y // 150 % 6), self.y // 3)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, a, b, pin):
        a, out = a if isinstance(a, tuple) else (a, "")
        if not MEL.connect_material_expressions(a, out, b, pin):
            log("LINK FAILED %s.%s -> %s.%s" % (a.get_name(), out, b.get_name(), pin))
        return b

    def op(self, cls, a, b, **props):
        n = self.node(cls, **props)
        self.link(a, n, "A")
        self.link(b, n, "B")
        return n

    def mix(self, a, b, t):
        n = self.op("LinearInterpolate", a, b)
        return self.link(t, n, "Alpha")

    def vec(self, name, c):
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*c))

    def num(self, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=v)

    def rgb(self, *c):
        return self.node("Constant3Vector", constant=unreal.LinearColor(*c))

    def tex(self, name, kind, path):
        return self.node("TextureSampleParameter2D", parameter_name=name, texture=unreal.load_asset(path), sampler_type=kind)


def do_mat(_):
    p = D + "/M_Avatar"
    if EAL.does_asset_exist(p):
        m = unreal.load_asset(p)
        MEL.delete_all_material_expressions(m)
    else:
        m = TOOLS.create_asset("M_Avatar", D, unreal.Material, unreal.MaterialFactoryNew())
    st, T = unreal.MaterialSamplerType, D + "/Textures/T_Av_Body_"
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_morph_targets", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_FROM_MATERIAL_EXPRESSION)
    m.set_editor_property("use_material_attributes", True)
    g = Graph(m)
    bc, nrm = g.tex("BC", st.SAMPLERTYPE_COLOR, T + "BC"), g.tex("N", st.SAMPLERTYPE_NORMAL, T + "N")
    orm, msk, mrk = (g.tex(k, st.SAMPLERTYPE_MASKS, T + k) for k in ("ORM", "M", "Marks"))
    white = g.rgb(1, 1, 1)
    pins = []
    for n in ("M", "A", "B", "C"):
        pins.append(unreal.CustomInput())
        pins[-1].set_editor_property("input_name", n)
    # weights, not one lerp over the other: where two colours meet there is no pale seam
    tint = g.node("Custom", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="Tints", inputs=pins,
                  code="float S = M.r + M.g + M.b;\nreturn (A * M.r + B * M.g + C * M.b + saturate(1 - S)) / max(1, S);")
    g.link((msk, "RGB"), tint, "M")
    for pin, name in (("A", "TintA"), ("B", "TintB"), ("C", "TintC")):
        g.link((g.vec(name, (1, 1, 1, 1)), ""), tint, pin)
    col = g.op("Multiply", (bc, "RGB"), tint)
    # the skin's marks; only the body pays for them
    hair = g.vec("StubbleColor", (.05, .03, .02, 1))
    stub = g.op("Multiply", (mrk, "R"), g.num("Stubble", 0.0))
    scar = g.op("Multiply", (mrk, "G"), g.num("Scar", 0.0))
    frek = g.op("Multiply", (mrk, "B"), g.num("Freckles", 0.0))
    skin = g.op("Multiply", (bc, "RGB"), g.mix(white, g.rgb(.62, .40, .27), frek))
    skin = g.mix(skin, g.op("Multiply", (bc, "RGB"), g.rgb(1.28, .74, .66)), scar)
    body = g.op("Multiply", skin, tint)
    pick = g.node("StaticSwitchParameter", parameter_name="Body", default_value=False)
    g.link(body, pick, "True")
    g.link(col, pick, "False")
    # skin tone on bare skin (ORM alpha), then the stubble over it in its own colour
    tone = g.mix(white, g.vec("SkinTone", (.56, .50, .465, 1)), (orm, "A"))
    toned = g.op("Multiply", pick, tone)
    beard = g.mix(toned, hair, stub)
    pick2 = g.node("StaticSwitchParameter", parameter_name="Body", default_value=False)
    g.link(beard, pick2, "True")
    g.link(toned, pick2, "False")
    glow = g.op("Multiply", pick2, g.vec("SkinGlow", (.18, .055, .035, 1)))
    lit, flesh = g.node("ShadingModel", shading_model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT), g.node("ShadingModel", shading_model=unreal.MaterialShadingModel.MSM_PREINTEGRATED_SKIN)
    which, half, thick = g.node("If"), g.node("Constant", r=.5), g.node("Constant", r=.55)
    g.link((orm, "A"), which, "A")
    g.link(half, which, "B")
    g.link(flesh, which, "A > B")
    g.link(lit, which, "A == B")
    g.link(lit, which, "A < B")
    # G-125: the bulbs of the canteen hut light its keeper without a lamp (LampsOn is custom primitive data 1; everywhere else 0)
    way = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(g.rgb(0.0, .72, .69), way, "")
    pins = []
    for n in ("N", "L", "Base", "Warm", "On", "Skin", "AO"):
        pins.append(unreal.CustomInput())
        pins[-1].set_editor_property("input_name", n)
    hut = g.node("Custom", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, description="LampOfTheHut", inputs=pins, code="float W = saturate(dot(normalize(N), normalize(L)) * 0.5 + 0.5);\n"
                 "return Base * Warm * (0.6 * On * lerp(1, 1.4, Skin) * lerp(0.5, 1, AO) * lerp(0.3, 1, W * W));")
    on = g.node("ScalarParameter", parameter_name="LampsOn", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)
    for src, pin in ((g.node("PixelNormalWS"), "N"), (way, "L"), (pick2, "Base"), (g.rgb(1.0, .84, .64), "Warm"), (on, "On"), ((orm, "A"), "Skin"), ((orm, "R"), "AO")):
        g.link(src, hut, pin)
    att = g.node("MakeMaterialAttributes")
    for src, pin in ((pick2, "BaseColor"), ((nrm, "RGB"), "Normal"), ((orm, "R"), "AmbientOcclusion"), ((orm, "G"), "Roughness"), ((orm, "B"), "Metallic"),
                     (glow, "SubsurfaceColor"), (hut, "EmissiveColor"), (thick, "Opacity"), (which, "ShadingModel")):
        g.link(src, att, pin)
    if not MEL.connect_material_property(att, "", P.MP_MATERIAL_ATTRIBUTES):
        log("LINK FAILED attributes")
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)
    log("M_Avatar %s %s" % ([str(n) for n in MEL.get_vector_parameter_names(m)], [str(n) for n in MEL.get_scalar_parameter_names(m)]))


# ---------------------------------------------------------------------------------------------------- pictures
def do_ui(_):
    """M_UI_AvatarStage shows the stage's picture (M_UI_CharacterPreview has no texture in its sampler and never compiled); M_AvatarBackdrop is what he stands before."""
    for name in ("M_UI_AvatarStage", "M_AvatarBackdrop"):
        m = asset(name, "/Game/UI/Avatar", unreal.Material, unreal.MaterialFactoryNew())
        MEL.delete_all_material_expressions(m)
        if name == "M_UI_AvatarStage":
            m.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
            t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0)
            t.set_editor_property("parameter_name", "PreviewRT")
            t.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/Black"))
            t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
            MEL.connect_material_property(t, "RGB", P.MP_EMISSIVE_COLOR)
        else:
            c = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, 0)
            c.set_editor_property("parameter_name", "Color")
            c.set_editor_property("default_value", unreal.LinearColor(.050, .066, .084, 1))
            MEL.connect_material_property(c, "", P.MP_BASE_COLOR)
            for i, (v, prop) in enumerate(((.92, P.MP_ROUGHNESS), (.15, P.MP_SPECULAR))):
                k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 200 + 120 * i)
                k.set_editor_property("r", v)
                MEL.connect_material_property(k, "", prop)
        MEL.recompile_material(m)
        log("%s %s" % (name, EAL.save_loaded_asset(m, False)))


def do_pictures(n, sizes=None):
    """T_Av_<n>_*; returns the kinds there are."""
    out = []
    for k in ("BC", "N", "ORM", "M", "Marks"):
        f = SRC + "Textures/T_Av_%s_%s.png" % (n, k)
        if not os.path.exists(f):
            continue
        t = task(f, "T_Av_%s_%s" % (n, k), D + "/Textures")
        if not t:
            continue
        if k != "BC":
            t.set_editor_property("srgb", False)
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
        big = max(t.blueprint_get_size_x(), t.blueprint_get_size_y())
        # which tint goes where and where the marks lie does not need the fine sheet
        t.set_editor_property("max_texture_size", min(2048 if n == "Body" else 1024, big) if k in ("M", "Marks") else 0)
        EAL.save_loaded_asset(t, only_if_is_dirty=False)
        out.append(k)
    return out


def instance(n, kinds):
    mi = asset("MI_Av_" + n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(D + "/M_Avatar"))
    for k in kinds:
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset("%s/Textures/T_Av_%s_%s" % (D, n, k)))
    MEL.set_material_instance_static_switch_parameter_value(mi, "Body", "Marks" in kinds)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, only_if_is_dirty=False)
    return mi


# ---------------------------------------------------------------------------------------------------- meshes
def do_lods(_):
    for name, steps in (("LOD_Avatar", ((1., 1.), (.42, .50), (.22, .22), (.10, .08))), ("LOD_Avatar_Small", ((1., 1.), (.30, .45), (.13, .18)))):
        f = unreal.DataAssetFactory()
        f.set_editor_property("data_asset_class", unreal.SkeletalMeshLODSettings)
        a = asset(name, D, unreal.SkeletalMeshLODSettings, f)
        groups = []
        for screen, keep in steps:
            q = unreal.SkeletalMeshLODGroupSettings()
            q.set_editor_property("screen_size", unreal.PerPlatformFloat(screen))
            r = q.get_editor_property("reduction_settings")
            r.set_editor_property("num_of_triangles_percentage", keep)
            r.set_editor_property("remap_morph_targets", True)
            q.set_editor_property("reduction_settings", r)
            groups.append(q)
        a.set_editor_property("lod_groups", groups)
        EAL.save_loaded_asset(a, only_if_is_dirty=False)
        log("%s %s" % (name, [(g.get_editor_property("screen_size").get_editor_property("default"), g.get_editor_property("reduction_settings").get_editor_property("remap_morph_targets")) for g in a.get_editor_property("lod_groups")]))


def mesh(f, name, mi, small):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = True, True, False, False, False
    o.mesh_type_to_import, o.skeleton, o.create_physics_asset = unreal.FBXImportType.FBXIT_SKELETAL_MESH, unreal.load_asset(RIG).get_editor_property("skeleton"), False
    q = o.skeletal_mesh_import_data
    q.set_editor_property("update_skeleton_reference_pose", False)
    q.set_editor_property("import_morph_targets", True)
    q.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sk = task(f, name, D, o)
    if not sk:
        return None
    new = []
    for s in sk.get_editor_property("materials"):      # the array hands out copies: a new list, or the mesh stays grey
        s = s.copy()
        s.set_editor_property("material_interface", mi)
        new.append(s)
    sk.set_editor_property("materials", new)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    ok = "-"
    if "_FP" not in name:
        sk.set_editor_property("lod_settings", unreal.load_asset(D + ("/LOD_Avatar_Small" if small else "/LOD_Avatar")))
        ok = sub.regenerate_lod(sk, 3 if small else 4, True, False)
    if name == "SK_Av_Body":
        phys = unreal.load_asset(RIG).get_editor_property("physics_asset")
        old = unreal.load_asset("/Game/Art/Characters/G50/SK_Zargana").get_editor_property("physics_asset") or phys
        sk.set_editor_property("physics_asset", old)                                                    # knocked out bodies fall as before
        log("physics %s" % (old and old.get_name()))
    EAL.save_loaded_asset(sk, only_if_is_dirty=False)
    morphs = [str(m) for m in sk.get_all_morph_target_names()] if hasattr(sk, "get_all_morph_target_names") else [m.get_name() for m in sk.get_editor_property("morph_targets")]
    log("%s far versions %s verts %s, %d shapes, slots %d" % (name, ok, [sub.get_num_verts(sk, i) for i in range(sub.get_lod_count(sk))], len(morphs), len(new)))
    return sk


def names_in_source():
    return [os.path.basename(f)[6:-4] for f in sorted(glob.glob(SRC + "SK_Av_*.fbx"))]


def do_body(want):
    for n in names_in_source():
        if n.startswith("FP") or (want and n not in want):
            continue
        slot = n.split("_")[0]
        mi = instance(n, do_pictures(n))
        mesh(SRC + "SK_Av_%s.fbx" % n, "SK_Av_" + n, mi, slot in SMALL)
        for own in (["FPArms"] if n == "Body" else ["FP_" + n]):
            if os.path.exists(SRC + "SK_Av_%s.fbx" % own):
                mesh(SRC + "SK_Av_%s.fbx" % own, "SK_Av_" + own, mi, False)
        unreal.SystemLibrary.collect_garbage()


def do_clips(want):
    for f in sorted(glob.glob(SRC + "Anim_Av_*.fbx")):
        n = os.path.basename(f)[:-4]
        if want and not any(w in n for w in want):
            continue
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = False, False, True, False, False
        o.mesh_type_to_import, o.skeleton = unreal.FBXImportType.FBXIT_ANIMATION, unreal.load_asset(RIG).get_editor_property("skeleton")
        o.automated_import_should_detect_type = False
        a = task(f, n, D, o)
        if a:
            EAL.save_loaded_asset(a, only_if_is_dirty=False)
            log("%s %.2f s" % (n, a.get_play_length()))


def do_npc(_):
    # the keeper's things hang where they hung on his old body: the bones are the same
    body, old = unreal.load_asset(D + "/SK_Av_Body"), unreal.load_asset("/Game/Art/Characters/G50/SK_Trader_Canteen")
    for name in ("Rag", "Serve"):
        was = old.find_socket(name)
        s = body.find_socket(name)
        if s is None or s.get_outer() != body:
            s = unreal.new_object(unreal.SkeletalMeshSocket, body)
            s.set_socket_parent(body, was.get_editor_property("bone_name"))
            body.add_socket(s, False)
            unreal.SkeletalMeshEditorSubsystem.rename_socket(body, s.get_editor_property("socket_name"), name)
        s.set_socket_parent(body, was.get_editor_property("bone_name"))
        s.set_socket_local_transform(was.get_socket_local_transform())
        log("socket %s on %s" % (s.get_editor_property("socket_name"), s.get_editor_property("bone_name")))
    EAL.save_loaded_asset(body, only_if_is_dirty=False)
    # the guards walk as fast as their feet say (create_locomotion_sets.py)
    clip = lambda n: unreal.load_asset(D + "/Anim_Av_Guard_" + n)
    bs = asset("BS_Av_Guard_Locomotion", "/Game/Art/Characters/Animation", unreal.RYLocomotionBlendSet, unreal.DataAssetFactory())
    moving = []
    for n, rate in (("Walk", 1.6), ("Run", 1.0)):
        q = unreal.RYLocomotionSample()
        q.set_editor_property("anim", clip(n))
        q.set_editor_property("speed", 0.0)
        q.set_editor_property("max_play_rate", rate)
        moving.append(q)
        st = unreal.RYLocomotionBlendSet.measure_stride(clip(n), "LeftFoot", "RightFoot")
        log("guard %s: %.1f cm/s, feet down at %.2f and %.2f, %s" % (n, st.speed, st.left_plant_phase, st.right_plant_phase, st.valid))
    bs.set_editor_property("idle", clip("Idle"))
    bs.set_editor_property("moving", moving)
    EAL.save_loaded_asset(bs, only_if_is_dirty=False)
    # the hand that aims (AimingHand in AI_GuardPatrol.cpp)
    X = unreal.AnimPoseExtensions
    for t in (.35, .5, .65):
        t *= clip("Tase").get_play_length()
        h = X.get_bone_pose(X.get_anim_pose_at_time(clip("Tase"), t, unreal.AnimPoseEvaluationOptions()), "RightHand", unreal.AnimPoseSpaces.WORLD)
        log("aiming hand at %.2f s: FQuat(%.5f, %.5f, %.5f, %.5f), FVector(%.2f, %.2f, %.2f), scale %.2f" % ((t, h.rotation.x, h.rotation.y, h.rotation.z, h.rotation.w) + h.translation.to_tuple() + (h.scale3d.x,)))
    # the ships' traders
    dt = unreal.load_asset("/Game/Data/DT_ShipFits")
    rows = json.loads(unreal.DataTableFunctionLibrary.export_data_table_to_json_string(dt))
    for r in rows:
        if unreal.load_asset("/Game/Data/DT_AvatarPresets") and "Trader_" + r["Name"] in PRESETS():
            r["TraderLook"], r["TraderMesh"] = "Trader_" + r["Name"], "None"
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_string(dt, json.dumps(rows))
    EAL.save_loaded_asset(dt, only_if_is_dirty=False)
    log("DT_ShipFits %s %s" % (ok, [(r["Name"], r.get("TraderLook"), len(r["Parts"]), r["TraderIdle"][-40:]) for r in rows]))


def PRESETS():
    return json.load(open(ROOT + "Tools/UE5/avatar_g161.json", encoding="utf8"))["presets"]


# ---------------------------------------------------------------------------------------------------- tables
def lin(h):
    """'#RRGGBB' as the eye sees it -> linear"""
    f = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return dict(zip("RGB", (round(f(int(h[i:i + 2], 16) / 255.), 5) for i in (1, 3, 5))), A=1.)


def table(name, struct, rows):
    f = unreal.DataTableFactory()
    f.set_editor_property("struct", unreal.load_object(None, "/Script/RocketYard." + struct))
    dt = asset(name, "/Game/Data", unreal.DataTable, f)
    ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_string(dt, json.dumps(rows))
    EAL.save_loaded_asset(dt, only_if_is_dirty=False)
    log("%s %s: %d rows" % (name, ok, len(rows)))


def do_tables(_):
    conf = json.load(open(ROOT + "Tools/UE5/avatar_g161.json", encoding="utf8"))
    ref = lambda n: "%s/%s.%s" % (D, n, n) if EAL.does_asset_exist(D + "/" + n) else ""
    v = lambda p: dict(X=p[0], Y=p[1], Z=p[2])
    data = {}
    for f in glob.glob(SRC + "rows/*.json"):
        q = json.load(open(f, encoding="utf8"))
        data[q["name"]] = q
    rows, seen = [], {}
    for slot, codes in conf["codes"].items():
        for code, name in codes.items():
            q = data.get(name)
            if not q or not ref("SK_Av_" + name):
                log("no part " + name)
                continue
            npc = q["npc"] or name in conf["npc"]
            row = dict(Name=name, Slot=slot, Code=int(code), DisplayName=q["title"], Mesh=ref("SK_Av_" + name), OwnSleeves=ref("SK_Av_FP_" + name), bNpcOnly=npc,
                       bHidesHair=q["hide_hair"], bCastShadow=slot not in SMALL, NumTints=0 if npc else len(q["colours"]), UnderHat=q.get("under_hat", 1.), OverCoat=conf["over_coat"].get(name, 0.),
                       UnderSleeve=float(slot == "Top" and min(-q["box"][0][0], q["box"][1][0]) > .66), Tints=[lin(c) for c in q["colours"]],
                       bLongSleeves=slot == "Top" and min(-q["box"][0][0], q["box"][1][0]) > .45)
            icon = "/Game/UI/Avatar/T_AvIcon_" + name
            if EAL.does_asset_exist(icon):
                row["Icon"] = "%s.T_AvIcon_%s" % (icon, name)
            if q.get("card_at"):
                mv = q["card_moves"]
                row.update(bCard=True, CardAt=v(q["card_at"]), CardNormal=v(q["card_normal"]), CardUp=v(q["card_up"]),
                           CardMoves=[v(p) for s in ("Fat", "Thin", "Bulk", "Belly") for p in mv[s]])
            row.update({k: v(p) if isinstance(p, list) else p for k, p in conf.get("lamp", {}).get(name, {}).items()})
            rows.append(row)
            seen[name] = 1
    log("parts without a code: %s" % sorted(n for n in data if n not in seen and n != "Body"))
    table("DT_AvatarParts", "RYAvatarPartRow", rows)
    rows = []
    for pal, codes in conf["colors"].items():
        for code, (name, h) in codes.items():
            c = dict(R=h[0], G=h[1], B=h[2], A=1.) if isinstance(h, list) else lin(h)
            rows.append(dict(Name=name, Palette=pal, Code=int(code), Color=c))
    table("DT_AvatarColors", "RYAvatarColorRow", rows)
    rows = []
    for name, q in conf["presets"].items():
        rows.append(dict(Name=name, DisplayName=q.get("title", ""), Parts=[p for p in q["parts"] if p in seen], Shapes=q.get("shapes", {}), Colors=q.get("colors", {}), Marks=q.get("marks", {})))
        gone = [p for p in q["parts"] if p not in seen]
        if gone:
            log("preset %s lacks %s" % (name, gone))
    table("DT_AvatarPresets", "RYAvatarPresetRow", rows)


def do_wrestle(names):
    rig, src = "/Game/Art/Characters/Rigged", ROOT + "SourceArt/Art/Characters/Rigged/"
    cloth = unreal.load_asset(D + "/MI_Av_Top_Jumpsuit")
    for kind in ("Clasp", "Open", "Grip"):
        name = "SK_ArmW_" + kind
        mi = asset("MI_ArmW_" + kind, rig, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, unreal.load_asset(D + "/M_Avatar"))
        for k in ("BC", "N", "ORM"):
            t = task("%sTextures/T_ArmW_%s_%s.png" % (src, kind, k), "T_ArmW_%s_%s" % (kind, k), rig + "/Textures")
            if k != "BC":
                t.set_editor_property("srgb", False)
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if k == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
            EAL.save_loaded_asset(t, only_if_is_dirty=False)
            MEL.set_material_instance_texture_parameter_value(mi, k, t)
        MEL.set_material_instance_static_switch_parameter_value(mi, "Body", False)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, only_if_is_dirty=False)
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_as_skeletal, o.import_textures, o.import_materials, o.import_animations, o.create_physics_asset = True, True, False, False, False, False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
        o.skeletal_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        sk = task(src + name + ".fbx", name, rig, o)
        new = []
        for i, s in enumerate(sk.get_editor_property("materials")):
            s = s.copy()
            s.set_editor_property("material_interface", cloth if "Sleeve" in str(s.get_editor_property("material_slot_name")) else mi)
            new.append(s)
        sk.set_editor_property("materials", new)
        EAL.save_loaded_asset(sk, only_if_is_dirty=False)
        EAL.save_loaded_asset(sk.get_editor_property("skeleton"), only_if_is_dirty=False)
        q = sk.get_bounds()
        log("%s slots %s centre %s extent %s" % (name, [(str(s.get_editor_property("material_slot_name")), s.get_editor_property("material_interface").get_name()) for s in new], q.origin, q.box_extent))


if __name__ == "__main__":
    steps = {"mat": do_mat, "ui": do_ui, "lods": do_lods, "body": do_body, "clips": do_clips, "tables": do_tables, "npc": do_npc, "wrestle": do_wrestle}
    names = [w for w in sys.argv[1:] if w not in steps]
    if "mat" in sys.argv and not EAL.does_asset_exist(D + "/Textures/T_Av_Body_Marks"):
        do_pictures("Body")
    for w in sys.argv[1:]:
        if w in steps:
            steps[w](names)
