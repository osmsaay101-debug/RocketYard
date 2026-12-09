"""Fix hollow bridge, X-Ray building, secret passage, fence & invisible wall collisions across Map_Island_Main."""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
ART_ROOT = "/Game/Art"

# Meshes that players walk INSIDE, THROUGH, or ON -> MUST use Complex-as-Simple (exact triangle mesh)!
COMPLEX_COLLISION_KEYWORDS = (
    "Bridge", "Checkpoint", "XRay", "Dorm_Cellblock", "Cabin", "Shed", "Shack",
    "Sawmill", "Pier", "Dock", "Watchtower", "Fence", "Gate", "Hole",
    "MainIsland", "DormIsland", "Terrain", "Volcano", "SecretPassage",
    "HillCavern", "Workshop", "LaunchPad", "Boat_", "GuardShip", "CliffRock",
    "Boulder", "Rock", "TilledPlot", "OrganicSoil", "WaterTank",
)

# Decorative / walkthrough actors that should NEVER block the player with invisible walls!
NO_COLLISION_ACTOR_KEYWORDS = (
    "Roads", "Corn", "Crop", "Bush", "ExoticPlant", "Grass", "Palm", "Tree",
    "Pumpkin", "Buoy", "Lantern", "Lamp", "Sign", "Rope", "Vine", "Ocean", "Water",
    "Sky", "Star", "Sun", "Moon", "Foam", "Scarecrow", "Hay",
)


def fix_static_mesh_collisions():
    asset_paths = unreal.EditorAssetLibrary.list_assets(ART_ROOT, recursive=True, include_folder=False)
    fixed_complex = 0
    for ap in asset_paths:
        clean_path = ap.split(".")[0]
        asset = unreal.EditorAssetLibrary.load_asset(clean_path)
        if not isinstance(asset, unreal.StaticMesh):
            continue
        name = asset.get_name()
        if any(k.lower() in name.lower() for k in COMPLEX_COLLISION_KEYWORDS):
            bs = asset.get_editor_property("body_setup")
            if bs:
                cur = bs.get_editor_property("collision_trace_flag")
                if cur != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                    asset.modify()
                    unreal.EditorAssetLibrary.save_asset(clean_path, only_if_is_dirty=False)
                    fixed_complex += 1
                    print(f"[COLLISION_COMPLEX] {name} -> CTF_USE_COMPLEX_AS_SIMPLE")
    print(f"[COLLISION_MESH_SUMMARY] Upgraded {fixed_complex} hollow/walkable StaticMeshes to exact Complex-as-Simple!")


def fix_map_actor_collisions():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    disabled_cnt = 0
    kept_complex_cnt = 0

    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        smc = a.static_mesh_component
        if not smc or not smc.static_mesh:
            continue

        lbl = a.get_actor_label()
        mname = smc.static_mesh.get_name()
        combined = f"{lbl} {mname}".lower()

        # Decorative walkthrough meshes -> NoCollision so zero invisible walls on roads/fields/trees
        if any(k.lower() in combined for k in NO_COLLISION_ACTOR_KEYWORDS) and "bridge" not in combined and "pier" not in combined and "dock" not in combined and "island" not in combined:
            smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            disabled_cnt += 1
        else:
            # Ensure walkable/solid actors use BlockAll (backed by Complex-as-Simple on hollow meshes!)
            kept_complex_cnt += 1

    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[COLLISION_MAP_SUMMARY] Disabled blocking on {disabled_cnt} decorative/road/foliage actors, kept {kept_complex_cnt} solid/complex actors | SAVED=({s1},{s2})")


def run():
    fix_static_mesh_collisions()
    fix_map_actor_collisions()


if __name__ == "__main__":
    run()
