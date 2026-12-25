"""
G-154: the mini-game UI's pictures into /Game/UI/Theme/Scrap (drawn by Tools/Blender/make_scrap_ui_g154.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_scrap_ui_g154.py"
"""
import glob
import os

import unreal

SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "UI", "Scrap")
DEST = "/Game/UI/Theme/Scrap"
EAL = unreal.EditorAssetLibrary

for png in sorted(glob.glob(os.path.join(SRC, "T_Scrap_*.png"))):
    name = os.path.splitext(os.path.basename(png))[0]
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = png, DEST, name
    task.automated, task.replace_existing, task.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = EAL.load_asset(DEST + "/" + name)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)   # UserInterface2D
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("srgb", True)
    unreal.log_warning("VV %s %s %dx%d" % (name, EAL.save_loaded_asset(tex, False), tex.blueprint_get_size_x(), tex.blueprint_get_size_y()))
