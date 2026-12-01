"""UE5 Editor Python script: imports low-poly assets, creates stylized materials, and builds Map_Island_Main."""
import math
import os
import unreal


def get_project_dir() -> str:
    return unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())


def import_obj_meshes(obj_dir: str, dest_path: str) -> dict[str, unreal.StaticMesh]:
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    imported: dict[str, unreal.StaticMesh] = {}
    tasks = []

    for fname in sorted(os.listdir(obj_dir)):
        if not fname.lower().endswith(".obj"):
            continue
        asset_name = os.path.splitext(fname)[0]
        target_obj_path = f"{dest_path}/{asset_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(target_obj_path):
            mesh = unreal.EditorAssetLibrary.load_asset(target_obj_path)
            if isinstance(mesh, unreal.StaticMesh):
                imported[asset_name] = mesh
                continue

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


def spawn_mesh_actor(name: str, mesh: unreal.StaticMesh, mat: unreal.Material, loc: tuple[float, float, float], rot: tuple[float, float, float] = (0.0, 0.0, 0.0), scale: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> unreal.StaticMeshActor:
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(rot[0], rot[1], rot[2]),
    )
    actor.set_actor_label(name)
    actor.set_actor_scale3d(unreal.Vector(scale[0], scale[1], scale[2]))
    smc = actor.static_mesh_component
    smc.set_static_mesh(mesh)
    if mat:
        smc.set_material(0, mat)
    return actor


def spawn_cpp_actor(label: str, class_path: str, loc: tuple[float, float, float], rot: tuple[float, float, float] = (0.0, 0.0, 0.0)):
    cls = unreal.load_class(None, class_path)
    if not cls:
        unreal.log_warning(f"Class not found (compile C++ first): {class_path}")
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
    obj_dir = os.path.join(proj_dir, "Content", "Art", "LowPoly")
    meshes = import_obj_meshes(obj_dir, "/Game/Art/LowPoly")

    mat_folder = "/Game/Art/Materials"
    mats = {
        "island": create_solid_material("M_Island", mat_folder, (0.28, 0.56, 0.24)),
        "dorm": create_solid_material("M_DormIsland", mat_folder, (0.34, 0.58, 0.28)),
        "ocean": create_solid_material("M_Ocean", mat_folder, (0.06, 0.28, 0.48), roughness=0.25),
        "wood": create_solid_material("M_Wood", mat_folder, (0.38, 0.22, 0.11)),
        "cabin": create_solid_material("M_Cabin", mat_folder, (0.48, 0.28, 0.14)),
        "fire": create_solid_material("M_Fire", mat_folder, (1.0, 0.45, 0.08), roughness=0.4, emissive=True),
        "detector": create_solid_material("M_Detector", mat_folder, (0.25, 0.28, 0.32), roughness=0.5),
        "guardship": create_solid_material("M_GuardShip", mat_folder, (0.20, 0.24, 0.28)),
        "nightboat": create_solid_material("M_NightBoat", mat_folder, (0.42, 0.20, 0.12)),
        "rocket": create_solid_material("M_Rocket", mat_folder, (0.85, 0.85, 0.88), roughness=0.45),
        "tree": create_solid_material("M_Tree", mat_folder, (0.14, 0.42, 0.16)),
        "rock": create_solid_material("M_MineRock", mat_folder, (0.36, 0.38, 0.42)),
    }

    level_path = "/Game/Maps/Main/Map_Island_Main"
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sys.new_level(level_path)

    # Atmosphere & Lighting
    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(-45, -35, 0))
    sun.set_actor_label("SunLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000)).set_actor_label("SkyLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 200)).set_actor_label("HeightFog")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 540)).set_actor_label("PlayerStart_Main")

    # Ocean Plane
    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane_mesh:
        spawn_mesh_actor("Ocean_Water", plane_mesh, mats["ocean"], (0, 0, 0), (0, 0, 0), (600, 600, 1))

    # Main Island & Mini Dormitory Island + Bridge
    if "SM_MainIsland" in meshes:
        spawn_mesh_actor("MainIsland", meshes["SM_MainIsland"], mats["island"], (0, 0, 0))
    if "SM_DormIsland" in meshes:
        spawn_mesh_actor("MiniDormIsland", meshes["SM_DormIsland"], mats["dorm"], (-14500, 0, 0))
    if "SM_WoodenBridge" in meshes:
        spawn_mesh_actor("IslandBridge", meshes["SM_WoodenBridge"], mats["wood"], (-8200, 0, 380))
    if "SM_DetectorGate" in meshes:
        spawn_mesh_actor("DetectorGate_Mesh", meshes["SM_DetectorGate"], mats["detector"], (-8200, 0, 410))

    # Campfire + 6 Wooden Cabins around Dorm Island center
    if "SM_Campfire" in meshes:
        spawn_mesh_actor("DormCampfire", meshes["SM_Campfire"], mats["fire"], (-14500, 0, 400))
    fire_light = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PointLight, unreal.Vector(-14500, 0, 560))
    fire_light.set_actor_label("Campfire_Light")
    fire_light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.55, 0.15, 1.0))
    fire_light.point_light_component.set_intensity(15000.0)

    if "SM_WoodenCabin" in meshes:
        for i in range(6):
            ang = 2.0 * math.pi * i / 6.0
            cx = -14500.0 + 1700.0 * math.cos(ang)
            cy = 1700.0 * math.sin(ang)
            yaw = math.degrees(ang) + 180.0
            spawn_mesh_actor(f"DormCabin_{i+1}", meshes["SM_WoodenCabin"], mats["cabin"], (cx, cy, 400), (0, 0, yaw))

    # Guard Ship + Underwater Black Market + Night Boat
    if "SM_GuardShip" in meshes:
        spawn_mesh_actor("GuardShip_Mesh", meshes["SM_GuardShip"], mats["guardship"], (0, -9200, 60))
    if "SM_NightBoat" in meshes:
        spawn_mesh_actor("NightBoat_Mesh", meshes["SM_NightBoat"], mats["nightboat"], (-14500, -3900, 40))

    # Rocket Pad, Pier, Forest & Mine
    if "SM_RocketPad" in meshes:
        spawn_mesh_actor("RocketPad_Mesh", meshes["SM_RocketPad"], mats["rocket"], (0, 7200, 420))
    if "SM_FishingPier" in meshes:
        spawn_mesh_actor("FishingPier_Mesh", meshes["SM_FishingPier"], mats["wood"], (8400, 0, 120))

    if "SM_PineTree" in meshes:
        for i in range(14):
            ang = 2.2 + (i * 0.14)
            rad = 2600.0 + (i % 3) * 1100.0
            spawn_mesh_actor(f"PineTree_{i+1}", meshes["SM_PineTree"], mats["tree"], (rad * math.cos(ang), rad * math.sin(ang), 420))

    if "SM_MineRock" in meshes:
        for i in range(8):
            ang = 0.45 + (i * 0.15)
            rad = 2800.0 + (i % 2) * 900.0
            spawn_mesh_actor(f"MineRock_{i+1}", meshes["SM_MineRock"], mats["rock"], (rad * math.cos(ang), rad * math.sin(ang), 420))

    # Gameplay C++ Actors
    spawn_cpp_actor("BridgeDetectorGate", "/Script/RocketYard.BridgeDetectorGate", (-8200, 0, 410))
    spawn_cpp_actor("PirateBoat_NightBuyer", "/Script/RocketYard.PirateBoatBase", (-14500, -3900, 120))
    spawn_cpp_actor("GuardShip_UnderwaterVolume", "/Script/RocketYard.UnderwaterVolume", (0, -8600, -180))
    spawn_cpp_actor("GuardShip_BlackMarket", "/Script/RocketYard.BlackMarketShipBase", (0, -10400, -40))
    spawn_cpp_actor("RocketSite_NorthCove", "/Script/RocketYard.RocketSiteBase", (0, 7200, 460))
    spawn_cpp_actor("QuotaDropoff_Courtyard", "/Script/RocketYard.QuotaDropoffActor", (600, 0, 460))
    spawn_cpp_actor("WorkNode_Fishing", "/Script/RocketYard.WorkNodeBase", (8800, 0, 260))
    spawn_cpp_actor("WorkNode_Woodcutting", "/Script/RocketYard.WorkNodeBase", (-3200, 3200, 460))
    spawn_cpp_actor("WorkNode_Mining", "/Script/RocketYard.WorkNodeBase", (3200, 3200, 460))
    spawn_cpp_actor("WorkNode_Farming", "/Script/RocketYard.WorkNodeBase", (-3200, -3200, 460))
    spawn_cpp_actor("GuardPatrol_Main", "/Script/RocketYard.AI_GuardPatrol", (0, 1200, 500))

    level_sys.save_current_level()
    unreal.log("ROCKETYARD: Map_Island_Main successfully built and saved!")


if __name__ == "__main__":
    build_map()
