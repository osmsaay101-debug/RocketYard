import math
import os
import unreal


CAVE_MESHES = [
    ("SM_Cave_EntrancePortal.obj", "SM_Cave_EntrancePortal", True, ["M_Nature_CliffRock", "M_Dorm_WoodWorn"]),
    ("SM_Cave_DarknessVeil.obj", "SM_Cave_DarknessVeil", False, ["M_Cave_PitchBlack"]),
    ("SM_Cave_TunnelWide.obj", "SM_Cave_TunnelWide", True, ["M_Nature_CliffRock", "M_Dorm_WoodWorn"]),
    ("SM_Cave_CentralHall.obj", "SM_Cave_CentralHall", True, ["M_Nature_CliffRock", "M_Dorm_WoodWorn"]),
    ("SM_Cave_CrystalChamber.obj", "SM_Cave_CrystalChamber", True, ["M_Nature_CliffRock", "M_Cave_CrystalGlow"]),
    ("SM_Cave_Minecart.obj", "SM_Cave_Minecart", False, ["M_Dorm_RustyIron", "M_Dorm_WoodWorn"]),
    ("SM_Cave_RailStraight.obj", "SM_Cave_RailStraight", False, ["M_Dorm_WoodWorn", "M_Dorm_RustyIron"]),
    ("SM_Cave_CrystalVein.obj", "SM_Cave_CrystalVein", False, ["M_Nature_CliffRock", "M_Cave_CrystalGlow"]),
    ("SM_Cave_RubbleCollapse.obj", "SM_Cave_RubbleCollapse", False, ["M_Nature_CliffRock"]),
    ("SM_Cave_LanternPost.obj", "SM_Cave_LanternPost", False, ["M_Dorm_WoodWorn", "M_Dorm_RustyIron"]),
    ("SM_Cave_CrateStack.obj", "SM_Cave_CrateStack", False, ["M_Dorm_WoodWorn", "M_Dorm_RustyIron"]),
    ("SM_Cave_RockPillar.obj", "SM_Cave_RockPillar", True, ["M_Nature_CliffRock"]),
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


def ensure_cave_materials():
    mat_dir = "/Game/Art/Materials"
    ensure_dir(mat_dir)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mel = unreal.MaterialEditingLibrary

    def get_or_create_mat(name):
        path = f"{mat_dir}/{name}"
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            return unreal.EditorAssetLibrary.load_asset(path), False
        mat = asset_tools.create_asset(name, mat_dir, unreal.Material, unreal.MaterialFactoryNew())
        return mat, True

    pitch_black, pb_created = get_or_create_mat("M_Cave_PitchBlack")
    if isinstance(pitch_black, unreal.Material) and pb_created:
        try:
            pitch_black.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
            pitch_black.set_editor_property("two_sided", True)
            black_expr = mel.create_material_expression(pitch_black, unreal.MaterialExpressionConstant3Vector, -300, 0)
            black_expr.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
            mel.connect_material_property(black_expr, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
            mel.recompile_material(pitch_black)
            unreal.EditorAssetLibrary.save_loaded_asset(pitch_black)
        except Exception as exc:
            unreal.log_warning(f"[K2_Cave_Setup] M_Cave_PitchBlack setup warning: {exc}")

    crystal_glow, _ = get_or_create_mat("M_Cave_CrystalGlow")
    if isinstance(crystal_glow, unreal.Material):
        try:
            mel.delete_all_material_expressions(crystal_glow)
            base_expr = mel.create_material_expression(crystal_glow, unreal.MaterialExpressionConstant3Vector, -320, -100)
            base_expr.set_editor_property("constant", unreal.LinearColor(0.14, 0.72, 0.88, 1.0))
            mel.connect_material_property(base_expr, "", unreal.MaterialProperty.MP_BASE_COLOR)

            emissive_expr = mel.create_material_expression(crystal_glow, unreal.MaterialExpressionConstant3Vector, -320, 80)
            emissive_expr.set_editor_property("constant", unreal.LinearColor(0.10, 0.48, 0.68, 1.0))
            mel.connect_material_property(emissive_expr, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

            rough_expr = mel.create_material_expression(crystal_glow, unreal.MaterialExpressionConstant, -320, 220)
            rough_expr.set_editor_property("r", 0.26)
            mel.connect_material_property(rough_expr, "", unreal.MaterialProperty.MP_ROUGHNESS)

            mel.recompile_material(crystal_glow)
            unreal.EditorAssetLibrary.save_loaded_asset(crystal_glow)
        except Exception as exc:
            unreal.log_warning(f"[K2_Cave_Setup] M_Cave_CrystalGlow setup warning: {exc}")

    pbr_dir = "/Game/Art/DormIsland/Materials"
    rock_fallback = unreal.EditorAssetLibrary.load_asset(f"{mat_dir}/M_Rock_Tex")
    wood_fallback = unreal.EditorAssetLibrary.load_asset(f"{mat_dir}/M_Wood_Tex")
    cliff_rock = unreal.EditorAssetLibrary.load_asset(f"{pbr_dir}/M_Nature_CliffRock") or rock_fallback
    wood_worn = unreal.EditorAssetLibrary.load_asset(f"{pbr_dir}/M_Dorm_WoodWorn") or wood_fallback
    rusty_iron = unreal.EditorAssetLibrary.load_asset(f"{pbr_dir}/M_Dorm_RustyIron") or rock_fallback

    return {
        "M_Nature_CliffRock": cliff_rock,
        "M_Dorm_WoodWorn": wood_worn,
        "M_Dorm_RustyIron": rusty_iron,
        "M_Rock_Tex": cliff_rock,
        "M_Wood_Tex": wood_worn,
        "M_Ore_Tex": unreal.EditorAssetLibrary.load_asset(f"{mat_dir}/M_Ore_Tex"),
        "M_Cave_PitchBlack": pitch_black,
        "M_Cave_CrystalGlow": crystal_glow or unreal.EditorAssetLibrary.load_asset(f"{mat_dir}/M_Ore_Tex"),
    }


def import_cave_meshes():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    obj_dir = os.path.join(proj_dir, "Content", "Art", "Cave")
    dest_path = "/Game/Art/Cave"
    ensure_dir(dest_path)

    mats = ensure_cave_materials()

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


def import_cave_audio():
    proj_dir = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
    wav_dir = os.path.join(proj_dir, "Content", "Audio", "Radio")
    dest_path = "/Game/Audio/Radio"
    ensure_dir(dest_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for fname, asset_name, is_loop in [
        ("SFX_Radio_IslandHarborLoop.wav", "SFX_Radio_IslandHarborLoop", True),
        ("SFX_Prop_RustyAirhorn.wav", "SFX_Prop_RustyAirhorn", False),
    ]:
        src = os.path.join(wav_dir, fname)
        if not os.path.exists(src):
            unreal.log_warning(f"[K2_Cave_Setup] WAV bulunamadi: {src}")
            continue
        t = unreal.AssetImportTask()
        t.filename = src
        t.destination_path = dest_path
        t.destination_name = asset_name
        t.automated = True
        t.save = True
        t.replace_existing = True
        tasks.append(t)

    if tasks:
        asset_tools.import_asset_tasks(tasks)

    radio_wave = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/SFX_Radio_IslandHarborLoop")
    if radio_wave:
        try:
            radio_wave.set_editor_property("looping", True)
            unreal.EditorAssetLibrary.save_loaded_asset(radio_wave)
        except Exception:
            pass
    airhorn_wave = unreal.EditorAssetLibrary.load_asset(f"{dest_path}/SFX_Prop_RustyAirhorn")
    if airhorn_wave:
        unreal.EditorAssetLibrary.save_loaded_asset(airhorn_wave)
    unreal.log("[K2_Cave_Setup] Radyo & Korna sesleri hazir: /Game/Audio/Radio")
    return radio_wave, airhorn_wave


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
        unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]),
    )
    if actor:
        actor.set_actor_label(label)
        actor.static_mesh_component.set_static_mesh(mesh)
    return actor


def spawn_point_light(
    label,
    loc,
    color=(1.0, 0.78, 0.50),
    intensity=3.2,
    radius=1250.0,
    cast_shadows=True,
    use_inverse_squared=False,
    falloff_exponent=2.0,
):
    pl = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PointLight,
        unreal.Vector(loc[0], loc[1], loc[2]),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    if pl:
        pl.set_actor_label(label)
        comp = pl.point_light_component
        comp.set_light_color(unreal.LinearColor(color[0], color[1], color[2], 1.0))
        comp.set_intensity(intensity)
        comp.set_attenuation_radius(radius)
        comp.set_editor_property("use_inverse_squared_falloff", use_inverse_squared)
        comp.set_editor_property("light_falloff_exponent", falloff_exponent)
        comp.set_editor_property("cast_shadows", cast_shadows)
        comp.set_editor_property("source_radius", 24.0)
    return pl


def reset_or_create_level(map_path):
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ue_sys = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    actor_sys = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not level_sys.new_level(map_path):
        level_sys.load_level(map_path)
        all_actors = actor_sys.get_all_level_actors() if actor_sys else unreal.EditorLevelLibrary.get_all_level_actors()
        for old_actor in all_actors:
            if not old_actor:
                continue
            outer = old_actor.get_outer()
            # Never destroy actors belonging to already-attached streaming sublevels
            if outer and outer.get_name() != "PersistentLevel":
                continue
            if actor_sys:
                actor_sys.destroy_actor(old_actor)
            else:
                old_actor.destroy_actor()
    return level_sys, ue_sys.get_editor_world()


def tunnel_floor_z(x):
    """Exact sloped Z along TunnelWide_1 (-300..700: 0->-140) and TunnelWide_2 (700..1700: -140->-280)."""
    return -0.14 * (x + 300.0)


def build_cave_interior_map(meshes):
    maps_dir = "/Game/Maps/TestMaps"
    ensure_dir(maps_dir)
    interior_path = f"{maps_dir}/Map_Cave_Interior"

    level_sys, _ = reset_or_create_level(interior_path)

    # Atmospheric height fog for subterranean depth (subtle so interior stays readable)
    fog = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(2500, 0, -250), unreal.Rotator(0, 0, 0))
    if fog:
        fog.set_actor_label("CaveAtmosphereFog")
        fog.component.set_editor_property("fog_density", 0.0055)
        fog.component.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.03, 0.05, 0.08, 1.0))

    # Gently downward-sloping cavern chain along +X
    # TunnelWide_1: X in [-300, 700], Z: 0 -> -140
    spawn_mesh("Cave_TunnelWide_1", meshes.get("SM_Cave_TunnelWide"), (200, 0, 0))
    # TunnelWide_2: X in [700, 1700], Z: -140 -> -280
    spawn_mesh("Cave_TunnelWide_2", meshes.get("SM_Cave_TunnelWide"), (1200, 0, -140))
    # Central Hall (vaulted cavern, floor Z = -280): X in [1700, 4100]
    spawn_mesh("Cave_CentralHall", meshes.get("SM_Cave_CentralHall"), (2900, 0, -280))
    # Connector Tunnel 3: X in [4100, 5100], Z: -280 -> -420
    spawn_mesh("Cave_TunnelWide_3", meshes.get("SM_Cave_TunnelWide"), (4600, 0, -280))
    # Deep Crystal Chamber (vaulted cavern, floor Z = -420): X in [5100, 7300]
    spawn_mesh("Cave_CrystalChamber", meshes.get("SM_Cave_CrystalChamber"), (6200, 0, -420))

    # Seamless Sloped Minecart Rails (Rotator uses roll=0, pitch=slope_pitch, yaw=0)
    slope_pitch = math.degrees(math.atan2(-140.0, 1000.0))  # -7.9696 deg
    for idx, rx in enumerate((-3.0, 591.0, 1185.0, 1403.0)):
        spawn_mesh(
            f"Cave_Rail_Slope_{idx+1}",
            meshes.get("SM_Cave_RailStraight"),
            (rx, 0, tunnel_floor_z(rx) + 2.0),
            (0.0, slope_pitch, 0.0),
        )
    spawn_mesh("Cave_Rail_Hall", meshes.get("SM_Cave_RailStraight"), (2000, 0, -280), (0, 0, 0))

    # Interior props: Crate Stacks + Natural Rock Pillars (keeping center wide open for 8 players)
    crate_mesh = meshes.get("SM_Cave_CrateStack")
    for idx, (cx, cy, cz, cyaw) in enumerate([
        (-100, 245, tunnel_floor_z(-100), 18),
        (950, -245, tunnel_floor_z(950), -25),
        (1950, -680, -280, 12),
        (2550, 760, -280, -40),
        (3680, -620, -280, 35),
        (5480, 480, -420, -15),
    ]):
        spawn_mesh(f"Cave_CrateStack_{idx+1}", crate_mesh, (cx, cy, cz), (0, 0, cyaw))

    pillar_mesh = meshes.get("SM_Cave_RockPillar")
    for idx, (px, py, pz, pyaw) in enumerate([
        (2150, -520, -280, 15),
        (2150, 520, -280, 95),
        (3550, -520, -280, 200),
        (3550, 520, -280, -60),
        (5850, -460, -420, 40),
        (6550, 460, -420, 140),
    ]):
        spawn_mesh(f"Cave_RockPillar_{idx+1}", pillar_mesh, (px, py, pz), (0, 0, pyaw))

    # Warm Lantern Posts & Point Lights along slope, hall & deep tunnel
    lantern_spots = [
        (150, 265, tunnel_floor_z(150), 180),
        (1150, -265, tunnel_floor_z(1150), 0),
        (2150, -720, -280, 45),
        (2150, 720, -280, -45),
        (3650, -720, -280, 135),
        (3650, 720, -280, -135),
        (4600, 265, -280 - 0.14 * (4600 - 4100), 180),
        (5600, -550, -420, 30),
        (6700, 550, -420, -150),
    ]
    for idx, (lx, ly, lz, yaw) in enumerate(lantern_spots):
        spawn_mesh(f"Cave_LanternPost_{idx+1}", meshes.get("SM_Cave_LanternPost"), (lx, ly, lz), (0, 0, yaw))
        spawn_point_light(f"Cave_Light_{idx+1}", (lx, ly, lz + 235), (1.0, 0.78, 0.50), 3.2, 1250.0, cast_shadows=True)

    # Cool cyan crystal glows + eerie green gas glow in Deep Crystal Chamber
    spawn_point_light("Crystal_Glow_1", (6050, -460, -160), (0.28, 0.82, 0.95), 2.8, 1400.0, cast_shadows=False)
    spawn_point_light("Crystal_Glow_2", (6350, 460, -160), (0.28, 0.82, 0.95), 2.8, 1400.0, cast_shadows=False)
    spawn_point_light("GasZone_EerieGlow", (6200, 0, -280), (0.30, 0.85, 0.40), 1.6, 900.0, cast_shadows=False)

    # Wide shadowless ambient bounce fill lights so shadows never crush to black
    for idx, (ax, ay, az) in enumerate([
        (700, 0, 120),
        (2900, 0, 220),
        (4600, 0, -40),
        (6200, 0, 40),
    ]):
        spawn_point_light(
            f"Cave_AmbientFill_{idx+1}",
            (ax, ay, az),
            (0.62, 0.70, 0.82),
            intensity=1.15,
            radius=2400.0,
            cast_shadows=False,
            use_inverse_squared=False,
            falloff_exponent=1.5,
        )

    # Cave Mechanics Actors
    blocker_cls = unreal.load_class(None, "/Script/RocketYard.CaveRubbleBlocker")
    blocker = None
    if blocker_cls:
        blocker = unreal.EditorLevelLibrary.spawn_actor_from_class(blocker_cls, unreal.Vector(4150, 0, -280), unreal.Rotator(0, 0, 0))
        if blocker:
            blocker.set_actor_label("CaveRubble_DeepConnector")
            rubble_mesh = meshes.get("SM_Cave_RubbleCollapse")
            if rubble_mesh:
                blocker.get_editor_property("rubble_mesh").set_static_mesh(rubble_mesh)

    noise_cls = unreal.load_class(None, "/Script/RocketYard.CaveNoiseManager")
    noise_mgr = None
    if noise_cls:
        noise_mgr = unreal.EditorLevelLibrary.spawn_actor_from_class(noise_cls, unreal.Vector(2900, 0, -80), unreal.Rotator(0, 0, 0))
        if noise_mgr:
            noise_mgr.set_actor_label("CaveNoiseManager")
            if blocker:
                noise_mgr.set_editor_property("linked_blockers", [blocker])

    cart_cls = unreal.load_class(None, "/Script/RocketYard.CaveMinecart")
    cart = None
    if cart_cls:
        cart_start = unreal.Vector(1650, 0, -253)
        cart_end = unreal.Vector(-300, 0, 20)
        cart = unreal.EditorLevelLibrary.spawn_actor_from_class(
            cart_cls,
            cart_start,
            unreal.Rotator(roll=0.0, pitch=slope_pitch, yaw=0.0),
        )
        if cart:
            cart.set_actor_label("CaveMinecart")
            cart_mesh = meshes.get("SM_Cave_Minecart")
            if cart_mesh:
                cart.get_editor_property("cart_mesh").set_static_mesh(cart_mesh)
            cart.set_editor_property("track_start_location", cart_start)
            cart.set_editor_property("track_end_location", cart_end)

    gas_cls = unreal.load_class(None, "/Script/RocketYard.CaveGasZone")
    if gas_cls:
        gas = unreal.EditorLevelLibrary.spawn_actor_from_class(gas_cls, unreal.Vector(6200, 0, -220), unreal.Rotator(0, 0, 0))
        if gas:
            gas.set_actor_label("CaveGasZone_CrystalVault")

    # Y-JUNCTION INSIDE CAVE:
    # 1) LEFT BRANCH (CentralHall South Side Y = -920): Breakable hidden dirt wall -> permanently opens to Rocket Silo Passage!
    dig_cls = unreal.load_class(None, "/Script/RocketYard.CaveDiggableGrid")
    if dig_cls:
        secret_wall = unreal.EditorLevelLibrary.spawn_actor_from_class(
            dig_cls,
            unreal.Vector(2900.0, -780.0, -280.0),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=-90.0),
        )
        if secret_wall:
            secret_wall.set_actor_label("Cave_SecretSiloWall")
            secret_wall.set_editor_property("is_secret_passage_wall", True)
            secret_wall.set_editor_property("grid_size_x", 2)
            secret_wall.set_editor_property("grid_size_y", 3)
            secret_wall.set_editor_property("grid_size_z", 2)
            secret_wall.set_editor_property("block_size", 150.0)
            if noise_mgr:
                secret_wall.set_editor_property("linked_noise_manager", noise_mgr)

        # 2) RIGHT/FORWARD BRANCH (Deep Crystal Chamber): Large 3D Diggable Wall Grid with unbreakable Bedrock outer shell!
        deep_grid = unreal.EditorLevelLibrary.spawn_actor_from_class(
            dig_cls,
            unreal.Vector(5400.0, 0.0, -420.0),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
        )
        if deep_grid:
            deep_grid.set_actor_label("Cave_DeepDiggableMine")
            deep_grid.set_editor_property("is_secret_passage_wall", False)
            deep_grid.set_editor_property("grid_size_x", 10)
            deep_grid.set_editor_property("grid_size_y", 8)
            deep_grid.set_editor_property("grid_size_z", 3)
            deep_grid.set_editor_property("block_size", 150.0)
            if noise_mgr:
                deep_grid.set_editor_property("linked_noise_manager", noise_mgr)
            if cart:
                deep_grid.set_editor_property("linked_minecart", cart)

    # Starter showcase absurd props in CentralHall (OldPrisonRadio + SF6Canister) so player can test Rust Harbor music & SF6 deep voice right away
    prop_cls = unreal.load_class(None, "/Script/RocketYard.CaveAbsurdPropActor")
    if prop_cls:
        radio = unreal.EditorLevelLibrary.spawn_actor_from_class(prop_cls, unreal.Vector(2550.0, 680.0, -240.0), unreal.Rotator(0.0, -30.0, 0.0))
        if radio:
            radio.set_actor_label("CaveProp_OldPrisonRadio")
            radio.set_editor_property("prop_type", unreal.CaveAbsurdPropType.OLD_PRISON_RADIO)
        sf6 = unreal.EditorLevelLibrary.spawn_actor_from_class(prop_cls, unreal.Vector(2720.0, 650.0, -240.0), unreal.Rotator(0.0, 15.0, 0.0))
        if sf6:
            sf6.set_actor_label("CaveProp_SF6Canister")
            sf6.set_editor_property("prop_type", unreal.CaveAbsurdPropType.SF6_CANISTER)

    # Secret Rocket Silo Passage behind the breakable Left Branch wall at Y-Junction (stays permanently open once dug!)
    # Default target matches K3's Secret Rocket Mine Silo +X tunnel mouth in Map_Island_Main: (5050, 11050, 180)
    silo_portal_cls = unreal.load_class(None, "/Script/RocketYard.CaveRocketSiloPortal")
    if silo_portal_cls:
        silo_exit = unreal.EditorLevelLibrary.spawn_actor_from_class(
            silo_portal_cls,
            unreal.Vector(2900.0, -1180.0, -280.0),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        )
        if silo_exit:
            silo_exit.set_actor_label("Cave_RocketSiloExitPortal")
            portal_mesh = meshes.get("SM_Cave_EntrancePortal")
            veil_mesh = meshes.get("SM_Cave_DarknessVeil")
            if portal_mesh:
                silo_exit.get_editor_property("portal_mesh").set_static_mesh(portal_mesh)
            if veil_mesh:
                silo_exit.get_editor_property("darkness_veil_mesh").set_static_mesh(veil_mesh)
            silo_exit.set_editor_property("is_return_to_cave_portal", False)
            # Coordinates of K3's Rocket Silo +X timber tunnel mouth in Map_Island_Main (PR #14)
            silo_exit.set_editor_property("target_world_location", unreal.Vector(5050.0, 11050.0, 180.0))
            silo_exit.set_editor_property("target_world_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0))
            spawn_point_light("RocketSiloPassage_Glow", (2900.0, -1040.0, -90.0), (1.0, 0.56, 0.18), 3.6, 950.0, cast_shadows=False)

    level_sys.save_current_level()
    unreal.log(f"[K2_Cave_Setup] Egimli ic magara haritasi kaydedildi: {interior_path}")
    return interior_path


def build_cave_test_map(meshes, interior_map_path):
    maps_dir = "/Game/Maps/TestMaps"
    ensure_dir(maps_dir)
    map_path = f"{maps_dir}/Map_Test_Cave"

    level_sys, world = reset_or_create_level(map_path)

    gm_bp = unreal.EditorAssetLibrary.load_asset("/Game/Blueprints/Core/BP_GM_PrisonIsland_MVP")
    if world and gm_bp and gm_bp.generated_class():
        world.get_world_settings().set_editor_property("default_game_mode", gm_bp.generated_class())

    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0, 0, 1200),
        unreal.Rotator(roll=0.0, pitch=-42.0, yaw=-35.0),
    )
    if sun:
        sun.set_actor_label("SunLight")
        try:
            sun.light_component.set_intensity(4.5)
        except Exception:
            pass
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 600)).set_actor_label("SkyLight")

    # Clamp Auto Exposure & Bloom globally across exterior + streamed interior
    ppv = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    if ppv:
        ppv.set_actor_label("CaveExposureControlPPV")
        ppv.set_editor_property("unbound", True)
        try:
            settings = ppv.get_editor_property("settings")
            settings.set_editor_property("override_auto_exposure_min_brightness", True)
            settings.set_editor_property("auto_exposure_min_brightness", 0.35)
            settings.set_editor_property("override_auto_exposure_max_brightness", True)
            settings.set_editor_property("auto_exposure_max_brightness", 1.40)
            settings.set_editor_property("override_bloom_intensity", True)
            settings.set_editor_property("bloom_intensity", 0.22)
            ppv.set_editor_property("settings", settings)
        except Exception as exc:
            unreal.log_warning(f"[K2_Cave_Setup] PostProcessVolume ayari uyarisi: {exc}")

    plane = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane:
        ground = spawn_mesh("OuterGround", plane, (-1800, 0, -2), (0, 0, 0))
        if ground:
            ground.set_actor_scale3d(unreal.Vector(30.0, 30.0, 1.0))

    # 8 PlayerStarts outside entrance (2 rows of 4)
    for i in range(8):
        row = i // 4
        col = i % 4
        px = -1400.0 - row * 220.0
        py = -300.0 + col * 200.0
        ps = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(px, py, 110.0), unreal.Rotator(0, 0, 0))
        if ps:
            ps.set_actor_label(f"PlayerStart_{i+1}")

    # Quota Dropoff chest near entrance
    dropoff_cls = unreal.load_class(None, "/Script/RocketYard.QuotaDropoffActor")
    if dropoff_cls:
        d = unreal.EditorLevelLibrary.spawn_actor_from_class(dropoff_cls, unreal.Vector(-1100, -450, 40), unreal.Rotator(0, 0, 0))
        if d:
            d.set_actor_label("QuotaDropoff_Cave")

    # Short exterior minecart rail entering the dark portal mouth
    spawn_mesh("Cave_Rail_Entrance", meshes.get("SM_Cave_RailStraight"), (-600, 0, 0))
    spawn_mesh("Cave_LanternPost_Exterior", meshes.get("SM_Cave_LanternPost"), (-920, -320, 0), (0, 0, 15))
    spawn_point_light("Cave_Light_Exterior", (-880, -320, 235), (1.0, 0.78, 0.50), 2.8, 950.0, cast_shadows=True)

    # Dark Cave Entrance Portal Actor (streams Map_Cave_Interior on entry)
    portal_cls = unreal.load_class(None, "/Script/RocketYard.CaveEntrancePortalActor")
    if portal_cls:
        portal = unreal.EditorLevelLibrary.spawn_actor_from_class(portal_cls, unreal.Vector(-600, 0, 0), unreal.Rotator(0, 0, 0))
        if portal:
            portal.set_actor_label("Cave_EntrancePortal")
            portal_mesh = meshes.get("SM_Cave_EntrancePortal")
            veil_mesh = meshes.get("SM_Cave_DarknessVeil")
            if portal_mesh:
                portal.get_editor_property("portal_mesh").set_static_mesh(portal_mesh)
            if veil_mesh:
                portal.get_editor_property("darkness_veil_mesh").set_static_mesh(veil_mesh)
            portal.set_editor_property("cave_interior_level_name", unreal.Name("Map_Cave_Interior"))
            portal.set_editor_property("enable_level_streaming", True)
            portal.set_editor_property("hide_veil_when_inside", True)
    else:
        spawn_mesh("Cave_EntrancePortal", meshes.get("SM_Cave_EntrancePortal"), (-600, 0, 0))

    # Attach Map_Cave_Interior as a dynamically streamed sublevel (not loaded until player enters)
    if world:
        try:
            streaming = None
            try:
                existing_levels = unreal.GameplayStatics.get_streaming_level(world, unreal.Name("Map_Cave_Interior"))
                if existing_levels:
                    streaming = existing_levels
            except Exception:
                pass
            if streaming is None:
                streaming = unreal.EditorLevelUtils.add_level_to_world(world, interior_map_path, unreal.LevelStreamingDynamic)
            if streaming:
                for prop_name in ("initially_loaded", "initially_visible"):
                    try:
                        streaming.set_editor_property(prop_name, False)
                    except Exception:
                        pass
                try:
                    streaming.set_should_be_loaded(False)
                    streaming.set_should_be_visible(False)
                except Exception:
                    pass
                unreal.log(f"[K2_Cave_Setup] Streaming sublevel hazir: {interior_map_path}")
        except Exception as exc:
            unreal.log_warning(f"[K2_Cave_Setup] Sublevel ekleme uyarisi: {exc}")

    # Rocket Silo Test Bay placed far from spawn (4500, 4500, 0) on its own platform so spawn only sees ONE cave entrance
    if plane:
        silo_floor = spawn_mesh("RocketSiloTestBay_Floor", plane, (4500.0, 4500.0, -2.0), (0.0, 0.0, 0.0))
        if silo_floor:
            silo_floor.set_actor_scale3d(unreal.Vector(14.0, 14.0, 1.0))

    rocket_cls = unreal.load_class(None, "/Script/RocketYard.RocketSiteBase")
    if rocket_cls:
        rocket_site = unreal.EditorLevelLibrary.spawn_actor_from_class(rocket_cls, unreal.Vector(4200.0, 4500.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
        if rocket_site:
            rocket_site.set_actor_label("RocketSite_SiloTestBay")

    silo_portal_cls = unreal.load_class(None, "/Script/RocketYard.CaveRocketSiloPortal")
    if silo_portal_cls:
        ret_portal = unreal.EditorLevelLibrary.spawn_actor_from_class(
            silo_portal_cls,
            unreal.Vector(4750.0, 4500.0, 0.0),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0),
        )
        if ret_portal:
            ret_portal.set_actor_label("Cave_RocketSiloReturnPortal")
            portal_mesh = meshes.get("SM_Cave_EntrancePortal")
            veil_mesh = meshes.get("SM_Cave_DarknessVeil")
            if portal_mesh:
                ret_portal.get_editor_property("portal_mesh").set_static_mesh(portal_mesh)
            if veil_mesh:
                ret_portal.get_editor_property("darkness_veil_mesh").set_static_mesh(veil_mesh)
            ret_portal.set_editor_property("is_return_to_cave_portal", True)
            ret_portal.set_editor_property("target_world_location", unreal.Vector(6820.0, 0.0, -320.0))
            ret_portal.set_editor_property("target_world_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=180.0))
            ret_portal.set_editor_property("cave_interior_level_name", unreal.Name("Map_Cave_Interior"))
            ret_portal.set_editor_property("stream_cave_on_return", True)

    try:
        level_sys.set_current_level_by_name("PersistentLevel")
    except Exception:
        pass
    level_sys.save_current_level()
    unreal.log(f"[K2_Cave_Setup] 8 oyunculu dis magara + streaming haritasi kaydedildi: {map_path}")


if __name__ == "__main__":
    loaded_meshes = import_cave_meshes()
    import_cave_audio()
    create_cave_widgets_and_bind_controller()
    interior_path = build_cave_interior_map(loaded_meshes)
    build_cave_test_map(loaded_meshes, interior_path)
    unreal.log("[K2_Cave_Setup] Magara modelleri, WASD/stream portali, egimli ic mekan ve Map_Test_Cave hazir.")
