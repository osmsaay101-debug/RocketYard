# Rocket Yard - G-04: the solitary cell lock. 2 player PIE (listen server + 1 client).
# - Door open (nobody inside): the lock box has no collision, nobody sees a prompt, E does nothing (no window, no message).
# - Client locked up: the lock box is back; only the prisoner inside sees "[E] Hucre Kilidini Kurcala" and can open the
#   lock pick screen. The host outside sees no prompt and gets no screen.
# - The 60 s sentence runs out while the client has the lock pick screen open: the door opens and the screen closes at once.
# - Host locked up: the client outside sends lock pick input over the network (as a cheating client could): the door
#   stays locked. The host picks the lock from inside: the door opens.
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
    T.check("the host outside gets no lock pick screen", window(0) is None)
    T.check("the prisoner inside gets the lock pick screen", window(1) is not None)


def s_mark_open():
    S["opened_at"] = G.get_time_seconds(T.world(0))


def c_after_time_up():
    T.check("sentence over: client is out of the cell", not in_cell(1))
    T.check("sentence over: the lock box is gone again (server and client)", not box_on(0) and not box_on(1))
    T.check("sentence over: the client sees no prompt", "HUCRE" not in prompt(1).upper(), repr(prompt(1)))
    interact(1)


def c_after_time_up_e():
    T.check("sentence over: E opens no screen again", window(1) is None)


def s_lock_host():
    later(T.gm(), "SendToSolitary %s" % spawn(0).get_path_name())


def s_aim_host():
    stand(0, INSIDE, DOOR_SHUT)
    stand(1, OUTSIDE, DOOR_SHUT)


def s_cheat():
    T.check("host is in the cell", in_cell(0))
    pick(1)


def c_cheat_failed():
    T.check("input from the client outside does not open the lock", in_cell(0) and box_on(0))
    interact(0)


def c_host_picks():
    T.check("the host inside gets the lock pick screen", window(0) is not None)


def c_host_out():
    T.check("the host picked the lock: the door opened", not in_cell(0) and not box_on(0))
    T.check("the host's screen stays a moment to show the result", window(0) is not None)


steps = [
    (3.0, s_start), (1.5, c_open_door), (1.0, c_open_door_e),
    (0.3, s_lock_client), (0.6, s_aim_locked), (1.0, c_locked), (1.0, c_screens),
    # the sentence is 60 s from the lock up
    ("until", 70.0, lambda: not box_on(0), "server opened the door"), (0.0, s_mark_open),
    ("until", 0.5, lambda: window(1) is None, "client lock pick screen closed"),
    (0.0, lambda: T.check("sentence over: the client's screen closed at once (<0.3 s)",
                          (T.waited("client lock pick screen closed") or 9.0) < 0.3,
                          "%.2f s" % (T.waited("client lock pick screen closed") or -1))),
    (1.0, c_after_time_up), (1.0, c_after_time_up_e),
    (0.3, s_lock_host), (0.6, s_aim_host), (1.0, s_cheat), (0.35, lambda: pick(1)), (0.35, lambda: pick(1)),
    (1.0, c_cheat_failed), (1.0, c_host_picks),
    (0.35, lambda: pick(0)), (0.35, lambda: pick(0)), (0.35, lambda: pick(0)), (0.4, c_host_out),
    (0.5, lambda: T.shot(0, "host_picked")),
]
T.run("g04_cell_lock", steps)
