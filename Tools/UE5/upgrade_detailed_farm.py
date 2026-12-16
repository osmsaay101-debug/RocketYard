"""
Rocket Yard - Upgrade SW Farm to Lush Detailed Hurda-Pop Garden in Map_Island_Main.umap
- Imports 18x 1024px PBR farm textures + 6 PBR materials + 7 detailed 3D farm meshes
- Places SM_Farm_Shed cleanly OFF the road/gate (-4150, -9450) and separates SM_Farm_HayAndCart (-4050, -11050)
- Spawns REAL 3D cornstalks (leaves + golden cobs), curved perimeter wooden fence w/ open gate, Scarecrow, WaterTank, PumpkinPatches
- Populates enlarged 7.4m secret clearing (-6800, -11800) with 14 detailed 3D multi-tier exotic plants!
"""

import json
import math
import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FARM_DISK = os.path.join(_RY_ROOT, "SourceArt", r"Art\MapOverhaul\Farm")
TEX_DISK  = os.path.join(FARM_DISK, "Textures")
DEST_UE   = "/Game/Art/MapOverhaul/Farm"
TEX_UE    = f"{DEST_UE}/Textures"
MAT_UE    = f"{DEST_UE}/Materials"
MAP_PATH  = "/Game/Maps/Main/Map_Island_Main"
H_JSON    = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\terrain_v2_heights.json"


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

    # 1) Import 18 1024px Farm PBR textures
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
    print(f"[FARM2] Imported {len(tex_tasks)} PBR textures")

    # 2) Build 6 Farm PBR Materials + load shared MapOverhaul Timber/Volcano
    mats = {
        "M_Map_Timber":  unreal.EditorAssetLibrary.load_asset("/Game/Art/MapOverhaul/Materials/M_Map_Timber"),
        "M_Map_Volcano": unreal.EditorAssetLibrary.load_asset("/Game/Art/MapOverhaul/Materials/M_Map_Volcano"),
    }
    mat_specs = [
        ("M_Farm_SoilFurrow", "Farm_SoilFurrow", False),
        ("M_Farm_CornGreen",  "Farm_CornGreen",  True),
        ("M_Farm_CornGold",   "Farm_CornGold",   False),
        ("M_Farm_ExoticLeaf", "Farm_ExoticLeaf", True),
        ("M_Farm_ExoticBud",  "Farm_ExoticBud",  False),
        ("M_Farm_Pumpkin",    "Farm_Pumpkin",    False),
    ]
    for mname, pref, two_sided in mat_specs:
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
        if two_sided:
            m.set_editor_property("two_sided", True)
        if bc:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, -200)
            n.texture = bc
            mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        if rg:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, 80)
            n.texture = rg
            n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
            mel.connect_material_property(n, "R", unreal.MaterialProperty.MP_ROUGHNESS)
        if nm:
            n = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -420, 300)
            n.texture = nm
            n.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
            mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
        mel.recompile_material(m)
        mats[mname] = m

    # 3) Import all 7 Detailed Farm FBXs
    mesh_specs = [
        ("SM_Farm_OrganicSoilField",     ["M_Farm_SoilFurrow"], False),
        ("SM_Farm_OrganicCornCrops",     ["M_Farm_CornGreen", "M_Farm_CornGold"], False),
        ("SM_Farm_OrganicFence",         ["M_Map_Timber"], True),
        ("SM_Farm_ExoticPlant_Detailed", ["M_Farm_ExoticLeaf", "M_Map_Timber", "M_Farm_ExoticBud", "M_Farm_SoilFurrow"], False),
        ("SM_Farm_Scarecrow",            ["M_Map_Timber", "M_Farm_Pumpkin", "M_Farm_CornGold"], False),
        ("SM_Farm_WaterTank",            ["M_Map_Timber", "M_Map_Volcano"], True),
        ("SM_Farm_PumpkinPatch",         ["M_Farm_Pumpkin", "M_Farm_CornGreen"], False),
    ]
    meshes = {}
    for name, mlist, complex_col in mesh_specs:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(FARM_DISK, f"{name}.fbx")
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
        meshes[name] = sm
        print(f"[FARM2 MESH OK] {name} ({len(slots)} slots)")

    unreal.EditorAssetLibrary.save_directory(DEST_UE, only_if_is_dirty=False, recursive=True)

    # 4) Update Map_Island_Main.umap!
    unreal.EditorLevelLibrary.load_level(MAP_PATH)

    # Clean old Farm_Organic_* / Farm_Detailed_* / duplicate Shed/Hay/old contraband plants
    kept_shed = False
    kept_hay = False
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        fld = str(a.get_folder_path())
        mname = ""
        if hasattr(a, "static_mesh_component") and a.static_mesh_component and a.static_mesh_component.static_mesh:
            mname = a.static_mesh_component.static_mesh.get_name()

        if lbl.startswith(("Farm_Organic_", "Farm_Detailed_")):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
        elif fld == "WorkZones/Farm":
            if mname == "SM_Farm_Shed" or "Shed" in lbl:
                if not kept_shed:
                    # Place Farm Shed cleanly OFF the road & gate (-4150, -9450)!
                    sx, sy = -4150.0, -9450.0
                    a.set_actor_location(unreal.Vector(sx, sy, hs.z_cm(sx, sy)), False, False)
                    a.set_actor_rotation(unreal.Rotator(0.0, 0.0, -115.0), False)
                    kept_shed = True
                    print(f"[FARM2] Placed Farm Shed cleanly off road at ({sx:.0f}, {sy:.0f}, {hs.z_cm(sx, sy):.0f})")
                else:
                    unreal.EditorLevelLibrary.destroy_actor(a)
                    removed += 1
            elif mname == "SM_Farm_HayAndCart" or "Hay" in lbl:
                if not kept_hay:
                    # Separate Hay & Cart cleanly south of gate (-4050, -11050) — ZERO overlapping hay bales!
                    hx, hy = -4050.0, -11050.0
                    a.set_actor_location(unreal.Vector(hx, hy, hs.z_cm(hx, hy)), False, False)
                    a.set_actor_rotation(unreal.Rotator(0.0, 0.0, 25.0), False)
                    kept_hay = True
                    print(f"[FARM2] Separated HayAndCart cleanly at ({hx:.0f}, {hy:.0f}, {hs.z_cm(hx, hy):.0f})")
                else:
                    unreal.EditorLevelLibrary.destroy_actor(a)
                    removed += 1
            elif a.get_class().get_name() == "PointLight":
                a.set_actor_location(unreal.Vector(-4350.0, -9650.0, hs.z_cm(-4350.0, -9650.0) + 280.0), False, False)
            else:
                # Remove old simple contraband plants (we're replacing with 14 super-detailed 3D plants!)
                unreal.EditorLevelLibrary.destroy_actor(a)
                removed += 1
    print(f"[FARM2] Cleaned {removed} old/duplicate farm actors")

    def spawn_f(sm, lbl, loc, yaw=0.0, scale=(1.0, 1.0, 1.0), no_col=False):
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(0.0, 0.0, yaw)
        )
        a.set_actor_label(lbl)
        a.set_folder_path("WorkZones/Farm")
        a.set_actor_scale3d(unreal.Vector(*scale))
        a.static_mesh_component.set_static_mesh(sm)
        if no_col:
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return a

    # Spawn Organic Soil + REAL 3D Cornstalks + Curved Perimeter Wooden Fence!
    spawn_f(meshes["SM_Farm_OrganicSoilField"], "Farm_Organic_SoilField", (0, 0, 0), no_col=True)
    spawn_f(meshes["SM_Farm_OrganicCornCrops"], "Farm_Organic_CornCrops", (0, 0, 0), no_col=True)
    spawn_f(meshes["SM_Farm_OrganicFence"],     "Farm_Organic_Fence",     (0, 0, 0), no_col=False)

    # Lush Farm Storytelling Props (Scarecrow, Water Tank, 2 Pumpkin Patches)
    sc_x, sc_y = -5550.0, -10800.0
    spawn_f(meshes["SM_Farm_Scarecrow"], "Farm_Detailed_Scarecrow", (sc_x, sc_y, hs.z_cm(sc_x, sc_y) + 8.0), yaw=-20.0, scale=(1.1, 1.1, 1.1))

    wt_x, wt_y = -4300.0, -11650.0
    spawn_f(meshes["SM_Farm_WaterTank"], "Farm_Detailed_WaterTank", (wt_x, wt_y, hs.z_cm(wt_x, wt_y) - 5.0), yaw=160.0)

    for idx, (px, py, pyaw) in enumerate([(-4750.0, -9450.0, 15.0), (-4900.0, -11250.0, -40.0)]):
        spawn_f(meshes["SM_Farm_PumpkinPatch"], f"Farm_Detailed_Pumpkins_{idx+1}", (px, py, hs.z_cm(px, py) + 6.0), yaw=pyaw)

    # 14 Super-Detailed 3D Exotic Contraband Plants in neat guerrilla-grow rows inside enlarged 7.4m clearing (-6800, -11800)!
    plant_coords = [
        # Row 1 (North)
        (-7150, -11350), (-6800, -11320), (-6450, -11360), (-6150, -11520),
        # Row 2 (Middle — leaving a center walking aisle!)
        (-7320, -11780), (-7000, -11750), (-6550, -11780), (-6220, -11820),
        # Row 3 (South)
        (-7220, -12220), (-6860, -12250), (-6500, -12200), (-6250, -12120),
        # Extra lush corner specimens
        (-7050, -11560), (-6650, -12020),
    ]
    for idx, (px, py) in enumerate(plant_coords):
        sc = 0.92 + (idx % 4) * 0.08
        spawn_f(meshes["SM_Farm_ExoticPlant_Detailed"], f"Farm_Detailed_ExoticPlant_{idx+1:02d}",
                (float(px), float(py), hs.z_cm(px, py) + 10.0), yaw=(idx * 47.0) % 360.0, scale=(sc, sc, sc))

    # Secret clearing crate + warm dim amber guerrilla lantern!
    crate_sm = unreal.EditorAssetLibrary.load_asset("/Game/Art/Cave/SM_Cave_CrateStack")
    if crate_sm:
        spawn_f(crate_sm, "Farm_Detailed_SecretCrates", (-6780.0, -11550.0, hs.z_cm(-6780.0, -11550.0) + 10.0), yaw=22.0, scale=(0.85, 0.85, 0.85))
    lt = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight, unreal.Vector(-6780.0, -11800.0, hs.z_cm(-6780.0, -11800.0) + 210.0), unreal.Rotator(0, 0, 0)
    )
    lt.set_actor_label("Farm_Detailed_SecretLight")
    lt.set_folder_path("WorkZones/Farm")
    plc = lt.point_light_component
    plc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    plc.set_editor_property("intensity", 280.0)
    plc.set_editor_property("attenuation_radius", 780.0)
    plc.set_editor_property("light_color", unreal.Color(r=255, g=205, b=120, a=255))

    # Force-save PersistentLevel Map_Island_Main.umap!
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.set_current_level_by_name("Map_Island_Main")
    s1 = level_sys.save_all_dirty_levels()
    s2 = unreal.EditorAssetLibrary.save_asset(MAP_PATH, only_if_is_dirty=False)
    print(f"=== Detailed Lush SW Farm SAVED=({s1},{s2})! ===")


if __name__ == "__main__":
    run()
