"""F4-H1: clear the mine shaft column in Map_Cave_Interior.

The elevator shaft rises through the middle of the cave's central hall (level coordinates x 2900, y 0; the hall floor
hole is 280 x 280 cm since recarve_central_hall_shaft_f4_h1.py). Two decorative rail pieces ran straight over the hole
and a boulder pile reached into it, so riders on the rising cage hit them and fell (test_f4_04_elevator).
  - Cave_Rail_Hall_2 (x 2300..2900) and Cave_Rail_Hall_3 (x 2900..3500) are shortened to stop at the hole's edge
    (x 2755 and x 3045). The minecart track ends far before the hall (x -300..1650), so they carry nothing.
  - Cave_FloorBoulders_4 is moved 120 cm away from the shaft (y -210 -> -330).
Re-running it is safe: positions are absolute.
Run as a commandlet: UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=<abs path>
"""
import unreal

MAP = "/Game/Maps/TestMaps/Map_Cave_Interior"
RAIL_LEN = 600.0   # SM_Cave_RailStraight is 600 cm along x (pivot at the middle)
SHAFT_X, HOLE_HALF = 2900.0, 140.0


def log(m):
    unreal.log_warning("VV [F4H1] " + m)


def run():
    ls = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ac = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls.load_level(MAP)
    by_label = {a.get_actor_label(): a for a in ac.get_all_level_actors()}
    rails = {"Cave_Rail_Hall_2": (2300.0, SHAFT_X - HOLE_HALF - 5.0), "Cave_Rail_Hall_3": (SHAFT_X + HOLE_HALF + 5.0, 3500.0)}
    for label, (x0, x1) in rails.items():
        a = by_label[label]
        loc = a.get_actor_location()
        a.set_actor_location(unreal.Vector((x0 + x1) / 2.0, loc.y, loc.z), False, False)
        a.set_actor_scale3d(unreal.Vector((x1 - x0) / RAIL_LEN, 1.0, 1.0))
        log("%s now x %.0f..%.0f (scale %.3f)" % (label, x0, x1, (x1 - x0) / RAIL_LEN))
    b = by_label["Cave_FloorBoulders_4"]
    loc = b.get_actor_location()
    b.set_actor_location(unreal.Vector(loc.x, -330.0, loc.z), False, False)
    log("Cave_FloorBoulders_4 now at %s" % b.get_actor_location())
    ls.save_current_level()
    log("saved " + MAP)


run()
