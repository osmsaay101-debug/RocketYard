# F6-05 - Verify loss screen (bEscaped=False), escape screen (bEscaped=True), connection error modal,
# and main-menu load-save UI (disabled without save, enabled on standalone menu with save, summary text) in 2P PIE.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T


def find_user_widget(k, cls):
    w = T.world(k)
    found = []
    for u in unreal.ObjectIterator(cls):
        try:
            if u.get_world() == w and "Default__" not in u.get_name():
                found.append(u)
        except Exception:
            pass
    on_screen = [u for u in found if u.is_in_viewport()]
    return (on_screen or found or [None])[0]


def find_lobby_sub(k):
    w = T.world(k)
    for sub in unreal.ObjectIterator(unreal.SteamLobbySubsystem):
        try:
            if sub.get_world() == w and "Default__" not in sub.get_name():
                return sub
        except Exception:
            pass
    return None


def save_sub(k):
    return unreal.RY_SaveSubsystem.get_save_subsystem(T.world(k))


def s_open_loss_screen():
    reason = "3 gün üst üste kota tutmadı!"
    T.pc(0).client_on_match_ended(False, reason)
    T.pc(1).client_on_match_ended(False, reason)


def s_verify_loss_screen():
    host_me = find_user_widget(0, unreal.WBP_MatchEndBase)
    cli_me = T.pc(1).get_top_window() or find_user_widget(1, unreal.WBP_MatchEndBase)
    T.check("host MatchEnd visible for loss", bool(host_me and host_me.is_in_viewport()))
    T.check("client MatchEnd visible for loss", bool(cli_me and cli_me.is_in_viewport()))

    if host_me:
        title = T.text(0, "Txt_ResultTitle", host_me) or ""
        reason = T.text(0, "Txt_ResultReason", host_me) or ""
        btn_ret = T.widget(0, "Btn_ReturnToMenu", host_me)
        ret_lbl = ""
        if btn_ret:
            child = btn_ret.get_child_at(0)
            ret_lbl = str(child.get_text()) if child else ""
        T.log("host loss screen: title='%s' reason='%s' return_btn='%s'" % (title, reason, ret_lbl))
        T.check("loss title is KAYBETTİNİZ", title == "KAYBETTİNİZ", title)
        T.check("loss reason matches", "kota tutmad" in reason, reason)
        T.check("return button text is Menüye Dön", "Men" in ret_lbl and "n" in ret_lbl, ret_lbl)
        T.check("PlayAgain visible on host", T.shown(0, "Btn_PlayAgain", host_me))

    if cli_me:
        cli_title = T.text(1, "Txt_ResultTitle", cli_me) or ""
        T.check("client loss title is KAYBETTİNİZ", cli_title == "KAYBETTİNİZ", cli_title)
        T.check("PlayAgain collapsed on client", not T.shown(1, "Btn_PlayAgain", cli_me))

    T.shot(0, "loss_screen")


def s_open_escape_screen():
    host_me = find_user_widget(0, unreal.WBP_MatchEndBase)
    if host_me:
        host_me.remove_from_parent()
    T.pc(0).client_on_match_ended(True, "Roketle adadan başarıyla kaçtın!")


def s_verify_escape_screen():
    host_me = find_user_widget(0, unreal.WBP_MatchEndBase)
    T.check("host MatchEnd visible for escape", bool(host_me and host_me.is_in_viewport()))
    if host_me:
        title = T.text(0, "Txt_ResultTitle", host_me) or ""
        T.log("host escape screen: title='%s'" % title)
        T.check("escape title preserved (ADADAN KAÇTIN!)", "ADADAN KA" in title, title)
    T.shot(0, "escape_screen")


def s_open_connection_error():
    host_me = find_user_widget(0, unreal.WBP_MatchEndBase)
    if host_me:
        host_me.remove_from_parent()
    T.pc(0).open_main_menu()
    sub = find_lobby_sub(0)
    if sub:
        sub.on_disconnect_error.broadcast("Bağlantı zaman aşımı")


def s_verify_connection_error():
    err = find_user_widget(0, unreal.WBP_ConnectionError)
    T.check("ConnectionError modal visible", bool(err and err.is_in_viewport()))
    if err:
        reason = T.text(0, "Txt_ErrorReason", err) or ""
        T.check("ConnectionError shows Bağlantı zaman aşımı", "zaman a" in reason, reason)
    T.shot(0, "connection_error_timeout")


def s_prepare_no_save():
    err = find_user_widget(0, unreal.WBP_ConnectionError)
    if err:
        err.dismiss_error()
    sub = save_sub(0)
    if sub:
        sub.delete_save()
    menu = find_user_widget(0, unreal.WBP_MainMenuBase)
    if menu:
        menu.remove_from_parent()
    T.pc(0).open_main_menu()


def s_verify_no_save():
    menu = find_user_widget(0, unreal.WBP_MainMenuBase)
    T.check("MainMenu open with no save", bool(menu and menu.is_in_viewport()))
    if menu:
        btn = T.widget(0, "Btn_LoadSave", menu)
        summary = T.text(0, "Txt_SaveSummary", menu) or ""
        T.log("no-save summary='%s' enabled=%s" % (summary, btn.get_is_enabled() if btn else None))
        T.check("Btn_LoadSave disabled without save", bool(btn and not btn.get_is_enabled()))
        T.check("Txt_SaveSummary says Kayıtlı oyun yok.", "Kay" in summary and "yok" in summary, summary)
    T.shot(0, "menu_no_save")


def s_create_save_and_reopen():
    T.gm().contribute_to_shared_vault(250)
    ok = bool(T.gm().save_island_now())
    T.check("GM SaveIslandNow succeeded", ok)
    sub = save_sub(0)
    T.check("SaveSubsystem HasSave() is True", bool(sub and sub.has_save()))

    menu = find_user_widget(0, unreal.WBP_MainMenuBase)
    if menu:
        menu.remove_from_parent()
    T.pc(0).open_main_menu()

    # Also close any leftover MatchEnd on client and open menu (connected) to verify client cannot load save
    cli_me = find_user_widget(1, unreal.WBP_MatchEndBase)
    if cli_me:
        cli_me.remove_from_parent()
    T.pc(1).open_main_menu()


def s_verify_with_save():
    menu0 = find_user_widget(0, unreal.WBP_MainMenuBase)
    if menu0:
        summary = T.text(0, "Txt_SaveSummary", menu0) or ""
        T.log("with-save summary='%s'" % summary)
        T.check("Txt_SaveSummary shows Day/Vault/Rocket",
                ("n 1" in summary or "Gun 1" in summary) and "Kasa: $" in summary and "Roket:" in summary,
                summary)
    menu1 = find_user_widget(1, unreal.WBP_MainMenuBase)
    if menu1:
        btn1 = T.widget(1, "Btn_LoadSave", menu1)
        T.check("Btn_LoadSave disabled on joined client", bool(btn1 and not btn1.get_is_enabled()))
    T.shot(0, "menu_with_save")

    # Drop client to standalone Map_MainMenu to verify Btn_LoadSave becomes enabled for standalone host
    srv_sub = find_lobby_sub(0)
    if srv_sub:
        srv_sub.debug_simulate_host_shutdown()


def client_on_standalone_menu():
    w = T.world(1)
    if not w:
        return False
    if "Map_MainMenu" not in str(T.G.get_current_level_name(w, True)):
        return False
    m = find_user_widget(1, unreal.WBP_MainMenuBase)
    return bool(m and m.is_in_viewport())


def s_verify_standalone_load_button():
    err = find_user_widget(1, unreal.WBP_ConnectionError)
    if err:
        err.dismiss_error()
    menu = find_user_widget(1, unreal.WBP_MainMenuBase)
    T.check("standalone Map_MainMenu open", bool(menu and menu.is_in_viewport()))
    if menu:
        btn = T.widget(1, "Btn_LoadSave", menu)
        summary = T.text(1, "Txt_SaveSummary", menu) or ""
        T.log("standalone menu Btn_LoadSave enabled=%s summary='%s'" % (btn.get_is_enabled() if btn else None, summary))
        T.check("Btn_LoadSave enabled on standalone main menu when save exists", bool(btn and btn.get_is_enabled()))
        T.check("standalone menu shows save summary", "Kasa: $" in summary, summary)

    # Clean up test save slot
    sub = save_sub(0)
    if sub:
        sub.delete_save()


steps = [
    (1.5, s_open_loss_screen),
    (0.8, s_verify_loss_screen),
    (0.5, s_open_escape_screen),
    (0.6, s_verify_escape_screen),
    (0.5, s_open_connection_error),
    (0.6, s_verify_connection_error),
    (0.4, s_prepare_no_save),
    (0.5, s_verify_no_save),
    (0.4, s_create_save_and_reopen),
    (0.6, s_verify_with_save),
    ("until", 20.0, client_on_standalone_menu, "client reaches standalone Map_MainMenu"),
    (0.8, s_verify_standalone_load_button),
]
T.run("f6_05_screens", steps)
