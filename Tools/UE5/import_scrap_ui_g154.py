"""
G-154: the mini-game UI's pictures into /Game/UI/Theme/Scrap (drawn by Tools/Blender/make_scrap_ui_g154.py; the guard's eye, G-191, by
make_guard_eye_g191.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_scrap_ui_g154.py [only=Eye,Iris]"
"""
import glob
import os
import sys

import unreal

SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "UI", "Scrap")
DEST = "/Game/UI/Theme/Scrap"
EAL = unreal.EditorAssetLibrary
ONLY = tuple("T_Scrap_" + n for a in sys.argv[1:] if a.startswith("only=") for n in a[5:].split(","))

for png in sorted(glob.glob(os.path.join(SRC, "T_Scrap_*.png"))):
    name = os.path.splitext(os.path.basename(png))[0]
    if ONLY and not name.startswith(ONLY):
        continue
    eye = name.startswith(("T_Scrap_Eye", "T_Scrap_Iris"))
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = png, DEST, name
    task.automated, task.replace_existing, task.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = EAL.load_asset(DEST + "/" + name)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)   # UserInterface2D
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE if eye else unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if eye:                                                                 # drawn at less than half its size and moving: without mips it would shimmer
        tex.set_editor_property("power_of_two_mode", unreal.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        tex.set_editor_property("filter", unreal.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("srgb", True)
    unreal.log_warning("VV %s %s %dx%d" % (name, EAL.save_loaded_asset(tex, False), tex.blueprint_get_size_x(), tex.blueprint_get_size_y()))
