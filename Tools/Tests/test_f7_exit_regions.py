# F7 exit test - the check page: the same places of Map_Island_Main by day and by night, one screenshot each, for the
# style-guide check by the 3 developers (docs/F7_KONTROL_SAYFASI.md). Places: the F2-12 night views, the F7-07 views
# (mine, dorm corridor, bridge and checkpoint, logging camp, fishing pier, mine entrance), and the farm seen from above
# its edge (a scene capture without the HUD: from a player's eye the corn fills the picture).
#   PIE_PLAYERS=2 bash Tools/Tests/run_pie_test.sh Tools/Tests/test_f7_exit_regions.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
V = unreal.Vector
VIEWS = [
    ("pier", V(15650, -14900, 450), V(21500, -14900, 260)),
    ("boats_from_pier_end", V(23350, -14900, 450), V(19000, -14900, 260)),
    ("boats_from_shore", V(15350, -14450, 450), V(19500, -14700, 260)),
    ("guard_ship", V(3100, -6800, 450), V(5650, -6800, 250)),
    ("rocket_site", V(-900, 10000, 450), V(-1800, 10000, 300)),
    ("mine_layer1", V(-1800, 3200, -160), V(-1800, 4400, -200)),
    ("dorm_corridor", V(12150, -16700, 640), V(12150, -18200, 600)),
    ("bridge_checkpoint", V(2600, -14300, 700), V(6600, -14400, 600)),
    ("logging_camp", V(-1200, -4600, 700), V(-2000, -3200, 650)),
    ("fishing_pier", V(-8300, -7000, 500), V(-9700, -7000, 300)),
    ("volcano_mine_door", V(-1800, -1400, 900), V(-1800, 0, 780)),
]


def go(view):
    name, stand, target = view

    def f():
        pawn = G.get_player_controller(T.world(0), 0).get_controlled_pawn()
        pawn.admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, True)
        unreal.RYTestLibrary.move_later(pawn, stand, 0.0)
        T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(stand, target))
    return f


def aim(view):
    name, stand, target = view

    def f():
        eye = T.pawn(0).get_actor_location() + V(0, 0, 60)
        T.pc(0).set_control_rotation(unreal.MathLibrary.find_look_at_rotation(eye, target))
    return f


def phase_is(word):
    return lambda: T.check(word.lower(), word in str(T.gs(0).get_editor_property("current_phase")),
                           str(T.gs(0).get_editor_property("current_phase")))


FARM = V(-6780, -11800, 200)   # the middle of the farm (where its light hangs)


def farm(tag):
    return lambda: T.capture(0, V(FARM.x - 2600, FARM.y - 2600, FARM.z + 1300), FARM, "x_%s_%02d_farm" % (tag, len(VIEWS)))


def shots(tag):
    s = []
    for i, v in enumerate(VIEWS):
        s += [(0.5, go(v)), (1.5, aim(v)), (2.0, (lambda n: lambda: T.shot(0, n))("%s_%02d_%s" % (tag, i, v[0])))]
    return s + [(1.0, farm(tag))]


steps = [(3.0, phase_is("DAY"))] + shots("day")
steps += [(0.2, lambda: T.gm().advance_phase()), (0.5, lambda: T.gm().advance_phase()), (3.0, phase_is("NIGHT"))] + shots("night")
steps += [(2.0, lambda: None)]
T.run("f7_exit_regions", steps)
