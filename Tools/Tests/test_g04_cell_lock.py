# Rocket Yard - G-04: the solitary cell lock. 2 player PIE (listen server + 1 client).
# - Door open (nobody inside): the lock box has no collision, nobody sees a prompt, E does nothing (no window, no message).
# - Client locked up: the lock box is back; only the prisoner inside sees "[E] Hucre Kilidini Kurcala" and can open the
#   lock in hand (G-15: the lock, pick and tension wrench in first person; no 2D screen). The host outside sees no
#   prompt and gets nothing.
# - The 60 s sentence runs out while the client holds the lock: the door opens and the lock session closes at once.
# - Host locked up: the client outside sends lock pick input over the network (as a cheating client could), both the old
#   screen RPC and the tactile press: the door stays locked. The host picks the lock from inside (tension held, the pick
#   turned to each pin's hidden angle, which only the server knows): the door opens.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}

HINGE = V(12000, -16472, 446)
DOOR_SHUT = V(12000, -16540, 556)    # the lock box with the door shut
DOOR_OPEN = V(11932, -16472, 556)    # the lock box with the door folded back
OUTSIDE = V(12135, -16540, 540)
INSIDE = V(11850, -16590, 536)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def cell(k):
    found = T.actors(k, unreal.SolitaryCell)
    return found[0] if found else None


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


def tpick(k):
    """Prisoner k turns the pick to the next pin's angle (asked from the server, test only) and pushes it, tension held."""
    yaw = cell(0).debug_get_pin_target_yaw(spc(k))
    for pc in (T.pc(k), spc(k)):
        r = pc.get_control_rotation()
        r.yaw = yaw
        pc.set_control_rotation(r)
    later(tactile(k), "Debug_LocalInput 2", 0.0)
    later(tactile(k), "Debug_LocalInput 0", 0.1)
    later(tactile(k), "Debug_LocalInput 1", 0.2)


# ------------------------------------------------------------------ steps

def s_start():
    T.check("the solitary cell is in the map on both machines", cell(0) is not None and cell(1) is not None)
    T.log("cell at %s" % cell(0).get_actor_location())
    stand(1, OUTSIDE, DOOR_OPEN)


def c_open_door():
    T.check("door open: the lock box has no collision (server and client)", not box_on(0) and not box_on(1),
            "server %s client %s" % (box_on(0), box_on(1)))
    T.check("door open: the client looking at the door sees no prompt", "HUCRE" not in prompt(1).upper(), repr(prompt(1)))
    interact(1)


def c_open_door_e():
    T.check("door open: E opens no screen", window(1) is None)
    T.check("door open: E gives no message", not any("acik" in t.lower() or "hucre" in t.lower() for t in notice_texts(1)),
            repr(notice_texts(1)))


def s_lock_client():
    later(T.gm(), "SendToSolitary %s" % spawn(1).get_path_name())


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
    T.check("the prisoner inside sees the lock prompt", "KILIDINI" in prompt(1).upper(), repr(prompt(1)))
    T.check("the host outside sees no prompt", "HUCRE" not in prompt(0).upper(), repr(prompt(0)))
    interact(0)
    interact(1)


def c_screens():
    T.check("the host outside gets no lock and no screen", window(0) is None and not in_lock(0))
    T.check("the prisoner inside holds the lock (tactile session, server and client)",
            in_lock(1) and tactile(1) and cell(0) and spawn(1).get_tactile_component().get_active_station() == cell(0))
    T.check("no 2D lock pick screen opens any more", window(1) is None)




def c_after_time_up():
    T.check("sentence over: client is out of the cell", not in_cell(1))
    T.check("sentence over: the lock box is gone again (server and client)", not box_on(0) and not box_on(1))
    T.check("sentence over: the client sees no prompt", "HUCRE" not in prompt(1).upper(), repr(prompt(1)))
    interact(1)


def c_after_time_up_e():
    T.check("sentence over: E opens no screen and no lock again", window(1) is None and not in_lock(1))


def s_lock_host():
    later(T.gm(), "SendToSolitary %s" % spawn(0).get_path_name())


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
    T.check("the host inside holds the lock", in_lock(0) and window(0) is None)
    S["clicks"] = cell(0).get_editor_property("pin_click_sounds_played")
    S["broken"] = cell(0).get_editor_property("picks_broken")


def s_wrong_angle():
    """A push 30 degrees off the pin: a strike, no pin set."""
    yaw = cell(0).debug_get_pin_target_yaw(spc(0)) + 30.0
    r = T.pc(0).get_control_rotation()
    r.yaw = yaw
    T.pc(0).set_control_rotation(r)
    later(tactile(0), "Debug_LocalInput 2", 0.0)
    later(tactile(0), "Debug_LocalInput 0", 0.1)
    later(tactile(0), "Debug_LocalInput 1", 0.2)


def c_wrong_angle():
    T.check("a push at the wrong angle sets no pin and is a strike", cell(0).get_editor_property("pin_click_sounds_played") == S["clicks"]
            and cell(0).get_editor_property("pin_strikes") >= 1, "strikes %d" % cell(0).get_editor_property("pin_strikes"))


def c_no_tension():
    T.check("without tension (RMB released) the right angle sets no pin", cell(0).get_editor_property("pin_click_sounds_played") == S["clicks"])


def s_no_tension():
    later(tactile(0), "Debug_LocalInput 3", 0.0)
    yaw = cell(0).debug_get_pin_target_yaw(spc(0))
    r = T.pc(0).get_control_rotation()
    r.yaw = yaw
    T.pc(0).set_control_rotation(r)
    later(tactile(0), "Debug_LocalInput 0", 0.1)
    later(tactile(0), "Debug_LocalInput 1", 0.2)


def c_host_out():
    T.check("the host picked the lock: the door opened", not in_cell(0) and not box_on(0))
    T.check("the pins the server accepted: 3 clicks", cell(0).get_editor_property("pin_click_sounds_played") - S["clicks"] == 3,
            "+%d" % (cell(0).get_editor_property("pin_click_sounds_played") - S["clicks"]))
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
    (1.0, c_after_time_up), (1.0, c_after_time_up_e),
    (0.3, s_lock_host), (0.6, s_aim_host), (1.0, s_cheat), (0.35, lambda: pick(1)), (0.35, lambda: pick(1)),
    (1.0, c_cheat_failed), (1.0, c_host_picks), (0.2, lambda: T.shot(0, "host_holds_lock")),
    (0.3, lambda: pick(0)), (0.5, lambda: T.check("the old screen input no longer sets a pin for a tactile attempt",
                                                  cell(0).get_editor_property("pin_click_sounds_played") == S["clicks"])),
    (0.2, s_wrong_angle), (0.6, c_wrong_angle), (0.1, s_no_tension), (0.6, c_no_tension),
    (0.2, lambda: tpick(0)), (0.5, lambda: tpick(0)), (0.5, lambda: tpick(0)), (0.8, c_host_out),
    (0.5, lambda: T.shot(0, "host_picked")),
]
T.run("g04_cell_lock", steps)
