"""
G-150: the racks where a prisoner takes his tools (made by Tools/Blender/build_tool_stands_g150.py) and where they stand (DT_ToolStands).

  import                       textures, material and meshes from SourceArt/Art/Tools/Stands
  table                        DT_ToolStands from its CSV
  near [at=x,y] [r=600]        what is around each place (or that one) and the height of the ground there
  look out=<folder>            the racks at their places from a player's eyes, and what is in the way of [E]; nothing is saved
      [only=Mine] [night=1]

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/import_tool_stands_g150.py import table"
"""
import csv
import math
import os
import re
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as g36  # noqa: E402

V, R, M, RL = unreal.Vector, unreal.Rotator, unreal.MathLibrary, unreal.RenderingLibrary
opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
EAL, F = unreal.EditorAssetLibrary, unreal.DataTableFunctionLibrary
DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data")
TABLE, STANDS = "DT_ToolStands", "/Game/Art/Tools/Stands"
MESHES = ("SM_ToolStand_Mine", "SM_ToolStand_Wood", "SM_ToolStand_Shore")
LODS = ((1.0, 1.0), (0.45, 0.32), (0.15, 0.10))                                     # part of the triangles, screen size
EYE = 165.0
COMING = {"Mine": (-1800, -1050), "Wood": (-1250, -3250), "Shore": (-8880, -7000)}   # from here the players come


def say(m):
    unreal.log_warning("VV " + m)


def rows():
    """(name, kind, place, yaw) from the CSV"""
    out = []
    for r in csv.DictReader(open(os.path.join(DATA, TABLE + ".csv"), encoding="utf-8")):
        out.append((r["---"], r["Kind"], V(*[float(x) for x in re.findall(r"=(-?[\d.]+)", r["Location"])]), float(r["Yaw"])))
    return [r for r in out if opt.get("only", r[0]) == r[0]]


def do_import():
    g36.SRC, g36.MATS, g36.TEXS = g36.ROOT + "SourceArt/Art/Tools/Stands/", STANDS + "/Materials", STANDS + "/Textures"
    look = g36.instance("MI_ToolStand", unreal.load_asset(g36.DORM + "M_Dorm_Baked"), {k: g36.texture("T_ToolStand_" + k) for k in ("BC", "N", "ORM")})
    sm = g36.editor()
    for name in MESHES:                                                             # written over, never deleted: AToolStand's class holds them
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = g36.task(g36.SRC + name + ".fbx", STANDS, name, o)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, look)
        cut = unreal.StaticMeshReductionOptions()
        cut.auto_compute_lod_screen_size = False
        cut.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in LODS]
        sm.set_lods(mesh, cut)
        sm.set_lod_screen_sizes(mesh, [s for _, s in LODS])
        sm.remove_collisions(mesh)                                                  # AToolStand has a box of its own
        EAL.save_asset(STANDS + "/" + name, only_if_is_dirty=False)
        b = mesh.get_bounding_box()
        say("%s tris %s, x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %s" % (name, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))],
            b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [m.material_interface.get_name() for m in mesh.static_materials]))


def do_table():
    path = "/Game/Data/" + TABLE
    if EAL.does_asset_exist(path):
        dt = EAL.load_asset(path)
    else:
        factory = unreal.DataTableFactory()
        factory.struct = unreal.load_object(None, "/Script/RocketYard.ToolStandRow")
        dt = unreal.AssetToolsHelpers.get_asset_tools().create_asset(TABLE, "/Game/Data", unreal.DataTable, factory)
    ok = F.fill_data_table_from_csv_file(dt, os.path.join(DATA, TABLE + ".csv"))
    say("%s import ok=%s saved=%s rows=%s" % (TABLE, ok, EAL.save_loaded_asset(dt, False), [str(r) for r in F.get_data_table_row_names(dt)]))
    for c in ("Kind", "Location", "Yaw"):
        say("  %s: %s" % (c, list(F.get_data_table_column_as_string(dt, c))))


def trace(world, a, b, skip=()):
    hit = unreal.SystemLibrary.line_trace_single(world, a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, list(skip), unreal.DrawDebugTrace.NONE, True)
    t = hit.to_tuple() if hit else None
    return t if t and t[0] else None


def near(world, acts):
    around = float(opt.get("r", 600))
    places = [("at", V(*[float(x) for x in opt["at"].split(",")], 0))] if "at" in opt else [(n, p) for n, _, p, _ in rows()]
    for name, p in places:
        say("== %s" % name)
        for a in acts:
            o, e = a.get_actor_bounds(False)
            if e.x > 3000 or abs(o.x - p.x) > around + e.x or abs(o.y - p.y) > around + e.y:
                continue
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            say("%-34s %-28s x %6.0f..%6.0f y %6.0f..%6.0f z %4.0f..%4.0f" % (a.get_actor_label(), c.static_mesh.get_name() if c and c.static_mesh else a.get_class().get_name(),
                                                                             o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))
        for dx in range(-300, 301, 60):
            row = []
            for dy in range(-300, 301, 60):
                t = trace(world, V(p.x + dx, p.y + dy, 1500), V(p.x + dx, p.y + dy, -200))
                row.append("%4.0f" % t[4].z if t else "   .")
            say("x %6.0f, y %6.0f..%6.0f: %s" % (p.x + dx, p.y - 300, p.y + 300, " ".join(row)))


def look(world, sub):
    night = opt.get("night") == "1"
    for a in sub.get_all_level_actors():                                            # as IslandAtmosphereController has it
        if isinstance(a, unreal.DirectionalLight):
            moon = a.actor_has_tag("MoonLight")
            a.light_component.set_intensity((0.35 if night else 0.0) if moon else (0.0 if night else 3.8))
            if not moon:
                a.set_actor_rotation(R(pitch=-40, yaw=-100), False)
        if isinstance(a, unreal.SkyLight):
            a.light_component.set_intensity(0.3 if night else 1.5)
            a.light_component.recapture_sky()
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c = cap.capture_component2d
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    rt = RL.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    c.texture_target, c.fov_angle = rt, 90
    # steps ahead of the rack, to its right, height of the eyes, what he looks at (height), name
    shots = ((230, 40, EYE, 115, "near"), (560, -260, EYE, 100, "front"), (1000, 520, EYE + 10, 90, "far"), (40, 330, EYE, 90, "side"), (170, 0, EYE, 30, "foot"))
    for name, kind, p, yaw in rows():
        rack = sub.spawn_actor_from_class(unreal.ToolStand, p, R(yaw=yaw))
        rack.set_kind_for_test(getattr(unreal.ToolStandKind, kind.upper()))
        ahead, right = M.get_forward_vector(R(yaw=yaw)), M.get_right_vector(R(yaw=yaw))
        heights = []
        for f, s in ((0, -60), (0, 60), (-10, 0), (40, 0), (100, 0), (200, 0)):
            q = p + ahead * f + right * s
            t = trace(world, V(q.x, q.y, p.z + 150), V(q.x, q.y, p.z - 300), (rack,))
            heights.append(round(t[4].z - p.z) if t else None)
        say("%s at %.0f %.0f %.0f yaw %.0f: ground against it: left %s right %s behind %s, 40/100/200 cm before it %s" % (name, p.x, p.y, p.z, yaw, heights[0], heights[1], heights[2], heights[3:]))
        for ang in range(-60, 61, 20):                                              # from where [E] finds it (the use key reaches 250 cm)
            q = p + M.get_forward_vector(R(yaw=yaw + ang)) * 230
            t = trace(world, V(q.x, q.y, p.z + EYE), p + V(0, 0, 110))
            say("  from %4d degrees: %s" % (ang, t[9].get_actor_label() if t and t[9] else None))
        eyes = [(p + ahead * f + right * s, h, at, tag) for f, s, h, at, tag in shots] + [(V(*COMING[name], p.z), EYE, 110, "coming")]
        for q, h, at, tag in eyes:
            to = p + V(0, 0, at)
            t = trace(world, V(q.x, q.y, p.z + 400), V(q.x, q.y, p.z - 400), (rack,))
            q.z = (t[4].z if t and abs(t[4].z - p.z) < 150 else p.z) + h
            cap.set_actor_location_and_rotation(q, M.find_look_at_rotation(q, to), False, False)
            for _ in range(6):
                c.capture_scene()
            unreal.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(8):
                c.capture_scene()
            RL.export_render_target(world, rt, opt["out"], "%s_%s%s.png" % (name.lower(), tag, "_night" if night else ""))


if "import" in sys.argv:
    do_import()
if "table" in sys.argv:
    do_table()
if "near" in sys.argv or "look" in sys.argv:
    unreal.EditorLoadingAndSavingUtils.load_map(g36.MAP)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    here = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if "near" in sys.argv:
        near(here, actors.get_all_level_actors())
    if "look" in sys.argv:
        look(here, actors)
