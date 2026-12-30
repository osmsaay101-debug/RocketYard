# G-319: how loud the game is when every slider in the settings stands at 100 %. The sliders (Audio/RYVolumes) work on top of this.
# Too loud or too quiet as a whole: change LEVEL and run it again, or change "Volume" in the sound classes in /Game/Audio/Classes.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/set_sound_level_g319.py"
import unreal

LEVEL = {"Ambience": 0.3, "Effects": 0.3, "Steps": 0.3, "Music": 0.3}  # about half as loud to the ear; the voices of the players stay at 1
EAL = unreal.EditorAssetLibrary

for name, level in LEVEL.items():
    sound_class = EAL.load_asset("/Game/Audio/Classes/SC_" + name)
    props = sound_class.get_editor_property("properties")
    before = props.get_editor_property("volume")
    props.set_editor_property("volume", level)
    sound_class.set_editor_property("properties", props)
    saved = EAL.save_loaded_asset(sound_class, False)
    now = sound_class.get_editor_property("properties").get_editor_property("volume")
    unreal.log_warning("VV %s %.2f -> %.2f saved %s" % (name, before, now, saved))

# loops that wait nearly silent until the tool bites: they must not be ended for being quiet
for path in ("/Game/Audio/Player/SFX_ChainSaw_Cut_Loop", "/Game/Audio/Player/SFX_SoilVacuum_Soil_Loop"):
    wave = EAL.load_asset(path)
    if wave and wave.get_editor_property("virtualization_mode") != unreal.VirtualizationMode.PLAY_WHEN_SILENT:
        wave.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT)
        unreal.log_warning("VV %s plays on when silent, saved %s" % (path, EAL.save_loaded_asset(wave, False)))
