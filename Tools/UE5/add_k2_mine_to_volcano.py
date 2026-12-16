"""
Rocket Yard - Extended North Volcano + K2 Cave (Room 1 + Room 2) + Post-Room-2 Secret Rocket Passage
Exact Zero-Overlap Longitudinal Chain along X = -1800:
  - Logging Camp:       Y = -3200, Z = +480 (UNTOUCHED)
  - Mine Portal:        Y =  +200, Z = +540 (28m straight road from Logging)
  - K2 Cave Interior:   Sublevel origin (-1800, +800, +540, yaw=90):
      * Entry Tunnels:  Y =  +500 .. +2500, Z = 540 -> 260
      * Room 1 (Hall):  Y = +2500 .. +4900, Z = 260
      * Connector:      Y = +4900 .. +5900, Z = 260 -> 120
      * Room 2 (Crys):  Y = +5900 .. +8100, Z = 120 (DRY above Ocean Z=65!)
  - Secret Passage:     Y = +8000 .. +9150, Z = 120 (S-curve concealed passage after Room 2!)
  - Rocket Silo Crater: Y = +10000,         Z = 120 (open +38m volcanic crater, ZERO overlap!)
"""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OVERHAUL_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\MapOverhaul")
DEST_UE       = "/Game/Art/MapOverhaul"
MAT_UE        = f"{DEST_UE}/Materials"
MAP_PATH      = "/Game/Maps/Main/Map_Island_Main"
INTERIOR_MAP  = "/Game/Maps/TestMaps/Map_Cave_Interior"


def import_updated_meshes():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mel = unreal.MaterialEditingLibrary

    mats = {
        "M_Map_Beach":    unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Beach"),
        "M_Map_Grass":    unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Grass"),
        "M_Map_Volcano":  unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Volcano"),
        "M_Map_DirtRoad": unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_DirtRoad"),
        "M_Map_Timber":   unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Timber"),
    }

    for mk in ("M_Map_Volcano", "M_Map_Timber"):
        m = mats.get(mk)
        if m:
            m.set_editor_property("two_sided", True)
            mel.recompile_material(m)

    imported = {}
    for name, (mlist, complex_col) in [
        ("SM_MainIsland_V2",         (["M_Map_Beach", "M_Map_Grass", "M_Map_Volcano"], True)),
        ("SM_MainIsland_V2_Roads",   (["M_Map_DirtRoad"], False)),
        ("SM_Volcano_SecretPassage", (["M_Map_Volcano", "M_Map_Timber"], True)),
    ]:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(OVERHAUL_DISK, f"{name}.fbx")
        t.destination_path = DEST_UE
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = False
        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = (not complex_col)
        t.options = opts
        asset_tools.import_asset_tasks([t])

        sm = unreal.EditorAssetLibrary.load_asset(f"{DEST_UE}/{name}")
        slots = sm.get_editor_property("static_materials")
        for i in range(len(slots)):
            sm.set_material(i, mats[mlist[min(i, len(mlist) - 1)]])
        if complex_col:
            bs = sm.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        imported[name] = sm
        print(f"[EXT IMPORT] {name} OK (slots={len(slots)}, complex_col={complex_col})")

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)
    return imported


def update_map(imported):
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    world = unreal.EditorLevelLibrary.get_editor_world()

    # Clean previous VolcanoMine_ actors (including old SlopedTunnel!)
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("VolcanoMine_", "MapV2_Volcano_Rock")):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[EXT MAP] Removed {removed} previous VolcanoMine_ actors")

    # Relocate RocketMineSilo cleanly to the extended North Volcanic Crater (-1800, +10000, +120)!
    silo_dx, silo_dy, silo_dz = 0.0, 0.0, 0.0
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "RocketSilo_Workshop":
            p = a.get_actor_location()
            silo_dx = -1800.0 - p.x
            silo_dy = 10000.0 - p.y
            silo_dz = 120.0 - p.z
            break
    if abs(silo_dx) > 5.0 or abs(silo_dy) > 5.0 or abs(silo_dz) > 5.0:
        cnt = 0
        for a in unreal.EditorLevelLibrary.get_all_level_actors():
            if str(a.get_folder_path()) == "RocketMineSilo":
                p = a.get_actor_location()
                a.set_actor_location(unreal.Vector(p.x + silo_dx, p.y + silo_dy, p.z + silo_dz), False, False)
                cnt += 1
        print(f"[EXT MAP] Moved {cnt} RocketMineSilo actors to (-1800, 10000, 120) [d=({silo_dx:+.0f},{silo_dy:+.0f},{silo_dz:+.0f})]")

    def load_cave(name):
        return unreal.EditorAssetLibrary.load_asset(f"/Game/Art/Cave/{name}")

    def spawn_mesh(sm, lbl, loc, yaw=90.0, scale=(1.0, 1.0, 1.0)):
        if not sm:
            return None
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(*loc),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
        )
        a.set_actor_label(lbl)
        a.set_folder_path("MainIsland/VolcanoMine")
        a.set_actor_scale3d(unreal.Vector(*scale))
        a.static_mesh_component.set_static_mesh(sm)
        return a

    # 1) Spawn Post-Room-2 Secret Passage + Dry Crater Floor + Entrance Cliff Collar at (0,0,0)!
    spawn_mesh(imported["SM_Volcano_SecretPassage"], "VolcanoMine_SecretPassage", (0.0, 0.0, 0.0), yaw=0.0)

    # 2) Place K2's CaveEntrancePortalActor closer to Logging Camp at (-1800, +200, +540)!
    PX, PY, PZ = -1800.0, 200.0, 540.0
    portal_cls = unreal.load_class(None, "/Script/RocketYard.CaveEntrancePortalActor")
    portal_sm  = load_cave("SM_Cave_EntrancePortal")
    veil_sm    = load_cave("SM_Cave_DarknessVeil")

    if portal_cls:
        portal = unreal.EditorLevelLibrary.spawn_actor_from_class(
            portal_cls, unreal.Vector(PX, PY, PZ), unreal.Rotator(0.0, 0.0, 90.0)
        )
        if portal:
            portal.set_actor_label("VolcanoMine_EntrancePortal")
            portal.set_folder_path("MainIsland/VolcanoMine")
            if portal_sm:
                portal.get_editor_property("portal_mesh").set_static_mesh(portal_sm)
            if veil_sm:
                portal.get_editor_property("darkness_veil_mesh").set_static_mesh(veil_sm)
            portal.set_editor_property("cave_interior_level_name", unreal.Name("Map_Cave_Interior"))
            portal.set_editor_property("enable_level_streaming", True)
            portal.set_editor_property("hide_veil_when_inside", True)
            print(f"[EXT OK] Placed K2 CaveEntrancePortalActor at ({PX}, {PY}, {PZ})!")
    else:
        spawn_mesh(portal_sm, "VolcanoMine_EntrancePortal", (PX, PY, PZ), yaw=90.0)

    # 3) Clean Exterior Staging Yard (rails, minecart, lanterns, crates along straight road!)
    spawn_mesh(load_cave("SM_Cave_RailStraight"), "VolcanoMine_Rail_01",   (PX, PY - 260.0, PZ + 4.0),  yaw=90.0)
    spawn_mesh(load_cave("SM_Cave_RailStraight"), "VolcanoMine_Rail_02",   (PX, PY - 820.0, PZ - 6.0),  yaw=90.0)
    spawn_mesh(load_cave("SM_Cave_Minecart"),     "VolcanoMine_Cart_Ext",  (PX, PY - 500.0, PZ + 10.0), yaw=90.0)
    spawn_mesh(load_cave("SM_Cave_LanternPost"),  "VolcanoMine_Lantern_L", (PX - 380.0, PY - 220.0, PZ), yaw=75.0)
    spawn_mesh(load_cave("SM_Cave_LanternPost"),  "VolcanoMine_Lantern_R", (PX + 380.0, PY - 220.0, PZ), yaw=105.0)
    spawn_mesh(load_cave("SM_Cave_CrateStack"),   "VolcanoMine_Crates_L",  (PX - 460.0, PY - 480.0, PZ - 4.0), yaw=18.0)
    spawn_mesh(load_cave("SM_Cave_CrateStack"),   "VolcanoMine_Crates_R",  (PX + 450.0, PY - 560.0, PZ - 6.0), yaw=-28.0)

    # 4) Secret Passage Concealment Props strictly AFTER Room 2 (Y = 8200..8800, Z = 120)!
    spawn_mesh(load_cave("SM_Cave_CrateStack"),     "VolcanoMine_SecretCrates", (PX - 170.0, 8180.0, 120.0), yaw=14.0,   scale=(1.05, 1.05, 1.15))
    spawn_mesh(load_cave("SM_Cave_RubbleCollapse"), "VolcanoMine_SecretRubble", (PX + 200.0, 8820.0, 120.0), yaw=-160.0, scale=(0.85, 0.85, 0.95))

    # 5) Warm Amber Lights: Entrance + Secret Passage
    for tag, lx, ly, lz, lm in [
        ("Ext_L",  PX - 320.0, PY - 220.0, PZ + 250.0, 460.0),
        ("Ext_R",  PX + 320.0, PY - 220.0, PZ + 250.0, 460.0),
        ("Sec_1",  PX + 60.0,  8480.0,     120.0 + 240.0, 320.0),
        ("Sec_2",  PX - 50.0,  8980.0,     120.0 + 240.0, 320.0),
    ]:
        lt = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(lx, ly, lz), unreal.Rotator(0.0, 0.0, 0.0)
        )
        lt.set_actor_label(f"VolcanoMine_Light_{tag}")
        lt.set_folder_path("MainIsland/VolcanoMine")
        plc = lt.point_light_component
        plc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        plc.set_editor_property("intensity", lm)
        plc.set_editor_property("attenuation_radius", 920.0)
        plc.set_editor_property("light_color", unreal.Color(r=255, g=192, b=110, a=255))

    # 6) Align K2's Map_Cave_Interior streaming sublevel to (-1800, +800, +540, yaw=90)!
    # Portal (-600 local) -> Y=+200 | Room 1 -> Y=+2500..+4900 | Room 2 -> Y=+5900..+8100 (Z=+120 dry!)
    if world and unreal.EditorAssetLibrary.does_asset_exist(INTERIOR_MAP):
        try:
            streaming = unreal.GameplayStatics.get_streaming_level(world, unreal.Name("Map_Cave_Interior"))
            if streaming is None:
                streaming = unreal.EditorLevelUtils.add_level_to_world(world, INTERIOR_MAP, unreal.LevelStreamingDynamic)
            if streaming:
                streaming.set_editor_property(
                    "level_transform",
                    unreal.Transform(
                        location=unreal.Vector(PX, PY + 600.0, PZ),
                        rotation=unreal.Rotator(0.0, 0.0, 90.0),
                        scale=unreal.Vector(1.0, 1.0, 1.0),
                    ),
                )
                print(f"[EXT OK] Aligned Map_Cave_Interior to ({PX}, {PY+600}, {PZ}) -> Room 2 ends at Y=8100, Z=120!")
        except Exception as exc:
            print(f"[EXT WARN] Streaming sublevel note: {exc}")

    # CRITICAL: Save Map_Island_Main.umap explicitly!
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"=== Extended Volcano + K2 Cave (Room1+Room2) + Post-Room2 Secret Rocket Crater SAVED=({s1},{s2})! ===")


if __name__ == "__main__":
    imp = import_updated_meshes()
    update_map(imp)
