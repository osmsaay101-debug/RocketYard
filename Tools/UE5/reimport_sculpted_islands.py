"""
Rocket Yard - Re-import Fixed Upward-Normal Dorm Island + Add Natural Rocks, Stones & Trees
1. Re-imports SM_DormIsland_Grass.obj (M_Grass_Tex) & SM_DormIsland_Beach.obj (M_Sand_Tex) with ComplexAsSimple
2. Places coastal cliff rocks (SM_CliffRock), scattered stones (SM_MineRock), palm trees (SM_PalmTree),
   and oak/pine trees (SM_OakTree, SM_PineTree) around Dorm Island's sandy coast & grassy slopes!
3. Re-snaps Pier BurnBarrel & Pier Scrap cleanly to the East sandy beach surface and saves Map_Island_Main.umap.
"""

import os
import random
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
LOWPOLY_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\LowPoly")
DEST_PATH = "/Game/Art/LowPoly"

REIMPORT_SPECS = [
    ("SM_DormIsland_Grass", "/Game/Art/Materials/M_Grass_Tex"),
    ("SM_DormIsland_Beach", "/Game/Art/Materials/M_Sand_Tex"),
]


def reimport_dorm_island():
    tasks = []
    for name, _ in REIMPORT_SPECS:
        obj_file = os.path.join(LOWPOLY_DIR, f"{name}.obj")
        task = unreal.AssetImportTask()
        task.filename = obj_file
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
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts
        tasks.append(task)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    for name, mat_path in REIMPORT_SPECS:
        asset_path = f"{DEST_PATH}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not mesh:
            raise RuntimeError(f"Failed to reimport {asset_path}")
        mat = unreal.EditorAssetLibrary.load_asset(mat_path)
        if mat:
            slots = mesh.get_editor_property("static_materials")
            for i in range(max(1, len(slots))):
                mesh.set_material(i, mat)
        body_setup = mesh.get_editor_property("body_setup")
        if body_setup:
            body_setup.set_editor_property(
                "collision_trace_flag",
                unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
            )
        unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)
        print(f"[TERRAIN OK] Reimported {name} (upward +Z normals, {mat_path})")


def trace_ground_z(world, x, y, fallback_z=200.0):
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


def spawn_prop(mesh, label, loc, yaw, scale_xyz, folder="DormIsland/Nature"):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
    )
    a.set_actor_label(label)
    a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(*scale_xyz))
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def decorate_dorm_island():
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
    world = unreal.EditorLevelLibrary.get_editor_world()

    # Remove previous nature props & ensure Dorm Island meshes are at (0,0,0)
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("Dorm_Nature_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
        elif lbl in ("SM_DormIsland_Grass", "SM_DormIsland_Beach"):
            a.set_actor_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
        elif lbl == "Dorm_Pier_BurnBarrel":
            loc = a.get_actor_location()
            gz = trace_ground_z(world, loc.x, loc.y, fallback_z=155.0)
            a.set_actor_location(unreal.Vector(loc.x, loc.y, gz), False, False)
        elif lbl == "Dorm_Pier_Scrap":
            loc = a.get_actor_location()
            gz = trace_ground_z(world, loc.x, loc.y, fallback_z=155.0)
            a.set_actor_location(unreal.Vector(loc.x, loc.y, gz), False, False)
    print(f"[NATURE] Cleared {removed} old Dorm_Nature actors")

    cliff_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_CliffRock")
    stone_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_MineRock")
    palm_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_PalmTree")
    oak_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_OakTree")
    pine_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_PineTree")

    rng = random.Random(2026)

    # 1) Coastal Cliff Rocks along steep West (strait), North & South rocky shorelines
    cliff_coords = [
        # West strait cliffs (south of bridge)
        (8250, -15300, 0.95), (8180, -16250, 1.10), (8220, -17200, 1.05),
        (8350, -18150, 1.15), (8600, -18950, 1.00),
        # South rocky shore
        (9650, -19150, 1.15), (10850, -19200, 1.25), (12100, -19150, 1.10),
        (13300, -19050, 1.05), (14400, -18600, 0.95),
        # North rocky shore (north of bridge)
        (8650, -13550, 0.95), (9850, -13500, 1.10), (11150, -13500, 1.15),
        (12450, -13550, 1.05), (13750, -13650, 0.95), (14850, -13850, 0.85),
    ]
    if cliff_mesh:
        for i, (cx, cy, sc) in enumerate(cliff_coords, start=1):
            gz = trace_ground_z(world, float(cx), float(cy), fallback_z=120.0)
            s = sc * rng.uniform(0.90, 1.12)
            spawn_prop(cliff_mesh, f"Dorm_Nature_Cliff_{i:02d}", (cx, cy, gz - 65.0), rng.uniform(0, 360), (s, s, s * rng.uniform(0.85, 1.15)))

    # 2) Scattered Medium & Small Coastal Stones / Boulders (sandy beach, East pier cove, fence corners)
    stone_coords = [
        # East sandy beach & pier cove (clear of direct hole->pier path at Y≈-15000)
        (14100, -14250, 0.65), (14650, -14150, 0.55), (15200, -14250, 0.70),
        (14250, -15850, 0.60), (14850, -16250, 0.75), (15350, -16600, 0.65),
        (14150, -17250, 0.80), (14700, -17650, 0.70), (13850, -17950, 0.60),
        # Along outer grass edges & near bridge landing
        (8950, -15250, 0.50), (8950, -17850, 0.60), (10400, -13850, 0.55),
        (12200, -13850, 0.65), (11800, -18780, 0.55), (13150, -18750, 0.65),
    ]
    if stone_mesh:
        for i, (sx, sy, sc) in enumerate(stone_coords, start=1):
            gz = trace_ground_z(world, float(sx), float(sy), fallback_z=200.0)
            s = sc * rng.uniform(0.85, 1.20)
            spawn_prop(stone_mesh, f"Dorm_Nature_Stone_{i:02d}", (sx, sy, gz - 25.0), rng.uniform(0, 360), (s, s, s * rng.uniform(0.7, 1.0)))

    # 3) Palm Trees along the golden sandy East beach & Pier Cove (outside the fence!)
    palm_coords = [
        (14450, -14350, 1.05), (15050, -14380, 0.95), (14750, -15650, 1.10),
        (15250, -15950, 1.00), (14500, -16650, 1.15), (15050, -17150, 0.95),
        (14200, -17750, 1.05), (13950, -14050, 0.90),
    ]
    if palm_mesh:
        for i, (px, py, sc) in enumerate(palm_coords, start=1):
            gz = trace_ground_z(world, float(px), float(py), fallback_z=180.0)
            s = sc * rng.uniform(0.92, 1.12)
            spawn_prop(palm_mesh, f"Dorm_Nature_Palm_{i:02d}", (px, py, gz - 20.0), rng.uniform(0, 360), (s, s, s))

    # 4) Oak & Pine Trees on the grassy slopes outside the Concrete Yard & Compound Fence
    tree_coords = [
        (9450, -13820, 0.95, True), (10650, -13780, 1.05, False), (12050, -13800, 1.00, True),
        (13200, -13850, 0.90, False), (9250, -18820, 1.05, True), (10550, -18850, 1.10, False),
        (11950, -18850, 0.95, True), (13150, -18780, 1.00, False),
        # A couple of trees inside the wide grassy corners of the compound (clear of concrete yard X=10950..13350)
        (9450, -16050, 0.95, True), (9400, -17450, 1.05, False), (9850, -14650, 0.90, True),
    ]
    for i, (tx, ty, sc, is_oak) in enumerate(tree_coords, start=1):
        tmesh = oak_mesh if (is_oak and oak_mesh) else pine_mesh
        if tmesh:
            gz = trace_ground_z(world, float(tx), float(ty), fallback_z=420.0)
            s = sc * rng.uniform(0.92, 1.10)
            spawn_prop(tmesh, f"Dorm_Nature_Tree_{i:02d}", (tx, ty, gz - 25.0), rng.uniform(0, 360), (s, s, s))

    unreal.EditorLevelLibrary.save_current_level()
    print("[MAP] Saved /Game/Maps/Main/Map_Island_Main with fixed Dorm Island + cliffs, stones, palms & trees!")


if __name__ == "__main__":
    print("=== Fixing Dorm Island Normals & Populating Nature START ===")
    reimport_dorm_island()
    decorate_dorm_island()
    print("=== Fixing Dorm Island Normals & Populating Nature DONE ===")
