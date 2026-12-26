"""
G-151: bigger goals that stand before the wall, the pitch's lines to match, and the parts of the scoreboard (the game puts it up itself: AFootballScoreboard).

  import  SM_Dorm_Goal with its hulls, SM_Dorm_PitchGround with the new lines (both: Tools/Blender/build_dorm_fields_g27.py), the scoreboard, its cards, the goals'
          coloured bands and M_Dorm_ScoreCard (Tools/Blender/build_scoreboard_g151.py)
  map     moves the two goals to their new lines, nothing else, and saves the map
  flags   brings the corner flags to the new corners as well
  check   logs meshes, hulls, detail levels, and how far each goal is from the wall
  view    out=C:/... pictures with the scoreboard, nothing is saved

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_football_g151.py import"
G-192: the goal's net is a mesh of its own now. After a new SM_Dorm_Goal.fbx run Tools/Blender/split_goal_net_g192.py and Tools/UE5/create_goal_net_g192.py.
place_dorm_west_g27.py import SM_Dorm_Goal would bring back a goal whose net is its own collision: run "import" of this file after it.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_dorm_west_g27 as west

log, DEST, MATS, V, R, EAL = west.log, west.DEST, west.MATS, unreal.Vector, unreal.Rotator, unreal.EditorAssetLibrary
west.TAG = "G151"
GOAL_LINE = 165.0                                             # from the pitch's end; the same in build_dorm_fields_g27.py, dorm_layout_g129.py and Tools/DormEditor/index.html
# material, hulls in the file (-1: its own triangles are its collision), detail levels (triangles, screen size)
MESHES = {
    "SM_Dorm_PitchGround": ("MI_Dorm_PitchGround", -1, ()),
    "SM_Dorm_Goal": ("MI_Dorm_Goal", 5, ((1.0, 1.0), (0.45, 0.36), (0.15, 0.13), (0.045, 0.054))),
    "SM_Dorm_GoalNet": ("MI_Dorm_GoalNet", 5, ((1.0, 1.0), (0.45, 0.36), (0.15, 0.13), (0.045, 0.054))),    # G-192: create_goal_net_g192.py makes its material
    "SM_Dorm_Scoreboard": ("MI_Dorm_Scoreboard", 5, ((1.0, 1.0), (0.45, 0.30), (0.15, 0.10))),
    "SM_Dorm_ScoreCard_Red": ("MI_Dorm_ScoreCard", 0, ((1.0, 1.0), (0.40, 0.09), (0.12, 0.03))),
    "SM_Dorm_ScoreCard_Blue": ("MI_Dorm_ScoreCard", 0, ((1.0, 1.0), (0.40, 0.09), (0.12, 0.03))),
    "SM_Dorm_GoalMark_Red": ("MI_Dorm_ScoreParts", 0, ((1.0, 1.0), (0.45, 0.36), (0.18, 0.13))),
    "SM_Dorm_GoalMark_Blue": ("MI_Dorm_ScoreParts", 0, ((1.0, 1.0), (0.45, 0.36), (0.18, 0.13))),
}
sides = ("BC", "N", "ORM")


def editor():
    unreal.load_module("StaticMeshEditor")
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)


def card_material():
    """M_Dorm_Baked with a number on it: UV 1 lies over the card's front, custom primitive data 0 says which cell of the 4 x 4 grid is painted there"""
    if EAL.does_asset_exist(MATS + "/M_Dorm_ScoreCard"):
        return log("M_Dorm_ScoreCard stays as it is: AFootballScoreboard has loaded it, the engine cannot build it anew then. To change it delete its file first")
    g = west.Graph("M_Dorm_ScoreCard")
    bc, n, orm = (g.tex(s, s, "T_Dorm_ScoreParts_" + s) for s in sides)
    digit = g.node("ScalarParameter", parameter_name="Digit", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=0)
    whole = g.node("Round")
    g.link(digit, whole)
    quarter = g.op("Multiply", whole, 0.25)
    row, column = g.node("Floor"), g.node("Frac")
    g.link(quarter, row)
    g.link(quarter, column)
    cell = g.node("AppendVector", -300)                       # column is already in quarters of the sheet, the row not yet
    g.link(column, cell, "A")
    g.link(g.op("Multiply", row, 0.25), cell, "B")
    at = g.op("Add", g.op("Multiply", g.node("TextureCoordinate", coordinate_index=1), 0.25), cell)
    paint = g.node("TextureSampleParameter2D", -900, parameter_name="Digits", texture=unreal.load_asset(west.TEXS + "/T_Dorm_ScoreDigitMask"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    g.link(at, paint, "UVs")
    sharp = g.node("Saturate")
    g.link(g.op("Multiply", g.op("Subtract", paint, 0.36, "R"), 3.6), sharp)
    worn = g.op("Multiply", sharp, g.op("Subtract", 1.0, g.op("Multiply", orm, 0.8, "B")))          # where the steel shows the number is gone too
    colour = g.node("VectorParameter", parameter_name="DigitColor", default_value=unreal.LinearColor(0.80, 0.76, 0.64, 1.0))
    dirt = g.op("Add", g.op("Multiply", orm, 0.35, "R"), 0.65)
    g.out(g.lerp(bc, g.op("Multiply", colour, dirt), worn, "RGB"), "BASE_COLOR")
    g.out(n, "NORMAL", "RGB")
    g.out(orm, "AMBIENT_OCCLUSION", "R")
    g.out(orm, "ROUGHNESS", "G")
    g.out(orm, "METALLIC", "B")
    g.save()


def do_import():
    west.import_textures(["T_Dorm_%s_%s" % (n, s) for n in ("Goal", "Scoreboard", "ScoreParts") for s in sides] + ["T_Dorm_ScoreDigitMask", "T_Dorm_PitchMask"])
    card_material()
    for n in ("Scoreboard", "ScoreParts"):
        west.instance("MI_Dorm_" + n, "M_Dorm_Baked", {s: "T_Dorm_%s_%s" % (n, s) for s in sides})
    west.instance("MI_Dorm_ScoreCard", "M_Dorm_ScoreCard", dict({s: "T_Dorm_ScoreParts_" + s for s in sides}, Digits="T_Dorm_ScoreDigitMask"))
    import_meshes(MESHES)


def import_meshes(names):
    sm = editor()
    for name in names:
        mat, hulls, lods = MESHES[name]
        path = DEST + "/" + name
        old = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        if old:
            sm.remove_collisions(old)                         # else old hulls stay; the goal is used by the map and cannot be deleted
        t, o = unreal.AssetImportTask(), unreal.FbxImportUI()
        t.filename, t.destination_path, t.destination_name = west.SRC + name + ".fbx", DEST, name
        t.replace_existing = t.automated = True
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
        d = o.static_mesh_import_data
        d.combine_meshes, d.generate_lightmap_u_vs, d.one_convex_hull_per_ucx, d.auto_generate_collision = True, False, True, hulls > 0
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(path)
        if not mesh:
            log("FAILED %s" % name)
            continue
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, unreal.load_asset(MATS + "/" + mat))
        if lods:
            opt = unreal.StaticMeshReductionOptions()
            opt.auto_compute_lod_screen_size = False
            opt.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods]
            sm.set_lods(mesh, opt)
        if hulls <= 0:
            sm.remove_collisions(mesh)
        F = unreal.CollisionTraceFlag
        mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", F.CTF_USE_COMPLEX_AS_SIMPLE if hulls < 0 else F.CTF_USE_DEFAULT)
        EAL.save_asset(path, only_if_is_dirty=False)
        describe(sm, name)


def describe(sm, name):
    mesh = unreal.load_asset(DEST + "/" + name)
    b, body = mesh.get_bounding_box(), mesh.get_editor_property("body_setup")
    n = len(body.get_editor_property("agg_geom").get_editor_property("convex_elems"))
    log("%-22s x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, tris %s at %s, %s, %d uv sets, %d hulls, %s%s" % (
        name, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z, [mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))], [round(s, 3) for s in sm.get_lod_screen_sizes(mesh)],
        [m.material_interface.get_name() for m in mesh.static_materials], sm.get_num_uv_channels(mesh, 0), n, str(body.get_editor_property("collision_trace_flag")).split(".")[-1].split(":")[0],
        "" if n == max(0, MESHES[name][1]) else "  WRONG, should be %d hulls" % MESHES[name][1]))


def pitch(sub):
    """The ground of the pitch, and what stands on it in the ground's own axes"""
    found = {"SM_Dorm_PitchGround": [], "SM_Dorm_Goal": [], "SM_Dorm_CornerFlag": []}
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh:
            found.get(a.static_mesh_component.static_mesh.get_name(), []).append(a)
    ground = found["SM_Dorm_PitchGround"][0]
    b = ground.static_mesh_component.static_mesh.get_bounding_box()
    return ground.get_actor_transform(), b.max.y, found["SM_Dorm_Goal"], found["SM_Dorm_CornerFlag"]


def move(things, end):
    sub, world = west.load()
    T, half, goals, flags = pitch(sub)
    for a in {"goals": goals, "flags": flags}[things]:
        p = a.get_actor_location()
        q = T.inverse_transform_location(p)
        q.y = (half - end) * (1 if q.y > 0 else -1)
        to = T.transform_location(q)
        a.modify()
        a.set_actor_location(V(to.x, to.y, p.z), False, False)
        log("%s from %s to %s" % (a.get_actor_label(), [round(v, 1) for v in p.to_tuple()], [round(v, 1) for v in a.get_actor_location().to_tuple()]))
    log("map saved %s" % unreal.EditorLoadingAndSavingUtils.save_map(world, west.MAP))


def do_check():
    sm = editor()
    for n in MESHES:
        describe(sm, n)
    sub, _ = west.load()
    T, half, goals, _ = pitch(sub)
    for g in goals:
        o, e = g.get_actor_bounds(False)
        q, k = T.inverse_transform_location(g.get_actor_location()), g.static_mesh_component
        log("%s at %s yaw %.1f, %.1f cm from the end of the pitch, y %.1f..%.1f z %.1f..%.1f, tags %s, %s" % (
            g.get_actor_label(), [round(v, 1) for v in g.get_actor_location().to_tuple()], g.get_actor_rotation().yaw, half - abs(q.y), o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z, [str(t) for t in g.tags], k.get_collision_profile_name()))
        # the gap behind it, at every 10 cm of its width and height: from its rear edge to the first solid thing
        back = -1 if q.y < 0 else 1
        rear, near = o.y + back * e.y, []
        for i in range(-18, 19):
            for z in range(10, 231, 20):
                a = V(o.x + 10.0 * i, rear, g.get_actor_location().z + z)
                hit = unreal.SystemLibrary.line_trace_single(g, a, a + V(0, back * 400, 0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [g], unreal.DrawDebugTrace.NONE, True)
                if hit:
                    h = hit.to_tuple()
                    near.append((abs(h[4].y - rear), round(a.x), z, h[9].get_actor_label() if h[9] else "?"))
        near.sort(key=lambda v: v[0])
        log("  behind it: %s" % ("nothing solid within 4 m" if not near else "nearest %.1f cm (x %d, %d cm up, %s), %d of 444 rays hit" % (near[0] + (len(near),))))
        for a in sub.get_all_level_actors():                      # does any other thing's box reach into the goal's?
            if a != g and isinstance(a, unreal.StaticMeshActor):
                p, f = a.get_actor_bounds(False)
                if all(abs(getattr(p, c) - getattr(o, c)) < getattr(f, c) + getattr(e, c) for c in "xyz") and f.x < 3000 and f.y < 3000:
                    log("  shares its box with %s y %.1f..%.1f z %.1f..%.1f" % (a.get_actor_label(), p.y - f.y, p.y + f.y, p.z - f.z, p.z + f.z))


def do_view():
    opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    red, blue = (int(v) for v in opt.get("score", "3,12").split(","))
    only = opt.get("only", "").split(",") if opt.get("only") else None
    sub, world = west.load()
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.IslandAtmosphereController):
            a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
    for a in sub.get_all_level_actors():
        if isinstance(a, unreal.SkyLight):
            a.light_component.recapture_sky()
    board = unreal.FootballScoreboard.spawn_for_pitch_picture(world, red, blue)
    at, yaw = board.get_actor_location(), board.get_actor_rotation().yaw
    log("scoreboard at %s yaw %.1f" % ([round(v, 1) for v in at.to_tuple()], yaw))
    cap = sub.spawn_actor_from_class(unreal.SceneCapture2D, V(0, 0, 0))
    c, RL = cap.capture_component2d, unreal.RenderingLibrary
    c.capture_source, c.capture_every_frame, c.capture_on_movement = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR, False, False
    c.set_editor_property("always_persist_rendering_state", True)
    c.texture_target = RL.create_render_target2d(world, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    fill = sub.spawn_actor_from_class(unreal.PointLight, V(0, 0, 0)).point_light_component        # opens up the shaded sides, as the sky does in the game
    fill.set_mobility(unreal.ComponentMobility.MOVABLE)
    fill.set_attenuation_radius(1600)
    fill.set_cast_shadows(False)
    T, half, goals, _ = pitch(sub)
    goals.sort(key=lambda a: a.get_actor_location().y)
    EYE = 165.0
    (s, n), mid = [g.get_actor_location() for g in goals], T.translation
    shots = {
        "goal_south_front": (V(s.x - 150, s.y + 560, s.z + EYE), V(s.x, s.y, s.z + 105), 80),
        "goal_south_side": (V(s.x + 420, s.y - 60, s.z + EYE), V(s.x, s.y - 85, s.z + 100), 80),
        "goal_south_gap": (V(s.x + 330, s.y - 128, s.z + 190), V(s.x - 200, s.y - 128, s.z + 60), 75),
        "goal_north_front": (V(n.x + 150, n.y - 560, n.z + EYE), V(n.x, n.y, n.z + 105), 80),
        "goal_north_side": (V(n.x - 420, n.y + 60, n.z + EYE), V(n.x, n.y + 50, n.z + 100), 80),
        "board_near": (V(at.x - 420, at.y - 120, at.z + EYE), V(at.x, at.y, at.z + 165), 75),
        "board_back": (V(at.x + 520, at.y + 260, at.z + EYE), V(at.x, at.y, at.z + 140), 75),
        "board_from_south_goal": (V(s.x, s.y + 60, s.z + EYE), V(at.x, at.y, at.z + 180), 90),
        "board_from_north_goal": (V(n.x, n.y - 60, n.z + EYE), V(at.x, at.y, at.z + 180), 90),
        "overview": (V(mid.x, mid.y - 1, mid.z + 2700), V(mid.x, mid.y, mid.z), 75),
        "overview_low": (V(mid.x - 850, mid.y - 1500, mid.z + 620), V(mid.x + 350, mid.y + 250, mid.z), 90),
    }
    for name, (eye, to, fov) in shots.items():
        if only and name not in only:
            continue
        c.fov_angle = fov
        fill.set_intensity(0.0 if "overview" in name else float(opt.get("fill", "14")))
        fill.get_owner().set_actor_location(eye + V(0, 0, 60), False, False)
        cap.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, to), False, False)
        for _ in range(8):
            c.capture_scene()
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            c.capture_scene()
        RL.export_render_target(world, c.texture_target, opt["out"], name + ".png")
    log("pictures in %s" % opt["out"])


if __name__ == "__main__":
    {"import": do_import, "map": lambda: move("goals", GOAL_LINE), "flags": lambda: move("flags", GOAL_LINE - 3.0), "check": do_check,
     "view": do_view}[next(a for a in sys.argv[1:] if a in ("import", "map", "flags", "check", "view"))]()
