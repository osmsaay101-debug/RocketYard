# G-345: brings the recordings of Tools/Audio/build_real_sounds_g345.py into /Game/Audio. What was there before keeps its settings;
# the new ones (the effects the code used to compute) take those of a tool hit, and get their attenuation when they are played.
#   run: UnrealEditor-Cmd RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_real_sounds_g345.py"
import json
import os
import re

import unreal

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
KEEP = ("looping", "attenuation_settings", "sound_class_object", "concurrency_set", "volume", "pitch", "virtualization_mode", "sound_submix_object")
EAL = unreal.EditorAssetLibrary

names = []
for key in sorted(json.load(open(os.path.join(ROOT, "Tools", "Audio", "g345_levels.json")))):
    folder, base = key.rsplit("/", 1)
    names += sorted("%s/%s" % (folder, f[:-4]) for f in os.listdir(os.path.join(ROOT, "SourceArt", "Audio", folder)) if re.fullmatch(re.escape(base) + (r"_\d\d" if folder == "Tactile" else "") + r"\.wav", f))
tasks, kept, new = [], {}, []
like = {k: EAL.load_asset("/Game/Audio/Environment/SFX_Mine_CrystalCrack").get_editor_property(k) for k in KEEP}
like["concurrency_set"] = []
for rel in names:
    path = "/Game/Audio/" + rel
    old = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
    kept[path] = {k: old.get_editor_property(k) for k in KEEP} if old else like
    if not old:
        new.append(rel)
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
    c = values["sound_class_object"]
    unreal.log_warning("VV %s %.2f s loop=%s class=%s vol=%.2f" % (path, wave.get_editor_property("duration"), values["looping"], c.get_name() if c else None, values["volume"]))
unreal.log_warning("VV saved %d of %d, new: %s" % (good, len(tasks), ", ".join(new)))
