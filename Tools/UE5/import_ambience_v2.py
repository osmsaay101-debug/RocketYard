"""
Imports the ambience v2 loops written by Tools/Audio/generate_ambience_v2.py into /Game/Audio/Environment,
replacing the old assets in place so the map's AmbientSound actors keep their references.

Run in the editor (Python console) or as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_ambience_v2.py
"""

import os

import unreal

AUDIO_UE = "/Game/Audio/Environment"
AUDIO_DISK = os.path.join(unreal.Paths.project_content_dir(), "Audio", "Environment")
LOOPS = [
    "AMB_Ocean_Waves",
    "AMB_Forest_Wind",
    "AMB_Campfire_Crackle",
    "AMB_Volcano_MineEcho",
    "AMB_Night_Crickets",
    "AMB_Harbor_Lapping",
]

tasks = []
for name in LOOPS:
    task = unreal.AssetImportTask()
    task.filename = os.path.join(AUDIO_DISK, f"{name}.wav")
    task.destination_path = AUDIO_UE
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

for name in LOOPS:
    path = f"{AUDIO_UE}/{name}"
    wave = unreal.EditorAssetLibrary.load_asset(path)
    wave.set_editor_property("looping", True)
    # Keep looping quietly while out of earshot instead of restarting from the top every time it comes back
    wave.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    unreal.log_warning(f"VV [AMB_OK] {name} {wave.get_editor_property('duration'):.1f}s ch={wave.get_editor_property('num_channels')}")
