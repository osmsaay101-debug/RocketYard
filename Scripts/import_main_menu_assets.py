import os
import unreal

DEST_PKG = "/Game/UI/MainMenu"
SRC_DIR = r"C:\Users\NGT\.gemini\antigravity\scratch\RocketYard\Content\UI\MainMenu"
FILES = ["T_YardRun_Logo.png", "T_MainMenu_BgFallback.png"]


def main():
    tasks = []
    for fn in FILES:
        path = os.path.join(SRC_DIR, fn)
        if not os.path.exists(path):
            unreal.log_warning(f"MISSING {path}")
            continue
        name = os.path.splitext(fn)[0]
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", path)
        t.set_editor_property("destination_path", DEST_PKG)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)

    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    for fn in FILES:
        name = os.path.splitext(fn)[0]
        ap = f"{DEST_PKG}/{name}"
        tex = unreal.EditorAssetLibrary.load_asset(ap)
        if tex and isinstance(tex, unreal.Texture2D):
            tex.set_editor_property("never_stream", True)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            unreal.EditorAssetLibrary.save_asset(ap, only_if_is_dirty=False)
            unreal.log(f"MENU_ASSET_OK {ap}")


if __name__ == "__main__":
    main()
