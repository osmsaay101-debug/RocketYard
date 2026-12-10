"""Audit and fix all blocking hitboxes around the SW Farm (gate, fence, soil, crops, shed) so players can enter & walk freely!"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")

    # 1) Inspect & fix Farm_Organic_Fence and every actor in the SW Farm region
    fixed = 0
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        outer_name = a.get_outer().get_outer().get_name() if a.get_outer() and a.get_outer().get_outer() else ""
        if outer_name and "Map_Cave_Interior" in outer_name:
            continue
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())
        loc = a.get_actor_location()
        in_farm = ("farm" in lbl.lower() or "farm" in fld.lower() or (-7600 <= loc.x <= -3600 and -12800 <= loc.y <= -8600))
        if not in_farm:
            continue

        if isinstance(a, unreal.StaticMeshActor):
            smc = a.static_mesh_component
            if not smc or not smc.static_mesh:
                continue
            sm = smc.static_mesh
            mname = sm.get_name()
            col_enabled = smc.get_collision_enabled()
            bs = sm.get_editor_property("body_setup")
            ctf = bs.get_editor_property("collision_trace_flag") if bs else None
            print(f"[FARM_AUDIT] {lbl} | mesh={mname} | loc=({loc.x:.0f},{loc.y:.0f},{loc.z:.0f}) | col={col_enabled} | ctf={ctf}")

            # Ensure fence & shed use exact Complex-as-Simple (zero convex hull blocking the open gate!)
            if any(k in mname.lower() for k in ("fence", "shed", "watertank")):
                if bs:
                    bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                    # Clear any auto-generated simple convex primitives that could span across the gate
                    agg = bs.get_editor_property("agg_geom")
                    if agg:
                        agg.set_editor_property("convex_elems", [])
                        agg.set_editor_property("box_elems", [])
                        agg.set_editor_property("sphere_elems", [])
                        agg.set_editor_property("sphyl_elems", [])
                        bs.set_editor_property("agg_geom", agg)
                    sm.modify()
                    unreal.EditorAssetLibrary.save_asset(sm.get_path_name().split(".")[0], only_if_is_dirty=False)
                    print(f"[FARM_FIX] {mname}: cleared simple hulls + forced CTF_USE_COMPLEX_AS_SIMPLE!")
                    fixed += 1

            # Ensure ground/crop/foliage/hay/pumpkins/scarecrow NEVER block walking in the farm
            if any(k in mname.lower() or k in lbl.lower() for k in ("soil", "corn", "crop", "pumpkin", "exotic", "scarecrow", "hay", "road")):
                if col_enabled != unreal.CollisionEnabled.NO_COLLISION:
                    smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                    print(f"[FARM_FIX] {lbl}: disabled collision -> NO_COLLISION")
                    fixed += 1

            # Special check: if Farm_Organic_Fence still has invisible blocking geometry, also verify its mesh bounds
            if "fence" in mname.lower():
                b = sm.get_bounds()
                print(f"[FARM_FENCE_BOUNDS] origin={b.origin} box_extent={b.box_extent}")

    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[FARM_COL_DONE] fixed={fixed} saved=({s1},{s2})")


if __name__ == "__main__":
    run()
