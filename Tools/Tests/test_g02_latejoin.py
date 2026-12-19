# Rocket Yard - G-02 late join: the client leaves at night, the night's two boats moor (one of them the black market,
# which the first night always has), the client joins again and must see the same two boats moored at the pier,
# the rest away, the market open, and the same boat list. Then the morning: everything sails off on both machines.
# Also: with both lit boats moored, the visible local lights around the pier stay inside the F7-07 budget.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g02_latejoin.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

BM = "BlackMarket"
PIER = unreal.Vector(18150, -14900, 150)
S = {}


def gs(k):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def ids(k):
    return [str(x) for x in gs(k).get_editor_property("active_night_boat_ids")]


def st(v):
    return str(v.get_voyage_state()).split(".")[-1].split(":")[0].strip().upper()


def boats(k):
    out = {}
    for b in T.actors(k, unreal.PirateBoatBase):
        if b.voyage.get_num_boat_actors() > 0:
            out[str(b.get_boat_id())] = b.voyage
    for m in T.actors(k, unreal.BlackMarketShipBase):
        out[BM] = m.voyage
    for c in T.actors(k, unreal.CasinoShipBase):
        out["Casino"] = c.voyage
    return out


def s_night():
    T.gm().advance_phase()
    T.gm().advance_phase()
    S["ids"] = ids(0)
    T.log("tonight: %s" % S["ids"])
    T.check("the first night has 2 boats, one the black market %s" % S["ids"], len(S["ids"]) == 2 and BM in S["ids"])


def moored(k):
    b = boats(k)
    return all(n in b and st(b[n]) == "DOCKED" for n in S["ids"])


def c_server_moored():
    b = boats(0)
    T.check("server: both boats moored %s" % {n: st(b[n]) for n in S["ids"]}, moored(0))
    m = T.actors(0, unreal.BlackMarketShipBase)[0]
    T.check("server: the black market is open", m.get_editor_property("is_docked"))
    lights = []
    for a in T.actors(0, unreal.Actor):
        for c in a.get_components_by_class(unreal.LocalLightComponent):
            if c.is_visible() and not a.is_hidden_ed() and c.get_editor_property("intensity") > 0 \
               and (c.get_world_location() - PIER).length() < 9000:
                lights.append(a.get_name() + "." + c.get_name())
    T.log("visible local lights near the pier: %d %s" % (len(lights), lights))
    T.check("both lit boats moored: %d visible local lights near the pier (F7-07 budget < 20)" % len(lights), len(lights) < 20)


def c_rejoined():
    T.check("client: same boats tonight %s" % ids(1), ids(1) == S["ids"])
    b = boats(1)
    T.check("client: both boats moored after joining late %s" % {n: st(b[n]) for n in b}, moored(1))
    shown = sorted(n for n, v in b.items() if v.is_boat_shown())
    T.check("client: only tonight's boats are shown %s" % shown, shown == sorted(S["ids"]))
    m = T.actors(1, unreal.BlackMarketShipBase)[0]
    T.check("client: the black market is open", m.get_editor_property("is_docked"))


def s_morning():
    T.gm().advance_phase()


def c_morning():
    for k in (0, 1):
        b = boats(k)
        left = {n: st(v) for n, v in b.items() if st(v) not in ("LEAVING", "AWAY")}
        T.check("%s: morning, every boat sails off %s" % (T.side(k), left), not left)


def c_day_empty():
    for k in (0, 1):
        shown = [n for n, v in boats(k).items() if v.is_boat_shown()]
        T.check("%s: day, the pier is empty %s" % (T.side(k), shown), not shown)


steps = [(3.0, lambda: None), (0.3, s_night), (0.5, lambda: T.disconnect_client(1)),
         ("until", 60.0, lambda: moored(0), "both boats moored"), (0.5, c_server_moored),
         (0.5, lambda: T.reconnect_client(1)), ("until", 60.0, lambda: T.client_joined(1), "client joined again"),
         (3.0, c_rejoined), (0.3, s_morning), (1.0, c_morning), ("until", 60.0, lambda: not any(v.is_boat_shown() for v in boats(1).values()), "the client's pier is empty"),
         (0.5, c_day_empty)]
T.run("g02_latejoin", steps)
