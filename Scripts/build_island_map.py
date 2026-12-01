"""UE5 Editor Python script: Schedule 1 / How to Fish detailed smooth islands, normal maps, Oak/Pine/Palm forest & mine cave."""
import json
import math
import os
import unreal


def get_project_dir() -> str:
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())


def to_world(nx: float, ny: float) -> tuple[float, float]:
    return ((nx - 35.0) * 576.0, (ny - 50.0) * 576.0)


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


def spawn_cpp_actor(label: str, class_path: str, loc: tuple[float, float, float], rot: tuple[float, float, float] = (0.0, 0.0, 0.0)):
    cls = unreal.load_class(None, class_path)
    if not cls:
        unreal.log_warning(f"Class not found: {class_path}")
        return None
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        cls,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(rot[0], rot[1], rot[2]),
    )
    if actor:
        actor.set_actor_label(label)
    return actor


def build_map() -> None:
    proj_dir = get_project_dir()
    layout_path = os.path.join(proj_dir, "Scripts", "island_layout.json")
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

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
        "detector": create_solid_material("M_Detector", mat_folder, (0.22, 0.26, 0.32), roughness=0.5),
        "guardship": create_solid_material("M_GuardShip", mat_folder, (0.18, 0.22, 0.28)),
        "nightboat": create_solid_material("M_NightBoat", mat_folder, (0.45, 0.22, 0.12)),
    }

    level_path = "/Game/Maps/Main/Map_Island_Main"
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.new_level(level_path)

    # Warm Schedule 1 / How to Fish Atmosphere & Lighting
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

    # Surrounding Ocean at Z = 65
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane_mesh:
        spawn_mesh_actor("Ocean_Water", plane_mesh, [mats["ocean"]], (0, 0, 65), (0, 0, 0), (4500, 4500, 1))

    # Smooth SDF-Sculpted Main & Dorm Islands (Beach + Grass)
    for mesh_key, mat_key in [
        ("SM_MainIsland_Beach", "sand"),
        ("SM_MainIsland_Grass", "grass"),
        ("SM_DormIsland_Beach", "sand"),
        ("SM_DormIsland_Grass", "grass"),
    ]:
        if mesh_key in meshes:
            spawn_mesh_actor(mesh_key, meshes[mesh_key], [mats[mat_key]], (0, 0, 0))

    # Grounded Bridge + Detector Gate
    b0 = to_world(*layout["bridge"][0])
    b1 = to_world(*layout["bridge"][1])
    b_mid_x = (b0[0] + b1[0]) * 0.5
    b_mid_y = (b0[1] + b1[1]) * 0.5
    b_len = math.hypot(b1[0] - b0[0], b1[1] - b0[1]) + 2200.0
    b_yaw = math.degrees(math.atan2(b1[1] - b0[1], b1[0] - b0[0]))

    if "SM_WoodenBridge" in meshes:
        spawn_mesh_actor("IslandBridge", meshes["SM_WoodenBridge"], [mats["wood"], mats["bark"]], (b_mid_x, b_mid_y, 335), (0, 0, b_yaw), (max(0.5, b_len / 5500.0), 1.0, 1.0))
    if "SM_DetectorGate" in meshes:
        spawn_mesh_actor("DetectorGate_Mesh", meshes["SM_DetectorGate"], [mats["detector"]], (b_mid_x, b_mid_y, 355), (0, 0, b_yaw))
    spawn_cpp_actor("BridgeDetectorGate", "/Script/RocketYard.BridgeDetectorGate", (b_mid_x, b_mid_y, 355), (0, 0, b_yaw))

    pins = layout["pins"]

    # Campfire + 5 Wooden Cabins on Mini Dorm Island
    cf_x, cf_y = to_world(*pins["campfire"])
    if "SM_Campfire" in meshes:
        spawn_mesh_actor("DormCampfire", meshes["SM_Campfire"], [mats["rock"], mats["wood"], mats["fire"]], (cf_x, cf_y, 355))
    fire_light = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PointLight, unreal.Vector(cf_x, cf_y, 540))
    fire_light.set_actor_label("Campfire_Light")
    fire_light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.55, 0.15, 1.0))
    fire_light.point_light_component.set_intensity(20000.0)

    if "SM_WoodenCabin" in meshes:
        for i in range(5):
            ang = 2.0 * math.pi * i / 5.0
            cx = cf_x + 1650.0 * math.cos(ang)
            cy = cf_y + 1650.0 * math.sin(ang)
            spawn_mesh_actor(f"DormCabin_{i+1}", meshes["SM_WoodenCabin"], [mats["wood"], mats["bark"]], (cx, cy, 350), (0, 0, math.degrees(ang) + 180.0))

    # Night Boat & Guard Ship + Underwater Black Market
    nb_x, nb_y = to_world(*pins["nightboat"])
    if "SM_NightBoat" in meshes:
        spawn_mesh_actor("NightBoat_Mesh", meshes["SM_NightBoat"], [mats["nightboat"]], (nb_x, nb_y, 65), (0, 0, -35))
    spawn_cpp_actor("PirateBoat_NightBuyer", "/Script/RocketYard.PirateBoatBase", (nb_x, nb_y, 120))

    gs_x, gs_y = to_world(*pins["guardship"])
    if "SM_GuardShip" in meshes:
        spawn_mesh_actor("GuardShip_Mesh", meshes["SM_GuardShip"], [mats["guardship"]], (gs_x, gs_y, 75))
    spawn_cpp_actor("GuardShip_UnderwaterVolume", "/Script/RocketYard.UnderwaterVolume", (gs_x, gs_y, -140))
    spawn_cpp_actor("GuardShip_BlackMarket", "/Script/RocketYard.BlackMarketShipBase", (gs_x - 900, gs_y, -40))

    # Detailed Lush Forest: 26 Branching Oak + 26 Smooth Pine + 20 Arching Coastal Palms (72 Trees)
    fx, fy = to_world(*pins["forest"])
    for i in range(52):
        ang = i * 2.39996
        rad = 520.0 + math.sqrt(i + 1) * 760.0
        sc = 0.90 + (i % 5) * 0.13
        use_oak = (i % 2 == 0) and ("SM_OakTree" in meshes)
        mesh_to_use = meshes["SM_OakTree"] if use_oak else meshes.get("SM_PineTree")
        if mesh_to_use:
            spawn_mesh_actor(
                f"{'OakTree' if use_oak else 'PineTree'}_{i+1}",
                mesh_to_use,
                [mats["bark"], mats["foliage"]],
                (fx + rad * math.cos(ang), fy + rad * math.sin(ang), 340),
                (0, 0, (i * 47) % 360),
                (sc, sc, sc),
            )

    if "SM_PalmTree" in meshes:
        for idx, pt in enumerate(layout["main"][::2] + layout["dorm"][::2]):
            px_w, py_w = to_world(pt[0], pt[1])
            sc = 0.95 + (idx % 3) * 0.15
            spawn_mesh_actor(
                f"PalmTree_{idx+1}",
                meshes["SM_PalmTree"],
                [mats["bark"], mats["foliage"]],
                (px_w * 0.93, py_w * 0.93, 155),
                (0, 0, (idx * 73) % 360),
                (sc, sc, sc),
            )
    spawn_cpp_actor("WorkNode_Woodcutting", "/Script/RocketYard.WorkNodeBase", (fx, fy, 420))

    # Underground Mine Cave + Smooth Boulders (34 Rocks)
    mx, my = to_world(*pins["mine"])
    if "SM_MineCaveEntrance" in meshes:
        spawn_mesh_actor("MineCave_Underground", meshes["SM_MineCaveEntrance"], [mats["rock"], mats["wood"]], (mx, my, 320), (0, 0, 25))
        for lx, ly, lz, name in [(mx - 120, my - 40, 220, "MineLantern_1"), (mx - 500, my - 160, 40, "MineLantern_2")]:
            ml = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PointLight, unreal.Vector(lx, ly, lz))
            ml.set_actor_label(name)
            ml.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.72, 0.30, 1.0))
            ml.point_light_component.set_intensity(14000.0)

    if "SM_MineRock" in meshes:
        for i in range(18):
            if i < 4:
                rx_m = mx - 250.0 - i * 160.0
                ry_m = my - 80.0 + ((i % 2) * 140.0 - 70.0)
                rz_m = 80.0 - i * 45.0
            else:
                ang = i * 2.39996
                rad = 780.0 + (i % 3) * 720.0
                rx_m = mx + rad * math.cos(ang)
                ry_m = my + rad * math.sin(ang)
                rz_m = 335.0
            sc = 0.85 + (i % 4) * 0.18
            spawn_mesh_actor(f"MineRock_{i+1}", meshes["SM_MineRock"], [mats["rock"], mats["ore"]], (rx_m, ry_m, rz_m), (0, 0, (i * 53) % 360), (sc, sc, sc))

    if "SM_CliffRock" in meshes:
        for i in range(16):
            ang = i * 2.1
            rad = 1150.0 + (i % 3) * 950.0
            sc = 0.95 + (i % 3) * 0.25
            spawn_mesh_actor(f"CliffRock_{i+1}", meshes["SM_CliffRock"], [mats["rock"]], (mx + rad * math.cos(ang), my + rad * math.sin(ang), 240), (0, 0, (i * 61) % 360), (sc, sc, sc))

    spawn_cpp_actor("WorkNode_Mining", "/Script/RocketYard.WorkNodeBase", (mx, my, 420))

    # Farm & Fishing Pier
    ax, ay = to_world(*pins["farm"])
    if "SM_FarmPlot" in meshes:
        for dx, dy in [(-560, -340), (0, -340), (560, -340), (-560, 340), (0, 340), (560, 340)]:
            spawn_mesh_actor(f"FarmPlot_{dx}_{dy}", meshes["SM_FarmPlot"], [mats["wood"], mats["grass"]], (ax + dx, ay + dy, 355))
    spawn_cpp_actor("WorkNode_Farming", "/Script/RocketYard.WorkNodeBase", (ax, ay, 420))

    px, py = to_world(*pins["pier"])
    if "SM_FishingPier" in meshes:
        spawn_mesh_actor("FishingPier_Mesh", meshes["SM_FishingPier"], [mats["wood"]], (px, py - 400, 100), (0, 0, 90))
    spawn_cpp_actor("WorkNode_Fishing", "/Script/RocketYard.WorkNodeBase", (px, py - 600, 240))

    # Secret Rocket Site ONLY (NO visible ramp mesh!)
    rx, ry = to_world(*pins["rocket"])
    spawn_cpp_actor("RocketSite_SecretClearing", "/Script/RocketYard.RocketSiteBase", (rx, ry, 400))

    # Courtyard PlayerStart, Quota Dropoff & Guard Patrol
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(rx - 800, ry + 1200, 520)).set_actor_label("PlayerStart_Main")
    spawn_cpp_actor("QuotaDropoff_Courtyard", "/Script/RocketYard.QuotaDropoffActor", (rx - 400, ry + 1400, 400))
    spawn_cpp_actor("GuardPatrol_Main", "/Script/RocketYard.AI_GuardPatrol", (rx + 500, ry + 1000, 480))

    level_sys.save_current_level()
    unreal.log("ROCKETYARD: Schedule 1 / How to Fish style Map_Island_Main saved!")


if __name__ == "__main__":
    build_map()
