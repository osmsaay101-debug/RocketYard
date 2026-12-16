"""
Rocket Yard - UE5.8 Main Island Work Zones Importer & Assembler (Farm, Logging Camp & Fishing Pier)
1. Re-imports terraced SM_MainIsland_Grass.obj (preserving Guard Checkpoint & Rocket Silo edits!)
2. Imports 18 new 1024px PBR textures into /Game/Art/WorkZones/Textures/ & builds 6 full PBR materials
3. Imports all 10 detailed Work Zone FBX meshes into /Game/Art/WorkZones/ with ComplexAsSimple on walkable structures
4. Assembles all 3 Main Island Work Zones cleanly in /Game/Maps/Main/Map_Island_Main:
   - Farm Zone (Tarım Alanı) at (-5200, -6800, Z=640)
   - Logging Camp (Odunculuk Kampı) at (-4800, +5200, Z=480)
   - Fishing Pier (Balıkçılık İskelesi) at (-14000, -2900, Z=155)
"""

import os
import math
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
WORK_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\WorkZones")
TEX_DISK  = os.path.join(WORK_DISK, "Textures")
LOWPOLY_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")

WORK_UE = "/Game/Art/WorkZones"
TEX_UE  = "/Game/Art/WorkZones/Textures"
MAT_UE  = "/Game/Art/WorkZones/Materials"

WORK_ASSETS = [
    "SM_Farm_TilledPlot",
    "SM_Farm_Shed",
    "SM_Farm_HayAndCart",
    "SM_Farm_WoodFence",
    "SM_Log_SawmillShelter",
    "SM_Log_TimberStack",
    "SM_Log_ChoppingStation",
    "SM_Fish_GrandPier",
    "SM_Fish_ShackAndRack",
    "SM_Fish_CratesAndRods",
]

NEW_PBR_MATS = {
    "M_Work_TilledSoil":  ("T_Work_TilledSoil",  0.00, 1.0),
    "M_Work_HayStraw":    ("T_Work_HayStraw",    0.00, 1.2),
    "M_Work_CropGreen":   ("T_Work_CropGreen",   0.00, 1.2),
    "M_Work_CutLogEnd":   ("T_Work_CutLogEnd",   0.00, 1.0),
    "M_Work_RedBarnWood": ("T_Work_RedBarnWood", 0.00, 0.85),
    "M_Work_FishNet":     ("T_Work_FishNet",     0.00, 1.4),
}

EXISTING_MATS = {
    "M_Dorm_WoodWorn":      "/Game/Art/DormIsland/Materials/M_Dorm_WoodWorn",
    "M_Nature_Bark":        "/Game/Art/DormIsland/Materials/M_Nature_Bark",
    "M_Dorm_RustyIron":     "/Game/Art/DormIsland/Materials/M_Dorm_RustyIron",
    "M_Dorm_DirtySteel":    "/Game/Art/DormIsland/Materials/M_Dorm_DirtySteel",
    "M_Dorm_RoofTeal":      "/Game/Art/DormIsland/Materials/M_Dorm_RoofTeal",
    "M_Dorm_CorrugatedOrg": "/Game/Art/DormIsland/Materials/M_Dorm_CorrugatedOrg",
    "M_Dorm_BarrelYellow":  "/Game/Art/DormIsland/Materials/M_Dorm_BarrelYellow",
    "M_Dorm_StopRed":       "/Game/Art/DormIsland/Materials/M_Dorm_StopRed",
    "M_Dorm_CobaltBlue":    "/Game/Art/DormIsland/Materials/M_Dorm_CobaltBlue",
    "M_Dorm_ConcreteDark":  "/Game/Art/DormIsland/Materials/M_Dorm_ConcreteDark",
    "M_Dorm_Pillow":        "/Game/Art/DormIsland/Materials/M_Dorm_Pillow",
    "M_Dorm_LampGlow":      "/Game/Art/DormIsland/Materials/M_Dorm_LampGlow",
}


def reimport_main_grass():
    task = unreal.AssetImportTask()
    task.filename = os.path.join(LOWPOLY_DISK, "SM_MainIsland_Grass.obj")
    task.destination_path = "/Game/Art/LowPoly"
    task.destination_name = "SM_MainIsland_Grass"
    task.replace_existing = True
    task.automated = True
    task.save = True

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_MainIsland_Grass")
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Grass_Tex")
    if mesh and mat:
        for i in range(max(1, len(mesh.get_editor_property("static_materials")))):
            mesh.set_material(i, mat)
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset("/Game/Art/LowPoly/SM_MainIsland_Grass", only_if_is_dirty=False)
        print("[WORK] Reimported terraced SM_MainIsland_Grass")


def import_work_textures_and_mats():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    pngs = sorted(f for f in os.listdir(TEX_DISK) if f.lower().endswith(".png"))
    tasks = []
    for fname in pngs:
        tname = os.path.splitext(fname)[0]
        full_t = f"{TEX_UE}/{tname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_t):
            unreal.EditorAssetLibrary.delete_asset(full_t)
        t = unreal.AssetImportTask()
        t.filename = os.path.join(TEX_DISK, fname)
        t.destination_path = TEX_UE
        t.destination_name = tname
        t.replace_existing = True
        t.automated = True
        t.save = False
        tasks.append(t)
    asset_tools.import_asset_tasks(tasks)

    texs = {}
    for fname in pngs:
        tname = os.path.splitext(fname)[0]
        tex = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/{tname}")
        if tname.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif tname.endswith("_R"):
            tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_asset(f"{TEX_UE}/{tname}", only_if_is_dirty=False)
        texs[tname] = tex
    print(f"[WORK TEX OK] Imported {len(texs)} PBR textures")

    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary
    mats = {}
    for mname, (prefix, metallic, uv_tile) in NEW_PBR_MATS.items():
        full_m = f"{MAT_UE}/{mname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_m):
            unreal.EditorAssetLibrary.delete_asset(full_m)
        mat = asset_tools.create_asset(mname, MAT_UE, unreal.Material, mat_factory)
        if mname == "M_Work_FishNet":
            mat.set_editor_property("two_sided", True)

        uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, 0)
        uv.set_editor_property("u_tiling", uv_tile)
        uv.set_editor_property("v_tiling", uv_tile)

        bc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -200)
        bc.texture = texs[f"{prefix}_BC"]
        mel.connect_material_expressions(uv, "", bc, "UVs")
        mel.connect_material_property(bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

        m_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 20)
        m_n.set_editor_property("r", metallic)
        mel.connect_material_property(m_n, "", unreal.MaterialProperty.MP_METALLIC)

        rn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 120)
        rn.texture = texs[f"{prefix}_R"]
        rn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_expressions(uv, "", rn, "UVs")
        mel.connect_material_property(rn, "R", unreal.MaterialProperty.MP_ROUGHNESS)

        nn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 340)
        nn.texture = texs[f"{prefix}_N"]
        nn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv, "", nn, "UVs")
        mel.connect_material_property(nn, "RGB", unreal.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(full_m, only_if_is_dirty=False)
        mats[mname] = mat

    for mname, path in EXISTING_MATS.items():
        m = unreal.EditorAssetLibrary.load_asset(path)
        if m:
            mats[mname] = m
    print(f"[WORK MAT OK] Ready {len(mats)} PBR materials")
    return mats


def import_work_meshes(mats):
    tasks = []
    for name in WORK_ASSETS:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(WORK_DISK, f"{name}.fbx")
        t.destination_path = WORK_UE
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = True

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        t.options = opts
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    loaded = {}
    walkables = ("SM_Farm_Shed", "SM_Log_SawmillShelter", "SM_Fish_GrandPier", "SM_Fish_ShackAndRack", "SM_Farm_TilledPlot")
    for name in WORK_ASSETS:
        path = f"{WORK_UE}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(path)
        if not mesh:
            raise RuntimeError(f"Failed to import {path}")
        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            if sname in mats:
                mesh.set_material(i, mats[sname])
        if name in walkables:
            bs = mesh.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        loaded[name] = mesh
        print(f"[WORK MESH OK] {name} ({len(slots)} mat slots)")
    return loaded


def spawn_mesh(mesh, label, loc, yaw=0.0, scale=(1.0, 1.0, 1.0), folder="WorkZones"):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
    )
    a.set_actor_label(label)
    a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(*scale))
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def spawn_light(label, loc, rgb, lumens, rad, folder="WorkZones"):
    la = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)
    )
    la.set_actor_label(label)
    la.set_folder_path(folder)
    lc = la.point_light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_light_color(unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    lc.set_intensity(lumens)
    lc.set_attenuation_radius(rad)


def trace_z(world, x, y, fallback_z=400.0):
    hit = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 2200.0), unreal.Vector(x, y, -300.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True
    )
    if hit:
        try:
            return hit.impact_point.z
        except Exception:
            pass
    return fallback_z


def assemble_workzones(meshes):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
    world = unreal.EditorLevelLibrary.get_editor_world()

    # Remove previous WorkZone_ actors & clear any old Main Island trees standing inside Farm/Logging pads!
    removed = 0
    cleared_trees = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("WorkFarm_", "WorkLog_", "WorkFish_")):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
        elif lbl.startswith(("OakTree_", "PineTree_")):
            loc = a.get_actor_location()
            if math.hypot(loc.x - (-5200.0), loc.y - (-6800.0)) < 1450.0 or math.hypot(loc.x - (-4800.0), loc.y - 5200.0) < 1250.0:
                unreal.EditorLevelLibrary.destroy_actor(a)
                cleared_trees += 1
    print(f"[WORK MAP] Removed {removed} old workzone actors, cleared {cleared_trees} overlapping trees")

    bush_mesh  = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CoastalBush")
    stone_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_StoneCluster")
    palm_mesh  = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_PalmTree")
    barrel_m   = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_BurnBarrel")

    # =========================================================================
    # 1. TARIM ALANI (FARM ZONE) — (-5200, -6800, Z = 640)
    # =========================================================================
    FZ = 640.0
    spawn_mesh(meshes["SM_Farm_Shed"], "WorkFarm_Shed", (-6050.0, -6800.0, FZ), yaw=0.0, folder="WorkZones/Farm")
    spawn_light("WorkFarm_Light_ShedPorch", (-5680.0, -6800.0, FZ + 260.0), (1.0, 0.72, 0.40), 340.0, 900.0, "WorkZones/Farm")

    # 4 Spacious Tilled Crop Plots (2x2 grid)
    for i, (px, py) in enumerate(((-4920.0, -7140.0), (-4920.0, -6460.0), (-4180.0, -7140.0), (-4180.0, -6460.0)), start=1):
        spawn_mesh(meshes["SM_Farm_TilledPlot"], f"WorkFarm_Plot_{i:02d}", (px, py, FZ), yaw=0.0, folder="WorkZones/Farm")

    # Hay Bales & Wheelbarrow clusters
    spawn_mesh(meshes["SM_Farm_HayAndCart"], "WorkFarm_HayCart_01", (-5580.0, -7450.0, FZ), yaw=35.0, folder="WorkZones/Farm")
    spawn_mesh(meshes["SM_Farm_HayAndCart"], "WorkFarm_HayCart_02", (-5550.0, -6120.0, FZ), yaw=-40.0, folder="WorkZones/Farm")

    # Rustic Split-Rail Wood Fence framing North, South & West perimeter (East open!)
    for i, fx in enumerate((-6200.0, -5800.0, -5400.0, -5000.0, -4600.0, -4200.0), start=1):
        spawn_mesh(meshes["SM_Farm_WoodFence"], f"WorkFarm_FenceN_{i:02d}", (fx, -5850.0, FZ), yaw=0.0, folder="WorkZones/Farm")
        spawn_mesh(meshes["SM_Farm_WoodFence"], f"WorkFarm_FenceS_{i:02d}", (fx, -7750.0, FZ), yaw=0.0, folder="WorkZones/Farm")
    for i, fy in enumerate((-7550.0, -7150.0, -6750.0, -6350.0, -6050.0), start=1):
        spawn_mesh(meshes["SM_Farm_WoodFence"], f"WorkFarm_FenceW_{i:02d}", (-6450.0, fy, FZ), yaw=90.0, folder="WorkZones/Farm")
    if bush_mesh:
        for i, (bx, by) in enumerate(((-6380, -5920), (-4020, -5920), (-6380, -7680), (-4020, -7680)), start=1):
            spawn_mesh(bush_mesh, f"WorkFarm_Bush_{i:02d}", (bx, by, FZ - 10.0), yaw=i * 75.0, folder="WorkZones/Farm")

    # =========================================================================
    # 2. ODUNCULUK KAMPI (LOGGING CAMP) — (-4800, +5200, Z = 480)
    # =========================================================================
    LZ = 480.0
    spawn_mesh(meshes["SM_Log_SawmillShelter"], "WorkLog_SawmillShelter", (-5220.0, 5200.0, LZ), yaw=0.0, folder="WorkZones/Logging")
    spawn_light("WorkLog_Light_Sawmill1", (-5380.0, 5200.0, LZ + 245.0), (1.0, 0.72, 0.42), 340.0, 900.0, "WorkZones/Logging")
    spawn_light("WorkLog_Light_Sawmill2", (-5050.0, 5200.0, LZ + 245.0), (1.0, 0.72, 0.42), 340.0, 900.0, "WorkZones/Logging")

    # Timber Log & Plank Stacks
    spawn_mesh(meshes["SM_Log_TimberStack"], "WorkLog_TimberStack_01", (-4420.0, 5820.0, LZ), yaw=18.0, folder="WorkZones/Logging")
    spawn_mesh(meshes["SM_Log_TimberStack"], "WorkLog_TimberStack_02", (-4480.0, 4560.0, LZ), yaw=-22.0, folder="WorkZones/Logging")

    # Chopping Stumps w/ Embedded Axes, Sawhorses & Fuel Drums
    spawn_mesh(meshes["SM_Log_ChoppingStation"], "WorkLog_ChopStation_01", (-4180.0, 5220.0, LZ), yaw=15.0, folder="WorkZones/Logging")
    spawn_mesh(meshes["SM_Log_ChoppingStation"], "WorkLog_ChopStation_02", (-5520.0, 4580.0, LZ), yaw=-65.0, folder="WorkZones/Logging")

    # Warm Burn Barrel for Loggers!
    if barrel_m:
        spawn_mesh(barrel_m, "WorkLog_BurnBarrel", (-4650.0, 5220.0, LZ), yaw=20.0, folder="WorkZones/Logging")
        spawn_light("WorkLog_Light_Barrel", (-4650.0, 5220.0, LZ + 140.0), (1.0, 0.48, 0.16), 650.0, 1100.0, "WorkZones/Logging")
    if stone_mesh:
        spawn_mesh(stone_mesh, "WorkLog_Stone_01", (-5750.0, 5750.0, LZ - 15.0), yaw=40.0, folder="WorkZones/Logging")
        spawn_mesh(stone_mesh, "WorkLog_Stone_02", (-3920.0, 4680.0, LZ - 15.0), yaw=130.0, folder="WorkZones/Logging")

    # =========================================================================
    # 3. BALIKÇILIK İSKELESİ (FISHING PIER) — West Sandy Shore (-14000, -2900, Z = 155)
    # =========================================================================
    PZ = 155.0
    # Grand 16m Wooden Pier: yaw=180 so shore arch (-X local -> +X world) lands at X=-13200, pier extends West to -14800!
    spawn_mesh(meshes["SM_Fish_GrandPier"], "WorkFish_GrandPier", (-14000.0, -2900.0, PZ), yaw=180.0, folder="WorkZones/Fishing")
    spawn_light("WorkFish_Light_ArchL", (-13280.0, -2755.0, PZ + 305.0), (1.0, 0.72, 0.42), 320.0, 900.0, "WorkZones/Fishing")
    spawn_light("WorkFish_Light_ArchR", (-13280.0, -3045.0, PZ + 305.0), (1.0, 0.72, 0.42), 320.0, 900.0, "WorkZones/Fishing")

    # Fisherman's Bait & Tackle Shack + Drying Rack on sandy shore beside pier entrance
    shack_z = trace_z(world, -13020.0, -2360.0, fallback_z=155.0)
    spawn_mesh(meshes["SM_Fish_ShackAndRack"], "WorkFish_BaitShack", (-13020.0, -2360.0, max(140.0, shack_z)), yaw=-125.0, folder="WorkZones/Fishing")

    # Fish Crates, Bait Barrel & Leaning Fishing Rods (one on pier deck, one on shore!)
    spawn_mesh(meshes["SM_Fish_CratesAndRods"], "WorkFish_CratesPier", (-14450.0, -2760.0, PZ), yaw=-90.0, folder="WorkZones/Fishing")
    shore_cz = trace_z(world, -13120.0, -3320.0, fallback_z=145.0)
    spawn_mesh(meshes["SM_Fish_CratesAndRods"], "WorkFish_CratesShore", (-13120.0, -3320.0, max(130.0, shore_cz)), yaw=140.0, folder="WorkZones/Fishing")
    spawn_light("WorkFish_Light_PierTip", (-14450.0, -2760.0, PZ + 135.0), (1.0, 0.68, 0.34), 320.0, 900.0, "WorkZones/Fishing")

    # Coastal Palms & Stones framing the Fishing Beach
    if palm_mesh:
        for i, (px, py, yaw) in enumerate(((-12850, -1850, 165), (-12950, -3720, -155), (-12550, -3250, 180)), start=1):
            gz = trace_z(world, float(px), float(py), fallback_z=160.0)
            spawn_mesh(palm_mesh, f"WorkFish_Palm_{i:02d}", (px, py, gz - 15.0), yaw=yaw, folder="WorkZones/Fishing")
    if stone_mesh:
        for i, (sx, sy) in enumerate(((-13250, -1980), (-13300, -3650)), start=1):
            gz = trace_z(world, float(sx), float(sy), fallback_z=135.0)
            spawn_mesh(stone_mesh, f"WorkFish_Stone_{i:02d}", (sx, sy, gz - 15.0), yaw=i * 80.0, folder="WorkZones/Fishing")

    unreal.EditorLevelLibrary.save_current_level()
    print("[WORK MAP] Saved /Game/Maps/Main/Map_Island_Main with all 3 detailed Work Zones!")


if __name__ == "__main__":
    print("=== UE5 Main Island Work Zones Import & Assembly START ===")
    reimport_main_grass()
    mats = import_work_textures_and_mats()
    meshes = import_work_meshes(mats)
    assemble_workzones(meshes)
    print("=== UE5 Main Island Work Zones Import & Assembly DONE ===")
