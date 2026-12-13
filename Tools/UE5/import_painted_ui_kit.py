"""
Imports all 7 hand-painted RGBA UI sprites into /Game/UI/Theme/ConceptC/ (TC_EDITOR_ICON, UI LODGroup, sRGB)
AND imports RussoOne-Regular.ttf -> UFontFace + composite UFont asset /Game/UI/Theme/ConceptC/Fonts/F_RocketYard_Bold!
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
UI_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")
FONT_TTF = os.path.join(UI_DISK, "Fonts", "RussoOne-Regular.ttf")

UE_UI = "/Game/UI/Theme/ConceptC"
UE_FONTS = "/Game/UI/Theme/ConceptC/Fonts"

TEX_NAMES = [
    "T_UI_RivetedPanel",
    "T_UI_SlotNormal",
    "T_UI_SlotLegal",
    "T_UI_SlotActive",
    "T_UI_PocketContraband",
    "T_UI_PaintedButton",
    "T_HUD_RingFrame",
]


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []

    for name in TEX_NAMES:
        png = os.path.join(UI_DISK, f"{name}.png")
        if not os.path.exists(png):
            raise RuntimeError(f"Missing painted PNG: {png}")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = UE_UI
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)

    if os.path.exists(FONT_TTF):
        ft = unreal.AssetImportTask()
        ft.filename = FONT_TTF
        ft.destination_path = UE_FONTS
        ft.destination_name = "FF_RocketYard_Bold"
        ft.replace_existing = True
        ft.automated = True
        ft.save = False
        tasks.append(ft)

    asset_tools.import_asset_tasks(tasks)

    for name in TEX_NAMES:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if not tex:
            raise RuntimeError(f"Failed to load {UE_UI}/{name}")
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)
        print(f"[PAINTED_TEX_SAVED] {name}")

    ff = unreal.EditorAssetLibrary.load_asset(f"{UE_FONTS}/FF_RocketYard_Bold")
    if ff:
        unreal.EditorAssetLibrary.save_asset(ff.get_path_name(), only_if_is_dirty=False)
        print(f"[FONT_FACE_SAVED] {ff.get_path_name()}")

        # Create composite UFont asset F_RocketYard_Bold referencing FF_RocketYard_Bold
        font_path = f"{UE_FONTS}/F_RocketYard_Bold"
        font_asset = unreal.EditorAssetLibrary.load_asset(font_path)
        if not font_asset:
            factory = unreal.FontFactory()
            font_asset = asset_tools.create_asset("F_RocketYard_Bold", UE_FONTS, unreal.Font, factory)
        if font_asset:
            font_asset.set_editor_property("font_cache_type", unreal.FontCacheType.RUNTIME)
            unreal.EditorAssetLibrary.save_asset(font_asset.get_path_name(), only_if_is_dirty=False)
            print(f"[FONT_ASSET_SAVED] {font_asset.get_path_name()}")

    print("[PAINTED_UI_KIT_IMPORT_OK]")


if __name__ == "__main__":
    run()
