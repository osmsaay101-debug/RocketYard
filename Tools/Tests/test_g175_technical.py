# G-175 - "Sikistim", broken connections and the save, host against guest.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g175_technical.py                                    (all of it, writes the save at the end)
#   PIE_EXTRA_ARGS="-RYLoadSave" Tools/Tests/run_pie_test.sh Tools/Tests/test_g175_technical.py       (opens the island from it)
# The guest loses his connection at the okey table, at the handlebar of the tuktuk, over a fish he has begun to cut, with a drum in his hands and in
# the solitary cell, and joins again each time.
import json, os, re, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L = unreal.Vector, unreal.RYTestLibrary
EXPECT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "PieTests", "g175_expect.json")
S = {}
OPEN = V(200, -11500, 0)  # on the main road, under the open sky


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def bodies():
    return [p for p in T.actors(0, unreal.CH_Prisoner)]


def coins(k):
    return srv(k).get_stash_component().get_editor_property("personal_black_market_coins")


def record(k, fill=False):
    """Without the key and name, which PIE makes up anew each time"""
    text = str(L.record_for_test(srv(k), fill))
    return re.sub(r'(PlayerKey|DisplayName)=("[^"]*"|NSLOCTEXT\([^)]*\)),', "", text)


def filled(text):
    """Every field that a later update has added holds something"""
    wanted = ("GemSeed=4711", "bWeighed=True", "WeightKg=1.75", 'Brand="Maltepe",Count=13', "OwnedTools=15", "bHasChainSaw=True", "Stats=(Fish=3,Corn=4")
    return [w for w in wanted if w not in text]


def pieces():
    return [str(p).split(" ", 7) for p in L.list_pieces_for_test(T.world(0))]


def rows(name):
    return [p for p in pieces() if p[0] == name]


def put(k, at):
    L.move_later(srv(k), at, 0.0)
    if k:
        L.move_later(T.pawn(k), at, 0.0)


def look(k, at):
    eye = T.pawn(k).get_component_by_class(unreal.CameraComponent).get_world_location()
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, at))


def use(k):
    L.press_use_key(T.pawn(k).get_interaction_component())


def ground(x, y):
    hit = unreal.SystemLibrary.line_trace_single(T.world(0), V(x, y, 3000), V(x, y, -200), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z if hit else 400.0


def no_guards():
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.destroy_actor()


# ---------------------------------------------------------------- "Sikistim"
def menu(k):
    T.hud(k).set_pause_open(True)


def small(t):
    return str(t).replace("\u0130", "i").replace("I", "\u0131").lower()


def notices(k):
    stack, out = T.widget(k, "NoticeStack"), []
    for border in (stack.get_all_children() if stack else []):
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                out.append(small(c.get_content().get_text()))
    return out


def said(k, words):
    T.check("%s reads '%s'" % (T.side(k), words), any(small(words) in t for t in notices(k)), str(notices(k)[-3:]))


def s_stuck():
    no_guards()
    S["stuck"] = V(OPEN.x, OPEN.y, ground(OPEN.x, OPEN.y) + 100)
    put(1, S["stuck"])
    T.gm().send_to_solitary(srv(0))
    menu(0)
    menu(1)


def pressed():
    S["stuck"] = srv(1).get_actor_location()
    for k in (0, 1):
        T.check("%s: the button is there and works" % T.side(k), T.shown(k, "Btn_PauseUnstuck") and T.widget(k, "Btn_PauseUnstuck").get_is_enabled())
        L.click_later(T.widget(k, "Btn_PauseUnstuck"))


def c_refused():
    said(0, "Hücredeyken olmaz")
    said(1, "saniye yerinde kal")
    T.check("nobody is moved at once", (srv(1).get_actor_location() - S["stuck"]).length() < 60)


def c_unstuck():
    at, own = srv(1).get_actor_location(), T.pawn(1).get_actor_location()
    away = (at - S["stuck"]).length()
    T.check("the guest stands somewhere else, still on the main island (%.0f cm away)" % away, 250 < away < 4500 and at.x < 8700, str(at))
    T.check("his machine has him at the same place", (at - own).length() < 60, str(own))
    T.check("the host still sits in the cell", srv(0).get_stash_component().get_editor_property("is_in_solitary_cell"))
    menu(1)


def c_wait():
    label = T.text(1, "Btn_PauseUnstuck_Label")
    T.check("the button counts down for the guest: %s" % label, "sn" in label and not T.widget(1, "Btn_PauseUnstuck").get_is_enabled())
    T.hud(1).set_pause_open(False)
    T.hud(0).set_pause_open(False)


# ---------------------------------------------------------------- the connection breaks
def leaves(name, before, seated_before, after_gone, after_back):
    """before: steps that put him there; the checks run on the server"""
    def note():
        S["coins"], S["number"], S["record"] = coins(1), srv(1).get_prisoner_number(), record(1)
        seated_before()
        T.disconnect_client(1)

    def back():
        T.check("%s: back with his money and number ($%d, #%d)" % (name, coins(1), srv(1).get_prisoner_number()), coins(1) == S["coins"] and srv(1).get_prisoner_number() == S["number"])
        T.check("%s: bag, tools, cigarettes, counts, look as before" % name, record(1) == S["record"], "" if record(1) == S["record"] else S["record"] + " NOW " + record(1))
        T.check("%s: two bodies on the island, none left behind" % name, len(bodies()) == 2, str(len(bodies())))
        after_back()

    return before + [(0.1, note), ("until", 20.0, lambda: len(T.gs(0).player_array) == 1, name + ": the server sees him leave"), (2.0, after_gone),
                     (1.0, lambda: T.reconnect_client(1)), ("until", 60.0, lambda: T.client_joined(1), name + ": he is back"), (3.0, back)]


def free():
    T.check("he is free", not srv(1).is_seated() and not srv(1).get_stash_component().get_editor_property("is_in_solitary_cell"))


def okey():
    return T.actors(0, unreal.OkeyTable)[0]


def s_okey():
    text = record(1, True)
    T.check("the guest has something of everything", not filled(text), "%s missing in %s" % (filled(text), text))
    a = okey().get_actor_transform()
    srv(1).get_stash_component().add_personal_coins(345)
    put(1, a.transform_location(V(0, 125, 95)))


def look_okey():
    look(1, T.actors(1, unreal.OkeyTable)[0].get_actor_location() + V(0, 0, 55))


def host_okey():
    put(0, okey().get_actor_transform().transform_location(V(0, 125, 95)))


def look_host_okey():
    look(0, okey().get_actor_location() + V(0, 0, 55))


def host_sits(what):
    def f():
        T.check(what, srv(0).is_seated())
        srv(0).leave_seat()
    return f


OKEY = leaves("okey table", [(0.1, s_okey), (1.0, look_okey), (0.4, lambda: use(1)), (1.5, lambda: None)],
              lambda: T.check("the guest sits at the okey table", srv(1).is_seated()), host_okey, free)
OKEY[-3:-3] = [(1.0, look_host_okey), (0.4, lambda: use(0)), (1.5, host_sits("the host sits down on the very same stool"))]


def tuk(k=0):
    return T.actors(k, unreal.Tuktuk)[0]


def at_tuk(k, x, y, z):
    return tuk(k).get_actor_transform().transform_location(V(x, y, z))


TUK = leaves("tuktuk", [(0.1, lambda: put(1, at_tuk(0, 30, -160, 100))), (1.0, lambda: look(1, at_tuk(1, 30, -30, 60))), (0.4, lambda: use(1)), (1.5, lambda: None)],
             lambda: T.check("the guest sits at the handlebar", srv(1).is_seated()), lambda: put(0, at_tuk(0, 30, -160, 100)), free)
TUK[-3:-3] = [(1.0, lambda: look(0, at_tuk(0, 30, -30, 60))), (0.4, lambda: use(0)), (1.5, host_sits("the host takes the handlebar"))]


def s_fish():
    S["mullets"] = len([p for p in pieces() if p[5] == "Mullet"])
    put(1, V(OPEN.x, OPEN.y, ground(OPEN.x, OPEN.y) + 100))


def s_lay():
    L.lay_fish_for_test(srv(1), "Mullet", 2.5)


def c_fish():
    got = [p for p in pieces() if p[5] == "Mullet"]
    T.check("the fish he was about to cut lies there, 2.5 kg", len(got) == S["mullets"] + 1 and any(p[6] == "2.50" for p in got), str(got))
    T.check("nothing is left of the work", len(T.actors(0, unreal.FishSurgery)) == 0)


FISH = leaves("fish", [(0.1, s_fish), (3.0, s_lay), (1.5, lambda: None)], lambda: T.check("he works on it", len(T.actors(0, unreal.FishSurgery)) == 1), c_fish, free)


def s_drum():
    at = V(OPEN.x + 200, OPEN.y, ground(OPEN.x + 200, OPEN.y) + 40)
    S["drum"] = L.pop_find_for_test(T.world(0), "Drum", at, 1)


def s_before_drum():
    d = S["drum"].get_actor_location()
    put(1, V(d.x - 110, d.y, ground(d.x - 110, d.y) + 100))


def look_drum():
    look(1, [o for o in T.actors(1, unreal.CaveOddity) if (o.get_actor_location() - S["drum"].get_actor_location()).length() < 60][0].get_actor_location())


def c_drum():
    got = rows("Drum")
    T.check("the drum lies there, cracked as before", len(got) == 1 and got[0][3] == "1" and S["drum"].get_attach_parent_actor() is None, str(got))


DRUM = leaves("drum", [(0.1, s_drum), (2.0, s_before_drum), (1.0, look_drum), (0.4, lambda: use(1)), (1.5, lambda: None)],
              lambda: T.check("the drum is in his hands", srv(1).get_carry_component().get_carried_actor() == S["drum"] or (S["drum"].get_actor_location() - srv(1).get_actor_location()).length() < 90), c_drum, free)


def s_cell():
    T.gm().send_to_solitary(srv(1))


def c_in_cell():
    S["left"] = L.get_solitary_left_for_test(srv(1))
    T.check("the guest sits in the cell for another %.0f s" % S["left"], S["left"] > 5)


def c_cell_back():
    left = L.get_solitary_left_for_test(srv(1))
    T.check("he is back in the cell for the rest of his time (%.0f s of %.0f)" % (left, S["left"]), S["left"] - 6 < left <= S["left"] + 0.1)
    said(1, "Cezan kaldığı yerden sürüyor")
    T.check("the game goes on", not T.gs(0).get_editor_property("match_lost"))


CELL = leaves("cell", [(0.1, s_cell), (3.0, lambda: None)], c_in_cell, lambda: None, c_cell_back)


# ---------------------------------------------------------------- the save
def quotas():
    return {str(q.resource_id): [q.current_amount, q.target_amount] for q in T.gs(0).get_editor_property("daily_quotas")}


def s_world():
    z = ground(OPEN.x, OPEN.y - 300) + 40
    L.pop_find_for_test(T.world(0), "Disco", V(OPEN.x, OPEN.y - 300, z), 2)
    first = sorted(quotas())[0]
    T.gm().add_resource_to_quota(first, 999)
    T.gm().add_resource_to_quota(sorted(quotas())[1], 1)
    L.rocket_work_for_test(T.world(0), 7, [1, 0, 2], 77)
    put(0, V(OPEN.x + 600, OPEN.y - 300, ground(OPEN.x + 600, OPEN.y - 300) + 100))


def s_lay_host():
    record(0, True)
    L.lay_fish_for_test(srv(0), "SeaBass", 3.25)


def s_save():
    T.check("saved in the middle of the day", T.gm().save_island_now())
    e = {"day": T.gs(0).get_editor_property("current_day"), "quotas": quotas(), "coins": coins(0), "record": record(0), "work": str(L.rocket_work_for_test(T.world(0), 0, [], 0)),
         "drum": rows("Drum")[0][1:4], "disco": rows("Disco")[0][1:4]}
    with open(EXPECT, "w") as f:
        json.dump(e, f)
    T.log("expected: %s" % e)


def c_loaded():
    with open(EXPECT) as f:
        e = json.load(f)
    T.log("expected: %s" % e)
    T.check("the same day, not the next one", T.gs(0).get_editor_property("current_day") == e["day"])
    for k in (0, 1):
        got = {str(q.resource_id): [q.current_amount, q.target_amount] for q in T.gs(k).get_editor_property("daily_quotas")}
        T.check("%s: what was delivered counts" % T.side(k), got == e["quotas"], str(got))
    now = record(0)
    T.check("the host's bag, tools, cigarettes, counts, number, look", now == e["record"] and not filled(now), "missing %s, was %s NOW %s" % (filled(now), e["record"], now))
    T.check("the full goods did not pay a second time ($%d)" % coins(0), coins(0) == e["coins"])
    work = str(L.rocket_work_for_test(T.world(0), 0, [], 0))
    T.check("the work begun on the rocket: %s" % work, work == e["work"])
    for name in ("Drum", "Disco"):
        got = rows(name)
        T.check("the %s with its cracks" % name, len(got) == 1 and got[0][1:4] == e[name.lower()], str(got))
    bass = [p for p in pieces() if p[5] == "SeaBass"]
    T.check("the fish that was being cut", len(bass) == 1 and bass[0][6] == "3.25", str(bass))


def s_near():
    """Beyond 28 m a guard gives up at once"""
    S["guard"] = g = [g for g in T.actors(0, unreal.AI_GuardPatrol) if g.get_actor_location().x < 8700 and g.get_actor_location().z > 300][0]
    put(0, g.get_actor_location() + g.get_actor_forward_vector() * 1500 + V(0, 0, 30))


def s_tased():
    L.call_later(srv(1), "ApplyTaserStun 3.5", 0.0)
    S["guard"].provoke_by_prisoner(srv(0))


def s_ask():
    for k in (0, 1):
        L.call_later(T.pc(k), "Server_Unstuck", 0.0)


def c_ask():
    said(0, "Gardiyan peşindeyken olmaz")
    said(1, "Önce kendine gel")


def s_night():
    no_guards()
    S["day"] = T.gs(0).get_editor_property("current_day")
    T.gm().advance_phase()
    T.gm().advance_phase()


def c_night():
    T.check("it is night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase")))
    T.check("saved at night", T.gm().save_island_now())
    saves = unreal.RY_SaveSubsystem.get_save_subsystem(T.world(0))
    day = saves.get_save_summary().day
    T.check("saved at night it goes on with the next morning (day %d)" % day, day == S["day"] + 1)


def whole():
    if "-RYLoadSave" in unreal.SystemLibrary.get_command_line():
        return [(4.0, c_loaded), (0.1, s_near), (0.4, s_tased), (0.4, s_ask), (0.6, c_ask), (0.3, s_night), (1.5, c_night)]
    return ([(3.0, s_stuck), (1.5, lambda: T.shot(1, "menu")), (1.0, pressed), (1.0, c_refused), (6.0, c_unstuck), (0.4, c_wait)]
            + OKEY + TUK + FISH + DRUM + [(0.1, s_world), (3.0, s_lay_host), (1.5, s_save)] + CELL)


T.run("g175_technical", whole())
