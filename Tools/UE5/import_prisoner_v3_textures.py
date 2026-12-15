"""
Reimports the prisoner V3 textures (projected from the reference pictures by Tools/Blender/texture_prisoner_from_reference.py) over the existing assets
and keeps their texture settings right: base colour sRGB, normal map as a normal map, ORM linear. ORM stays on
the default compression because M_SK_Prisoner_V3 samples it as Linear Color (Masks would break the material).
"""

import os

import unreal

TEX_UE = "/Game/Art/Characters/Textures"
TEX_DISK = os.path.join(unreal.Paths.project_content_dir(), "Art", "Characters", "Textures")
SETTINGS = {
    "BaseColor": (True, unreal.TextureCompressionSettings.TC_DEFAULT),
    "Normal": (False, unreal.TextureCompressionSettings.TC_NORMALMAP),
    "ORM": (False, unreal.TextureCompressionSettings.TC_DEFAULT),
}

tasks = []
for kind in SETTINGS:
    task = unreal.AssetImportTask()
    task.filename = os.path.join(TEX_DISK, f"T_SK_Prisoner_V3_{kind}.png")
    task.destination_path = TEX_UE
    task.destination_name = f"T_SK_Prisoner_V3_{kind}"
    task.replace_existing = True
    task.replace_existing_settings = False
    task.automated = True
    task.save = False
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

for kind, (srgb, compression) in SETTINGS.items():
    path = f"{TEX_UE}/T_SK_Prisoner_V3_{kind}"
    texture = unreal.EditorAssetLibrary.load_asset(path)
    texture.set_editor_property("srgb", srgb)
    texture.set_editor_property("compression_settings", compression)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    unreal.log_warning(f"VV [TEX_OK] {kind} srgb={texture.get_editor_property('srgb')} {texture.get_editor_property('compression_settings')}")
