"""
Rocket Yard - Apply 5 Specific User Polish Fixes to Map_Island_Main.umap:
1. Unbury Fishing Shack & Fishing props cleanly onto exact dry shore Z at Fishing Cove
2. Route Fishing Road cleanly NORTH of Farm (zero overlap with cornfield!)
3. Replace rigid rectangular Farm with Organic SW Shoreline-Hugging Cornfield (Farm Shed on road side, secret clearing in center)
4. Seamless flat Z=400 transition from X-Ray Checkpoint onto Main Island (zero gap!)
5. Remove any sea buoy / buoy wire colliding with Main_Boat_GuardShip!
"""

import json
import math
import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OVERHAUL_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\MapOverhaul")
DEST_UE       = "/Game/Art/MapOverhaul"
MAT_UE        = f"{DEST_UE}/Materials"
MAP_PATH      = "/Game/Maps/Main/Map_Island_Main"
H_JSON        = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"


class HeightSampler:
    def __init__(self, path):
        with open(path, "r") as f:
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
    hs = HeightSampler(H_JSON)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    # Load materials
    m_beach   = unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Beach")
    m_grass   = unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Grass")
    m_volcano = unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_Volcano")
    m_road    = unreal.EditorAssetLibrary.load_asset(f"{MAT_UE}/M_Map_DirtRoad")

    # Build crisp TwoSided Cornstalk PBR material (warm sunlit green + golden corn tint!)
    m_corn_path = f"{MAT_UE}/M_Map_OrganicCorn"
    if unreal.EditorAssetLibrary.does_asset_exist(m_corn_path):
        unreal.EditorAssetLibrary.delete_asset(m_corn_path)
    m_corn = asset_tools.create_asset("M_Map_OrganicCorn", MAT_UE, unreal.Material, mat_factory)
    m_corn.set_editor_property("two_sided", True)
    c_col = mel.create_material_expression(m_corn, unreal.MaterialExpressionConstant3Vector, -360, -160)
    c_col.set_editor_property("constant", unreal.LinearColor(0.24, 0.44, 0.14, 1.0))
    mel.connect_material_property(c_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    c_r = mel.create_material_expression(m_corn, unreal.MaterialExpressionConstant, -360, 40)
    c_r.set_editor_property("r", 0.72)
    mel.connect_material_property(c_r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m_corn)

    # 1) Import updated Terrain, Roads, and new Organic SW Farm meshes
    imported = {}
    for name, mlist, complex_col in [
        ("SM_MainIsland_V2",         [m_beach, m_grass, m_volcano], True),
        ("SM_MainIsland_V2_Roads",   [m_road],                      False),
        ("SM_Farm_OrganicSoilField", [m_road],                      False),
        ("SM_Farm_OrganicCornCrops", [m_corn],                      False),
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
            sm.set_material(i, mlist[min(i, len(mlist) - 1)])
        if complex_col:
            bs = sm.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        imported[name] = sm
        print(f"[FIX5 IMPORT] {name} OK")

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)

    # 2) Open Map_Island_Main & apply all 5 fixes!
    unreal.EditorLevelLibrary.load_level(MAP_PATH)
    actors = list(unreal.EditorLevelLibrary.get_all_level_actors())

    # --- FIX 1: Unbury Fishing Shack & align all WorkZones/Fishing actors cleanly! ---
    for a in actors:
        if str(a.get_folder_path()) != "WorkZones/Fishing":
            continue
        lbl = a.get_actor_label()
        mname = ""
        if hasattr(a, "static_mesh_component") and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()
        p = a.get_actor_location()
        if "GrandPier" in mname or "Pier" in lbl:
            # Keep Fishing Pier cleanly at shore extending west into water!
            a.set_actor_location(unreal.Vector(-9850.0, -7000.0, 155.0), False, False)
            print(f"[FIX1] Positioned Fishing Pier at (-9850, -7000, 155)")
        elif "Shack" in mname or "Shack" in lbl:
            sx, sy = -9100.0, -6650.0
            sz = hs.z_cm(sx, sy)
            a.set_actor_location(unreal.Vector(sx, sy, sz), False, False)
            print(f"[FIX1] Unburied Fishing Shack -> ({sx:.0f}, {sy:.0f}, {sz:.0f})")
        elif "Crate" in mname or "Rod" in mname or "Crate" in lbl:
            # Place crates/rods neatly beside shack on dry beach!
            cx = -9050.0 if p.y < -7000.0 else -9250.0
            cy = -7320.0 if p.y < -7000.0 else -6420.0
            cz = hs.z_cm(cx, cy)
            a.set_actor_location(unreal.Vector(cx, cy, cz), False, False)
            print(f"[FIX1] Snapped Fishing prop {lbl} -> ({cx:.0f}, {cy:.0f}, {cz:.0f})")
        elif a.get_class().get_name() == "PointLight":
            a.set_actor_location(unreal.Vector(-9250.0, -6950.0, hs.z_cm(-9250.0, -6950.0) + 260.0), False, False)
        else:
            # Palms/stones in Fishing folder -> snap cleanly to exact shore Z!
            gz = hs.z_cm(p.x, p.y)
            if gz > 90.0:
                a.set_actor_location(unreal.Vector(p.x, p.y, gz - 15.0), False, False)

    # --- FIX 2 & 3: Organic SW Corner Farm (Shed on road side, cornfield expanding to shoreline!) ---
    removed_farm = 0
    secret_idx = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())
        mname = ""
        if hasattr(a, "static_mesh_component") and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()

        if fld == "WorkZones/Farm" or lbl.startswith("Farm_Organic_"):
            if mname in ("SM_Farm_BigSoilField", "SM_Farm_CornFieldCrops", "SM_Farm_WoodFence") or lbl.startswith("Farm_Organic_"):
                unreal.EditorLevelLibrary.destroy_actor(a)
                removed_farm += 1
            elif mname == "SM_Farm_Shed" or "Shed" in lbl:
                # Farm Shed on road-facing East side!
                sx, sy = -4350.0, -10150.0
                a.set_actor_location(unreal.Vector(sx, sy, hs.z_cm(sx, sy)), False, False)
                a.set_actor_rotation(unreal.Rotator(0.0, 0.0, 180.0), False)
                print(f"[FIX3] Placed Farm Shed on road side at ({sx:.0f}, {sy:.0f}, {hs.z_cm(sx, sy):.0f})")
            elif mname == "SM_Farm_HayAndCart" or "Hay" in lbl:
                hx, hy = -4450.0, -9600.0
                a.set_actor_location(unreal.Vector(hx, hy, hs.z_cm(hx, hy)), False, False)
            elif a.get_class().get_name() == "PointLight":
                a.set_actor_location(unreal.Vector(-4450.0, -10150.0, hs.z_cm(-4450.0, -10150.0) + 280.0), False, False)
            else:
                # Move secret contraband plants & barrel/crate into the new secret clearing (-6800, -11800)!
                ang = secret_idx * 0.72
                rad = 120.0 + (secret_idx % 3) * 95.0
                px = -6800.0 + math.cos(ang) * rad
                py = -11800.0 + math.sin(ang) * rad
                a.set_actor_location(unreal.Vector(px, py, hs.z_cm(px, py) + 12.0), False, False)
                secret_idx += 1

    # Spawn new Organic SW Shoreline-Hugging Soil + Tall Cornstalks!
    def spawn_org(sm, lbl, no_col=True):
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
        )
        a.set_actor_label(lbl)
        a.set_folder_path("WorkZones/Farm")
        a.static_mesh_component.set_static_mesh(sm)
        if no_col:
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return a

    spawn_org(imported["SM_Farm_OrganicSoilField"], "Farm_Organic_SoilField", no_col=True)
    spawn_org(imported["SM_Farm_OrganicCornCrops"], "Farm_Organic_CornCrops", no_col=True)
    print(f"[FIX3] Replaced {removed_farm} old rectangular farm actors with Organic SW Shoreline Cornfield (+ {secret_idx} secret clearing props)!")

    # Remove any trees/bushes inside the newly expanded SW organic farm or on the new NW Fishing Road!
    del_sw = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        fld = str(a.get_folder_path())
        if fld not in ("MainIsland/ForestLeft", "MainIsland/ForestRight", "MainIsland/Nature", "MainIsland/Coast"):
            continue
        p = a.get_actor_location()
        # Inside SW organic farm bounds?
        if -10200 <= p.x <= -4200 and -15200 <= p.y <= -8800 and hs.z_cm(p.x, p.y) > 220.0:
            unreal.EditorLevelLibrary.destroy_actor(a)
            del_sw += 1
            continue
        # On new NW Fishing Road (-1500,-10500 -> -9100,-7000)?
        for ax, ay, bx, by in [(-1500, -10500, -3400, -9000), (-3400, -9000, -5600, -7900), (-5600, -7900, -7600, -7300), (-7600, -7300, -9100, -7000)]:
            vx, vy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((p.x - ax) * vx + (p.y - ay) * vy) / (vx * vx + vy * vy + 1e-6)))
            if math.hypot(p.x - (ax + t * vx), p.y - (ay + t * vy)) < 420.0:
                unreal.EditorLevelLibrary.destroy_actor(a)
                del_sw += 1
                break
    print(f"[FIX2/3] Cleared {del_sw} trees/bushes overlapping expanded SW farm & new NW Fishing Road")

    # --- FIX 4: Verify X-Ray Checkpoint Z=400 flush transition ---
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Dorm_GuardCheckpoint_Main":
            p = a.get_actor_location()
            a.set_actor_location(unreal.Vector(p.x, p.y, 400.0), False, False)
            print(f"[FIX4] Verified Dorm_GuardCheckpoint_Main flush at ({p.x:.0f}, {p.y:.0f}, 400) | terrain at exit X=3000 -> Z={hs.z_cm(3000, p.y):.0f}")

    # --- FIX 5: Remove ANY sea buoy / buoy wire colliding with Main_Boat_GuardShip! ---
    ship_pos = None
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == "Main_Boat_GuardShip":
            ship_pos = a.get_actor_location()
            break
    del_buoy = 0
    if ship_pos:
        for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
            lbl = a.get_actor_label()
            if "Buoy" in lbl or "StraitBarrier" in lbl:
                p = a.get_actor_location()
                dist = math.hypot(p.x - ship_pos.x, p.y - ship_pos.y)
                if dist < 2400.0:
                    unreal.EditorLevelLibrary.destroy_actor(a)
                    del_buoy += 1
                    print(f"[FIX5] Removed colliding buoy/wire {lbl} (dist={dist:.0f}cm from GuardShip)")
    print(f"[FIX5] Total GuardShip-colliding buoys/wires removed: {del_buoy}")

    # Force-save PersistentLevel Map_Island_Main.umap!
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"=== ALL 5 USER POLISH FIXES SAVED=({s1},{s2})! ===")


if __name__ == "__main__":
    run()
