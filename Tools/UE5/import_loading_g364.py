"""
G-364: the two pictures of the loading screen into /Game/UI/Loading (drawn by Tools/Blender/make_loading_g364.py).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/import_loading_g364.py"
"""
import os

import unreal

SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "UI", "Loading")
DEST = "/Game/UI/Loading"

for name, packing in (("T_Loading_Wall", unreal.TextureCompressionSettings.TC_BC7), ("T_Loading_Marks", unreal.TextureCompressionSettings.TC_BC7)):
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = os.path.join(SRC, name + ".png"), DEST, name
    task.automated, task.replace_existing, task.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(DEST + "/" + name)
    tex.set_editor_property("compression_settings", packing)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)                          # it is drawn while nothing else can be loaded
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("srgb", True)
    unreal.log_warning("VV %s %s %dx%d" % (name, unreal.EditorAssetLibrary.save_loaded_asset(tex, False), tex.blueprint_get_size_x(), tex.blueprint_get_size_y()))
