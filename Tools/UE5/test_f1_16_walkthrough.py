"""F1-16 check in PIE: does the prisoner stop at the solid props, the bridge cage (railing) and the bridge floor?

Run in the editor:
  set WALK_TAG=after
  UnrealEditor.exe RocketYard.uproject "-ExecCmds=py Tools/UE5/test_f1_16_walkthrough.py" -RenderOffscreen -unattended

The local prisoner pawn is moved with a sweep (its capsule stops at anything that blocks it), so
"stopped short of the centre" means the player cannot walk through.
  - props: Farm_Detailed_Scarecrow, WorkFarm_HayCart_01 from 4 sides; pass when it stops >= PROP_MIN_CM from the centre.
  - bridge floor: dropped from above onto two cage sections; pass when it stays on the bridge, not under it.
  - railing: from the bridge centre line pushed sideways both ways; pass when it stays inside the cage.
  - farm fence: pushed outwards across the east fence line; pass when it stops before the line.
  - trees (F1-18, ChoppableTree): pushed at the trunk collider from 4 sides, pass when it stops short of the trunk axis; then walked past the
    trunk under the leaves, pass when the tree does not stop it.
Writes Saved/CollisionAudit/walk_<stamp>_<tag>/report.txt and a shot from the pawn camera at every stop.
"""
import math
import os
import time
import traceback

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
PIE_WAIT_S = 20.0
PROPS = ("Farm_Detailed_Scarecrow", "WorkFarm_HayCart_01")
PROP_START_CM = 300.0
PROP_MIN_CM = 40.0
BRIDGE_SECTIONS = ("Dorm_BridgeCage_03", "Dorm_BridgeCage_06")
FARM_FENCE = "Farm_Organic_Fence"
TREES = ("Dorm_Nature_Palm_01", "Dorm_Nature_Palm_05", "Dorm_Nature_Tree_01", "Dorm_Nature_Tree_09", "ForestDense_Tree_001")  # F1-18

TAG = os.environ.get("WALK_TAG", "")
STAMP = time.strftime("%Y%m%d_%H%M%S") + ("_" + TAG if TAG else "")
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "CollisionAudit", "walk_" + STAMP).replace("\\", "/")
os.makedirs(OUT, exist_ok=True)

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
G = unreal.GameplayStatics
TRACE = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
LINES = []
RESULTS = []
ST = {"phase": "boot", "t": 0.0}


def log(msg):
    LINES.append(msg)
    unreal.log("F116W " + msg)


def ground_z(world, x, y, top, ignore):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, top), unreal.Vector(x, y, top - 5000.0),
                                                 TRACE, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    t = hit.to_tuple()
    return t[4].z if t[0] else None


def shot(world, pawn, name, target):
    caps = list(G.get_all_actors_with_tag(world, "WalkCapture"))
    cam = pawn.get_component_by_class(unreal.CameraComponent)
    if not caps or not cam:
        return
    c = caps[0]
    eye = cam.get_world_location()
    c.set_actor_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, target), False, True)
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc = c.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("fov_angle", 90.0)
    cc.set_editor_property("hidden_actors", [pawn])
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    for _ in range(3):
        cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + ".png")


def result(name, ok, detail):
    RESULTS.append((name, ok))
    log("%s %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def sweep(pawn, start, end):
    pawn.set_actor_location(start, False, True)
    pawn.set_actor_location(end, True, True)
    return pawn.get_actor_location()


def test_props(world, pawn, by_label):
    half = 96.0
    for label in PROPS:
        a = by_label.get(label)
        if a is None:
            result(label, False, "actor not found")
            continue
        o, e = a.get_actor_bounds(False)
        for side, dx, dy in (("px", -1, 0), ("nx", 1, 0), ("py", 0, -1), ("ny", 0, 1)):
            sx, sy = o.x + dx * PROP_START_CM, o.y + dy * PROP_START_CM
            gz = ground_z(world, sx, sy, o.z + e.z + 500.0, [pawn, a])
            z = (gz if gz is not None else o.z - e.z) + half + 5.0
            stop = sweep(pawn, unreal.Vector(sx, sy, z), unreal.Vector(o.x, o.y, z))
            dist = math.hypot(stop.x - o.x, stop.y - o.y)
            result("%s_%s" % (label, side), dist >= PROP_MIN_CM, "stopped %.0f cm from the centre" % dist)
            shot(world, pawn, "%s_%s" % (label, side), unreal.Vector(o.x, o.y, z - 30.0))


def test_bridge(world, pawn, by_label):
    for label in BRIDGE_SECTIONS:
        a = by_label.get(label)
        if a is None:
            result(label, False, "actor not found")
            continue
        o, e = a.get_actor_bounds(False)
        bottom = o.z - e.z
        # the deck: first hit straight down from the middle of the cage (above it is the roof)
        deck = ground_z(world, o.x, o.y, o.z, [pawn])
        if deck is None or deck < bottom - 50.0:
            result("%s_floor" % label, False, "no deck found under the cage centre (hit %s)" % deck)
            continue
        start_z = deck + 200.0
        stop = sweep(pawn, unreal.Vector(o.x, o.y, start_z), unreal.Vector(o.x, o.y, bottom - 1500.0))
        result("%s_floor" % label, stop.z > deck, "dropped from %.0f, rests at %.0f (deck %.0f, cage bottom %.0f)" % (start_z, stop.z, deck, bottom))
        floor = stop
        for side, dy in (("left", 1), ("right", -1)):
            start = unreal.Vector(o.x, o.y, floor.z + 5.0)
            stop = sweep(pawn, start, unreal.Vector(o.x, o.y + dy * (e.y + 400.0), floor.z + 5.0))
            off = abs(stop.y - o.y)
            result("%s_railing_%s" % (label, side), off < e.y, "pushed sideways, stopped %.0f cm off the centre line (cage half width %.0f)" % (off, e.y))
            shot(world, pawn, "%s_railing_%s" % (label, side), unreal.Vector(o.x, o.y + dy * (e.y + 400.0), floor.z + 40.0))


def test_fence(world, pawn, by_label):
    a = by_label.get(FARM_FENCE)
    if a is None:
        result(FARM_FENCE, False, "actor not found")
        return
    o, e = a.get_actor_bounds(False)
    line_x = o.x + e.x
    sx = line_x - 250.0
    gz = ground_z(world, sx, o.y, o.z + e.z + 500.0, [pawn])
    z = (gz if gz is not None else o.z) + 101.0
    stop = sweep(pawn, unreal.Vector(sx, o.y, z), unreal.Vector(line_x + 300.0, o.y, z))
    result("%s_east" % FARM_FENCE, stop.x < line_x, "pushed outwards, stopped at x %.0f (fence line x %.0f)" % (stop.x, line_x))
    shot(world, pawn, "%s_east" % FARM_FENCE, unreal.Vector(line_x + 300.0, o.y, z))


def trunk_axis(a):
    """Centre and radius of the tree's trunk collider. ChoppableTree blocks with a capsule (TrunkCollider); its TreeMesh
    has no collision, so the leaves never make an invisible wall."""
    for c in a.get_components_by_class(unreal.CapsuleComponent):
        if str(c.get_collision_enabled()).find("NO_COLLISION") < 0:
            return c.get_world_location(), c.get_scaled_capsule_radius()
    return None, 0.0


def test_trees(world, pawn, by_label):
    half = 96.0
    for label in TREES:
        a = by_label.get(label)
        if a is None:
            result(label, False, "actor not found")
            continue
        axis, r = trunk_axis(a)
        if axis is None:
            result(label, False, "no blocking trunk capsule")
            continue
        for side, dx, dy in (("px", -1, 0), ("nx", 1, 0), ("py", 0, -1), ("ny", 0, 1)):
            sx, sy = axis.x + dx * 300.0, axis.y + dy * 300.0
            gz = ground_z(world, sx, sy, axis.z + 1500.0, [pawn, a])
            z = (gz if gz is not None else axis.z) + half + 5.0
            stop = sweep(pawn, unreal.Vector(sx, sy, z), unreal.Vector(axis.x, axis.y, z))
            dist = math.hypot(stop.x - axis.x, stop.y - axis.y)
            result("%s_trunk_%s" % (label, side), dist >= r, "stopped %.0f cm from the trunk axis (trunk radius %.0f)" % (dist, r))
        shot(world, pawn, "%s_trunk" % label, unreal.Vector(axis.x, axis.y, z))
        # walk past the trunk, 150 cm beside it: only the leaves are above, nothing of this tree should stop the player
        off = r + 150.0
        gz = ground_z(world, axis.x - 400.0, axis.y + off, axis.z + 1500.0, [pawn, a])
        z = (gz if gz is not None else axis.z) + half + 25.0
        start = unreal.Vector(axis.x - 400.0, axis.y + off, z)
        end = unreal.Vector(axis.x + 400.0, axis.y + off, z)
        pawn.set_actor_location(start, False, True)
        ret = pawn.set_actor_location(end, True, True)
        hit = ret[1] if isinstance(ret, tuple) and len(ret) > 1 else ret
        hit_actor = hit.to_tuple()[9] if hit is not None and hasattr(hit, "to_tuple") else None
        result("%s_under_leaves" % label, hit_actor != a,
               "walked past the trunk at %.0f cm, %s" % (off, "stopped by " + hit_actor.get_actor_label() if hit_actor else "nothing in the way"))


def finish():
    passed = sum(1 for _n, ok in RESULTS if ok)
    LINES.append("RESULT %s (%d/%d)" % ("PASS" if RESULTS and passed == len(RESULTS) else "FAIL", passed, len(RESULTS)))
    with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")
    unreal.log("F116W " + LINES[-1] + " -> " + OUT)


def tick(dt):
    try:
        ST["t"] += dt
        if ST["phase"] == "boot" and ST["t"] > 6.0:
            les.editor_request_begin_play()
            ST["phase"], ST["t"] = "pie", 0.0
        elif ST["phase"] == "pie" and ST["t"] > PIE_WAIT_S - 8.0 and not ST.get("noon"):
            ST["noon"] = True
            for w in unreal.EditorLevelLibrary.get_pie_worlds(False):
                for a in G.get_all_actors_of_class(w, unreal.Actor):
                    if a.get_class().get_name().startswith("IslandAtmosphereController"):
                        a.set_editor_property("preview_preset", unreal.IslandAtmospherePreset.DAY_NOON)
        elif ST["phase"] == "pie" and ST["t"] > PIE_WAIT_S:
            ws = list(unreal.EditorLevelLibrary.get_pie_worlds(False))
            pawn = G.get_player_pawn(ws[0], 0) if ws else None
            if not pawn:
                log("PIE or pawn missing")
            else:
                w = ws[0]
                by_label = {a.get_actor_label(): a for a in G.get_all_actors_of_class(w, unreal.Actor)}
                test_props(w, pawn, by_label)
                test_bridge(w, pawn, by_label)
                test_fence(w, pawn, by_label)
                test_trees(w, pawn, by_label)
            ST["phase"] = "done"
        elif ST["phase"] == "done":
            ST["phase"] = "quit"
            finish()
            unreal.unregister_slate_post_tick_callback(HANDLE)
            unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        log("ERROR " + traceback.format_exc().replace("\n", " | ")[-600:])
        RESULTS.append(("exception", False))
        ST["phase"] = "done"


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 5000))
cap.tags = [unreal.Name("WalkCapture")]
cap.capture_component2d.set_editor_property("capture_every_frame", False)
cap.capture_component2d.set_editor_property("capture_on_movement", False)
if cap.root_component:
    cap.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
HANDLE = unreal.register_slate_post_tick_callback(tick)
