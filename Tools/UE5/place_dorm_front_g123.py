"""
G-123: before the dorm house. The horns hang on the wall instead of in the air, and the new notice board stands where the old one was.

  import  SM_Dorm_NoticeBoard (baked set) and SM_Dorm_NoticeBoard_Sheets (papers on their own picture)
  look    logs what is round both places: wall, ground, neighbours
  map     moves the horns, takes the old board out, puts the new one there and saves the map
  clean   deletes the assets of the old board, if nothing uses them any more

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_front_g123.py import"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

log, DEST, MATS, TEXS, V, EAL, MEL = west.log, west.DEST, west.MATS, west.TEXS, unreal.Vector, unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
west.TAG = "G123"
BOARD, SHEETS, OLD = "SM_Dorm_NoticeBoard", "SM_Dorm_NoticeBoard_Sheets", "SM_Dorm_Yard_NoticeBoard"
HORNS = "Dorm_Yard_Loudspeaker"
AT = (11800.0, -16545.0, 446.0)
WALL = -16620.0                                              # the plaster of the front wall
# centre and size of what you can bump into, cm from the origin between the posts
BOXES = [((s * 86, 0, 0), (34, 34, 14)) for s in (-1, 1)] + [((s * 86, 0, 107), (8, 8, 200)) for s in (-1, 1)] + [((0, 0, 56), (166, 5, 5)), ((0, -1, 146), (162, 11, 100)), ((0, -6, 211), (200, 36, 8))]


def paper_material():
    path = MATS + "/M_Dorm_NoticeBoard_Sheets"
    m = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Dorm_NoticeBoard_Sheets", MATS, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("two_sided", True)
    t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
    t.set_editor_property("texture", unreal.load_asset(TEXS + "/T_Dorm_NoticeBoard_Sheets_BC"))
    MEL.connect_material_property(t, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, v, y in ((unreal.MaterialProperty.MP_ROUGHNESS, 0.85, 250), (unreal.MaterialProperty.MP_SPECULAR, 0.25, 330)):
        c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        c.set_editor_property("r", v)
        MEL.connect_material_property(c, "", prop)
    MEL.recompile_material(m)
    EAL.save_asset(path, only_if_is_dirty=False)
    return m


def do_import():
    west.LAYOUT["meshes"] = {BOARD: {"collision": "none"}}
    west.do_import([BOARD])
    mesh = unreal.load_asset(DEST + "/" + BOARD)
    body, agg, elems = mesh.get_editor_property("body_setup"), unreal.KAggregateGeom(), []
    for at, size in BOXES:
        b = unreal.KBoxElem()
        b.set_editor_property("center", V(*at))
        for k, v in zip("xyz", size):
            b.set_editor_property(k, float(v))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    EAL.save_asset(DEST + "/" + BOARD, only_if_is_dirty=False)

    west.import_textures(["T_Dorm_NoticeBoard_Sheets_BC"])
    m = paper_material()
    t, o = unreal.AssetImportTask(), unreal.FbxImportUI()
    t.filename, t.destination_path, t.destination_name = west.SRC + SHEETS + ".fbx", DEST, SHEETS
    t.replace_existing = t.automated = True
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    o.static_mesh_import_data.auto_generate_collision = False
    t.options = o
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    mesh = unreal.load_asset(DEST + "/" + SHEETS)
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, m)
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    sm.remove_collisions(mesh)
    EAL.save_asset(DEST + "/" + SHEETS, only_if_is_dirty=False)
    b = mesh.get_bounding_box()
    log("%s x %.0f..%.0f y %.1f..%.1f z %.0f..%.0f; board has %d boxes" % (SHEETS, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, sm.get_simple_collision_count(unreal.load_asset(DEST + "/" + BOARD))))


def trace(world, a, b):
    h = unreal.SystemLibrary.line_trace_single(world, V(*a), V(*b), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    h = h[0] if isinstance(h, tuple) else h
    if not h:
        return None
    q = h.to_tuple()
    return q[4], q[9].get_actor_label() if q[9] else "?"


def do_look():
    sub, world = west.load()
    for x in (-104, -86, -40, 0, 40, 86, 104):
        g = trace(world, (AT[0] + x, AT[1], 640), (AT[0] + x, AT[1], 300))
        w = [trace(world, (AT[0] + x, -16480, z), (AT[0] + x, -16800, z)) for z in (480, 560, 640)]
        log("x %+4d ground %s wall %s" % (x, g and "%.1f %s" % (g[0].z, g[1]), [q and "%.0f %s" % (q[0].y, q[1]) for q in w]))
    for x, z in ((12600, 690), (12620, 705), (12640, 720), (12620, 680), (12620, 730)):
        w = trace(world, (x, -16500, z), (x, -16800, z))
        log("horns: wall at %d/%d: %s" % (x, z, w and "%.1f %s" % (w[0].y, w[1])))
    for a in sub.get_all_level_actors():
        if isinstance(a, (unreal.StaticMeshActor, unreal.SkeletalMeshActor)):
            o, e = a.get_actor_bounds(False)
            for n, (x, y, z, r) in (("board", (AT[0], AT[1], AT[2] + 105, 130)), ("horns", (12620, WALL, 705, 90))):
                if abs(o.x - x) < e.x + r and abs(o.y - y) < e.y + 70 and abs(o.z - z) < e.z + 100 and e.x + e.y < 4000:
                    log("near %s: %s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (n, a.get_actor_label(), o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))


def do_map():
    sub, world = west.load()
    done = []
    for a in sub.get_all_level_actors():
        n = a.get_actor_label()
        if n.startswith("G123_") or n.endswith("_Dorm_Yard_NoticeBoard"):
            sub.destroy_actor(a)
            done.append("out " + n)
        elif n.endswith(HORNS):
            p = a.get_actor_location()
            a.set_actor_location(V(p.x, WALL, p.z), False, False)
            done.append("%s y %.0f -> %.0f" % (n, p.y, WALL))
    for name in (BOARD, SHEETS):
        a = sub.spawn_actor_from_class(unreal.StaticMeshActor, V(*AT), unreal.Rotator(0.0, 0.0, 0.0))
        a.set_actor_label("G123_" + name[3:])
        a.set_folder_path("DormIsland/West")
        k = a.static_mesh_component
        k.set_static_mesh(unreal.load_asset(DEST + "/" + name))
        k.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        if name == SHEETS:
            k.set_collision_profile_name("NoCollision")
            k.set_editor_property("cast_shadow", False)
            k.set_editor_property("affect_distance_field_lighting", False)
            k.set_editor_property("ld_max_draw_distance", 6000.0)
    log("%s; map saved %s" % (done, unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP)))


def do_clean():
    for p in (DEST + "/" + OLD, MATS + "/MI_" + OLD[3:]) + tuple(TEXS + "/T_%s_%s" % (OLD[3:], s) for s in ("BC", "N", "ORM")):
        if not EAL.does_asset_exist(p):
            continue
        users = [str(u) for u in EAL.find_package_referencers_for_asset(p, True)]
        log("%s: used by %s, deleted %s" % (p, users, EAL.delete_asset(p) if not users else False))


if __name__ == "__main__":
    {"import": do_import, "look": do_look, "map": do_map, "clean": do_clean}[next(a for a in sys.argv[1:] if a in ("import", "look", "map", "clean"))]()
