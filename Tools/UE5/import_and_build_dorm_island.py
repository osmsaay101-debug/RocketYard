"""
Rocket Yard - UE5.8 Detailed Dorm Island Importer & Level Assembler
1. Imports 33 Hurda-Pop PBR textures (BaseColor, Normal, Roughness) into /Game/Art/DormIsland/Textures/
2. Builds real textured PBR UE5 Materials (TextureSample -> BaseColor, Normal, Roughness + Metallic)
3. Imports all 9 detailed Dorm Island FBX assets into /Game/Art/DormIsland/
4. Sets CTF_USE_COMPLEX_AS_SIMPLE collision on SM_Dorm_Cellblock and SM_ConcreteYardPad
5. Assembles Dorm Island in /Game/Maps/Main/Map_Island_Main:
   - Places Concrete Yard & Cellblock on South side facing North (+Y) so front door looks at BOTH Bridge (NW) and Pier (NE)
   - Furnishes all 8 cells with:
       * SM_PrisonBed (metal bed)
       * SM_Toilet_Chair (removable blue toilet chair)
       * SM_ToiletBucket (separate galvanized bucket directly underneath chair)
       * SM_WallTPDispenser (toilet paper holder mounted on outer wall beside chair)
       * SM_PrisonSinkMirror (weathered sink + tarnished mirror)
   - Places Burn Barrel (Teneke Atesi) in front courtyard, Scrap Piles around yard, and Night Boat Pier on NE shore
   - Calibrates all Dorm Island lights in Lumens (non-blinding warm atmosphere) and tones down overly bright SunLight if needed
"""

import os
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FBX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")
TEX_DIR = os.path.join(FBX_DIR, "Textures")
DEST_PATH = "/Game/Art/DormIsland"
TEX_PATH = "/Game/Art/DormIsland/Textures"
MAT_PATH = "/Game/Art/DormIsland/Materials"

ASSETS = [
    "SM_Dorm_Cellblock",
    "SM_Dorm_WoodPier",
    "SM_ToiletBucket",
    "SM_WallTPDispenser",
    "SM_PrisonBed",
    "SM_PrisonSinkMirror",
    "SM_BurnBarrel",
    "SM_ConcreteYardPad",
    "SM_ScrapPile_A",
    "SM_ScrapPile_B",
]

# Textured PBR materials: mat_name -> (tex_prefix, metallic, uv_tile)
TEXTURED_MATS = {
    "M_Dorm_Concrete":        ("T_Dorm_ConcreteWall",     0.02, 0.42),
    "M_Dorm_ConcretePeeling": ("T_Dorm_ConcretePeeling",  0.02, 0.38),
    "M_Dorm_ConcreteDark":    ("T_Dorm_ConcreteFloor",    0.02, 0.35),
    "M_Dorm_RustyIron":       ("T_Dorm_RustyIron",        0.65, 1.0),
    "M_Dorm_DirtySteel":      ("T_Dorm_DirtySteel",       0.60, 1.0),
    "M_Dorm_Galvanized":      ("T_Dorm_Galvanized",       0.75, 1.0),
    "M_Dorm_RoofTeal":        ("T_Dorm_CorrugatedTeal",   0.42, 1.2),
    "M_Dorm_CorrugatedOrg":   ("T_Dorm_CorrugatedOrg",    0.38, 1.2),
    "M_Dorm_BarrelYellow":    ("T_Dorm_CorrugatedYellow", 0.35, 1.0),
    "M_Dorm_WoodWorn":        ("T_Dorm_WoodWorn",         0.00, 0.85),
    "M_Dorm_Mattress":        ("T_Dorm_Mattress",         0.00, 1.4),
    "M_Dorm_EnamelSink":      ("T_Dorm_EnamelSink",       0.12, 1.0),
}

# Solid/Emissive accent materials: mat_name -> (hex, metallic, roughness, emission)
SOLID_MATS = {
    "M_Dorm_StopRed":     ("#C83228", 0.35, 0.62, 0.0),
    "M_Dorm_CobaltBlue":  ("#2D5DA1", 0.38, 0.60, 0.0),
    "M_Dorm_WoodCharred": ("#241E1B", 0.00, 0.92, 0.0),
    "M_Dorm_Pillow":      ("#D2CCBA", 0.00, 0.88, 0.0),
    "M_Dorm_Mirror":      ("#9FB0B5", 0.88, 0.16, 0.0),
    "M_Dorm_LampGlow":    ("#FFBA66", 0.00, 0.35, 1.4),
    "M_Dorm_Embers":      ("#FF5A1F", 0.00, 0.70, 2.2),
    "M_Dorm_Flame":       ("#FF8C24", 0.00, 0.40, 2.8),
}


def hex_to_linear(h):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    def s2l(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(s2l(r), s2l(g), s2l(b), 1.0)


def import_textures():
    pngs = sorted(f for f in os.listdir(TEX_DIR) if f.lower().endswith(".png"))
    tasks = []
    for fname in pngs:
        tname = os.path.splitext(fname)[0]
        full_asset = f"{TEX_PATH}/{tname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_asset):
            unreal.EditorAssetLibrary.delete_asset(full_asset)
        task = unreal.AssetImportTask()
        task.filename = os.path.join(TEX_DIR, fname)
        task.destination_path = TEX_PATH
        task.destination_name = tname
        task.replace_existing = True
        task.automated = True
        task.save = False
        tasks.append(task)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    loaded = {}
    for fname in pngs:
        tname = os.path.splitext(fname)[0]
        full_asset = f"{TEX_PATH}/{tname}"
        tex = unreal.EditorAssetLibrary.load_asset(full_asset)
        if not tex:
            raise RuntimeError(f"Failed to import texture {full_asset}")
        if tname.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif tname.endswith("_R"):
            tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_asset(full_asset, only_if_is_dirty=False)
        loaded[tname] = tex
    print(f"[UE5 TEX OK] Imported {len(loaded)} PBR textures")
    return loaded


def build_materials(textures):
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary
    created = {}

    # 1) Textured PBR Materials
    for mname, (prefix, metallic, uv_tile) in TEXTURED_MATS.items():
        full_path = f"{MAT_PATH}/{mname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_path):
            unreal.EditorAssetLibrary.delete_asset(full_path)
        mat = asset_tools.create_asset(mname, MAT_PATH, unreal.Material, mat_factory)

        uv_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, 0)
        uv_node.set_editor_property("u_tiling", uv_tile)
        uv_node.set_editor_property("v_tiling", uv_tile)

        bc_tex = textures[f"{prefix}_BC"]
        bc_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -200)
        bc_node.texture = bc_tex
        mel.connect_material_expressions(uv_node, "", bc_node, "UVs")
        mel.connect_material_property(bc_node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

        m_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 20)
        m_node.set_editor_property("r", metallic)
        mel.connect_material_property(m_node, "", unreal.MaterialProperty.MP_METALLIC)

        r_tex = textures[f"{prefix}_R"]
        r_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 120)
        r_node.texture = r_tex
        r_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_expressions(uv_node, "", r_node, "UVs")
        mel.connect_material_property(r_node, "R", unreal.MaterialProperty.MP_ROUGHNESS)

        n_tex = textures[f"{prefix}_N"]
        n_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 340)
        n_node.texture = n_tex
        n_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv_node, "", n_node, "UVs")
        mel.connect_material_property(n_node, "RGB", unreal.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(full_path, only_if_is_dirty=False)
        created[mname] = mat

    # 2) Solid / Emissive Accent Materials
    for mname, (hex_col, metallic, roughness, emission) in SOLID_MATS.items():
        full_path = f"{MAT_PATH}/{mname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_path):
            unreal.EditorAssetLibrary.delete_asset(full_path)
        mat = asset_tools.create_asset(mname, MAT_PATH, unreal.Material, mat_factory)
        col = hex_to_linear(hex_col)

        c_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -380, -100)
        c_node.set_editor_property("constant", col)
        mel.connect_material_property(c_node, "", unreal.MaterialProperty.MP_BASE_COLOR)

        m_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 80)
        m_node.set_editor_property("r", metallic)
        mel.connect_material_property(m_node, "", unreal.MaterialProperty.MP_METALLIC)

        r_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 160)
        r_node.set_editor_property("r", roughness)
        mel.connect_material_property(r_node, "", unreal.MaterialProperty.MP_ROUGHNESS)

        if emission > 0.0:
            e_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, 260)
            e_str = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 300)
            e_str.set_editor_property("r", emission)
            mel.connect_material_expressions(c_node, "", e_mul, "A")
            mel.connect_material_expressions(e_str, "", e_mul, "B")
            mel.connect_material_property(e_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(full_path, only_if_is_dirty=False)
        created[mname] = mat

    print(f"[UE5 MAT OK] Built {len(created)} PBR materials")
    return created


def import_fbx_assets(materials):
    tasks = []
    for name in ASSETS:
        fbx_file = os.path.join(FBX_DIR, f"{name}.fbx")
        task = unreal.AssetImportTask()
        task.filename = fbx_file
        task.destination_path = DEST_PATH
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = True

        opts = unreal.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.static_mesh_import_data.combine_meshes = True
        opts.static_mesh_import_data.generate_lightmap_u_vs = True
        opts.static_mesh_import_data.auto_generate_collision = True
        task.options = opts
        tasks.append(task)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    loaded = {}
    for name in ASSETS:
        path = f"{DEST_PATH}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(path)
        if not mesh:
            raise RuntimeError(f"Failed to import {path}")

        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            if sname in materials:
                mesh.set_material(i, materials[sname])

        if name in ("SM_Dorm_Cellblock", "SM_ConcreteYardPad", "SM_Dorm_WoodPier"):
            body_setup = mesh.get_editor_property("body_setup")
            if body_setup:
                body_setup.set_editor_property(
                    "collision_trace_flag",
                    unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
                )

        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        loaded[name] = mesh
        print(f"[UE5 MESH OK] {name} ({len(slots)} mat slots)")
    return loaded


def spawn_mesh(mesh, label, loc, rot_yaw=0.0, scale=(1.0, 1.0, 1.0), folder="DormIsland"):
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=rot_yaw),
    )
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.set_actor_scale3d(unreal.Vector(*scale))
    actor.static_mesh_component.set_static_mesh(mesh)
    return actor


def spawn_point_light(label, loc, color_rgb, lumens, atten_radius, folder="DormIsland"):
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    lc = actor.point_light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_light_color(unreal.LinearColor(color_rgb[0], color_rgb[1], color_rgb[2], 1.0))
    lc.set_intensity(lumens)
    lc.set_attenuation_radius(atten_radius)
    return actor


def assemble_dorm_island(meshes):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")

    # 1) Remove old Dorm Island actors & tune overly bright SunLight / SkyLight if needed
    remove_prefixes = (
        "DormCabin_",
        "DormCampfire",
        "Campfire_Light",
        "Dorm_Cellblock",
        "Dorm_Yard",
        "Dorm_BurnBarrel",
        "Dorm_Cell",
        "Dorm_Scrap",
        "Dorm_Pier",
        "Dorm_Light_",
    )
    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(remove_prefixes):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
        elif lbl == "SunLight":
            dlc = a.get_component_by_class(unreal.DirectionalLightComponent)
            if dlc:
                cur = dlc.get_editor_property("intensity")
                print(f"[LIGHT] SunLight intensity was {cur:.2f} -> setting 4.2")
                if cur > 4.5:
                    dlc.set_intensity(4.2)
        elif lbl == "SkyLight":
            slc = a.get_component_by_class(unreal.SkyLightComponent)
            if slc:
                cur = slc.get_editor_property("intensity")
                print(f"[LIGHT] SkyLight intensity was {cur:.2f} -> setting 0.85")
                if cur > 1.0:
                    slc.set_intensity(0.85)
    print(f"[MAP] Removed {removed} old Dorm Island actors")

    toilet_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/Props/SM_Toilet_Chair")
    pier_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_FishingPier")
    if not toilet_mesh:
        raise RuntimeError("Missing /Game/Art/Props/SM_Toilet_Chair!")

    # 2) Concrete Yard & Cellblock Placement:
    #    - Bridge lands at NW: (7700, -14400)
    #    - Pier sits at NE:    (13850, -14900)
    #    - Cellblock sits on South (-Y) side facing North (+Y, yaw=+90 deg)
    #      so its front entrance looks straight out over the courtyard & Burn Barrel
    #      toward BOTH the Bridge (front-left) AND the Pier (front-right)!
    YARD_Z = 445.0
    YARD_X = 10150.0
    YARD_Y = -16650.0
    spawn_mesh(meshes["SM_ConcreteYardPad"], "Dorm_Yard_ConcretePad", (YARD_X, YARD_Y, YARD_Z), rot_yaw=0.0)

    CB_X = 10150.0
    CB_Y = -17200.0
    CB_Z = YARD_Z
    spawn_mesh(meshes["SM_Dorm_Cellblock"], "Dorm_Cellblock_Main", (CB_X, CB_Y, CB_Z), rot_yaw=90.0)

    # Local Cellblock meters (lx, ly, lz) -> World UU for yaw = +90 deg:
    # +X local -> +Y world; +Y local -> -X world
    def cb_world(lx_m, ly_m, lz_m=0.0):
        return (CB_X - ly_m * 100.0, CB_Y + lx_m * 100.0, CB_Z + lz_m * 100.0)

    # 3) Furnish all 8 spacious cells (4.0m wide x 3.8m deep — >1.2m gap between bed & toilet!)
    cell_x_starts = [-8.4 + i * 4.0 for i in range(4)]
    cell_num = 1
    for side in (-1, 1):
        for x0 in cell_x_starts:
            tag = f"Dorm_Cell{cell_num:02d}"

            # Realistic Metal Prison Bed along outer wall (-X half of cell)
            bed_loc = cb_world(x0 + 1.12, side * 4.66, 0.0)
            spawn_mesh(meshes["SM_PrisonBed"], f"{tag}_Bed", bed_loc, rot_yaw=90.0)

            # Removable Blue Toilet Chair (separate actor) + Galvanized Bucket directly underneath!
            toilet_loc = cb_world(x0 + 3.24, side * 4.62, 0.0)
            chair_yaw = 90.0 + (-135.0 if side == 1 else 135.0)
            spawn_mesh(toilet_mesh, f"{tag}_ToiletChair", toilet_loc, rot_yaw=chair_yaw)
            spawn_mesh(meshes["SM_ToiletBucket"], f"{tag}_ToiletBucket", toilet_loc, rot_yaw=chair_yaw)

            # Wall-mounted Toilet Paper Dispenser on the outer wall right beside the toilet chair
            tp_loc = cb_world(x0 + 2.66, side * 5.26, 0.0)
            tp_yaw = 0.0 if side == 1 else 180.0
            spawn_mesh(meshes["SM_WallTPDispenser"], f"{tag}_WallTP", tp_loc, rot_yaw=tp_yaw)

            # Weathered Sink + Tarnished Mirror on -X partition wall
            sink_loc = cb_world(x0 + 0.12, side * 2.75, 0.0)
            spawn_mesh(meshes["SM_PrisonSinkMirror"], f"{tag}_SinkMirror", sink_loc, rot_yaw=90.0)

            cell_num += 1

    # 4) Calibrated Warm Interior Corridor & Porch Lights (Lumens — no blinding blowout!)
    for i, lx in enumerate([-6.4, -2.4, 1.6, 5.6], start=1):
        spawn_point_light(
            f"Dorm_Light_Corridor_{i}",
            cb_world(lx, 0.0, 2.78),
            (1.0, 0.72, 0.44),
            lumens=320.0,
            atten_radius=750.0,
        )
    spawn_point_light(
        "Dorm_Light_Porch",
        cb_world(9.2, 0.0, 2.42),
        (1.0, 0.74, 0.46),
        lumens=420.0,
        atten_radius=850.0,
    )

    # 5) Burn Barrel (Teneke Atesi) + warm orange light in the center of the North front courtyard
    BARREL_LOC = (10150.0, -15750.0, YARD_Z)
    spawn_mesh(meshes["SM_BurnBarrel"], "Dorm_BurnBarrel_Main", BARREL_LOC, rot_yaw=25.0)
    spawn_point_light(
        "Dorm_Light_BurnBarrel",
        (BARREL_LOC[0], BARREL_LOC[1], YARD_Z + 140.0),
        (1.0, 0.48, 0.16),
        lumens=750.0,
        atten_radius=1200.0,
    )

    # 6) Scrap Piles scattered around the concrete yard (hurda sagda solda)
    scrap_placements = [
        ("SM_ScrapPile_A", "Dorm_Scrap_W1", (9220.0, -16200.0, YARD_Z), 30.0),
        ("SM_ScrapPile_B", "Dorm_Scrap_E1", (11080.0, -16200.0, YARD_Z), -25.0),
        ("SM_ScrapPile_A", "Dorm_Scrap_SW", (9200.0, -17600.0, YARD_Z), 115.0),
        ("SM_ScrapPile_B", "Dorm_Scrap_SE", (11080.0, -17600.0, YARD_Z), -140.0),
        ("SM_ScrapPile_A", "Dorm_Scrap_NW", (9350.0, -15380.0, YARD_Z), 65.0),
        ("SM_ScrapPile_B", "Dorm_Scrap_NE", (10950.0, -15380.0, YARD_Z), -70.0),
    ]
    for mkey, lbl, loc, yaw in scrap_placements:
        spawn_mesh(meshes[mkey], lbl, loc, rot_yaw=yaw)

    # 7) Weathered Wooden Night Boat Pier (Tahta Iskele) on the NE shore!
    spawn_mesh(meshes["SM_Dorm_WoodPier"], "Dorm_Pier_NightBoats", (13950.0, -14900.0, 155.0), rot_yaw=0.0)
    spawn_mesh(meshes["SM_BurnBarrel"], "Dorm_Pier_BurnBarrel", (13580.0, -14760.0, 155.0), rot_yaw=-40.0)
    spawn_point_light(
        "Dorm_Light_Pier",
        (13580.0, -14760.0, 295.0),
        (1.0, 0.52, 0.18),
        lumens=650.0,
        atten_radius=1100.0,
    )
    spawn_mesh(meshes["SM_ScrapPile_A"], "Dorm_Pier_Scrap", (13320.0, -15180.0, 145.0), rot_yaw=15.0)

    unreal.EditorLevelLibrary.save_current_level()
    print("[MAP] Saved /Game/Maps/Main/Map_Island_Main successfully!")


if __name__ == "__main__":
    print("=== UE5 Detailed Dorm Island Import & Assembly START ===")
    texs = import_textures()
    mats = build_materials(texs)
    meshes = import_fbx_assets(mats)
    assemble_dorm_island(meshes)
    print("=== UE5 Detailed Dorm Island Import & Assembly DONE ===")
