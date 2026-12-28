"""
G-37: the mine under the volcano and the rocket silo, over the existing asset paths.

  import  textures, materials and meshes from SourceArt/Art/MainIsland/Mine (names after it import only those; "mats" = materials)
  check   compares sizes, slots, LODs and collision with the old models
  map     changes on the map, then saves it: the new models show their own materials, small things and the lights of the cave are
          only drawn near the player, props deep in the mountain cast no shadows

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_mine_g37.py import"
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = unreal.SystemLibrary.get_project_directory()
SRC = ROOT + "SourceArt/Art/MainIsland/Mine/"
DEST = "/Game/Art/MainIsland/Mine"
MATS, TEXS, COLS = DEST + "/Materials", DEST + "/Textures", DEST + "/Collision"
DORM = "/Game/Art/DormIsland/Materials/"
MAP = "/Game/Maps/Main/Map_Island_Main"
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector

SETS = ("Timber", "Machine", "Cage", "Furnace", "Silo", "SecretDoor")
CAVE, LIFT = "/Game/Art/Cave", "/Game/Art/MineElevator"
BIG, MID, NEAR = ((1.0, 1.0), (0.45, 0.55)), ((1.0, 1.0), (0.45, 0.40), (0.15, 0.14)), ((1.0, 1.0), (0.45, 0.28), (0.15, 0.10))
SMALL, ONE = ((1.0, 1.0), (0.4, 0.18), (0.15, 0.07)), ((1.0, 1.0),)
# mesh: (folder, LODs (part of the triangles, screen size), old bounds in cm, collision)
#   collision: "old" = the old shape, kept as <mesh>_Col and used for every trace and step; "hull" = one convex hull round each old lump;
#   "boxes" = boxes_g37.json, boxes_g49.json; "self" = its own triangles; a list = boxes (centre, size)
MESHES = {
    "SM_Cave_CentralHall": (CAVE, BIG, (-1335, -1476, -64, 1335, 1453, 894), "old"),
    "SM_Cave_CrystalChamber": (CAVE, BIG, (-1235, -1740, -64, 2020, 1740, 808), "old"),
    "SM_Cave_ChamberWalls": (CAVE, BIG, (-1230, -883, -70, 1129, 892, 490), "self"),
    "SM_Cave_SecretDoor": (CAVE, ONE, (-63, -157, -69, 12, 159, 315), "self"),
    "SM_Cave_SecretPassage": (CAVE, BIG, (-1218, -430, -70, -55, 517, 760), "self"),
    "SM_Cave_MouthCollar": (CAVE, BIG, (-245, -552, -52, 250, 552, 781), "self"),
    "SM_SecretDoor_LampBracket": (CAVE, SMALL, (-6, -5, -24, 2, 5, 11), "boxes"),
    "SM_SecretDoor_LampArm": (CAVE, SMALL, (-13, -10, -34, 49, 9, 6), "boxes"),
    "SM_SecretDoor_LeverBase": (CAVE, SMALL, (-23, -20, -1, 24, 16, 40), "boxes"),
    "SM_SecretDoor_LeverHandle": (CAVE, SMALL, (-5, -7, -20, 5, 7, 67), "boxes"),
    "SM_Cave_TunnelWide": (CAVE, BIG, (-500, -540, -195, 500, 518, 569), "old"),
    "SM_Cave_EntrancePortal": (CAVE, BIG, (-468, -567, -55, 347, 599, 696), "old"),
    "SM_Cave_RockPillar": (CAVE, MID, (-130, -124, -6, 152, 136, 729), "old"),
    "SM_Cave_FloorBoulders": (CAVE, NEAR, (-177, -126, -11, 168, 130, 88), "old"),
    "SM_Cave_StalagmiteCluster": (CAVE, NEAR, (-106, -126, -14, 145, 114, 238), "old"),
    "SM_Cave_RubbleCollapse": (CAVE, MID, (-233, -253, -6, 218, 267, 310), "old"),
    "SM_Cave_TimberArch": (CAVE, MID, (-26, -355, 0, 26, 355, 414), [((0, 320, 195), (42, 42, 390)), ((0, -320, 195), (42, 42, 390)), ((0, 0, 392), (48, 710, 44))]),
    "SM_Cave_LanternPost": (CAVE, NEAR, (-11, -12, 0, 58, 12, 250), [((0, 0, 125), (22, 22, 250)), ((27, 0, 236), (54, 16, 16)), ((46, 0, 206), (22, 22, 34))]),
    "SM_Cave_RailStraight": (CAVE, NEAR, (-300, -70, 0, 300, 70, 22), [((0, 52, 16), (600, 12, 12)), ((0, -52, 16), (600, 12, 12)), ((0, 0, 6), (530, 140, 12))]),
    "SM_Cave_RailBend": (CAVE, NEAR, (-5, -80, 0, 1080, 760, 22), []),              # G-264: in the hall from the entrance to the elevator; without collision, people and the tuktuk go over it
    "SM_Cave_Minecart": (CAVE, NEAR, (-95, -54, 2, 95, 54, 100), [((0, 0, 51), (154, 106, 98)), ((0, 0, 88), (190, 86, 14))]),
    "SM_Cave_CrateStack": (CAVE, NEAR, (-78, -74, 0, 90, 63, 144), [((-35, -22, 42), (86, 86, 84)), ((55, 28, 36), (70, 70, 72)), ((-20, -10, 114), (60, 60, 60)), ((55, -48, 44), (52, 52, 88))]),
    "SM_MineOreNode_Iron": (LIFT, NEAR, (-78, -77, -19, 88, 69, 121), "hull"),
    "SM_MineBlock_Dirt": (LIFT, ONE, (-166, -176, -158, 181, 169, 159), [((0, 0, 0), (260, 260, 260))]),
    "SM_MineElevator_Cage": (LIFT, MID, (-127, -126, 0, 127, 126, 360), "boxes"),
    "SM_MineElevator_FloorHatch": (LIFT, NEAR, (0, -72, 0, 144, 72, 13.6), "boxes"),
    "SM_MineWinch_Frame": (LIFT, MID, (-149.5, -197.5, 0, 143, 197.5, 256), "boxes"),
    "SM_MineWinch_Pulley": (LIFT, NEAR, (-71, -34, -71, 71, 40, 71), "boxes"),
    "SM_MineWinch_Cable": (LIFT, ONE, (-4.5, -4.5, -100, 4.5, 4.5, 0), "boxes"),
    "SM_MineTimber_Post": (LIFT, SMALL, (-13, -13, -104, 13, 13, 104), "boxes"),
    "SM_MineTimber_Beam": (LIFT, SMALL, (-103, -9, -52, 103, 9, 10), "boxes"),
    "SM_MineTimber_MetalBrace": (LIFT, SMALL, (-37.5, -9, -46, 46, 9, 37.5), "boxes"),
    "SM_MineTimber_Lamp": (LIFT, SMALL, (-12, -12, -34, 12, 12, 1), "boxes"),
    "SM_MineFurnace": (LIFT, MID, (-160.5, -220.5, -4.4, 182.7, 193.2, 633), "boxes"),
    "SM_Rocket_LaunchPad": ("/Game/Art/Rocket", MID, (-282, -319, -1, 261, 305, 144), "boxes"),
    "SM_RocketMineSilo_Workshop": ("/Game/Art/RocketSilo", MID, (-716, -676, -4, 1450, 592, 865), "boxes"),
}
OTHER = {"Rock": CAVE + "/Materials/M_Cave_PBRRock", "Crystal": MATS + "/M_Mine_Crystal", "M_Dorm_LampGlow": DORM + "M_Dorm_LampGlow",
         "M_OreNode_Rock": LIFT + "/M_OreNode_Rock", "M_OreNode_Iron": MATS + "/M_Mine_IronOre", "M_MineBlock_Dirt": LIFT + "/M_MineSoil_PBR",
         "M_Road_ChainLink": "/Game/Art/MainIsland/Roadside/Materials/M_Road_ChainLink", "M_Mine_Ember": MATS + "/M_Mine_Ember"}


def log(m):
    unreal.log_warning("VV [G37] " + m)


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


# -- textures and materials ------------------------------------------------------------------------------------------
def texture(name):
    t = task(SRC + "Textures/%s.png" % name, TEXS, name)
    if name.endswith("_N"):
        t.set_editor_property("compression_settings", TSC.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
    elif not name.endswith("_BC"):
        t.set_editor_property("compression_settings", TSC.TC_MASKS)
        t.set_editor_property("srgb", False)
    EAL.save_asset(TEXS + "/" + name, only_if_is_dirty=False)
    return t


class Graph:
    """A material built node by node"""

    def __init__(self, name, **props):
        self.path, self.y = MATS + "/" + name, -600
        self.m = TOOLS.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, *links, **props):
        n = MEL.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -700 + 60 * len(links), self.y)
        self.y += 120
        for k, v in props.items():
            n.set_editor_property(k, v)
        for pin, src, out in links:
            assert MEL.connect_material_expressions(src, out, n, pin), (cls, pin)
        return n

    def custom(self, code, outs, *links):
        c = self.node("Custom", code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        ins, extra = [], []
        for name, _, _ in links:
            i = unreal.CustomInput()
            i.set_editor_property("input_name", name)
            ins.append(i)
        c.set_editor_property("inputs", ins)
        for name, n in outs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", getattr(unreal.CustomMaterialOutputType, "CMOT_FLOAT%d" % n))
            extra.append(o)
        c.set_editor_property("additional_outputs", extra)
        for name, src, out in links:
            assert MEL.connect_material_expressions(src, out, c, name), name
        return c

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def save(self):
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)
        return self.m


def instance(name, parent, textures):
    path = MATS + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


# a mineral placed by world position: clefts and grains from the macro picture, the colour glows a little by itself as before
MINERAL = """
float3 N0 = normalize(VN), w = pow(abs(N0), 4.0);
w /= w.x + w.y + w.z;
#define SS View.MaterialTextureBilinearWrapedSampler
float3 DX = ddx(P) / SIZE, DY = ddy(P) / SIZE, Q = P / SIZE;
float3 a = T.SampleGrad(SS, Q.yz, DX.yz, DY.yz).rgb * w.x + T.SampleGrad(SS, Q.xz, DX.xz, DY.xz).rgb * w.y + T.SampleGrad(SS, Q.xy, DX.xy, DY.xy).rgb * w.z;
float v = saturate(a.r * 0.6 + a.g * 0.7), cleft = 1.0 - smoothstep(0.0, 0.10, abs(a.b - a.g * 0.8 - 0.1));
float rim = pow(1.0 - saturate(dot(N0, normalize(Cam))), 2.5);
float3 c = lerp(DARK, LIGHT, smoothstep(0.25, 0.85, v)) * lerp(1.0, 0.45, cleft);
Glow = c * (GLOW * (0.65 + 0.7 * v) + RIM * rim);
Rough = lerp(0.18, 0.62, v) + 0.2 * cleft;
return c;
"""


def mineral(name, size, dark, light, glow, rim, metallic):
    head = "#define SIZE %.1f\n#define GLOW %.3f\n#define RIM %.3f\n#define DARK float3%s\n#define LIGHT float3%s\n" % (size, glow, rim, dark, light)
    if EAL.does_asset_exist(MATS + "/" + name):                                    # already built: only the code changes (clearing the nodes of a material in use crashes)
        m = unreal.load_asset(MATS + "/" + name)
        MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR).set_editor_property("code", head + MINERAL)
        MEL.recompile_material(m)
        EAL.save_asset(MATS + "/" + name, only_if_is_dirty=False)
        return
    g = Graph(name, used_with_instanced_static_meshes=True)
    c = g.custom(head + MINERAL, (("Glow", 3), ("Rough", 1)), ("VN", g.node("VertexNormalWS"), ""), ("P", g.node("WorldPosition"), ""), ("Cam", g.node("CameraVectorWS"), ""),
                 ("T", g.node("TextureObject", texture=unreal.load_asset("/Game/Art/DormIsland/Textures/T_Dorm_Macro"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS), ""))
    g.out(c, "BASE_COLOR", "return")
    g.out(c, "EMISSIVE_COLOR", "Glow")
    g.out(c, "ROUGHNESS", "Rough")
    g.out(g.node("Constant", r=metallic), "METALLIC")
    g.save()


def do_materials(only=()):
    for n in SETS:
        if (not only or "mats" in only or n in only) and os.path.exists(SRC + "Textures/T_Mine_%s_BC.png" % n):
            instance("MI_Mine_" + n, unreal.load_asset(DORM + "M_Dorm_Baked"), {k: texture("T_Mine_%s_%s" % (n, k)) for k in ("BC", "N", "ORM")})
    if not only or "mats" in only or "rockmat" in only:
        if "rockmat" not in only:
            for k in ("BC", "N", "ORM"):
                texture("T_Mine_Rock_" + k)
        import mine_rock_mat_g37
        mine_rock_mat_g37.build_all()
        mineral("M_Mine_Crystal", 95.0, (0.03, 0.40, 0.58), (0.16, 0.80, 0.95), 0.60, 0.8, 0.0)
        mineral("M_Mine_IronOre", 45.0, (0.24, 0.075, 0.02), (0.66, 0.28, 0.07), 0.44, 0.25, 0.45)
        mineral("M_Mine_Ember", 70.0, (0.55, 0.06, 0.01), (1.00, 0.52, 0.12), 2.2, 0.0, 0.0)


def materials():
    out = {"M_Mine_" + n: unreal.load_asset(MATS + "/MI_Mine_" + n) if EAL.does_asset_exist(MATS + "/MI_Mine_" + n) else None for n in SETS}
    out.update({k: unreal.load_asset(p) if EAL.does_asset_exist(p) else None for k, p in OTHER.items()})
    return out


# -- meshes ----------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def fbx(name, folder):
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    if EAL.does_asset_exist(folder + "/" + name):                                  # an import over the old mesh keeps its slots and build settings: start clean,
        EAL.delete_asset(folder + "/" + name)                                      # the map and the code find the new one by its path
    return task(SRC + name + ".fbx", folder, name, o)


def box_elems(items):
    out = []
    for c, s, yaw, pitch, roll in items:
        b = unreal.KBoxElem()
        for k, v in (("center", V(*c)), ("rotation", unreal.Rotator(yaw=yaw, pitch=pitch, roll=roll)), ("x", s[0]), ("y", s[1]), ("z", s[2])):
            b.set_editor_property(k, v)
        out.append(b)
    return out


def do_import(only):
    if not only or any(a in SETS or a in ("mats", "rockmat") for a in only):
        do_materials(only)
    mats, sm = materials(), editor()
    boxes = {}
    for f in ("boxes_g37.json", "boxes_g49.json"):
        if os.path.exists(SRC + f):
            boxes.update(json.load(open(SRC + f)))
    for n, (folder, lods, _, col) in MESHES.items():
        if only and n not in only:
            continue
        if not os.path.exists(SRC + n + ".fbx"):
            log("no file yet for %s" % n)
            continue
        mesh = fbx(n, folder)
        if not mesh:
            continue
        for i, m in enumerate(mesh.static_materials):
            key = str(m.material_slot_name)
            if mats.get(key):
                mesh.set_material(i, mats[key])
            else:
                log("%s: unknown slot %s" % (n, key))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        slots = [str(m.material_slot_name) for m in mesh.static_materials]
        for lod in range(sm.get_lod_count(mesh)):
            for i in range(mesh.get_num_sections(lod)):
                if slots[sm.get_lod_material_slot(mesh, lod, i)] == "M_Road_ChainLink":    # a masked shadow costs more than it shows
                    sm.enable_section_cast_shadow(mesh, False, lod, i)
        body = mesh.get_editor_property("body_setup")
        sm.remove_collisions(mesh)
        flag = unreal.CollisionTraceFlag
        agg = unreal.KAggregateGeom()
        trace = flag.CTF_USE_DEFAULT
        if col == "boxes":
            agg.set_editor_property("box_elems", box_elems([(b[:3], b[3:6], b[6], b[7] if len(b) > 7 else 0, b[8] if len(b) > 8 else 0) for b in boxes.get(n, [])]))
        elif isinstance(col, list):
            agg.set_editor_property("box_elems", box_elems([(c, s, 0, 0, 0) for c, s in col]))
        body.set_editor_property("agg_geom", agg)
        if n == "SM_MineBlock_Dirt":
            trace = flag.CTF_USE_SIMPLE_AS_COMPLEX
        if col == "old":
            old = fbx(n + "_Col", COLS)
            old.get_editor_property("body_setup").set_editor_property("collision_trace_flag", flag.CTF_USE_COMPLEX_AS_SIMPLE)
            EAL.save_asset(COLS + "/" + n + "_Col", only_if_is_dirty=False)
            mesh.set_editor_property("complex_collision_mesh", old)
            mesh.set_editor_property("customized_collision", True)
            trace = flag.CTF_USE_COMPLEX_AS_SIMPLE
        if col == "self":
            trace = flag.CTF_USE_COMPLEX_AS_SIMPLE
        body.set_editor_property("collision_trace_flag", trace)
        if col == "hull":
            sm.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.NDOP18)
        EAL.save_asset(folder + "/" + n, only_if_is_dirty=False)
        describe(n, mesh, sm)


def describe(n, mesh, sm):
    b, old = mesh.get_bounding_box(), MESHES[n][2]
    now = (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)
    far = [round(q - p) for p, q in zip(old, now)]
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    cm = mesh.get_editor_property("complex_collision_mesh")
    log("%s %s tris %s screen %s slots %s collision %s boxes %d hulls %d %s against the old size %s%s" % (
        n, [round(x) for x in now], [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [round(x, 2) for x in sm.get_lod_screen_sizes(mesh)],
        [(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in mesh.static_materials],
        str(body.get_editor_property("collision_trace_flag")).split(".")[-1].split(":")[0], len(agg.get_editor_property("box_elems")), len(agg.get_editor_property("convex_elems")),
        cm.get_name() if cm else "", far, "  <-- LOOK" if max(abs(x) for x in far) > 25 else ""))


def do_check():
    sm = editor()
    for n, (folder, _, _, _) in MESHES.items():
        p = folder + "/" + n
        if EAL.does_asset_exist(p):
            describe(n, unreal.load_asset(p), sm)
        else:
            log("MISSING %s" % n)


# -- map -------------------------------------------------------------------------------------------------------------
def inside(p):
    """Within the mine or the silo"""
    return -3900 < p.x < 400 and 100 < p.y < 11800 and p.z < 1250


# how far small things inside the mountain are drawn (cm); they also stop casting sun shadows, the shells round them keep theirs
FAR = {"SM_Cave_FloorBoulders": 5000, "SM_Cave_StalagmiteCluster": 5500, "SM_Cave_RubbleCollapse": 7000, "SM_Cave_LanternPost": 6500, "SM_Cave_RailStraight": 5500, "SM_Cave_RailBend": 5500,
       "SM_Cave_CrateStack": 5500, "SM_Cave_TimberArch": 8000, "SM_Cave_RockPillar": 9000, "SM_Rocket_LaunchPad": 9000, "SM_RocketMineSilo_Workshop": 9000}


# (draw distance, fade) of lights that cover the whole picture: the lights of the deep mine floors reach through the rock up into the hall; full strength up to 1700, the far corner of a floor
BROAD = {"K1_MineLayerLight_L1_C": (2600.0, 400.0), "K1_MineLayerLight_L2_C": (2000.0, 300.0), "K1_MineLayerLight_L3_C": (2000.0, 300.0),
         "Cave_AmbientFill_1": (3000.0, 800.0), "Cave_AmbientFill_2": (3000.0, 800.0), "Cave_AmbientFill_3": (3000.0, 800.0), "Cave_AmbientFill_4": (3000.0, 800.0)}


def change_map():
    """Everything that is done on the open map; does not save"""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    own, lights, quiet, roofs = 0, 0, 0, 0
    for a in sub.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.static_mesh
            if m and m.get_name() in MESHES and m.get_path_name().startswith(MESHES[m.get_name()][0]):
                if c.get_editor_property("override_materials"):
                    c.set_editor_property("override_materials", [])
                    own += 1
                if MESHES[m.get_name()][1] is BIG:                                 # the shells have no outside any more: without this the sun could shine through the roof
                    c.set_editor_property("cast_shadow_as_two_sided", True)
                    roofs += 1
                p = c.get_world_location()
                if a.get_class() == unreal.StaticMeshActor.static_class() and m.get_name() in FAR and inside(p) and p.y > 1000:
                    c.set_editor_property("ld_max_draw_distance", float(FAR[m.get_name()]))
                    c.set_editor_property("cast_shadow", False)
                    quiet += 1
        if a.get_class() == unreal.PointLight.static_class() and inside(a.get_actor_location()):
            c = a.point_light_component
            r = c.get_editor_property("attenuation_radius")
            far, fade = BROAD.get(a.get_actor_label(), (max(4200.0, r * 2.0 + 2000.0), 900.0))
            c.set_editor_property("max_draw_distance", far)
            c.set_editor_property("max_distance_fade_range", fade)
            if a.get_actor_label().startswith("Cave_AmbientFill"):
                c.set_editor_property("specular_scale", 0.0)                       # a fill light must not glitter in the puddles
            lights += 1
            if a.get_actor_label() in ("RocketSilo_Light_Tunnel1", "RocketSilo_Light_CavernL"):  # the rocket site was too dark to read: the same two lights, stronger, one higher up
                c.set_editor_property("intensity", 2600.0)
                c.set_editor_property("attenuation_radius", 1700.0)
                if a.get_actor_label().endswith("CavernL"):
                    a.set_actor_location(unreal.Vector(-2210, 10010, 640), False, False)
    log("%d parts show their own materials, %d lights fade out far away, %d parts cast no shadow, %d shells keep the sun out" % (own, lights, quiet, roofs))


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    change_map()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)
    log("map saved: %s" % ok)


if __name__ == "__main__":
    if "import" in sys.argv:
        do_import([a for a in sys.argv[1:] if a in MESHES or a in SETS or a in ("mats", "rockmat")])
    if "check" in sys.argv:
        do_check()
    if "map" in sys.argv:
        do_map()
