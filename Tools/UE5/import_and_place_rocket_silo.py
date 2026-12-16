"""
Rocket Yard - UE5.8 Secret Rocket Mine Silo Importer & Forested Hilltop Assembler
1. Re-imports carved SM_MainIsland_Grass.obj (open cavern interior & sky chimney)
2. Imports SM_RocketMineSilo_HillCavern & SM_RocketMineSilo_Workshop into /Game/Art/RocketSilo/
3. Wires all PBR materials + sets ComplexAsSimple collision
4. Places the Silo at (4550, 11050, -140) with clean +X timber mine tunnel portal ready for Kisi 2's future mine cave
5. Places SM_Rocket_Full on the central stone launch pad (hidden below the hilltop rim!)
6. Densely forests the natural sloped hill exterior with 18 coastal trees, 12 cliff rocks & 18 bushes!
"""

import os
import math
import random
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
SILO_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\RocketSilo")
LOWPOLY_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")
SILO_UE = "/Game/Art/RocketSilo"

MAT_LOOKUP = {
    "M_Nature_CliffRock":   "/Game/Art/DormIsland/Materials/M_Nature_CliffRock",
    "M_Nature_Bark":        "/Game/Art/DormIsland/Materials/M_Nature_Bark",
    "M_Nature_Foliage":     "/Game/Art/DormIsland/Materials/M_Nature_Foliage",
    "M_Dorm_WoodWorn":      "/Game/Art/DormIsland/Materials/M_Dorm_WoodWorn",
    "M_Dorm_RustyIron":     "/Game/Art/DormIsland/Materials/M_Dorm_RustyIron",
    "M_Dorm_DirtySteel":    "/Game/Art/DormIsland/Materials/M_Dorm_DirtySteel",
    "M_Dorm_ConcreteDark":  "/Game/Art/DormIsland/Materials/M_Dorm_ConcreteDark",
    "M_Dorm_BarrelYellow":  "/Game/Art/DormIsland/Materials/M_Dorm_BarrelYellow",
    "M_Dorm_CorrugatedOrg": "/Game/Art/DormIsland/Materials/M_Dorm_CorrugatedOrg",
    "M_Dorm_LampGlow":      "/Game/Art/DormIsland/Materials/M_Dorm_LampGlow",
    "M_Grass_Tex":          "/Game/Art/Materials/M_Grass_Tex",
}


def reimport_main_grass():
    for name, mat_path in (("SM_MainIsland_Grass", "/Game/Art/Materials/M_Grass_Tex"),
                           ("SM_MainIsland_Beach", "/Game/Art/Materials/M_Sand_Tex")):
        task = unreal.AssetImportTask()
        task.filename = os.path.join(LOWPOLY_DISK, f"{name}.obj")
        task.destination_path = "/Game/Art/LowPoly"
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
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

        mesh = unreal.EditorAssetLibrary.load_asset(f"/Game/Art/LowPoly/{name}")
        mat = unreal.EditorAssetLibrary.load_asset(mat_path)
        if mesh and mat:
            for i in range(max(1, len(mesh.get_editor_property("static_materials")))):
                mesh.set_material(i, mat)
            bs = mesh.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            unreal.EditorAssetLibrary.save_asset(f"/Game/Art/LowPoly/{name}", only_if_is_dirty=False)
            print(f"[SILO] Reimported carved {name}")


def import_silo_meshes():
    names = ["SM_RocketMineSilo_HillCavern", "SM_RocketMineSilo_Workshop"]
    tasks = []
    for name in names:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SILO_DISK, f"{name}.fbx")
        t.destination_path = SILO_UE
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
    for name in names:
        path = f"{SILO_UE}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(path)
        if not mesh:
            raise RuntimeError(f"Failed to import {path}")
        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            if sname in MAT_LOOKUP:
                mat = unreal.EditorAssetLibrary.load_asset(MAT_LOOKUP[sname])
                if mat:
                    mesh.set_material(i, mat)
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        loaded[name] = mesh
        print(f"[SILO MESH OK] {name} ({len(slots)} mat slots)")
    return loaded


def spawn_mesh(mesh, label, loc, yaw=0.0, scale=(1.0, 1.0, 1.0), folder="RocketMineSilo"):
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


def spawn_light(label, loc, rgb, lumens, rad):
    la = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight, unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0)
    )
    la.set_actor_label(label)
    la.set_folder_path("RocketMineSilo")
    lc = la.point_light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_light_color(unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    lc.set_intensity(lumens)
    lc.set_attenuation_radius(rad)


def trace_surface_z(world, x, y, fallback_z=500.0):
    hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(x, y, 2500.0),
        unreal.Vector(x, y, -300.0),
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


def place_silo(meshes):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
    world = unreal.EditorLevelLibrary.get_editor_world()

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if a.get_actor_label().startswith("RocketSilo_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[SILO] Removed {removed} old RocketSilo actors")

    # Silo center at (3650, 11050, Z=+120) — DRY (+55cm ABOVE Ocean_Water at Z=65!)
    # and completely clear of Kisi 2's MineCliff/MineVein!
    CX, CY, CZ = 3650.0, 11050.0, 120.0

    # Remove any old Main Island OakTree/PineTree standing inside the 14m cavern footprint!
    cleared_trees = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("OakTree_") or lbl.startswith("PineTree_"):
            loc = a.get_actor_location()
            if math.hypot(loc.x - CX, loc.y - CY) < 1450.0:
                unreal.EditorLevelLibrary.destroy_actor(a)
                cleared_trees += 1
    print(f"[SILO] Cleared {cleared_trees} existing trees inside cavern footprint")

    spawn_mesh(meshes["SM_RocketMineSilo_HillCavern"], "RocketSilo_HillCavern", (CX, CY, CZ), yaw=0.0)
    spawn_mesh(meshes["SM_RocketMineSilo_Workshop"], "RocketSilo_Workshop", (CX, CY, CZ), yaw=0.0)

    # Place SM_Rocket_Full right on the central stone launch pad (Z = +120 + 65 = +185)
    rocket_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/Rocket/SM_Rocket_Full")
    if rocket_mesh:
        spawn_mesh(rocket_mesh, "RocketSilo_Rocket_Preview", (CX, CY, CZ + 65.0), yaw=0.0)
        print("[SILO] Placed SM_Rocket_Full on dry central launch pad!")

    # Warm mine lantern lights inside tunnel & cavern scaffolding
    spawn_light("RocketSilo_Light_Tunnel1", (CX + 1380.0, CY, CZ + 260.0), (1.0, 0.58, 0.22), 340.0, 950.0)
    spawn_light("RocketSilo_Light_Tunnel2", (CX + 1030.0, CY, CZ + 260.0), (1.0, 0.58, 0.22), 340.0, 950.0)
    spawn_light("RocketSilo_Light_CavernL", (CX - 420.0, CY - 420.0, CZ + 260.0), (1.0, 0.62, 0.28), 380.0, 1100.0)
    spawn_light("RocketSilo_Light_CavernR", (CX - 400.0, CY + 440.0, CZ + 260.0), (1.0, 0.62, 0.28), 380.0, 1100.0)

    # Densely Forest ONLY the OUTER Sloped Hill (strictly outside r > 12.8m so ZERO trees enter cavern!)
    tree_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CoastalTree")
    cliff_a   = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CliffRock_A")
    cliff_b   = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CliffRock_B")
    bush_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CoastalBush")

    rng = random.Random(3030)

    if tree_mesh:
        for i in range(12):
            ang = (i / 12.0) * math.pi * 2.0 + rng.uniform(-0.10, 0.10)
            if abs(math.atan2(math.sin(ang), math.cos(ang))) < 0.35:
                continue
            r = rng.uniform(1280.0, 1580.0)
            tx, ty = CX + math.cos(ang) * r, CY + math.sin(ang) * r
            tz = trace_surface_z(world, tx, ty, fallback_z=750.0)
            s = rng.uniform(0.95, 1.25)
            spawn_mesh(tree_mesh, f"RocketSilo_Tree_Upper_{i+1:02d}", (tx, ty, tz - 45.0), rng.uniform(0, 360), (s, s, s), "RocketMineSilo/Foliage")

        for i in range(14):
            ang = (i / 14.0) * math.pi * 2.0 + 0.22 + rng.uniform(-0.10, 0.10)
            if abs(math.atan2(math.sin(ang), math.cos(ang))) < 0.38:
                continue
            r = rng.uniform(1720.0, 2220.0)
            tx, ty = CX + math.cos(ang) * r, CY + math.sin(ang) * r
            tz = trace_surface_z(world, tx, ty, fallback_z=380.0)
            s = rng.uniform(1.00, 1.35)
            spawn_mesh(tree_mesh, f"RocketSilo_Tree_Lower_{i+1:02d}", (tx, ty, tz - 45.0), rng.uniform(0, 360), (s, s, s), "RocketMineSilo/Foliage")

    if cliff_a and cliff_b:
        for i in range(12):
            ang = (i / 12.0) * math.pi * 2.0 + rng.uniform(-0.10, 0.10)
            r = rng.uniform(760.0, 920.0)  # Crown of the rocky hill rim (outside 5.6m chimney!)
            rx, ry = CX + math.cos(ang) * r, CY + math.sin(ang) * r
            rz = trace_surface_z(world, rx, ry, fallback_z=1250.0)
            s = rng.uniform(0.85, 1.20)
            spawn_mesh(cliff_a if (i % 2 == 0) else cliff_b, f"RocketSilo_RimRock_{i+1:02d}", (rx, ry, rz - 70.0), rng.uniform(0, 360), (s, s, s), "RocketMineSilo/Foliage")

    if bush_mesh:
        for i in range(18):
            ang = (i / 18.0) * math.pi * 2.0 + rng.uniform(-0.08, 0.08)
            if abs(math.atan2(math.sin(ang), math.cos(ang))) < 0.35:
                continue
            r = rng.uniform(1080.0, 1820.0)
            bx, by = CX + math.cos(ang) * r, CY + math.sin(ang) * r
            bz = trace_surface_z(world, bx, by, fallback_z=680.0)
            s = rng.uniform(0.95, 1.40)
            spawn_mesh(bush_mesh, f"RocketSilo_Bush_{i+1:02d}", (bx, by, bz - 25.0), rng.uniform(0, 360), (s, s, s), "RocketMineSilo/Foliage")

    unreal.EditorLevelLibrary.save_current_level()
    print("[SILO] Saved /Game/Maps/Main/Map_Island_Main with Secret Rocket Mine Silo + Forested Hilltop!")


if __name__ == "__main__":
    print("=== UE5 Secret Rocket Mine Silo Import & Placement START ===")
    reimport_main_grass()
    silo_meshes = import_silo_meshes()
    place_silo(silo_meshes)
    print("=== UE5 Secret Rocket Mine Silo Import & Placement DONE ===")
