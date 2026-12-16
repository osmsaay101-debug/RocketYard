"""
Rocket Yard - UE5.8 Strait Widening, Elevated Guard X-Ray Building & Buoy Wire Barrier Installer
1. Imports SM_BuoyWireSpan (+ ensures SM_GuardCheckpointBuilding, SM_SeaBuoy, SM_BridgeCageSection, SM_PrisonFenceSection, SM_PrisonFenceHole are loaded)
2. Widens the ocean strait by +2000 UU (+20m) by shifting Dorm Island (SM_DormIsland_Beach, SM_DormIsland_Grass,
   and all Dorm Island compound/yard/cellblock/pier/furniture/light actors) East (+X) by +2000 UU (idempotent — tracks shift via SM_DormIsland_Grass X!).
3. Places IslandBridge cleanly across the wider strait (X = 3820..8780, Z = 400) so it does NOT run inland on Main Island!
4. Places SM_GuardCheckpointBuilding proudly ON TOP of the Main Island shore edge (X = 3480, Y = -14345, Z = 400) — zero buried dirt!
5. Places 8x SM_BridgeCageSection along the bridge + floating SM_SeaBuoy lines WITH SM_BuoyWireSpan barbed wire netting between EVERY pair of buoys + invisible swim barriers!
6. Re-aligns the closed barbed-wire prison fence perimeter & Secret Torn Fence Hole around the shifted Dorm Island compound!
"""

import os
import math
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FBX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")
DEST_PATH = "/Game/Art/DormIsland"
MAT_PATH = "/Game/Art/DormIsland/Materials"

TARGET_DORM_SHIFT_X = 2000.0  # Widen strait by +20m (+2000 UU)

SEC_ASSETS = [
    "SM_GuardCheckpointBuilding",
    "SM_SeaBuoy",
    "SM_BuoyWireSpan",
    "SM_BridgeCageSection",
    "SM_PrisonFenceSection",
    "SM_PrisonFenceHole",
]


def import_security_assets():
    tasks = []
    for name in SEC_ASSETS:
        fbx_file = os.path.join(FBX_DIR, f"{name}.fbx")
        task = unreal.AssetImportTask()
        task.filename = fbx_file
        task.destination_path = DEST_PATH
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = True

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts
        tasks.append(task)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    loaded = {}
    for name in SEC_ASSETS:
        path = f"{DEST_PATH}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(path)
        if not mesh:
            raise RuntimeError(f"Failed to import {path}")

        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            mat = unreal.EditorAssetLibrary.load_asset(f"{MAT_PATH}/{sname}")
            if mat:
                mesh.set_material(i, mat)

        if name in ("SM_GuardCheckpointBuilding", "SM_BridgeCageSection", "SM_PrisonFenceSection", "SM_PrisonFenceHole"):
            body_setup = mesh.get_editor_property("body_setup")
            if body_setup:
                body_setup.set_editor_property(
                    "collision_trace_flag",
                    unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
                )

        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        loaded[name] = mesh
        print(f"[UE5 SEC OK] {name} ({len(slots)} mat slots)")
    return loaded


def spawn_mesh(mesh, label, loc, rot_yaw=0.0, scale=(1.0, 1.0, 1.0), folder="DormIsland/Security"):
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=rot_yaw),
    )
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_actor_scale3d(unreal.Vector(*scale))
    actor.static_mesh_component.set_static_mesh(mesh)
    return actor


def spawn_invisible_blocker(label, loc, size_uu, folder="DormIsland/Security"):
    cube_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_actor_scale3d(unreal.Vector(size_uu[0] / 100.0, size_uu[1] / 100.0, size_uu[2] / 100.0))
    smc = actor.static_mesh_component
    smc.set_static_mesh(cube_mesh)
    smc.set_visibility(False, True)
    smc.set_hidden_in_game(True, True)
    smc.set_collision_profile_name("BlockAll")
    actor.set_actor_hidden_in_game(True)
    return actor


def spawn_sec_light(label, loc, rgb, lumens, rad):
    la = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)
    )
    la.set_actor_label(label)
    la.set_folder_path("DormIsland/Security")
    lc = la.point_light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_light_color(unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    lc.set_intensity(lumens)
    lc.set_attenuation_radius(rad)


def trace_ground_z(world, x, y, fallback_z=360.0):
    hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(x, y, 2000.0),
        unreal.Vector(x, y, -500.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        [],
        unreal.DrawDebugTrace.NONE,
        True,
    )
    if hit:
        try:
            return hit.impact_point.z
        except Exception:
            pass
    return fallback_z


def place_fence_line(world, fence_mesh, hole_mesh, prefix, p0, p1, hole_index=None, outrigger_flip=False):
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    dist = math.hypot(dx, dy)
    n = max(1, int(round(dist / 400.0)))
    yaw = math.degrees(math.atan2(dy, dx))
    if outrigger_flip:
        yaw += 180.0
    step_x = dx / n
    step_y = dy / n
    seg_len = dist / n
    scale_x = seg_len / 400.0

    for i in range(n):
        cx = p0[0] + (i + 0.5) * step_x
        cy = p0[1] + (i + 0.5) * step_y
        gz = trace_ground_z(world, cx, cy, fallback_z=380.0)
        if hole_index is not None and i == hole_index:
            spawn_mesh(hole_mesh, "Dorm_Fence_SecretHole", (cx, cy, gz), rot_yaw=yaw, scale=(scale_x, 1.0, 1.0))
            print(f"[FENCE] Placed SECRET TORN HOLE at ({cx:.0f}, {cy:.0f}, {gz:.0f}), yaw={yaw:.0f}")
        else:
            spawn_mesh(fence_mesh, f"{prefix}_{i+1:02d}", (cx, cy, gz), rot_yaw=yaw, scale=(scale_x, 1.0, 1.0))


def assemble_security(meshes):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
    world = unreal.EditorLevelLibrary.get_editor_world()
    all_actors = list(unreal.EditorLevelLibrary.get_all_level_actors())

    # 1) Clean up previous security actors FIRST so they don't get double-shifted
    remove_prefixes = (
        "Dorm_GuardCheckpoint",
        "Dorm_BridgeCage_",
        "Dorm_DetectorGate_",
        "Dorm_Light_Detector",
        "Dorm_Light_Checkpoint",
        "Dorm_Light_Bridge",
        "Dorm_StraitBuoy_",
        "Dorm_BuoyWire_",
        "Dorm_StraitBarrier_",
        "Dorm_Fence_",
    )
    removed = 0
    remaining = []
    for a in all_actors:
        if a.get_actor_label().startswith(remove_prefixes):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
        else:
            remaining.append(a)
    print(f"[SEC] Removed {removed} old security actors")

    # 2) Check current Dorm Island X shift (idempotent: SM_DormIsland_Grass starts at X=0 -> target X=+2000)
    dorm_grass = next((a for a in remaining if a.get_actor_label() == "SM_DormIsland_Grass"), None)
    cur_shift_x = dorm_grass.get_actor_location().x if dorm_grass else 0.0
    delta_x = TARGET_DORM_SHIFT_X - cur_shift_x

    if abs(delta_x) > 1.0:
        shift_prefixes = (
            "SM_DormIsland_",
            "Dorm_Yard_",
            "Dorm_Cellblock",
            "Dorm_Cell",
            "Dorm_BurnBarrel",
            "Dorm_Scrap_",
            "Dorm_Pier_",
            "Dorm_Light_Corridor",
            "Dorm_Light_Porch",
            "Dorm_Light_BurnBarrel",
            "Dorm_Light_Pier",
        )
        shifted = 0
        for a in remaining:
            if a.get_actor_label().startswith(shift_prefixes):
                loc = a.get_actor_location()
                a.set_actor_location(unreal.Vector(loc.x + delta_x, loc.y, loc.z), False, False)
                shifted += 1
        print(f"[STRAIT] Widened strait by +{delta_x:.0f} UU -> shifted {shifted} Dorm Island actors East!")
    else:
        print(f"[STRAIT] Dorm Island already shifted East by +{cur_shift_x:.0f} UU")

    # 3) Reposition IslandBridge cleanly across the wider strait (X = 3820..8780, Z = 400, NOT buried in Main Island!)
    bridge_y = -14400.0
    BRIDGE_DECK_Z = 400.0  # Clears Main Island shore crest (Z≈380 at X=3480) & Dorm Island landing (Z≈380 at X=8780)
    bridge_actor = next((a for a in remaining if a.get_actor_label() == "IslandBridge"), None)
    if bridge_actor:
        # Original IslandBridge center was 5244 spanning ~4912 UU (2788..7700) at loc.z=317 (deck at ~330).
        # Move center to X=6300 (spans 3844..8756!) and raise Z by +70 UU so deck sits cleanly at Z=400!
        bridge_actor.set_actor_location(unreal.Vector(6300.0, bridge_y, 387.0), False, False)
        print("[BRIDGE] Moved IslandBridge to (6300, -14400, 387) spanning X=3844..8756 at deck Z=400")

    # 4) Place Concrete Guard Checkpoint Building (w/ X-Ray Detector INSIDE!) proudly ON TOP of Main Island shore!
    #    X = 3480 -> building spans 3140..3820, so +X bridge portal (3820) meets first BridgeCage flush!
    #    Z = 400 -> sits cleanly ON TOP of Main Island slope (skirt extends -1.2m down to Z=280, zero buried dirt!)
    cp_x = 3480.0
    cp_y = bridge_y + 55.0
    cp_z = BRIDGE_DECK_Z
    spawn_mesh(meshes["SM_GuardCheckpointBuilding"], "Dorm_GuardCheckpoint_Main", (cp_x, cp_y, cp_z), rot_yaw=0.0)
    spawn_sec_light("Dorm_Light_Checkpoint_XRay", (cp_x + 35.0, cp_y - 55.0, cp_z + 270.0), (1.0, 0.72, 0.44), 340.0, 750.0)
    spawn_sec_light("Dorm_Light_Checkpoint_Booth", (cp_x + 30.0, cp_y + 265.0, cp_z + 270.0), (0.85, 0.95, 1.0), 260.0, 650.0)
    spawn_sec_light("Dorm_Light_Checkpoint_Porch", (cp_x - 380.0, cp_y + 135.0, cp_z + 235.0), (1.0, 0.70, 0.42), 360.0, 850.0)

    # 5) Place 8 High-Detail Industrial Truss Bridge Cage Sections spanning X = 3820 .. 8780 (full 49.6m!)
    for i in range(8):
        bx = 3820.0 + (i + 0.5) * 620.0
        spawn_mesh(meshes["SM_BridgeCageSection"], f"Dorm_BridgeCage_{i+1:02d}", (bx, bridge_y, BRIDGE_DECK_Z), rot_yaw=0.0)
        if i in (1, 4, 6):
            spawn_sec_light(f"Dorm_Light_Bridge_{i+1}", (bx, bridge_y, BRIDGE_DECK_Z + 265.0), (1.0, 0.74, 0.46), 280.0, 800.0)

    # 6) Floating Sea Buoy Lines WITH Barbed-Wire Marine Netting (SM_BuoyWireSpan) between EVERY pair of buoys!
    WATER_Z = 65.0
    buoy_x = 6150.0  # Dead-center of the widened 38.8m ocean strait!

    north_ys = list(range(-13850, -5800, 1000))
    for i, by in enumerate(north_ys):
        spawn_mesh(meshes["SM_SeaBuoy"], f"Dorm_StraitBuoy_N{i+1:02d}", (buoy_x, float(by), WATER_Z), rot_yaw=float((i * 37) % 360))
        if i + 1 < len(north_ys):
            mid_y = 0.5 * (by + north_ys[i + 1])
            spawn_mesh(meshes["SM_BuoyWireSpan"], f"Dorm_BuoyWire_N{i+1:02d}", (buoy_x, mid_y, WATER_Z), rot_yaw=0.0)

    south_ys = list(range(-14950, -25000, -1000))
    for i, by in enumerate(south_ys):
        spawn_mesh(meshes["SM_SeaBuoy"], f"Dorm_StraitBuoy_S{i+1:02d}", (buoy_x, float(by), WATER_Z), rot_yaw=float((i * 53) % 360))
        if i + 1 < len(south_ys):
            mid_y = 0.5 * (by + south_ys[i + 1])
            spawn_mesh(meshes["SM_BuoyWireSpan"], f"Dorm_BuoyWire_S{i+1:02d}", (buoy_x, mid_y, WATER_Z), rot_yaw=0.0)

    # Invisible solid collision walls along the buoy+wire lines (North, South, and UNDER bridge!)
    spawn_invisible_blocker("Dorm_StraitBarrier_North", (buoy_x, -9750.0, 100.0), (220.0, 8600.0, 1800.0))
    spawn_invisible_blocker("Dorm_StraitBarrier_South", (buoy_x, -20100.0, 100.0), (220.0, 10800.0, 1800.0))
    spawn_invisible_blocker("Dorm_StraitBarrier_UnderBridge", (buoy_x, bridge_y, -100.0), (220.0, 620.0, 860.0))

    # 7) Closed Barbed-Wire Prison Fence Perimeter around SHIFTED Dorm Island Compound (+2000 UU East!)
    #    Bridge exits at X = 8780, Y = -14400 (±280 UU -> -14680..-14120)
    #    East fence at X = 13550 (leaves wide ~25m outside-the-fence shore zone out to Wooden Pier at X=15950!)
    f_mesh = meshes["SM_PrisonFenceSection"]
    h_mesh = meshes["SM_PrisonFenceHole"]

    west_x = 8780.0
    east_x = 13550.0
    north_y = -14120.0
    south_y = -18550.0

    place_fence_line(world, f_mesh, h_mesh, "Dorm_Fence_North", (west_x, north_y), (east_x, north_y))
    place_fence_line(world, f_mesh, h_mesh, "Dorm_Fence_West", (west_x, -14680.0), (west_x, south_y))
    place_fence_line(world, f_mesh, h_mesh, "Dorm_Fence_South", (west_x, south_y), (east_x, south_y), outrigger_flip=True)
    place_fence_line(world, f_mesh, h_mesh, "Dorm_Fence_East", (east_x, north_y), (east_x, south_y), hole_index=2, outrigger_flip=True)

    unreal.EditorLevelLibrary.save_current_level()
    print("[SEC] Saved /Game/Maps/Main/Map_Island_Main with wider strait, elevated Guard Building & buoy wire barrier!")


if __name__ == "__main__":
    print("=== UE5 Strait Widening, Guard Building & Buoy Wire START ===")
    sec_meshes = import_security_assets()
    assemble_security(sec_meshes)
    print("=== UE5 Strait Widening, Guard Building & Buoy Wire DONE ===")
