"""
G-26: the dorm yard, step 1 of the new dorm island plan.

  import  SM_ConcreteYardPad (replaced, same name) and SM_Dorm_YardMarkings, and the worn paint material
  map     removes the 7 scrap piles, moves the cellblock with all it holds 3 m back (-Y), adds the markings
  check   logs where everything is and what is under the player starts

Safe to run again: the cellblock is put at NEW_Y, so a second run moves nothing.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_yard_g26.py import"
  (then the same with `map`, then `check`)
"""
import re
import sys

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
DEST = "/Game/Art/DormIsland"
MATS = DEST + "/Materials/"
PAINT = MATS + "M_Dorm_YardPaint"
V = unreal.Vector
OLD_Y, NEW_Y = -17200.0, -17500.0
PAD = V(12150.0, -16650.0, 445.0)
SCRAP = {"Dorm_Scrap_W1", "Dorm_Scrap_E1", "Dorm_Scrap_SW", "Dorm_Scrap_SE", "Dorm_Scrap_NW", "Dorm_Scrap_NE", "Dorm_Pier_Scrap"}
WITH_BLOCK = re.compile(r"^(Dorm_Cellblock_Main|Dorm_Cell\d\d_.*|Dorm_CellNumSign_.*|Dorm_CellPlaque_.*|Dorm_Light_Corridor_.*"
                        r"|K1_Dorm_Cell01_Radio|PlayerStart_0[5-8])$")


def log(m):
    unreal.log_warning("VV [G26] " + m)


def paint_material():
    if unreal.EditorAssetLibrary.does_asset_exist(PAINT):
        return unreal.load_asset(PAINT)
    mel, E = unreal.MaterialEditingLibrary, unreal
    m = E.AssetToolsHelpers.get_asset_tools().create_asset("M_Dorm_YardPaint", MATS[:-1], E.Material, E.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)

    def node(cls, x, y, **props):
        n = mel.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def tex(name, tile, y):
        uv = node(E.MaterialExpressionTextureCoordinate, -1100, y, u_tiling=tile, v_tiling=tile)
        t = node(E.MaterialExpressionTextureSample, -900, y, texture=unreal.load_asset(DEST + "/Textures/" + name))
        mel.connect_material_expressions(uv, "", t, "UVs")
        return t

    floor, wear = tex("T_Dorm_ConcreteFloor_BC", 0.35, -300), tex("T_Dorm_ConcretePeeling_BC", 2.6, 100)
    sub = node(E.MaterialExpressionSubtract, -640, 100, const_b=WEAR_AT)
    mul = node(E.MaterialExpressionMultiply, -500, 100, const_b=14.0)
    sat = node(E.MaterialExpressionSaturate, -360, 100)
    strength = node(E.MaterialExpressionMultiply, -240, 100, const_b=0.85)
    col = node(E.MaterialExpressionConstant3Vector, -640, -100, constant=E.LinearColor(0.62, 0.50, 0.17, 1.0))
    mix = node(E.MaterialExpressionLinearInterpolate, -100, -100)
    rough = node(E.MaterialExpressionConstant, -100, 200, r=0.88)
    mel.connect_material_expressions(wear, "R", sub, "A")
    mel.connect_material_expressions(sub, "", mul, "A")
    mel.connect_material_expressions(mul, "", sat, "")
    mel.connect_material_expressions(sat, "", strength, "A")
    mel.connect_material_expressions(floor, "RGB", mix, "A")
    mel.connect_material_expressions(col, "", mix, "B")
    mel.connect_material_expressions(strength, "", mix, "Alpha")
    mel.connect_material_property(mix, "", E.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", E.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    E.EditorAssetLibrary.save_asset(PAINT, only_if_is_dirty=False)
    return m


def do_import():
    paint_material()
    tasks = []
    for name in ("SM_ConcreteYardPad", "SM_Dorm_YardMarkings"):
        t = unreal.AssetImportTask()
        t.filename = unreal.SystemLibrary.get_project_directory() + "SourceArt/Art/DormIsland/%s.fbx" % name
        t.destination_path, t.destination_name = DEST, name
        t.replace_existing = t.automated = t.save = True
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        o.static_mesh_import_data.combine_meshes = True
        o.static_mesh_import_data.generate_lightmap_u_vs = True
        o.static_mesh_import_data.auto_generate_collision = False
        t.options = o
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for name in ("SM_ConcreteYardPad", "SM_Dorm_YardMarkings"):
        mesh = unreal.load_asset(DEST + "/" + name)
        for i, s in enumerate(mesh.static_materials):
            mat = unreal.load_asset(MATS + str(s.material_slot_name))
            if not mat:
                log("NO MATERIAL for slot %s" % s.material_slot_name)
            mesh.set_material(i, mat)
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset(DEST + "/" + name, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        log("%s bounds %s .. %s slots %s" % (name, b.min.to_tuple(), b.max.to_tuple(), [(str(s.material_slot_name), s.material_interface.get_name()) for s in mesh.static_materials]))


def load():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return sub, {a.get_actor_label(): a for a in sub.get_all_level_actors()}


def do_map():
    sub, by = load()
    dy = NEW_Y - by["Dorm_Cellblock_Main"].get_actor_location().y
    moved = 0
    if abs(dy) > 1.0:
        for a in sub.get_all_level_actors():
            if WITH_BLOCK.match(a.get_actor_label()):
                p = a.get_actor_location()
                a.set_actor_location(V(p.x, p.y + dy, p.z), False, False)
                moved += 1
    gone = [n for n in SCRAP if n in by]
    for n in gone:
        sub.destroy_actor(by[n])
    if "Dorm_Yard_Markings" not in by:
        a = sub.spawn_actor_from_class(unreal.StaticMeshActor, PAD, unreal.Rotator(0.0, 0.0, 0.0))
        a.set_actor_label("Dorm_Yard_Markings")
        a.set_folder_path("DormIsland")
        c = a.static_mesh_component
        c.set_static_mesh(unreal.load_asset(DEST + "/SM_Dorm_YardMarkings"))
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    log("moved %d actors by %.0f, removed %s, saved %s" % (moved, dy, sorted(gone), unreal.EditorLoadingAndSavingUtils.save_map(
        unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), MAP)))


def do_check():
    sub, by = load()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    def under(p, top):
        h = unreal.SystemLibrary.line_trace_single(world, V(p.x, p.y, top), V(p.x, p.y, -300.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                   True, [], unreal.DrawDebugTrace.NONE, True)
        h = h[0] if isinstance(h, tuple) else h
        if not h:
            return "nothing"
        t = h.to_tuple()
        return "%s at z %.1f" % (t[9].get_actor_label() if t[9] else "?", t[4].z)

    log("scrap left: %s" % [n for n in by if "Scrap" in n])
    for n in ("Dorm_Cellblock_Main", "Dorm_Yard_ConcretePad", "Dorm_Yard_Markings"):
        o, e = by[n].get_actor_bounds(False)
        log("%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (n, o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
    for n, a in sorted(by.items()):
        if isinstance(a, unreal.PlayerStart):
            log("%s %s on %s" % (n, a.get_actor_location().to_tuple(), under(a.get_actor_location(), a.get_actor_location().z)))
    for n, x, y in (("wake", 12150, -17500), ("cell inside", 11850, -16890), ("door", 12150, -16400), ("line 01", 12990, -14950), ("line 08", 11310, -14950), ("guard E", 13000, -17300)):
        log("%s (%d, %d) on %s" % (n, x, y, under(V(x, y, 0), 560.0)))
    sys_mesh = [n for n, a in by.items() if 11400 < a.get_actor_location().x < 12900 and -18600 < a.get_actor_location().y < -16400]
    log("%d actors around the cellblock" % len(sys_mesh))


WEAR_AT = 0.10  # red of the peeling texture (linear) under which the paint is gone
{"import": do_import, "map": do_map, "check": do_check}[sys.argv[-1]]()
