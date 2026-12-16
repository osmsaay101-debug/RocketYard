# F7-11 - stops the night auto exposure from brightening the dark island so far that whatever a flashlight hits turns
# white. Sets a lower limit on the auto exposure of Map_Island_Main's unbound post-process volume (run in the full
# editor, the map is saved). This project reads the exposure limits as scene luminance (the "extend default luminance
# range" setting is off): the engine default lower limit 0.03 let the night be brightened about 270 times; 1.0 keeps
# day views unchanged (their luminance is far above it) and the night dark enough that lit surfaces keep their colours.
# UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/f7_11_night_exposure.py" -unattended -RenderOffscreen -nosplash -nosound
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MAP = "/Game/Maps/Main/Map_Island_Main"
MIN_BRIGHTNESS = 1.0

unreal.EditorLoadingAndSavingUtils.load_map(MAP)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lines = []
for v in [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume)]:
    if not v.get_editor_property("unbound"):
        continue
    st = v.get_editor_property("settings")
    before = (st.get_editor_property("override_auto_exposure_min_brightness"), st.get_editor_property("auto_exposure_min_brightness"))
    st.set_editor_property("override_auto_exposure_min_brightness", True)
    st.set_editor_property("auto_exposure_min_brightness", MIN_BRIGHTNESS)
    v.set_editor_property("settings", st)
    after = (st.get_editor_property("override_auto_exposure_min_brightness"), st.get_editor_property("auto_exposure_min_brightness"))
    lines.append("%s: min brightness %s -> %s" % (v.get_actor_label(), before, after))
lines.append("saved %s" % unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
out = os.path.join(ROOT, "Saved", "AssetAudit", "f7_11_night_exposure.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
