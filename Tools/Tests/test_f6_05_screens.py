# F6-05 - Verify loss screen (bEscaped=False), escape screen (bEscaped=True), and connection error modal in 2P PIE.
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


def server_client_pc():
    host_pawn = T.pawn(0)
    for p in T.actors(0, unreal.CH_Prisoner):
        if p != host_pawn:
            return p.get_controller()
    return None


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


steps = [
    (1.5, s_open_loss_screen),
    (0.8, s_verify_loss_screen),
    (0.5, s_open_escape_screen),
    (0.6, s_verify_escape_screen),
    (0.5, s_open_connection_error),
    (0.6, s_verify_connection_error),
]
T.run("f6_05_screens", steps)
