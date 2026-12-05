import os
import unreal


CAVE_MESHES = [
    ("SM_Cave_EntrancePortal.obj", "SM_Cave_EntrancePortal", True, ["M_Rock_Tex", "M_Wood_Tex"]),
    ("SM_Cave_TunnelWide.obj", "SM_Cave_TunnelWide", True, ["M_Rock_Tex", "M_Wood_Tex"]),
    ("SM_Cave_CentralHall.obj", "SM_Cave_CentralHall", True, ["M_Rock_Tex", "M_Wood_Tex"]),
    ("SM_Cave_CrystalChamber.obj", "SM_Cave_CrystalChamber", True, ["M_Rock_Tex", "M_Ore_Tex"]),
    ("SM_Cave_Minecart.obj", "SM_Cave_Minecart", False, ["M_Rock_Tex", "M_Wood_Tex"]),
    ("SM_Cave_RailStraight.obj", "SM_Cave_RailStraight", False, ["M_Wood_Tex", "M_Rock_Tex"]),
    ("SM_Cave_CrystalVein.obj", "SM_Cave_CrystalVein", False, ["M_Rock_Tex", "M_Ore_Tex"]),
    ("SM_Cave_RubbleCollapse.obj", "SM_Cave_RubbleCollapse", False, ["M_Rock_Tex"]),
    ("SM_Cave_LanternPost.obj", "SM_Cave_LanternPost", False, ["M_Wood_Tex", "M_Rock_Tex"]),
]


def ensure_dir(content_path):
    if not unreal.EditorAssetLibrary.does_directory_exist(content_path):
        unreal.EditorAssetLibrary.make_directory(content_path)


def compile_and_save_bp(bp):
    if not bp:
        return
    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception:
        pass
    unreal.EditorAssetLibrary.save_loaded_asset(bp)


def import_cave_meshes():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    obj_dir = os.path.join(proj_dir, "Content", "Art", "Cave")
    dest_path = "/Game/Art/Cave"
    ensure_dir(dest_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for fname, asset_name, _, _ in CAVE_MESHES:
        src = os.path.join(obj_dir, fname)
        if not os.path.exists(src):
            unreal.log_warning(f"[K2_Cave_Setup] OBJ bulunamadi: {src}")
            continue
        task = unreal.AssetImportTask()
        task.filename = src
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
        tasks.append(task)

    if tasks:
        asset_tools.import_asset_tasks(tasks)

    mats = {
        "M_Rock_Tex": unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Rock_Tex"),
        "M_Wood_Tex": unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Wood_Tex"),
        "M_Ore_Tex": unreal.EditorAssetLibrary.load_asset("/Game/Art/Materials/M_Ore_Tex"),
    }

    loaded = {}
    for _, asset_name, use_complex, mat_names in CAVE_MESHES:
        mesh = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/{asset_name}")
        if not isinstance(mesh, unreal.StaticMesh):
            unreal.log_error(f"[K2_Cave_Setup] StaticMesh yuklenemedi: {asset_name}")
            continue

        if use_complex:
            body_setup = mesh.get_editor_property("body_setup")
            if body_setup:
                body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

        for idx, mat_key in enumerate(mat_names):
            mat = mats.get(mat_key)
            if mat:
                try:
                    mesh.set_material(idx, mat)
                except Exception:
                    pass

        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        loaded[asset_name] = mesh
        unreal.log(f"[K2_Cave_Setup] Mesh hazir: {asset_name} (ComplexCollision={use_complex})")

    return loaded


def create_cave_widgets_and_bind_controller():
    ui_dir = "/Game/UI"
    ensure_dir(ui_dir)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    cave_widgets = [
        ("WBP_CaveWeakSpot", "/Script/RocketYard.WBP_CaveWeakSpotMiniGame", "cave_weak_spot_class"),
        ("WBP_CaveDiamondExtract", "/Script/RocketYard.WBP_CaveDiamondExtractMiniGame", "cave_diamond_extract_class"),
    ]

    pc_bp = unreal.EditorAssetLibrary.load_asset("/Game/Blueprints/Player/BP_PrisonerController_K2")
    pc_cdo = unreal.get_default_object(pc_bp.generated_class()) if pc_bp else None

    for wb_name, parent_path, prop_name in cave_widgets:
        asset_path = f"{ui_dir}/{wb_name}"
        wb = None
        if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            wb = unreal.EditorAssetLibrary.load_asset(asset_path)
        else:
            parent_cls = unreal.load_class(None, parent_path)
            if parent_cls:
                factory = unreal.WidgetBlueprintFactory()
                factory.set_editor_property("parent_class", parent_cls)
                wb = asset_tools.create_asset(wb_name, ui_dir, None, factory)
        if wb:
            compile_and_save_bp(wb)
            if pc_cdo and wb.generated_class():
                pc_cdo.set_editor_property(prop_name, wb.generated_class())
            unreal.log(f"[K2_Cave_Setup] Widget hazir ve baglandi: {asset_path}")

    if pc_bp:
        compile_and_save_bp(pc_bp)


def spawn_mesh(label, mesh, loc, rot=(0.0, 0.0, 0.0)):
    if not mesh:
        return None
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(rot[0], rot[1], rot[2]),
    )
    if actor:
        actor.set_actor_label(label)
        actor.static_mesh_component.set_static_mesh(mesh)
    return actor


def spawn_point_light(label, loc, color=(1.0, 0.72, 0.30), intensity=18000.0, radius=1400.0):
    pl = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    if pl:
        pl.set_actor_label(label)
        pl.point_light_component.set_light_color(unreal.LinearColor(color[0], color[1], color[2], 1.0))
        pl.point_light_component.set_intensity(intensity)
        pl.point_light_component.set_attenuation_radius(radius)
    return pl


def build_cave_test_map(meshes):
    maps_dir = "/Game/Maps/TestMaps"
    ensure_dir(maps_dir)
    map_path = f"{maps_dir}/Map_Test_Cave"

    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ue_sys = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if not level_sys.new_level(map_path):
        level_sys.load_level(map_path)
        for old_actor in unreal.EditorLevelLibrary.get_all_level_actors():
            if old_actor:
                old_actor.destroy_actor()

    world = ue_sys.get_editor_world()
    gm_bp = unreal.EditorAssetLibrary.load_asset("/Game/Blueprints/Core/BP_GM_PrisonIsland_MVP")
    if world and gm_bp and gm_bp.generated_class():
        world.get_world_settings().set_editor_property("default_game_mode", gm_bp.generated_class())

    # Outer sunlight + staging ground for 10 players outside cave entrance
    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1200), unreal.Rotator(-42, -35, 0))
    sun.set_actor_label("SunLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 600)).set_actor_label("SkyLight")

    plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane:
        ground = spawn_mesh("OuterGround", plane, (-1800, 0, -2), (0, 0, 0))
        if ground:
            ground.set_actor_scale3d(unreal.Vector(30.0, 30.0, 1.0))

    # 10 PlayerStarts outside entrance (2 rows of 5)
    for i in range(10):
        row = i // 5
        col = i % 5
        px = -1400.0 - row * 220.0
        py = -400.0 + col * 200.0
        ps = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, py, 110.0), unreal.Rotator(0, 0, 0))
        if ps:
            ps.set_actor_label(f"PlayerStart_{i+1}")

    # Quota Dropoff chest near entrance so minecart/players can deliver outside
    dropoff_cls = unreal.load_class(None, "/Script/RocketYard.QuotaDropoffActor")
    if dropoff_cls:
        d = unreal.EditorLevelLibrary.spawn_actor_from_class(dropoff_cls, unreal.Vector(-1100, -450, 40), unreal.Rotator(0, 0, 0))
        if d:
            d.set_actor_label("QuotaDropoff_Cave")

    # Zone 1 -> Zone 2 -> Zone 3 modular 10-player cave chain along +X
    # Entrance Portal: X in [-900, -300]
    spawn_mesh("Cave_EntrancePortal", meshes.get("SM_Cave_EntrancePortal"), (-600, 0, 0))
    # Wide Tunnel 1 & 2: X in [-300, 700] and [700, 1700]
    spawn_mesh("Cave_TunnelWide_1", meshes.get("SM_Cave_TunnelWide"), (200, 0, 0))
    spawn_mesh("Cave_TunnelWide_2", meshes.get("SM_Cave_TunnelWide"), (1200, 0, 0))
    # Central Hall (24m x 24m): X in [1700, 4100] (center 2900)
    spawn_mesh("Cave_CentralHall", meshes.get("SM_Cave_CentralHall"), (2900, 0, 0))
    # Connector Tunnel 3 (Hall -> Deep Crystal Vault): X in [4100, 5100]
    spawn_mesh("Cave_TunnelWide_3", meshes.get("SM_Cave_TunnelWide"), (4600, 0, 0))
    # Deep Crystal Chamber (22m x 18m): X in [5100, 7300] (center 6200)
    spawn_mesh("Cave_CrystalChamber", meshes.get("SM_Cave_CrystalChamber"), (6200, 0, 0))

    # Minecart Rails from Hall (2300) out to Entrance (-900)
    for idx, rx in enumerate((-600, 0, 600, 1200, 1800, 2400)):
        spawn_mesh(f"Cave_Rail_{idx+1}", meshes.get("SM_Cave_RailStraight"), (rx, 0, 0))

    # Lantern Posts + Warm Lights throughout all 3 zones
    for idx, (lx, ly, yaw) in enumerate([
        (-550, -260, 0), (150, 260, 180), (1150, -260, 0),
        (2150, -700, 45), (2150, 700, -45), (3650, -700, 135), (3650, 700, -135),
        (4600, 260, 180), (5600, -550, 30), (6700, 550, -150),
    ]):
        spawn_mesh(f"Cave_LanternPost_{idx+1}", meshes.get("SM_Cave_LanternPost"), (lx, ly, 0), (0, 0, yaw))
        spawn_point_light(f"Cave_Light_{idx+1}", (lx, ly, 235), (1.0, 0.72, 0.30), 22000.0, 1500.0)

    # Cool cyan ambient lights inside Deep Crystal Chamber
    spawn_point_light("Crystal_Glow_1", (6100, -450, 260), (0.25, 0.85, 1.0), 18000.0, 1600.0)
    spawn_point_light("Crystal_Glow_2", (6300, 450, 260), (0.25, 0.85, 1.0), 18000.0, 1600.0)

    # Cave Mechanics Actors
    blocker_cls = unreal.load_class(None, "/Script/RocketYard.CaveRubbleBlocker")
    blocker = None
    if blocker_cls:
        blocker = unreal.EditorLevelLibrary.spawn_actor_from_class(blocker_cls, unreal.Vector(4150, 0, 0), unreal.Rotator(0, 0, 0))
        if blocker:
            blocker.set_actor_label("CaveRubble_DeepConnector")
            rubble_mesh = meshes.get("SM_Cave_RubbleCollapse")
            if rubble_mesh:
                blocker.get_editor_property("rubble_mesh").set_static_mesh(rubble_mesh)

    noise_cls = unreal.load_class(None, "/Script/RocketYard.CaveNoiseManager")
    noise_mgr = None
    if noise_cls:
        noise_mgr = unreal.EditorLevelLibrary.spawn_actor_from_class(noise_cls, unreal.Vector(2900, 0, 200), unreal.Rotator(0, 0, 0))
        if noise_mgr:
            noise_mgr.set_actor_label("CaveNoiseManager")
            if blocker:
                noise_mgr.set_editor_property("linked_blockers", [blocker])

    cart_cls = unreal.load_class(None, "/Script/RocketYard.CaveMinecart")
    cart = None
    if cart_cls:
        cart = unreal.EditorLevelLibrary.spawn_actor_from_class(cart_cls, unreal.Vector(2400, 0, 20), unreal.Rotator(0, 0, 0))
        if cart:
            cart.set_actor_label("CaveMinecart")
            cart_mesh = meshes.get("SM_Cave_Minecart")
            if cart_mesh:
                cart.get_editor_property("cart_mesh").set_static_mesh(cart_mesh)
            cart.set_editor_property("track_start_location", unreal.Vector(2400, 0, 20))
            cart.set_editor_property("track_end_location", unreal.Vector(-700, 0, 20))

    gas_cls = unreal.load_class(None, "/Script/RocketYard.CaveGasZone")
    if gas_cls:
        gas = unreal.EditorLevelLibrary.spawn_actor_from_class(gas_cls, unreal.Vector(6200, 0, 200), unreal.Rotator(0, 0, 0))
        if gas:
            gas.set_actor_label("CaveGasZone_CrystalVault")

    # 6 WeakSpot veins in Central Hall + 4 PrecisionDiamond veins in Deep Crystal Chamber
    vein_cls = unreal.load_class(None, "/Script/RocketYard.CaveWorkNode")
    rock_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Art/LowPoly/SM_MineRock")
    crystal_mesh = meshes.get("SM_Cave_CrystalVein")

    if vein_cls:
        hall_spots = [
            (2250, -900, 0), (2900, -950, 10), (3550, -900, -15),
            (2250, 900, 180), (2900, 950, 170), (3550, 900, 195),
        ]
        for idx, (vx, vy, vyaw) in enumerate(hall_spots):
            node = unreal.EditorLevelLibrary.spawn_actor_from_class(vein_cls, unreal.Vector(vx, vy, 0), unreal.Rotator(0, vyaw, 0))
            if node:
                node.set_actor_label(f"CaveVein_WeakSpot_{idx+1}")
                node.set_editor_property("vein_mode", unreal.CaveVeinMode.WEAK_SPOT_CRACK)
                if noise_mgr:
                    node.set_editor_property("linked_noise_manager", noise_mgr)
                if cart:
                    node.set_editor_property("linked_minecart", cart)
                if rock_mesh:
                    node.get_editor_property("station_mesh").set_static_mesh(rock_mesh)

        diamond_spots = [
            (5650, -620, 20), (6750, -620, -25),
            (5650, 620, 160), (6750, 620, 205),
        ]
        for idx, (vx, vy, vyaw) in enumerate(diamond_spots):
            node = unreal.EditorLevelLibrary.spawn_actor_from_class(vein_cls, unreal.Vector(vx, vy, 0), unreal.Rotator(0, vyaw, 0))
            if node:
                node.set_actor_label(f"CaveVein_Diamond_{idx+1}")
                node.set_editor_property("vein_mode", unreal.CaveVeinMode.PRECISION_DIAMOND)
                if noise_mgr:
                    node.set_editor_property("linked_noise_manager", noise_mgr)
                if crystal_mesh:
                    node.get_editor_property("station_mesh").set_static_mesh(crystal_mesh)

    level_sys.save_current_level()
    unreal.log(f"[K2_Cave_Setup] 10 oyunculu tam magara test haritasi kaydedildi: {map_path}")


if __name__ == "__main__":
    loaded_meshes = import_cave_meshes()
    create_cave_widgets_and_bind_controller()
    build_cave_test_map(loaded_meshes)
    unreal.log("[K2_Cave_Setup] Magara modelleri, mekanikler, mini-oyunlar ve Map_Test_Cave hazir.")
