"""
Rocket Yard - High-Craft Coastal Nature Importer & Composer for Dorm Island
1. Imports 15 1024px hand-painted stylized nature PBR textures into /Game/Art/DormIsland/Textures/
2. Builds 5 full PBR UE5 Materials (M_Nature_CliffRock, M_Nature_Bark, M_Nature_PalmTrunk, M_Nature_Foliage, M_Nature_PalmFrond)
3. Imports all 6 sculpted nature FBXs into /Game/Art/DormIsland/ and assigns their PBR materials
4. Replaces all old grey Dorm_Nature_* placeholders in Map_Island_Main.umap with artfully composed
   coastal rock formations, leaning palms, gnarled trees, stone clusters & lush scrub bushes!
"""

import os
import random
import unreal

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
FBX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")
TEX_DIR = os.path.join(FBX_DIR, "Textures")
DEST_PATH = "/Game/Art/DormIsland"
TEX_PATH = "/Game/Art/DormIsland/Textures"
MAT_PATH = "/Game/Art/DormIsland/Materials"

NAT_ASSETS = [
    "SM_Dorm_CliffRock_A",
    "SM_Dorm_CliffRock_B",
    "SM_Dorm_StoneCluster",
    "SM_Dorm_PalmTree",
    "SM_Dorm_CoastalTree",
    "SM_Dorm_CoastalBush",
]

NAT_MATS = {
    "M_Nature_CliffRock": ("T_Nature_CliffRock", 0.02, 0.75),
    "M_Nature_Bark":      ("T_Nature_Bark",      0.00, 1.00),
    "M_Nature_PalmTrunk": ("T_Nature_PalmTrunk", 0.00, 1.00),
    "M_Nature_Foliage":   ("T_Nature_Foliage",   0.00, 1.15),
    "M_Nature_PalmFrond": ("T_Nature_PalmFrond", 0.00, 1.00),
}


def import_nature_textures():
    pngs = sorted(f for f in os.listdir(TEX_DIR) if f.startswith("T_Nature_") and f.lower().endswith(".png"))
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
            raise RuntimeError(f"Failed to import {full_asset}")
        if tname.endswith("_N"):
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif tname.endswith("_R"):
            tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_asset(full_asset, only_if_is_dirty=False)
        loaded[tname] = tex
    print(f"[NAT TEX OK] Imported {len(loaded)} nature PBR textures")
    return loaded


def build_nature_materials(textures):
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat_factory = unreal.MaterialFactoryNew()
    mel = unreal.MaterialEditingLibrary
    created = {}

    for mname, (prefix, metallic, uv_tile) in NAT_MATS.items():
        full_path = f"{MAT_PATH}/{mname}"
        if unreal.EditorAssetLibrary.does_asset_exist(full_path):
            unreal.EditorAssetLibrary.delete_asset(full_path)
        mat = asset_tools.create_asset(mname, MAT_PATH, unreal.Material, mat_factory)

        uv_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, 0)
        uv_node.set_editor_property("u_tiling", uv_tile)
        uv_node.set_editor_property("v_tiling", uv_tile)

        bc_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -200)
        bc_node.texture = textures[f"{prefix}_BC"]
        mel.connect_material_expressions(uv_node, "", bc_node, "UVs")
        mel.connect_material_property(bc_node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

        m_node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -380, 20)
        m_node.set_editor_property("r", metallic)
        mel.connect_material_property(m_node, "", unreal.MaterialProperty.MP_METALLIC)

        r_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 120)
        r_node.texture = textures[f"{prefix}_R"]
        r_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_expressions(uv_node, "", r_node, "UVs")
        mel.connect_material_property(r_node, "R", unreal.MaterialProperty.MP_ROUGHNESS)

        n_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 340)
        n_node.texture = textures[f"{prefix}_N"]
        n_node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv_node, "", n_node, "UVs")
        mel.connect_material_property(n_node, "RGB", unreal.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(full_path, only_if_is_dirty=False)
        created[mname] = mat

    print(f"[NAT MAT OK] Built {len(created)} textured nature PBR materials")
    return created


def import_nature_meshes(materials):
    tasks = []
    for name in NAT_ASSETS:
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
    for name in NAT_ASSETS:
        path = f"{DEST_PATH}/{name}"
        mesh = unreal.EditorAssetLibrary.load_asset(path)
        if not mesh:
            raise RuntimeError(f"Failed to import {path}")
        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.material_slot_name)
            if sname in materials:
                mesh.set_material(i, materials[sname])
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
        loaded[name] = mesh
        print(f"[NAT MESH OK] {name} ({len(slots)} mat slots)")
    return loaded


def trace_ground_z(world, x, y, fallback_z=220.0):
    hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(x, y, 2000.0),
        unreal.Vector(x, y, -500.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        [],
        unreal.DrawDebugTrace.NONE,
        True,
    )
    if hit:
        try:
            return hit.impact_point.z
        except Exception:
            pass
    return fallback_z


def spawn_prop(mesh, label, loc, yaw, scale_xyz, folder="DormIsland/Nature"):
    a = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
    )
    a.set_actor_label(label)
    a.set_folder_path(folder)
    a.set_actor_scale3d(unreal.Vector(*scale_xyz))
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def compose_dorm_nature(meshes):
    unreal.EditorLevelLibrary.load_level("/Game/Maps/Main/Map_Island_Main")
    world = unreal.EditorLevelLibrary.get_editor_world()

    removed = 0
    for a in list(unreal.EditorLevelLibrary.get_all_level_actors()):
        if a.get_actor_label().startswith("Dorm_Nature_"):
            unreal.EditorLevelLibrary.destroy_actor(a)
            removed += 1
    print(f"[NATURE] Removed {removed} old grey placeholder nature actors")

    rng = random.Random(2027)
    cliff_a = meshes["SM_Dorm_CliffRock_A"]
    cliff_b = meshes["SM_Dorm_CliffRock_B"]
    stones = meshes["SM_Dorm_StoneCluster"]
    palm = meshes["SM_Dorm_PalmTree"]
    tree = meshes["SM_Dorm_CoastalTree"]
    bush = meshes["SM_Dorm_CoastalBush"]

    # 1) Dramatic Coastal Cliff Formations along West (strait), North & South shorelines
    cliffs = [
        (8150, -15350, 1.35, True), (8120, -16350, 1.50, False), (8180, -17350, 1.45, True),
        (8380, -18350, 1.55, False), (8850, -19050, 1.40, True),
        (9850, -19200, 1.55, False), (11050, -19250, 1.65, True), (12300, -19180, 1.50, False),
        (13500, -19000, 1.40, True), (14500, -18450, 1.25, False),
        (8650, -13520, 1.30, False), (9900, -13480, 1.50, True), (11200, -13480, 1.55, False),
        (12500, -13520, 1.45, True), (13850, -13650, 1.30, False), (14950, -13880, 1.15, True),
    ]
    for i, (cx, cy, sc, use_a) in enumerate(cliffs, start=1):
        gz = trace_ground_z(world, float(cx), float(cy), fallback_z=120.0)
        s = sc * rng.uniform(0.92, 1.12)
        spawn_prop(cliff_a if use_a else cliff_b, f"Dorm_Nature_Cliff_{i:02d}", (cx, cy, gz - 75.0), rng.uniform(0, 360), (s, s, s * rng.uniform(0.88, 1.15)))

    # 2) Natural Beach & Hillside Stone Clusters
    stone_spots = [
        (14100, -14220, 1.15), (14750, -14100, 1.00), (15300, -14280, 1.25),
        (14250, -15880, 1.10), (14900, -16300, 1.30), (15400, -16700, 1.15),
        (14150, -17300, 1.35), (14750, -17750, 1.20), (13800, -18050, 1.05),
        (9050, -15250, 0.95), (9050, -17900, 1.10), (10450, -13850, 1.00),
        (12200, -13850, 1.15), (11850, -18800, 1.05), (13200, -18750, 1.15),
    ]
    for i, (sx, sy, sc) in enumerate(stone_spots, start=1):
        gz = trace_ground_z(world, float(sx), float(sy), fallback_z=220.0)
        s = sc * rng.uniform(0.88, 1.18)
        spawn_prop(stones, f"Dorm_Nature_Stone_{i:02d}", (sx, sy, gz - 18.0), rng.uniform(0, 360), (s, s, s))

    # 3) Leaning Tropical Palm Trees along the Golden Sandy East Pier Cove (angled toward ocean!)
    palm_spots = [
        (14450, -14320, 1.10, 25.0), (15050, -14350, 0.95, 10.0), (14780, -15650, 1.15, -15.0),
        (15280, -15980, 1.02, 18.0), (14520, -16680, 1.18, -28.0), (15080, -17180, 0.98, 12.0),
        (14220, -17780, 1.12, -35.0), (13950, -14020, 0.92, 42.0),
    ]
    for i, (px, py, sc, yaw) in enumerate(palm_spots, start=1):
        gz = trace_ground_z(world, float(px), float(py), fallback_z=190.0)
        s = sc * rng.uniform(0.92, 1.10)
        spawn_prop(palm, f"Dorm_Nature_Palm_{i:02d}", (px, py, gz - 15.0), yaw, (s, s, s))

    # 4) Gnarled Coastal Oak Trees on Grassy Outer Slopes & Compound Corners
    tree_spots = [
        (9480, -13820, 1.05), (10680, -13780, 1.15), (12080, -13800, 1.08),
        (13220, -13850, 0.98), (9280, -18820, 1.12), (10580, -18850, 1.18),
        (11980, -18850, 1.05), (13180, -18780, 1.08),
        (9420, -16050, 1.02), (9380, -17480, 1.12), (9850, -14620, 0.95),
    ]
    for i, (tx, ty, sc) in enumerate(tree_spots, start=1):
        gz = trace_ground_z(world, float(tx), float(ty), fallback_z=430.0)
        s = sc * rng.uniform(0.92, 1.12)
        spawn_prop(tree, f"Dorm_Nature_Tree_{i:02d}", (tx, ty, gz - 18.0), rng.uniform(0, 360), (s, s, s))

    # 5) Lush Coastal Scrub Bushes tucked naturally around rocks, tree roots & the Secret Torn Fence Hole!
    bush_spots = [
        # Framing the Secret Torn Fence Hole (13550, -15127) so it looks hidden & organic!
        (13720, -14820, 1.15), (13750, -15420, 1.25), (13400, -14750, 0.95),
        # Around palm roots & East beach stones
        (14400, -14420, 1.10), (14850, -15750, 1.20), (14480, -16780, 1.15),
        (15150, -16100, 1.00), (14250, -17650, 1.20), (13950, -16150, 1.05),
        # Around compound outer trees & fence corners
        (9550, -13920, 1.10), (10750, -13880, 1.15), (12150, -13900, 1.05),
        (9350, -18720, 1.15), (10650, -18750, 1.10), (12050, -18750, 1.20),
        (9480, -16180, 1.05), (9450, -17380, 1.15), (9920, -14720, 1.00),
    ]
    for i, (bx, by, sc) in enumerate(bush_spots, start=1):
        gz = trace_ground_z(world, float(bx), float(by), fallback_z=300.0)
        s = sc * rng.uniform(0.88, 1.18)
        spawn_prop(bush, f"Dorm_Nature_Bush_{i:02d}", (bx, by, gz - 12.0), rng.uniform(0, 360), (s, s, s))

    unreal.EditorLevelLibrary.save_current_level()
    print("[MAP] Saved /Game/Maps/Main/Map_Island_Main with 68 high-craft textured coastal nature actors!")


if __name__ == "__main__":
    print("=== Importing & Composing High-Craft Dorm Island Nature START ===")
    texs = import_nature_textures()
    mats = build_nature_materials(texs)
    meshes = import_nature_meshes(mats)
    compose_dorm_nature(meshes)
    print("=== Importing & Composing High-Craft Dorm Island Nature DONE ===")
