"""Import 4 detailed sea catch meshes (SM_Fish_Mackerel, SM_Fish_Snapper, SM_Catch_YellowBoot, SM_Catch_GoldNecklace)
and their materials into /Game/Art/Fishing/, plus T_Icon_YellowBoot & T_Icon_GoldNecklace into /Game/UI/Theme/ConceptC/.
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
FISH_DISK = os.path.join(CONTENT_DIR, "Art", "Fishing")
UI_DISK = os.path.join(CONTENT_DIR, "UI", "Theme", "ConceptC")

UE_FISH = "/Game/Art/Fishing"
UE_UI = "/Game/UI/Theme/ConceptC"


def run():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    mesh_names = [
        "SM_Fish_Mackerel",
        "SM_Fish_Snapper",
        "SM_Catch_YellowBoot",
        "SM_Catch_GoldNecklace",
    ]

    mesh_tasks = []
    for name in mesh_names:
        fbx = os.path.join(FISH_DISK, f"{name}.fbx")
        if not os.path.exists(fbx):
            raise RuntimeError(f"Missing catch FBX: {fbx}")
        t = unreal.AssetImportTask()
        t.filename = fbx
        t.destination_path = UE_FISH
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_animations = False
        opts.import_materials = True
        opts.import_textures = False
        opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = True
        t.options = opts
        mesh_tasks.append(t)

    icon_names = ["T_Icon_YellowBoot", "T_Icon_GoldNecklace"]
    icon_tasks = []
    for name in icon_names:
        png = os.path.join(UI_DISK, f"{name}.png")
        if not os.path.exists(png):
            raise RuntimeError(f"Missing icon PNG: {png}")
        t = unreal.AssetImportTask()
        t.filename = png
        t.destination_path = UE_UI
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        icon_tasks.append(t)

    asset_tools.import_asset_tasks(mesh_tasks + icon_tasks)

    for name in mesh_names:
        sm = unreal.EditorAssetLibrary.load_asset(f"{UE_FISH}/{name}")
        if not sm:
            raise RuntimeError(f"Failed to load {UE_FISH}/{name}")
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)

    for name in icon_names:
        tex = unreal.EditorAssetLibrary.load_asset(f"{UE_UI}/{name}")
        if tex:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property("srgb", True)
            unreal.EditorAssetLibrary.save_asset(tex.get_path_name(), only_if_is_dirty=False)

    unreal.EditorAssetLibrary.save_directory(UE_FISH, only_if_is_dirty=False, recursive=True)
    print(f"[FISHING_IMPORT_OK] Imported {mesh_names} + {icon_names}")


if __name__ == "__main__":
    run()
