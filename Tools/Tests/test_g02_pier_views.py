# Rocket Yard - G-02 pictures and the casino ship's parts: the dorm pier by day (empty), and at night with the
# night's two boats moored (one of them the black market). The casino ship's lamp sails (hides) with the ship.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g02_pier_views.py   (pictures in the report folder)
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
EYE = V(15350, -14450, 450)
LOOK = V(18150, -15000, 200)
EYE_HIGH = V(18150, -10200, 2400)
LOOK_HIGH = V(18150, -14900, 0)


def st(v):
    return str(v.get_voyage_state()).split(".")[-1].split(":")[0].strip().upper()


def all_voyages(k):
    out = {}
    for b in T.actors(k, unreal.PirateBoatBase):
        if b.voyage.get_num_boat_actors() > 0:
            out[str(b.get_boat_id())] = b.voyage
    for m in T.actors(k, unreal.BlackMarketShipBase):
        out["BlackMarket"] = m.voyage
    for c in T.actors(k, unreal.CasinoShipBase):
        out["Casino"] = c.voyage
    return out


def s_day():
    c = T.actors(0, unreal.CasinoShipBase)[0].voyage
    labels = [a.get_actor_label() if hasattr(a, "get_actor_label") else a.get_name() for a in c.get_boat_actors()]
    T.log("casino ship parts: %s" % labels)
    # G-101: the lamps are the hull's own (G-50), the old deck's lamp is no longer in the map
    lamps = [x.get_name() for x in c.get_lead_boat_actor().get_components_by_class(unreal.PointLightComponent) if x.get_name().startswith("G50_Lamp")]
    T.check("the casino ship's lamps sail with it %s" % lamps, len(lamps) >= 2)
    hidden = all(a.get_editor_property("hidden") for a in c.get_boat_actors()) and not c.is_boat_shown()
    T.check("the casino ship and its lamp are hidden (until G-09)", hidden)
    for k in (0, 1):
        shown = [n for n, v in all_voyages(k).items() if v.is_boat_shown()]
        T.check("%s: day, no boat at the pier %s" % (T.side(k), shown), not shown)
    T.capture(0, EYE, LOOK, "day_empty_pier")
    T.capture(1, EYE_HIGH, LOOK_HIGH, "day_empty_pier_above_client")


def s_night():
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 3.0)
    for m in T.actors(0, unreal.BlackMarketShipBase):
        m.voyage.set_editor_property("arrive_seconds", 3.0)
    T.gm().advance_phase()
    T.gm().advance_phase()


def moored():
    ids = [str(x) for x in T.gs(0).get_editor_property("active_night_boat_ids")]
    v = all_voyages(1)
    return len(ids) == 2 and all(st(v[n]) == "DOCKED" for n in ids)


def s_night_shots():
    ids = [str(x) for x in T.gs(0).get_editor_property("active_night_boat_ids")]
    T.log("tonight: %s" % ids)
    T.check("night: 2 boats moored on the client %s" % ids, moored())
    T.capture(0, EYE, LOOK, "night_two_boats")
    T.capture(1, EYE_HIGH, LOOK_HIGH, "night_two_boats_above_client")


steps = [(4.0, s_day), (2.0, lambda: None), (0.3, s_night), ("until", 40.0, moored, "both boats moored"), (2.0, s_night_shots), (2.0, lambda: None)]
T.run("g02_pier_views", steps)
