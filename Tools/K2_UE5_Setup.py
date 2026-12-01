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
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    pc_path = f"{player_dir}/BP_PrisonerController_K2"
    pc_bp = None
    if unreal.EditorAssetLibrary.does_asset_exist(pc_path):
        pc_bp = unreal.EditorAssetLibrary.load_asset(pc_path)
        unreal.log(f"[K2_UE5_Setup] Zaten var: {pc_path}")
    else:
        cpp_cls = unreal.load_class(None, "/Script/RocketYard.PC_PrisonerController_K2")
        if not cpp_cls:
            unreal.log_error("[K2_UE5_Setup] /Script/RocketYard.PC_PrisonerController_K2 yuklenemedi.")
            return
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", cpp_cls)
        pc_bp = asset_tools.create_asset("BP_PrisonerController_K2", player_dir, None, factory)
        if pc_bp:
            unreal.log(f"[K2_UE5_Setup] Olusturuldu: {pc_path}")

    if pc_bp:
        compile_and_save_bp(pc_bp)
        cdo = unreal.get_default_object(pc_bp.generated_class())
        if cdo:
            for prop_name, widget_cls in widget_classes.items():
                cdo.set_editor_property(prop_name, widget_cls)
        compile_and_save_bp(pc_bp)
        unreal.log("[K2_UE5_Setup] BP_PrisonerController_K2 uzerine 8 Widget sinifi baglandi.")


def create_workstation_blueprints():
    ws_dir = "/Game/Blueprints/WorkStations"
    ensure_dir(ws_dir)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    base_asset_path = f"{ws_dir}/BP_WorkNode_Base"
    base_bp = None
    if unreal.EditorAssetLibrary.does_asset_exist(base_asset_path):
        base_bp = unreal.EditorAssetLibrary.load_asset(base_asset_path)
        unreal.log(f"[K2_UE5_Setup] Zaten var: {base_asset_path}")
    else:
        cpp_base_cls = unreal.load_class(None, "/Script/RocketYard.WorkNodeBase")
        if not cpp_base_cls:
            unreal.log_error("[K2_UE5_Setup] /Script/RocketYard.WorkNodeBase yuklenemedi.")
            return
        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", cpp_base_cls)
        base_bp = asset_tools.create_asset("BP_WorkNode_Base", ws_dir, None, factory)
        if base_bp:
            compile_and_save_bp(base_bp)
            unreal.log(f"[K2_UE5_Setup] Olusturuldu: {base_asset_path}")

    if not base_bp:
        return

    base_gen_cls = base_bp.generated_class()
    if not base_gen_cls:
        unreal.log_error("[K2_UE5_Setup] BP_WorkNode_Base generated_class bos.")
        return

    stations = [
        ("BP_WoodNode", unreal.WorkJobType.WOODCUTTING, "Wood", "Odun"),
        ("BP_MineRock", unreal.WorkJobType.MINING, "Stone", "Tas"),
        ("BP_FarmPlot", unreal.WorkJobType.FARMING, "Hay", "Saman"),
        ("BP_FishingSpot", unreal.WorkJobType.FISHING, "Fish", "Balik"),
    ]

    for bp_name, job_enum, item_id, display_name in stations:
        asset_path = f"{ws_dir}/{bp_name}"
        if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            unreal.log(f"[K2_UE5_Setup] Zaten var: {asset_path}")
            continue

        factory = unreal.BlueprintFactory()
        factory.set_editor_property("parent_class", base_gen_cls)
        child_bp = asset_tools.create_asset(bp_name, ws_dir, None, factory)
        if child_bp:
            compile_and_save_bp(child_bp)
            cdo = unreal.get_default_object(child_bp.generated_class())
            if cdo:
                cdo.set_editor_property("job_type", job_enum)
                drop = cdo.get_editor_property("normal_drop")
                drop.set_editor_property("item_id", item_id)
                drop.set_editor_property("display_name", display_name)
                drop.set_editor_property("category", unreal.ItemCategory.LEGAL_QUOTA)
                drop.set_editor_property("quota_value", 1)
                drop.set_editor_property("quantity", 1)
                cdo.set_editor_property("normal_drop", drop)
            compile_and_save_bp(child_bp)
            unreal.log(f"[K2_UE5_Setup] Olusturuldu: {asset_path} ({item_id})")


if __name__ == "__main__":
    import_k2_datatables()
    widgets = create_widget_blueprints()
    create_k2_controller_blueprint(widgets)
    create_workstation_blueprints()
    unreal.log("[K2_UE5_Setup] Tum K2 DataTable, Widget, Controller ve WorkStation varliklari hazir.")
