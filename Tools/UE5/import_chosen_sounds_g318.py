# G-318: brings the sounds of Tools/Audio/build_chosen_sounds_g318.py into /Game/Audio under their old names and settings,
# and takes the forest wind and the night crickets out of the game (assets, and the silent wind emitters in the island map).
# G318_ONLY=<name>,<name> brings in only those files.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_chosen_sounds_g318.py"
import json
import os

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
KEEP = ("looping", "attenuation_settings", "sound_class_object", "concurrency_set", "volume", "pitch", "virtualization_mode", "sound_submix_object")
EAL = unreal.EditorAssetLibrary

ONLY = [n for n in os.environ.get("G318_ONLY", "").split(",") if n]
tasks, kept = [], {}
for rel in json.load(open(os.path.join(ROOT, "Tools", "Audio", "g318_levels.json"))):
    if ONLY and os.path.basename(rel) not in ONLY:
        continue
    path = "/Game/Audio/" + rel.replace("Escape/", "Environment/")  # the sounds of the ending lie with the others
    old = EAL.load_asset(path)
    if old:
        kept[path] = {k: old.get_editor_property(k) for k in KEEP}
    else:
        unreal.log_warning("VV new asset %s" % path)
        like = EAL.load_asset("/Game/Audio/Environment/SFX_Mine_GasLeak_Loop")  # so far only the winch, a loop in the mine
        kept[path] = {k: like.get_editor_property(k) for k in KEEP}
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "SourceArt", "Audio", rel + ".wav")
    t.destination_path, t.destination_name = path.rsplit("/", 1)
    t.replace_existing, t.automated, t.save = True, True, False
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
good = 0
for path, values in kept.items():
    wave = EAL.load_asset(path)
    for k, v in values.items():
        wave.set_editor_property(k, v)
    good += EAL.save_loaded_asset(wave, False)
unreal.log_warning("VV saved %d of %d" % (good, len(tasks)))
unreal.log_warning("VV looping: %s" % ", ".join(p.rsplit("/", 1)[1] for p, v in kept.items() if v["looping"]))

GONE = ("/Game/Audio/Environment/AMB_Forest_Wind", "/Game/Audio/Environment/AMB_Night_Crickets")
if any(EAL.does_asset_exist(p) for p in GONE):
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    levels.load_level("/Game/Maps/Main/Map_Island_Main")
    before = len(actors.get_all_level_actors())
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.AmbientSound):
            sound = actor.audio_component.get_editor_property("sound")
            if sound and sound.get_name() in ("AMB_Forest_Wind", "AMB_Night_Crickets"):
                unreal.log_warning("VV removed %s" % actor.get_actor_label())
                actors.destroy_actor(actor)
    unreal.log_warning("VV actors %d -> %d, map saved %s" % (before, len(actors.get_all_level_actors()), levels.save_current_level()))
    for p in GONE:
        unreal.log_warning("VV deleted %s %s" % (p, EAL.delete_asset(p)))
