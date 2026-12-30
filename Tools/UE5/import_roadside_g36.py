"""
G-36: everything built along the roads of the main island and on the bridge, over the existing asset paths.

  import  textures, materials and meshes from SourceArt/Art/MainIsland/Roadside (names after it import only those meshes)
  check   compares sizes, slots, LODs and collision with the old models
  map     changes on the map, then saves it: the bridge shows its own material, the drop-off box comes out of the wall,
          the power poles stand on the ground and face along the line, the wires hang between them

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_roadside_g36.py import"
"""
import json
import os
import sys

import unreal

ROOT = unreal.SystemLibrary.get_project_directory()
SRC = ROOT + "SourceArt/Art/MainIsland/Roadside/"
DEST = "/Game/Art/MainIsland/Roadside"
MATS, TEXS = DEST + "/Materials", DEST + "/Textures"
DORM = "/Game/Art/DormIsland/Materials/"
MAP = "/Game/Maps/Main/Map_Island_Main"
PLAN = json.load(open(ROOT + "Tools/Blender/roadside_g36.json", encoding="utf-8"))
EAL, MEL, TSC = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.TextureCompressionSettings
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V = unreal.Vector

SETS = ("BridgeDeck", "BridgeCage", "Gate", "Checkpoint", "CheckpointKit", "Props", "Posts", "Tower", "Turbine", "Sea")
A = "/Game/Art/"
NEAR, MID = ((1.0, 1.0), (0.45, 0.30), (0.15, 0.10)), ((1.0, 1.0), (0.45, 0.40), (0.18, 0.16))
NO_LOD = ((1.0, 1.0),)
# mesh: (folder, LODs (part of the triangles, screen size), old bounds in cm or None)
MESHES = {
    "SM_WoodenBridge": (A + "LowPoly", ((1.0, 1.0), (0.4, 0.30)), (-3110, -280, -550, 3110, 280, 159)),
    "SM_BridgeCageSection": (A + "DormIsland", ((1.0, 1.0), (0.5, 0.36), (0.22, 0.14)), (-322, -286, 0, 322, 286, 327)),
    "SM_DormBridgeGate_Frame": (A + "Security", MID, (-21, -294, 0, 21, 294, 369)),
    "SM_DormBridgeGate_DoorL": (A + "Security", MID, None),                        # the old doors reached away from the opening
    "SM_DormBridgeGate_DoorR": (A + "Security", MID, None),
    "SM_DormBridgeGate_Chains": (A + "Security", ((1.0, 1.0), (0.4, 0.22), (0.12, 0.08)), (-22, -64, 114, 22, 65, 161)),
    "SM_GuardCheckpointBuilding": (A + "DormIsland", ((1.0, 1.0), (0.5, 0.45), (0.2, 0.15)), (-491, -479, -120, 385, 349, 474)),
    "SM_XRay_FuseBox": (A + "Security", NEAR, (-12, -23, -34, 16.5, 23, 74.5)),
    "SM_XRay_FuseLever": (A + "Security", NO_LOD, (6, -7, -1, 13.7, 7, 24.8)),
    "SM_GuardDropoffBox": (A + "Security", NEAR, (-36, -48, 0, 36.5, 48, 126)),
    "SM_GuardDropoffFlap": (A + "Security", ((1.0, 1.0), (0.45, 0.30)), None),     # G-143: split off the box by split_dropoff_flap_g143.py
    "SM_QuotaBin": (A + "Props/Gameplay", NEAR, (-51, -76, -0.5, 51, 76, 200)),
    "SM_TradeCrate": (A + "Props/Gameplay", NEAR, (-49, -48.5, -0.5, 33, 48.5, 90)),
    "SM_BurnBarrel": (A + "DormIsland", NEAR, (-36, -36, 0, 36, 36, 127)),
    "SM_GuardWatchtower": (A + "MapOverhaul", MID, (-411, -476, -70, 214, 218, 1090)),
    "SM_GuardTower_Searchlight": (A + "MapOverhaul", NEAR, None),                 # G-326
    "SM_GuardTower_SearchlightBeam": (A + "MapOverhaul", NO_LOD, None),
    "SM_WindTurbine": (A + "MapOverhaul", ((1.0, 1.0), (0.4, 0.30), (0.15, 0.10)), None),      # G-325
    "SM_WindTurbine_Rotor": (A + "MapOverhaul", ((1.0, 1.0), (0.4, 0.15)), None),
    "SM_PowerPole": (A + "MapOverhaul", MID, (-23, -105, 0, 19, 105, 720)),
    "SM_NightGuide_LanternPost": (A + "Lighting", NEAR, (-15, -15, 0, 61, 15, 264.5)),
    "SM_SeaBuoy": (A + "DormIsland", MID, (-97, -108, -112, 97, 108, 274)),
    "SM_BuoyWireSpan": (A + "DormIsland", ((1.0, 1.0), (0.4, 0.30), (0.12, 0.12)), (-15, -501, -41, 15, 501, 151)),
    "SM_PowerWires": (DEST, NO_LOD, None),
}
OTHER = {"M_Dorm_LampGlow": DORM + "M_Dorm_LampGlow", "M_NightGuide_Glow": "/Game/Art/Lighting/M_NightGuide_Glow",
         "M_Glass": DORM + "M_Dorm_YardMast_Glass", "M_Beam": MATS + "/MI_Road_TowerBeam",
         "M_Road_ChainLink": MATS + "/M_Road_ChainLink", "M_Road_Embers": MATS + "/MI_Road_Embers"}
LABEL = "G36_PowerWires"


def log(m):
    unreal.log_warning("VV [G36] " + m)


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
def texture(name, masked=False):
    t = task(SRC + "Textures/%s.png" % name, TEXS, name)
    if name.endswith("_N"):
        t.set_editor_property("compression_settings", TSC.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
    elif not name.endswith("_BC"):
        t.set_editor_property("compression_settings", TSC.TC_MASKS)
        t.set_editor_property("srgb", False)
    if masked:                                                                     # thin wires must not vanish in the small mips
        t.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        t.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.33))
    EAL.save_asset(TEXS + "/" + name, only_if_is_dirty=False)
    return t


class Graph:
    """A material built node by node"""

    def __init__(self, name, **props):
        self.path, self.y = MATS + "/" + name, -600
        if EAL.does_asset_exist(self.path):
            self.m = unreal.load_asset(self.path)
            MEL.delete_all_material_expressions(self.m)
        else:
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

    def tex(self, param, texture_, kind, *links):
        return self.node("TextureSampleParameter2D", *links, parameter_name=param, texture=texture_, sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def save(self):
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)
        return self.m


def instance(name, parent, textures, scalars=None):
    path = MATS + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, t)
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def do_materials():
    """Returns slot name -> material"""
    out = {}
    tex = {n: {k: texture("T_Road_%s_%s" % (n, k)) for k in ("BC", "N", "ORM")} for n in SETS}
    link = {k: texture("T_Road_ChainLink_" + k, k == "BC") for k in ("BC", "N")}
    g = Graph("M_Road_ChainLink", blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, opacity_mask_clip_value=0.33)
    bc = g.tex("BC", link["BC"], "COLOR")
    g.out(bc, "BASE_COLOR", "RGB")
    g.out(bc, "OPACITY_MASK", "A")
    g.out(g.tex("N", link["N"], "NORMAL"), "NORMAL", "RGB")
    g.out(g.node("Constant", r=0.62), "ROUGHNESS")
    g.out(g.node("Constant", r=0.35), "METALLIC")
    g.save()
    # big walls: the baked set and a fine grain that repeats (R = light and dark, GB = slope)
    grain = texture("T_Road_Grain")
    s = tex["Checkpoint"]
    g = Graph("M_Road_BakedGrain")
    bc, n, orm = g.tex("BC", s["BC"], "COLOR"), g.tex("N", s["N"], "NORMAL"), g.tex("ORM", s["ORM"], "MASKS")
    uv = g.node("Multiply", ("A", g.node("TextureCoordinate"), ""), ("B", g.node("ScalarParameter", parameter_name="Repeat", default_value=26.0), ""))
    d = g.tex("Grain", grain, "MASKS", ("UVs", uv, ""))
    lum = g.node("Add", ("A", g.node("Multiply", ("A", d, "R"), const_b=0.7), ""), const_b=0.65)
    g.out(g.node("Multiply", ("A", bc, "RGB"), ("B", lum, "")), "BASE_COLOR")
    slope = g.node("AppendVector", ("A", d, "G"), ("B", d, "B"))
    slope = g.node("Multiply", ("A", g.node("Subtract", ("A", slope, ""), const_b=0.5), ""), ("B", g.node("ScalarParameter", parameter_name="GrainDepth", default_value=0.6), ""))
    g.out(g.node("Add", ("A", n, "RGB"), ("B", g.node("AppendVector", ("A", slope, ""), ("B", g.node("Constant", r=0.0), "")), "")), "NORMAL")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(orm, "METALLIC", "B")
    wall = g.save()
    for n_ in SETS:
        out["M_Road_" + n_] = instance("MI_Road_" + n_, wall if n_ == "Checkpoint" else unreal.load_asset(DORM + "M_Dorm_Baked"), tex[n_])
    instance("MI_Road_Embers", unreal.load_asset(DORM + "M_Dorm_Glow"), tex["Props"])
    return out


def materials():
    out = {"M_Road_" + n: unreal.load_asset(MATS + "/MI_Road_" + n) for n in SETS}
    out.update({k: unreal.load_asset(p) for k, p in OTHER.items()})
    for k, m in out.items():
        if not m:
            log("NO MATERIAL %s" % k)
    return out


# -- meshes ----------------------------------------------------------------------------------------------------------
def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(only):
    if not only or "mats" in only:
        do_materials()
    mats, sm = materials(), editor()
    boxes = json.load(open(SRC + "boxes_g36.json"))
    for n, (folder, lods, _) in MESHES.items():
        if only and n not in only:
            continue
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        path = folder + "/" + n
        if EAL.does_asset_exist(path):                                             # an import over the old mesh keeps its slots and build settings: start clean,
            EAL.delete_asset(path)                                                 # the map and the code find the new one by its path
        mesh = task(SRC + n + ".fbx", folder, n, o)
        if not mesh:
            continue
        for i, m in enumerate(mesh.static_materials):
            key = str(m.material_slot_name)
            if key not in mats:
                log("%s: unknown slot %s" % (n, key))
            else:
                mesh.set_material(i, mats[key])
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
        sm.set_lods(mesh, opt)
        sm.set_lod_screen_sizes(mesh, [s for _, s in lods])
        slots = [str(m.material_slot_name) for m in mesh.static_materials]
        for lod in range(sm.get_lod_count(mesh)):
            for i in range(mesh.get_num_sections(lod)):
                if slots[sm.get_lod_material_slot(mesh, lod, i)] == "M_Road_ChainLink":                                      # a masked shadow costs more than it shows, and nobody stands on it
                    sm.enable_section_cast_shadow(mesh, False, lod, i)
                    sm.enable_section_collision(mesh, False, lod, i)
        body = mesh.get_editor_property("body_setup")
        sm.remove_collisions(mesh)
        agg, elems = unreal.KAggregateGeom(), []
        for x, y, z, sx, sy, sz, yaw in boxes.get(n, []):
            b = unreal.KBoxElem()
            for k, v in (("center", V(x, y, z)), ("rotation", unreal.Rotator(yaw=yaw)), ("x", sx), ("y", sy), ("z", sz)):
                b.set_editor_property(k, v)
            elems.append(b)
        agg.set_editor_property("box_elems", elems)
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        EAL.save_asset(path, only_if_is_dirty=False)
        describe(n, mesh, sm)


def describe(n, mesh, sm):
    b, old = mesh.get_bounding_box(), MESHES[n][2]
    now = (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)
    lods = sm.get_lod_count(mesh)
    far = [round(q - p) for p, q in zip(old, now)] if old else None
    agg = mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
    parts = [[sm.get_lod_material_slot(mesh, i, k) for k in range(mesh.get_num_sections(i))] for i in range(lods)]
    if len(parts[0]) != len(mesh.static_materials):
        log("%s: %d slots but sections %s" % (n, len(mesh.static_materials), parts))
    log("%s %s tris %s screen %s slots %s boxes %d%s%s" % (
        n, [round(x) for x in now], [mesh.get_num_triangles(i) for i in range(lods)], [round(x, 2) for x in sm.get_lod_screen_sizes(mesh)],
        [(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in mesh.static_materials],
        len(agg.get_editor_property("box_elems")), "" if not agg.get_editor_property("convex_elems") else " OLD CONVEX LEFT",
        "" if not far else " against the old size %s%s" % (far, "  <-- LOOK" if max(abs(x) for x in far) > 15 else "")))


def do_check():
    sm = editor()
    for n, (folder, _, _) in MESHES.items():
        mesh = unreal.load_asset(folder + "/" + n)
        if mesh:
            describe(n, mesh, sm)
        else:
            log("MISSING %s" % n)


# -- map -------------------------------------------------------------------------------------------------------------
def change_map():
    """Everything that is done on the open map; does not save"""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    found = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    a = found.get("IslandBridge")
    if a:
        a.static_mesh_component.set_editor_property("override_materials", [])
    else:
        log("no IslandBridge")
    for a in found.values():
        if a.get_class().get_name() == "GuardContrabandDropoff" or a.get_actor_label() == "K1_GuardContrabandDropoff":
            p = a.get_actor_location()
            a.set_actor_location(V(*PLAN["dropoff"]), False, True)
            log("%s moved from %.0f %.0f %.0f to %s" % (a.get_actor_label(), p.x, p.y, p.z, PLAN["dropoff"]))
    for k, (x, y, z, yaw) in PLAN["poles"].items():
        a = found.get("MapV2_PowerPole_%02d" % int(k))
        if not a:
            log("no pole %s" % k)
            continue
        a.set_actor_location_and_rotation(V(x, y, z), unreal.Rotator(yaw=yaw), False, True)
    if LABEL in found:
        sub.destroy_actor(found[LABEL])
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(*PLAN["wires_at"]), unreal.Rotator())
    a.set_actor_label(LABEL)
    a.set_folder_path("MapOverhaulV2/PowerLine")
    c = a.static_mesh_component
    c.set_static_mesh(unreal.load_asset(DEST + "/SM_PowerWires"))
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("cast_shadow", False)
    c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    log("bridge, drop-off box, %d poles and the wires are in place" % len(PLAN["poles"]))


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    change_map()
    ok = unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)
    log("map saved: %s" % ok)


if __name__ == "__main__":
    if "import" in sys.argv:
        do_import([a for a in sys.argv[1:] if a in MESHES or a == "mats"])
    if "check" in sys.argv:
        do_check()
    if "map" in sys.argv:
        do_map()
