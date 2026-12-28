"""
G-35: the three work areas of the main island (fishing cove, logging, farm).

  import  meshes over the old asset paths, textures, materials, collision, cheaper far versions; names after it import only those
  soil    the ploughed ground on the mounds of the farm (M_Farm_SoilFurrow: crop plots, mole mounds and trails) matches the new field
  corn    the wind materials of the corn get the new pictures (BC / N / ORM are parameters now, wind and push are untouched)
  check   sizes against the old meshes, slots, triangles, collision
  map     lifts the crates on the beach by the pier out of the sand, saves Map_Island_Main

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_workzones_g35.py import soil corn check"
"""
import json
import math
import os
import sys

import unreal

EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
ART = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/"
W, F, D = "/Game/Art/WorkZones", "/Game/Art/MapOverhaul/Farm", "/Game/Art/DormIsland/Materials/"
SRC = {W: ART + "WorkZones/", F: ART + "MapOverhaul/Farm/"}
MAP = "/Game/Maps/Main/Map_Island_Main"
V = unreal.Vector


def B(x0, x1, y0, y1, z0, z1, yaw=0.0, roll=0.0, pitch=0.0):
    """Collision box in the mesh's own axes (Blender metres, as in the builders)."""
    return ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), (roll, pitch, yaw)


def R(c, s, **r):
    return B(c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, c[2] - s[2] / 2, c[2] + s[2] / 2, **r)


def gable(ridge, run, rise, length, thick, over):
    """Two roof slopes; y is across."""
    a, L = math.degrees(math.atan2(rise, run)), over
    out = []
    for s in (1, -1):
        c, n = math.cos(math.radians(a)), math.sin(math.radians(a))
        out.append(R((0, s * L / 2 * c, ridge - L / 2 * n), (length, L, thick), roll=-s * a))
    return out


SHED = [B(-3.4, 3.4, -2.5, 2.5, -0.44, 0.04), B(-3.16, -3.0, -2.2, 2.2, 0, 3.0), B(-3.16, -3.0, -1.2, 1.2, 3.0, 3.5),
        B(3.0, 3.16, 1.0, 2.25, 0, 3.0), B(3.0, 3.16, -2.25, -1.0, 0, 3.0), B(3.0, 3.16, -1.0, 1.0, 2.46, 3.0), B(3.0, 3.16, -1.2, 1.2, 3.0, 3.5)] + [
        # the long sides: closed behind x = -1.5, in front of it a wall up to the sill, posts and the beam under the eaves
        b for s in (1, -1) for b in (R((-2.315, s * 2.18, 1.5), (1.63, 0.16, 3.0)), R((0.815, s * 2.18, 0.545), (4.63, 0.16, 1.09)), R((0.755, s * 2.175, 1.112), (4.71, 0.23, 0.045)),
                                     R((-1.5, s * 2.16, 2.06), (0.14, 0.18, 1.88)), R((0.95, s * 2.16, 2.06), (0.12, 0.18, 1.88)), R((0.75, s * 2.16, 2.86), (4.5, 0.18, 0.28)),
                                     R((3.377, s * 1.504, 1.24), (0.98, 0.09, 2.38), yaw=s * 70.0))] + [  # the door along the front wall
        B(2.22, 2.88, -2.98, -2.30, 0, 0.96), B(-2.95, -2.02, -1.62, 1.62, 0, 0.89), B(-1.84, -1.36, -1.68, -1.22, 0.04, 0.66), B(-1.31, -0.86, -1.78, -1.36, 0.04, 0.6),
        B(-2.13, -1.37, 1.24, 1.86, 0.04, 0.54)] + gable(4.0, 2.2, 0.934, 7.0, 0.08, 2.98)
SHELTER = [B(-3.8, 3.8, -2.5, 2.5, -0.44, 0.08)] + [R((x, s * 2.05, 1.62), (0.28, 0.28, 3.1)) for x in (-3.35, 0, 3.35) for s in (1, -1)] + [
           B(-1.7, 1.7, -0.58, 0.58, 0.08, 0.97), B(-1.40, 0.02, -0.16, 0.20, 0.97, 1.33), B(-0.2, 0.7, -0.04, 0.04, 0.97, 1.44), B(-3.42, -2.02, -2.10, -1.93, 0.85, 2.17),
           B(-2.14, -2.02, -2.12, -1.98, 0.0, 3.2)] + gable(4.08, 2.6, 0.95, 7.8, 0.10, 2.85)
RZ = math.degrees(0.14)
SHACK = [B(-3.5, 1.1, -1.9, 1.9, -0.52, 0.0), B(-3.23, 0.85, -1.66, -1.54, 0, 2.9), B(-3.23, 0.85, 1.54, 1.66, 0, 2.9), B(-3.27, -3.15, -1.62, 1.62, 0, 2.7),
         B(0.76, 0.88, -1.62, 1.62, 0, 1.04), B(0.76, 0.88, -1.62, -1.02, 1.04, 3.1), B(0.76, 0.88, 1.02, 1.62, 1.04, 3.1), B(0.76, 0.88, -1.02, 1.02, 2.18, 3.1), B(0.72, 1.16, -1.12, 1.12, 1.02, 1.085),
         R((-1.0, 0, 3.06), (5.2, 4.1, 0.10), pitch=-RZ),
         # drying rack: two trestles and the net, the space between them stays open
         B(1.98, 2.82, -1.44, -1.31, -0.5, 2.2), B(1.98, 2.82, 1.31, 1.44, -0.5, 2.2), B(2.35, 2.45, -1.62, 1.62, 2.17, 2.27), B(2.26, 2.54, -1.18, -0.02, 0.55, 2.2)]
STACK = [B(-2.0, 2.0, -0.95, 0.95, 0, 0.46), B(-2.0, 2.0, -0.68, 0.66, 0.46, 0.86), B(-2.0, 2.0, -0.44, 0.44, 0.86, 1.25), B(-2.0, 2.0, -0.2, 0.22, 1.25, 1.64),
         B(-1.2, 1.7, 1.2, 2.32, 0, 0.45)] + [R((x, s * 1.02, 0.86), (0.1, 0.1, 1.72)) for x in (1.35, -1.35) for s in (1, -1)]
CHOP = [B(-0.31, 0.31, -0.31, 0.31, 0, 0.72), B(0.36, 1.2, -0.78, -0.42, 0, 0.28), B(0.76, 1.34, 0.26, 0.84, 0, 0.9), B(-2.27, -0.42, -0.14, 0.14, 0.2, 0.87), B(-1.92, -1.82, -0.36, 0.36, 0, 0.9), B(-0.88, -0.78, -0.36, 0.36, 0, 0.9)]
CRATES = [B(-0.90, 0.0, -0.58, 0.08, 0, 0.46), B(0.04, 0.86, -0.70, -0.10, 0, 0.38), B(0.25, 0.85, 0.12, 0.72, 0, 0.88), B(-1.02, -0.08, 0.40, 0.70, 0, 0.78)]
HAY = [B(-1.33, 0.03, -0.76, 0.06, 0, 0.70), B(-1.20, 0.10, -0.72, 0.08, 0.70, 1.31), B(0.30, 1.20, -1.03, 0.13, 0, 1.24), B(0.16, 1.34, -1.03, 0.13, 0.22, 1.02), B(-0.12, 0.84, 0.50, 1.16, 0.0, 0.74), B(0.84, 1.40, 0.72, 0.94, 0, 0.56), B(-0.66, -0.12, 0.5, 1.16, 0.5, 0.66)]
TANK = [R((s * 0.77, t * 0.77, 1.02), (0.2, 0.2, 2.1)) for s in (1, -1) for t in (1, -1)] + [B(-0.94, 0.94, -0.94, 0.94, 2.05, 2.2), B(-0.72, 0.72, -0.72, 0.72, 2.2, 3.7), B(-0.55, 0.55, -0.55, 0.55, 3.7, 4.1), B(0.87, 1.575, -0.32, 0.32, 0, 0.42),
        B(-0.88, 0.88, 0.80, 0.92, 0, 1.55), B(-0.88, 0.88, -0.92, -0.80, 0, 1.55), B(0.80, 0.92, -0.88, 0.88, 0, 1.55), B(-0.92, -0.80, -0.88, 0.88, 0, 1.55)]
CROW = [B(-0.06, 0.08, -0.06, 0.06, 0, 2.0), B(-0.15, 0.22, -0.28, 0.28, 1.35, 2.25), B(-0.10, 0.14, -0.95, 0.95, 1.95, 2.2), B(-0.17, 0.2, -0.17, 0.17, 2.25, 2.84)]
PIER = [((0, 0, (12 - 462.8) / 200), (16, 4.9, 4.748), (0, 0, 0))] + [
        # G-250: the posts one walked through: the arch with the sign, and every pile that stands higher than the deck
        b for s in (1, -1) for b in [R((-7.2, s * 2.15, 1.75), (0.30, 0.30, 4.5))] + [R((x, s * 2.18, 0.45), (0.30, 0.30, 1.3)) for x in ((-4.8, 0.0, 7.2, 4.8) if s > 0 else (-4.8, 0.0, 7.2, 2.4))]] + [
        B(-7.27, -7.13, -2.42, 2.42, 3.55, 4.24)]
SCRAP = [B(-3.13, 0.75, -1.53, 1.53, 0, 0.042), R((-1.60, 0.86, 0.31), (0.95, 1.08, 0.54)), R((-2.50, 0.86, 0.36), (0.85, 0.80, 0.62)), B(-3.0, -0.86, -1.48, -0.80, 0.04, 0.62),
         B(-0.82, -0.10, -1.52, -1.24, 0.04, 1.3), B(0.02, 0.42, -1.44, -1.20, 0.04, 1.1), B(0.08, 0.56, 0.86, 1.46, 0.04, 0.75)]

# name: folder, collision, far versions (share of the triangles, size on the screen), old bounds x0 x1 y0 y1 z0 z1
BIG, MID, SMALL = ((1, 1), (0.5, 0.55), (0.2, 0.22)), ((1, 1), (0.45, 0.35), (0.15, 0.12)), ((1, 1), (0.45, 0.18), (0.15, 0.06))
MESHES = {
    "SM_Fish_GrandPier": (W, PIER, BIG, (-800, 800, -245, 245, -462.8, 424.4)),
    "SM_Fish_CratesAndRods": (W, CRATES, SMALL, (-102.5, 91, -97.2, 71.9, 0, 235.5)),
    "SM_Fish_BoatScrap": (W, SCRAP, SMALL, (-313.4, 75.3, -153.3, 153.3, -0.1, 217)),
    "SM_Fish_ShackAndRack": (W, SHACK, BIG, (-362.9, 301.3, -205, 205, -50, 347)),
    "SM_Log_TimberStack": (W, STACK, MID, (-209.6, 209.2, -238.7, 116.5, -2.5, 172.5)),
    "SM_Log_SawmillShelter": (W, SHELTER, BIG, (-397.5, 397.5, -270.3, 270.3, -44, 409)),
    "SM_Log_ChoppingStation": (W, CHOP, SMALL, (-227.5, 138.1, -89, 104.5, -3, 137.8)),
    "SM_Farm_Shed": (W, SHED, BIG, (-349.5, 411.8, -277.2, 298.5, -44.5, 405.1)),
    "SM_Farm_HayAndCart": (W, HAY, SMALL, (-136, 153, -129, 120.3, -1.5, 132)),
    "SM_Farm_OrganicFence": (F, "complex", ((1, 1), (0.5, 0.8), (0.2, 0.35)), (-9426.9, -4591.3, -14008.1, -8773.1, 192.3, 642)),
    "SM_Farm_OrganicSoilField": (F, None, ((1, 1), (0.5, 0.6)), (-9400, -4600, -14000, -8800, 222.2, 543.7)),
    "SM_Farm_WaterTank": (F, TANK, MID, (-96, 157.5, -96, 96, -3, 437.5)),
    "SM_Farm_Scarecrow": (F, CROW, SMALL, (-51.4, 52, -98, 98, 0.3, 284.8)),
    "SM_Farm_DenseCornCluster": (F, None, ((1, 1), (0.5, 0.40), (0.25, 0.20)), (-134.8, 122.5, -120.6, 122.2, 0, 284.5)),
    "SM_Farm_DroopingCornCob": (F, None, ((1, 1), (0.4, 0.15)), (-2.8, 34.7, -23.5, 23.5, -40, 13.2)),
    "SM_Farm_Weed_Green": (F, None, SMALL, (-43.5, 44.5, -42.6, 54.2, 0, 91.4)),
    "SM_Farm_Weed_Purple": (F, None, SMALL, (-44.8, 44.1, -42.2, 54.2, 0, 92.2)),
    "SM_Farm_Weed_Gold": (F, None, SMALL, (-42.2, 45.6, -44.4, 56.2, 0, 91.8)),
}


def log(m):
    unreal.log_warning("VV [G35] " + m)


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


def texture(folder, name, fresh=True):
    path = folder + "/Textures/" + name
    if not fresh and EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    t = task(SRC[folder] + "Textures/" + name + ".png", folder + "/Textures", name)
    if not name.endswith("_BC"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if name.endswith("_N") else unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
    EAL.save_asset(path, only_if_is_dirty=False)
    return t


def instance(folder, texs, parent="M_Dorm_Baked", scalars=None, fresh=True):
    name = "MI_" + texs
    path = folder + "/Materials/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else TOOLS.create_asset(name, folder + "/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(D + parent))
    for s in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, s, texture(folder, "T_%s_%s" % (texs, s), fresh))
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def boxes(body, B_):
    out = []
    for c, s, (roll, pitch, yaw) in B_:
        e = unreal.KBoxElem()
        # Blender -> Unreal: y is mirrored; Unreal's roll turns the other way round than its yaw and pitch
        e.set_editor_property("center", V(c[0] * 100, -c[1] * 100, c[2] * 100))
        e.set_editor_property("rotation", unreal.Rotator(roll=roll, pitch=-pitch, yaw=-yaw))
        for k, v in zip("xyz", s):
            e.set_editor_property(k, v * 100)
        out.append(e)
    g = unreal.KAggregateGeom()
    g.set_editor_property("box_elems", out)
    body.set_editor_property("agg_geom", g)


def materials(n, folder):
    """Slot name -> material."""
    s = n[3:]
    if n == "SM_Farm_OrganicSoilField":
        return {"": instance(F, "Farm_Soil")}
    if n == "SM_Farm_DenseCornCluster":
        return {"": unreal.load_asset(F + "/Materials/M_Farm_CornGreen_Wind"), "CornGold": unreal.load_asset(F + "/Materials/M_Farm_CornGold_Wind")}
    if n == "SM_Farm_DroopingCornCob":
        return {"": unreal.load_asset(F + "/Materials/MI_Farm_CornGreen_Wind_Cob"), "CornGold": unreal.load_asset(F + "/Materials/MI_Farm_CornGold_Wind_Cob")}
    if "Weed_" in n:
        return {"": instance(F, s, "M_Dorm_Foliage", {"Height": 92.0, "Bend": 2.0, "Flutter": 0.6})}
    return {"": instance(folder, s), "Glow": unreal.load_asset(D + "M_Dorm_LampGlow")}


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def do_import(names):
    sm = editor()
    for n in names or MESHES:
        folder, col, lods, _ = MESHES[n]
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        old = unreal.load_asset(folder + "/" + n)
        if old:  # a new import keeps the old slots behind the new ones: start with none, and no old far versions
            sm.remove_lods(old)
            old.set_editor_property("static_materials", [])
        mesh = task(SRC[folder] + n + ".fbx", folder, n, o)
        if not mesh:
            continue
        mats = materials(n, folder)
        for i, s in enumerate(mesh.static_materials):
            slot = str(s.material_slot_name)
            mesh.set_material(i, next((m for k, m in mats.items() if k and k in slot), mats[""]))
        opt = unreal.StaticMeshReductionOptions()
        opt.auto_compute_lod_screen_size = False
        opt.reduction_settings = [unreal.StaticMeshReductionSettings(*x) for x in lods]
        sm.set_lods(mesh, opt)
        sm.remove_collisions(mesh)
        body = mesh.get_editor_property("body_setup")
        mesh.set_editor_property("lod_for_collision", 0)
        if col == "complex":
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        elif col:
            boxes(body, col)
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        else:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        EAL.save_asset(folder + "/" + n, only_if_is_dirty=False)
    do_check(names)


def do_check(names=()):
    for n in names or MESHES:
        folder, col, _, old = MESHES[n]
        m = unreal.load_asset(folder + "/" + n)
        b = m.get_bounding_box()
        now = (b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z)
        g = m.get_editor_property("body_setup").get_editor_property("agg_geom")
        log("%s bounds %s, minus old %s" % (n, [round(v, 1) for v in now], [round(a - c, 1) for a, c in zip(now, old)]))
        log("%s tris %s slots %s boxes %d" % (n, [m.get_num_triangles(i) for i in range(m.get_num_lods())],
            [(str(s.material_slot_name), s.material_interface.get_name() if s.material_interface else None) for s in m.static_materials], len(g.get_editor_property("box_elems"))))


P = unreal.MaterialProperty


def graph(m):
    def node(cls, x, y, **props):
        n = MEL.create_material_expression(m, getattr(unreal, "MaterialExpression" + cls), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n
    return node


def baked(m, prefix, y, uv=None, thin=False):
    """BC / N / ORM as parameters into the material's inputs. thin: leaves are lit the same from both sides (the normals lean up in the mesh)."""
    node = graph(m)
    S = {}
    for i, (s, kind) in enumerate((("BC", "COLOR"), ("N", "NORMAL"), ("ORM", "MASKS"))):
        old = MEL.get_material_property_input_node(m, (P.MP_BASE_COLOR, P.MP_NORMAL, P.MP_ROUGHNESS)[i])
        if isinstance(old, unreal.MaterialExpressionMultiply):  # N x TwoSidedSign from an earlier run
            old = next((e for e in MEL.get_inputs_for_material_expression(m, old) if isinstance(e, unreal.MaterialExpressionTextureSampleParameter2D)), old)
        n = old if isinstance(old, unreal.MaterialExpressionTextureSampleParameter2D) else node("TextureSampleParameter2D", -700, y + 260 * i, parameter_name=s)
        n.set_editor_property("texture", texture(F, "T_%s_%s" % (prefix, s), False))
        if isinstance(old, unreal.MaterialExpressionTextureSample) and old != n:  # left without a link, must not hold the old picture
            old.set_editor_property("texture", n.get_editor_property("texture"))
        n.set_editor_property("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
        if uv:
            MEL.connect_material_expressions(uv, "", n, "UVs")
        S[s] = n
    ok = [MEL.connect_material_property(S["BC"], "RGB", P.MP_BASE_COLOR), MEL.connect_material_property(S["N"], "RGB", P.MP_NORMAL),
          MEL.connect_material_property(S["ORM"], "G", P.MP_ROUGHNESS), MEL.connect_material_property(S["ORM"], "R", P.MP_AMBIENT_OCCLUSION)]
    if thin:
        mul = node("Multiply", -300, y + 260)
        ok += [MEL.connect_material_expressions(S["N"], "RGB", mul, "A"), MEL.connect_material_expressions(node("TwoSidedSign", -500, y + 400), "", mul, "B"),
               MEL.connect_material_property(mul, "", P.MP_NORMAL)]
    return S, ok


def do_corn():
    MAT = F + "/Materials/"
    for n in ("Farm_DenseCornCluster", "Farm_DroopingCornCob"):
        for s in ("BC", "N", "ORM"):
            texture(F, "T_%s_%s" % (n, s))
    for c in ("Green", "Gold"):
        m = unreal.load_asset(MAT + "M_Farm_Corn%s_Wind" % c)
        wpo = MEL.get_material_property_input_node(m, P.MP_WORLD_POSITION_OFFSET)
        S, ok = baked(m, "Farm_DenseCornCluster", -900, thin=True)
        m.set_editor_property("two_sided", True)
        if c == "Green":  # light shines through the leaves
            m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            mul = MEL.get_material_property_input_node(m, P.MP_SUBSURFACE_COLOR) or graph(m)("Multiply", -350, -700, const_b=0.45)
            ok += [MEL.connect_material_expressions(S["BC"], "RGB", mul, "A"), MEL.connect_material_property(mul, "", P.MP_SUBSURFACE_COLOR)]
        if not MEL.get_material_property_input_node(m, P.MP_SPECULAR):  # dull leaves: no pale shine against the sun
            ok.append(MEL.connect_material_property(graph(m)("Constant", -300, -300, r=0.2), "", P.MP_SPECULAR))
        MEL.recompile_material(m)
        EAL.save_asset(MAT + m.get_name(), only_if_is_dirty=False)
        cob = unreal.load_asset(MAT + "MI_Farm_Corn%s_Wind_Cob" % c)
        for s in ("BC", "N", "ORM"):
            MEL.set_material_instance_texture_parameter_value(cob, s, texture(F, "T_Farm_DroopingCornCob_" + s, False))
        MEL.update_material_instance(cob)
        EAL.save_asset(MAT + cob.get_name(), only_if_is_dirty=False)
        log("%s links %s, wind node before %s after %s, cob HeightOffset %.0f" % (m.get_name(), ok, wpo.get_name(), MEL.get_material_property_input_node(m, P.MP_WORLD_POSITION_OFFSET).get_name(),
            MEL.get_material_instance_scalar_parameter_value(cob, "HeightOffset")))


def do_soil():
    """The mounds are engine spheres and cylinders: they get the crest of one furrow, so no stripes run round them."""
    m = unreal.load_asset(F + "/Materials/M_Farm_SoilFurrow")
    node = graph(m)
    old = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR)
    uv = None
    if not isinstance(old, unreal.MaterialExpressionTextureSampleParameter2D):
        tc = node("TextureCoordinate", -1300, -900, u_tiling=0.6, v_tiling=0.13)
        off = node("Constant2Vector", -1300, -760, r=0.0, g=0.06)
        uv = node("Add", -1050, -860)
        MEL.connect_material_expressions(tc, "", uv, "A")
        MEL.connect_material_expressions(off, "", uv, "B")
    _, ok = baked(m, "Farm_Soil", -900, uv)
    MEL.recompile_material(m)
    EAL.save_asset(F + "/Materials/M_Farm_SoilFurrow", only_if_is_dirty=False)
    log("M_Farm_SoilFurrow links %s, instanced %s" % (ok, m.get_editor_property("used_with_instanced_static_meshes")))


def lift_crates():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in sub.get_all_level_actors():
        c = a.get_component_by_class(unreal.StaticMeshComponent) if isinstance(a, unreal.StaticMeshActor) else None
        q = a.get_actor_location()
        if c and c.static_mesh and c.static_mesh.get_name() == "SM_Fish_CratesAndRods" and abs(q.x + 9850) < 5 and abs(q.y + 7000) < 5 and q.z < 170:
            a.set_actor_location(V(q.x, q.y, 175.0), False, False)
            log("%s z %.0f -> 175" % (a.get_actor_label(), q.z))


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    lift_crates()
    unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)
    log("map saved")


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in MESHES]
    for step in [a for a in sys.argv[1:] if a in ("import", "soil", "corn", "check", "map")]:
        {"import": lambda: do_import(names), "soil": do_soil, "corn": do_corn, "check": lambda: do_check(names), "map": do_map}[step]()
