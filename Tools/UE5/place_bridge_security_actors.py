"""
Places the 3 new Bridge Security gameplay actors in Map_Island_Main.umap (idempotent):
  1. K1_DormBridgeGate        @ (8780, -14400, 400) — Dorm Island side of bridge, flush with fence opening!
  2. K1_XRayFuseBox           @ (3140, -14120, 520) — Outside Guard Checkpoint West wall (facing -X)!
  3. K1_GuardContrabandDropoff@ (3175, -14620, 400) — Outside Guard Checkpoint entrance (facing -X)!
Also ensures K1_BridgeDetectorGate sits cleanly inside the Guard Checkpoint at (3480, -14400, 450).
"""

import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"


def load_cls(path):
    cls = unreal.load_class(None, path)
    if not cls:
        raise RuntimeError(f"Could not load class: {path}")
    return cls


def run():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)

    target_labels = {
        "K1_DormBridgeGate",
        "K1_XRayFuseBox",
        "K1_GuardContrabandDropoff",
    }

    all_actors = unreal.EditorLevelLibrary.get_all_level_actors()
    for a in all_actors:
        lbl = a.get_actor_label()
        if lbl in target_labels:
            unreal.EditorLevelLibrary.destroy_actor(a)
        elif lbl == "K1_BridgeDetectorGate":
            # Ensure X-Ray trigger sits cleanly inside the Guard Checkpoint corridor
            a.set_actor_location(unreal.Vector(3480.0, -14400.0, 460.0), False, False)
            print("[XRAY_ALIGNED] K1_BridgeDetectorGate -> (3480, -14400, 460)")

    def spawn(cls_path, label, loc, rot):
        cls = load_cls(cls_path)
        actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
            cls, unreal.Vector(*loc), unreal.Rotator(*rot)
        )
        actor.set_actor_label(label)
        actor.set_folder_path("Gameplay/Security")
        print(f"[PLACED] {label} @ {loc} rot={rot}")
        return actor

    # 1) Heavy Iron Dormitory Bridge Gate (Dorm Island side of bridge: X=8780, Y=-14400, Z=400)
    spawn("/Script/RocketYard.DormBridgeGate", "K1_DormBridgeGate", (8780.0, -14400.0, 400.0), (0.0, 0.0, 0.0))

    # 2) X-Ray Electrical Fuse Box mounted on West outer wall of Guard Checkpoint (facing -X toward Main Island)
    spawn("/Script/RocketYard.XRayFuseBox", "K1_XRayFuseBox", (3138.0, -14135.0, 525.0), (0.0, 0.0, 180.0))

    # 3) Physical Guard Contraband Drop-off Box beside Guard Checkpoint entrance (facing -X toward Main Island)
    spawn("/Script/RocketYard.GuardContrabandDropoff", "K1_GuardContrabandDropoff", (3175.0, -14620.0, 400.0), (0.0, 0.0, 180.0))

    saved = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    print(f"[BRIDGE_SECURITY_MAP_OK] saved={saved}")


if __name__ == "__main__":
    run()
