# F5-07 / G-15 - Cave weak-spot dig on the rock itself, judged by the server.
# G-15 moved the dig off the 2D screen: [E] starts a tactile session, a glowing crack shows on the rock face, the
# prisoner swings the pickaxe (LMB) and the server takes the point where ITS OWN view ray meets the rock. The crack
# layout and the judge are F5-07's (session id -> crack, server clock -> time limit). The client's prisoner:
#   blow on bare rock -> miss (server), blow on the crack -> hit (server), let a crack run out -> miss (server clock)
#   a forged "all hits" list and a forged screen click (the old ways) -> refused, the dig goes on
#   4 hits -> the server pays out, the find comes out of the wall, the session ends, walking is back
# A second dig: blows faster than a swing are dropped, a silent run-out is counted by the server, walking off ends it.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def portal():
    return T.actors(0, unreal.CaveEntrancePortalActor)[0]


def srv_copy():
    me = T.pawn(1)
    name = me.player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name][0]


def teleport_both(loc):
    unreal.RYTestLibrary.move_later(T.pawn(0), loc, 0.0)
    off = loc + V(0, 120, 0)
    unreal.RYTestLibrary.move_later(srv_copy(), off, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), off, 0.0)


def s_enter():
    p = portal()
    S["inside"] = p.get_actor_location() + p.get_actor_forward_vector() * 900.0 + V(0, 0, 150)
    teleport_both(S["inside"])


def veins():
    out = []
    for n in T.actors(0, unreal.CaveWorkNode):
        if n.get_editor_property("vein_mode") == unreal.CaveVeinMode.WEAK_SPOT_CRACK and not n.get_editor_property("is_depleted") \
                and not n.get_editor_property("is_being_mined"):
            out.append(n)
    return out


def client_vein(n):
    cl = [x for x in T.actors(1, unreal.CaveWorkNode) if (x.get_actor_location() - n.get_actor_location()).length() < 5]
    return cl[0] if cl else None


def stone_count(p):
    n = 0
    for it in p.get_stash_component().get_editor_property("legal_basket"):
        if str(it.item_id) == "Stone":
            n += it.quantity
    return n


def go_to_vein(key):
    def f():
        vs = [v for v in veins() if v not in S.get("used", [])]
        T.check("%s: a free weak-spot vein is in the loaded cave (%d)" % (key, len(vs)), len(vs) > 0)
        c = srv_copy()
        n = min(vs, key=lambda v: (v.get_actor_location() - c.get_actor_location()).length())
        S.setdefault("used", []).append(n)
        S[key] = n
        to_me = c.get_actor_location() - n.get_actor_location()
        to_me.z = 0
        spot = n.get_actor_location() + to_me.normal() * 180 + V(0, 0, 90)
        unreal.RYTestLibrary.move_later(c, spot, 0.0)
        unreal.RYTestLibrary.move_later(T.pawn(1), spot, 0.0)
    return f


def open_dig(key):
    def f():
        n = S[key]
        c = srv_copy()
        T.log("%s: prisoner %.0f cm from the vein" % (key, (c.get_actor_location() - n.get_actor_location()).length()))
        S["stone0"] = stone_count(c)
        unreal.RYTestLibrary.call_later(n, "Interact %s" % c.get_controller().get_path_name(), 0.0)  # outside the script guard
    return f


def tactile(k):
    return T.pawn(k).get_tactile_component()


def check_open(key):
    def f():
        n = S[key]
        d = n.get_editor_property("dig_state")
        cn = client_vein(n)
        T.check("%s: the server runs the dig on the rock (tactile session, dig state on)" % key,
                n.is_tactile_dig() and srv_copy().get_tactile_component().get_active_station() == n)
        T.check("%s: the client is in the session, walking off" % key,
                tactile(1).get_active_station() is not None and T.pawn(1).is_move_input_ignored())
        T.check("%s: the client sees the same dig (replicated state, session %d)" % (key, d.session_id),
                cn is not None and cn.get_editor_property("dig_state").active and cn.get_editor_property("dig_state").session_id == d.session_id)
        marks = [m for m in (cn.get_components_by_class(unreal.StaticMeshComponent) if cn else []) if m.get_name().startswith("DigCrack") and m.is_visible()]
        T.check("%s: a glowing crack is drawn on the rock on the client (%d parts)" % (key, len(marks)), len(marks) >= 1)
        T.check("%s: the pickaxe is in hand, pick side forward" % key,
                srv_copy().get_tools_component().get_editor_property("equipped_tool_slot") == 1 and not srv_copy().get_tools_component().get_editor_property("pick_axe_in_axe_mode"))
        S["sid"] = d.session_id
        T.log("%s: face scale %.3f cm/unit, ring %.0f, cam client %s server %s" % (key, d.scale, d.ring_radius, cam_loc(T.pawn(1)), cam_loc(srv_copy())))
    return f


def cam_loc(pawn):
    for c in pawn.get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "FirstPersonCamera":
            return c.get_world_location()
    return pawn.get_actor_location() + V(0, 0, 64)


def aim_at(target):
    # the client looks there; its moves carry the view to the server, which judges with its own copy
    rot = unreal.MathLibrary.find_look_at_rotation(cam_loc(T.pawn(1)), target)
    T.pc(1).set_control_rotation(rot)


def face_point(n, ax, ay):
    # a point of the 520 x 250 dig area on the rock face (same mapping as ACaveWorkNode::AreaToFace)
    d = n.get_editor_property("dig_state")
    return d.face_center + d.face_right * ((ax - 260.0) * d.scale) - d.face_up * ((ay - 125.0) * d.scale)


def press():
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 0", 0.0)
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 1", 0.08)


def tally():
    n = S["dig"]
    return n.get_server_weak_hits(), n.get_server_weak_misses()


def s_aim_rock():
    n = S["dig"]
    mn, mx = unreal.CaveWorkNode.get_weak_spot_rect_for(S["sid"], 0, 0)
    # the dig area's corner farthest from the crack: bare rock
    corners = [(20, 20), (500, 20), (20, 230), (500, 230)]
    cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    ax, ay = max(corners, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
    aim_at(face_point(n, ax, ay))


def c_rock():
    T.check("blow on bare rock: the server counts a miss %s" % (tally(),), tally() == (0, 1))


def s_aim_crack():
    aim_at(S["dig"].get_weak_spot_world_center())


def c_hit():
    T.check("blow on the crack: the server counts a hit %s" % (tally(),), tally() == (1, 1))
    cn = client_vein(S["dig"])
    T.check("the client played the blows' effects (chips, sparks, sound) (%d)" % cn.get_editor_property("local_strike_fx"),
            cn.get_editor_property("local_strike_fx") >= 2)


def c_timeout():
    T.check("the crack ran out: the server counts a miss on its own clock %s" % (tally(),), tally() == (1, 2))


def s_forge():
    pc = srv_copy().get_controller()
    pc.server_report_cave_mini_game_result(S["dig"], S["sid"], [1, 1, 1, 1, 1, 1])  # the old cheat: a list of hits
    mn, mx = unreal.CaveWorkNode.get_weak_spot_rect_for(S["sid"], S["dig"].get_editor_property("dig_state").spot_index, 1)
    pc.server_cave_weak_spot_click(S["dig"], S["sid"], unreal.Vector2D((mn.x + mx.x) / 2, (mn.y + mx.y) / 2))  # a screen click


def c_forge():
    T.check("a forged list of hits and a forged screen click are refused: no payout, the dig goes on %s" % (tally(),),
            tally() == (1, 2) and S["dig"].get_editor_property("is_being_mined") and stone_count(srv_copy()) == S["stone0"])


def c_done():
    # a find in the cave wall is pulled out (and gone) only when the server judged the dig a success
    T.check("4 hits: the server judged the dig a success (the find came out of the wall)", S["dig"] not in T.actors(0, unreal.CaveWorkNode))
    st, ign = tactile(1).get_active_station(), T.pawn(1).is_move_input_ignored()
    T.log("after the dig: client station %s, move ignored %s, srv station %s" % (st, ign, srv_copy().get_tactile_component().get_active_station()))
    T.check("the session ended on the client and walking is back", st is None and not ign)


def setdig(key):
    def f():
        S["dig"] = S[key]
    return f


def s_double():
    aim_at(S["dig"].get_weak_spot_world_center())
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 0", 0.35)
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 1", 0.40)
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 0", 0.47)
    unreal.RYTestLibrary.call_later(tactile(1), "Debug_LocalInput 1", 0.52)


def c_double():
    n = S["dig"]
    b, ign = n.get_editor_property("tactile_blows"), n.get_editor_property("tactile_ignored_blows")
    T.check("two clicks inside one swing: the server takes one blow and drops the other (%d, %d)" % (b, ign), b == 1 and ign == 1)


def c_silent():
    h, m = tally()
    T.check("silent run-out: the server counted it by its own clock (%d hits, %d misses)" % (h, m), m >= 1 + (0 if h else 0) and h <= 1)


def s_walk_off():
    far = srv_copy().get_actor_location() + V(0, 0, 0) - (S["dig"].get_actor_location() - srv_copy().get_actor_location()).normal() * 900
    unreal.RYTestLibrary.move_later(srv_copy(), far, 0.0)
    unreal.RYTestLibrary.move_later(T.pawn(1), far, 0.0)


def c_walk_off():
    n = S["dig"]
    T.check("walking off ends the dig: the vein is free again, the session is over",
            not n.get_editor_property("is_being_mined") and not n.is_tactile_dig() and srv_copy().get_tactile_component().get_active_station() is None)


def log_tally():
    d = S["dig"].get_editor_property("dig_state") if S["dig"] in T.actors(0, unreal.CaveWorkNode) else None
    T.log("tally %s spot %s active %s" % (tally() if d else "-", d.spot_index if d else "-", d.active if d else "-"))


def blow_steps():
    return [(0.0, s_aim_crack), (0.35, press), (0.6, log_tally)]


steps = [(3.0, s_enter), (4.0, go_to_vein("dig")), (1.0, open_dig("dig")), (0.8, check_open("dig")), (0.0, setdig("dig")),
         (0.0, s_aim_rock), (0.35, press), (0.6, c_rock),
         (0.0, s_aim_crack), (0.35, press), (0.6, c_hit), (2.5, c_timeout), (0.1, s_forge), (0.6, c_forge)]
steps += blow_steps() * 3
steps += [(1.0, c_done)]
steps += [(0.5, go_to_vein("dig2")), (1.0, open_dig("dig2")), (0.8, check_open("dig2")), (0.0, setdig("dig2")),
          (0.0, s_double), (1.0, c_double), (3.6, c_silent), (0.0, s_walk_off), (1.2, c_walk_off)]
T.run("f5_07_cave_weak_spot", steps)
