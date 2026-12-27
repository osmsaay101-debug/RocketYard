# G-235 - the living fish in the hands stays where it is held, on the holder's own screen and on the other one (host and guest).
#   1 both take a fish with [E]; for four seconds nobody sees it change its parent or leave its place
#   2 two slaps each: it is thrown aside, never further than a hand's breadth away, and one whole fish is left
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g235_fish_in_hands.py
import os, sys, time, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
WHO = ("host", "guest")
S = {"fish": {}, "next": 0.0, "seen": {}, "end": 0.0, "clicks": 0}


def server_pawn(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def every(seconds):
    if time.time() < S["next"]:
        return False
    S["next"] = time.time() + seconds
    return True


def s_places():
    s = T.actors(0, unreal.FishScale)[0]
    S["front"], S["right"], S["at"] = s.get_actor_right_vector(), s.get_actor_forward_vector(), s.get_actor_location()
    for k in (0, 1):
        L.move_later(server_pawn(k), S["at"] + S["front"] * 105 + S["right"] * (-60 + 120 * k) + V(0, 0, 97), 0.0)


def s_fish():
    for k in (0, 1):
        S["fish"][k] = L.spawn_live_fish_for_test(server_pawn(k), S["at"] + S["front"] * 215 + S["right"] * (-90 + 180 * k) + V(0, 0, 25))


def taken():
    held = [f.get_catch_state() == unreal.CaughtSeaState.HELD_IN_HAND for f in S["fish"].values()]
    go = not all(held) and every(0.6)
    for k in (0, 1):
        if not held[k]:
            me = T.pawn(k)
            eye = me.get_component_by_class(unreal.CameraComponent).get_world_location()
            T.pc(k).set_control_rotation(M.find_look_at_rotation(eye, S["fish"][k].get_actor_location()))
            if go:
                L.press_use_key(me.get_component_by_class(unreal.COMP_PrisonerInteraction))
    return all(held)


def look(name):
    """What each screen (k) shows of each held fish: its place beside what it hangs on"""
    for k in (0, 1):
        for f in T.actors(k, unreal.CaughtSeaActor):
            who = f.get_editor_property("holding_prisoner")
            if not who or f.get_catch_state() != unreal.CaughtSeaState.HELD_IN_HAND:
                continue
            root = f.get_editor_property("root_component")
            hangs = root.get_attach_parent()
            key = (name, WHO[k], "own" if who == T.pawn(k) else "other")
            S["seen"].setdefault(key, []).append((hangs.get_name() if hangs else "-", V(*root.get_editor_property("relative_location").to_tuple()), f.is_replicating_movement() if hasattr(f, "is_replicating_movement") else None,
                                                  f.get_actor_enable_collision()))


def watch(name, seconds):
    def f():
        S["end"] = S["end"] or time.time() + seconds
        look(name)
        if time.time() < S["end"]:
            return False
        S["end"] = 0.0
        return True
    return f


def c_calm():
    for (name, k, view), all_ in sorted(S["seen"].items()):
        if name != "calm":
            continue
        rows = all_[5:]
        hangs = set(r[0] for r in rows)
        steps = [(b[1] - a[1]).length() for a, b in zip(rows, rows[1:])]
        mid = sum((r[1] for r in rows), V(0, 0, 0)) / max(1, len(rows))
        far = max((r[1] - mid).length() for r in rows)
        T.check("%s's screen, %s fish: always on the same thing" % (k, view), len(rows) > 20 and len(hangs) == 1, "%d frames, %s" % (len(rows), hangs))
        T.check("%s's screen, %s fish: stays in its place" % (k, view), far < (3.0 if view == "own" else 6.0) and max(steps) < 3.0, "at most %.2f cm from the middle, %.2f cm a frame" % (far, max(steps)))
        T.check("%s's screen, %s fish: no collision in the hands" % (k, view), not any(r[3] for r in rows))
    T.check("four views were seen", len([1 for s in S["seen"] if s[0] == "calm"]) == 4, str(list(S["seen"])))


def slap():
    look("slap")
    if any(unreal.SystemLibrary.is_valid(f) for f in S["fish"].values()):
        if every(0.6):
            for k in (0, 1):
                if unreal.SystemLibrary.is_valid(S["fish"][k]):
                    L.press_primary_use_later(T.pawn(k), True)
                    L.press_primary_use_later(T.pawn(k), False)
        return False
    return True


def c_slapped():
    for (name, k, view), rows in sorted(S["seen"].items()):
        if name == "slap":
            mid = sum((r[1] for r in rows), V(0, 0, 0)) / max(1, len(rows))
            far = max((r[1] - mid).length() for r in rows)
            T.check("%s's screen, %s fish: a slap shakes it, no more" % (k, view), far < 22.0 and len(set(r[0] for r in rows)) == 1, "at most %.1f cm" % far)
    for k in (0, 1):
        T.check("%s: a whole fish is left in the hands" % WHO[k], isinstance(T.pawn(k).get_carried_actor(), unreal.CaveOddity))


T.run("g235_fish_in_hands", [(1.5, s_places), (1.5, s_fish), (1.5, lambda: None), ("until", 14.0, taken, "both hold a fish"), (1.0, lambda: T.shot(1, "guest_calm")),
                             ("until", 8.0, watch("calm", 4.0), "watched"), (0.1, c_calm), ("until", 12.0, slap, "both slapped it"), (1.0, c_slapped)])
