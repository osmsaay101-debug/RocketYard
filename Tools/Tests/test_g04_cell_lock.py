# Rocket Yard - G-04: the solitary cell lock. 2 player PIE (listen server + 1 client).
# - Door open (nobody inside): the lock box has no collision, nobody sees a prompt, E does nothing (no window, no message).
# - Client locked up: the lock box is back; only the prisoner inside sees "[E] Hücre Kilidini Kurcala" and can pick
#   the lock (G-120: cut open on the door, in his own view). The host outside sees no prompt and gets nothing.
# - The 60 s sentence runs out while the client picks the lock: the door opens, the lock session ends at once and
#   his view comes back.
# - Host locked up: the client outside sends lock pick input over the network (as a cheating client could), both the old
#   screen RPC and the tactile press: the door stays locked. The host picks the lock from inside: a push without tension
#   is a force and sets nothing, letting go too early sets nothing, then the test player sets all five pins: the door opens.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}

# G-286: every prisoner has a cell of his own: the places, from the hinge of the door this part of the test is about (S["cell"])
DOOR_SHUT, DOOR_OPEN, OUTSIDE, INSIDE = V(0, -68, 110), V(0, 68, 110), V(135, -68, 94), V(-150, -18, 90)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def cell(k):
    found = T.actors(k, unreal.SolitaryCell)
    if "cell" not in S:
        return found[0] if found else None
    return min(found, key=lambda c: (c.get_actor_location() - S["cell"]).length())


def lock_up(k):
    """k is caught; from now on this is about his cell: the one whose inside he stands in"""
    unreal.RYTestLibrary.lock_up_for_test(spawn(k), 0)
    at = spawn(k).get_actor_location()
    S["cell"] = min(T.actors(0, unreal.SolitaryCell), key=lambda c: (c.get_actor_transform().transform_location(INSIDE) - at).length()).get_actor_location()
    T.log("the cell of %s: %s" % (T.side(k), S["cell"]))


def box_on(k):
    boxes = [b for b in cell(k).get_components_by_class(unreal.BoxComponent) if b.get_name() == "InteractBox"]
    return bool(boxes) and T.ename(boxes[0].get_collision_enabled()) != "NO_COLLISION"


def in_cell(k):
    return spawn(k).get_editor_property("stash_component").get_editor_property("is_in_solitary_cell")


def window(k):
    w = T.world(k)
    for x in unreal.ObjectIterator(unreal.WBP_PrisonMiniGame):
        try:
            if x.get_world() == w and x.is_in_viewport():
                return x
        except Exception:
            pass
    return None


def prompt(k):
    return (T.text(k, "Txt_InteractPrompt") or "") if T.shown(k, "InteractCard_Ov") else ""


def notice_texts(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    for border in (stack.get_all_children() if stack else []):
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


def stand(k, at, look):
    """Puts prisoner k at `at` (server, replicated) and turns its own camera towards `look`."""
    place = cell(0).get_actor_transform()
    at, look = place.transform_location(at), place.transform_location(look)
    spawn(k).set_actor_location(at, False, True)
    rot = unreal.MathLibrary.find_look_at_rotation(at + V(0, 0, 64), look)
    spc(k).set_control_rotation(rot)
    T.pc(k).set_control_rotation(rot)


def interact(k):
    later(cell(0), "Interact %s" % spc(k).get_path_name())


def pick(k, value=1):
    unreal.RYTestLibrary.send_mini_game_input_later(T.pc(k), cell(k), value)


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def in_lock(k):
    t = tactile(k)
    return bool(t) and t.get_active_station() == cell(k)


def at_lock(k):
    """k's own copy of the lock is up (step outcome grade)"""
    t = tactile(k)
    return bool(t) and bool(str(t.debug_local_task_state()))


def hand(what, a=0, b=0):
    """The host's hand: 1 tension on/off, 2 push pin a, 3 let go (RYLockPick::EInput)"""
    tactile(0).debug_local_task_input(what, a, b)


def push(hold, tension):
    """The host pushes the middle pin for a moment, with or without tension"""
    return [(0.5, lambda: hand(1, 1 if tension else 0)), (0.5, lambda: hand(2, 2)), (hold, lambda: hand(3))]


# ------------------------------------------------------------------ steps

def s_start():
    T.check("the solitary cell is in the map on both machines", cell(0) is not None and cell(1) is not None)
    T.log("cell at %s" % cell(0).get_actor_location())
    stand(1, OUTSIDE, DOOR_OPEN)


def c_open_door():
    T.check("door open: the lock box has no collision (server and client)", not box_on(0) and not box_on(1),
            "server %s client %s" % (box_on(0), box_on(1)))
    T.check("door open: the client looking at the door sees no prompt", "HÜCRE" not in prompt(1).upper(), repr(prompt(1)))
    interact(1)


def c_open_door_e():
    T.check("door open: E opens no screen", window(1) is None)
    T.check("door open: E gives no message", not any("açı" in t.lower() or "hücre" in t.lower() for t in notice_texts(1)),
            repr(notice_texts(1)))


def s_lock_client():
    lock_up(1)


def s_aim_locked():
    stand(1, INSIDE, DOOR_SHUT)
    stand(0, OUTSIDE, DOOR_SHUT)


def look_hit(k):
    """What prisoner k's own HUD trace hits (the same 250 cm line from the camera)."""
    loc, rot = T.pc(k).get_player_view_point()
    end = loc + rot.get_forward_vector() * 250.0
    hit = unreal.SystemLibrary.line_trace_single(T.world(k), loc, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False,
                                                 [T.pawn(k)], unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return "nothing (eye %s)" % loc
    t = hit.to_tuple()
    return "%s / %s at %.0f cm (eye %s)" % (t[9].get_name() if t[9] else None, t[10].get_name() if t[10] else None, t[3], loc)


def c_locked():
    T.log("client looks at: " + look_hit(1))
    T.log("host looks at: " + look_hit(0))
    T.check("client is in the cell", in_cell(1))
    T.check("door locked: the lock box is back (server and client)", box_on(0) and box_on(1))
    T.check("the prisoner inside sees the lock prompt", "KILIDINI" in prompt(1).upper().replace("İ", "I"), repr(prompt(1)))
    T.check("the host outside sees no prompt", "HÜCRE" not in prompt(0).upper(), repr(prompt(0)))
    interact(0)
    interact(1)


def c_screens():
    T.check("the host outside gets no lock and no screen", window(0) is None and not in_lock(0))
    T.check("the host outside sees no open lock", not at_lock(0))
    T.check("the prisoner inside is at the lock (tactile session, server and client)",
            in_lock(1) and tactile(1) and cell(0) and spawn(1).get_tactile_component().get_active_station() == cell(0))
    T.check("the lock is open in the client's view, no screen", at_lock(1) and window(1) is None)


def c_after_time_up():
    T.check("sentence over: client is out of the cell", not in_cell(1))
    T.check("sentence over: the client's view is back", not at_lock(1))
    T.check("sentence over: the lock box is gone again (server and client)", not box_on(0) and not box_on(1))
    T.check("sentence over: the client sees no prompt", "HÜCRE" not in prompt(1).upper(), repr(prompt(1)))
    interact(1)


def c_after_time_up_e():
    T.check("sentence over: E opens no screen and no lock again", window(1) is None and not in_lock(1))


def s_lock_host():
    lock_up(0)


def s_aim_host():
    stand(0, INSIDE, DOOR_SHUT)
    stand(1, OUTSIDE, DOOR_SHUT)


def s_cheat():
    T.check("host is in the cell", in_cell(0))
    pick(1)
    later(tactile(1), "Debug_LocalInput 2", 0.0)
    later(tactile(1), "Debug_LocalInput 0", 0.1)
    later(tactile(1), "Debug_LocalInput 1", 0.2)


def c_cheat_failed():
    T.check("input from the client outside does not open the lock", in_cell(0) and box_on(0))
    interact(0)


def c_host_picks():
    T.check("the host inside is at the lock, open in his view", in_lock(0) and at_lock(0) and window(0) is None)
    S["clicks"] = cell(0).get_editor_property("pin_click_sounds_played")
    S["heard"] = cell(1).get_editor_property("pin_click_sounds_played")
    S["strikes"] = cell(0).get_editor_property("pin_strikes")


def set_pins():
    """Pins set so far on the server's copy (its grade is only written at the end: the clicks count them)"""
    return cell(1).get_editor_property("pin_click_sounds_played") - S["heard"]


def c_no_tension():
    n = cell(0).get_editor_property("pin_strikes") - S["strikes"]
    T.check("a push without tension sets no pin and is a force", set_pins() == 0 and n == 1, "forces %d, pins %d" % (n, set_pins()))


def c_too_early():
    n = cell(0).get_editor_property("pin_strikes") - S["strikes"]
    T.check("letting go before the line sets no pin and is no force", set_pins() == 0 and n == 1, "forces %d, pins %d" % (n, set_pins()))
    tactile(0).debug_set_task_bot(True)


def c_host_out():
    T.check("the host picked the lock: the door opened", not in_cell(0) and not box_on(0))
    T.check("the client outside hears the pins (>= 4 of 5: two clicks may come in one update)", set_pins() >= 4, "+%d" % set_pins())
    T.check("the host's own lock made the clicks: none doubled", cell(0).get_editor_property("pin_click_sounds_played") == S["clicks"])
    T.check("the host's lock session ended with the door", not in_lock(0))


steps = [
    (3.0, s_start), (1.5, c_open_door), (1.0, c_open_door_e),
    (0.3, s_lock_client), (0.6, s_aim_locked), (1.0, c_locked), (1.0, c_screens),
    # the sentence is 60 s from the lock up
    ("until", 70.0, lambda: not box_on(0), "server opened the door"),
    ("until", 0.6, lambda: not in_lock(1), "client lock session closed"),
    (0.0, lambda: T.check("sentence over: the client's lock session closed at once (<0.4 s)",
                          (T.waited("client lock session closed") or 9.0) < 0.4,
                          "%.2f s" % (T.waited("client lock session closed") or -1))),
    ("until", 2.0, lambda: not at_lock(1), "the client's view is back"),
    (1.0, c_after_time_up), (1.0, c_after_time_up_e),
    (0.3, s_lock_host), (0.6, s_aim_host), (1.0, s_cheat), (0.35, lambda: pick(1)), (0.35, lambda: pick(1)),
    (1.0, c_cheat_failed), (1.0, c_host_picks), (0.2, lambda: T.shot(0, "host_holds_lock")),
    (0.3, lambda: pick(0)), (0.5, lambda: T.check("the old screen input sets no pin", set_pins() == 0 and in_cell(0))),
] + push(0.5, False) + [(0.6, c_no_tension)] + push(0.05, True) + [
    (0.6, c_too_early), ("until", 20.0, lambda: not in_cell(0), "the host's lock opened"), (0.8, c_host_out),
    (0.5, lambda: T.shot(0, "host_picked")),
]
T.run("g04_cell_lock", steps)
