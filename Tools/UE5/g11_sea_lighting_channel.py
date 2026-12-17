# G-11 - the sea in front of the dorm pier no longer turns cyan at night. The ocean (Ocean_Water) is lit only by
# lighting channel 1, which only the sun and the moon (the directional lights) light besides their channel 0. Pier
# lamps, boat lights and flashlights (channel 0) no longer light the turquoise water itself, so it stays dark blue
# and the lamps show as reflections on it. The sky light lights every channel, so day and evening keep their colour.
# UnrealEditor.exe RocketYard.uproject "-ExecCmds=py <abs>/Tools/UE5/g11_sea_lighting_channel.py" -unattended -RenderOffscreen -nosplash -nosound
import os, unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main/Map_Island_Main")
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lines = []
for a in EAS.get_all_level_actors():
    if a.get_actor_label() == "Ocean_Water":
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            c.modify()
            c.set_lighting_channels(False, True, False)
            lines.append("%s: lighting channel 1 only" % a.get_actor_label())
    if isinstance(a, unreal.DirectionalLight):
        for c in a.get_components_by_class(unreal.DirectionalLightComponent):
            c.modify()
            c.set_lighting_channels(True, True, False)
            lines.append("%s: lighting channels 0 and 1" % a.get_actor_label())
lines.append("saved %s" % unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))
out = os.path.join(ROOT, "Saved", "AssetAudit", "g11_sea_lighting_channel.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write("\n".join(lines) + "\n")
unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
