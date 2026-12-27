# G-205, G-206, G-224 - The search at the live X-ray with two players on the island: the host and then the guest are stopped at the gate, the way is shut on both
# machines, the guard comes with the detector; with a good hand he keeps everything; one lost pocket costs what is in it, a second one everything and a shock. Pictures of his own view and of what others see.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g205_xray_search.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V, L, G = unreal.Vector, unreal.RYTestLibrary, unreal.GameplayStatics
S = {}
ARCH = V(3515, -14290, 525)


def spc(k):
    return G.get_player_controller(T.world(0), k)


def spawn(k):
    return spc(k).get_controlled_pawn()


def stash(k):
    return spawn(k).get_editor_property("stash_component")


def carried(k):
    return sum(i.quantity for i in stash(k).get_editor_property("secret_stash"))


def diamonds(n):
    it = unreal.InventoryItemData()
    for name, v in (("item_id", "Diamond"), ("display_name", "Elmas"), ("category", unreal.ItemCategory.CONTRABAND), ("base_value", 120), ("quota_value", 1), ("quantity", n)):
        it.set_editor_property(name, v)
    return it


def search(k):
    a = [s for s in T.actors(k, unreal.XRaySearch)]
    return a[0] if a else None


def shut(k):
    """Is the arch shut on this machine?"""
    s = search(k)
    return bool(s) and s.get_component_by_class(unreal.BoxComponent).get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION


def ready():
    gate = T.actors(0, unreal.BridgeDetectorGate)[0]
    S["gate"] = gate
    S["trig"] = gate.get_editor_property("detector_trigger").get_world_location()
    near = sorted(T.actors(0, unreal.AI_GuardPatrol), key=lambda g: (g.get_actor_location() - S["trig"]).length())
    S["guard"] = near[0]
    for g in near[1:]:
        if (g.get_actor_location() - S["trig"]).length() < 6000:
            g.set_actor_location(g.get_actor_location() + V(0, 40000, 0), False, True)
    T.log("gate %s, its guard %s at %s" % (gate.get_actor_location(), near[0].get_name(), near[0].get_actor_location()))


def go(k, n, bot):
    """From the bridge into the arch with n diamonds; the guard five steps behind him"""
    def step():
        S["gate"].reset_daily_checks()
        other = spawn(1 - k)
        L.move_later(other, V(3950, -14480, 500), 0.0)
        stash(k).confiscate_contraband()
        stash(k).add_contraband_item(diamonds(n))
        T.pawn(k).get_tactile_component().debug_set_task_bot(bot)
        S["guard"].set_actor_location(V(4300, -14200, 500), False, True)
        L.move_later(spawn(k), V(3680, -14290, 500), 0.0)
        L.move_later(spawn(k), V(3560, -14290, 500), 0.35)
        S["k"], S["n"] = k, n
    return step


def began():
    return search(0) is not None and search(1) is not None


def c_began():
    k = S["k"]
    T.check("%s: stopped, the way is shut on both machines" % T.side(k), shut(0) and shut(1), "")
    T.check("%s: he keeps his things for now, does not walk" % T.side(k), carried(k) == S["n"] and T.pc(k).is_move_input_ignored(), "%d" % carried(k))


def scanning():
    s = search(0)
    return s and s.get_state() == unreal.XRaySearch.SCANNING if hasattr(unreal.XRaySearch, "SCANNING") else bool(T.pawn(S["k"]).get_tactile_component()) and spawn(S["k"]).get_tactile_component().debug_server_task_state() != ""


def at(along):
    return lambda: search(S["k"]) is not None and search(S["k"]).get_along() >= along


def look(name):
    """His own screen (the host's window), and from the side as the other one sees it"""
    def step():
        k = S["k"]
        if k == 0:
            T.shot(0, name + "_own")
        p, g = T.pawn(k), search(1 - k).get_guard() if search(1 - k) else None
        me = [a for a in T.actors(1 - k, unreal.CH_Prisoner) if (a.get_actor_location() - spawn(k).get_actor_location()).length() < 90][0]
        mid = me.get_actor_location()
        if g:
            mid = (mid + g.get_actor_location()) * 0.5
            T.log("%s: guard %.0f cm from him, along %.2f / %.2f" % (name, (g.get_actor_location() - me.get_actor_location()).length(), search(0).get_along(), search(1).get_along()))
        T.capture(1 - k, mid + V(70, 150, 35), mid + V(0, 0, 0), name + "_side")
        T.capture(1 - k, mid + V(-20, -130, 30), mid + V(0, 0, 0), name + "_left")
    return step


def over():
    return not shut(0) and not shut(1)


def c_over(clean):
    def step():
        k = S["k"]
        if clean:
            T.check("%s: he got through with everything" % T.side(k), carried(k) == S["n"], "%d of %d" % (carried(k), S["n"]))
        else:
            T.check("%s: caught, everything he had is gone" % T.side(k), carried(k) == 0, "%d" % carried(k))
        T.check("%s: the way is open on both machines" % T.side(k), over(), "")
    return step


def c_shock(wanted):
    def step():
        k = S["k"]
        T.check("%s: %s" % (T.side(k), "the shock" if wanted else "no shock for one pocket"), spawn(k).is_tased == wanted and T.pawn(k).is_tased == wanted, "")
    return step


def c_free():
    k = S["k"]
    T.check("%s: he walks again" % T.side(k), not T.pc(k).is_move_input_ignored(), "")


def round_(k, n, clean, pictures):
    name = "%s_%s" % (T.side(k), "clean" if clean else "caught")
    out = [(1.0, go(k, n, clean)), ("until", 5.0, began, "%s is stopped" % name), (0.5, c_began), (0.0, look(name + "_0_coming")),
           ("until", 20.0, at(0.15), "%s: the detector is at him" % name)]
    if pictures:
        for i in range(3):
            out += [("until", 8.0, at(i + 0.45), "%s pocket %d" % (name, i + 1)), (0.0, look("%s_%d" % (name, i + 1)))]
    out += [("until", 45.0, over, "%s: it is over" % name), (0.1, c_over(clean))]
    out += [(1.0, c_shock(not clean and n > 1))]
    return out if not clean and n > 1 else out + [(1.0, c_free)]


T.run("g205_xray_search", [(4.0, ready)] + round_(0, 3, True, True) + [(3.0, lambda: None)] + round_(1, 2, True, False) + [(3.0, lambda: None)] + round_(1, 1, False, False) +
      [(8.0, lambda: None)] + round_(0, 2, False, False))
