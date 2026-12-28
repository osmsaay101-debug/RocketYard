# G-266, G-268 - the guest takes pick and headlamp from the rack in the first hall; who joins late and who opens the save sees the same stones.
# Two runs, one after the other:
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g268_late_save.py                                  (breaks some stones, joins again, writes the save)
#   PIE_EXTRA_ARGS="-RYLoadSave" Tools/Tests/run_pie_test.sh Tools/Tests/test_g268_late_save.py     (opens the island from it)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, M = unreal.Vector, unreal.RYTestLibrary, unreal.MathLibrary
LEFT = 9
S = {"next": 0.0, "loaded": False}


def srv():
    host = T.pawn(0)
    return [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def left(k):
    return T.actors(k, unreal.CaveRubbleBlocker)[0].get_stones_left()


def rack():
    return [a for a in T.actors(0, unreal.ToolStand) if abs(a.get_actor_location().y - 2760) < 60 and abs(a.get_actor_location().x + 2560) < 60]


def has(who, i):
    return who.get_component_by_class(unreal.COMP_PrisonerTools).has_tool(i)


def s_rack():
    S["loaded"] = T.gm().was_loaded_from_save()
    if S["loaded"]:
        T.check("opened from the save: the same stones, host and guest", left(0) == left(1) == LEFT, "%d %d" % (left(0), left(1)))
        return
    at_mouth = [a for a in T.actors(0, unreal.ToolStand) if abs(a.get_actor_location().x + 1800) < 900 and a.get_actor_location().y < 2400 and a.get_actor_location().y > -2000]
    T.check("one rack in the first hall, none at the mouth", len(rack()) == 1 and not at_mouth, "%d %s" % (len(rack()), [str(a.get_actor_location()) for a in at_mouth]))
    T.check("he has neither pick nor headlamp", not has(srv(), 0) and not has(srv(), 3))
    t = rack()[0].get_actor_transform()
    for p in (srv(), T.pawn(1)):
        L.move_later(p, t.transform_location(V(150, 0, 0)) + V(0, 0, 100), 0.0)


def look(at):
    r = M.find_look_at_rotation(srv().get_actor_location() + V(0, 0, 64), at)
    T.pc(1).set_control_rotation(r)
    srv().get_controller().set_control_rotation(r)


def aim_rack():
    if not S["loaded"]:
        look(rack()[0].get_actor_location() + V(0, 0, 130))


def use():
    if not S["loaded"]:
        L.press_use_key(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerInteraction))


def c_rack():
    if S["loaded"]:
        return
    T.check("pick and headlamp from the rack, with one [E]", has(srv(), 0) and has(srv(), 3) and has(T.pawn(1), 0), "pick %s, lamp %s" % (has(srv(), 0), has(srv(), 3)))
    for p in (srv(), T.pawn(1)):
        L.move_later(p, V(-1800, 5150, 330), 0.0)
    L.call_later(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 1", 0.0)


def dig():
    now = unreal.GameplayStatics.get_time_seconds(T.world(0))
    if S["loaded"] or left(0) <= LEFT:
        return True
    if now >= S["next"]:
        S["next"] = now + 1.0
        look(T.actors(0, unreal.CaveRubbleBlocker)[0].get_next_stone_place())
        L.call_later(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerTools), "Server_SwingTool", 0.15)
    return False


def leave():
    if not S["loaded"]:
        T.disconnect_client(1)


def back():
    if not S["loaded"]:
        T.reconnect_client(1)


def c_late():
    if not S["loaded"]:
        T.check("who joins late sees the stones as they are", left(0) == left(1) == LEFT, "%d %d" % (left(0), left(1)))
        T.check("the save was written", T.gm().save_island_now())


T.run("g268_late_save", [
    (3.0, s_rack), (1.2, aim_rack), (0.8, use), (1.2, c_rack), (1.5, lambda: None), ("until", 60, dig, "some stones are broken"),
    (1.0, leave), (2.0, back), ("until", 60, lambda: S["loaded"] or T.client_joined(1), "joined again"), (3.0, c_late), (0.5, lambda: None)], tools=False)
