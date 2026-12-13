"""
Technical Fix #1:
1. Re-imports SM_Tool_Taser.fbx WITH materials into /Game/Art/Tools/ so M_Taser_Body/Grip/Hazard/Prongs
   LoadErrors disappear completely during Cook and gameplay.
2. Converts any Static/Stationary lights in Map_Island_Main and Map_Cave_Interior to Movable
   (matching our dynamic 20-min day/night cycle and r.AllowStaticLighting=False).
"""

import os
import unreal

CONTENT_DIR = unreal.Paths.project_content_dir()
TASER_FBX = os.path.join(CONTENT_DIR, "Art", "Tools", "SM_Tool_Taser.fbx")
UE_TOOLS = "/Game/Art/Tools"


def fix_taser():
    if not os.path.exists(TASER_FBX):
        print(f"[TASER_WARN] Missing FBX: {TASER_FBX}")
        return

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    t = unreal.AssetImportTask()
    t.filename = TASER_FBX
    t.destination_path = UE_TOOLS
    t.destination_name = "SM_Tool_Taser"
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
    opts.static_mesh_import_data.auto_generate_collision = False
    t.options = opts

    asset_tools.import_asset_tasks([t])

    sm = unreal.EditorAssetLibrary.load_asset(f"{UE_TOOLS}/SM_Tool_Taser")
    if sm:
        unreal.EditorAssetLibrary.save_asset(sm.get_path_name(), only_if_is_dirty=False)
        print(f"[TASER_FIXED] SM_Tool_Taser mats={len(sm.get_editor_property('static_materials'))}")

    for mname in ("M_Taser_Body", "M_Taser_Grip", "M_Taser_Hazard", "M_Taser_Prongs"):
        mat = unreal.EditorAssetLibrary.load_asset(f"{UE_TOOLS}/{mname}")
        if mat:
            unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
            print(f"[TASER_MAT_SAVED] {mname}")


def set_map_lights_movable(map_path):
    if not unreal.EditorAssetLibrary.does_asset_exist(map_path):
        print(f"[MAP_SKIP] {map_path}")
        return
    unreal.EditorLoadingAndSavingUtils.load_map(map_path)
    changed = 0
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        for comp in actor.get_components_by_class(unreal.LightComponent):
            if comp.get_editor_property("mobility") != unreal.ComponentMobility.MOVABLE:
                comp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
                changed += 1
    if changed > 0:
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print(f"[LIGHTS_MOVABLE] {map_path} changed={changed}")


def run():
    fix_taser()
    set_map_lights_movable("/Game/Maps/Main/Map_Island_Main")
    set_map_lights_movable("/Game/Maps/TestMaps/Map_Cave_Interior")
    print("[TECH_FIX_1_OK]")


if __name__ == "__main__":
    run()
