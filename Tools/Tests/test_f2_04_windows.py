# F2-04 - Window manager: one window at a time, ESC closes every window, shock/knockdown closes them and
# tells the server, the cursor is right afterwards. Runs for the host (player 0) and the client (player 1),
# each on its own local player controller. ESC is a real key press sent through Slate on a game tick.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
S = {}


def L(k):
    return T.pc(k)


def count(k):
    return L(k).get_open_window_count()


def top(k):
    w = L(k).get_top_window()
    return w.get_class().get_name() if w else None


def cursor(k):
    return bool(L(k).get_editor_property("bShowMouseCursor"))


def esc(k):
    """ESC to what has keyboard focus: the top window, else the HUD (its panels)."""
    target = L(k).get_top_window() or T.hud(k)
    unreal.RYTestLibrary.press_key_on(target, "Escape")


def esc_from_game(k):
    """ESC when the window lost keyboard focus and the key reached the game (the pause action)."""
    unreal.RYTestLibrary.call_later(L(k), "TogglePauseMenuUI", 0.0)


def first(k, cls):
    a = T.actors(k, cls)
    return a[0] if a else None


def item():
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", "Diamond")
    it.set_editor_property("display_name", "Elmas")
    it.set_editor_property("category", unreal.ItemCategory.CONTRABAND)
    it.set_editor_property("base_value", 100)
    return it


def present_boat(k):
    boats = [b for b in T.actors(k, unreal.PirateBoatBase) if b.get_editor_property("bIsPresent")]
    return boats[0] if boats else first(k, unreal.PirateBoatBase)


def open_dice(k):
    """The real path: the player walks to the dealer and presses E; the server opens the screen."""
    dealer = first(0, unreal.DiceDealer)
    p = spc(k).get_controlled_pawn()
    p.set_actor_location(dealer.get_actor_location() + unreal.Vector(120, 160 * k - 80, 100), False, True)  # apart, so they do not push each other
    unreal.RYTestLibrary.call_later(dealer, "Interact %s" % spc(k).get_path_name(), 0.1)


# what opens each window on player k's own controller (the same calls the server's Client RPCs end in)
def openers(k):
    o = [
        ("Kara Borsa", "WBP_BlackMarket", lambda: L(k).open_black_market(first(k, unreal.BlackMarketShipBase))),
        ("Gece teknesi", "WBP_NightBoatTrade", lambda: L(k).open_night_boat_trade(present_boat(k), 100)),
        ("Roket montaji", "WBP_RocketAssembly", lambda: L(k).open_rocket_assembly(first(k, unreal.RocketSiteBase))),
        ("Secim penceresi", "WBP_ChoicePrompt", lambda: L(k).open_choice_prompt(0, item())),
        ("Is mini oyunu", "WBP_WorkMiniGame", lambda: L(k).open_work_mini_game(unreal.WorkJobType.FISHING)),
        ("Zar masasi", "WBP_PrisonMiniGame", lambda: open_dice(k)),
    ]
    if k == 0:  # host-only screens
        o.append(("Admin paneli", "WBP_AdminPanel", lambda: L(k).toggle_admin_panel()))
        o.append(("Magara catlak oyunu", "WBP_CaveWeakSpot", lambda: unreal.RYTestLibrary.call_later(L(k), "K2_TestWeakSpot", 0.0)))
        o.append(("Magara elmas oyunu", "WBP_CaveDiamond", lambda: unreal.RYTestLibrary.call_later(L(k), "K2_TestDiamondExtract", 0.0)))
    return o


def esc_steps(k):
    steps = []
    for label, cls, fn in openers(k):
        def do_open(label=label, fn=fn):
            fn()
        def after_open(label=label, cls=cls):
            sd = T.side(k)
            T.check("%s: %s opens as the one window" % (sd, label), count(k) == 1 and (top(k) or "").startswith(cls),
                    "count=%d top=%s" % (count(k), top(k)))
            T.check("%s: %s shows the cursor" % (sd, label), cursor(k))
            if count(k) == 0:
                st = T.widget(k, "NoticeStack")
                msgs = []
                for bd in (st.get_all_children() if st else []):
                    for c in bd.get_content().get_all_children():
                        if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                            msgs.append(str(c.get_content().get_text()))
                d = first(0, unreal.DiceDealer)
                T.log("debug %s: notices=%s dist=%.0f" % (sd, msgs, (spc(k).get_controlled_pawn().get_actor_location() - d.get_actor_location()).length() if d else -1))
            esc(k)
        def after_esc(label=label):
            sd = T.side(k)
            T.check("%s: ESC closes %s" % (sd, label), count(k) == 0, "count=%d top=%s" % (count(k), top(k)))
            T.check("%s: cursor hidden after %s" % (sd, label), not cursor(k))
        steps += [(0.4, do_open), (0.9, after_open), (0.4, after_esc)]
    return steps


def two_window_steps(k):
    def a():
        L(k).open_black_market(first(k, unreal.BlackMarketShipBase))
    def b():
        L(k).open_rocket_assembly(first(k, unreal.RocketSiteBase))  # second window: must wait
        L(k).toggle_inventory_ui()                                   # HUD panel: must not open either
    def c():
        sd = T.side(k)
        T.check("%s: second window does not open on top" % sd, count(k) == 1 and (top(k) or "").startswith("WBP_BlackMarket"),
                "count=%d top=%s" % (count(k), top(k)))
        T.check("%s: second window waits in the queue" % sd, L(k).get_pending_window_count() == 1, str(L(k).get_pending_window_count()))
        T.check("%s: inventory does not open over a window" % sd, not T.hud(k).is_inventory_open())
        if k == 0:
            T.shot(k, "%s_one_window" % T.side(k))
    def c2():
        esc(k)
    def d():
        sd = T.side(k)
        T.check("%s: queued window opens after ESC" % sd, count(k) == 1 and (top(k) or "").startswith("WBP_RocketAssembly"),
                "count=%d top=%s" % (count(k), top(k)))
        esc_from_game(k)  # this time the key comes through the game's ESC action, not the window
    def e():
        sd = T.side(k)
        T.check("%s: ESC from the game closes the window, not opens pause" % sd, count(k) == 0 and not cursor(k)
                and not T.hud(k).is_pause_open(), "count=%d cursor=%s pause=%s" % (count(k), cursor(k), T.hud(k).is_pause_open()))
        L(k).toggle_inventory_ui()
    def f():
        sd = T.side(k)
        T.check("%s: inventory open" % sd, T.hud(k).is_inventory_open())
        L(k).open_black_market(first(k, unreal.BlackMarketShipBase))
    def g():
        sd = T.side(k)
        T.check("%s: a window closes the inventory first" % sd, not T.hud(k).is_inventory_open() and count(k) == 1,
                "inv=%s count=%d" % (T.hud(k).is_inventory_open(), count(k)))
        esc(k)
    def h():
        T.check("%s: closed again" % T.side(k), count(k) == 0 and not cursor(k))
        L(k).toggle_inventory_ui()
    def i():
        esc(k)
    def j():
        T.check("%s: ESC closes the inventory" % T.side(k), not T.hud(k).is_inventory_open() and not cursor(k))
    return [(0.4, a), (0.3, b), (0.4, c), (1.0, c2), (0.6, d), (0.4, e), (0.4, f), (0.4, g), (0.4, h), (0.4, i), (0.4, j)]


# ---------------------------------------------------------------- shock while digging: window closes, server is told

def spc(k):
    return G.get_player_controller(T.world(0), k)


def s_offer():
    # the server offers the client a contraband find, as after a dig: a real server session with a 30 s timer
    unreal.RYTestLibrary.offer_contraband_later(spc(1), item())
    T.log("server offers the client a find")


def offer_open():
    return count(1) == 1 and (top(1) or "").startswith("WBP_ChoicePrompt")


def s_offer_open():
    T.check("client: choice prompt opened by the server", offer_open(), "top=%s" % top(1))
    unreal.RYTestLibrary.call_later(spc(1).get_controlled_pawn(), "ApplyTaserStun 3.5", 0.0)
    T.log("server shocks the client")


def server_answered():
    st = T.widget(1, "NoticeStack")
    if not st:
        return False
    for b in st.get_all_children():
        for c in b.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock) and "gardiyana teslim edildi" in str(c.get_content().get_text()):
                return True
    return False


def s_after_shock():
    T.check("client: shock closes the window", count(1) == 0, "count=%d top=%s" % (count(1), top(1)))
    T.check("client: cursor hidden after the shock", not cursor(1))
    T.check("server: got the answer at once (hand-over message, not the 30 s timeout)", server_answered())


def s_host_panel():
    L(0).toggle_inventory_ui()


def s_host_shock():
    T.check("server: inventory open before the shock", T.hud(0).is_inventory_open())
    unreal.RYTestLibrary.call_later(spc(0).get_controlled_pawn(), "ApplyTaserStun 3.5", 0.0)


def s_after_host_shock():
    T.check("server: shock closes the inventory", not T.hud(0).is_inventory_open())
    T.check("server: cursor hidden after the shock", not cursor(0))


# ---------------------------------------------------------------- timeout and the end screen

def s_timeout_open():
    L(1).open_choice_prompt(0, item())
    S["t_open"] = T.CTX.get("elapsed", 0)


def s_timeout_check():
    T.check("client: choice prompt closes by itself after its time", count(1) == 0 and not cursor(1), "count=%d" % count(1))


def s_match_end():
    L(1).open_match_end_screen(True, "test")


def s_match_end_esc():
    esc(1)


def s_match_end_check():
    T.check("client: ESC does not close the match end screen", count(1) == 1 and (top(1) or "").startswith("WBP_MatchEnd"), "top=%s" % top(1))


def immune(on):
    # night guards tase players they see; that would close windows in the middle of the ESC checks
    for k in (0, 1):
        spc(k).get_controlled_pawn().admin_set_cheat(unreal.AdminCheat.TASER_IMMUNITY, on)
    T.log("taser immunity %s" % on)



def fast_boats():
    # F5-01: night boats sail in before trade opens (26 s); the test only needs one at the pier
    for b in T.actors(0, unreal.PirateBoatBase):
        b.voyage.set_editor_property("arrive_seconds", 0.5)
    # G-02: the black market sails in too (the first night always has it) and opens once it has moored
    for m in T.actors(0, unreal.BlackMarketShipBase):
        m.voyage.set_editor_property("arrive_seconds", 0.5)

steps = [(3.0, lambda: immune(True)), (0.1, fast_boats), (0.1, lambda: T.gm().advance_phase()), (1.0, lambda: T.gm().advance_phase()),  # night: boat at the pier, dice open
         (2.0, lambda: T.check("night", "NIGHT" in str(T.gs(0).get_editor_property("current_phase"))))]
for k in (0, 1):
    steps += esc_steps(k)
    steps += two_window_steps(k)
steps += [(0.5, lambda: immune(False)), (0.5, s_offer), ("until", 3.0, offer_open, "offer window"), (0.3, s_offer_open), (1.0, s_after_shock),
          (5.0, s_host_panel), (0.5, s_host_shock), (1.0, s_after_host_shock),
          (5.0, s_timeout_open), (0.5, lambda: T.check("client: choice prompt open", count(1) == 1)),
          (29.6, s_timeout_check),
          (0.5, s_match_end), (0.5, s_match_end_esc), (0.5, s_match_end_check), (0.5, lambda: None)]

T.run("f2_04_windows", steps)
