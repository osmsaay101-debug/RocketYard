import glob
import os
import unreal

SRC_DIR = r"C:\Users\NGT\.gemini\antigravity\scratch\RocketYard\Content\UI\CustomHUD"
DEST_PKG = "/Game/UI/CustomHUD"


def main():
    files = sorted(glob.glob(os.path.join(SRC_DIR, "*.png")))
    if not files:
        raise RuntimeError(f"No PNG files found in {SRC_DIR}")

    tasks = []
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", f)
        t.set_editor_property("destination_path", DEST_PKG)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        asset_path = f"{DEST_PKG}/{name}"
        tex = unreal.EditorAssetLibrary.load_asset(asset_path)
        if tex:
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)

    unreal.log(f"CHUD_IMPORT_OK count={len(files)}")


if __name__ == "__main__":
    main()
