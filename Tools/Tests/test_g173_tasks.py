# G-173 - all twelve parts of the rocket fitted by the client at the rig: every task of DT_RocketParts is played by the rules' own bot on his
# machine, the server plays the same rules and puts the part on. The host sees the same number of parts.
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

later = unreal.RYTestLibrary.call_later
TABLE = unreal.load_asset("/Game/Data/DT_RocketParts")
PARTS = [str(p) for p in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(TABLE, "PartId")]
TASKS = [str(t).strip('"') for t in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(TABLE, "Task")]
S = {"built": 0, "since": time.time(), "took": {}, "asked": 0.0, "sessions": 0, "shot": 0.0}


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def built(k):
    return site(k).get_editor_property("parts_built")


def server_pc():
    return [p for p in T.actors(0, unreal.PC_PrisonerController) if p != T.pc(0)][0]


def s_setup():
    unreal.GameplayStatics.get_game_state(T.world(0)).set_editor_property("rocket_parts_owned", [unreal.Name(p) for p in PARTS])
    body, rig = server_pc().get_controlled_pawn(), [c for c in site(0).get_components_by_class(unreal.SceneComponent) if c.get_name() == "RigRoot"][0]
    at = rig.get_world_location()
    eye = site(0).debug_pose_task("Rivets", 0, 0.0, 1.78).translation  # where its worker looks from: he stands a step behind it
    away = unreal.Vector(eye.x - at.x, eye.y - at.y, 0.0)
    away = away * (95.0 / away.length())
    body.set_actor_location(unreal.Vector(at.x + away.x, at.y + away.y, at.z + 100.0), False, True)
    T.log("rig at %s, body at %s" % (at, body.get_actor_location()))


def works():
    return bool(str(T.pawn(1).get_tactile_component().debug_local_task_state()))


def go_on():
    """Asks for the next stage when nobody works; true when all of it is built"""
    now, n = time.time(), built(0)
    while S["built"] < n:
        S["took"][S["built"]] = now - S["since"]
        T.log("part %d %s by %s after %.1f s, client sees %d" % (S["built"] + 1, PARTS[S["built"]], TASKS[S["built"]], now - S["since"], built(1)))
        S["built"] += 1
        S["since"], S["shot"] = now, 0.0
    if n >= len(PARTS) or now - S["since"] > 75.0:  # one that nobody can finish: no use in waiting
        return True
    if works():
        T.pawn(1).get_tactile_component().debug_set_task_bot(True)
        if S["shot"] == 0.0 and now - S["since"] > 3.5:
            S["shot"] = now
            cam = T.pc(1).player_camera_manager
            eye = cam.get_camera_location()
            if 1 in T._CAPS:
                T._CAPS[1].capture_component2d.set_editor_property("fov_angle", cam.get_fov_angle())
            T.capture(1, eye, eye + unreal.MathLibrary.get_forward_vector(cam.get_camera_rotation()) * 1000.0, "part_%02d_%s" % (n + 1, TASKS[n]))
    elif now - S["asked"] > 2.0:
        S["asked"] = now
        S["sessions"] += 1
        later(site(0), "Interact %s" % server_pc().get_path_name(), 0.0)
    return False


def c_end():
    T.check("all twelve parts are on, on both machines (%d and %d), %d sessions" % (built(0), built(1), S["sessions"]), built(0) == built(1) == len(PARTS))
    T.check("eleven different tasks were played", len(set(TASKS)) == 11 and len(S["took"]) == len(PARTS), str({TASKS[i]: round(t, 1) for i, t in S["took"].items()}))
    T.check("the rocket is finished on the client too", site(1).is_finished())


T.run("g173_tasks", [(3.0, s_setup), ("until", 420.0, go_on, "all twelve parts"), (1.5, c_end)])
