"""
G-101: the lights placed on the island itself (Map_Island_Main; the target of F7-07 is fewer than 20, sun and moon not counted).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/lights_g101.py [fix=1]"
Prints the lights of every level that the editor opens with the island. fix=1 takes out the two lamps of the old casino and club decks
(the game has hidden them since G-50, the new ships bring their own) and saves the map. Can run again.
"""
import sys

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
GONE = ("Dorm_Boat_Casino_Lamp_2", "Dorm_Boat_StripClub_Light_StagePink")


def log(m):
    unreal.log_warning("VV " + m)


def count():
    rows = {}
    for a in EAS.get_all_level_actors():
        if isinstance(a, unreal.Light) and not isinstance(a, unreal.DirectionalLight):
            rows.setdefault(a.get_outermost().get_name().split("/")[-1], []).append("%s (%s)" % (a.get_actor_label(), a.get_name()))
    for level, names in sorted(rows.items()):
        log("%s: %d placed lights: %s" % (level, len(names), ", ".join(sorted(names))))


unreal.EditorLoadingAndSavingUtils.load_map(MAP)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
count()
if "fix=1" in sys.argv:
    old = [a for a in EAS.get_all_level_actors() if a.get_actor_label() in GONE and isinstance(a, unreal.PointLight)]
    for a in old:
        EAS.destroy_actor(a)
    if old:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        log("taken out: %d, map saved: %s" % (len(old), unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)))
        count()
log("done")
