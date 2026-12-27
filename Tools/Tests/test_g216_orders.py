# G-217 - A part bought on the black market is an order, not a thing in the bag; the save keeps orders and parts that lie in the cave.
#   Tools/Tests/run_pie_test.sh Tools/Tests/test_g216_orders.py                                  (buys at night, saves the next day)
#   PIE_EXTRA_ARGS="-RYLoadSave" Tools/Tests/run_pie_test.sh Tools/Tests/test_g216_orders.py     (opens the island from it, waits for the night)
import json, os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

L = unreal.RYTestLibrary
EXPECT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "PieTests", "g216_orders.json")
S = {}


def orders(k):
    return [str(o.get_editor_property("part_id")) for o in T.gs(k).get_editor_property("rocket_parts_ordered")]


def owned(k):
    return [str(p) for p in T.gs(k).get_editor_property("rocket_parts_owned")]


def loads(k):
    return len(T.actors(k, unreal.RocketCargo))


def phase():
    return T.ename(T.gs(0).get_editor_property("current_phase"))


def to_night():
    for _ in range(3):
        if phase() != "NIGHT":
            T.gm().advance_phase()


def s_night():
    to_night()
    T.gs(0).set_editor_property("shared_vault_coins", 5000)
    L.call_later(T.actors(0, unreal.BlackMarketShipBase)[0], "HandleVoyageChanged Docked", 0.5)  # as if it had come tonight


def s_buy():
    g = T.gs(0)
    ship = T.actors(0, unreal.BlackMarketShipBase)[0]
    S["part"] = str(T.actors(0, unreal.RocketSiteBase)[0].get_next_part_id())
    T.check("bought on the ship at night", ship.purchase_from_black_market(T.pc(0), S["part"], True))
    T.check("not sold twice", not ship.purchase_from_black_market(T.pc(0), S["part"], True))
    T.log("vault $%d" % g.get_editor_property("shared_vault_coins"))


def c_bought():
    T.check("it is an order on both machines, nobody has it yet", orders(0) == orders(1) == [S["part"]] and not owned(0) and loads(0) == 0 and not T.actors(0, unreal.RocketDelivery), "%s %s" % (orders(0), owned(0)))
    # another one has come down before and lies in the cave
    table = unreal.load_asset("/Game/Data/DT_RocketParts")
    parts = [str(p) for p in unreal.DataTableFunctionLibrary.get_data_table_column_as_string(table, "PartId")]
    S["lies"] = [p for p in parts if p != S["part"]][0]
    L.order_rocket_part_for_test(T.world(0), S["lies"], True)
    T.gm().advance_phase()


def c_saved():
    T.check("the next day, the order still waits", phase() == "DAY" and orders(0) == [S["part"]], "%s %s" % (phase(), orders(0)))
    T.check("saved", T.gm().save_island_now())
    with open(EXPECT, "w") as f:
        json.dump(S, f)


def c_loaded():
    with open(EXPECT) as f:
        S.update(json.load(f))
    T.check("the order is back on both machines", orders(0) == orders(1) == [S["part"]], "%s %s" % (orders(0), orders(1)))
    T.check("the part that had come lies in the cave", owned(0) == [S["lies"]] and loads(0) == 1, "%s, %d loads" % (owned(0), loads(0)))
    to_night()


def c_night():
    T.check("night: the helicopter is on its way with it, on both machines", phase() == "NIGHT" and len(T.actors(0, unreal.RocketDelivery)) == 1 == len(T.actors(1, unreal.RocketDelivery)) and not orders(0) and S["part"] in owned(0),
            "%s, %s, %s" % (phase(), orders(0), owned(0)))


T.run("g216_orders", [(4.0, c_loaded), (2.0, c_night)] if "-RYLoadSave" in unreal.SystemLibrary.get_command_line()
      else [(3.0, s_night), (1.5, s_buy), (1.5, c_bought), (3.0, c_saved)])
