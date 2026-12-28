"""
G-93: pictures of every screen of the game, also in the states the player sees (prompt card, notices, bag, pause...). Nothing is saved.

  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_ui_g93.py out=C:/... [only=hud,settings,menu]" -RenderOffscreen -unattended
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "all,hud,settings,menu").split(",")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
P = unreal.RocketYardUIShot
HUD, MENU = "/Game/UI/WBP_MainHUD.WBP_MainHUD_C", "/Game/UI/WBP_MainMenu.WBP_MainMenu_C"


def shot(name, path, show=(), hide=(), texts=None, notices=(), width=1920):
    ok = P.capture_widget_state(world, path, list(show), list(hide), texts or {}, list(notices), OUT, name + ".png", width)
    unreal.log_warning("VV %s %s" % (name, ok))


for _ in range(2):                                                          # the first round is for the textures to come in
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    if "all" in ONLY:
        P.capture_all_game_u_is(world, OUT)
    if "all" in ONLY or "scrap" in ONLY:                                    # G-154, G-155
        for i in range(4):
            P.capture_tactile_hud(world, OUT, "tactile%d.png" % i, i)
        W = unreal.RYWatched
        for i, (watched, noise) in enumerate(((W.UNSEEN, 0), (W.HIDDEN, 0), (W.UNSEEN, 0.4), (W.NEAR, 0), (W.NEAR, 0.2), (W.NEAR, 0.9), (W.SEEN, 0), (W.SEEN, 0.2))):  # G-194
            P.capture_guard_eye(world, watched, noise, OUT, "eye%d.png" % i)
    if "all" in ONLY:
        P.capture_upgrade_screen(world, 0, [3, 1, 1, 1, 1], [], 1000, OUT, "upgrade.png")
    if "hud" in ONLY:
        # G-215: the key on the thing itself needs a real game picture: the HUD places it while it ticks
        shot("hud_notices", HUD, [], [], {"Txt_HudCash": "CEP: $140   |   KASA: $1250"},
             ["0|Kota tamamlandi, yarin yeni kota gelir", "1|Balik eti pisti, ocakta bekliyor. [E] ile ye.", "2|Kara kaya kazilamaz", "3|Elektrosok yedin! 3.5 sn"])
        shot("hud_work", HUD, ["RadialProgressRoot", "LootPop_Ov", "Bar_Oxygen"], [], {"Txt_RadialProgressLabel": "ODUN 4/10"})
        shot("hud_bag", HUD, ["InventoryBackdrop"])
        shot("hud_split", HUD, ["InventoryBackdrop", "SplitPopupRoot"])
        shot("hud_pause", HUD, ["PauseBackdrop"])
    if "settings" in ONLY:                                                  # G-245, G-246
        PAGES = ["Page_Video", "Page_Audio", "Page_Controls"]
        for page in PAGES:
            shot("settings_" + page[5:].lower(), "/Script/RocketYard.WBP_SettingsPanel", [page], [p for p in PAGES if p != page])
    if "menu" in ONLY:                                                      # not while RocketYard.QuotaSurplus runs: it saves a game too
        LOBBY = ["LobbyDim", "LobbyPanelSize"]
        P.sample_saves(False)
        shot("menu", MENU)
        shot("lobby", MENU, LOBBY)
        P.sample_saves(True)                                                # G-96: files in this folder's own Saved, gone again below
        shot("menu_saves", MENU)
        shot("saved_games", "/Script/RocketYard.WBP_SavedGames")
        shot("lobby_saves", MENU, LOBBY, [], {"Txt_PlayersHdr": "ODADAKI MAHKUMLAR (8 / 8)", "Txt_PlayerList": "\n".join("%d. Mahkum %d" % (i, i) for i in range(1, 9))})
        shot("lobby_in_game", MENU, LOBBY, ["MenuLandingStack", "Img_MainMenuBg", "Img_MainMenuLogo"])
        P.sample_saves(False)
unreal.log_warning("VV done")
