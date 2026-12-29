# G-291, G-293, G-306 - the first steps at the top right: each player has his own, a step goes when the thing is done, [Caps Lock] puts the
# card away; a basket is taken and put down with [E], the arm wrestling stool is [F].
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g291_guide.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, CAT = unreal.Vector, unreal.ItemCategory
S = {}


def guide(k):
    return T.hud(k).get_guide()


def seen(k):
    return str(guide(k).get_shown_step())


def done(k):
    return str(guide(k).get_done_steps()).split(",")


def srv(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def put(k, where):
    unreal.RYTestLibrary.move_later(srv(k), where, 0.0)
    if k:
        unreal.RYTestLibrary.move_later(T.pawn(k), where, 0.0)


def step(k):
    put(k, T.pawn(k).get_actor_location() + V(0, 300 if S.setdefault("way%d" % k, 0) % 2 == 0 else -300, 5))
    S["way%d" % k] += 1


def look(k, target):
    T.pc(k).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(T.pawn(k).get_actor_location() + V(0, 0, 64), target))


def item(name, cat):
    it = unreal.InventoryItemData()
    for n, v in dict(item_id=name, display_name=name, category=cat, quantity=1, base_value=10, quota_value=1).items():
        it.set_editor_property(n, v)
    return it


def key(k, name):
    unreal.RYTestLibrary.press_game_key(T.pc(k), name)


def says(k, want, what):
    T.check(what, seen(k) == want, "shown '%s', done %s; the other one '%s'" % (seen(k), done(k), seen(1 - k)))


def s_new():
    for k in (0, 1):
        guide(k).start_over()


def c_new():
    says(0, "Walk", "the host starts with walking")
    says(1, "Walk", "so does the guest")
    T.shot(0, "walk")


def c_walked():
    says(1, "Work", "the guest has walked: the work")
    says(0, "Walk", "the host has not: he is still told to walk")
    T.shot(1, "work")


def c_goods():
    says(1, "Quota", "he holds a stone: the quota")
    T.shot(1, "quota")


def s_box():
    put(1, T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location() + V(170, 60, 90))


def aim_box():
    look(1, T.actors(0, unreal.QuotaDropoffActor)[0].get_actor_location() + V(0, 0, 25))


def c_paid():
    T.check("the quota step is done by handing over", "Quota" in done(1), str(done(1)))
    T.check("the host's own list is still empty", done(0) == [""], str(done(0)))
    srv(1).get_stash_component().add_contraband_item(item("GoldWatch", CAT.CONTRABAND))


def c_hide():
    says(1, "Hide", "contraband in the bag")
    T.shot(1, "hide")
    key(0, "CapsLock")


def c_closed():
    T.check("Caps Lock puts the host's card away", seen(0) == "", seen(0))
    says(1, "Hide", "the guest keeps his")
    key(0, "CapsLock")


def c_back():
    T.check("pressed again it is back", seen(0) == "Walk", seen(0))
    T.pc(0).server_debug_advance_phase()


def c_evening():
    says(1, "Evening", "the evening goes first")
    T.shot(1, "evening")
    put(1, V(12800, -14900, 400))


def c_dorm():
    T.check("over the bridge: done", "Evening" in done(1), "%s at %s" % (done(1), T.pawn(1).get_actor_location()))
    T.pc(0).server_debug_advance_phase()


def s_boats():
    unreal.RYTestLibrary.call_boats_for_test(T.world(0), ["BlackMarket", "Mafia"])


def c_night():
    T.check("smuggled in: done", "Hide" in done(1), str(done(1)))
    says(1, "Night", "the night")
    T.shot(1, "night")
    put(1, V(15500, -14900, 400))


def c_pier():
    T.check("on the pier: done", "Night" in done(1), "%s at %s" % (done(1), T.pawn(1).get_actor_location()))
    says(1, "Market", "the black market")
    T.shot(1, "market")


def docked():
    return T.actors(1, unreal.BlackMarketShipBase)[0].get_editor_property("is_docked")


def c_market():
    T.check("the shop has been open: done", "Market" in done(1), str(done(1)))
    T.shot(1, "trade")
    T.check("no card over a window", seen(1) == "", seen(1))


# ---- the keys
def s_basket():
    T.pc(1).close_all_windows()
    at = T.pawn(0).get_actor_location()
    S["basket"] = unreal.RYTestLibrary.pop_basket_for_test(T.world(0), 3, at + V(110, 0, -50))


def aim_basket():
    look(0, S["basket"].get_actor_location())


def held():
    return T.pawn(0).get_carry_component().get_carried_actor()


def c_basket():
    T.check("[E] takes the basket", held() == S["basket"], str(held()))


def c_down():
    T.check("[E] puts it down", held() is None, str(held()))
    t = T.actors(0, unreal.ArmWrestleTable)[0]
    S["table"] = t
    T.pawn(0).get_stash_component().add_personal_coins(500)
    T.log("the table says: %s" % t.get_interact_prompt())
    put(0, t.get_actor_transform().transform_location(V(-150, 0, 110)))


def aim_table():
    look(0, S["table"].get_actor_location() + V(0, 0, 40))


def sits():
    return T.pawn(0).get_tactile_component().get_active_station()


def c_not_e():
    T.check("[E] does not sit down at the arm wrestling", sits() is None, str(sits()))


def c_sits():
    T.check("[F] sits down", sits() == S["table"], str(sits()))
    T.shot(0, "stool")


def c_up():
    T.check("[F] gets up", sits() is None, str(sits()))


T.run("g291_guide", [
    (2.0, s_new), (1.0, c_new), (0.5, lambda: unreal.RYTestLibrary.call_later(T.pawn(1).get_component_by_class(unreal.COMP_PrisonerTools), "Server_EquipToolSlot 0", 0.0))] + [(0.5, lambda: step(1)) for _ in range(5)] + [(2.6, c_walked),
    (0.2, lambda: srv(1).get_stash_component().add_legal_item(item("Stone", CAT.LEGAL_QUOTA))), (3.0, c_goods),
    (0.2, s_box), (1.0, aim_box), (0.4, lambda: key(1, "E")), (3.0, c_paid), (2.5, c_hide), (1.0, c_closed), (1.0, c_back),
    (2.0, c_evening), (3.0, c_dorm), (1.0, s_boats), (6.0, c_night), (3.5, c_pier), ("until", 60, docked, "the ship is in"), (0.5, lambda: T.open_trade(1, T.actors(1, unreal.BlackMarketShipBase)[0])), (2.0, c_market),
    (0.5, s_basket), (1.0, aim_basket), (0.4, lambda: key(0, "E")), (1.2, c_basket), (0.2, lambda: key(0, "E")), (1.2, c_down),
    (1.0, aim_table), (0.4, lambda: key(0, "E")), (1.0, c_not_e), (0.4, lambda: key(0, "F")), (1.5, c_sits), (0.4, lambda: key(0, "F")), (1.5, c_up)])
