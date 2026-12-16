# F5-07 - Cave weak-spot dig: the server judges every click. The crack layout comes from the session id, the client
# sends only where it clicked (over the network), and the server runs each crack's time limit on its own clock.
# The client's prisoner digs a normal vein inside the cave:
#   click on bare rock -> miss (server), click on the crack -> hit (server), let a crack run out -> miss (server)
#   a forged "all hits" result list (the old way) -> refused, the dig goes on
#   finish with hits -> the server pays out stone and closes the client's screen
# A second dig where the client's screen stops (so it never reports a run-out) and a late click comes in: the server
# counts the run-out itself.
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


def widget():
    for w in unreal.ObjectIterator(unreal.WBP_CaveWeakSpotMiniGame):
        try:
            if w.get_owning_player() == T.pc(1) and w.is_dig_active():
                return w
        except Exception:
            pass
    return None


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
        unreal.RYTestLibrary.call_later(n, "Interact %s" % c.get_controller().get_path_name(), 0.0)  # outside the script guard: the Client RPC goes out
    return f


def check_open(key):
    def f():
        w = widget()
        n = S[key]
        cl = [x for x in T.actors(1, unreal.CaveWorkNode) if (x.get_actor_location() - n.get_actor_location()).length() < 5]
        T.log("client: interior loaded %s, vein on client %s, srv vein level %s" % (T.actors(1, unreal.CaveEntrancePortalActor)[0].is_interior_loaded_on_this_client(),
              [x.get_name() for x in cl], n.get_outer().get_name()))
        T.log("being mined %s; widgets %s" % (S[key].get_editor_property("is_being_mined"),
              [(x.get_name(), str(x.get_owning_player()), x.is_dig_active(), x.is_in_viewport()) for x in unreal.ObjectIterator(unreal.WBP_CaveWeakSpotMiniGame)]))
        T.check("%s: the client's dig screen opened" % key, w is not None)
        S["w"] = w
        S["sid"] = w.get_editor_property("active_session_id") if w else 0
    return f


def click(x, y):
    unreal.RYTestLibrary.call_later(S["w"], "Debug_ClickAt %f %f" % (x, y), 0.0)


def tally():
    n = S["dig"]
    return n.get_server_weak_hits(), n.get_server_weak_misses()


def s_rock():
    click(4, 4)  # top left corner: bare rock, never a crack


def c_rock():
    T.check("click on bare rock: the server counts a miss %s" % (tally(),), tally() == (0, 1))


def s_hit():
    c = S["w"].get_current_spot_center()
    click(c.x, c.y)


def c_hit():
    T.check("click on the crack: the server counts a hit %s" % (tally(),), tally() == (1, 1))


def c_timeout():
    T.check("the crack ran out: the server counts a miss %s" % (tally(),), tally() == (1, 2))


def s_forge():
    pc = srv_copy().get_controller()
    pc.server_report_cave_mini_game_result(S["dig"], S["sid"], [1, 1, 1, 1, 1, 1])  # the old cheat: a list of hits


def c_forge():
    T.check("a forged list of hits is refused: no payout, the dig goes on %s" % (tally(),),
            tally() == (1, 2) and S["dig"].get_editor_property("is_being_mined") and stone_count(srv_copy()) == S["stone0"])


def s_hit_more():
    s_hit()


def c_done():
    # a find in the cave wall is pulled out (and gone) only when the server judged the dig a success
    T.check("4 hits: the server judged the dig a success (the find came out of the wall)", S["dig"] not in T.actors(0, unreal.CaveWorkNode))
    T.check("the client's screen closed", widget() is None)


def rect(i, hits):
    mn, mx = unreal.CaveWorkNode.get_weak_spot_rect_for(S["sid"], i, hits)
    return mn, mx


def inside(p, r):
    return r[0].x <= p[0] <= r[1].x and r[0].y <= p[1] <= r[1].y


def s_freeze():
    # the client's screen stops ticking: it will not report the run-out
    S["w"].remove_from_parent()
    old, new = rect(0, 0), rect(1, 0)
    pts = [(old[0].x + fx * (old[1].x - old[0].x), old[0].y + fy * (old[1].y - old[0].y)) for fx in (0.2, 0.5, 0.8) for fy in (0.2, 0.5, 0.8)]
    pts = [p for p in pts if not inside(p, new)]
    T.check("test setup: a point on the first crack that is off the second one", len(pts) > 0)
    S["late_pt"] = pts[0]


def s_late_click():
    unreal.RYTestLibrary.call_later(S["w"], "Debug_SendRawClick %f %f" % S["late_pt"], 0.0)


def c_late():
    n = S["dig2"]
    h, m = n.get_server_weak_hits(), n.get_server_weak_misses()
    T.check("silent run-out: the server counted it by its own clock, the late click on the old crack is no hit (%d, %d)" % (h, m),
            h == 0 and m >= 1)
    pc = srv_copy().get_controller()
    pc.server_cancel_cave_mini_game(n)


def setdig(key):
    def f():
        S["dig"] = S[key]
    return f


# a crack stays up 2.6 s (less after each hit): the clicks come well inside that
steps = [(3.0, s_enter), (4.0, go_to_vein("dig")), (1.0, open_dig("dig")), (0.8, check_open("dig")), (0.0, s_rock), (0.5, c_rock),
         (0.0, s_hit), (0.6, c_hit), (3.0, c_timeout), (0.1, s_forge), (0.6, c_forge)]
steps += [(0.1, s_hit_more), (0.4, lambda: None)] * 3
steps += [(1.0, c_done)]
steps += [(0.5, go_to_vein("dig2")), (1.0, open_dig("dig2")), (0.8, check_open("dig2")), (0.1, s_freeze), (3.6, s_late_click), (1.0, c_late)]
T.run("f5_07_cave_weak_spot", steps)
