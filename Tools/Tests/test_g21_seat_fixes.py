# Rocket Yard - G-21: the arm wrestle stool's seat fixes. 2 player PIE (listen server + 1 client).
# 1) The client sits down alone: its first-person camera goes down to the seated eye and looks at the hands; it gets
#    up ([E]): the camera is back exactly on the character's default, the view is level again, the body stands with
#    collision and movement on both machines.
# 2) A match is on (both seated, both stakes in) and the table is destroyed: both stakes come back, nobody is paid,
#    both sessions end, both stand with collision and movement on both machines (the seat state, not the replicated
#    attachment order, decides the teardown).
# 3) A new table: the client sits and is sent to solitary while seated: he leaves the stool for the cell, the table
#    frees his side (no money taken while waiting) and he is still in the cell seconds later (not pulled back).
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
S = {}


def later(target, command, delay=0.0):
    unreal.RYTestLibrary.call_later(target, command, delay)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def table(k):
    t0 = T.actors(0, unreal.ArmWrestleTable)
    if not t0:
        return None
    if k == 0:
        return t0[0]
    ts = T.actors(k, unreal.ArmWrestleTable)
    return min(ts, key=lambda a: (a.get_actor_location() - t0[0].get_actor_location()).length()) if ts else None


def tactile(k):
    p = T.pawn(k)
    return p.get_tactile_component() if p else None


def station(k):
    t = tactile(k)
    return t.get_active_station() if t else None


def coins(p):
    return p.get_stash_component().get_editor_property("personal_black_market_coins")


def fp_cam(p):
    for c in p.get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "FirstPersonCamera":
            return c
    return None


def cam_loc(p):
    v = fp_cam(p).get_editor_property("relative_location")
    return V(v.x, v.y, v.z)  # a copy, never a live view of the property


def off_end(pawn, side):
    t = table(0)
    sign = -1 if side == 0 else 1
    pawn.set_actor_location(t.get_actor_location() + t.get_actor_forward_vector() * (sign * 190) + V(0, 0, 100), False, True)


def standing(k, p):
    """on its feet on machine k: not seated, not attached, capsule collides, movement ticks and is not off"""
    if p is None:
        return False
    cap = p.get_editor_property("capsule_component")
    mv = p.get_editor_property("character_movement")
    root = p.get_editor_property("root_component")
    return (not p.is_seated() and root.get_attach_parent() is None
            and "QUERY_AND_PHYSICS" in str(cap.get_collision_enabled()).upper()
            and mv.is_component_tick_enabled() and "NONE" not in str(mv.get_editor_property("movement_mode")).upper())


def info(k, p):
    if p is None:
        return "no pawn"
    cap = p.get_editor_property("capsule_component")
    mv = p.get_editor_property("character_movement")
    root = p.get_editor_property("root_component")
    return "seated %s, attached %s, collision %s, move tick %s, mode %s, at %s" % (
        p.is_seated(), root.get_attach_parent(), cap.get_collision_enabled(), mv.is_component_tick_enabled(),
        mv.get_editor_property("movement_mode"), p.get_actor_location())


def bodies_standing(name):
    for k, who in ((0, "server"), (1, "client")):
        for p in T.actors(k, unreal.CH_Prisoner):
            T.check("%s: %s %s: standing, collision and movement on" % (name, who, p.get_name()), standing(k, p), info(k, p))


# ------------------------------------------------------------------ 1) camera and view after getting up

def s_setup():
    off_end(spawn(0), 0)
    off_end(spawn(1), 1)
    for k in (0, 1):
        spawn(k).get_stash_component().add_personal_coins(200)
    S["c0"], S["c1"] = coins(spawn(0)), coins(spawn(1))
    S["cam_rest"] = cam_loc(T.pawn(1))
    T.log("client camera rest %s" % S["cam_rest"])
    table(0).interact(spc(1))


def c_client_seated():
    p = T.pawn(1)
    T.check("client sits on a stool (client view)", p.is_seated() and table(1).get_side_of(p) != -1)
    T.check("seated: the client's first-person camera is down at the seated eye", cam_loc(p).z < S["cam_rest"].z - 10.0,
            "camera %s, rest %s" % (cam_loc(p), S["cam_rest"]))
    T.check("seated: the client looks down at the hands", T.pc(1).get_control_rotation().pitch < -15.0,
            "pitch %.1f" % T.pc(1).get_control_rotation().pitch)
    later(tactile(1), "Debug_LocalInput 4", 0.0)  # [E]: get up


def c_client_up():
    p = T.pawn(1)
    T.check("got up: the client's camera is back exactly on the default", (cam_loc(p) - S["cam_rest"]).length() < 0.01,
            "camera %s, rest %s" % (cam_loc(p), S["cam_rest"]))
    T.check("got up: the client's view is level again", abs(T.pc(1).get_control_rotation().pitch) < 2.0,
            "pitch %.1f" % T.pc(1).get_control_rotation().pitch)
    T.check("got up: the table is free", table(0).is_table_free() and table(1).is_table_free())
    bodies_standing("got up")


# ------------------------------------------------------------------ 2) the table is destroyed mid-match

def s_match():
    off_end(spawn(0), 0)
    off_end(spawn(1), 1)
    table(0).interact(spc(0))
    table(0).interact(spc(1))


def c_match_on():
    T.check("match on with both seated", table(0).is_fight_on() and spawn(0).is_seated() and spawn(1).is_seated())
    T.check("both stakes are in", coins(spawn(0)) == S["c0"] - 50 and coins(spawn(1)) == S["c1"] - 50,
            "host %+d, client %+d" % (coins(spawn(0)) - S["c0"], coins(spawn(1)) - S["c1"]))
    S["table_loc"] = table(0).get_actor_location()
    S["table_rot"] = table(0).get_actor_rotation()
    table(0).destroy_actor()


def c_destroyed():
    T.check("table destroyed: gone on both machines", table(0) is None and not T.actors(1, unreal.ArmWrestleTable))
    T.check("table destroyed: both stakes came back, nobody was paid",
            coins(spawn(0)) == S["c0"] and coins(spawn(1)) == S["c1"],
            "host %+d, client %+d" % (coins(spawn(0)) - S["c0"], coins(spawn(1)) - S["c1"]))
    T.check("table destroyed: both sessions ended", station(0) is None and station(1) is None)
    bodies_standing("table destroyed")
    T.check("table destroyed: the client's camera is back on the default", (cam_loc(T.pawn(1)) - S["cam_rest"]).length() < 0.01,
            "camera %s" % cam_loc(T.pawn(1)))


# ------------------------------------------------------------------ 3) sent to solitary from the stool

def s_new_table():
    unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), unreal.ArmWrestleTable, S["table_loc"], S["table_rot"])


def s_client_sits():
    T.check("a new table is up on both machines", table(0) is not None and table(1) is not None)
    off_end(spawn(1), 1)
    S["c1b"] = coins(spawn(1))
    table(0).interact(spc(1))


def s_solitary():
    T.check("the client sits and waits", spawn(1).is_seated() and table(0).is_waiting_for_opponent())
    T.gm().send_to_solitary(spawn(1))


def in_cell(k, p):
    stash = p.get_stash_component()
    t = table(0)
    return stash.get_editor_property("is_in_solitary_cell") and (p.get_actor_location() - t.get_actor_location()).length() > 500.0


def c_solitary(label):
    def f():
        p = spawn(1)
        T.check("%s: the client is in the cell (server), off the stool" % label, in_cell(0, p) and not p.is_seated(),
                "in cell %s, at %s, %.0f cm from the table" % (p.get_stash_component().get_editor_property("is_in_solitary_cell"),
                                                              p.get_actor_location(), (p.get_actor_location() - table(0).get_actor_location()).length()))
        cp = T.pawn(1)
        T.check("%s: the client's own machine has him off the stool, far from the table" % label,
                not cp.is_seated() and (cp.get_actor_location() - table(1).get_actor_location()).length() > 500.0, info(1, cp))
        T.check("%s: the table freed his side (both machines)" % label, table(0).is_table_free() and table(1).is_table_free())
        T.check("%s: no money taken while waiting" % label, coins(p) == S["c1b"], "%+d" % (coins(p) - S["c1b"]))
        T.check("%s: the client stands with collision and movement (both machines)" % label,
                standing(0, p) and standing(1, cp), "%s / %s" % (info(0, p), info(1, cp)))
    return f


steps = [
    (3.0, s_setup), (1.2, c_client_seated), (1.2, c_client_up),
    (0.8, s_match), (1.0, c_match_on), (1.2, c_destroyed),
    (0.5, s_new_table), (1.5, s_client_sits), (1.2, s_solitary), (1.5, c_solitary("solitary")),
    (2.5, c_solitary("solitary, 2.5 s later")),
]
T.run("g21_seat_fixes", steps)
