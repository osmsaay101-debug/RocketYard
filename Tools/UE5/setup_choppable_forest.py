"""Import woodcutting SFX, remove old Logging popup node, convert ALL trees to AChoppableTree & densify the forest!"""

import os
import math
import random
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
AUDIO_DIR = os.path.join(unreal.Paths.project_content_dir(), "Audio", "Environment")
AUDIO_UE = "/Game/Audio/Environment"

TREE_MESH_KEYWORDS = ("oaktree", "pinetree", "palmtree", "coastaltree")


def import_wood_sfx():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for name in ("SFX_Wood_Chop", "SFX_Tree_Fall"):
        p = os.path.join(AUDIO_DIR, f"{name}.wav")
        if os.path.exists(p):
            t = unreal.AssetImportTask()
            t.filename = p
            t.destination_path = AUDIO_UE
            t.destination_name = name
            t.replace_existing = True
            t.automated = True
            t.save = False
            tasks.append(t)
    if tasks:
        asset_tools.import_asset_tasks(tasks)
    for name in ("SFX_Wood_Chop", "SFX_Tree_Fall"):
        sw = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/{name}")
        if sw:
            sw.set_editor_property("looping", False)
            unreal.EditorAssetLibrary.save_asset(sw.get_path_name(), only_if_is_dirty=False)
    print("[FOREST_SFX] Imported SFX_Wood_Chop & SFX_Tree_Fall!")


def is_tree_static_mesh_actor(actor):
    if not isinstance(actor, unreal.StaticMeshActor):
        return False
    smc = actor.static_mesh_component
    if not smc or not smc.static_mesh:
        return False
    mname = smc.static_mesh.get_name().lower()
    return any(k in mname for k in TREE_MESH_KEYWORDS)


def run():
    import_wood_sfx()

    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    tree_cls = unreal.load_class(None, "/Script/RocketYard.ChoppableTree")
    if not tree_cls:
        raise RuntimeError("Failed to load /Script/RocketYard.ChoppableTree")

    chop_sfx = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/SFX_Wood_Chop")
    fall_sfx = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_UE}/SFX_Tree_Fall")

    existing_trees = []
    tree_mesh_palette = []
    avoid_points = []

    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()

        # Remove old popup Logging WorkNode (now all trees are directly choppable!)
        if lbl == "K1_WorkNode_Logging":
            unreal.EditorLevelLibrary.destroy_actor(a)
            print("[FOREST] Removed old popup K1_WorkNode_Logging!")
            continue

        # Remove previously added extra forest trees on re-run
        if lbl.startswith("ForestDense_Tree_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            continue

        # Collect existing StaticMesh trees to convert into AChoppableTree
        if is_tree_static_mesh_actor(a):
            smc = a.static_mesh_component
            mats = [smc.get_material(i) for i in range(smc.get_num_materials())]
            existing_trees.append((
                lbl,
                smc.static_mesh,
                mats,
                a.get_actor_location(),
                a.get_actor_rotation(),
                a.get_actor_scale3d(),
                a.get_folder_path(),
            ))
            if smc.static_mesh not in tree_mesh_palette and "palm" not in smc.static_mesh.get_name().lower():
                tree_mesh_palette.append(smc.static_mesh)
            unreal.EditorLevelLibrary.destroy_actor(a)
            continue

        # Collect buildings / towers / workzones to keep new forest trees clear of them
        if any(k in lbl.lower() for k in ("sawmill", "watchtower", "shed", "cabin", "shack", "checkpoint", "mine", "sign", "barrel", "timber", "burn")):
            avoid_points.append((a.get_actor_location(), 650.0))

    def spawn_choppable(label, mesh, mats, loc, rot, scl, folder):
        t = unreal.EditorLevelLibrary.spawn_actor_from_class(tree_cls, loc, rot)
        t.set_actor_label(label)
        t.set_folder_path(folder if folder else "MainIsland/Forest")
        tm = t.get_editor_property("tree_mesh")
        if tm and mesh:
            tm.set_static_mesh(mesh)
            tm.set_relative_scale3d(scl)
            for idx, m in enumerate(mats):
                if m:
                    tm.set_material(idx, m)
        if chop_sfx:
            t.set_editor_property("chop_hit_sound", chop_sfx)
        if fall_sfx:
            t.set_editor_property("tree_fall_sound", fall_sfx)
        return t

    # 1) Convert EVERY existing tree on the map to AChoppableTree!
    for lbl, mesh, mats, loc, rot, scl, folder in existing_trees:
        spawn_choppable(lbl, mesh, mats, loc, rot, scl, folder)
        avoid_points.append((loc, 420.0))
    print(f"[FOREST] Converted {len(existing_trees)} existing trees into AChoppableTree!")

    # 2) Densify the Left & Right Forest Zones around Logging with ~55 new trees!
    if not tree_mesh_palette:
        for p in ("/Game/Art/LowPoly/SM_OakTree", "/Game/Art/LowPoly/SM_PineTree"):
            m = unreal.EditorAssetLibrary.load_asset(p)
            if m:
                tree_mesh_palette.append(m)

    world = unreal.EditorLevelLibrary.get_editor_world()
    rng = random.Random(2026)

    # Left forest (-7400..-3100, Y -5800..-1200) & Right forest (-500..+3600, Y -5800..-1400)
    forest_zones = [
        (-7400.0, -3200.0, -5600.0, -1400.0, 30),  # West Forest (left of Logging)
        ( -400.0,  3400.0, -5600.0, -1500.0, 28),  # East Forest (right of Logging)
    ]

    added = 0
    for xmin, xmax, ymin, ymax, target_cnt in forest_zones:
        attempts = 0
        zone_added = 0
        while zone_added < target_cnt and attempts < target_cnt * 14:
            attempts += 1
            x = rng.uniform(xmin, xmax)
            y = rng.uniform(ymin, ymax)

            # Keep central logging road corridor (-2400..-1100) clear
            if -2550.0 < x < -1050.0 and -6000.0 < y < 500.0:
                continue

            # Keep clear of buildings & existing trees
            too_close = False
            for ap, rad in avoid_points:
                if math.hypot(x - ap.x, y - ap.y) < rad:
                    too_close = True
                    break
            if too_close:
                continue

            # Raycast down onto MainIsland terrain to get exact ground Z
            start = unreal.Vector(x, y, 2200.0)
            end = unreal.Vector(x, y, 200.0)
            hit = unreal.SystemLibrary.line_trace_single(
                world, start, end,
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                True, [], unreal.DrawDebugTrace.NONE, True
            )
            if not hit:
                continue
            hit_loc = hit.to_tuple()[4]
            hit_norm = hit.to_tuple()[6]
            # Only place on dry, reasonably flat grass (Z > 360, slope normal.z > 0.78)
            if hit_loc.z < 360.0 or hit_loc.z > 980.0 or hit_norm.z < 0.78:
                continue

            mesh = rng.choice(tree_mesh_palette)
            yaw = rng.uniform(0.0, 360.0)
            sc = rng.uniform(0.92, 1.32)
            loc = unreal.Vector(hit_loc.x, hit_loc.y, hit_loc.z - 12.0)
            spawn_choppable(
                f"ForestDense_Tree_{added+1:03d}",
                mesh, [], loc, unreal.Rotator(0.0, 0.0, yaw),
                unreal.Vector(sc, sc, sc), "MainIsland/Forest"
            )
            avoid_points.append((loc, 440.0))
            added += 1
            zone_added += 1

    print(f"[FOREST] Added {added} new dense forest AChoppableTrees!")

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[FOREST_SAVED] Total choppable trees={len(existing_trees) + added} | SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
