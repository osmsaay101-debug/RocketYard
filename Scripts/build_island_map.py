"""Clean-slate UE5 Editor Python script: green sandy islands, random trees on green, underground mine, anchored bridge, 5 dorm cabins + 1 campfire."""
import json
import math
import os
import random
import unreal


def get_project_dir() -> str:
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())


def to_world(nx: float, ny: float) -> tuple[float, float]:
    return ((nx - 35.0) * 576.0, (ny - 50.0) * 576.0)


def point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def signed_dist_poly(x: float, y: float, poly: list[tuple[float, float]]) -> float:
    min_d2 = 1e18
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        vx, vy = bx - ax, by - ay
        wx, wy = x - ax, y - ay
        len2 = vx * vx + vy * vy
        t = max(0.0, min(1.0, (wx * vx + wy * vy) / (len2 + 1e-9)))
        px, py = ax + t * vx, ay + t * vy
        d2 = (x - px) ** 2 + (y - py) ** 2
        if d2 < min_d2:
            min_d2 = d2
    d = math.sqrt(min_d2)
    return d if point_in_poly(x, y, poly) else -d


def eval_grass_height(wx: float, wy: float, poly: list[tuple[float, float]], mine_pos: tuple[float, float] | None = None, hill_scale: float = 1.0) -> float:
    d = signed_dist_poly(wx, wy, poly)
    t = max(0.0, min(1.0, (d + 150.0) / 1400.0))
    smooth_t = t * t * (3.0 - 2.0 * t)
    hills = (
        380.0 * math.sin(wx * 0.00035 + 0.5) * math.cos(wy * 0.00035 - 0.3)
        + 190.0 * math.sin(wx * 0.00085 - wy * 0.00072)
        + 95.0 * math.cos(wx * 0.0017 + wy * 0.0014)
    ) * hill_scale
    z = 115.0 + smooth_t * (320.0 + hills * smooth_t)
    if mine_pos is not None:
        md = math.hypot(wx - mine_pos[0], wy - mine_pos[1])
        if md < 1150.0:
            mt = 1.0 - (md / 1150.0)
            pit = mt * mt * (3.0 - 2.0 * mt)
            z -= pit * 460.0
    return z


def find_interior_center(poly: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    best_d = -1e18
    best_pt = (sum(xs) / len(xs), sum(ys) / len(ys))
    for iy in range(25):
        wy = min_y + (max_y - min_y) * (iy / 24.0)
        for ix in range(25):
            wx = min_x + (max_x - min_x) * (ix / 24.0)
            d = signed_dist_poly(wx, wy, poly)
            if d > best_d:
                best_d = d
                best_pt = (wx, wy)
    return best_pt


def find_anchored_bridge(main_poly: list[tuple[float, float]], dorm_poly: list[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float]]:
    best_d2 = 1e18
    p_m = main_poly[0]
    p_d = dorm_poly[0]
    for a in main_poly:
        for b in dorm_poly:
            d2 = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
            if d2 < best_d2:
                best_d2 = d2
                p_m = a
                p_d = b

    dx, dy = p_d[0] - p_m[0], p_d[1] - p_m[1]
    length = math.hypot(dx, dy) + 1e-9
    ux, uy = dx / length, dy / length

    # March inward into both islands so both bridge ends sit firmly on solid green terrain
    anchor_m = p_m
    for step in range(1, 25):
        cand = (p_m[0] - ux * (step * 120.0), p_m[1] - uy * (step * 120.0))
        if signed_dist_poly(cand[0], cand[1], main_poly) >= 950.0:
            anchor_m = cand
            break

    anchor_d = p_d
    for step in range(1, 25):
        cand = (p_d[0] + ux * (step * 120.0), p_d[1] + uy * (step * 120.0))
        if signed_dist_poly(cand[0], cand[1], dorm_poly) >= 750.0:
            anchor_d = cand
            break

    return anchor_m, anchor_d


def import_textures(tex_dir: str, dest_path: str) -> dict[str, unreal.Texture2D]:
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    imported: dict[str, unreal.Texture2D] = {}
    tasks = []

    for fname in sorted(os.listdir(tex_dir)):
        if not fname.lower().endswith(".png"):
            continue
        asset_name = os.path.splitext(fname)[0]
        task = unreal.AssetImportTask()
        task.filename = os.path.join(tex_dir, fname)
        task.destination_path = dest_path
        task.destination_name = asset_name
        task.automated = True
        task.save = True
        task.replace_existing = True
        tasks.append((asset_name, task))

    if tasks:
        asset_tools.import_asset_tasks([t for _, t in tasks])
        for asset_name, _ in tasks:
            full = f"{dest_path}/{asset_name}"
            tex = unreal.EditorAssetLibrary.load_asset(full)
            if isinstance(tex, unreal.Texture2D):
                if asset_name.endswith("_Normal"):
                    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                    tex.set_editor_property("srgb", False)
                    unreal.EditorAssetLibrary.save_asset(full)
                imported[asset_name] = tex
    return imported


def import_obj_meshes(obj_dir: str, dest_path: str) -> dict[str, unreal.StaticMesh]:
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    imported: dict[str, unreal.StaticMesh] = {}
    tasks = []

    for fname in sorted(os.listdir(obj_dir)):
        if not fname.lower().endswith(".obj"):
            continue
        asset_name = os.path.splitext(fname)[0]
        task = unreal.AssetImportTask()
        task.filename = os.path.join(obj_dir, fname)
        task.destination_path = dest_path
        task.destination_name = asset_name
        task.automated = True
        task.save = True
        task.replace_existing = True

        options = unreal.FbxImportUI()
        options.import_mesh = True
        options.import_textures = False
        options.import_materials = False
        options.static_mesh_import_data.combine_meshes = True
        options.static_mesh_import_data.auto_generate_collision = True
        task.options = options
        tasks.append((asset_name, task))

    if tasks:
        asset_tools.import_asset_tasks([t for _, t in tasks])
        for asset_name, _ in tasks:
            mesh = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/{asset_name}")
            if isinstance(mesh, unreal.StaticMesh):
                imported[asset_name] = mesh
    return imported


def create_textured_material(mat_name: str, folder: str, tex: unreal.Texture2D, normal_tex: unreal.Texture2D | None = None, tiling: float = 1.0, roughness: float = 0.85, emissive_boost: float = 0.0) -> unreal.Material:
    full_path = f"{folder}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        unreal.EditorAssetLibrary.delete_asset(full_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset(mat_name, folder, unreal.Material, unreal.MaterialFactoryNew())

    tex_coord = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -600, 0)
    tex_coord.set_editor_property("u_tiling", tiling)
    tex_coord.set_editor_property("v_tiling", tiling)

    tex_sample = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -320, -60)
    tex_sample.set_editor_property("texture", tex)
    unreal.MaterialEditingLibrary.connect_material_expressions(tex_coord, "", tex_sample, "UVs")
    unreal.MaterialEditingLibrary.connect_material_property(tex_sample, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if emissive_boost > 0.0:
        unreal.MaterialEditingLibrary.connect_material_property(tex_sample, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    if normal_tex:
        nrm_sample = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -320, 200)
        nrm_sample.set_editor_property("texture", normal_tex)
        nrm_sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        unreal.MaterialEditingLibrary.connect_material_expressions(tex_coord, "", nrm_sample, "UVs")
        unreal.MaterialEditingLibrary.connect_material_property(nrm_sample, "RGB", unreal.MaterialProperty.MP_NORMAL)

    rough_node = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 420)
    rough_node.set_editor_property("r", roughness)
    unreal.MaterialEditingLibrary.connect_material_property(rough_node, "", unreal.MaterialProperty.MP_ROUGHNESS)

    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def create_solid_material(mat_name: str, folder: str, color: tuple[float, float, float], roughness: float = 0.85, emissive: bool = False) -> unreal.Material:
    full_path = f"{folder}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        existing = unreal.EditorAssetLibrary.load_asset(full_path)
        if isinstance(existing, unreal.Material):
            return existing

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset(mat_name, folder, unreal.Material, unreal.MaterialFactoryNew())

    color_node = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color_node.set_editor_property("constant", unreal.LinearColor(color[0], color[1], color[2], 1.0))
    unreal.MaterialEditingLibrary.connect_material_property(color_node, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if emissive:
        unreal.MaterialEditingLibrary.connect_material_property(color_node, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    rough_node = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 160)
    rough_node.set_editor_property("r", roughness)
    unreal.MaterialEditingLibrary.connect_material_property(rough_node, "", unreal.MaterialProperty.MP_ROUGHNESS)

    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def spawn_mesh_actor(name: str, mesh: unreal.StaticMesh, mats_list: list[unreal.Material], loc: tuple[float, float, float], rot: tuple[float, float, float] = (0.0, 0.0, 0.0), scale: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> unreal.StaticMeshActor:
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(rot[0], rot[1], rot[2]),
    )
    actor.set_actor_label(name)
    actor.set_actor_scale3d(unreal.Vector(scale[0], scale[1], scale[2]))
    smc = actor.static_mesh_component
    smc.set_static_mesh(mesh)
    for idx, mat in enumerate(mats_list):
        if mat:
            smc.set_material(idx, mat)
    return actor


def build_map() -> None:
    proj_dir = get_project_dir()
    layout_path = os.path.join(proj_dir, "Scripts", "island_layout.json")
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

    main_poly = [to_world(x, y) for x, y in layout["main"]]
    dorm_poly = [to_world(x, y) for x, y in layout["dorm"]]
    mine_pos = to_world(*layout["pins"]["mine"])

    textures = import_textures(os.path.join(proj_dir, "Content", "Art", "Textures"), "/Game/Art/Textures")
    meshes = import_obj_meshes(os.path.join(proj_dir, "Content", "Art", "LowPoly"), "/Game/Art/LowPoly")

    mat_folder = "/Game/Art/Materials"
    mats = {
        "grass": create_textured_material("M_Grass_Tex", mat_folder, textures["T_Grass_Stylized"], textures.get("T_Grass_Normal"), tiling=3.0, roughness=0.86),
        "sand": create_textured_material("M_Sand_Tex", mat_folder, textures["T_Sand_Stylized"], textures.get("T_Sand_Normal"), tiling=3.0, roughness=0.85),
        "ocean": create_textured_material("M_Ocean_Tex", mat_folder, textures["T_Ocean_Stylized"], textures.get("T_Ocean_Normal"), tiling=240.0, roughness=0.14),
        "wood": create_textured_material("M_Wood_Tex", mat_folder, textures["T_Wood_Planks"], None, tiling=1.5, roughness=0.76),
        "rock": create_textured_material("M_Rock_Tex", mat_folder, textures["T_Rock_Detailed"], textures.get("T_Rock_Normal"), tiling=2.0, roughness=0.84),
        "bark": create_textured_material("M_Bark_Tex", mat_folder, textures["T_TreeBark_Detailed"], textures.get("T_Bark_Normal"), tiling=2.5, roughness=0.88),
        "foliage": create_textured_material("M_Foliage_Tex", mat_folder, textures["T_Foliage_Detailed"], textures.get("T_Foliage_Normal"), tiling=2.0, roughness=0.78),
        "ore": create_textured_material("M_Ore_Tex", mat_folder, textures["T_OreCrystal"], None, tiling=1.0, roughness=0.22, emissive_boost=1.0),
        "fire": create_solid_material("M_Fire", mat_folder, (1.0, 0.45, 0.08), roughness=0.4, emissive=True),
    }

    # Create fresh level or clear all actors if already loaded
    level_path = "/Game/Maps/Main/Map_Island_Main"
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not level_sys.new_level(level_path):
        level_sys.load_level(level_path)
        for old_actor in unreal.EditorLevelLibrary.get_all_level_actors():
            if old_actor:
                old_actor.destroy_actor()

    # Warm Schedule 1 / How to Fish Lighting
    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(-42, -35, 0))
    sun.set_actor_label("SunLight")
    sun.light_component.set_intensity(6.5)
    sun.light_component.set_light_color(unreal.LinearColor(1.0, 0.95, 0.86, 1.0))

    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000)).set_actor_label("SkyLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 200)).set_actor_label("HeightFog")

    ppv = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 500))
    ppv.set_actor_label("Schedule1_PostProcess")
    ppv.set_editor_property("unbound", True)

    # Ocean Plane at Z = 65
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane_mesh:
        spawn_mesh_actor("Ocean_Water", plane_mesh, [mats["ocean"]], (0, 0, 65), (0, 0, 0), (4500, 4500, 1))

    # Green Main Island & Mini Dormitory Island with Sandy Shores
    for mesh_key, mat_key in [
        ("SM_MainIsland_Beach", "sand"),
        ("SM_MainIsland_Grass", "grass"),
        ("SM_DormIsland_Beach", "sand"),
        ("SM_DormIsland_Grass", "grass"),
    ]:
        if mesh_key in meshes:
            spawn_mesh_actor(mesh_key, meshes[mesh_key], [mats[mat_key]], (0, 0, 0))

    # Bridge mathematically anchored into BOTH islands
    p_main, p_dorm = find_anchored_bridge(main_poly, dorm_poly)
    b_mid_x = (p_main[0] + p_dorm[0]) * 0.5
    b_mid_y = (p_main[1] + p_dorm[1]) * 0.5
    b_len = math.hypot(p_dorm[0] - p_main[0], p_dorm[1] - p_main[1])
    b_yaw = math.degrees(math.atan2(p_dorm[1] - p_main[1], p_dorm[0] - p_main[0]))
    z_main = eval_grass_height(p_main[0], p_main[1], main_poly, mine_pos, 1.0)
    z_dorm = eval_grass_height(p_dorm[0], p_dorm[1], dorm_poly, None, 0.35)
    b_z = min(z_main, z_dorm) - 8.0

    if "SM_WoodenBridge" in meshes:
        spawn_mesh_actor("IslandBridge", meshes["SM_WoodenBridge"], [mats["wood"], mats["bark"]], (b_mid_x, b_mid_y, b_z), (0, 0, b_yaw), (b_len / 5500.0, 1.0, 1.0))

    # Underground Mine Descent carved at mine_pos
    mx, my = mine_pos
    if "SM_MineCaveEntrance" in meshes:
        spawn_mesh_actor("MineCave_Underground", meshes["SM_MineCaveEntrance"], [mats["rock"], mats["wood"]], (mx, my, 120), (0, 0, 25))
        for lx, ly, lz, name in [
            (mx - 80, my - 30, 180, "MineLantern_1"),
            (mx - 360, my - 120, 40, "MineLantern_2"),
            (mx - 650, my - 220, -40, "MineLantern_3"),
        ]:
            ml = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PointLight, unreal.Vector(lx, ly, lz))
            ml.set_actor_label(name)
            ml.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.72, 0.30, 1.0))
            ml.point_light_component.set_intensity(16000.0)

    if "SM_MineRock" in meshes:
        for i in range(6):
            rx_m = mx - 180.0 - i * 120.0
            ry_m = my - 60.0 + ((i % 2) * 140.0 - 70.0)
            rz_m = -10.0 - i * 20.0
            spawn_mesh_actor(f"MineVein_{i+1}", meshes["SM_MineRock"], [mats["rock"], mats["ore"]], (rx_m, ry_m, rz_m), (0, 0, (i * 53) % 360), (0.85, 0.85, 0.85))

    if "SM_CliffRock" in meshes:
        for i in range(6):
            ang = 0.6 + i * 0.9
            rad = 950.0 + (i % 2) * 260.0
            rx_c = mx + rad * math.cos(ang)
            ry_c = my + rad * math.sin(ang)
            rz_c = eval_grass_height(rx_c, ry_c, main_poly, mine_pos) - 90.0
            spawn_mesh_actor(f"MineCliff_{i+1}", meshes["SM_CliffRock"], [mats["rock"]], (rx_c, ry_c, rz_c), (0, 0, (i * 61) % 360), (0.95, 0.95, 0.95))

    # Random Detailed Trees placed STRICTLY on Main Island's Green Grass (55 trees)
    xs = [p[0] for p in main_poly]
    ys = [p[1] for p in main_poly]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    rng = random.Random(42)
    placed_trees: list[tuple[float, float]] = []
    attempts = 0
    while len(placed_trees) < 55 and attempts < 4000:
        attempts += 1
        wx = rng.uniform(min_x, max_x)
        wy = rng.uniform(min_y, max_y)
        if signed_dist_poly(wx, wy, main_poly) < 1050.0:
            continue
        if math.hypot(wx - mx, wy - my) < 1550.0:
            continue
        if math.hypot(wx - p_main[0], wy - p_main[1]) < 950.0:
            continue
        if any(math.hypot(wx - tx, wy - ty) < 680.0 for tx, ty in placed_trees):
            continue

        placed_trees.append((wx, wy))
        gz = eval_grass_height(wx, wy, main_poly, mine_pos) - 18.0
        use_oak = rng.random() < 0.55
        mesh_to_use = meshes.get("SM_OakTree") if use_oak else meshes.get("SM_PineTree")
        if mesh_to_use:
            sc = rng.uniform(0.85, 1.32)
            yaw = rng.uniform(0.0, 360.0)
            idx = len(placed_trees)
            spawn_mesh_actor(
                f"{'OakTree' if use_oak else 'PineTree'}_{idx}",
                mesh_to_use,
                [mats["bark"], mats["foliage"]],
                (wx, wy, gz),
                (0, 0, yaw),
                (sc, sc, sc),
            )

    # Mini Dormitory Island: EXACTLY 5 Cabins + 1 Campfire at interior center
    dcx, dcy = find_interior_center(dorm_poly)
    cf_z = eval_grass_height(dcx, dcy, dorm_poly, None, 0.35) - 6.0
    if "SM_Campfire" in meshes:
        spawn_mesh_actor("DormCampfire", meshes["SM_Campfire"], [mats["rock"], mats["wood"], mats["fire"]], (dcx, dcy, cf_z))
    fire_light = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PointLight, unreal.Vector(dcx, dcy, cf_z + 180.0))
    fire_light.set_actor_label("Campfire_Light")
    fire_light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.55, 0.15, 1.0))
    fire_light.point_light_component.set_intensity(22000.0)

    if "SM_WoodenCabin" in meshes:
        for i in range(5):
            ang = 2.0 * math.pi * i / 5.0
            cx = dcx + 1250.0 * math.cos(ang)
            cy = dcy + 1250.0 * math.sin(ang)
            # Ensure cabin stays comfortably inside green area
            for r_try in (1250.0, 1050.0, 880.0):
                tx = dcx + r_try * math.cos(ang)
                ty = dcy + r_try * math.sin(ang)
                if signed_dist_poly(tx, ty, dorm_poly) >= 350.0:
                    cx, cy = tx, ty
                    break
            cz = eval_grass_height(cx, cy, dorm_poly, None, 0.35) - 12.0
            spawn_mesh_actor(f"DormCabin_{i+1}", meshes["SM_WoodenCabin"], [mats["wood"], mats["bark"]], (cx, cy, cz), (0, 0, math.degrees(ang) + 180.0))

    # Numerical Bounds Verification
    if "SM_MainIsland_Grass" in meshes:
        b = meshes["SM_MainIsland_Grass"].get_bounding_box()
        unreal.log(f"VERIFY: MainGrass Min=({b.min.x:.0f},{b.min.y:.0f},{b.min.z:.0f}) Max=({b.max.x:.0f},{b.max.y:.0f},{b.max.z:.0f}) Mine=({mx:.0f},{my:.0f})")
    if "SM_DormIsland_Grass" in meshes:
        b = meshes["SM_DormIsland_Grass"].get_bounding_box()
        unreal.log(f"VERIFY: DormGrass Min=({b.min.x:.0f},{b.min.y:.0f},{b.min.z:.0f}) Max=({b.max.x:.0f},{b.max.y:.0f},{b.max.z:.0f}) Campfire=({dcx:.0f},{dcy:.0f}) Bridge=({b_mid_x:.0f},{b_mid_y:.0f})")

    # PlayerStart on Main Island green plateau facing the bridge
    mcx, mcy = find_interior_center(main_poly)
    pz = eval_grass_height(mcx, mcy, main_poly, mine_pos) + 120.0
    look_yaw = math.degrees(math.atan2(p_main[1] - mcy, p_main[0] - mcx))
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(mcx, mcy, pz), unreal.Rotator(0, look_yaw, 0)).set_actor_label("PlayerStart_Main")

    level_sys.save_current_level()
    unreal.log("ROCKETYARD: Clean Map_Island_Main built and saved!")


if __name__ == "__main__":
    build_map()
