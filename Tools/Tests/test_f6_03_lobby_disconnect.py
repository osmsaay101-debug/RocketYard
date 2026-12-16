# F6-03 - SteamLobbySubsystem disconnect handling, seamless travel, and lobby join buttons.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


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


def lobby_sub(k):
    w = T.world(k)
    for sub in unreal.ObjectIterator(unreal.SteamLobbySubsystem):
        try:
            if sub.get_world() == w and "Default__" not in sub.get_name():
                return sub
        except Exception:
            pass
    gi = T.G.get_game_instance(w)
    for sub in unreal.ObjectIterator(unreal.SteamLobbySubsystem):
        try:
            if sub.get_outer() == gi and "Default__" not in sub.get_name():
                return sub
        except Exception:
            pass
    return None


def s_check_initial():
    seamless = bool(T.gm().get_editor_property("use_seamless_travel"))
    T.check("GM_PrisonIsland bUseSeamlessTravel is enabled", seamless)

    # ENetworkFailure: ConnectionLost=3, ConnectionTimeout=4, FailureReceived=5
    r_lost = str(unreal.SteamLobbySubsystem.format_network_failure_reason(3, "Connection lost"))
    r_timeout = str(unreal.SteamLobbySubsystem.format_network_failure_reason(4, "Timed out"))
    r_full = str(unreal.SteamLobbySubsystem.format_network_failure_reason(5, "Server is full"))
    T.log("failure messages: lost='%s' timeout='%s' full='%s'" % (r_lost, r_timeout, r_full))
    T.check("ConnectionLost maps to Host ayrıldı", "Host ayr" in r_lost)
    T.check("ConnectionTimeout maps to Bağlantı zaman aşımı", "zaman a" in r_timeout)
    T.check("Full error maps to Sunucu dolu", "Sunucu dolu" in r_full)

    srv_sub = lobby_sub(0)
    T.check("server SteamLobbySubsystem found", srv_sub is not None)
    if srv_sub:
        T.log("simulating host shutdown via Debug_SimulateHostShutdown()")
        srv_sub.debug_simulate_host_shutdown()


def client_on_menu_with_error():
    w = T.world(1)
    if not w:
        return False
    map_name = str(T.G.get_current_level_name(w, True))
    if "Map_MainMenu" not in map_name:
        return False
    menu = find_user_widget(1, unreal.WBP_MainMenuBase)
    err = find_user_widget(1, unreal.WBP_ConnectionError)
    return bool(menu and menu.is_in_viewport() and err and err.is_in_viewport())


def s_verify_disconnect_menu():
    w = T.world(1)
    map_name = str(T.G.get_current_level_name(w, True))
    T.check("client returned to Map_MainMenu (%s)" % map_name, "Map_MainMenu" in map_name)

    menu = find_user_widget(1, unreal.WBP_MainMenuBase)
    err = find_user_widget(1, unreal.WBP_ConnectionError)
    T.check("MainMenu widget is visible on client", bool(menu and menu.is_in_viewport()))
    T.check("ConnectionError modal is visible on client", bool(err and err.is_in_viewport()))

    if menu:
        btn_friend = T.widget(1, "Btn_JoinLobby", menu)
        btn_public = T.widget(1, "Btn_JoinPublicLobby", menu)
        T.check("MainMenu has separate Btn_JoinLobby and Btn_JoinPublicLobby",
                bool(btn_friend and btn_public))

    if err:
        reason_txt = T.text(1, "Txt_ErrorReason", err) or ""
        T.log("ConnectionError Txt_ErrorReason='%s'" % reason_txt)
        T.check("ConnectionError shows Host ayrıldı", "Host ayr" in reason_txt)

    cli_sub = lobby_sub(1)
    if cli_sub:
        T.check("subsystem stores pending disconnect error", bool(cli_sub.has_pending_disconnect_error()))
        T.check("subsystem pending reason is Host ayrıldı",
                "Host ayr" in str(cli_sub.get_pending_disconnect_reason()))


def s_dismiss_error():
    err = find_user_widget(1, unreal.WBP_ConnectionError)
    if err:
        T.press(1, "Btn_ErrorOk", err)
    cli_sub = lobby_sub(1)
    err_after = find_user_widget(1, unreal.WBP_ConnectionError)
    T.check("ConnectionError dismissed on OK click", not (err_after and err_after.is_in_viewport()))
    if cli_sub:
        T.check("pending disconnect error cleared", not bool(cli_sub.has_pending_disconnect_error()))


def s_open_visual_proof():
    # Open MainMenu + ConnectionError on host viewport so shot() captures the rendered UI.
    T.pc(0).open_main_menu()
    srv_sub = lobby_sub(0)
    if srv_sub:
        srv_sub.on_disconnect_error.broadcast("Host ayrıldı")


def s_shot_visual_proof():
    T.shot(0, "connection_error_host_left")


steps = [
    (2.0, s_check_initial),
    ("until", 20.0, client_on_menu_with_error, "client returns to Map_MainMenu with ConnectionError"),
    (0.5, s_verify_disconnect_menu),
    (0.5, s_dismiss_error),
    (0.3, s_open_visual_proof),
    (0.5, s_shot_visual_proof),
]
T.run("f6_03_lobby_disconnect", steps)
