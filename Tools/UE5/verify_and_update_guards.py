import json
import math
import os
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
TERRAIN_JSON = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"


class HeightSampler:
    def __init__(self, path):
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        self.x0, self.x1, self.nx = d["x_min"], d["x_max"], d["nx"]
        self.y0, self.y1, self.ny = d["y_min"], d["y_max"], d["ny"]
        self.z = d["z"]

    def z_cm(self, x_cm, y_cm):
        xm, ym = x_cm / 100.0, y_cm / 100.0
        fx = (xm - self.x0) / (self.x1 - self.x0) * (self.nx - 1)
        fy = (ym - self.y0) / (self.y1 - self.y0) * (self.ny - 1)
        i = max(0, min(self.nx - 2, int(math.floor(fx))))
        j = max(0, min(self.ny - 2, int(math.floor(fy))))
        tx = max(0.0, min(1.0, fx - i))
        ty = max(0.0, min(1.0, fy - j))
        zm = (self.z[j][i] * (1 - tx) + self.z[j][i + 1] * tx) * (1 - ty) + \
             (self.z[j + 1][i] * (1 - tx) + self.z[j + 1][i + 1] * tx) * ty
        return zm * 100.0


def run():
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    level_sys.load_level(MAP_PATH)

    sk = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/AccuRIG/SK_Guard_AccuRIG")
    mat = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/Rigged/M_SK_Guard_V2")
    anim_idle = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Idle")
    anim_walk = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Walk")
    anim_run = unreal.EditorAssetLibrary.load_asset("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Run")

    hs = HeightSampler(TERRAIN_JSON) if os.path.exists(TERRAIN_JSON) else None

    guards = []
    for a in actor_sys.get_all_level_actors():
        if a.get_class().get_name() == "AI_GuardPatrol":
            guards.append(a)

    print(f"[GUARD_MAP] Found {len(guards)} AI_GuardPatrol actors on Map_Island_Main")
    for g in guards:
        lbl = g.get_actor_label()
        loc = g.get_actor_location()
        tz = hs.z_cm(loc.x, loc.y) if hs else loc.z
        wps = list(g.get_editor_property("patrol_waypoints") or [])

        # Refresh skeletal mesh, material & animation properties on map instance
        g.modify()
        smc = g.get_component_by_class(unreal.SkeletalMeshComponent)
        if smc and sk:
            smc.modify()
            smc.set_skinned_asset_and_update(sk, True)
            if mat:
                smc.set_material(0, mat)
            smc.set_relative_location(unreal.Vector(0.0, 0.0, -90.0), False, False)
            smc.set_relative_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0), False, False)

        # Ensure guard spawns cleanly above terrain (capsule half-height 90 + 20cm margin; BeginPlay also snaps to exact ground)
        safe_z = max(loc.z, tz + 115.0)
        if abs(safe_z - loc.z) > 5.0:
            g.set_actor_location(unreal.Vector(loc.x, loc.y, safe_z), False, False)

        # Also lift waypoint Zs to terrain + 95cm so they stay cleanly grounded
        new_wps = []
        for wp in wps:
            wtz = hs.z_cm(wp.x, wp.y) if hs else wp.z
            new_wps.append(unreal.Vector(wp.x, wp.y, max(wp.z, wtz + 95.0)))
        if new_wps:
            g.set_editor_property("patrol_waypoints", new_wps)

        final_loc = g.get_actor_location()
        cur_sk = smc.get_skeletal_mesh_asset().get_name() if (smc and smc.get_skeletal_mesh_asset()) else None
        cur_mat = smc.get_material(0).get_name() if (smc and smc.get_material(0)) else None
        cur_idle = g.get_editor_property("idle_anim")
        cur_walk = g.get_editor_property("walk_anim")
        cur_run = g.get_editor_property("run_anim")
        print(f"[GUARD_OK] {lbl}: loc=({final_loc.x:.0f},{final_loc.y:.0f},{final_loc.z:.0f}) terrainZ={tz:.0f} mesh={cur_sk} mat={cur_mat} anims=({cur_idle.get_name() if cur_idle else None},{cur_walk.get_name() if cur_walk else None},{cur_run.get_name() if cur_run else None}) waypoints={len(new_wps)}")

    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"[GUARD_MAP_SAVED] guards={len(guards)} saved=({s1},{s2})")


if __name__ == "__main__":
    run()
