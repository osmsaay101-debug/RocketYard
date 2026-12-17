# Rocket Yard - G-05: the mine elevator never leaves with its floor hatch open. 2 player PIE (listen server + 1 client).
# - The shaft is dug two blocks deep; the cage goes down onto the dug floor (hatch shut: it goes at once).
# - Both prisoners stand in the cage (the client in a corner, where the round shaft still has rock), the host opens the
#   floor hatch and steps over the hole, then the cage is sent up.
#   The cage waits: the hatch shuts first, and the cage starts only when the hatch is a solid floor on the server and
#   on the client. While it travels the hatch cannot be opened, and the rider stays on the cage floor.
# - Floor stops are one mine block apart (FloorSpacingCm 520).
# - Late join: the client leaves, the cage goes down one floor, the client joins again and sees the cage where it is.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {"clock": 0.0, "ride": False, "rider": [], "late": []}


def elevator(k):
    es = T.actors(k, unreal.MineElevator)
    return es[0] if es else None


def grid(k):
    gs = T.actors(k, unreal.VoxelMineGrid)
    return gs[0] if gs else None


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    return found[0] if found else None


def cage_z(k):
    return elevator(k).get_editor_property("cage_mesh").get_editor_property("relative_location").z


def cage_floor(k):
    return elevator(k).get_editor_property("cage_mesh").get_world_location().z + 24.5


def per_tick(dt):
    S["clock"] += dt
    if S["ride"] and elevator(1) and T.pawn(1):
        S["rider"].append(T.pawn(1).get_actor_location().z - cage_floor(1))
        if len(S["rider"]) <= 3 or len(S["rider"]) % 40 == 0:
            b1, b0 = T.pawn(1).character_movement.get_movement_base(), server_copy_of_client().character_movement.get_movement_base()
            T.log("ride frame %d: client %.0f above floor on %s | server copy %.0f above server floor on %s" % (len(S["rider"]), S["rider"][-1],
                b1.get_name() if b1 else None, server_copy_of_client().get_actor_location().z - cage_floor(0), b0.get_name() if b0 else None))


def s_setup():
    unreal.register_slate_post_tick_callback(per_tick)
    e, g = elevator(0), grid(0)
    T.check("map has the mine elevator and grid", e is not None and g is not None)
    T.check("floor stops are one mine block apart (FloorSpacingCm 520)", abs(e.get_editor_property("floor_spacing_cm") - 520.0) < 0.5,
            "%.0f" % e.get_editor_property("floor_spacing_cm"))
    for z in (-50, -130, -210, -300, -390, -470):
        for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0)):
            g.debug_pickaxe_carve_at_local(T.pawn(0), V(x, y, z))


def s_board():
    e = elevator(0)
    T.log("dug %.0f, target cage z %.0f, cage at %.0f" % (e.get_editor_property("dug_depth_cm"), e.get_editor_property("target_cage_z"), cage_z(0)))
    opening = e.get_editor_property("floor_hatch_mesh").get_world_transform().transform_location(V(72, 0, 0))
    S["opening"] = opening
    c = e.get_actor_location()
    floor = cage_floor(0)
    T.log("cage center %s, hatch opening %s (the opening is +-64 cm around it)" % (c, opening))
    # Two corners of the 259 cm cage, clear of the opening, close enough to the centre to look down at the hatch
    a = V(c.x + 88, c.y + 88, floor + 100.0)
    b = V(c.x - 88, c.y - 88, floor + 100.0)
    unreal.RYTestLibrary.move_later(T.pawn(0), a, 0.0)
    unreal.RYTestLibrary.move_later(server_copy_of_client(), b, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), b, 0.0)
    S["b"] = b


def look_down():
    T.pc(0).set_control_rotation(unreal.Rotator(roll=0.0, pitch=-85.0, yaw=225.0))


def press_e():
    unreal.RYTestLibrary.call_later(elevator(0), "Interact %s" % T.pc(0).get_path_name(), 0.0)


def c_hatch_open():
    T.check("the host opened the floor hatch (server and client)",
            elevator(0).is_floor_hatch_open() and elevator(1).is_floor_hatch_open())
    T.check("an open hatch is no floor (server and client)",
            not elevator(0).is_hatch_collision_solid() and not elevator(1).is_hatch_collision_solid())
    # The host steps right over the open hole (onto the rock just under the hatch): it now keeps the hatch from
    # shutting, so the waiting cage has to step it aside onto the cage floor
    e = elevator(0)
    o = S["opening"]
    over = V(o.x, o.y, cage_floor(0) + 100.0)
    unreal.RYTestLibrary.move_later(T.pawn(0), over, 0.0)


def s_send_up():
    S["start_z"] = elevator(0).get_current_cage_z()
    S["sent_at"] = S["clock"]
    elevator(0).command_move_to_floor(0)


def c_waits():
    e = elevator(0)
    T.check("sent up with the hatch open: the cage waits", abs(e.get_current_cage_z() - S["start_z"]) < 1.0 and e.is_cage_move_pending(),
            "cage %.0f -> %.0f, pending %s" % (S["start_z"], e.get_current_cage_z(), e.is_cage_move_pending()))
    T.check("the hatch is shutting", not e.is_floor_hatch_open())
    p = T.pawn(0)
    h = e.get_editor_property("floor_hatch_mesh")
    o = h.get_world_transform().transform_location(V(72, 0, 3))
    found = unreal.SystemLibrary.box_overlap_actors(T.world(0), o, V(64, 64, 18), [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY3], None, [])
    T.log("host over the hole at %s, capsule half height %.0f; opening centre %s; hatch rot %s; pawns in the hatch box: %s" % (
        p.get_actor_location(), p.capsule_component.get_scaled_capsule_half_height(), o, h.get_editor_property("relative_rotation"),
        [a.get_name() for a in found]))


def cage_started():
    return abs(elevator(0).get_current_cage_z() - S["start_z"]) > 1.0


def c_started():
    waited = S["clock"] - S["sent_at"]
    S["ride"] = True
    T.log("the cage started %.2f s after it was sent" % waited)
    o = S["opening"]
    p = T.pawn(0).get_actor_location()
    T.check("the rider over the hole was stepped aside onto the cage floor before the cage left",
            waited > 1.0 and max(abs(p.x - o.x), abs(p.y - o.y)) > 64.0, "waited %.2f s, rider %.0f cm from the middle of the hole" % (waited, max(abs(p.x - o.x), abs(p.y - o.y))))
    T.check("the cage starts only when the hatch is a solid floor on the server", elevator(0).is_hatch_collision_solid())
    press_e()


def c_client_started():
    T.check("... and on the client its cage starts with the hatch solid", elevator(1).is_hatch_collision_solid() and not elevator(1).is_floor_hatch_open())


def c_no_hatch_on_the_way():
    T.check("while the cage travels the hatch cannot be opened (server and client)",
            not elevator(0).is_floor_hatch_open() and not elevator(1).is_floor_hatch_open())


def c_at_top():
    S["ride"] = False
    r = S["rider"]
    T.log("client rider height above the cage floor during the ride: min %.0f max %.0f (%d frames)" % (min(r), max(r), len(r)) if r else "no frames")
    T.check("the client rider stayed on the cage floor the whole ride", bool(r) and min(r) > 40.0 and max(r) < 160.0,
            "min %.0f max %.0f" % (min(r), max(r)) if r else "no frames")


def s_down_while_away():
    elevator(0).command_move_to_floor(1)


def s_late_check():
    s, c = elevator(0).get_current_cage_z(), cage_z(1)
    T.log("late join: server cage %.0f, client cage %.0f" % (s, c))
    T.check("late join: the client sees the cage where the server has it", abs(s - c) < 5.0 and s < -400.0, "server %.0f client %.0f" % (s, c))
    T.check("late join: the hatch state matches", elevator(1).is_hatch_collision_solid() == elevator(0).is_hatch_collision_solid())


steps = [
    (3.0, s_setup),
    ("until", 15.0, lambda: abs(elevator(0).get_current_cage_z() - elevator(0).get_editor_property("target_cage_z")) < 1.0
        and elevator(0).get_editor_property("target_cage_z") < -500.0, "the cage went down onto the dug floor"),
    (1.0, s_board), (1.5, look_down), (0.4, press_e), (1.2, c_hatch_open),
    (0.8, s_send_up), (0.15, c_waits),
    ("until", 4.0, cage_started, "the cage starts"), (0.0, c_started),
    ("until", 2.0, lambda: abs(cage_z(1) - S["start_z"]) > 1.0, "the client cage starts"), (0.0, c_client_started), (0.8, c_no_hatch_on_the_way),
    ("until", 15.0, lambda: abs(elevator(0).get_current_cage_z()) < 1.0, "the cage is at the top"), (0.3, c_at_top),
    (0.0, lambda: T.disconnect_client(1)), (2.0, s_down_while_away),
    ("until", 10.0, lambda: abs(elevator(0).get_current_cage_z() + 520.0) < 1.0, "the cage is one floor down"),
    (1.0, lambda: T.reconnect_client(1)),
    ("until", 60.0, lambda: T.client_joined(1), "client joined again"),
    ("until", 20.0, lambda: elevator(1).get_editor_property("target_cage_z") < -500.0, "the client got the elevator state"),
    (0.0, s_late_check),
]
T.run("g05_elevator_hatch", steps)
