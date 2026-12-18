# G-15 - Cave diamond extraction on the rock (host): 4 lock stones around the diamond break in a set order.
#   a blow on the diamond cracks it (miss), a blow on a stone out of order is a miss, a forged result list is refused,
#   the 4 stones in order free the diamond (server-judged, perfect with < 3 misses), the session ends.
# Plus a host weak-spot dig for the screenshots (crack on the rock, the blow's sparks).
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


def s_pick_diamond():
    ds = [n for n in T.actors(0, unreal.CaveWorkNode) if n.get_editor_property("vein_mode") == unreal.CaveVeinMode.PRECISION_DIAMOND and free(n)]
    T.log("diamond veins in the loaded cave: %d" % len(ds))
    if ds:
        me = T.pawn(0).get_actor_location()
        S["dia"] = min(ds, key=lambda n: (n.get_actor_location() - me).length())
    else:
        # none loaded: a plain diamond vein next to the player
        loc = T.pawn(0).get_actor_location() + T.pawn(0).get_actor_forward_vector() * 250 - V(0, 0, 40)
        n = unreal.RYTestLibrary.spawn_actor_for_test(T.world(0), unreal.CaveWorkNode, loc, unreal.Rotator(0, 0, 0))
        n.set_editor_property("vein_mode", unreal.CaveVeinMode.PRECISION_DIAMOND)
        S["dia"] = n
    T.check("a diamond vein to work on", S.get("dia") is not None)
    go_near(S["dia"])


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


def st():
    return S["dia"].get_editor_property("dig_state")


def c_dia_open():
    n = S["dia"]
    d = st()
    S["order"] = list(d.lock_order)
    stones = [m for m in n.get_components_by_class(unreal.StaticMeshComponent) if m.get_name().startswith("DigLockStone") and m.is_visible()]
    T.check("diamond: the dig runs on the rock, 4 lock stones drawn around the diamond (%d), order %s" % (len(stones), S["order"]),
            n.is_tactile_dig() and len(stones) == 4 and sorted(S["order"]) == [0, 1, 2, 3])
    T.check("diamond: the stone to break first is the first of the order", n.get_next_lock_stone() == S["order"][0])
    S["sid"] = d.session_id
    T.shot(0, "diamond_lock_stones")


def s_aim_diamond():
    aim_at(S["dia"].get_diamond_part_world(-1))


def c_dia_crack():
    d = st()
    T.check("a blow on the diamond cracks it: a miss, no stone (%d, %d)" % (d.hits, d.misses), d.hits == 0 and d.misses == 1)
    T.check("the crack's effect played (%d)" % S["dia"].get_editor_property("local_strike_fx"), S["dia"].get_editor_property("local_strike_fx") >= 1)


def s_aim_wrong():
    aim_at(S["dia"].get_diamond_part_world(S["order"][2]))


def c_dia_wrong():
    d = st()
    T.check("a stone out of order: a miss (%d, %d)" % (d.hits, d.misses), d.hits == 0 and d.misses == 2)


def s_forge():
    T.pc(0).server_report_cave_mini_game_result(S["dia"], S["sid"], [1, 1, 1, 1])


def c_forge():
    d = st()
    T.check("a forged result list is refused: the dig goes on (%d, %d)" % (d.hits, d.misses),
            d.hits == 0 and d.misses == 2 and S["dia"].is_tactile_dig())


def s_aim_next():
    aim_at(S["dia"].get_diamond_part_world(S["dia"].get_next_lock_stone()))


def c_stone(i):
    def f():
        if not S["dia"].is_tactile_dig() and i == 3:
            return
        d = st()
        T.check("lock stone %d broke (%d hits)" % (i + 1, d.hits), d.hits == i + 1)
        if i == 0:
            n = S["dia"]
            T.check("diamond: a chisel in the hands, not the pickaxe (holding %s, chisel blows %d), and the stone broke into pieces (%d)" %
                    (T.pawn(0).get_tactile_component().is_holding_prop(), n.get_editor_property("local_chisel_blows"), n.get_editor_property("local_rock_chip_bursts")),
                    T.pawn(0).get_tactile_component().is_holding_prop() and n.get_editor_property("local_chisel_blows") >= 1 and n.get_editor_property("local_rock_chip_bursts") >= 1)
        if i == 1:
            T.shot(0, "diamond_two_stones_off")
    return f


def c_dia_done():
    n = S["dia"]
    gone = n not in T.actors(0, unreal.CaveWorkNode)
    T.check("4 stones in order: the server freed the diamond (find out of the wall, or the vein spent)",
            gone or (n.get_editor_property("is_depleted") and not n.is_tactile_dig()))
    T.check("the session ended, walking is back",
            T.pawn(0).get_tactile_component().get_active_station() is None and not T.pawn(0).is_move_input_ignored())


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
         (0.0, s_hit_weak), (0.21, s_shot_hit), (0.5, c_weak_hit), (0.8, c_weak_left),
         (0.5, s_pick_diamond), (1.0, s_open("dia")), (0.8, c_dia_open),
         (0.0, s_aim_diamond), (0.3, press), (0.7, c_dia_crack),
         (0.0, s_aim_wrong), (0.3, press), (0.7, c_dia_wrong), (0.0, s_forge), (0.4, c_forge)]
for i in range(4):
    steps += [(0.0, s_aim_next), (0.3, press), (0.7, c_stone(i))]
steps += [(0.8, c_dia_done)]
T.run("g15_cave_tactile", steps)
