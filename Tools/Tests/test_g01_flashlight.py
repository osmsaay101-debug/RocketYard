# Rocket Yard - G-01, G-111: the headlamp. 2 player PIE (listen server + 1 client), at night on the shore.
# - Only T switches it, with empty hands and with every tool; the tool stays in the hand.
# - Slot 4 (the key it had besides T) touches neither the lamp nor the tool; taking another tool does not touch the lamp.
# - The client sees the host's beam the same way.
# - Pictures: the host's first-person view and the host seen by the client from the front, for the brightness.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g01_flashlight.py

import unreal, sys, os
sys.path.append(os.path.dirname(__file__))
from ry_pie import *

V = unreal.Vector
SHORE, SHORE_LOOK = V(15350, -14450, 450), V(19500, -14700, 260)
CLIENT_AT = V(15350, -14150, 450)


def tools(k=0, of=0):
    """The tools component of prisoner `of` (0 host, 1 client) as world k sees it."""
    want = pawn(of)
    if k == of:
        return pawn(k).get_editor_property("tools_component")
    num = want.player_state.get_player_name() if want.player_state else None
    for p in actors(k, unreal.CH_Prisoner):
        ps = p.player_state
        if p != pawn(k) and ps and ps.get_player_name() == num:
            return p.get_editor_property("tools_component")
    return None


def beam(k=0, of=0):
    return tools(k, of).get_owner().get_editor_property("flashlight_beam")


def slot(k=0, of=0):
    return tools(k, of).get_editor_property("equipped_tool_slot")


def on(k=0, of=0):
    return bool(tools(k, of).get_editor_property("flashlight_on"))


def state(label):
    def f():
        log("%s: slot=%d on=%s beam=%s | client sees slot=%d on=%s beam=%s" % (
            label, slot(), on(), beam().is_visible(), slot(1, 0), on(1, 0), beam(1, 0).is_visible()))
    return f


def setup():
    for k in (0, 1):
        pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        pc(k).set_ignore_look_input(True)
        pc(k).set_ignore_move_input(True)
    gm().advance_phase()
    gm().advance_phase()
    unreal.RYTestLibrary.move_later(pawn(0), SHORE, 0.0)
    unreal.RYTestLibrary.move_later(pawn(1), CLIENT_AT, 0.0)
    pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(SHORE + V(0, 0, 60), SHORE_LOOK))
    tools().server_equip_tool_slot(0)
    log("night, host on the shore, hands empty")


def equip(n):
    def f():
        tools().server_equip_tool_slot(n)
    return f


def toggle():
    """What T does (HandleToggleFlashlight)"""
    tools().server_toggle_flashlight()


def expect(name, want_slot, want_on):
    def f():
        check(name, slot() == want_slot and on() == want_on and beam().is_visible() == want_on,
              "slot=%d on=%s beam=%s (want slot=%d on=%s)" % (slot(), on(), beam().is_visible(), want_slot, want_on))
    return f


def client_agrees(name):
    def f():
        check(name, slot(1, 0) == slot() and on(1, 0) == on() and beam(1, 0).is_visible() == on(),
              "client: slot=%d on=%s beam=%s, host: slot=%d on=%s" % (slot(1, 0), on(1, 0), beam(1, 0).is_visible(), slot(), on()))
    return f


def outside_views(tag):
    """The host seen by the client from the front and from the side."""
    host = pawn(0).get_actor_location()
    fwd = pawn(0).get_actor_forward_vector()
    right = pawn(0).get_actor_right_vector()
    capture(1, host + fwd * 170.0 + right * 70.0 + V(0, 0, 40), host + V(0, 0, 30), "tp_front_" + tag)
    capture(1, host + right * 160.0 + fwd * 40.0 + V(0, 0, 50), host + V(0, 0, 40), "tp_side_" + tag)


def warm_up():
    # A scene capture exports what it drew on an earlier frame: the first picture from a new place is stale, so draw
    # both views once and take the real pictures a moment later
    outside_views("warmup")


def pictures(tag):
    def f():
        shot(0, "fp_" + tag)
        for k in (0, 1):
            a = tools(k, 0).get_owner().mesh.get_anim_instance()
            log("host's body in %s: %s" % (side(k), a.get_anim_debug_string() if a else "no anim instance"))
        outside_views(tag)
        log("beam lumens %.0f radius %.0f (host's own)" % (beam().get_editor_property("intensity"),
                                                         beam().get_editor_property("attenuation_radius")))
    return f


def beam_where():
    """The lamp is worn on the head: on both screens its beam hangs on the eyes of the prisoner who wears it."""
    for k in (0, 1):
        wearer = tools(k, 0).get_owner()
        parent = beam(k, 0).get_attach_parent()
        check("%s: the host's beam leaves his head" % side(k), parent == wearer.get_editor_property("first_person_camera"),
              "parent %s" % (parent.get_name() if parent else None))


def with_tool(n):
    """T on and off with this in the hand, and slot 4 in between"""
    return [(0.5, equip(n)), (1.0, expect("slot %d: taking it leaves the lamp off" % n, n, False)),
            (0.0, equip(4)), (0.5, expect("slot %d: 4 does nothing" % n, n, False)),
            (0.0, toggle), (0.7, expect("slot %d: T switches the lamp on" % n, n, True)), (0.0, client_agrees("slot %d: client sees it on" % n)),
            (0.0, equip(4)), (0.5, expect("slot %d: 4 does not put it out" % n, n, True)),
            (0.0, toggle), (0.7, expect("slot %d: T switches it off" % n, n, False)), (0.0, client_agrees("slot %d: client sees it off" % n))]


steps = [
    (1.0, setup),
    (3.0, state("start")), (0.0, expect("empty hands, lamp off", 0, False)),
]
for tool in (0, 1, 2, 3):
    steps += with_tool(tool)
steps += [
    (0.5, toggle), (0.5, equip(1)), (1.0, expect("another tool leaves the lamp on", 1, True)), (0.0, client_agrees("client sees it on")),
    (1.0, warm_up), (0.5, pictures("on")), (0.5, beam_where),
    (0.5, toggle), (0.5, warm_up), (0.5, pictures("off")),
    (0.5, state("end")),
]

run("g01_flashlight", steps)
