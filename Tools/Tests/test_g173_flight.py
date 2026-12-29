# G-173 - the rocket's flight and the end screen, one passenger and one who stays.
#   RY_G173_FLIES=1 (as it is): the client flies and the host watches from the island; =0 the other way round. Screenshots show the host's
#   window, the client's view is a scene capture.
#   Both machines show the same height at the same time, never lower than before; the passenger stays in his chair all the way; the end
#   screen opens on both only when the rocket is gone and has a line for each of the two, with a log picked up before the launch.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

FLIES = int(os.environ.get("RY_G173_FLIES", "1") or 1)
STAYS = 1 - FLIES
S = {"height": ([], []), "seconds": ([], []), "off": [0.0, 0.0], "early": False}
later = unreal.RYTestLibrary.call_later


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def server_pc(k):
    """The server's controller of the player of world k"""
    return T.pc(0) if k == 0 else [p for p in T.actors(0, unreal.PC_PrisonerController) if p != T.pc(0)][0]


def flier(k):
    """The passenger as world k sees him (None: too far away for that client)"""
    if k == FLIES:
        return T.pawn(k)
    name = server_pc(FLIES).get_controlled_pawn().player_state.get_player_name()
    found = [p for p in T.actors(k, unreal.CH_Prisoner) if p.player_state and p.player_state.get_player_name() == name]
    return found[0] if found else None


def screen(k):
    w = T.pc(k).get_top_window()
    return w if w and isinstance(w, unreal.WBP_MatchEndBase) else None


def view(k):
    found = T.actors(k, unreal.RocketFlightView)
    return found[0] if found else None


def stats(k, who):
    name = server_pc(who).player_state.get_player_name()
    for ps in T.actors(k, unreal.PS_Prisoner):
        if ps.get_player_name() == name:
            return ps.get_editor_property("stats")
    return None


def s_setup():
    later(T.pc(0), "Server_AdminAction CompleteRocket", 0.0)
    pawn = server_pc(FLIES).get_controlled_pawn()
    S["log"] = unreal.RYTestLibrary.spawn_actor_for_test(pawn, unreal.FallenLogPickup, pawn.get_actor_location() + unreal.Vector(0, 0, 40), unreal.Rotator(0, 0, 0))
    if S["log"]:
        later(S["log"], "Interact %s" % server_pc(FLIES).get_path_name(), 0.6)


def s_board():
    wood = stats(0, FLIES).get_editor_property("wood")
    T.check("the log he picked up is counted (%d wood), on the client too (%d)" % (wood, stats(1, FLIES).get_editor_property("wood")), wood > 0 and stats(1, FLIES).get_editor_property("wood") == wood)
    chair = T.actors(0, unreal.RocketChair)[0]
    pawn = server_pc(FLIES).get_controlled_pawn()
    pawn.set_actor_location(chair.get_actor_location() + chair.get_actor_forward_vector() * 90.0 + unreal.Vector(0.0, 0.0, 100.0), False, True)
    later(chair, "Interact %s" % server_pc(FLIES).get_path_name(), 0.6)


def s_launch():
    T.check("one sits in the rocket", len(site(0).get_editor_property("seated_prisoners")) == 1 and server_pc(FLIES).get_controlled_pawn().is_seated())
    S["z"] = [flier(k).get_actor_location().z if flier(k) else None for k in (0, 1)]
    unreal.SystemLibrary.execute_console_command(site(0), "ry.Ending 0")  # G-312: the flight alone, not what becomes of it
    later(site(0), "ExecuteRocketLaunch", 0.0)


def c_second(n):
    line = []
    for k in (0, 1):
        h, t = site(k).get_flight_height(), site(k).get_flight_seconds()
        S["height"][k].append(h)
        S["seconds"][k].append(t)
        body = flier(k)
        off = abs(body.get_actor_location().z - S["z"][k] - h) if body and S["z"][k] is not None and (k == 0 or k == FLIES) else 0.0
        S["off"][k] = max(S["off"][k], off)
        v = view(k)
        line.append("%s %.2f s %.0f m, body off by %.0f cm, %s" % (T.side(k), t, h / 100.0, off, ("%s %s" % ("passenger" if v.is_passenger() else "watcher", "own camera" if v.has_view() else "own eyes")) if v else "no view"))
        if screen(k) and not site(k).is_flight_over():
            S["early"] = True
    T.log("flight %d: %s" % (n, " | ".join(line)))


def see_client(name):
    """What the client's camera sees, with its field of view"""
    cam = T.pc(1).player_camera_manager
    eye, ahead = cam.get_camera_location(), unreal.MathLibrary.get_forward_vector(cam.get_camera_rotation())
    if 1 in T._CAPS:
        T._CAPS[1].capture_component2d.set_editor_property("fov_angle", cam.get_fov_angle())
    T.capture(1, eye, eye + ahead * 1000.0, name)


def c_end():
    for k in (0, 1):
        hs, ts = S["height"][k], S["seconds"][k]
        T.check("%s: never lower than a second before" % T.side(k), all(b >= a for a, b in zip(hs, hs[1:])), "%s m" % [round(h / 100.0) for h in hs])
        w = screen(k)
        T.check("%s: the end screen is open and the rocket is gone (%.0f m)" % (T.side(k), site(k).get_flight_height() / 100.0), bool(w) and site(k).is_flight_over())
        if w:
            rows = [[T.text(k, "Row%d_%s" % (r, c), w) for c in ("Name", "Title", "1", "4")] for r in range(3) if T.shown(k, "Row%d_Card" % r, w)]
            T.check("%s: both players are in the table, the passenger escaped and brought wood" % T.side(k),
                    len(rows) == 2 and rows[0][2] == "KAÇTI" and rows[1][2] == "KALDI" and rows[0][3] != "0" and all(r[1] for r in rows), repr(rows))
            T.check("%s: %s" % (T.side(k), T.text(k, "Txt_ResultTitle", w)), T.text(k, "Txt_ResultTitle", w) == ("ADADAN KAÇTIN!" if k == FLIES else "KAYBETTİNİZ"))
    T.check("the end screen was never open before the end of the flight", not S["early"])
    apart = [abs(a - b) for a, b in zip(*S["seconds"])]
    T.check("server and client fly together (%.2f s apart at most)" % max(apart), max(apart) < 0.35)
    T.check("the passenger stays in his place on his own machine and on the server (off by %.0f and %.0f cm)" % tuple(S["off"]), max(S["off"]) < 60.0)
    T.shot(0, "end_screen")
    for n, wide, high in ((4, 1920, 1080), (8, 1920, 1080), (8, 1440, 1080)):  # the same screen with made-up players
        unreal.RocketYardUIShot.capture_match_end(T.world(0), n, T.CTX["out"], "end_%d_players_%d.png" % (n, wide), wide, high)


SHOTS = {2: "ignition", 5: "liftoff", 8: "climb_low", 14: "climb_middle", 21: "climb_high", 27: "nearly_gone"}
steps = [(3.0, s_setup), (2.0, s_board), (2.0, s_launch)]


def see_pad(n):
    """G-216: the planks of the scaffold are out of the rocket's way"""
    pad = [c for c in site(0).get_components_by_class(unreal.SceneComponent) if c.get_name() == "PadRoot"][0].get_world_transform()
    at = [unreal.MathLibrary.transform_location(pad, unreal.Vector(*p)) for p in ((330, 330, 1150), (0, 0, 420))]
    T.capture(0, at[0], at[1], "pad_%d" % n)


steps.insert(2, (1.9, lambda: see_pad(0)))
for n in range(1, 31):
    steps.append((1.0, lambda n=n: c_second(n)))
    if n in (1, 3, 5, 6):
        steps.append((0.0, lambda n=n: see_pad(n)))
    if n in SHOTS:
        steps.append((0.05, lambda n=n: (T.shot(0, "host_" + SHOTS[n]), see_client("client_" + SHOTS[n]))))
steps += [("until", 6.0, lambda: bool(screen(0)) and bool(screen(1)), "the end screens"), (1.0, c_end), (1.0, lambda: None)]
T.run("g173_flight_%s" % ("client" if FLIES == 1 else "host"), steps)
