import glob
import os
import unreal

BTN_DIR = r"C:\Users\NGT\.gemini\antigravity\scratch\RocketYard\Content\UI\CustomButtons"
BTN_PKG = "/Game/UI/CustomButtons"
FONT_DIR = r"C:\Users\NGT\.gemini\antigravity\scratch\RocketYard\Content\UI\Fonts"
FONT_PKG = "/Game/UI/Fonts"


def import_assets(files, dest_pkg):
    tasks = []
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f)
        t.set_editor_property("destination_path", dest_pkg)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)


def main():
    pngs = sorted(glob.glob(os.path.join(BTN_DIR, "*.png")))
    import_assets(pngs, BTN_PKG)
    for f in pngs:
        name = os.path.splitext(os.path.basename(f))[0]
        path = f"{BTN_PKG}/{name}"
        tex = unreal.EditorAssetLibrary.load_asset(path)
        if tex and isinstance(tex, unreal.Texture2D):
            tex.set_editor_property("never_stream", True)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    unreal.log(f"BTN_IMPORT_OK count={len(pngs)}")

    # Import TTFs as FontFace assets
    ttfs = [os.path.join(FONT_DIR, n) for n in ["Montserrat-Regular.ttf", "Montserrat-SemiBold.ttf", "Montserrat-Bold.ttf"] if os.path.exists(os.path.join(FONT_DIR, n))]
    import_assets(ttfs, FONT_PKG)
    unreal.log(f"FONT_IMPORT_OK count={len(ttfs)}")


if __name__ == "__main__":
    main()
