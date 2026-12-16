# F7-07 - trims the lights placed in Map_Island_Main (run in the full editor, the map is saved):
#  - merges light clusters into one brighter light: the 3 mine layers had 5 lights each (centre + 4 at 6.5 m), now the
#    centre one covers the layer; 3 casino lamps -> the middle one; 4 dorm corridor lights -> 2; strip club 4 -> 2;
#    the fishing arch had two lights at the same spot;
#  - no placed light casts shadows any more (search lights, silo, mine tunnel).
# UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/f7_07_trim_map_lights.py" -unattended -RenderOffscreen -nosplash -nosound
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MAP = "/Game/Maps/Main/Map_Island_Main"
REMOVE = ["K1_MineLayerLight_L%d_%s" % (l, d) for l in (1, 2, 3) for d in "NSEW"] + [
    "WorkFish_Light_ArchR", "Dorm_Light_Corridor_2", "Dorm_Light_Corridor_4",
    "Dorm_Boat_StripClub_Light_BowWarm", "Dorm_Boat_StripClub_Light_BarGold",
    "Dorm_Boat_Casino_Lamp_1", "Dorm_Boat_Casino_Lamp_3"]
# label: (intensity, attenuation radius) for the lights that now cover their removed neighbours
WIDEN = {"K1_MineLayerLight_L%d_C" % l: (1100.0, 1900.0) for l in (1, 2, 3)}
WIDEN.update({"Dorm_Boat_Casino_Lamp_2": (1000.0, 1500.0), "Dorm_Light_Corridor_1": (420.0, 1300.0),
              "Dorm_Light_Corridor_3": (420.0, 1300.0), "Dorm_Boat_StripClub_Light_StagePink": (330.0, 1200.0),
              "Dorm_Boat_StripClub_Light_DiscoPurple": (220.0, 1200.0)})

unreal.EditorLoadingAndSavingUtils.load_map(MAP)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lines, removed, widened, unshadowed = [], 0, 0, 0
actors = EAS.get_all_level_actors()
by_label = {a.get_actor_label(): a for a in actors}
for label in REMOVE:
    a = by_label.get(label)
    if a and a.get_components_by_class(unreal.LightComponent):
        EAS.destroy_actor(a)
        removed += 1
        lines.append("removed " + label)
    else:
        lines.append("MISSING " + label)
for label, (lum, rad) in WIDEN.items():
    a = by_label.get(label)
    comps = a.get_components_by_class(unreal.LocalLightComponent) if a else []
    for c in comps:
        c.set_editor_property("intensity", lum)
        c.set_editor_property("attenuation_radius", rad)
        widened += 1
        lines.append("widened %s -> %.0f / %.0f cm" % (label, lum, rad))
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.LocalLightComponent):
        if c.get_editor_property("cast_shadows"):
            c.set_editor_property("cast_shadows", False)
            unshadowed += 1
            lines.append("shadow off " + a.get_actor_label())
saved = unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), MAP)
lines.insert(0, "removed %d, widened %d, shadows off %d, map saved %s" % (removed, widened, unshadowed, saved))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_07_trim.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
