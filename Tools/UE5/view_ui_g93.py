"""
G-93: pictures of every screen of the game, also in the states the player sees (prompt card, notices, bag, pause...). Nothing is saved.

  UnrealEditor.exe RocketYard.uproject -ExecutePythonScript="Tools/UE5/view_ui_g93.py out=C:/... [only=hud,menu]" -RenderOffscreen -unattended
"""
import sys

import unreal

opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
OUT, ONLY = opt["out"], opt.get("only", "all,hud,menu").split(",")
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
        shot("hud_card", HUD, ["InteractCard_Ov"], [], {"Txt_InteractPrompt": "TUKTUKU SUR", "KeycapE_Txt": "F", "Txt_HudCash": "CEP: $140   |   KASA: $1250"},
             ["0|Kota tamamlandi, yarin yeni kota gelir", "1|Balik eti pisti, ocakta bekliyor. [E] ile ye.", "2|Kara kaya kazilamaz", "3|Elektrosok yedin! 3.5 sn"])
        shot("hud_card_basket", HUD, ["InteractCard_Ov"], [], {"Txt_InteractPrompt": "AL: MISIR SEPETI (3/20)", "KeycapE_Txt": "F"})
        shot("hud_card_log", HUD, ["InteractCard_Ov"], [], {"Txt_InteractPrompt": "AL: ODUN", "KeycapE_Txt": "E"})
        for name, width in (("hud_card_long", 1920), ("hud_card_long_1610", 1728)):  # G-114: a long prompt with everything that can be near it
            shot(name, HUD, ["InteractCard_Ov", "HazardStamp_Ov", "LootPop_Ov", "RadialProgressRoot", "Bar_Oxygen"] + ["HotbarCol_%d" % i for i in (5, 6, 8)], [],
                 dict({"Txt_Quota" + q: "120 / 120" for q in ("Wood", "Stone", "Hay", "Fish")},                   # G-121: the longest numbers of a late day
                      Txt_InteractPrompt="BASILI TUT: AT   -   [E] BIRAK   -   [Q] YERE AT", KeycapE_Txt="SOL TIK"), width=width)
        shot("settings_keys", "/Script/RocketYard.WBP_SettingsPanel", ["Page_Controls"])
        shot("hud_work", HUD, ["RadialProgressRoot", "LootPop_Ov", "Bar_Oxygen"], [], {"Txt_RadialProgressLabel": "KAZILAN TOPRAK %40"})
        shot("hud_iskelet", HUD, ["InteractCard_Ov", "InteractMatRow", "Bar_InteractProgress"], [], {"Txt_InteractPrompt": "ISKELET KUR"})
        shot("hud_bag", HUD, ["InventoryBackdrop"])
        shot("hud_split", HUD, ["InventoryBackdrop", "SplitPopupRoot"])
        shot("hud_pause", HUD, ["PauseBackdrop"])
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
