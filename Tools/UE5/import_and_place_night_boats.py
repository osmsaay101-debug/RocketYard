"""
Rocket Yard - Clean Night Boats Re-importer (TwoSided Materials + Zero Pier Clipping!)
1. Wipes stale UE5 assets in /Game/Art/Ships/NightBoat_01..05 before importing our freshly converted 24k-tri FBXs
2. Enables TwoSided=True on every boat Material / MaterialInstanceConstant so zero backface holes appear!
3. Places Dorm_NightBoat_01_Docked cleanly beside the Wooden Pier (zero clipping!) and NightBoat_02..05 in the East cove!
"""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SHIPS_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships")

BOAT_LIST = [
    ("NightBoat_01", "SM_NightBoat_01"),
    ("NightBoat_02", "SM_NightBoat_02"),
    ("NightBoat_03", "SM_NightBoat_03"),
    ("NightBoat_04", "SM_NightBoat_04"),
    ("NightBoat_05", "SM_NightBoat_05"),
]


def enable_two_sided_on_mesh(mesh):
    slots = mesh.get_editor_property("static_materials")
    for slot in slots:
        mat = slot.material_interface
        if not mat:
            continue
        if isinstance(mat, unreal.MaterialInstanceConstant):
            ov = mat.get_editor_property("base_property_overrides")
            ov.set_editor_property("override_two_sided", True)
            ov.set_editor_property("two_sided", True)
            mat.set_editor_property("base_property_overrides", ov)
            unreal.MaterialEditingLibrary.update_material_instance(mat)
            unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)
        elif isinstance(mat, unreal.Material):
            mat.set_editor_property("two_sided", True)
            unreal.MaterialEditingLibrary.recompile_material(mat)
            unreal.EditorAssetLibrary.save_asset(mat.get_path_name(), only_if_is_dirty=False)


def import_boats():
    loaded = {}
    for folder_name, asset_name in BOAT_LIST:
        fbx_path = os.path.join(SHIPS_DISK, folder_name, f"{asset_name}.fbx")
        if not os.path.exists(fbx_path):
            raise RuntimeError(f"Missing clean FBX: {fbx_path}")

        dest_ue = f"/Game/Art/Ships/{folder_name}"
        # Wipe stale UE5 assets in this folder so old Texture2Ds are never reused!
        if unreal.EditorAssetLibrary.does_directory_exist(dest_ue):
            for ap in unreal.EditorAssetLibrary.list_assets(dest_ue, recursive=True):
                unreal.EditorAssetLibrary.delete_asset(ap)

        task = unreal.AssetImportTask()
        task.filename = fbx_path
        task.destination_path = dest_ue
        task.destination_name = asset_name
        task.replace_existing = True
        task.automated = True
        task.save = True

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = True
        opts.import_materials = True
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts

        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

        mesh_path = f"{dest_ue}/{asset_name}"
        mesh = unreal.EditorAssetLibrary.load_asset(mesh_path)
        if not mesh:
            raise RuntimeError(f"Failed to import {mesh_path}")

        enable_two_sided_on_mesh(mesh)
        unreal.EditorAssetLibrary.save_directory(dest_ue, only_if_is_dirty=False, recursive=True)
        loaded[asset_name] = mesh
        print(f"[BOAT OK] Clean imported + TwoSided: {mesh_path}")
    return loaded


def place_boats_at_pier(boats):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if a.get_actor_label().startswith("Dorm_NightBoat_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[BOAT MAP] Removed {removed} old boat actors")

    # Wooden Pier sits at (15950, -14900, Z=155): spans X=15420..16480, Y=-15090..-14710.
    # Place Boat 01 cleanly alongside South side at Y=-15520 (430 UU clear of pier edge — ZERO clipping!)
    placements = [
        ("SM_NightBoat_01", "Dorm_NightBoat_01_Docked",   (16240.0, -15520.0, 48.0),  180.0),
        ("SM_NightBoat_02", "Dorm_NightBoat_02_CoveN",    (16420.0, -14180.0, 48.0), -162.0),
        ("SM_NightBoat_03", "Dorm_NightBoat_03_CoveSE",   (16920.0, -16150.0, 48.0),  148.0),
        ("SM_NightBoat_04", "Dorm_NightBoat_04_CoveNE",   (17120.0, -13680.0, 48.0), -135.0),
        ("SM_NightBoat_05", "Dorm_NightBoat_05_CoveEast", (17480.0, -14940.0, 48.0),  172.0),
    ]

    for mkey, lbl, loc, yaw in placements:
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(*loc),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
        )
        a.set_actor_label(lbl)
        a.set_folder_path("DormIsland/NightBoats")
        a.static_mesh_component.set_static_mesh(boats[mkey])
        print(f"[BOAT MAP] Placed {lbl} at {loc} yaw={yaw}")

    unreal.EditorLevelLibrary.save_current_level()
    print("[BOAT MAP] Saved /Game/Maps/Main/Map_Island_Main cleanly!")


if __name__ == "__main__":
    print("=== UE5 Clean Night Boats Re-import & Placement START ===")
    boats = import_boats()
    place_boats_at_pier(boats)
    print("=== UE5 Clean Night Boats Re-import & Placement DONE ===")
