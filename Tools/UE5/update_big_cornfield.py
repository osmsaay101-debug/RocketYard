import os, unreal

_RY_ROOT = __import__("os").path.normpath(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))  # F7-04: repo root
WORK_DISK = __import__("os").path.join(_RY_ROOT, "SourceArt", r"Art\WorkZones")
WORK_UE = "/Game/Art/WorkZones"

MAT_MAP = {
    "M_Work_TilledSoil":  "/Game/Art/WorkZones/Materials/M_Work_TilledSoil",
    "M_Work_CropGreen":   "/Game/Art/WorkZones/Materials/M_Work_CropGreen",
    "M_Work_HayStraw":    "/Game/Art/WorkZones/Materials/M_Work_HayStraw",
    "M_Dorm_WoodWorn":    "/Game/Art/DormIsland/Materials/M_Dorm_WoodWorn",
    "M_Nature_Bark":      "/Game/Art/DormIsland/Materials/M_Nature_Bark",
    "M_Dorm_RoofTeal":    "/Game/Art/DormIsland/Materials/M_Dorm_RoofTeal",
    "M_Dorm_CobaltBlue":  "/Game/Art/DormIsland/Materials/M_Dorm_CobaltBlue",
}

names = ["SM_Farm_BigSoilField", "SM_Farm_CornFieldCrops"]
tasks = []
for name in names:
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
    opts.static_mesh_import_data.auto_generate_collision = (name == "SM_Farm_BigSoilField")
    t.options = opts
    tasks.append(t)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

loaded = {}
for name in names:
    path = f"{WORK_UE}/{name}"
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        sname = str(slot.material_slot_name)
        if sname in MAT_MAP:
            m = unreal.EditorAssetLibrary.load_asset(MAT_MAP[sname])
            if m:
                mesh.set_material(i, m)
    if name == "SM_Farm_BigSoilField":
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    loaded[name] = mesh
    print(f"[CORN UE5 OK] {name} ({len(slots)} mats)")

# Update Farm Zone in Map_Island_Main
unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
removed = 0
for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
    lbl = a.get_actor_label()
    if lbl.startswith(("WorkFarm_Plot_", "WorkFarm_BigSoil", "WorkFarm_CornCrops", "WorkFarm_Fence")):
        unreal.EditorLevelLibrary.destroy_actor(a)
        removed += 1
    elif lbl == "WorkFarm_Shed":
        # Shift Shed slightly West so the giant 15.6m x 13.6m cornfield sits right in front of it!
        a.set_actor_location(unreal.Vector(-6450.0, -6800.0, 640.0), False, False)
    elif lbl == "WorkFarm_Light_ShedPorch":
        a.set_actor_location(unreal.Vector(-6080.0, -6800.0, 900.0), False, False)
    elif lbl == "WorkFarm_HayCart_01":
        a.set_actor_location(unreal.Vector(-6220.0, -7520.0, 640.0), False, False)
    elif lbl == "WorkFarm_HayCart_02":
        a.set_actor_location(unreal.Vector(-6220.0, -6080.0, 640.0), False, False)
print(f"[CORN MAP] Removed {removed} old small plots/fences")

def spawn_m(mesh, lbl, loc, yaw=0.0, no_col=False):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw)
    )
    a.set_actor_label(lbl)
    a.set_folder_path("WorkZones/Farm")
    a.static_mesh_component.set_static_mesh(mesh)
    if no_col:
        a.static_mesh_component.set_collision_profile_name("NoCollision")
    return a

FZ = 640.0
# Place ONE Giant Walk-In Cornfield at (-4880, -6800, 640) — spans X=-5660..-4100, Y=-7480..-6120!
spawn_m(loaded["SM_Farm_BigSoilField"], "WorkFarm_BigSoilField", (-4880.0, -6800.0, FZ), yaw=0.0, no_col=False)
spawn_m(loaded["SM_Farm_CornFieldCrops"], "WorkFarm_CornCrops", (-4880.0, -6800.0, FZ), yaw=0.0, no_col=True)

# Re-place wider rustic wooden farm fence around the big cornfield & shed!
fence_m = unreal.EditorAssetLibrary.load_asset("/Game/Art/WorkZones/SM_Farm_WoodFence")
if fence_m:
    for i, fx in enumerate((-6650.0, -6250.0, -5850.0, -5450.0, -5050.0, -4650.0, -4250.0), start=1):
        spawn_m(fence_m, f"WorkFarm_FenceN_{i:02d}", (fx, -5780.0, FZ), yaw=0.0)
        spawn_m(fence_m, f"WorkFarm_FenceS_{i:02d}", (fx, -7820.0, FZ), yaw=0.0)
    for i, fy in enumerate((-7620.0, -7220.0, -6820.0, -6420.0, -6020.0), start=1):
        spawn_m(fence_m, f"WorkFarm_FenceW_{i:02d}", (-6880.0, fy, FZ), yaw=90.0)

unreal.EditorLevelLibrary.save_current_level()
print("[CORN MAP] Saved Map_Island_Main with Giant Walk-In Cornfield & Hidden Center Clearing!")
