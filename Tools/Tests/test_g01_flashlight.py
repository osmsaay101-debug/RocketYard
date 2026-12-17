# Rocket Yard - G-01: flashlight. 2 player PIE (listen server + 1 client), at night on the shore.
# - The beam is on only while the flashlight is in the hand; another tool in the hand puts it out.
# - The flashlight remembers its switch: put away on, it comes back on; put away off, it comes back off.
# - T with another tool (or empty hands) takes the flashlight out and switches it on.
# - Left click with the flashlight does nothing to it (code: HandlePrimaryUse; no input from Python).
# - The client sees the host's beam the same way.
# - Pictures: the host's first-person view and the host seen by the client from the front, for the hand pose and the brightness.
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
    """G-02: on the client's screen the host's beam leaves the flashlight in the hand at chest height; on the host's
    own screen it stays on the first-person camera."""
    host = tools(1, 0).get_owner()
    b, tool = beam(1, 0), host.get_editor_property("equipped_tool_mesh")
    parent = b.get_attach_parent()
    feet = host.get_actor_location().z - host.capsule_component.get_scaled_capsule_half_height()
    lens = b.get_world_location()
    head = host.mesh.get_socket_location("Head")
    log("client sees the host's beam on %s at %.0f cm above the feet (head %.0f), %.0f cm in front of the body" % (
        parent.get_name() if parent else None, lens.z - feet, head.z - feet,
        (lens - host.get_actor_location()).dot(host.get_actor_forward_vector())))
    check("others see the beam leave the flashlight", parent == tool, "parent %s" % (parent.get_name() if parent else None))
    check("the flashlight is held in front of the chest", 0.45 * (head.z - feet) < lens.z - feet < 0.85 * (head.z - feet)
          and (lens - host.get_actor_location()).dot(host.get_actor_forward_vector()) > 15.0,
          "lens %.0f cm, head %.0f cm" % (lens.z - feet, head.z - feet))
    hand = host.mesh.get_socket_location("RightHand")
    log("host's right hand on the client: %.0f cm above the feet, %.0f cm in front" % (
        hand.z - feet, (hand - host.get_actor_location()).dot(host.get_actor_forward_vector())))
    own = beam(0, 0).get_attach_parent()
    check("own first-person beam stays on the camera", own == pawn(0).get_editor_property("first_person_camera"),
          "parent %s" % (own.get_name() if own else None))


steps = [
    (1.0, setup),
    (3.0, equip(4)), (1.0, state("took the flashlight")),
    (0.5, expect("taking the flashlight out switches it on", 4, True)), (0.0, client_agrees("client sees the beam on")),
    (1.0, warm_up), (0.5, pictures("on")), (0.5, beam_where),
    (2.0, equip(1)), (1.0, state("took the pickaxe")),
    (0.5, expect("pickaxe in the hand: beam off", 1, False)), (0.0, client_agrees("client sees the beam off with the pickaxe")),
    (1.0, equip(4)), (1.0, expect("flashlight back in the hand: on again (it was on)", 4, True)),
    (0.5, toggle), (1.0, expect("T switches it off", 4, False)), (0.5, warm_up), (0.5, pictures("off")),
    (0.5, equip(2)), (1.0, equip(4)), (1.0, expect("put away off, comes back off", 4, False)),
    (0.5, toggle), (1.0, expect("T switches it on again", 4, True)),
    (0.5, equip(3)), (1.0, toggle), (1.0, expect("T with the rod in the hand takes the flashlight out, on", 4, True)),
    (0.5, equip(0)), (1.0, expect("empty hands: beam off", 0, False)),
    (0.5, toggle), (1.0, expect("T with empty hands takes the flashlight out, on", 4, True)),
    (0.0, client_agrees("client agrees at the end")),
    (0.5, state("end")),
]

run("g01_flashlight", steps)
