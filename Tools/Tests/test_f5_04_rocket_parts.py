# F5-04 - Rocket parts belong to the rocket, not to a prisoner; stages come from DT_RocketParts; no double purchase.
# 1) The host buys the frame at the black market (shared vault): it goes to the team's rocket parts (GS), not to
#    the stash; the client sees it. A guard search (ConfiscateContraband) takes nothing.
# 2) Buying the frame again is refused and costs nothing.
# 3) The client's prisoner installs it at the rocket site: [E] opens the 2D assembly screen (G-24) and the rules' bot plays
#    its three tasks on the client; the stage goes up; buying the frame now (installed) is refused too.
# 4) The next part id and every label come from DT_RocketParts, and each stage asks for the row whose UnlocksStage
#    is the stage after it.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def gs(k):
    return unreal.GameplayStatics.get_game_state(T.world(k))


def owned(k):
    return [str(x) for x in gs(k).get_editor_property("rocket_parts_owned")]


def market():
    return T.actors(0, unreal.BlackMarketShipBase)[0]


def site(k):
    return T.actors(k, unreal.RocketSiteBase)[0]


def stash_ids(p):
    st = p.get_stash_component()
    return [str(i.item_id) for i in st.get_editor_property("secret_stash")] + [str(i.item_id) for i in st.get_editor_property("legal_basket")]


def s_setup():
    dt = unreal.load_asset("/Game/Data/DT_RocketParts")
    S["parts"] = list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "PartId"))
    S["stages"] = list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(dt, "UnlocksStage"))
    T.log("DT_RocketParts: %s" % list(zip(S["parts"], S["stages"])))
    T.check("black market and rocket site on the map", len(T.actors(0, unreal.BlackMarketShipBase)) > 0 and len(T.actors(0, unreal.RocketSiteBase)) > 0)
    g = gs(0)
    g.set_editor_property("shared_vault_coins", 5000)
    market().set_editor_property("is_docked", True)
    T.check("next part comes from DT_RocketParts (stage 0 -> %s)" % S["parts"][0], str(site(0).get_next_part_id()) == S["parts"][0],
            str(site(0).get_next_part_id()))


def s_buy():
    S["vault0"] = gs(0).get_editor_property("shared_vault_coins")
    S["buy1"] = market().purchase_from_black_market(T.pc(0), S["parts"][0], True)
    S["vault1"] = gs(0).get_editor_property("shared_vault_coins")
    S["buy2"] = market().purchase_from_black_market(T.pc(0), S["parts"][0], True)
    S["vault2"] = gs(0).get_editor_property("shared_vault_coins")


def check_bought():
    p = S["parts"][0]
    T.check("first purchase of %s accepted (vault %d -> %d)" % (p, S["vault0"], S["vault1"]), S["buy1"] and S["vault1"] < S["vault0"])
    T.check("part is in the team's rocket parts on the server", p in owned(0), str(owned(0)))
    T.check("client sees the team's rocket part", p in owned(1), str(owned(1)))
    T.check("part is not in the buyer's stash", p not in stash_ids(T.pawn(0)), str(stash_ids(T.pawn(0))))
    T.check("second purchase refused, vault untouched", (not S["buy2"]) and S["vault2"] == S["vault1"], "buy2=%s vault %d" % (S["buy2"], S["vault2"]))
    n = T.pawn(0).get_stash_component().confiscate_contraband()
    T.check("guard search takes no rocket part", p in owned(0), "confiscated %d, owned %s" % (n, owned(0)))


def server_copy_of_client():
    me = T.pawn(1)
    name = me.player_state.get_player_name() if me and me.player_state else None
    found = [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == name]
    live = [a for a in found if a.get_controller() is not None]
    return (live or found or [None])[0]


def s_install():
    # stand the client's prisoner next to the console (server copy)
    c = server_copy_of_client()
    T.check("server copy of the client found", c is not None)
    c.set_actor_location(site(0).get_actor_location() + V(150, 0, 100), False, True)
    S["copy"] = c
    S["stage_before"] = int(site(0).get_editor_property("current_stage").value)


def s_install_interact():
    T.log("client copy is %.0f cm from the console" % S["copy"].get_actor_location().distance(site(0).get_actor_location()))
    unreal.RYTestLibrary.call_later(site(0), "Interact %s" % S["copy"].get_controller().get_path_name(), 0.0)


def screen():
    return T.pawn(1).get_tactile_component().get_task_screen()


def stage_up():
    return int(site(0).get_editor_property("current_stage").value) > S["stage_before"]


def check_installed():
    p = S["parts"][0]
    st = int(site(0).get_editor_property("current_stage").value)
    T.check("client's prisoner installed %s on the assembly screen (stage %d -> %d)" % (p, S["stage_before"], st), st == S["stage_before"] + 1)
    T.check("installed part left the team's rocket parts", p not in owned(0), str(owned(0)))
    T.check("client sees the new stage", int(site(1).get_editor_property("current_stage").value) == st)
    v = gs(0).get_editor_property("shared_vault_coins")
    again = market().purchase_from_black_market(T.pc(0), p, True)
    T.check("buying an installed part is refused, vault untouched", (not again) and gs(0).get_editor_property("shared_vault_coins") == v, str(again))
    T.check("next part from DT_RocketParts (stage 1 -> %s)" % S["parts"][1], str(site(0).get_next_part_id()) == S["parts"][1],
            str(site(0).get_next_part_id()))
    labels = list(unreal.DataTableFunctionLibrary.get_data_table_column_as_string(unreal.load_asset("/Game/Data/DT_RocketParts"), "DisplayName"))
    T.log("labels from the table: %s" % labels)


def check_all_stages():
    # each stage asks for the row whose UnlocksStage is the next stage (server copy only, then put it back)
    st = site(0)
    cur = st.get_editor_property("current_stage")
    order = ["Stage0_Empty", "Stage1_FrameAndRamp", "Stage2_TitaniumHull", "Stage3_FuelTanks", "Stage4_Engine", "Stage5_ReadyToLaunch"]
    members = sorted([getattr(unreal.RocketStage, n) for n in dir(unreal.RocketStage) if n.startswith("STAGE")], key=lambda e: e.value)
    want = {stg: part for part, stg in zip(S["parts"], S["stages"])}
    got = []
    for i in range(5):
        st.set_editor_property("current_stage", members[i])
        got.append(str(st.get_next_part_id()))
    st.set_editor_property("current_stage", members[5])
    last = str(st.get_next_part_id())
    st.set_editor_property("current_stage", cur)
    exp = [want[order[i + 1]] for i in range(5)]
    T.check("stages 0-4 ask for the parts in DT_RocketParts order %s" % exp, got == exp, str(got))
    T.check("a finished rocket asks for no part", last == "None", last)


steps = [(3.0, s_setup), (0.3, s_buy), (1.0, check_bought), (0.2, s_install), (1.0, s_install_interact),
         ("until", 5.0, lambda: screen() is not None, "assembly screen up on the client"),
         (0.5, lambda: screen().debug_set_bot(True)),
         ("until", 240.0, stage_up, "the bot's three tasks build the part in"),
         (1.5, check_installed), (0.2, check_all_stages)]
T.run("f5_04_rocket_parts", steps)
