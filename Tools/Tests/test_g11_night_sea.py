# Rocket Yard - G-11: at night the sea in front of the dorm pier stays dark blue.
# The cyan came from the trader boats' night looks: a 8000-9000 lm light a few cm over the water at each hull, and their
# bulbs and lights stayed on the empty pier while the boat was away (they belong to the trader, not to the hidden
# map boat).
# - Night, from the shore (the G-01 view): every boat that is away shows none of its night-look parts or lights,
#   on the server and on the client.
# - No light sits at the waterline (under 2 m) near the pier.
# - The ocean is lit only by lighting channel 1, which the sun and the moon light: pier lamps, boat lights and
#   flashlights (channel 0) no longer light the turquoise water itself, they show as reflections on it.
# - Pictures: the empty pier at night, then all four boats moored.
# Run: Tools/Tests/run_pie_test.sh Tools/Tests/test_g11_night_sea.py

import unreal, sys, os
sys.path.append(os.path.dirname(__file__))
from ry_pie import *

V = unreal.Vector
SHORE, SHORE_LOOK = V(15350, -14450, 450), V(19500, -14700, 260)
PIER = V(20000, -14900, 150)


def setup():
    for k in (0, 1):
        pawn(k).admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        pc(k).set_ignore_look_input(True)
        pc(k).set_ignore_move_input(True)
    gm().advance_phase()
    gm().advance_phase()
    unreal.RYTestLibrary.move_later(pawn(0), SHORE, 0.0)
    unreal.RYTestLibrary.move_later(pawn(1), V(15350, -14150, 450), 0.0)
    pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(SHORE + V(0, 0, 60), SHORE_LOOK))


def attached_extras(boat):
    """Components of the trader (bulbs, lights) attached to its map boat."""
    lead = boat.voyage.get_lead_boat_actor()
    if not lead or not lead.root_component:
        return []
    return [c for c in lead.root_component.get_children_components(True) if c.get_owner() != lead]


def shown(c):
    return c.is_visible() and not c.get_editor_property("hidden_in_game")


def check_away(label):
    def f():
        for k in (0, 1):
            for b in actors(k, unreal.PirateBoatBase):
                v = b.voyage
                if v.get_num_boat_actors() == 0:
                    continue
                parts = attached_extras(b)
                if not parts:
                    continue  # the strip club has no night look of its own (its neon is on the map boat)
                lit = [c for c in parts if shown(c)]
                if v.is_boat_shown():
                    log("%s %s: boat shown (%s), %d night-look parts" % (side(k), b.get_name(), v.get_voyage_state(), len(parts)))
                    continue
                check("%s %s: %s is away, none of its %d night-look parts or lights shows" % (label, side(k), b.get_name(), len(parts)),
                      not lit, "%d shown" % len(lit))
    return f


def check_waterline():
    for k in (0, 1):
        low = []
        for a in actors(k, unreal.Actor):
            for c in a.get_components_by_class(unreal.LocalLightComponent):
                p = c.get_world_location()
                if shown(c) and p.z < 200 and (p - PIER).length() < 8000:
                    low.append("%s z=%.0f %.0f lm" % (a.get_name(), p.z, c.get_editor_property("intensity")))
        check("%s: no light at the waterline near the pier" % side(k), not low, str(low))


def ch(c):
    lc = c.get_editor_property("lighting_channels")
    return (lc.get_editor_property("channel0"), lc.get_editor_property("channel1"), lc.get_editor_property("channel2"))


def check_channels():
    for k in (0, 1):
        sea = [c for a in actors(k, unreal.StaticMeshActor) for c in a.get_components_by_class(unreal.StaticMeshComponent)
               if c.get_material(0) and c.get_material(0).get_name() == "M_Map_StylizedOcean"]
        dirs = [c for a in actors(k, unreal.Actor) for c in a.get_components_by_class(unreal.DirectionalLightComponent)]
        check("%s: the ocean is lit by channel 1 only" % side(k), sea and all(ch(c) == (False, True, False) for c in sea), str([ch(c) for c in sea]))
        check("%s: the sun and the moon light channel 1 too" % side(k), len(dirs) >= 2 and all(ch(c)[1] for c in dirs), str([ch(c) for c in dirs]))


def all_arrive():
    for b in actors(0, unreal.PirateBoatBase):
        if b.voyage.get_num_boat_actors() > 0:
            b.voyage.start_arrive()


steps = [(4.0, setup), (6.0, check_away("night, empty pier:")), (0.5, check_waterline), (0.5, check_channels), (0.5, lambda: shot(0, "night_empty_pier")),
         (1.0, all_arrive), (30.0, check_away("all moored:")), (0.5, check_waterline), (0.5, lambda: shot(0, "night_all_moored")),
         (2.0, lambda: None)]
run("g11_night_sea", steps)
