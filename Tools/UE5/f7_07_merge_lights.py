# F7-07, second pass - brings the light actors placed in Map_Island_Main from 35 down to 19 (run in the full editor,
# the map is saved). Lights a few metres apart become one light at their midpoint with a wider radius; two decorative
# lights (the reserved club under the pier, the black market lantern) go, their lanterns keep their glowing glass.
# The bridge keeps the F2-12 hanging lanterns (emissive, no light). Nothing casts shadows (F7-07 first pass).
# UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/f7_07_merge_lights.py" -unattended -RenderOffscreen -nosplash -nosound
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MAP = "/Game/Maps/Main/Map_Island_Main"
# kept light: (lights it replaces, new intensity, new radius); the kept light moves to the midpoint of the group
MERGE = {
    "Dorm_Boat_StripClub_Light_StagePink": (["Dorm_Boat_StripClub_Light_DiscoPurple"], 480.0, 1300.0),
    "Dorm_Light_Bridge_5": (["Dorm_Light_Bridge_2", "Dorm_Light_Bridge_7"], 520.0, 1900.0),
    "Dorm_Light_Checkpoint_Booth": (["Dorm_Light_Checkpoint_Porch", "Dorm_Light_Checkpoint_XRay"], 620.0, 1300.0),
    "Dorm_Light_Corridor_3": (["Dorm_Light_Corridor_1", "Dorm_Light_Porch"], 720.0, 1700.0),
    "RocketSilo_Light_CavernL": (["RocketSilo_Light_CavernR"], 650.0, 1450.0),
    "RocketSilo_Light_Tunnel1": (["RocketSilo_Light_Tunnel2"], 520.0, 1200.0),
    "VolcanoMine_Light_Ext_L": (["VolcanoMine_Light_Ext_R"], 760.0, 1250.0),
    "VolcanoMine_Light_Sec_1": (["VolcanoMine_Light_Sec_2"], 540.0, 1200.0),
    "WorkFish_Light_ArchL": (["WorkFish_Light_PierTip"], 460.0, 1350.0),
    "WorkLog_Light_Sawmill1": (["WorkLog_Light_Sawmill2", "WorkLog_Light_Barrel"], 900.0, 1600.0),
}
REMOVE = ["Dorm_Pier_ReservedClub_Light", "Dorm_Boat_BlackMarket_LanternLight"]

unreal.EditorLoadingAndSavingUtils.load_map(MAP)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
by_label = {a.get_actor_label(): a for a in EAS.get_all_level_actors()}
lines, removed, merged = [], 0, 0


def light_of(a):
    c = a.get_components_by_class(unreal.LocalLightComponent) if a else []
    return c[0] if c else None


for keep, (others, lum, rad) in MERGE.items():
    k = by_label.get(keep)
    group = [k] + [by_label.get(o) for o in others]
    if not k or not all(group):
        lines.append("MISSING in group %s: %s" % (keep, [n for n, a in zip([keep] + others, group) if not a]))
        continue
    locs = [a.get_actor_location() for a in group]
    mid = unreal.Vector(sum(l.x for l in locs) / len(locs), sum(l.y for l in locs) / len(locs), sum(l.z for l in locs) / len(locs))
    k.set_actor_location(mid, False, False)
    c = light_of(k)
    c.set_editor_property("intensity", lum)
    c.set_editor_property("attenuation_radius", rad)
    c.set_editor_property("cast_shadows", False)
    for o in group[1:]:
        EAS.destroy_actor(o)
        removed += 1
    merged += 1
    lines.append("merged %s + %s -> %.0f %.0f %.0f, %.0f / %.0f cm" % (keep, ", ".join(others), mid.x, mid.y, mid.z, lum, rad))
for label in REMOVE:
    a = by_label.get(label)
    if a and light_of(a):
        EAS.destroy_actor(a)
        removed += 1
        lines.append("removed " + label)
    else:
        lines.append("MISSING " + label)
placed = [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.Light) and not isinstance(a, unreal.DirectionalLight)]
saved = unreal.EditorLoadingAndSavingUtils.save_map(unreal.EditorLevelLibrary.get_editor_world(), MAP)
lines.insert(0, "merged %d groups, removed %d lights, placed light actors now %d, map saved %s" % (merged, removed, len(placed), saved))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_07_merge.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
