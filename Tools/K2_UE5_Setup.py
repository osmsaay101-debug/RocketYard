import os
import unreal


DATA_TABLES = [
    ("DT_DailyQuotas.csv", "DT_DailyQuotas", "/Script/RocketYard.DailyQuotaRow"),
    ("DT_NightBoats.csv", "DT_NightBoats", "/Script/RocketYard.NightBoatRow"),
    ("DT_BlackMarket.csv", "DT_BlackMarket", "/Script/RocketYard.BlackMarketItemRow"),
    ("DT_RocketParts.csv", "DT_RocketParts", "/Script/RocketYard.RocketPartRow"),
]

WIDGET_BLUEPRINTS = [
    ("WBP_MainMenu", "/Script/RocketYard.WBP_MainMenuBase", "main_menu_class"),
    ("WBP_MainHUD", "/Script/RocketYard.WBP_MainHUDBase", "main_hud_class"),
    ("WBP_ChoicePrompt", "/Script/RocketYard.WBP_ChoicePromptBase", "choice_prompt_class"),
    ("WBP_DetectorMiniGame", "/Script/RocketYard.WBP_DetectorMiniGameBase", "detector_mini_game_class"),
    ("WBP_WorkMiniGame", "/Script/RocketYard.WBP_WorkMiniGameBase", "work_mini_game_class"),
    ("WBP_NightBoatTrade", "/Script/RocketYard.WBP_NightBoatTradeBase", "night_boat_trade_class"),
    ("WBP_BlackMarket", "/Script/RocketYard.WBP_BlackMarketBase", "black_market_class"),
    ("WBP_RocketAssembly", "/Script/RocketYard.WBP_RocketAssemblyBase", "rocket_assembly_class"),
    ("WBP_MatchEnd", "/Script/RocketYard.WBP_MatchEndBase", "match_end_class"),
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


def create_or_load_bp(folder, name, parent_cls):
    asset_path = f"{folder}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
        return unreal.EditorAssetLibrary.load_asset(asset_path)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_cls)
    bp = asset_tools.create_asset(name, folder, None, factory)
    if bp:
        unreal.log(f"[K2_UE5_Setup] Olusturuldu: {asset_path}")
    return bp


def import_k2_datatables():
    project_dir = unreal.Paths.project_dir()
    csv_dir = os.path.join(project_dir, "Content", "Data")
    dest_path = "/Game/Data"
    ensure_dir(dest_path)

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []

    for csv_filename, asset_name, struct_path in DATA_TABLES:
        csv_file = os.path.join(csv_dir, csv_filename)
        if not os.path.exists(csv_file):
            unreal.log_warning(f"[K2_UE5_Setup] CSV bulunamadi: {csv_file}")
            continue

        row_struct = unreal.load_object(None, struct_path)
        if not row_struct:
            unreal.log_error(f"[K2_UE5_Setup] RowStruct bulunamadi: {struct_path}")
            continue

        factory = unreal.CSVImportFactory()
        factory.automated_import_settings.import_type = unreal.CSVImportType.ECSV_DATA_TABLE
        factory.automated_import_settings.import_row_struct = row_struct

        task = unreal.AssetImportTask()
        task.filename = csv_file
        task.destination_path = dest_path
        task.destination_name = asset_name
        task.replace_existing = True
        task.automated = True
        task.save = True
        task.factory = factory
        tasks.append(task)

    if tasks:
        asset_tools.import_asset_tasks(tasks)
        unreal.log("[K2_UE5_Setup] 4 DataTable varligi /Game/Data/ altina aktarildi.")


def create_widget_blueprints():
    ui_dir = "/Game/UI"
    ensure_dir(ui_dir)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    created_widgets = {}

    dt_boats = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_NightBoats")
    dt_market = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_BlackMarket")

    for wb_name, parent_path, controller_prop in WIDGET_BLUEPRINTS:
        asset_path = f"{ui_dir}/{wb_name}"
        wb = None
        if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            wb = unreal.EditorAssetLibrary.load_asset(asset_path)
            unreal.log(f"[K2_UE5_Setup] Zaten var: {asset_path}")
        else:
            parent_cls = unreal.load_class(None, parent_path)
            if not parent_cls:
                unreal.log_error(f"[K2_UE5_Setup] Widget parent class yuklenemedi: {parent_path}")
                continue

            factory = unreal.WidgetBlueprintFactory()
            factory.set_editor_property("parent_class", parent_cls)
            wb = asset_tools.create_asset(wb_name, ui_dir, None, factory)
            if wb:
                unreal.log(f"[K2_UE5_Setup] Olusturuldu: {asset_path} (Parent: {parent_path})")

        if wb:
            compile_and_save_bp(wb)
            gen_cls = wb.generated_class()
            if gen_cls:
                cdo = unreal.get_default_object(gen_cls)
                if cdo and wb_name == "WBP_NightBoatTrade" and dt_boats:
                    cdo.set_editor_property("night_boats_data_table", dt_boats)
                    compile_and_save_bp(wb)
                elif cdo and wb_name == "WBP_BlackMarket" and dt_market:
                    cdo.set_editor_property("black_market_data_table", dt_market)
                    compile_and_save_bp(wb)
                created_widgets[controller_prop] = gen_cls

    return created_widgets


def create_k2_controller_blueprint(widget_classes):
    player_dir = "/Game/Blueprints/Player"
    ensure_dir(player_dir)

    cpp_cls = unreal.load_class(None, "/Script/RocketYard.PC_PrisonerController_K2")
    if not cpp_cls:
        unreal.log_error("[K2_UE5_Setup] /Script/RocketYard.PC_PrisonerController_K2 yuklenemedi.")
        return None

    pc_bp = create_or_load_bp(player_dir, "BP_PrisonerController_K2", cpp_cls)
    if pc_bp:
        compile_and_save_bp(pc_bp)
        cdo = unreal.get_default_object(pc_bp.generated_class())
        if cdo:
            for prop_name, widget_cls in widget_classes.items():
                cdo.set_editor_property(prop_name, widget_cls)
        compile_and_save_bp(pc_bp)
        unreal.log("[K2_UE5_Setup] BP_PrisonerController_K2 uzerine 9 Widget sinifi baglandi.")
        return pc_bp.generated_class()
    return None


def make_inventory_item(item_id, display_name, category, base_val, quota_val):
    item = unreal.InventoryItemData()
    item.set_editor_property("item_id", item_id)
    item.set_editor_property("display_name", display_name)
    item.set_editor_property("category", category)
    item.set_editor_property("base_value", base_val)
    item.set_editor_property("quota_value", quota_val)
    item.set_editor_property("quantity", 1)
    return item


def create_workstation_blueprints():
    ws_dir = "/Game/Blueprints/WorkStations"
    ensure_dir(ws_dir)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    station_names = ["BP_WoodNode", "BP_MineRock", "BP_FarmPlot", "BP_FishingSpot", "BP_WorkNode_Base"]
    for name in station_names:
        p = f"{ws_dir}/{name}"
        if unreal.EditorAssetLibrary.does_asset_exist(p):
            unreal.EditorAssetLibrary.delete_asset(p)
    unreal.SystemLibrary.collect_garbage()

    cpp_base_cls = unreal.load_class(None, "/Script/RocketYard.WorkNode_K2")
    if not cpp_base_cls:
        unreal.log_error("[K2_UE5_Setup] /Script/RocketYard.WorkNode_K2 yuklenemedi.")
        return {}

    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", cpp_base_cls)
    base_bp = asset_tools.create_asset("BP_WorkNode_Base", ws_dir, None, factory)
    if not base_bp:
        return {}
    compile_and_save_bp(base_bp)

    base_gen_cls = base_bp.generated_class()
    if not base_gen_cls:
        unreal.log_error("[K2_UE5_Setup] BP_WorkNode_Base generated_class bos.")
        return {}

    stations = [
        ("BP_WoodNode", unreal.WorkJobType.WOODCUTTING, "Wood", "Odun", "GoldPouch", "Altin Kesesi", 300, "/Game/Art/LowPoly/SM_PineTree"),
        ("BP_MineRock", unreal.WorkJobType.MINING, "Stone", "Tas", "Diamond", "Kacak Elmas", 500, "/Game/Art/LowPoly/SM_MineRock"),
        ("BP_FarmPlot", unreal.WorkJobType.FARMING, "Hay", "Saman", "ContrabandHerb", "Kacak Bitki", 400, "/Game/Art/LowPoly/SM_FarmPlot"),
        ("BP_FishingSpot", unreal.WorkJobType.FISHING, "Fish", "Balik", "RarePearl", "Nadir Inci", 450, "/Game/Art/LowPoly/SM_FishingPier"),
    ]

    station_classes = {}
    for bp_name, job_enum, item_id, display_name, contra_id, contra_name, contra_val, mesh_path in stations:
        child_factory = unreal.BlueprintFactory()
        child_factory.set_editor_property("parent_class", base_gen_cls)
        child_bp = asset_tools.create_asset(bp_name, ws_dir, None, child_factory)
        if child_bp:
            compile_and_save_bp(child_bp)
            cdo = unreal.get_default_object(child_bp.generated_class())
            if cdo:
                cdo.set_editor_property("job_type", job_enum)
                cdo.set_editor_property("normal_drop", make_inventory_item(item_id, display_name, unreal.ItemCategory.LEGAL_QUOTA, 0, 1))
                cdo.set_editor_property("contraband_drops", [make_inventory_item(contra_id, contra_name, unreal.ItemCategory.CONTRABAND, contra_val, 3)])

                mesh_asset = unreal.EditorAssetLibrary.load_asset(mesh_path)
                if mesh_asset:
                    mesh_comp = cdo.get_editor_property("station_mesh")
                    if mesh_comp:
                        mesh_comp.set_static_mesh(mesh_asset)
                        unreal.log(f"[K2_UE5_Setup] Mesh baglandi: {bp_name} -> {mesh_path}")
                else:
                    unreal.log_warning(f"[K2_UE5_Setup] Mesh bulunamadi: {mesh_path}")

            compile_and_save_bp(child_bp)
            station_classes[bp_name] = child_bp.generated_class()
            unreal.log(f"[K2_UE5_Setup] Olusturuldu: {ws_dir}/{bp_name}")

    return station_classes


def create_mvp_core_blueprints(widget_classes, prisoner_pc_cls):
    core_dir = "/Game/Blueprints/Core"
    ensure_dir(core_dir)

    dt_quotas = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_DailyQuotas")
    dt_boats = unreal.EditorAssetLibrary.load_asset("/Game/Data/DT_NightBoats")

    # 1. Menu PlayerController BP
    menu_pc_cls = None
    cpp_menu_pc = unreal.load_class(None, "/Script/RocketYard.PC_MainMenuController_K2")
    if cpp_menu_pc:
        menu_pc_bp = create_or_load_bp(core_dir, "BP_PC_MainMenu_K2", cpp_menu_pc)
        if menu_pc_bp:
            compile_and_save_bp(menu_pc_bp)
            cdo = unreal.get_default_object(menu_pc_bp.generated_class())
            if cdo and "main_menu_class" in widget_classes:
                cdo.set_editor_property("main_menu_class", widget_classes["main_menu_class"])
            compile_and_save_bp(menu_pc_bp)
            menu_pc_cls = menu_pc_bp.generated_class()

    # 2. Menu GameMode BP
    gm_menu_cls = None
    cpp_menu_gm = unreal.load_class(None, "/Script/RocketYard.GM_MainMenu_K2")
    if cpp_menu_gm:
        gm_menu_bp = create_or_load_bp(core_dir, "BP_GM_MainMenu_K2", cpp_menu_gm)
        if gm_menu_bp:
            compile_and_save_bp(gm_menu_bp)
            cdo = unreal.get_default_object(gm_menu_bp.generated_class())
            if cdo and menu_pc_cls:
                cdo.set_editor_property("player_controller_class", menu_pc_cls)
            compile_and_save_bp(gm_menu_bp)
            gm_menu_cls = gm_menu_bp.generated_class()
            unreal.log("[K2_UE5_Setup] BP_GM_MainMenu_K2 hazir.")

    # 3. Island MVP GameMode BP
    gm_mvp_cls = None
    cpp_island_gm = unreal.load_class(None, "/Script/RocketYard.GM_PrisonIsland")
    if cpp_island_gm:
        gm_mvp_bp = create_or_load_bp(core_dir, "BP_GM_PrisonIsland_MVP", cpp_island_gm)
        if gm_mvp_bp:
            compile_and_save_bp(gm_mvp_bp)
            cdo = unreal.get_default_object(gm_mvp_bp.generated_class())
            if cdo:
                if prisoner_pc_cls:
                    cdo.set_editor_property("player_controller_class", prisoner_pc_cls)
                if dt_quotas:
                    cdo.set_editor_property("daily_quotas_table", dt_quotas)
                if dt_boats:
                    cdo.set_editor_property("night_boats_table", dt_boats)
            compile_and_save_bp(gm_mvp_bp)
            gm_mvp_cls = gm_mvp_bp.generated_class()
            unreal.log("[K2_UE5_Setup] BP_GM_PrisonIsland_MVP hazir.")

    return gm_menu_cls, gm_mvp_cls


def create_mvp_maps(gm_menu_cls, gm_mvp_cls, station_classes):
    maps_dir = "/Game/Maps/TestMaps"
    ensure_dir(maps_dir)
    level_sys = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ue_sys = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

    # 1. Map_MainMenu
    menu_map = f"{maps_dir}/Map_MainMenu"
    level_sys.new_level(menu_map)
    world = ue_sys.get_editor_world()
    if world and gm_menu_cls:
        world.get_world_settings().set_editor_property("default_game_mode", gm_menu_cls)
    level_sys.save_current_level()
    unreal.log(f"[K2_UE5_Setup] Kaydedildi: {menu_map}")

    # 2. Map_Test_K2 (MVP Sandbox with all stations and island actors)
    test_map = f"{maps_dir}/Map_Test_K2"
    level_sys.new_level(test_map)
    world = ue_sys.get_editor_world()
    if world and gm_mvp_cls:
        world.get_world_settings().set_editor_property("default_game_mode", gm_mvp_cls)

    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 800), unreal.Rotator(-45, -35, 0)).set_actor_label("SunLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500)).set_actor_label("SkyLight")
    unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 120), unreal.Rotator(0, 0, 0)).set_actor_label("PlayerStart")

    plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
    if plane_mesh:
        floor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        floor.set_actor_label("SandboxFloor")
        floor.static_mesh_component.set_static_mesh(plane_mesh)
        floor.set_actor_scale3d(unreal.Vector(50.0, 50.0, 1.0))

    # Spawn 4 WorkStations in front of player
    station_spawns = [
        ("BP_WoodNode", unreal.Vector(600, -450, 0)),
        ("BP_MineRock", unreal.Vector(600, -150, 0)),
        ("BP_FarmPlot", unreal.Vector(600, 150, 0)),
        ("BP_FishingSpot", unreal.Vector(600, 450, 0)),
    ]
    for name, loc in station_spawns:
        cls = station_classes.get(name)
        if cls:
            actor = unreal.EditorLevelLibrary.spawn_actor_from_class(cls, loc, unreal.Rotator(0, 0, 0))
            if actor:
                actor.set_actor_label(name)

    # Spawn K1 core island actors so every system can be tested in Map_Test_K2
    cpp_spawns = [
        ("QuotaDropoff", "/Script/RocketYard.QuotaDropoffActor", unreal.Vector(300, -300, 60)),
        ("DetectorGate", "/Script/RocketYard.BridgeDetectorGate", unreal.Vector(300, 300, 60)),
        ("PirateBoat", "/Script/RocketYard.PirateBoatBase", unreal.Vector(1100, -300, 60)),
        ("BlackMarketShip", "/Script/RocketYard.BlackMarketShipBase", unreal.Vector(1100, 0, 60)),
        ("RocketSite", "/Script/RocketYard.RocketSiteBase", unreal.Vector(1100, 300, 60)),
    ]
    for label, cls_path, loc in cpp_spawns:
        cls = unreal.load_class(None, cls_path)
        if cls:
            actor = unreal.EditorLevelLibrary.spawn_actor_from_class(cls, loc, unreal.Rotator(0, 0, 0))
            if actor:
                actor.set_actor_label(label)

    level_sys.save_current_level()
    unreal.log(f"[K2_UE5_Setup] Kaydedildi: {test_map}")


if __name__ == "__main__":
    import_k2_datatables()
    widgets = create_widget_blueprints()
    prisoner_pc_cls = create_k2_controller_blueprint(widgets)
    station_classes = create_workstation_blueprints()
    gm_menu_cls, gm_mvp_cls = create_mvp_core_blueprints(widgets, prisoner_pc_cls)
    create_mvp_maps(gm_menu_cls, gm_mvp_cls, station_classes)
    unreal.log("[K2_UE5_Setup] Tum K2 MVP varliklari, GameMode'lar ve test haritalari hazir.")
