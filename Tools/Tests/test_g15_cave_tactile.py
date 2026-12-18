# G-15 - Cave weak-spot dig on the rock (host), with the screenshots: the crack on the rock, the blow's sparks, real
#   stone pieces, stepping back cancels. The diamond is freed on its 2D screen since G-22: see test_g22_diamond.py.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def portal():
    return T.actors(0, unreal.CaveEntrancePortalActor)[0]


def s_enter():
    p = portal()
    loc = p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150)
    unreal.RYTestLibrary.move_later(T.pawn(0), loc, 0.0)


def free(n):
    return not n.get_editor_property("is_depleted") and not n.get_editor_property("is_being_mined")


def go_near(n):
    me = T.pawn(0).get_actor_location()
    to_me = me - n.get_actor_location()
    to_me.z = 0
    spot = n.get_actor_location() + to_me.normal() * 170 + V(0, 0, 90)
    unreal.RYTestLibrary.move_later(T.pawn(0), spot, 0.0)


def look_at_node(n):
    rot = unreal.MathLibrary.find_look_at_rotation(cam_loc(), n.get_actor_location())
    T.pc(0).set_control_rotation(rot)


def s_open(key):
    def f():
        n = S[key]
        look_at_node(n)
        unreal.RYTestLibrary.call_later(n, "Interact %s" % T.pc(0).get_path_name(), 0.0)
    return f


def cam_loc():
    for c in T.pawn(0).get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "FirstPersonCamera":
            return c.get_world_location()
    return T.pawn(0).get_actor_location() + V(0, 0, 64)


def aim_at(p):
    T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(cam_loc(), p))


def press():
    t = T.pawn(0).get_tactile_component()
    unreal.RYTestLibrary.call_later(t, "Debug_LocalInput 0", 0.0)
    unreal.RYTestLibrary.call_later(t, "Debug_LocalInput 1", 0.08)


def s_pick_weak():
    ws = [n for n in T.actors(0, unreal.CaveWorkNode) if n.get_editor_property("vein_mode") == unreal.CaveVeinMode.WEAK_SPOT_CRACK and free(n)]
    me = T.pawn(0).get_actor_location()
    S["weak"] = min(ws, key=lambda n: (n.get_actor_location() - me).length())
    go_near(S["weak"])


def c_weak_open():
    T.check("weak spot: the host's dig runs on the rock", S["weak"].is_tactile_dig())
    aim_at(S["weak"].get_weak_spot_world_center())


def s_shot_crack():
    T.shot(0, "weak_spot_crack")


def s_hit_weak():
    aim_at(S["weak"].get_weak_spot_world_center())
    press()


def s_shot_hit():
    T.shot(0, "weak_spot_blow")


def c_weak_hit():
    T.check("weak spot: the host's blow on the crack is a hit (%d)" % S["weak"].get_server_weak_hits(), S["weak"].get_server_weak_hits() == 1)
    T.check("weak spot: real stone pieces flew off the crack (%d)" % S["weak"].get_editor_property("local_rock_chip_bursts"),
            S["weak"].get_editor_property("local_rock_chip_bursts") >= 1)
    unreal.RYTestLibrary.call_later(T.pawn(0).get_tactile_component(), "Debug_LocalInput 4", 0.0)  # step back


def c_weak_left():
    T.check("weak spot: stepping back ([E]/[Esc]) cancels the dig, the vein is free",
            not S["weak"].is_tactile_dig() and not S["weak"].get_editor_property("is_being_mined"))


steps = [(3.0, s_enter), (4.0, s_pick_weak), (1.0, s_open("weak")), (0.8, c_weak_open), (0.3, s_shot_crack),
         (0.0, s_hit_weak), (0.21, s_shot_hit), (0.5, c_weak_hit), (0.8, c_weak_left)]
T.run("g15_cave_tactile", steps)
