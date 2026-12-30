"""
G-347: the power line on the map as Tools/Blender/roadside_g36.json has it: poles moved, spare ones taken away; the turbine and the wires only change their model.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_powerline_g347.py [import] [map]"
Models: Tools/Blender/build_roadside_g36_posts.py -- turbine posts
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_roadside_g36 as road  # noqa: E402

NAME = "MapV2_PowerPole_%02d"


def log(m):
    unreal.log_warning("VV [G347] " + m)


def do_import():
    tex = {k: road.texture("T_Road_Turbine_" + k) for k in ("BC", "N", "ORM")}
    road.instance("MI_Road_Turbine", unreal.load_asset(road.DORM + "M_Dorm_Baked"), tex)
    road.do_import(["SM_WindTurbine", "SM_WindTurbine_Rotor", "SM_PowerWires"])


def do_map():
    unreal.EditorLoadingAndSavingUtils.load_map(road.MAP)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = {a.get_actor_label(): a for a in sub.get_all_level_actors()}
    want = {NAME % int(k): v for k, v in road.PLAN["poles"].items()}
    for n in [n for n in acts if n.startswith(NAME[:-4])]:
        if n not in want:
            sub.destroy_actor(acts[n])
            log("gone: " + n)
            continue
        x, y, z, yaw = want[n]
        a, p = acts[n], acts[n].get_actor_location()
        if (p - unreal.Vector(x, y, z)).length() > 1 or abs(a.get_actor_rotation().yaw - yaw) > 0.5:
            a.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(roll=0, pitch=0, yaw=yaw), False, True)
            log("%s from %.0f %.0f to %.0f %.0f %.0f" % (n, p.x, p.y, x, y, z))
    log("missing: %s" % [n for n in want if n not in acts])
    log("map saved: %s" % unreal.EditorLoadingAndSavingUtils.save_map(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), road.MAP))


if __name__ == "__main__":
    steps = [a for a in sys.argv[1:] if a in ("import", "map")] or ["import", "map"]
    if "import" in steps:
        do_import()
    if "map" in steps:
        do_map()
