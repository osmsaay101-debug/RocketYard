# G-269 - The panel beside the rocket only shows; everything it was opened for is done or said somewhere else. Host and client:
#   1) the site and its panel are nothing to press [E] at; no lamp burns on the first day; the panel stops a body
#   2) each place on the rocket says where its part is: to be ordered (with the price), on its way, in the cave
#   3) the rocket is finished: twelve green lamps and an amber one for each tied chair on both machines
#   4) without the panel to the launch: chair, red button (nothing happens from outside the rocket), "yes", countdown
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L, V, ML = unreal.RYTestLibrary, unreal.Vector, unreal.MathLibrary
S = {}


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def panel(k, x, y, z):
    return ML.transform_location(site(k).get_editor_property("console_mesh").get_world_transform(), V(x, y, z))


def rocket(x, y, z):
    pad = [c for c in site(0).get_components_by_class(unreal.SceneComponent) if c.get_name() == "PadRoot"][0]
    return ML.transform_location(pad.get_world_transform(), V(x, y, z))


def lit(k):
    return tuple(sum(1 for c in site(k).get_editor_property(n) if c.is_visible()) for n in ("panel_part_lamps", "panel_chair_lamps"))


def says(k, number):
    """What the place of this part tells the one who looks at it"""
    label = {1: "Ayaklar", 2: "Kuyruk"}[number]
    return next((t for t in (str(a.get_interact_prompt()) for a in T.actors(k, unreal.RocketFitSpot)) if label in t), "")


def look(k, name, eye, to):
    T.capture(k, panel(k, *eye), panel(k, *to), name, T.actors(k, unreal.CH_Prisoner))


def s_start():
    for k in (0, 1):
        T.check("[E] has nothing to do with the site, %s" % T.side(k), not unreal.SystemLibrary.does_implement_interface(site(k), unreal.InteractableInterface))
    T.check("no lamp burns on the first day", lit(0) == lit(1) == (0, 0), "%s %s" % (lit(0), lit(1)))
    h = unreal.SystemLibrary.capsule_trace_single_by_profile(T.world(0), panel(0, 160, 0, 95), panel(0, 0, 0, 95), 34.0, 88.0, "Pawn", False, [], unreal.DrawDebugTrace.NONE, True)
    c = h.to_tuple()[10] if h else None
    T.check("the panel stops a body", c is not None and c.get_name() == "ConsoleMesh", str(c and c.get_name()))
    S["order"] = [says(k, 1) for k in (0, 1)]
    T.check("a part nobody ordered: from whom and for how much", all("Kara Borsa" in t and "$" in t for t in S["order"]), str(S["order"]))
    T.pawn(1).set_actor_location(panel(1, 150, 0, 100), False, True)
    L.order_rocket_part_for_test(T.world(0), "RocketLegs", False)


def s_ordered():
    t = [says(k, 1) for k in (0, 1)]
    T.check("ordered: it comes with the helicopter", all("helikopter" in x for x in t), str(t))
    owned = list(T.gs(0).get_editor_property("rocket_parts_owned"))
    T.gs(0).set_editor_property("rocket_parts_owned", owned + ["RocketTail"])


def s_there():
    t = [says(k, 2) for k in (0, 1)]
    T.check("delivered: it is in the cave", all("yükten" in x for x in t), str(t))
    look(1, "panel_first_day", (190, 10, 130), (0, 0, 105))
    site(0).admin_complete_rocket()


def s_finished():
    tied = len(T.actors(0, unreal.RocketChair))                                    # one for each player, all tied down
    T.check("twelve parts and every tied chair burn on both machines", tied >= 2 and lit(0) == lit(1) == (12, tied), "%s %s, chairs %d" % (lit(0), lit(1), tied))
    S["button"] = T.actors(0, unreal.RocketLaunchButton)[0]
    # from the panel the button does nothing
    T.pawn(0).set_actor_location(panel(0, 130, 0, 100), False, True)
    L.call_later(S["button"], "Interact %s" % T.pc(0).get_path_name(), 0.3)


def shots():
    look(1, "panel_front", (190, 10, 130), (0, 0, 105))


def shots2():
    look(1, "panel_eye", (112, 5, 168), (-15, 0, 118))


def shots3():
    look(1, "panel_board", (45, 0, 158), (-20, 5, 146))
    T.check("the red button is not reached from the panel", not site(0).get_editor_property("launch_countdown_active"))


def shots4():
    look(1, "panel_side", (120, -200, 140), (0, 0, 95))
    T.pawn(0).set_actor_location(rocket(60, -60, 310), False, True)


def shots5():
    look(1, "panel_from_afar", (130, 420, 175), (-150, -150, 150))
    at = T.pawn(0).get_actor_location()
    chair = min(T.actors(0, unreal.RocketChair), key=lambda c: c.get_distance_to(T.pawn(0)))
    T.log("host at %s, chair %.0f cm away" % (at, chair.get_distance_to(T.pawn(0))))
    L.call_later(chair, "Interact %s" % T.pc(0).get_path_name(), 0.1)


def s_seated():
    T.check("he sits in a chair of the rocket", len(site(0).get_editor_property("seated_prisoners")) == 1)
    L.call_later(S["button"], "Interact %s" % T.pc(0).get_path_name(), 0.1)


def s_yes():
    T.pc(0).server_confirm_rocket_launch(site(0))


def s_counts():
    T.check("the countdown runs on both machines, nobody touched the panel", all(site(k).get_editor_property("launch_countdown_active") or site(k).get_editor_property("has_launched") for k in (0, 1)))


def s_gone():
    T.check("the rocket has left", site(0).get_editor_property("has_launched") and site(1).get_editor_property("has_launched"))


T.run("g269_rocket_panel", [(3.0, s_start), (1.5, s_ordered), (1.5, s_there), (3.0, s_finished), (4.0, shots), (2.5, shots2), (2.5, shots3), (2.5, shots4), (2.5, shots5),
                            (1.5, s_seated), (1.5, s_yes), (1.0, s_counts), (7.0, s_gone)])
