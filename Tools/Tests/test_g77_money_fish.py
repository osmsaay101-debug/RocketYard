# G-77 (first part) - a tool upgrade costs only money, and nothing hides in a fish any more.
#   1 without enough money nothing happens, wood and metal in the bag do not help; with enough, only the money goes (host and guest)
#   2 every step costs what DT_ToolUpgrades says, the last level cannot be bought again
#   3 the upgrade window shows one price; there is no fish window any more
#   (a full fish in an old save: test_g77_belt_bag.py)
#   4 G-91, G-105: tools are upgraded only at the bench before the x-ray building
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g77_money_fish.py
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

PRICES = [100, 250, 500, 900]
CAT = unreal.ItemCategory


def item(iid, qty=1, cat=CAT.LEGAL_QUOTA, **more):
    it = unreal.InventoryItemData()
    for k, v in dict(item_id=iid, display_name=iid, category=cat, quantity=qty, base_value=50, **more).items():
        it.set_editor_property(k, v)
    return it


def server_pawn(k):
    host = T.pawn(0)
    return host if k == 0 else [p for p in T.actors(0, unreal.CH_Prisoner) if p != host and p.get_controller()][0]


def stash(k):
    return server_pawn(k).get_stash_component()


def money(k, v=None):
    if v is not None:
        stash(k).set_editor_property("personal_black_market_coins", v)
    return stash(k).get_editor_property("personal_black_market_coins")


def goods(k):
    # G-89: they lie before his feet; the other prisoner's heap may be in reach as well
    return tuple(min(90, stash(k).count_item(False, n)) for n in ("Wood", "MetalSupport"))


def upgrade(k, tool):
    tools = T.pawn(k).get_component_by_class(unreal.COMP_PrisonerTools)
    unreal.RYTestLibrary.call_later(tools, "Server_UpgradeTool %d" % tool, 0.0)


def levels(k):
    return [server_pawn(k).get_tool_level(i) for i in range(4)]


def s_far():
    for k in (0, 1):
        money(k, 5000)
        upgrade(k, k)


def c_far():
    bench = T.actors(0, unreal.ToolBench)[0]
    for k in (0, 1):
        T.check("%s: nothing is sold away from the bench" % ("host", "guest")[k], levels(k) == [1, 1, 1, 1] and money(k) == 5000, "%s $%d" % (levels(k), money(k)))
        at = unreal.MathLibrary.transform_location(bench.get_actor_transform(), unreal.Vector(70.0, -35.0 + 70.0 * k, 110.0))  # before the bench, on its planks
        unreal.RYTestLibrary.move_later(server_pawn(k), at, 0.0)


def s_goods():
    for k in (0, 1):
        stash(k).add_legal_item(item("Wood", 90))
        stash(k).add_legal_item(item("MetalSupport", 90))
        money(k, PRICES[0] - 1)
        upgrade(k, k)


def c_refused():
    for k in (0, 1):
        T.check("%s: $%d is not enough, wood and metal do not help" % (("host", "guest")[k], PRICES[0] - 1),
                levels(k) == [1, 1, 1, 1] and money(k) == PRICES[0] - 1 and goods(k) == (90, 90), "%s $%d %s" % (levels(k), money(k), goods(k)))
        money(k, PRICES[0] + 7)
        upgrade(k, k)


def c_paid():
    for k in (0, 1):
        want = [2 if i == k else 1 for i in range(4)]
        T.check("%s: $%d buys level 2, wood and metal stay" % (("host", "guest")[k], PRICES[0]),
                levels(k) == want and money(k) == 7 and goods(k) == (90, 90), "%s $%d %s" % (levels(k), money(k), goods(k)))
    T.check("guest sees his own level", T.pawn(1).get_tool_level(1) == 2)
    money(1, 5000)
    upgrade(1, 1)


def step(n):
    def f():
        T.check("guest: level %d cost $%d" % (n, PRICES[n - 2]), levels(1)[1] == n and money(1) == 5000 - sum(PRICES[1:n - 1]), "%s $%d" % (levels(1), money(1)))
        upgrade(1, 1)
    return f


def c_last():
    T.check("guest: the last level is not sold again", levels(1)[1] == 5 and money(1) == 5000 - sum(PRICES[1:]), "%s $%d" % (levels(1), money(1)))
    money(1, 60)


def c_window(k, afford):
    def f():
        on = T.widget(k, "Btn_UpgradeBuy").get_visibility() == unreal.SlateVisibility.VISIBLE   # G-152: a button he cannot press lets the mouse through
        T.log("window %d: price %s, button %s" % (k, T.text(k, "Txt_UpgradePrice"), on))
        T.check("window %d: only the price is shown" % k, T.widget(k, "UpgCostBox_Wood") is None and T.widget(k, "UpgCostBox_Metal") is None and T.widget(k, "Txt_UpgradePrice") is not None)
        T.check("window %d: button %s" % (k, "on" if afford else "off"), on == afford)
        T.shot(k, "upgrade_%d" % k)
    return f


def c_fish_window():
    T.check("there is no fish window", all(T.widget(0, n) is None for n in ("FishPopupRoot", "Btn_FishGut", "Btn_FishHideContraband")))


steps = [(2.0, s_far), (1.0, c_far), (1.5, s_goods), (1.0, c_refused), (1.0, c_paid), (0.8, step(3)), (0.8, step(4)), (0.8, step(5)), (0.8, c_last),
         (0.2, lambda: money(0, 400)), (0.5, lambda: [T.hud(k).open_upgrade_menu() for k in (0, 1)]), (2.0, c_window(0, True)), (1.0, c_window(1, False)),
         (1.0, c_fish_window)]
T.run("g77_money_fish", steps)
