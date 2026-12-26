# F6-01: a client leaves the island and joins again; its money, both bags, suspicion and chest number are the same.
#   1 the client gets $345, 37 suspicion, 2 Diamonds and the X-ray proof bag (on the server); it sees them
#   2 it disconnects: the server keeps its record (PS_Prisoner), the host is untouched
#   3 it joins again after 100 s away: the server gives the record back to its new pawn; the client sees the same money, bags,
#     suspicion and chest number, and a welcome-back notice; the offline list is empty again
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
S = {}


def item(iid, nm, cat, qty):
    it = unreal.InventoryItemData()
    it.set_editor_property("item_id", iid)
    it.set_editor_property("display_name", nm)
    it.set_editor_property("category", cat)
    it.set_editor_property("quantity", qty)
    it.set_editor_property("base_value", 50)
    it.set_editor_property("quota_value", 1)
    return it


def server_client_pawn():
    n = T.pawn(1).player_state.get_player_name()
    for a in T.actors(0, unreal.CH_Prisoner):
        if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == n and a.get_controller():
            return a
    return None


def count(stash, iid):
    arr = stash.get_editor_property("secret_stash")
    return sum(i.quantity for i in arr if str(i.item_id) == iid)


def snap(p):
    s = p.get_stash_component()
    return {"coins": s.get_editor_property("personal_black_market_coins"), "susp": round(s.get_editor_property("suspicion_level"), 1),
            "diamond": count(s, "Diamond"), "bag": s.get_editor_property("has_x_ray_proof_bag"),
            "tools": [p.get_component_by_class(unreal.COMP_PrisonerTools).has_tool(i) for i in range(4)],  # G-150
            "number": p.get_prisoner_number(), "ps_number": p.player_state.get_editor_property("prisoner_number")}


def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    for border in (stack.get_all_children() if stack else []):
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


# the criterion: back within 2 minutes; the client stays away 100 s (F6_AWAY=5 for a quick run)
AWAY = float(os.environ.get("F6_AWAY", "100"))

WANT = {"coins": 345, "susp": 37.0, "diamond": 2, "bag": True}


def s_give():
    p = server_client_pawn()
    st = p.get_stash_component()
    st.set_editor_property("personal_black_market_coins", 345)
    st.set_editor_property("suspicion_level", 37.0)
    st.add_contraband_item(item("Diamond", "Elmas", unreal.ItemCategory.CONTRABAND, 2))
    st.set_editor_property("has_x_ray_proof_bag", True)
    S["host"] = snap(T.pawn(0))
    S["name"] = p.player_state.get_player_name()


def c_given():
    srv, cli = snap(server_client_pawn()), snap(T.pawn(1))
    S["before"] = srv
    T.log("before leaving: server %s | client %s | host %s" % (srv, cli, S["host"]))
    T.check("the client has $345, 37 suspicion, 2 Diamonds and the proof bag (server)", all(abs(srv[k] - v) < 1.0 if k == "susp" else srv[k] == v for k, v in WANT.items()))  # unseen, suspicion sinks a little by itself
    T.check("the client sees the same on its machine (#%d)" % cli["number"], all(cli[k] == srv[k] for k in WANT) and cli["number"] == srv["number"] > 999)
    T.check("the chest number lives on the PlayerState (%d)" % srv["ps_number"], srv["ps_number"] == srv["number"])


def gone():
    return len(T.gs(0).player_array) == 1


def c_kept():
    recs = list(T.gm().get_offline_records())
    T.log("offline records: %s" % [(r.player_key, r.display_name, r.coins, r.suspicion, r.prisoner_number, len(r.legal_basket), len(r.secret_stash)) for r in recs])
    r = [x for x in recs if x.display_name == S["name"]]
    T.check("the server kept the leaving client's record", len(r) == 1)
    if r:
        r = r[0]
        T.check("the record holds $%d, %.0f suspicion, #%d, proof bag %s" % (r.coins, r.suspicion, r.prisoner_number, r.has_x_ray_proof_bag),
                r.coins == 345 and abs(r.suspicion - 37) < 1.0 and r.prisoner_number == S["before"]["number"] and r.has_x_ray_proof_bag)
    T.check("the host is untouched while the client is away", snap(T.pawn(0)) == S["host"])


def same(k, now):
    """Unseen, suspicion sinks a little by itself"""
    return abs(now - S["before"][k]) < 1.0 if k == "susp" else now == S["before"][k]


def c_back():
    p = server_client_pawn()
    srv, cli = snap(p), snap(T.pawn(1))
    T.log("after joining again: server %s | client %s" % (srv, cli))
    T.check("same player name after the rejoin (%s)" % p.player_state.get_player_name(), p.player_state.get_player_name() == S["name"])
    for k in ("coins", "susp", "diamond", "bag", "tools", "number"):
        T.check("server: %s is the same after the rejoin (%s -> %s)" % (k, S["before"][k], srv[k]), same(k, srv[k]))
    for k in ("coins", "susp", "diamond", "bag", "tools", "number"):
        T.check("client sees %s the same on its machine (%s)" % (k, cli[k]), same(k, cli[k]))
    card = [c for c in T.pawn(1).get_components_by_class(unreal.TextRenderComponent)]
    T.log("client chest card texts: %s" % [str(c.get_editor_property("text")) for c in card])
    T.check("client: the chest card shows the same number", any(str(S["before"]["number"]) in str(c.get_editor_property("text")) for c in card))
    T.check("the client got a welcome-back notice", any("Tekrar hoş geldin" in t for t in notices(1)), repr(notices(1)[-4:]))
    T.check("the offline list is empty again", len(list(T.gm().get_offline_records())) == 0)
    T.check("the host is still untouched", snap(T.pawn(0)) == S["host"])
    T.shot(0, "rejoin_host_view")


steps = [(3.0, s_give), (1.5, c_given),
         (0.2, lambda: T.disconnect_client(1)), ("until", 15.0, gone, "the server sees the client leave"), (1.0, c_kept),
         (AWAY, lambda: T.reconnect_client(1)), ("until", 40.0, lambda: T.client_joined(1), "the client is back with a pawn and HUD"),
         ("until", 8.0, lambda: any("Tekrar hoş geldin" in t for t in notices(1)), "the welcome-back notice"), (0.5, c_back)]
T.run("f6_01_rejoin", steps)
