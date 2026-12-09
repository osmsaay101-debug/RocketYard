import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
ART_ROOT = "/Game/Art"

NEVER_CULL_KEYWORDS = (
    "MainIsland", "DormIsland", "Terrain", "Volcano", "Bridge", "Ocean", "Water",
    "Sky", "Star", "Sun", "Moon", "Boat", "Ship", "Rocket", "Watchtower",
    "SecretPassage", "Crater", "Dock", "Pier", "XRay", "Checkpoint",
)


def make_lod_options(tiers):
    opts = unreal.StaticMeshReductionOptions()
    settings = []
    for pct, screen_sz in tiers:
        s = unreal.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = screen_sz
        settings.append(s)
    opts.reduction_settings = settings
    opts.auto_compute_lod_screen_size = False
    return opts


def get_mesh_tris(sm_sub, asset, lod_idx=0):
    if hasattr(asset, "get_num_triangles"):
        return int(asset.get_num_triangles(lod_idx))
    if hasattr(sm_sub, "get_number_verts"):
        return int(sm_sub.get_number_verts(asset, lod_idx))
    return 0


def optimize_static_meshes():
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    asset_paths = unreal.EditorAssetLibrary.list_assets(ART_ROOT, recursive=True, include_folder=False)

    heavy_opts = make_lod_options([(1.0, 1.0), (0.50, 0.45), (0.22, 0.20), (0.09, 0.08)])
    med_opts   = make_lod_options([(1.0, 1.0), (0.45, 0.38), (0.18, 0.14)])

    upgraded_heavy = 0
    upgraded_med = 0
    skipped = 0
    total_lod0_tris = 0
    total_lod_last_tris = 0

    for ap in asset_paths:
        clean_path = ap.split(".")[0]
        asset = unreal.EditorAssetLibrary.load_asset(clean_path)
        if not isinstance(asset, unreal.StaticMesh):
            continue

        lod_count = sm_sub.get_lod_count(asset)
        num_tris = get_mesh_tris(sm_sub, asset, 0)
        if num_tris < 2000 or lod_count >= 3:
            skipped += 1
            continue

        if num_tris >= 10000:
            res = sm_sub.set_lods(asset, heavy_opts)
            if res > 1:
                unreal.EditorAssetLibrary.save_asset(clean_path, only_if_is_dirty=False)
                last_tris = get_mesh_tris(sm_sub, asset, res - 1)
                total_lod0_tris += num_tris
                total_lod_last_tris += last_tris
                upgraded_heavy += 1
                print(f"[LOD_HEAVY] {asset.get_name()}: {num_tris:,} -> LOD{res-1}={last_tris:,} tris ({res} LODs)")
        else:
            res = sm_sub.set_lods(asset, med_opts)
            if res > 1:
                unreal.EditorAssetLibrary.save_asset(clean_path, only_if_is_dirty=False)
                last_tris = get_mesh_tris(sm_sub, asset, res - 1)
                total_lod0_tris += num_tris
                total_lod_last_tris += last_tris
                upgraded_med += 1

    print(
        f"[LOD_SUMMARY] Upgraded {upgraded_heavy} heavy + {upgraded_med} medium StaticMeshes "
        f"(skipped {skipped} already-light/LOD'd). Far-LOD triangle reduction: "
        f"{total_lod0_tris:,} -> {total_lod_last_tris:,} tris!"
    )


def optimize_map_culling_and_lights():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    culled_small = 0
    culled_med = 0
    kept_infinite = 0
    lights_opt = 0

    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        # Only touch actors in the PersistentLevel (never K2's Map_Cave_Interior sublevel!)
        outer_name = actor.get_outer().get_outer().get_name() if actor.get_outer() and actor.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue

        lbl = actor.get_actor_label()

        # 1) Disable expensive dynamic shadow casting on small decorative outdoor NightGlowLights
        if isinstance(actor, unreal.PointLight):
            tags = [str(t) for t in actor.tags]
            if "NightGlowLight" in tags or "Lantern" in lbl or "Lamp" in lbl or "Torch" in lbl:
                lc = actor.point_light_component
                if lc and lc.get_editor_property("cast_shadows"):
                    lc.set_editor_property("cast_shadows", False)
                    lights_opt += 1
            continue

        # 2) Smart MaxDrawDistance on StaticMeshActors
        if not isinstance(actor, unreal.StaticMeshActor):
            continue
        smc = actor.static_mesh_component
        if not smc or not smc.static_mesh:
            continue

        if any(k.lower() in lbl.lower() for k in NEVER_CULL_KEYWORDS):
            smc.set_editor_property("ld_max_draw_distance", 0.0)
            kept_infinite += 1
            continue

        _orig, extent = actor.get_actor_bounds(only_colliding_components=False)
        radius = max(extent.x, extent.y, extent.z)

        if radius < 300.0:
            smc.set_editor_property("ld_max_draw_distance", 14000.0)
            culled_small += 1
        elif radius < 900.0:
            smc.set_editor_property("ld_max_draw_distance", 28000.0)
            culled_med += 1
        else:
            smc.set_editor_property("ld_max_draw_distance", 0.0)
            kept_infinite += 1

    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(
        f"[PERF_MAP] DrawDistance set: small(140m)={culled_small}, med(280m)={culled_med}, "
        f"landmarks(inf)={kept_infinite} | Lantern shadows disabled={lights_opt} | SAVED=({s1},{s2})"
    )


def run():
    optimize_static_meshes()
    optimize_map_culling_and_lights()


if __name__ == "__main__":
    run()
