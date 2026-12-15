import unreal


def main():
    menu_path = "/Game/UI/WBP_MainMenu"
    menu_bp = unreal.EditorAssetLibrary.load_asset(menu_path)
    if menu_bp:
        ok_m = unreal.WBP_MainMenuBase.populate_designer_template(menu_bp)
        unreal.BlueprintEditorLibrary.compile_blueprint(menu_bp)
        unreal.EditorAssetLibrary.save_asset(menu_path, only_if_is_dirty=False)
        unreal.log(f"UMG_MAINMENU_OK ok={ok_m}")

    admin_path = "/Game/UI/WBP_AdminPanel"
    if unreal.EditorAssetLibrary.does_asset_exist(admin_path):
        admin_bp = unreal.EditorAssetLibrary.load_asset(admin_path)
    else:
        factory = unreal.WidgetBlueprintFactory()
        factory.set_editor_property("parent_class", unreal.load_class(None, "/Script/RocketYard.WBP_AdminPanel"))
        admin_bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("WBP_AdminPanel", "/Game/UI", unreal.WidgetBlueprint, factory)

    if admin_bp:
        ok_a = unreal.WBP_AdminPanel.populate_designer_template(admin_bp)
        unreal.BlueprintEditorLibrary.compile_blueprint(admin_bp)
        unreal.EditorAssetLibrary.save_asset(admin_path, only_if_is_dirty=False)
        unreal.log(f"UMG_ADMIN_OK ok={ok_a}")


if __name__ == "__main__":
    main()
