"""
Rocket Yard - Official Named Ships Importer & Map Placement
1. Imports 5 officially named ships with TwoSided BaseColor + Normal PBR materials:
   - /Game/Art/Ships/GuardShip/SM_Boat_GuardShip (18m Hero Guard Ship)
   - /Game/Art/Ships/Boat_Rich/SM_Boat_Rich      (Zengin Teknesi)
   - /Game/Art/Ships/Boat_Casino/SM_Boat_Casino  (Kumar Teknesi)
   - /Game/Art/Ships/Boat_Weed/SM_Boat_Weed      (Otcu Teknesi)
   - /Game/Art/Ships/Boat_Antique/SM_Boat_Antique(Antikaci Teknesi)
2. Removes old temporary /Game/Art/Ships/NightBoat_01..05 folders (zero duplicates!)
3. Updates Map_Island_Main.umap:
   - Places Rich, Casino, Weed, Antique boats around Dorm Island Wooden Pier
   - Places full-size 18m GuardShip off the Main Island coast!
"""

import os
import shutil
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SHIPS_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\Ships")

SHIP_SPECS = [
    ("GuardShip",    "SM_Boat_GuardShip"),
    ("Boat_Rich",    "SM_Boat_Rich"),
    ("Boat_Casino",  "SM_Boat_Casino"),
    ("Boat_Weed",    "SM_Boat_Weed"),
    ("Boat_Antique", "SM_Boat_Antique"),
]


def import_named_ships():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary
    loaded = {}

    for folder, name in SHIP_SPECS:
        dest_ue = f"/Game/Art/Ships/{folder}"
        tex_ue  = f"{dest_ue}/Textures"
        fbx_path = os.path.join(SHIPS_DISK, folder, f"{name}.fbx")
        tex_disk = os.path.join(SHIPS_DISK, folder, "Textures")

        # 1) Import FBX mesh (no auto materials/textures)
        t = unreal.AssetImportTask()
        t.filename = fbx_path
        t.destination_path = dest_ue
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        t.options = opts
        asset_tools.import_asset_tasks([t])

        # 2) Import BaseColor & Normal PNGs
        tex_tasks = []
        for suf in ("BaseColor", "Normal"):
            p = os.path.join(tex_disk, f"T_{name}_{suf}.png")
            if os.path.exists(p):
                tt = unreal.AssetImportTask()
                tt.filename = p
                tt.destination_path = tex_ue
                tt.destination_name = f"T_{name}_{suf}"
                tt.replace_existing = True
                tt.automated = True
                tt.save = False
                tex_tasks.append(tt)
        if tex_tasks:
            asset_tools.import_asset_tasks(tex_tasks)

        bc_tex = unreal.EditorAssetLibrary.load_asset(f"{tex_ue}/T_{name}_BaseColor")
        n_tex  = unreal.EditorAssetLibrary.load_asset(f"{tex_ue}/T_{name}_Normal")
        if n_tex:
            n_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            n_tex.set_editor_property("srgb", False)

        # 3) Build TwoSided PBR Material
        mat_name = f"M_{name}_PBR"
        mat_full = f"{dest_ue}/{mat_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(mat_full):
            unreal.EditorAssetLibrary.delete_asset(mat_full)
        mat = asset_tools.create_asset(mat_name, dest_ue, unreal.Material, mat_factory)
        mat.set_editor_property("two_sided", True)

        if bc_tex:
            bc_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -160)
            bc_n.texture = bc_tex
            mel.connect_material_property(bc_n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        r_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 80)
        r_n.set_editor_property("r", 0.62)
        mel.connect_material_property(r_n, "", unreal.MaterialProperty.MP_ROUGHNESS)
        if n_tex:
            n_n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 220)
            n_n.texture = n_tex
            n_n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
            mel.connect_material_property(n_n, "RGB", unreal.MaterialProperty.MP_NORMAL)
        mel.recompile_material(mat)

        mesh = unreal.EditorAssetLibrary.load_asset(f"{dest_ue}/{name}")
        slots = mesh.get_editor_property("static_materials")
        for i in range(max(1, len(slots))):
            mesh.set_material(i, mat)

        unreal.EditorAssetLibrary.save_directory(dest_ue, only_if_is_dirty=False, recursive=True)
        loaded[name] = mesh
        print(f"[SHIP OK] Imported & wired {dest_ue}/{name}")
    return loaded


def update_map_and_cleanup(ships):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("Dorm_NightBoat_", "Dorm_Boat_", "Main_Boat_GuardShip")):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[SHIP MAP] Removed {removed} old boat actors")

    def spawn_ship(mkey, lbl, loc, yaw, folder):
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
        )
        a.set_actor_label(lbl)
        a.set_folder_path(folder)
        a.static_mesh_component.set_static_mesh(ships[mkey])
        print(f"[SHIP MAP] Placed {lbl} ({mkey}) at {loc}")

    # 4 Themed Night Boats at Dorm Island Wooden Pier Cove (1 docked + 3 preview)
    spawn_ship("SM_Boat_Rich",    "Dorm_Boat_Rich_Docked",    (16240.0, -15520.0, 48.0),  180.0, "DormIsland/NightBoats")
    spawn_ship("SM_Boat_Casino",  "Dorm_Boat_Casino_CoveN",   (16420.0, -14180.0, 48.0), -162.0, "DormIsland/NightBoats")
    spawn_ship("SM_Boat_Weed",    "Dorm_Boat_Weed_CoveSE",    (16920.0, -16150.0, 48.0),  148.0, "DormIsland/NightBoats")
    spawn_ship("SM_Boat_Antique", "Dorm_Boat_Antique_CoveNE", (17120.0, -13680.0, 48.0), -135.0, "DormIsland/NightBoats")

    # Full-Size 18m Guard Ship anchored off Main Island East/North-East shore!
    spawn_ship("SM_Boat_GuardShip", "Main_Boat_GuardShip",    (11200.0, 5800.0, 38.0), -145.0, "MainIsland/GuardShip")

    unreal.EditorLevelLibrary.save_current_level()
    print("[SHIP MAP] Saved Map_Island_Main with all 5 officially named ships!")

    # Clean up old generic NightBoat_01..05 folders now that nothing references them!
    for i in range(1, 6):
        old_ue = f"/Game/Art/Ships/NightBoat_0{i}"
        if unreal.EditorAssetLibrary.does_directory_exist(old_ue):
            unreal.EditorAssetLibrary.delete_directory(old_ue)
        old_disk = os.path.join(SHIPS_DISK, f"NightBoat_0{i}")
        if os.path.exists(old_disk):
            shutil.rmtree(old_disk, ignore_errors=True)
    print("[SHIP CLEAN] Deleted old NightBoat_01..05 duplicate folders!")


if __name__ == "__main__":
    print("=== Official Named Ships Import & Placement START ===")
    ships = import_named_ships()
    update_map_and_cleanup(ships)
    print("=== Official Named Ships Import & Placement DONE ===")
