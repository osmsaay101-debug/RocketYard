"""Import the 3 Hunyuan3D FBX contraband weed models (with embedded textures/materials) + tuned dense corn cluster,
remove ALL old pumpkins & old sparse corn from Map_Island_Main, enlarge the fenced soil area (~70m x 70m),
and place a single ADenseCornfieldManager (1-draw-call ISM + runtime terrain-snapping + randomized hidden weeds!).
"""
import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
FARM_DIR_UE = "/Game/Art/MapOverhaul/Farm"
FARM_MAT_UE = "/Game/Art/MapOverhaul/Farm/Materials"


def ensure_dir(path):
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)


def import_all_farm_assets():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    disk_dir = os.path.join(proj_dir, "SourceArt", "Art", "MapOverhaul", "Farm")
    ensure_dir(FARM_DIR_UE)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1) Import the 3 Hunyuan3D FBX plant models WITH their embedded PBR materials & textures!
    fbx_tasks = []
    for aname in ("SM_Farm_Weed_Gold", "SM_Farm_Weed_Green", "SM_Farm_Weed_Purple"):
        src = os.path.join(disk_dir, f"{aname}.fbx")
        if not os.path.exists(src):
            unreal.log_warning(f"[DENSE_FARM] FBX bulunamadi: {src}")
            continue
        t = unreal.AssetImportTask()
        t.filename = src
        t.destination_path = FARM_DIR_UE
        t.destination_name = aname
        t.automated = True
        t.save = True
        t.replace_existing = True
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = True
        opts.import_textures = True
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = False
        t.options = opts
        fbx_tasks.append(t)

    if fbx_tasks:
        asset_tools.import_asset_tasks(fbx_tasks)

    for aname in ("SM_Farm_Weed_Gold", "SM_Farm_Weed_Green", "SM_Farm_Weed_Purple"):
        sm = unreal.EditorAssetLibrary.load_asset(f"{FARM_DIR_UE}/{aname}")
        if isinstance(sm, unreal.StaticMesh):
            # Make imported leaf materials two-sided so broad leaves render cleanly from underneath too!
            try:
                num_mats = sm.get_num_sections(0)
                for idx in range(max(1, num_mats)):
                    mat = sm.get_material(idx)
                    if isinstance(mat, unreal.Material):
                        mat.set_editor_property("two_sided", True)
                        unreal.MaterialEditingLibrary.recompile_material(mat)
                        unreal.EditorAssetLibrary.save_loaded_asset(mat)
            except Exception as exc:
                unreal.log_warning(f"[DENSE_FARM] Material two_sided uyarisi ({aname}): {exc}")
            unreal.EditorAssetLibrary.save_loaded_asset(sm)
            unreal.log(f"[DENSE_FARM] Hunyuan3D FBX hazir: {aname}")
        else:
            unreal.log_error(f"[DENSE_FARM] Hunyuan3D FBX yuklenemedi: {aname}")

    # 2) Reimport tuned eye-dense / feet-clear SM_Farm_DenseCornCluster & SM_Farm_DroopingCornCob
    corn_green = unreal.EditorAssetLibrary.load_asset(f"{FARM_MAT_UE}/M_Farm_CornGreen")
    corn_gold = unreal.EditorAssetLibrary.load_asset(f"{FARM_MAT_UE}/M_Farm_CornGold")
    if isinstance(corn_green, unreal.Material):
        try:
            corn_green.set_editor_property("two_sided", True)
            unreal.MaterialEditingLibrary.recompile_material(corn_green)
            unreal.EditorAssetLibrary.save_loaded_asset(corn_green)
        except Exception:
            pass

    obj_tasks = []
    for aname in ("SM_Farm_DenseCornCluster", "SM_Farm_DroopingCornCob"):
        src = os.path.join(disk_dir, f"{aname}.obj")
        if not os.path.exists(src):
            continue
        t = unreal.AssetImportTask()
        t.filename = src
        t.destination_path = FARM_DIR_UE
        t.destination_name = aname
        t.automated = True
        t.save = True
        t.replace_existing = True
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.auto_generate_collision = False
        t.options = opts
        obj_tasks.append(t)

    if obj_tasks:
        asset_tools.import_asset_tasks(obj_tasks)

    for aname in ("SM_Farm_DenseCornCluster", "SM_Farm_DroopingCornCob"):
        sm = unreal.EditorAssetLibrary.load_asset(f"{FARM_DIR_UE}/{aname}")
        if isinstance(sm, unreal.StaticMesh):
            if corn_green:
                sm.set_material(0, corn_green)
            if corn_gold:
                try:
                    sm.set_material(1, corn_gold)
                except Exception:
                    pass
            unreal.EditorAssetLibrary.save_loaded_asset(sm)
            unreal.log(f"[DENSE_FARM] Corn OBJ hazir: {aname}")


def run():
    import_all_farm_assets()

    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.load_level(MAP_PATH)
    level_sys.set_current_level_by_name("Map_Island_Main")

    mgr_cls = unreal.load_class(None, "/Script/RocketYard.DenseCornfieldManager")
    if not mgr_cls:
        raise RuntimeError("DenseCornfieldManager C++ sinifi yuklenemedi!")

    removed = 0
    removed_old_decor = 0
    soil_origin = None
    soil_extent = None

    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if not a:
            continue
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()

        # Destroy previous generated farm actors
        if (
            lbl.startswith("FarmPlot_")
            or lbl.startswith("DenseCorn_")
            or lbl.startswith("RipeCornStalk_")
            or lbl.startswith("WeedPickup_")
            or lbl.startswith("DenseCornfieldManager")
        ):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
            continue

        # Clean out ALL old decorative pumpkins & old sparse corn meshes inside the farm!
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()
            if "PumpkinPatch" in mname or "OrganicCornCrops" in mname or "ExoticPlant" in mname:
                unreal.EditorLevelLibrary.destroy_actor(a)
                removed_old_decor += 1
                continue
            # Keep SoilField & Fence at 1.0 scale (their mesh pivots are at world origin 0,0,0!) so they stay anchored on the SW plateau!
            if "OrganicSoilField" in mname or "SoilField" in lbl:
                a.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
                soil_origin, soil_extent = a.get_actor_bounds(False)
                unreal.log(f"[DENSE_FARM] Anchored SoilField '{lbl}': origin=({soil_origin.x:.1f},{soil_origin.y:.1f},{soil_origin.z:.1f}) ext=({soil_extent.x:.1f},{soil_extent.y:.1f},{soil_extent.z:.1f})")
            elif "OrganicFence" in mname or "Farm_Organic_Fence" in lbl:
                a.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
                unreal.log(f"[DENSE_FARM] Anchored Fence '{lbl}'")

    # Spawn the single ADenseCornfieldManager covering the full SW farm plateau (~66m x 68m; runtime LineTrace keeps every stalk on dry ground!)
    cx = soil_origin.x if soil_origin else -7000.0
    cy = soil_origin.y if soil_origin else -11400.0
    cz = (soil_origin.z + 100.0) if soil_origin else 480.0
    hx = 3300.0
    hy = 3400.0

    mgr = unreal.EditorLevelLibrary.spawn_actor_from_class(
        mgr_cls,
        unreal.Vector(cx, cy, cz),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    if mgr:
        mgr.set_actor_label("DenseCornfieldManager_Main")
        mgr.set_folder_path("WorkZones/Farm")
        mgr.set_editor_property("half_extent_x", hx)
        mgr.set_editor_property("half_extent_y", hy)
        mgr.set_editor_property("stalk_spacing", 136.0)
        mgr.set_editor_property("ripe_corn_count", 90)
        mgr.set_editor_property("contraband_weed_count", 45)
        unreal.log(f"[DENSE_FARM] Spawned DenseCornfieldManager_Main at ({cx:.0f},{cy:.0f},{cz:.0f}) half_extents=({hx:.0f}x{hy:.0f})")

    ok1 = level_sys.save_all_dirty_levels()
    ok2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    unreal.log(f"[DENSE_FARM_DONE] removed_prev={removed} removed_old_decor={removed_old_decor} saved=({ok1},{ok2})")


if __name__ == "__main__":
    run()
