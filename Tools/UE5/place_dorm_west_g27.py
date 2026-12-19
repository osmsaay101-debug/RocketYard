"""
G-27: the west side of the dorm island (football pitch, half court, kitchen), the gym and the yard dressing.

  mats    master materials: M_Dorm_Baked (baked sets from Tools/Blender/dorm_detail_kit.py), M_Dorm_GroundBlend (tiling
          ground + mask, placed by world position), M_Dorm_Glow (grill coals)
  import  textures, meshes, one material instance per mesh, collision and LODs; names after it import only those
  map     puts everything in LAYOUT on the island (folder DormIsland/West) and moves the three trees that were in the way
  check   logs bounds, what each thing stands on and what overlaps

Every step can run again: placed actors carry the label prefix "G27_" and are replaced.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_west_g27.py import"
"""
import json
import os
import sys

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
DEST = "/Game/Art/DormIsland"
MATS, TEXS = DEST + "/Materials", DEST + "/Textures"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/"
V, E, EAL = unreal.Vector, unreal, unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
# another part of the island uses this script with its own layout: ... place_dorm_west_g27.py map layout=dorm_pier_layout_g28.json
FILE = next((a[7:] for a in sys.argv if a.startswith("layout=")), "dorm_west_layout_g27.json")
LAYOUT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), FILE), encoding="utf-8"))
TAG, FOLDER, AREA = LAYOUT.get("tag", "G27"), LAYOUT.get("folder", "DormIsland/West"), LAYOUT.get("area", [8700, 13700, -18700, -14000])


def log(m):
    unreal.log_warning("VV [%s] " % TAG + m)


# -- materials -------------------------------------------------------------------------------------------------------
class Graph:
    def __init__(self, name):
        path = MATS + "/" + name
        if EAL.does_asset_exist(path):
            self.m = unreal.load_asset(path)
            MEL.delete_all_material_expressions(self.m)
        else:
            self.m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
        self.path, self.y = path, -800

    def node(self, cls, x=-600, **props):
        n = MEL.create_material_expression(self.m, getattr(E, "MaterialExpression" + cls), x, self.y)
        self.y += 130
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, a, b, pin="", out=""):
        assert MEL.connect_material_expressions(a, out, b, pin), (a.get_name(), b.get_name(), pin)

    def op(self, cls, a, b, ao="", bo="", **props):
        n = self.node(cls, -300, **props)
        for src, pin, out in ((a, "A", ao), (b, "B", bo)):
            if isinstance(src, (int, float)):
                n.set_editor_property("const_" + pin.lower(), float(src))
            else:
                self.link(src, n, pin, out)
        return n

    def lerp(self, a, b, f, ao="", bo="", fo=""):
        n = self.node("LinearInterpolate", -200)
        self.link(a, n, "A", ao)
        self.link(b, n, "B", bo)
        self.link(f, n, "Alpha", fo)
        return n

    def tex(self, param, kind, default, uv=None):
        st = {"BC": "SAMPLERTYPE_COLOR", "N": "SAMPLERTYPE_NORMAL", "ORM": "SAMPLERTYPE_LINEAR_COLOR"}[kind]
        n = self.node("TextureSampleParameter2D", -900, parameter_name=param, texture=unreal.load_asset(TEXS + "/" + default),
                      sampler_type=getattr(unreal.MaterialSamplerType, st))
        if uv:
            self.link(uv, n, "UVs")
        return n

    def out(self, n, prop, out=""):
        assert MEL.connect_material_property(n, out, getattr(unreal.MaterialProperty, "MP_" + prop)), prop

    def save(self):
        MEL.recompile_material(self.m)
        EAL.save_asset(self.path, only_if_is_dirty=False)
        log("material %s" % self.path)


def do_mats():
    any_set = "T_Dorm_Kitchen_CrateStool"
    g = Graph("M_Dorm_Baked")
    bc, n, orm = g.tex("BC", "BC", any_set + "_BC"), g.tex("N", "N", any_set + "_N"), g.tex("ORM", "ORM", any_set + "_ORM")
    bright = g.node("ScalarParameter", parameter_name="Brightness", default_value=1.0)
    g.out(g.op("Multiply", bc, bright, "RGB"), "BASE_COLOR")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(orm, "METALLIC", "B")
    g.save()

    g = Graph("M_Dorm_Glow")
    bc, n, orm = g.tex("BC", "BC", any_set + "_BC"), g.tex("N", "N", any_set + "_N"), g.tex("ORM", "ORM", any_set + "_ORM")
    g.out(bc, "BASE_COLOR", "RGB")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "ROUGHNESS", "G")
    heat = g.op("Subtract", bc, bc, "R", "B")                      # only the orange spots are far redder than they are blue
    heat = g.op("Multiply", heat, heat)
    t = g.node("Time")
    wave = g.node("Sine", period=3.1)
    g.link(t, wave)
    breathe = g.op("Add", g.op("Multiply", wave, 0.18), 0.82)      # the embers breathe a little
    strength = g.node("ScalarParameter", parameter_name="Glow", default_value=14.0)
    g.out(g.op("Multiply", g.op("Multiply", bc, heat, "RGB"), g.op("Multiply", breathe, strength)), "EMISSIVE_COLOR")
    g.save()

    g = Graph("M_Dorm_GroundBlend")
    wp = g.node("WorldPosition")
    xy = g.node("ComponentMask", r=True, g=True, b=False, a=False)
    g.link(wp, xy)
    uvs = {}
    for k in ("Top", "Under"):
        uvs[k] = g.op("Divide", xy, g.node("ScalarParameter", parameter_name=k + "TileCm", default_value=200.0))
    s = {k: [g.tex(k + c, c, "T_Dorm_%s_%s" % ("Turf" if k == "Top" else "Dirt", c), uvs[k]) for c in ("BC", "N", "ORM")] for k in uvs}
    mask = g.node("TextureSampleParameter2D", -900, parameter_name="Mask", texture=unreal.load_asset(TEXS + "/T_Dorm_PitchMask"),
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    # the worn edge follows the surface's own light and dark grains instead of the soft mask
    grain = g.op("Multiply", g.op("Subtract", 0.8, s["Top"][2], "", "R"), 0.7)
    sharp = g.op("Multiply", g.op("Subtract", g.op("Add", mask, grain, "G"), 0.30), 3.1)
    worn = g.node("Saturate")
    g.link(sharp, worn)
    col = g.lerp(s["Top"][0], s["Under"][0], worn, "RGB", "RGB")
    nrm = g.lerp(s["Top"][1], s["Under"][1], worn, "RGB", "RGB")
    rgh = g.lerp(s["Top"][2], s["Under"][2], worn, "G", "G")
    occ = g.lerp(s["Top"][2], s["Under"][2], worn, "R", "R")
    line = g.op("Multiply", mask, g.op("Subtract", 1.0, g.op("Multiply", worn, 0.35)), "R")
    paint = g.node("VectorParameter", parameter_name="LineColor", default_value=unreal.LinearColor(0.78, 0.76, 0.68, 1.0))
    shade = g.op("Add", g.op("Multiply", s["Top"][2], 0.5, "R"), 0.5)
    col = g.lerp(col, g.op("Multiply", paint, shade), g.op("Multiply", line, 0.88))
    # big soft patches, so the tiles do not show from far
    far = g.node("TextureSampleParameter2D", -900, parameter_name="Macro", texture=unreal.load_asset(TEXS + "/T_Dorm_Dirt_ORM"),
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    g.link(g.op("Divide", xy, 1370.0), far, "UVs")
    col = g.op("Multiply", col, g.op("Add", g.op("Multiply", far, 0.5, "G"), 0.62))
    damp = g.op("Subtract", 1.0, g.op("Multiply", mask, 0.5, "B"))
    g.out(g.op("Multiply", col, damp), "BASE_COLOR")
    g.out(nrm, "NORMAL")
    g.out(g.op("Multiply", rgh, damp), "ROUGHNESS")
    g.out(occ, "AMBIENT_OCCLUSION")
    g.save()


# -- import ----------------------------------------------------------------------------------------------------------
def import_textures(names):
    tasks = []
    for n in names:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + "Textures/%s.png" % n, TEXS, n
        t.replace_existing = t.automated = True
        t.save = False
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for n in names:
        tex = unreal.load_asset(TEXS + "/" + n)
        if not tex:
            log("TEXTURE FAILED %s" % n)
            continue
        if n.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif n.endswith("_ORM") or n.endswith("Mask"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        EAL.save_asset(TEXS + "/" + n, only_if_is_dirty=False)


def instance(name, parent, textures, scalars=None, vectors=None):
    path = MATS + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(MATS + "/" + parent))
    for k, t in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(TEXS + "/" + t))
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def do_import(only):
    meshes = {k: v for k, v in LAYOUT["meshes"].items() if not only or k in only}
    texs = []
    for n, c in meshes.items():
        if "ground" in c:
            texs += [c["ground"]["mask"]] + ["T_Dorm_%s_%s" % (t, s) for t in (c["ground"]["top"], c["ground"]["under"]) for s in ("BC", "N", "ORM")]
        else:
            texs += ["T_%s_%s" % (n[3:], s) for s in ("BC", "N", "ORM")]
    import_textures(sorted(set(texs)))
    if not only or not EAL.does_asset_exist(MATS + "/M_Dorm_GroundBlend"):
        do_mats()
    unreal.load_module("StaticMeshEditor")  # a commandlet does not load it by itself
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    for n, c in meshes.items():
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = SRC + n + ".fbx", DEST, n
        t.replace_existing = t.automated = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        o.static_mesh_import_data.combine_meshes = True
        o.static_mesh_import_data.generate_lightmap_u_vs = False
        o.static_mesh_import_data.auto_generate_collision = False
        o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(DEST + "/" + n)
        if not mesh:
            log("MESH FAILED %s" % n)
            continue
        if "ground" in c:
            q = c["ground"]
            tx = {"Mask": q["mask"]}
            for side, key in (("Top", "top"), ("Under", "under")):
                tx.update({side + s: "T_Dorm_%s_%s" % (q[key], s) for s in ("BC", "N", "ORM")})
            mi = instance("MI_" + n[3:], "M_Dorm_GroundBlend", tx, {"TopTileCm": q["top_cm"], "UnderTileCm": q["under_cm"]}, {"LineColor": q["line"]})
        else:
            mi = instance("MI_" + n[3:], c.get("parent", "M_Dorm_Baked"), {s: "T_%s_%s" % (n[3:], s) for s in ("BC", "N", "ORM")})
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mi)
        tris = sm.get_number_verts(mesh, 0)
        if c.get("lods", True) and tris > 1500:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in ((1.0, 1.0), (0.45, 0.22), (0.15, 0.07))]
            sm.set_lods(mesh, opt)
        col = c.get("collision", "mesh")
        sm.remove_collisions(mesh)
        if col == "mesh":
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        elif col == "box":
            sm.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
        EAL.save_asset(DEST + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %d verts, %d lods, %s" % (
            n, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, tris, sm.get_lod_count(mesh), col))


# -- map -------------------------------------------------------------------------------------------------------------
def load():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return sub, unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def place_berths(sub):
    """G-28: the moorings of the dorm pier (ABoatRouteActor with a Berth); route points are [along the pier, out to sea] in cm"""
    for q in LAYOUT.get("berths", []):
        x, y, z = q["at"]
        r = sub.spawn_actor_from_class(unreal.BoatRouteActor, V(x, y, z), unreal.Rotator(0.0, 0.0, 180.0))
        r.set_actor_label("%s_Berth_%d" % (TAG, q["berth"]))
        r.set_folder_path("Boats/Routes")
        r.set_editor_property("berth", q["berth"])
        r.get_editor_property("stall_point").set_world_location_and_rotation(V(*q["stall"][:3]), unreal.Rotator(0.0, 0.0, q["stall"][3]), False, False)
        for path, pts in ((r.arrival_path, LAYOUT["arrive"]), (r.departure_path, LAYOUT["leave"])):
            path.clear_spline_points(False)
            for along, out in pts:
                path.add_spline_point(V(x + along, y + out * q["side"], z), unreal.SplineCoordinateSpace.WORLD, False)
            path.update_spline()
        log("berth %d at %s, stall %s, arrive %d m, leave %d m" % (q["berth"], q["at"], r.get_editor_property("stall_point").get_world_location(),
            r.arrival_path.get_spline_length() / 100, r.departure_path.get_spline_length() / 100))


def do_map(_):
    sub, world = load()
    for a in sub.get_all_level_actors():
        if a.get_actor_label().startswith(TAG + "_"):
            sub.destroy_actor(a)
    by = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    gone = [n for n in by if n in LAYOUT.get("remove", []) or any(n.startswith(p[:-1]) for p in LAYOUT.get("remove", []) if p.endswith("*"))]
    for n in gone:
        sub.destroy_actor(by[n])
    if gone:
        log("removed %s" % gone)
    for name, p in LAYOUT["move"].items():
        by[name].set_actor_location(V(*p), False, False)
    for i, p in enumerate(LAYOUT["place"]):
        name, at, yaw = p[0], p[1], p[2] if len(p) > 2 else 0.0
        c = LAYOUT["meshes"][name]
        a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(*at), unreal.Rotator(*( [p[3][0], p[3][1], yaw] if len(p) > 3 else [0.0, 0.0, yaw])))
        a.set_actor_label("%s_%02d_%s" % (TAG, i, name[3:]))
        a.set_folder_path(FOLDER)
        k = a.static_mesh_component
        k.set_static_mesh(unreal.load_asset(DEST + "/" + name))
        k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        if c.get("collision", "mesh") == "none":
            k.set_collision_profile_name("NoCollision")
    for i, q in enumerate(LAYOUT["lights"]):
        cls = unreal.SpotLight if q["kind"] == "spot" else unreal.PointLight
        a = sub.spawn_actor_from_class(cls, V(*q["at"]), unreal.Rotator(0.0, q.get("pitch", 0.0), q.get("yaw", 0.0)))
        a.set_actor_label("%s_Light_%s" % (TAG, q["name"]))
        a.set_folder_path(FOLDER)
        k = a.light_component
        k.set_mobility(unreal.ComponentMobility.STATIONARY if q.get("stationary") else unreal.ComponentMobility.MOVABLE)
        k.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        k.set_intensity(q["lumens"])
        k.set_light_color(unreal.LinearColor(*q["color"]))
        k.set_attenuation_radius(q["radius"])
        k.set_cast_shadows(False)
        k.set_editor_property("max_draw_distance", q.get("draw", 6000.0))
        k.set_editor_property("max_distance_fade_range", 800.0)
        if q["kind"] == "spot":
            k.set_outer_cone_angle(q.get("cone", 55.0))
            k.set_inner_cone_angle(q.get("cone", 55.0) * 0.5)
    place_berths(sub)
    log("placed %d meshes, %d lights, moved %s, saved %s" % (
        len(LAYOUT["place"]), len(LAYOUT["lights"]), sorted(LAYOUT["move"]), unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)))


def do_check(_):
    sub, world = load()
    acts = sub.get_all_level_actors()
    mine = [a for a in acts if a.get_actor_label().startswith(TAG + "_")]
    box = {}
    for a in acts:
        o, e = a.get_actor_bounds(False)
        if AREA[0] < o.x < AREA[1] and AREA[2] < o.y < AREA[3] and e.x < 3000:
            box[a] = (o, e)
    flat = ("Ground", "GymMat", "Apron", "Pad", "Markings")
    for a in mine:
        if a not in box or isinstance(a, unreal.Light):
            continue
        o, e = box[a]
        n = a.get_actor_label()
        p = a.get_actor_location()
        h = unreal.SystemLibrary.line_trace_single(world, V(p.x, p.y, p.z + 25.0), V(p.x, p.y, p.z - 200.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                   True, [a], unreal.DrawDebugTrace.NONE, True)
        h = h[0] if isinstance(h, tuple) else h
        t = h.to_tuple() if h else None
        hits = [b.get_actor_label() for b, (o2, e2) in box.items() if b is not a and not any(f in b.get_actor_label() for f in flat)
                and abs(o.x - o2.x) < e.x + e2.x and abs(o.y - o2.y) < e.y + e2.y and abs(o.z - o2.z) < e.z + e2.z and (e2.x + e2.y) < 1500]
        log("%s x %.0f..%.0f y %.0f..%.0f bottom %.1f top %.0f on %s %s%s" % (
            n, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z, t[9].get_actor_label() if t and t[9] else "?",
            "%.1f" % t[4].z if t else "", "" if any(f in n for f in flat) else " touches %s" % hits if hits else ""))


if __name__ == "__main__":  # place_dorm_island_g29.py borrows the functions
    args = sys.argv[1:] if sys.argv[-1] != sys.argv[0] else []
    step = next(a for a in args if a in ("mats", "import", "map", "check"))
    names = [a for a in args if a.startswith("SM_")]
    {"mats": lambda _: do_mats(), "import": do_import, "map": do_map, "check": do_check}[step](names)
