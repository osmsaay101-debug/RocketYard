# G-288: 20 minutes of day, 1 of evening, 8 of night (DT_Economy). Two players: both machines count the same time, the sun and the
# moon follow it, the boats of the second night moor early, cast off before dawn, and the morning comes by itself.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

V = unreal.Vector
EB, EP = unreal.BoatVoyageState, unreal.DayPhase
S = {}


def left(k):
    return T.gs(k).get_phase_time_remaining()


def phase(k):
    return T.gs(k).get_editor_property("current_phase")


def lasts(what, want, seconds):
    def f():
        for k in (0, 1):
            T.check("%s: %s lasts %d s" % (T.side(k), what, seconds), phase(k) == want and seconds - 12 < left(k) <= seconds + 1, "%s %.0f %s" % (phase(k), left(k), T.text(k, "Txt_PhaseTimer")))
    return f


def go():
    T.gm().advance_phase()


def at(seconds):
    return lambda: T.gs(0).set_phase_time_remaining(seconds)


def look(name):
    return lambda: T.capture(0, V(13350.0, -15900.0, 1200.0), V(10600.0, -14600.0, 440.0), name)


def boats(k):
    all_ = T.actors(k, unreal.PirateBoatBase) + T.actors(k, unreal.BlackMarketShipBase)
    return [b for b in all_ if b.voyage.get_voyage_state() != EB.AWAY]


def states(k):
    return [str(b.voyage.get_voyage_state()) for b in boats(k)]


def moored():
    return all(len(boats(k)) == 2 and all(b.voyage.get_voyage_state() == EB.DOCKED for b in boats(k)) for k in (0, 1))


def none_tonight():
    T.check("no boat on the first night", not boats(0) and not boats(1), str(states(0)))


def moored_at():
    T.check("both boats moored early in the night", left(0) > 420, "%.0f s left, %s" % (left(0), states(0)))


def leaving():
    for k in (0, 1):
        T.check("%s: the boats cast off before dawn" % T.side(k), len(boats(k)) == 2 and all(b.voyage.get_voyage_state() == EB.LEAVING for b in boats(k)), "%.0f s left %s" % (left(k), states(k)))


steps = [(3.0, lambda: T.log("phase %s, %.0f s left" % (phase(0), left(0)))), (0.5, lasts("the day", EP.DAY, 1200)), (1.0, look("d1_morning")),
         (0.5, at(600)), (3.0, look("d2_noon")), (0.5, at(40)), (3.0, look("d3_sunset")),
         (1.0, go), (2.0, lasts("the evening", EP.EVENING_BRIDGE_CHECK, 60)), (1.0, look("e_evening")),
         (1.0, go), (3.0, lasts("the night", EP.NIGHT, 480)), (0.5, none_tonight), (0.5, look("n1_dusk")), (0.5, at(240)), (3.0, look("n2_midnight")),
         (1.0, go), (2.0, lasts("the second day", EP.DAY, 1200)), (0.5, go), (1.0, go), (2.0, lasts("the second night", EP.NIGHT, 480)),
         ("until", 60.0, moored, "both boats are moored on both machines"), (0.1, moored_at),
         (0.5, at(38)), (9.0, leaving), ("until", 45.0, lambda: phase(0) == EP.DAY and phase(1) == EP.DAY, "the morning comes by itself"),
         (2.0, lasts("the third day", EP.DAY, 1200)), (0.5, lambda: T.check("the boats are gone", not boats(0) and not boats(1), str(states(0))))]
T.run("g288_day_length", steps)
