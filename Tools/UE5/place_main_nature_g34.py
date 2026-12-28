"""
G-34: the nature of the main island (Tools/Blender/build_main_ground_g34.py, build_main_nature_g34.py) into Unreal and on the map.

  import  materials, textures, meshes, far versions; names after it import only those (`import mats` only the materials)
  map     new ground, trees, rocks, bushes and ground plants on the main island; saves the map. Can run again.
          (`map dry` does not save)
  check   measures the new ground against the old one and what stands on it

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_main_nature_g34.py import"
"""
import json
import math
import os
import random
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import main_terrain_mat_g34 as terrain                                            # noqa: E402
import place_dorm_island_g29 as g29                                               # noqa: E402

base, V, EAL, MEL = g29.base, unreal.Vector, unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
base.TAG = "G34"
DORM = "/Game/Art/DormIsland"
DEST = "/Game/Art/MainIsland/Nature"
MATS, TEXS = DEST + "/Materials", DEST + "/Textures"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/MainIsland/Nature/"
MAP = "/Game/Maps/Main/Map_Island_Main"
LAND = {"SM_MainIsland_V2": "/Game/Art/MapOverhaul", "SM_Nature_Volcano": DEST, "SM_Nature_Seabed": DEST}
FOLDER = "MainIsland/Nature"
LAYOUT = os.path.join(HERE, "main_nature_layout_g34.json")                        # from build_main_ground_g34.py -- scatter
OLD = {a["label"]: a["scale"] for k, v in json.load(open(os.path.join(HERE, "main_trees_g34.json"), encoding="utf-8")).items() if k in ("rocks", "stones", "bushes") for a in v}
# mesh: texture set, (far versions start at, metres), wind (height cm, bend, flutter), wind up to metres, levels that cast a shadow
PLANTS = {
    "TreeA": ("Forest", (12, 24, 45, 85), (760, 7, 2.5), 45, 9), "TreeB": ("Forest", (12, 24, 45, 85), (860, 8, 2.5), 45, 9), "TreeC": ("Forest", (12, 24, 45, 85), (620, 6, 2.5), 45, 9),
    "FlowersA": ("Ground", (4, 10), (35, 4, 1), 15, 0), "FlowersB": ("Ground", (4, 10), (40, 5, 1), 15, 0), "MeadowGrass": ("Ground", (5, 12), (70, 9, 1.5), 22, 0),
    "Weed": ("Ground", (5, 12), (25, 1, 0.5), 10, 0), "LeafLitter": ("Ground", (6, 14), None, 0, 0), "Twigs": ("Ground", (), None, 0, 0),
    "Stump": ("Stump", (), None, 0, 9), "Log": ("Stump", (), None, 0, 9)}
# dorm meshes that need another collision here: (copy of, collision)
COPIES = {"PalmA": "PalmA", "PalmB": "PalmB", "Bush": "ShoreBush"}
# through the foliage actor: mesh, seen up to (cm), wind up to (cm)
SOWN = {"GrassTuftA": ("dorm", 3400, 1100), "BeachGrass": ("dorm", 4000, 1400), "Fern": ("dorm", 3800, 1200), "BeachVine": ("dorm", 3500, 1000), "SeaWrack": ("dorm", 3000, 0), "Pebbles": ("dorm", 2800, 0),
        "MeadowGrass": ("own", 3800, 1200), "Weed": ("own", 2400, 700), "FlowersA": ("own", 3000, 900), "FlowersB": ("own", 3000, 900), "LeafLitter": ("own", 2400, 0), "Twigs": ("own", 2200, 0)}


def log(m):
    unreal.log_warning("VV [G34] " + m)


def editor_lods():
    unreal.load_module("StaticMeshEditor")                                        # a commandlet does not load it by itself
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def radius(mesh):
    return mesh.get_bounds().sphere_radius


def screen(mesh, metres):
    return min(2.0, 16.0 / 9.0 * radius(mesh) / (metres * 100.0))


# -- import ------------------------------------------------------------------------------------------------------------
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
        kind = n.rsplit("_", 1)[-1]
        if kind != "BC":
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if kind == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        EAL.save_asset(TEXS + "/" + n, only_if_is_dirty=False)


def import_mesh(name, dest, blocks=False):
    """blocks: the file brings its own collision pieces (UCX_...)"""
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + name + ".fbx", dest, name
    t.replace_existing = t.automated = True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    q = o.static_mesh_import_data
    q.combine_meshes, q.generate_lightmap_u_vs, q.auto_generate_collision = True, False, blocks
    q.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    q.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def import_land(sm, only):
    for n, dest in LAND.items():
        if only and n not in only:
            continue
        mesh = import_mesh(n, dest)
        sm.remove_lods(mesh)
        for i, s in enumerate(mesh.static_materials):
            slot = str(s.material_slot_name)
            if unreal.EditorAssetLibrary.does_asset_exist(MATS + "/" + slot):
                mesh.set_material(i, unreal.load_asset(MATS + "/" + slot))
        if n == "SM_Nature_Volcano":
            mat = mesh.get_material(0)
            if sm.import_lod(mesh, 1, SRC + "LOD/SM_Nature_Volcano_LOD1.fbx") != 1:
                log("CHECK volcano LOD 1 failed")
            mesh.set_material(0, mat)
            sm.set_lod_screen_sizes(mesh, [2.0, screen(mesh, 95.0)])
        sm.remove_collisions(mesh)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        EAL.save_asset(dest + "/" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %s slots %s" % (n, [round(q) for q in b.min.to_tuple()], [round(q) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
                                             [(str(s.material_slot_name), s.material_interface.get_name()) for s in mesh.static_materials]))


def foliage_mat(name, tex, wind):
    """the dorm's shaders with this island's pictures"""
    path = MATS + "/" + name
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(DORM + "/Materials/" + ("M_Dorm_Foliage" if wind else "M_Dorm_Baked")))
    for k in ("BC", "N", "ORM"):
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset("%s/T_Nature_%s_%s" % (TEXS, tex, k)))
    for k, v in zip(("Height", "Bend", "Flutter"), wind or ()):
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    MEL.update_material_instance(mi)
    EAL.save_asset(path, only_if_is_dirty=False)
    return mi


def import_plants(sm, only):
    names = [n for n in PLANTS if not only or n in only]
    import_textures(["T_Nature_%s_%s" % (t, k) for t in sorted({PLANTS[n][0] for n in names}) for k in ("BC", "N", "ORM")])
    for n in names:
        tex, dist, wind, _, dark = PLANTS[n]
        mesh = import_mesh("SM_Nature_" + n, DEST, n in ("Stump", "Log"))
        mat = foliage_mat("MI_Nature_" + ("Wood" + n if n in ("Stump", "Log") else n), tex, wind)      # footsteps listen to "Wood"
        sm.remove_lods(mesh)
        mesh.set_material(0, mat)
        for i in range(len(dist)):
            if sm.import_lod(mesh, i + 1, SRC + "LOD/SM_Nature_%s_LOD%d.fbx" % (n, i + 1)) != i + 1:
                log("CHECK %s LOD %d failed" % (n, i + 1))
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mat)
        if n in ("Stump", "Log"):
            o = unreal.StaticMeshReductionOptions()
            o.auto_compute_lod_screen_size = False
            o.reduction_settings = [unreal.StaticMeshReductionSettings(p, q) for p, q in ((1.0, 1.0), (0.35, 0.12))]
            sm.set_lods(mesh, o)
        else:
            s = [screen(mesh, d) for d in dist]
            sm.set_lod_screen_sizes(mesh, [max([1.0] + [q + 0.1 for q in s[:1]])] + s)
            sm.remove_collisions(mesh)
        for i in range(mesh.get_num_lods()):
            for k in range(mesh.get_num_sections(i)):
                sm.enable_section_cast_shadow(mesh, i < dark, i, k)
        if n.startswith("Tree"):                                                   # the axe looks for the bark: level 1 is enough
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            mesh.set_editor_property("lod_for_collision", 1)
        EAL.save_asset(DEST + "/SM_Nature_" + n, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s %s .. %s tris %s slots %d collision pieces %d" % (n, [round(q) for q in b.min.to_tuple()], [round(q) for q in b.max.to_tuple()], [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
                                                              len(mesh.static_materials), sm.get_convex_collision_count(mesh) + sm.get_simple_collision_count(mesh)))


def make_copies(sm, only):
    for n, src in COPIES.items():
        if only and n not in only:
            continue
        path = DEST + "/SM_Nature_" + n
        mesh = unreal.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset(DORM + "/SM_Dorm_" + src, path)
        sm.remove_collisions(mesh)
        flag = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        if n == "Bush":                                                            # one smooth body: nobody gets stuck between the leaves
            sm.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.NDOP18)
            flag = unreal.CollisionTraceFlag.CTF_USE_DEFAULT
        else:
            mesh.set_editor_property("lod_for_collision", 2)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", flag)
        EAL.save_asset(path, only_if_is_dirty=False)
        log("copy %s tris %s" % (n, [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]))


def do_import(only):
    if not only or "mats" in only:
        import_textures(["T_Main_GroundMask"])
        terrain.build(MATS, TEXS)
        only = [n for n in only if n != "mats"]
        if not only and "mats" in sys.argv:
            return
    sm = editor_lods()
    if not only or any(n in LAND for n in only):
        import_land(sm, only)
    import_plants(sm, only) if not only or any(n in PLANTS for n in only) else None
    make_copies(sm, only)


# -- map ---------------------------------------------------------------------------------------------------------------
def spawn(sub, mesh, loc, yaw=0.0, scale=1.0, label=None, folder=FOLDER, solid=True, rot=None):
    a = sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot or unreal.Rotator(yaw=yaw))
    a.set_actor_label(label)
    a.set_folder_path(folder)
    k = a.static_mesh_component
    k.set_static_mesh(mesh)
    k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    a.set_actor_scale3d(V(scale, scale, scale))
    if not solid:
        k.set_collision_profile_name("NoCollision")
    return a


def place_land(sub, acts):
    a = acts["MapV2_MainIsland_Terrain"]
    k = a.static_mesh_component
    k.set_static_mesh(unreal.load_asset(LAND["SM_MainIsland_V2"] + "/SM_MainIsland_V2"))
    k.set_editor_property("override_materials", [])
    if "MapV2_MainIsland_Roads" in acts:
        sub.destroy_actor(acts["MapV2_MainIsland_Roads"])                          # the road is part of the ground now
    for n in ("Volcano", "Seabed"):
        b = spawn(sub, unreal.load_asset("%s/SM_Nature_%s" % (DEST, n)), V(0, 0, 0), label="G34_" + n, folder="MainIsland/Terrain")
        if n == "Seabed":
            b.static_mesh_component.set_editor_property("cast_shadow", False)
    if "VolcanoMine_SecretPassage" in acts:
        acts["VolcanoMine_SecretPassage"].static_mesh_component.set_material(0, unreal.load_asset(MATS + "/MI_MainIsland_VolcanoRock"))


def foliage_type(name):
    kind, far, wind = SOWN[name]
    path = DEST + "/Foliage/FT_Main_" + name
    f = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "FT_Main_" + name, DEST + "/Foliage", unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
    f.set_editor_property("mesh", unreal.load_asset(DEST + "/SM_Nature_" + name if kind == "own" else DORM + "/SM_Dorm_" + ("Rock_" if name == "Pebbles" else "") + name))
    f.set_editor_property("cull_distance", unreal.Int32Interval(int(far * 0.55), far))
    f.set_editor_property("cast_shadow", False)
    f.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    if wind:
        f.set_editor_property("world_position_offset_disable_distance", wind)
    EAL.save_asset(path, only_if_is_dirty=False)
    return f


def stand(x, y, z, yaw, nx, ny):
    """upright on the slope (nx, ny: how the ground leans)"""
    a = math.radians(yaw)
    return unreal.MathLibrary.make_rot_from_zx(V(nx, ny, 1.0), V(math.cos(a), math.sin(a), 0.0))


def place_trees(acts, lay):
    """the same actors at the same places, with new trees on them. The turn stays on the actor: the class tilts the mesh when it falls"""
    rng, n = random.Random(34), {}
    for a in sorted((a for a in acts.values() if isinstance(a, unreal.ChoppableTree) and a.get_actor_location().x < 7200), key=lambda a: a.get_actor_label()):
        k = a.get_editor_property("tree_mesh")
        old, palm = k.static_mesh.get_name(), "Palm" in k.static_mesh.get_name()
        kind = rng.choice(("PalmA", "PalmA", "PalmB")) if palm else rng.choice(("TreeA", "TreeA", "TreeA", "TreeB", "TreeB", "TreeC", "TreeC"))
        k.set_static_mesh(unreal.load_asset(DEST + "/SM_Nature_" + kind))
        k.set_editor_property("override_materials", [])
        s = rng.uniform(0.92, 1.15)
        a.set_actor_scale3d(V(1, 1, 1))
        if a.get_actor_label() in lay["tree_down"]:                                # it stood on a boulder
            p = a.get_actor_location()
            a.set_actor_location(V(p.x, p.y, lay["tree_down"][a.get_actor_label()]), False, False)
        k.set_relative_scale3d(V(s, s, s * rng.uniform(0.94, 1.12)))
        k.set_editor_property("world_position_offset_disable_distance", 2200)
        n[old + " -> " + kind] = n.get(old + " -> " + kind, 0) + 1
    log("trees %s" % n)


def place_stones(sub, acts, lay):
    rng = random.Random(35)
    for label, (x, y, z) in lay["ground_at"].items():
        a = acts.get(label)
        if not a:
            log("CHECK %s is not on the map" % label)
            continue
        k, was = a.static_mesh_component, OLD[label]
        if "Bush" in label:
            mesh, s, low = DEST + "/SM_Nature_Bush", was * 1.38, 4.0
        elif "Coast_Rock" in label:
            kind = "Slab" if label.endswith("_15") else rng.choice(("Crag_B", "Crag_B", "Crag_A"))      # 15: on the top of the mound
            mesh, s, low = DORM + "/SM_Dorm_Rock_" + kind, was * {"Crag_B": 1.35, "Crag_A": 1.12, "Slab": 1.9}[kind], 25.0
        else:
            kind = rng.choice(("Boulder_A", "Boulder_B", "Slab"))
            mesh, s, low = DORM + "/SM_Dorm_Rock_" + kind, was * {"Boulder_A": 0.85, "Boulder_B": 1.35, "Slab": 0.75}[kind], 10.0
        k.set_static_mesh(unreal.load_asset(mesh))
        k.set_editor_property("override_materials", [])
        a.set_actor_scale3d(V(s, s, s))
        a.set_actor_location(V(x, y, z - low * s), False, False)
        if "Bush" in label:
            k.set_editor_property("world_position_offset_disable_distance", 1500)
            k.set_editor_property("ld_max_draw_distance", 14000.0)
    for name, rows in lay.items():
        if name.startswith("Rock_"):
            mesh = unreal.load_asset(DORM + "/SM_Dorm_" + name)
            for i, (x, y, z, yaw, nx, ny, s) in enumerate(rows):
                a = spawn(sub, mesh, V(x, y, z), scale=s, label="G34_%s_%02d" % (name, i + 1), rot=stand(x, y, z, yaw, nx, ny))
                if "Boulder" in name or "Slab" in name:                             # small ones: no shadow (the grass hides it), gone from afar
                    a.static_mesh_component.set_editor_property("cast_shadow", False)
                    a.static_mesh_component.set_editor_property("ld_max_draw_distance", 7000.0 if "Boulder_B" in name else 11000.0)


def place_plants(world, lay):
    types = {n: foliage_type(n) for n in SOWN}
    for n, f in types.items():
        unreal.InstancedFoliageActor.remove_all_instances(world, f)
        unreal.InstancedFoliageActor.add_instances(world, f, [unreal.Transform(V(x, y, z), stand(x, y, z, yaw, nx, ny), V(s, s, s)) for x, y, z, yaw, nx, ny, s in lay[n]])
    log("plants %s" % {n: len(lay[n]) for n in SOWN})


def apply_map(sub, world):
    """everything the map gets; also used by the picture script, which does not save"""
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    for n in [n for n in acts if n.startswith("G34_")]:
        sub.destroy_actor(acts.pop(n))
    place_land(sub, acts)
    lay = json.load(open(LAYOUT, encoding="utf-8"))
    place_trees(acts, lay)
    place_stones(sub, acts, lay)
    place_plants(world, lay)


def do_map(args):
    sub, world = base.load()
    apply_map(sub, world)
    if "dry" not in args:
        log("saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, MAP))


# -- check -------------------------------------------------------------------------------------------------------------
def do_check(args):
    """`check tmp=/Game/...` looks at another map; `check clean` takes plants out of the layout that stand under or in something"""
    base.MAP = next((a[4:] for a in args if a.startswith("tmp=")), MAP)
    sub, world = base.load()
    unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncStaticMeshCompilation 0")
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    lay = json.load(open(LAYOUT, encoding="utf-8"))
    acts = sub.get_all_level_actors()
    land = {a for a in acts if a.get_actor_label() in ("MapV2_MainIsland_Terrain", "G34_Volcano", "G34_Seabed")}
    trees = [a for a in acts if isinstance(a, unreal.ChoppableTree) and a.get_actor_location().x < 7200]
    SL, vis, none = unreal.SystemLibrary, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, unreal.DrawDebugTrace.NONE

    def hit(a, b, ignore=()):
        h = SL.line_trace_single(world, a, b, vis, True, list(ignore), none, True)
        if not h:
            return None
        t = h.to_tuple()
        return t[4], t[9]                                                          # where, whose

    def ground(x, y, z0):
        """height of the land alone, and whether something stands over it"""
        ignore, over = [], False
        for _ in range(12):
            h = hit(V(x, y, z0 + 2500), V(x, y, z0 - 1500), ignore)
            if not h or h[1] in land:
                return (h[0].z if h else None), over
            over = over or h[0].z < z0 + 400
            ignore.append(h[1])
        return None, over

    def spread(name, d):
        d = sorted(d)
        log("%s: %d, lowest %.1f, 1%% %.1f, middle %.1f, 99%% %.1f, highest %.1f cm" % (name, len(d), d[0], d[len(d) // 100], d[len(d) // 2], d[-1 - len(d) // 100], d[-1]))
    off, road, lost = [], [], 0
    for x, y, z, r in lay["old_ground"]:
        g, _ = ground(x, y, z)
        if g is None:
            lost += 1
        else:
            (road if r else off).append(g - z)
    spread("new ground minus old, away from roads", off)
    spread("new ground minus old, on and beside roads (the strip lay on top)", road)
    log("%d places without ground" % lost)
    feet, thick = [], []
    for a in trees:
        p, k = a.get_actor_location(), a.get_editor_property("tree_mesh")
        g, _ = ground(p.x, p.y, p.z)
        feet.append(p.z - (g if g is not None else -9999))
        if feet[-1] > 10:
            log("CHECK tree %s stands %.0f cm above the ground at %d %d" % (a.get_actor_label(), feet[-1], p.x, p.y))
        for q in a.get_components_by_class(unreal.CapsuleComponent):
            q.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        k.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
        k.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_BLOCK)
        s, rr = k.get_relative_transform().scale3d.x, []
        for q in range(8):
            c, n = math.cos(q * math.pi / 4), math.sin(q * math.pi / 4)
            h = hit(p + V(c * 70, n * 70, 95), p + V(0, 0, 95), [b for b in acts if b is not a and (b.get_actor_location() - p).length() < 400])
            if h and h[1] == a:
                rr.append(math.hypot(h[0].x - p.x, h[0].y - p.y) / s)
        thick += rr
        if len(rr) < 8 or abs(a.get_actor_scale3d().x - 1) > 0.001 or not 0.9 <= s <= 1.15 or abs(k.get_relative_transform().rotation.rotator().yaw) > 0.1:
            log("CHECK tree %s: %d of 8 traces, scale %.2f" % (a.get_actor_label(), len(rr), s))
    spread("tree foot above the ground", feet)
    spread("trunk radius at 95 cm divided by the scale", thick)
    for n in SOWN:
        d, bad, good = [], 0, []
        for row in lay[n]:
            g, over = ground(*row[:3])
            d.append(row[2] - (g if g is not None else -9999))
            bad += over
            if not over and abs(d[-1]) < 8:
                good.append(row)
        if "clean" in args:
            lay[n] = good
        spread("%s above the ground (%d under or in something)" % (n, bad), d)
    n = sum(c.get_instance_count() for a in acts if isinstance(a, unreal.InstancedFoliageActor) for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent))
    log("foliage instances on the map: %d" % n)
    if "clean" in args:
        json.dump(lay, open(LAYOUT, "w"), separators=(",", ":"))


if __name__ == "__main__":
    args = sys.argv[1:]
    step = next(a for a in args if a in ("import", "map", "check"))
    {"import": do_import, "map": do_map, "check": do_check}[step]([a for a in args if a != step])
