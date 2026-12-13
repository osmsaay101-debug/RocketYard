"""Permanently remove blocking collision from Farm_Organic_CornCrops, SoilField, and decorative farm props (both on Actor BodyInstance profile AND StaticMesh assets)."""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"

NO_COL_MESH_KEYWORDS = ("corncrops", "organicsoil", "pumpkin", "exoticplant", "scarecrow", "hayandcart")
COMPLEX_MESH_KEYWORDS = ("organicfence", "farm_shed", "watertank")


def clear_simple_geom(sm):
    bs = sm.get_editor_property("body_setup")
    if not bs:
        return False
    agg = bs.get_editor_property("agg_geom")
    if agg:
        agg.set_editor_property("convex_elems", [])
        agg.set_editor_property("box_elems", [])
        agg.set_editor_property("sphere_elems", [])
        agg.set_editor_property("sphyl_elems", [])
        bs.set_editor_property("agg_geom", agg)
    return True


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    saved_meshes = set()
    fixed_actors = 0

    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        smc = a.static_mesh_component
        if not smc or not smc.static_mesh:
            continue
        sm = smc.static_mesh
        mname = sm.get_name()
        mlow = mname.lower()
        lbl = a.get_actor_label()
        llow = lbl.lower()

        # 1) Walkthrough farm meshes (CornCrops, SoilField, Pumpkins, ExoticPlants, Scarecrow, HayCart):
        #    Strip simple collision on the StaticMesh asset + set NoCollision profile with modify()!
        if any(k in mlow or k in llow for k in NO_COL_MESH_KEYWORDS):
            a.modify()
            smc.modify()
            smc.set_collision_profile_name("NoCollision")
            smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            fixed_actors += 1
            print(f"[FARM_NOCOL_ACTOR] {lbl} ({mname}) -> profile={smc.get_collision_profile_name()} enabled={smc.get_collision_enabled()}")

            mpath = sm.get_path_name().split(".")[0]
            if mpath not in saved_meshes:
                if clear_simple_geom(sm):
                    bs = sm.get_editor_property("body_setup")
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
                    sm.modify()
                    unreal.EditorAssetLibrary.save_asset(mpath, only_if_is_dirty=False)
                    saved_meshes.add(mpath)
                    print(f"[FARM_NOCOL_MESH] Stripped all collision from {mname}")

        # 2) Fence / Shed / WaterTank: strip simple convex hulls + keep exact Complex-as-Simple!
        elif any(k in mlow for k in COMPLEX_MESH_KEYWORDS):
            mpath = sm.get_path_name().split(".")[0]
            if mpath not in saved_meshes:
                if clear_simple_geom(sm):
                    bs = sm.get_editor_property("body_setup")
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                    sm.modify()
                    unreal.EditorAssetLibrary.save_asset(mpath, only_if_is_dirty=False)
                    saved_meshes.add(mpath)
                    print(f"[FARM_COMPLEX_MESH] {mname} -> CTF_USE_COMPLEX_AS_SIMPLE (simple hulls cleared)")

    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[FARM_FIX_SAVED] actors={fixed_actors} meshes={len(saved_meshes)} saved=({s1},{s2})")

    # 3) Reload level and VERIFY zero blocking hull remains over farm center (-5300, -10400)!
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    fx, fy = -5300.0, -10400.0
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if not isinstance(a, unreal.StaticMeshActor) or not a.static_mesh_component:
            continue
        smc = a.static_mesh_component
        if smc.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
            continue
        origin, extent = a.get_actor_bounds(only_colliding_components=True)
        if (origin.x - extent.x <= fx <= origin.x + extent.x) and (origin.y - extent.y <= fy <= origin.y + extent.y):
            mname = smc.static_mesh.get_name() if smc.static_mesh else ""
            print(f"[VERIFY_REMAINING] lbl={a.get_actor_label()} mesh={mname} profile={smc.get_collision_profile_name()} bounds_z=({origin.z-extent.z:.0f}..{origin.z+extent.z:.0f})")


if __name__ == "__main__":
    run()
