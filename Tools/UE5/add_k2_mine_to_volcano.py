"""
Rocket Yard - Integrate K2's Mine Cave & Entrance Portal into the V2 Volcanic Mine Mountain
1. Places K2's CaveEntrancePortalActor (SM_Cave_EntrancePortal + SM_Cave_DarknessVeil) at the southern mouth of the +34m Volcano
2. Builds an atmospheric exterior mine staging yard (rails, minecart, lantern posts, crate stacks, rock pillars, warm lantern lights)
3. Connects solid timbered SM_Cave_TunnelWide inside the canyon mouth toward the Rocket Silo Crater
4. Attaches /Game/Maps/TestMaps/Map_Cave_Interior as a LevelStreamingDynamic sublevel aligned inside the volcano!
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
INTERIOR_MAP = "/Game/Maps/TestMaps/Map_Cave_Interior"


def run():
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    world = unreal.EditorLevelLibrary.get_editor_world()

    # Clean previous VolcanoMine_ actors for idempotency
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if a.get_actor_label().startswith("VolcanoMine_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    if removed:
        print(f"[MINE] Removed {removed} previous VolcanoMine_ actors")

    def load_sm(name):
        return unreal.EditorAssetLibrary.load_asset(f"/Game/Art/Cave/{name}")

    def spawn_sm(name, lbl, loc, yaw=90.0, scale=(1.0, 1.0, 1.0)):
        sm = load_sm(name)
        if not sm:
            print(f"[MINE WARN] Missing mesh {name}")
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

    # Volcano south canyon mouth center: X = -1500, Y = +1450, Z = +140 (facing +Y -> yaw = 90 deg)
    PX, PY, PZ = -1500.0, 1550.0, 140.0

    # 1) K2's CaveEntrancePortalActor (streams Map_Cave_Interior on entry!)
    portal_cls = unreal.load_class(None, "/Script/RocketYard.CaveEntrancePortalActor")
    portal_sm = load_sm("SM_Cave_EntrancePortal")
    veil_sm   = load_sm("SM_Cave_DarknessVeil")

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
            print("[MINE OK] Spawned K2 CaveEntrancePortalActor at volcano mouth!")
    else:
        spawn_sm("SM_Cave_EntrancePortal", "VolcanoMine_EntrancePortal", (PX, PY, PZ), yaw=90.0)
        print("[MINE OK] Spawned SM_Cave_EntrancePortal static mesh")

    # 2) Timbered mine tunnel extending behind portal into the volcanic canyon toward Rocket Silo!
    spawn_sm("SM_Cave_TunnelWide", "VolcanoMine_Tunnel_01", (PX, PY + 650.0, PZ), yaw=90.0, scale=(1.15, 1.15, 1.15))
    spawn_sm("SM_Cave_TunnelWide", "VolcanoMine_Tunnel_02", (PX, PY + 1850.0, PZ), yaw=90.0, scale=(1.15, 1.15, 1.15))

    # 3) Exterior minecart rails, parked minecart, lantern posts, crates & volcanic rock pillars
    spawn_sm("SM_Cave_RailStraight", "VolcanoMine_Rail_01", (PX, PY - 250.0, PZ + 4.0), yaw=90.0)
    spawn_sm("SM_Cave_RailStraight", "VolcanoMine_Rail_02", (PX, PY - 850.0, PZ + 12.0), yaw=90.0)
    spawn_sm("SM_Cave_Minecart",     "VolcanoMine_Cart_Ext", (PX, PY - 520.0, PZ + 18.0), yaw=90.0)

    spawn_sm("SM_Cave_LanternPost",  "VolcanoMine_Lantern_L", (PX - 380.0, PY - 320.0, PZ + 10.0), yaw=75.0)
    spawn_sm("SM_Cave_LanternPost",  "VolcanoMine_Lantern_R", (PX + 380.0, PY - 320.0, PZ + 10.0), yaw=105.0)

    spawn_sm("SM_Cave_CrateStack",   "VolcanoMine_Crates_L", (PX - 460.0, PY - 560.0, PZ + 12.0), yaw=20.0)
    spawn_sm("SM_Cave_CrateStack",   "VolcanoMine_Crates_R", (PX + 440.0, PY - 680.0, PZ + 15.0), yaw=-35.0)

    # Frame the rocky tunnel mouth naturally against the volcano slopes
    spawn_sm("SM_Cave_RockPillar", "VolcanoMine_Pillar_L1", (PX - 460.0, PY + 60.0, PZ - 20.0), yaw=15.0, scale=(1.4, 1.4, 1.5))
    spawn_sm("SM_Cave_RockPillar", "VolcanoMine_Pillar_R1", (PX + 460.0, PY + 60.0, PZ - 20.0), yaw=-20.0, scale=(1.4, 1.4, 1.5))
    spawn_sm("SM_Cave_RockPillar", "VolcanoMine_Pillar_L2", (PX - 540.0, PY - 220.0, PZ - 20.0), yaw=45.0, scale=(1.2, 1.2, 1.2))
    spawn_sm("SM_Cave_RockPillar", "VolcanoMine_Pillar_R2", (PX + 540.0, PY - 220.0, PZ - 20.0), yaw=-50.0, scale=(1.2, 1.2, 1.2))

    # Warm amber mine entrance lantern lights (420 lm)
    for tag, lx, ly in [("L", PX - 340.0, PY - 320.0), ("R", PX + 340.0, PY - 320.0), ("In", PX, PY + 420.0)]:
        lt = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(lx, ly, PZ + 250.0), unreal.Rotator(0.0, 0.0, 0.0)
        )
        lt.set_actor_label(f"VolcanoMine_Light_{tag}")
        lt.set_folder_path("MainIsland/VolcanoMine")
        plc = lt.point_light_component
        plc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        plc.set_editor_property("intensity", 460.0)
        plc.set_editor_property("attenuation_radius", 950.0)
        plc.set_editor_property("light_color", unreal.Color(r=255, g=195, b=115, a=255))

    # 4) Attach K2's Map_Cave_Interior as a dynamically streamed sublevel aligned inside the Volcano!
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
                for prop_name in ("initially_loaded", "initially_visible"):
                    try:
                        streaming.set_editor_property(prop_name, False)
                    except Exception:
                        pass
                print(f"[MINE OK] Attached & aligned streaming sublevel {INTERIOR_MAP} inside Volcano!")
        except Exception as exc:
            print(f"[MINE WARN] Streaming sublevel attach note: {exc}")

    unreal.EditorLevelLibrary.save_current_level()
    print("=== Volcano Mine Integration SAVED OK! ===")


if __name__ == "__main__":
    run()
