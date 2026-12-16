"""
Imports the F2-07 feedback assets written by Tools/Audio/generate_player_feedback.py:
  /Game/Audio/Player/SFX_Player_LandHard, /Game/Audio/Player/SFX_Player_ExhaustedBreath (one-shot sounds)
  /Game/UI/Theme/Feedback/T_UI_DamageEdge (UI texture, no mips)

Run as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/import_player_feedback.py
"""

import os

import unreal

CONTENT = unreal.Paths.project_content_dir()
ITEMS = [
    (os.path.join(CONTENT, "Audio", "Player", "SFX_Player_LandHard.wav"), "/Game/Audio/Player", "SFX_Player_LandHard"),
    (os.path.join(CONTENT, "Audio", "Player", "SFX_Player_ExhaustedBreath.wav"), "/Game/Audio/Player", "SFX_Player_ExhaustedBreath"),
    (os.path.join(CONTENT, "UI", "Theme", "Feedback", "T_UI_DamageEdge.png"), "/Game/UI/Theme/Feedback", "T_UI_DamageEdge"),
]

tasks = []
for src, dest, name in ITEMS:
    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = dest
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

for src, dest, name in ITEMS:
    path = "%s/%s" % (dest, name)
    asset = unreal.EditorAssetLibrary.load_asset(path)
    if isinstance(asset, unreal.SoundWave):
        asset.set_editor_property("looping", False)
        info = "%.2fs" % asset.get_editor_property("duration")
    else:
        asset.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        asset.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        asset.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        asset.set_editor_property("srgb", True)
        info = "texture"
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    unreal.log_warning("VV [FEEDBACK_OK] %s %s" % (name, info))
