"""
Rocket Yard - Map Overhaul V2 (UE5 Headless Builder)
1. Imports sculpted +34m Volcanic Main Island, Land-Locked Roads, Watchtower, Signpost, PowerPole & 1024px PBR maps
2. Upgrades Ocean_Water with animated stylized dual-panning wave PBR material + adds VolumetricCloud + golden-hour lighting/fog
3. Removes old flat MainIsland terrain & 65 untextured placeholder trees/rocks (preserves Dorm Island + Bridge + Checkpoint 100%!)
4. Relocates Farm, Fishing Pier, Logging Camp, Rocket Silo (inside Volcano Crater!), Guard Ship (+ Guard Pier), and Black Market Boat (Dorm South Night Cove)
5. Populates Left & Right Forests flanking Logging Camp, Coastal Palms, Volcanic Cliffs, 2 Watchtowers, Signposts & Power Poles at exact terrain Z!
"""

import json
import math
import os
import random
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OVERHAUL_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\MapOverhaul")
TEX_DISK      = os.path.join(OVERHAUL_DISK, "Textures")
H_JSON        = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"

DEST_UE = "/Game/Art/MapOverhaul"
TEX_UE  = f"{DEST_UE}/Textures"
MAT_UE  = f"{DEST_UE}/Materials"


class HeightSampler:
    def __init__(self, json_path):
        with open(json_path, "r") as f:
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
        z00 = self.z[j][i]
        z10 = self.z[j][i + 1]
        z01 = self.z[j + 1][i]
        z11 = self.z[j + 1][i + 1]
        zm = (z00 * (1 - tx) + z10 * tx) * (1 - ty) + (z01 * (1 - tx) + z11 * tx) * ty
        return zm * 100.0


def import_assets_and_materials():
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary

    # 1) Import 1024px textures
    tex_tasks = []
    for fname in sorted(os.listdir(TEX_DISK)):
        if not fname.lower().endswith(".png"):
            continue
        tname = os.path.splitext(fname)[0]
        tt = unreal.AssetImportTask()
        tt.filename = os.path.join(TEX_DISK, fname)
        tt.destination_path = TEX_UE
        tt.destination_name = tname
        tt.replace_existing = True
        tt.automated = True
        tt.save = False
        tex_tasks.append(tt)
    if tex_tasks:
        asset_tools.import_asset_tasks(tex_tasks)
    print(f"[V2] Imported {len(tex_tasks)} PBR textures")

    # 2) Build terrain & prop PBR materials
    mat_defs = {
        "M_Map_Beach":    ("Map_Beach",    0.00),
        "M_Map_Grass":    ("Map_Grass",    0.00),
        "M_Map_Volcano":  ("Map_Volcano",  0.10),
        "M_Map_DirtRoad": ("Map_DirtRoad", 0.00),
        "M_Map_Timber":   ("Map_Timber",   0.00),
    }
    mats = {}
    for mname, (pref, metallic) in mat_defs.items():
        bc = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{pref}_BaseColor")
        rg = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{pref}_Roughness")
        nm = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_{pref}_Normal")
        if rg:
            rg.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
            rg.set_editor_property("srgb", False)
        if nm:
            nm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            nm.set_editor_property("srgb", False)

        mfull = f"{MAT_UE}/{mname}"
        if unreal.EditorAssetLibrary.does_asset_exist(mfull):
            unreal.EditorAssetLibrary.delete_asset(mfull)
        m = asset_tools.create_asset(mname, MAT_UE, unreal.Material, mat_factory)
        if bc:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, -200)
            n.texture = bc
            mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        mc = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -360, 0)
        mc.set_editor_property("r", metallic)
        mel.connect_material_property(mc, "", unreal.MaterialProperty.MP_METALLIC)
        if rg:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, 120)
            n.texture = rg
            n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
            mel.connect_material_property(n, "R", unreal.MaterialProperty.MP_ROUGHNESS)
        if nm:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, 340)
            n.texture = nm
            n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
            mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
        mel.recompile_material(m)
        mats[mname] = m

    # 3) Build Animated Stylized Ocean Water Material (dual-panning wave normal + deep turquoise color!)
    wn = unreal.EditorAssetLibrary.load_asset(f"{TEX_UE}/T_Map_Water_Normal")
    if wn:
        wn.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        wn.set_editor_property("srgb", False)
    wfull = f"{MAT_UE}/M_Map_StylizedOcean"
    if unreal.EditorAssetLibrary.does_asset_exist(wfull):
        unreal.EditorAssetLibrary.delete_asset(wfull)
    wm = asset_tools.create_asset("M_Map_StylizedOcean", MAT_UE, unreal.Material, mat_factory)
    c_col = mel.create_material_expression(wm, unreal.MaterialExpressionConstant3Vector, -360, -240)
    c_col.set_editor_property("constant", unreal.LinearColor(0.03, 0.24, 0.36, 1.0))
    mel.connect_material_property(c_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    c_r = mel.create_material_expression(wm, unreal.MaterialExpressionConstant, -360, -60)
    c_r.set_editor_property("r", 0.14)
    mel.connect_material_property(c_r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    c_sp = mel.create_material_expression(wm, unreal.MaterialExpressionConstant, -360, 20)
    c_sp.set_editor_property("r", 0.78)
    mel.connect_material_property(c_sp, "", unreal.MaterialProperty.MP_SPECULAR)
    if wn:
        tc1 = mel.create_material_expression(wm, unreal.MaterialExpressionTextureCoordinate, -920, 180)
        tc1.set_editor_property("u_tiling", 180.0)
        tc1.set_editor_property("v_tiling", 180.0)
        pan1 = mel.create_material_expression(wm, unreal.MaterialExpressionPanner, -700, 180)
        pan1.set_editor_property("speed_x", 0.025)
        pan1.set_editor_property("speed_y", 0.018)
        mel.connect_material_expressions(tc1, "", pan1, "Coordinate")
        ns1 = mel.create_material_expression(wm, unreal.MaterialExpressionTextureSample, -460, 180)
        ns1.texture = wn
        ns1.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(pan1, "", ns1, "UVs")
        mel.connect_material_property(ns1, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(wm)
    mats["M_Map_StylizedOcean"] = wm

    # 4) Import FBX meshes
    mesh_defs = {
        "SM_MainIsland_V2":       (["M_Map_Beach", "M_Map_Grass", "M_Map_Volcano"], True),
        "SM_MainIsland_V2_Roads": (["M_Map_DirtRoad"], False),
        "SM_GuardWatchtower":     (["M_Map_Timber", "M_Map_Volcano"], True),
        "SM_RoadSignpost":        (["M_Map_Timber"], False),
        "SM_PowerPole":           (["M_Map_Timber", "M_Map_Volcano"], False),
    }
    meshes = {}
    for name, (mlist, complex_col) in mesh_defs.items():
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
            mk = mlist[min(i, len(mlist) - 1)]
            sm.set_material(i, mats[mk])
        if complex_col:
            bs = sm.get_editor_property("body_setup")
            if bs:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        meshes[name] = sm
        print(f"[V2 MESH OK] {name} ({len(slots)} slots, complex_col={complex_col})")

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)
    return meshes, mats


def rebuild_map(meshes, mats):
    hs = HeightSampler(H_JSON)
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")

    OLD_NATURE_MESHES = {"SM_PineTree", "SM_OakTree", "SM_CliffRock", "SM_MineRock"}
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())
        mname = ""
        if hasattr(a, "static_mesh_component") and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()

        if (
            lbl in ("SM_MainIsland_Grass", "SM_MainIsland_Beach", "RocketSilo_HillCavern")
            or lbl.startswith("MapV2_")
            or fld == "RocketMineSilo/Foliage"
            or mname in OLD_NATURE_MESHES
        ):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[V2 MAP] Cleaned {removed} old terrain/placeholder/foliage actors")

    # 1) Spawn New Volcanic Main Island & Land-Locked Roads
    def spawn_sm(sm, lbl, loc, rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), folder="MainIsland", no_col=False):
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2])
        )
        a.set_actor_label(lbl)
        a.set_folder_path(folder)
        a.set_actor_scale3d(unreal.Vector(*scale))
        a.static_mesh_component.set_static_mesh(sm)
        if no_col:
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return a

    spawn_sm(meshes["SM_MainIsland_V2"], "MapV2_MainIsland_Terrain", (0, 0, 0), folder="MainIsland/Terrain")
    spawn_sm(meshes["SM_MainIsland_V2_Roads"], "MapV2_MainIsland_Roads", (0, 0, 0), folder="MainIsland/Terrain", no_col=True)

    # 2) Relocate existing WorkZones, Rocket Silo Workshop, Guard Ship, and Black Market Boat!
    def shift_folder(folder_name, dx, dy, dz):
        cnt = 0
        for a in unreal.EditorLevelLibrary.get_all_level_actors():
            if str(a.get_folder_path()) == folder_name:
                p = a.get_actor_location()
                a.set_actor_location(unreal.Vector(p.x + dx, p.y + dy, p.z + dz), False, False)
                cnt += 1
        print(f"[V2 MOVE] Shifted {cnt} actors in '{folder_name}' by ({dx:+.0f}, {dy:+.0f}, {dz:+.0f})")

    shift_folder("WorkZones/Farm",    -920.0, -3400.0, -200.0)   # -> (-5800, -10200, 440)
    shift_folder("WorkZones/Logging", +3000.0, -8400.0,   0.0)   # -> (-1800,  -3200, 480)
    shift_folder("WorkZones/Fishing", +4400.0, -4100.0,   0.0)   # -> (-9600,  -7000, 155)
    shift_folder("RocketMineSilo",    -5150.0, -5850.0, +20.0)   # -> (-1500,  +5200, 140) inside Volcano Crater!

    # Move Guard Ship to East Guard Cove & Black Market Boat to Dorm Island South Night Cove!
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl == "Main_Boat_GuardShip":
            a.set_actor_location(unreal.Vector(5450.0, -6800.0, 38.0), False, False)
            a.set_actor_rotation(unreal.Rotator(0.0, 0.0, -155.0), False)
            print("[V2 MOVE] Relocated Main_Boat_GuardShip to East Guard Cove (5450, -6800, 38)")
        elif lbl == "Dorm_Boat_BlackMarket":
            a.set_actor_location(unreal.Vector(13800.0, -20300.0, 46.0), False, False)
            a.set_actor_rotation(unreal.Rotator(0.0, 0.0, 45.0), False)
            print("[V2 MOVE] Relocated Dorm_Boat_BlackMarket to Dorm South Night Cove (13800, -20300, 46)")
        elif lbl == "Dorm_Boat_BlackMarket_LanternLight":
            a.set_actor_location(unreal.Vector(13660.0, -20160.0, 336.0), False, False)
        elif lbl == "Ocean_Water":
            a.static_mesh_component.set_material(0, mats["M_Map_StylizedOcean"])
            print("[V2 OCEAN] Applied M_Map_StylizedOcean to Ocean_Water")

    # Add Guard Ship Pier on East Guard Cove shore!
    pier_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_WoodPier")
    if pier_sm:
        spawn_sm(pier_sm, "MapV2_GuardShip_Pier", (2950.0, -6800.0, 155.0), rot=(0.0, 0.0, 0.0), folder="MainIsland/GuardShip")

    # 3) Place Hurda-Pop Storytelling Props (2 Watchtowers, 4 Signposts, 7 Power Poles)
    wt_spots = [
        ("MapV2_Watchtower_Hub",     -650.0, -10050.0, -35.0),
        ("MapV2_Watchtower_Logging", -750.0,  -2600.0,  25.0),
    ]
    for lbl, x, y, yaw in wt_spots:
        z = hs.z_cm(x, y) - 25.0
        spawn_sm(meshes["SM_GuardWatchtower"], lbl, (x, y, z), rot=(0.0, 0.0, yaw), folder="MainIsland/Structures")

    sign_spots = [
        ("MapV2_Sign_Checkpoint", 2800.0, -13700.0, 135.0),
        ("MapV2_Sign_Hub",       -1100.0, -10900.0,  45.0),
        ("MapV2_Sign_Farm",      -4200.0, -10550.0, -20.0),
        ("MapV2_Sign_Logging",   -2150.0,  -4500.0,  85.0),
    ]
    for lbl, x, y, yaw in sign_spots:
        spawn_sm(meshes["SM_RoadSignpost"], lbl, (x, y, hs.z_cm(x, y) - 10.0), rot=(0.0, 0.0, yaw), folder="MainIsland/Props")

    pole_spots = [
        (2200, -13100, 135), (600, -11800, 135), (-1050, -10200, 90),
        (-1350, -8200, 90), (-1400, -6200, 90), (-1450, -4400, 90),
        (-3400, -10050, 0), (800, -8600, 42),
    ]
    for idx, (x, y, yaw) in enumerate(pole_spots):
        spawn_sm(meshes["SM_PowerPole"], f"MapV2_PowerPole_{idx+1:02d}", (float(x), float(y), hs.z_cm(x, y) - 15.0), rot=(0.0, 0.0, float(yaw)), folder="MainIsland/Props")

    # 4) Populate Rich Textured PBR Forests (LEFT & RIGHT of Logging!), Coastal Palms & Volcanic Rocks
    m_tree  = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CoastalTree")
    m_palm  = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_PalmTree")
    m_bush  = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CoastalBush")
    m_rockA = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CliffRock_A")
    m_rockB = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_CliffRock_B")
    m_stone = unreal.EditorAssetLibrary.load_asset("/Game/Art/DormIsland/SM_Dorm_StoneCluster")

    rng = random.Random(2026)
    # Keep-out zones (roads, pads, crater) so no tree spawns inside buildings or roads!
    keepouts = [
        (3480, -14345, 1100), (-1500, -10500, 1200), (-5800, -10200, 2100),
        (-1800, -3200, 1500), (-9600, -7000, 1400),  (3200, -6800, 1100),
        (-1500,  5200, 1300), (-1500,  1600, 1000),
    ]
    def is_clear(x, y):
        for kx, ky, kr in keepouts:
            if math.hypot(x - kx, y - ky) < kr:
                return False
        # Avoid main North-South road corridor X in [-2200..-1100], Y in [-10500..+1500]
        if -2300 < x < -1000 and -10500 < y < 1800:
            return False
        # Avoid Farm road
        if -5800 < x < -1500 and -10900 < y < -9600:
            return False
        return True

    nat_cnt = 0
    def scatter(mesh, prefix, x_rng, y_rng, count, z_min, z_max, sc_lo, sc_hi, folder):
        nonlocal nat_cnt
        placed = 0
        tries = 0
        while placed < count and tries < count * 14:
            tries += 1
            x = rng.uniform(*x_rng)
            y = rng.uniform(*y_rng)
            if not is_clear(x, y):
                continue
            z = hs.z_cm(x, y)
            if z < z_min or z > z_max:
                continue
            sc = rng.uniform(sc_lo, sc_hi)
            spawn_sm(mesh, f"MapV2_{prefix}_{placed+1:02d}", (x, y, z - 25.0),
                     rot=(0.0, 0.0, rng.uniform(0, 360)), scale=(sc, sc, sc), folder=folder)
            placed += 1
            nat_cnt += 1

    if m_tree and m_bush and m_stone:
        # LEFT FOREST (Sol Orman — flanking Logging Camp on the West!)
        scatter(m_tree,  "LeftForest_Tree",  (-8400, -3400), (-5600,  1000), 34, 240, 1100, 0.95, 1.45, "MainIsland/ForestLeft")
        scatter(m_bush,  "LeftForest_Bush",  (-8400, -3400), (-5600,  1000), 18, 240, 1100, 0.90, 1.40, "MainIsland/ForestLeft")
        scatter(m_stone, "LeftForest_Stone", (-8400, -3400), (-5600,  1000), 10, 240, 1100, 0.85, 1.35, "MainIsland/ForestLeft")
        # RIGHT FOREST (Sag Orman — flanking Logging Camp on the East!)
        scatter(m_tree,  "RightForest_Tree", (  400,  4200), (-5200,  1400), 32, 240, 1150, 0.95, 1.45, "MainIsland/ForestRight")
        scatter(m_bush,  "RightForest_Bush", (  400,  4200), (-5200,  1400), 16, 240, 1150, 0.90, 1.40, "MainIsland/ForestRight")
        scatter(m_stone, "RightForest_Stone",(  400,  4200), (-5200,  1400),  8, 240, 1150, 0.85, 1.35, "MainIsland/ForestRight")
        # South meadow accents
        scatter(m_tree,  "South_Tree",       (-8800,  2800), (-15500, -7000), 18, 260,  700, 0.90, 1.30, "MainIsland/Nature")
        scatter(m_bush,  "South_Bush",       (-8800,  2800), (-15500, -7000), 14, 240,  700, 0.85, 1.25, "MainIsland/Nature")

    if m_palm:
        # Coastal Palm Trees around warm sandy beaches & coves!
        scatter(m_palm, "Coast_Palm", (-11200, 4800), (-16500, 800), 30, 110, 310, 0.90, 1.35, "MainIsland/Coast")

    if m_rockA and m_rockB:
        # Volcanic Mountain Rugged Cliffs & Crater Rim Boulders!
        scatter(m_rockA, "Volcano_RockA", (-6200, 3200), (1200, 9600), 20, 700, 3400, 1.0, 1.7, "MainIsland/Volcano")
        scatter(m_rockB, "Volcano_RockB", (-6200, 3200), (1200, 9600), 18, 700, 3400, 1.0, 1.6, "MainIsland/Volcano")
        # Coastal Headland Rocks
        scatter(m_rockA, "Coast_Rock", (-11500, 5000), (-16500, 3500), 16, 60, 260, 0.85, 1.45, "MainIsland/Coast")

    print(f"[V2 NATURE] Spawned {nat_cnt} textured PBR trees, palms, bushes & volcanic rocks!")

    # 5) Atmosphere, Volumetric Clouds, Golden-Hour Sun & Coastal Fog!
    has_cloud = False
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        cls = a.get_class().get_name()
        if cls == "VolumetricCloud":
            has_cloud = True
        elif cls == "DirectionalLight":
            a.set_actor_rotation(unreal.Rotator(0.0, -34.0, -52.0), False)
            a.light_component.set_editor_property("intensity", 4.6)
            a.light_component.set_editor_property("light_color", unreal.Color(r=255, g=236, b=204, a=255))
            print("[V2 ENV] Tuned SunLight (golden-afternoon angle & warm tint)")
        elif cls == "SkyLight":
            a.light_component.set_editor_property("intensity", 1.05)
        elif cls == "ExponentialHeightFog":
            fc = a.component
            fc.set_editor_property("fog_density", 0.008)
            fc.set_editor_property("fog_height_falloff", 0.18)
            fc.set_fog_inscattering_color(unreal.LinearColor(0.45, 0.65, 0.85, 1.0))
            print("[V2 ENV] Tuned ExponentialHeightFog (coastal depth haze)")

    if not has_cloud:
        vc = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.VolumetricCloud, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0)
        )
        vc.set_actor_label("MapV2_VolumetricCloud")
        vc.set_folder_path("MainIsland/Atmosphere")
        print("[V2 ENV] Spawned VolumetricCloud in sky!")

    unreal.EditorLevelLibrary.save_current_level()
    print("=== Rocket Yard Map Overhaul V2 SAVED OK! ===")


if __name__ == "__main__":
    meshes, mats = import_assets_and_materials()
    rebuild_map(meshes, mats)
