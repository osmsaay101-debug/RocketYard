"""G-221: imports the menu's pictures out of Content/UI/MainMenu: the logo and the first picture of each recorded view.
UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Scripts/import_main_menu_assets.py"""
import glob
import os
import unreal

DEST_PKG = "/Game/UI/MainMenu"
SRC_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()) + "UI/MainMenu"


def main():
    names = [os.path.splitext(os.path.basename(p))[0] for p in sorted(glob.glob(SRC_DIR + "/T_*.png"))]
    tasks = []
    for name in names:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f"{SRC_DIR}/{name}.png")
        t.set_editor_property("destination_path", DEST_PKG)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    for name in names:
        path = f"{DEST_PKG}/{name}"
        tex = unreal.EditorAssetLibrary.load_asset(path)
        if not isinstance(tex, unreal.Texture2D):
            unreal.log_error(f"MENU_ASSET_MISSING {path}")
            continue
        scene = name.startswith("T_MenuScene_")
        tex.set_editor_property("never_stream", True)
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7 if scene else unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        unreal.log(f"MENU_ASSET_OK {path}")


if __name__ == "__main__":
    main()
