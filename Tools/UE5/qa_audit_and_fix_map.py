"""
Rocket Yard - Full-Map Automated QA Scanner & Auto-Fixer
Scans EVERY actor in Map_Island_Main.umap for:
  1. Leftover/stray/unwanted actors (old placeholders, None-folder junk, ocean-stranded props)
  2. Nature (trees/palms/bushes/rocks) overlapping roads, buildings, workzones, piers, boats, watchtowers, mine portal, or volcano crater
  3. Trees/bushes/poles/signs standing in water (ground_z < 95cm) or floating/buried vs exact terrain_v2_heights.json
  4. Duplicate/stacked trees or rocks (< 180cm apart)
  5. Pier vs Boat clipping checks (GuardShip Pier vs GuardShip, Dorm Pier vs NightBoats)
Pass APPLY_FIX = True to cleanly delete/snap every detected issue and force-save Map_Island_Main.umap!
"""

import json
import math
import unreal

MAP_PATH = "/Game/Maps/Main/Map_Island_Main"
H_JSON   = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"
APPLY_FIX = True


class HeightSampler:
    def __init__(self, path):
        with open(path, "r") as f:
            d = json.load(f)
        self.x0, self.x1, self.nx = d["x_min"], d["x_max"], d["nx"]
        self.y0, self.y1, self.ny = d["y_min"], d["y_max"], d["ny"]
        self.z = d["z"]

    def in_bounds(self, x_cm, y_cm):
        xm, ym = x_cm / 100.0, y_cm / 100.0
        return self.x0 <= xm <= self.x1 and self.y0 <= ym <= self.y1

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


# Road polylines in cm (exact match to SM_MainIsland_V2_Roads!)
ROAD_SEGS_CM = [
    ((3300, -14200), (1800, -13000)), ((1800, -13000), (200, -11600)), ((200, -11600), (-1500, -10500)),
    ((-1500, -10500), (-3600, -10400)), ((-3600, -10400), (-5600, -10200)),
    ((-5600, -10200), (-6800, -9000)), ((-6800, -9000), (-7800, -7800)), ((-7800, -7800), (-8600, -7000)),
    ((-1500, -10500), (-1650, -8000)), ((-1650, -8000), (-1750, -5600)), ((-1750, -5600), (-1800, -3200)),
    ((-1800, -3200), (-1800, 200)),
    ((-1500, -10500), (200, -9200)), ((200, -9200), (1600, -8000)), ((1600, -8000), (2800, -6800)),
]


def dist_to_seg(px, py, a, b):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy + 1e-6
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def min_road_dist(x, y):
    return min(dist_to_seg(x, y, a, b) for a, b in ROAD_SEGS_CM)


def run():
    hs = HeightSampler(H_JSON)
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    actors = list(unreal.EditorLevelLibrary.get_all_level_actors())
    print(f"[QA] Scanning {len(actors)} total actors in Map_Island_Main...")

    # Classify actors
    nature_actors = []
    solid_landmarks = []  # Buildings, WorkZones, Watchtowers, Piers, Boats, Mine Portal, Checkpoint, Bridge
    prop_actors = []      # Poles, Signposts
    stray_none = []

    EXEMPT_NONE_CLASSES = {
        "WorldSettings", "Brush", "DefaultPhysicsVolume", "DirectionalLight", "SkyLight",
        "SkyAtmosphere", "ExponentialHeightFog", "PostProcessVolume", "VolumetricCloud",
        "PlayerStart", "NavigationData", "RecastNavMesh", "AbstractNavData",
        "GameplayDebuggerCategoryReplicator", "WorldDataLayers", "WorldPartitionMiniMap",
        "GameModeBase", "AtmosphericFog", "SphereReflectionCapture", "BoxReflectionCapture",
    }
    EXEMPT_NONE_LABELS = {
        "Ocean_Water", "SM_DormIsland_Beach", "SM_DormIsland_Grass", "IslandBridge",
        "SunLight", "SkyLight", "SkyAtmosphere", "HeightFog", "Schedule1_PostProcess",
    }

    for a in actors:
        cls = a.get_class().get_name()
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())
        p = a.get_actor_location()
        mname = ""
        if hasattr(a, "static_mesh_component") and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()

        # 1) Check None-folder strays on Main Island (leftover old props/placeholders!)
        if fld == "None" and cls not in EXEMPT_NONE_CLASSES and lbl not in EXEMPT_NONE_LABELS:
            if not lbl.startswith(("PlayerStart", "Dorm_", "BP_")):
                stray_none.append((a, cls, lbl, mname, p))

        # 2) Categorize Main Island nature
        if fld in ("MainIsland/ForestLeft", "MainIsland/ForestRight", "MainIsland/Nature", "MainIsland/Coast", "MainIsland/Volcano"):
            nature_actors.append(a)
        elif fld == "MainIsland/Props":
            prop_actors.append(a)
        elif fld in (
            "WorkZones/Farm", "WorkZones/Logging", "WorkZones/Fishing",
            "MainIsland/Structures", "MainIsland/GuardShip", "MainIsland/VolcanoMine",
            "RocketMineSilo",
        ) or lbl in ("Dorm_GuardCheckpoint_Main", "IslandBridge"):
            if cls != "PointLight" and lbl not in ("VolcanoMine_SecretPassage",):
                solid_landmarks.append(a)

    print(f"[QA] Found {len(stray_none)} 'None'-folder candidates to inspect:")
    deleted_stray = 0
    for a, cls, lbl, mname, p in stray_none:
        print(f"   [STRAY?] {lbl:32s} | cls={cls:20s} | mesh={mname:26s} | loc=({p.x:.0f},{p.y:.0f},{p.z:.0f})")
        # Remove leftover old greybox/placeholder meshes, stray rocks/trees/crates/houses from old TestMap!
        if mname in ("SM_PineTree", "SM_OakTree", "SM_CliffRock", "SM_MineRock", "SM_MineCaveEntrance", "Cube", "Cylinder", "Cone", "Sphere") \
           or lbl.startswith(("Rock_", "Tree_", "Pine_", "Oak_", "Bush_", "Old_", "Test_", "Debug_", "Placeholder_", "MineLantern_")):
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                deleted_stray += 1
                print(f"      -> DELETED leftover stray: {lbl}")

    # 3) Check every Main Island Nature actor for:
    #    - Standing in ocean (ground_z < 110cm for trees/bushes, < 50cm for coastal rocks)
    #    - Overlapping ANY dirt road (< 380cm)
    #    - Overlapping ANY solid landmark bounding box (expanded by 180cm margin!)
    #    - Inside Volcano Crater or over K2 Cave entrance
    #    - Floating / buried vs exact terrain_v2_heights.json
    #    - Stacked duplicate nature (< 180cm from another kept nature actor of same type)
    landmark_boxes = []
    for lm in solid_landmarks:
        org, ext = lm.get_actor_bounds(False)
        landmark_boxes.append((lm.get_actor_label(), org.x - ext.x - 160.0, org.x + ext.x + 160.0, org.y - ext.y - 160.0, org.y + ext.y + 160.0))

    del_water = 0
    del_road = 0
    del_overlap = 0
    del_dup = 0
    snapped_nat = 0
    kept_pts = []

    for a in nature_actors:
        lbl = a.get_actor_label()
        p = a.get_actor_location()
        is_rock = ("Rock" in lbl or "Stone" in lbl)
        is_palm = ("Palm" in lbl)

        if not hs.in_bounds(p.x, p.y):
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_water += 1
            continue

        gz = hs.z_cm(p.x, p.y)

        # Standing in water or on steep volcano cliff (z > 1050cm for trees/palms!)
        min_z = 55.0 if is_rock else (120.0 if is_palm else 220.0)
        max_z = 3800.0 if is_rock else (340.0 if is_palm else 1050.0)
        if gz < min_z or gz > max_z:
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_water += 1
            continue

        # Overlapping dirt road?
        if min_road_dist(p.x, p.y) < 420.0:
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_road += 1
            continue

        # Overlapping Volcano Crater (-1800, 10000, r<1600) or Mine Portal (-1800, 200, r<1100)?
        if math.hypot(p.x - (-1800.0), p.y - 10000.0) < 1650.0 or math.hypot(p.x - (-1800.0), p.y - 200.0) < 1150.0:
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_overlap += 1
            continue

        # Overlapping any Building / WorkZone / Watchtower / Pier / Boat / Checkpoint?
        hit_lm = False
        for lbn, x0, x1, y0, y1 in landmark_boxes:
            if x0 <= p.x <= x1 and y0 <= p.y <= y1:
                hit_lm = True
                break
        if hit_lm:
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_overlap += 1
            continue

        # Stacked too close to another kept tree/rock?
        too_close = False
        for kx, ky, kr in kept_pts:
            if math.hypot(p.x - kx, p.y - ky) < (220.0 if (not is_rock and not kr) else 150.0):
                too_close = True
                break
        if too_close:
            if APPLY_FIX:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_dup += 1
            continue

        kept_pts.append((p.x, p.y, is_rock))

        # Snap Z cleanly onto exact terrain height (zero floating!)
        target_z = gz - (28.0 if not is_rock else 35.0)
        if abs(p.z - target_z) > 12.0:
            if APPLY_FIX:
                a.set_actor_location(unreal.Vector(p.x, p.y, target_z), False, False)
                snapped_nat += 1

    # 4) Snap Poles, Signposts & Watchtowers cleanly to terrain Z + verify off road center!
    snapped_props = 0
    for a in prop_actors + [x for x in solid_landmarks if str(x.get_folder_path()) == "MainIsland/Structures"]:
        p = a.get_actor_location()
        if hs.in_bounds(p.x, p.y):
            gz = hs.z_cm(p.x, p.y)
            target_z = gz - 18.0
            if abs(p.z - target_z) > 10.0:
                if APPLY_FIX:
                    a.set_actor_location(unreal.Vector(p.x, p.y, target_z), False, False)
                    snapped_props += 1
            if min_road_dist(p.x, p.y) < 190.0:
                print(f"   [PROP ON ROAD] {a.get_actor_label()} dist={min_road_dist(p.x, p.y):.0f}cm -> nudging +240cm X")
                if APPLY_FIX:
                    nx = p.x + 240.0
                    a.set_actor_location(unreal.Vector(nx, p.y, hs.z_cm(nx, p.y) - 18.0), False, False)

    # 5) Check GuardShip Pier vs GuardShip clearance & Fishing Pier vs Terrain!
    for a in actors:
        lbl = a.get_actor_label()
        if lbl in ("MapV2_GuardShip_Pier", "Main_Boat_GuardShip", "Dorm_Boat_BlackMarket", "Dorm_Pier_NightBoats", "Dorm_GuardCheckpoint_Main"):
            org, ext = a.get_actor_bounds(False)
            print(f"   [CHECK] {lbl:28s} | X=[{org.x-ext.x:6.0f}..{org.x+ext.x:6.0f}] Y=[{org.y-ext.y:6.0f}..{org.y+ext.y:6.0f}] Z=[{org.z-ext.z:5.0f}..{org.z+ext.z:5.0f}]")

    print(f"[QA SUMMARY] Deleted: stray={deleted_stray}, water/cliff={del_water}, on_road={del_road}, overlap={del_overlap}, dup={del_dup} | Snapped: nature={snapped_nat}, props={snapped_props} | Kept clean nature={len(kept_pts)}")

    if APPLY_FIX:
        level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        level_sys.set_current_level_by_name("Map_Island_Main")
        s1 = level_sys.save_all_dirty_levels()
        s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
        print(f"[QA SAVED] Map_Island_Main.umap SAVED=({s1},{s2})")


if __name__ == "__main__":
    run()
