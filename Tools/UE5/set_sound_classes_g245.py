# G-245: every sound belongs to one of the sliders in the settings (Audio/RYVolumes). A new ambience, footstep or piece of music: run this again.
# Everything else is an effect by itself: DefaultSoundClassName in DefaultEngine.ini.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/set_sound_classes_g245.py"
import unreal

DEST = "/Game/Audio/Classes"
EAL, TOOLS = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
CLASSES = {}
for name in ("Ambience", "Effects", "Steps", "Music", "Voices"):
    path = "%s/SC_%s" % (DEST, name)
    if not EAL.does_asset_exist(path):
        TOOLS.create_asset("SC_" + name, DEST, unreal.SoundClass, unreal.SoundClassFactory())
        unreal.log_warning("VV %s %s" % (path, EAL.save_asset(path, False)))
    CLASSES[name] = unreal.load_asset(path)


def group(name):
    if name.startswith("AMB_") or name in ("SFX_Mine_GasLeak_Loop",):
        return "Ambience"
    if name.startswith("SFX_Step_"):
        return "Steps"
    if name.startswith("MUS_") or name.startswith("SFX_Radio_") or name == "SFX_DormRadio_Track":
        return "Music"
    return "Effects"


count = {}
for path in EAL.list_assets("/Game/Audio", True, False):
    sound = unreal.load_asset(path)
    if not isinstance(sound, unreal.SoundBase):
        continue
    wanted = group(sound.get_name())
    now = sound.get_editor_property("sound_class_object")
    count.setdefault((wanted, now.get_name() if now else "none"), []).append(sound.get_name())
    if now == CLASSES[wanted] or (wanted == "Effects" and now is None):
        continue
    sound.set_editor_property("sound_class_object", CLASSES[wanted])
    EAL.save_loaded_asset(sound, False)
for key, names in count.items():
    unreal.log_warning("VV %s: %d (%s)" % (key, len(names), ", ".join(names[:4])))
