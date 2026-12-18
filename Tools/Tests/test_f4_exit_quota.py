# F4 phase exit test 2 - can 2 players fill the day-1 quota from the four jobs within one day (720 s)?
# With both players connected (the quota is scaled for 2), the host gathers through the game's own server code:
#   wood  - fells the trees nearest the quota box (AChoppableTree::ApplyAxeHit) and picks up the logs
#   stone - digs the mine shaft and the four layer-1 cells next to it (the cells reachable without building supports;
#           ore cells among them take five hits on the ore boulder)
#   corn  - picks ripe cobs (ACornStalkHarvestActor::Interact)
#   fish  - is not simulated (reel minigame); the stash gets the target number of Fish, as test_f4_06_fishing
#           shows a catch puts one Fish there
# then delivers at the quota box (AQuotaDropoffActor::Interact). Every quota must be full.
# The time each job takes two players is then estimated from the counts measured here and the game's own timing
# values (swing rate and stamina, fall time, bite wait and reel time, walk speed) and must fit into one day.
import os, sys, math, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

# G-22: a thief mole (chance 20%) would open its task screen in the middle of this test: it waits for ever here
unreal.get_default_object(unreal.FarmMole).set_editor_property("ambush_seconds", 100000.0)

S = {"chops": 0, "carves": 0, "corn_picks": 0}
V = unreal.Vector
ST = unreal.TreeState
DAY = 720.0
WALK = 340.0                   # cm/s (CH_Prisoner WalkSpeed); sprint ignored (stamina-bound), so this is pessimistic
SWING_S = 1.04                 # sustained axe/pickaxe swing interval set by stamina (SwingCost 7, regen 18/s after 0.65 s)
BURST = 15                     # swings from full stamina
FISH_ATTEMPT_S = 1.0 + 1.0 + 3.8 + 0.8 + 3.7 + 0.5 + 2.0   # charge, flight, mean bite wait, window, reel, fly, grab+slap
FISH_QUOTA_SHARE = 0.74        # Mackerel 42% + Snapper 32%
PATH_DETOUR = 1.3              # straight-line distances times this for paths around trees and buildings



def follow_corn_order(me):
    """F5-06: a picked cob only gives corn after its SOL/SAG click order (server side, in one frame)."""
    tools = me.get_tools_component()
    tools.set_editor_property("harvest_click_min_interval", 0.0)
    for b in list(tools.get_harvest_sequence()):
        tools.server_harvest_click(bool(b))

def stash(p):
    return p.get_stash_component()


def basket(p, item):
    return sum(i.quantity for i in stash(p).get_editor_property("legal_basket") if str(i.item_id) == item)


def quotas():
    gs = unreal.GameplayStatics.get_game_state(T.world(0))
    return {str(q.resource_id): (q.current_amount, q.target_amount) for q in gs.get_editor_property("daily_quotas")}


def grid():
    g = T.actors(0, unreal.VoxelMineGrid)
    return g[0] if g else None


def s_setup():
    q = quotas()
    S["targets"] = {k: v[1] for k, v in q.items()}
    T.log("players %d, day-1 quota targets %s" % (len(unreal.GameplayStatics.get_game_state(T.world(0)).player_array), S["targets"]))
    T.check("quota scaled for 2 players (wood target 33)", S["targets"].get("Wood") == 33, str(S["targets"]))
    S["box"] = T.actors(0, unreal.QuotaDropoffActor)[0]
    b = S["box"].get_actor_location()
    S["trees"] = sorted(T.actors(0, unreal.ChoppableTree), key=lambda t: (t.get_actor_location() - b).length())
    S["corn"] = sorted([c for c in T.actors(0, unreal.CornStalkHarvestActor) if c.get_editor_property("has_ripe_cob")],
                       key=lambda t: (t.get_actor_location() - b).length())
    S["tree_i"] = 0


def chop_next():
    """Fells one tree per call (as many hits as its health)."""
    me = T.pawn(0)
    need = S["targets"]["Wood"]
    if basket(me, "Wood") + 3 * S.get("pending", 0) >= need or S["tree_i"] >= len(S["trees"]):
        return
    t = S["trees"][S["tree_i"]]
    S["tree_i"] += 1
    if t.get_editor_property("tree_state") != ST.STANDING:
        return
    me.set_actor_location(t.get_actor_location() + V(-150, 0, 100), False, True)
    loc = t.get_actor_location()
    # F5-06: these hits come in one frame; the rhythm rule would call them rushed
    t.set_editor_property("rhythm_min_gap", 0.0)
    for _ in range(t.get_editor_property("max_health") + 2):
        if t.get_editor_property("tree_state") != ST.STANDING:
            break
        t.apply_axe_hit(me, loc + V(0, 0, 120.0), V(1, 0, 0))
        S["chops"] += 1
    S["felled"] = S.get("felled", 0) + 1
    S["pending"] = S.get("pending", 0) + 1


def pick_logs():
    me = T.pawn(0)
    logs = T.actors(0, unreal.FallenLogPickup)
    for l in logs:
        me.set_actor_location(l.get_actor_location() + V(0, 0, 100), False, True)
        l.interact(T.pc(0))
    S["pending"] = 0
    T.log("wood: %d trees felled, %d logs picked, %d Wood in the stash" % (S.get("felled", 0), len(logs), basket(me, "Wood")))


def s_wood_round():
    for _ in range(6):
        chop_next()


def s_stone():
    """Digs like a player: hits a cell's points one by one and stops as soon as the cell breaks (+2 Stone)."""
    g = grid()
    me = T.pawn(0)
    me.set_actor_location(g.get_actor_location() + V(0, 0, 300), False, True)
    before = basket(me, "Stone")
    cells = []
    for zs in ((-50, -130, -210), (-300, -390, -470)):                     # shaft: slices 0 and 1
        cells.append([(x, y, z) for z in zs for x, y in ((0, 0), (70, 70), (70, -70), (-70, 70), (-70, -70), (0, 95), (0, -95), (95, 0), (-95, 0))])
    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):                        # the four layer-1 cells next to the shaft
        pts = [(dx * along - dy * sd, dy * along + dx * sd, z) for along in (180, 240, 300, 360) for z in (-370, -290, -450) for sd in (0, -70, 70)]
        cells.append(pts + pts)
    S["cells_broken"] = 0
    for pts in cells:
        have = basket(me, "Stone")
        for p in pts:
            g.debug_pickaxe_carve_at_local(me, V(*p))
            S["carves"] += 1
            if basket(me, "Stone") > have:
                S["cells_broken"] += 1
                break
    # ore cells next to the shaft: five pickaxe hits on the ore boulder (OreBlockISM), as a player does
    ore = [d for d in ((1, 0), (0, 1), (-1, 0), (0, -1)) if g.is_cell_ore_at(1, 4 + d[0], 4 + d[1])]
    ism = g.get_editor_property("ore_block_ism")
    for dx, dy in ore:
        cell = (1, 4 + dx, 4 + dy)
        for _ in range(5):
            present = [(sl, x, y) for sl in range(4) for y in range(9) for x in range(9)
                       if g.is_cell_ore_at(sl, x, y) and g.get_ore_instance_scale_at(sl, x, y) > 0]
            if cell not in present:
                break
            g.handle_pickaxe_hit(me, ism, present.index(cell), g.get_actor_location())
            S["carves"] += 1
        if g.get_cell_state_at(*cell) != 0:
            S["cells_broken"] += 1
    S["stone"] = basket(me, "Stone") - before
    T.log("stone: %d pickaxe hits, %d cells broken -> %d Stone; ore cells next to the shaft (5 hits, iron + stone): %s" % (
        S["carves"], S["cells_broken"], S["stone"], ore))
    T.log("stone: the next cells need a shoring frame next to them first (DT_MineCosts layer 1: 4 wood + 1 metal + 1 tallow)")
    per_cell = S["stone"] / max(1, S["cells_broken"])
    solo = max(1, int(round(20 * 0.5)))           # DT_DailyQuotas Stone 20, one player x0.50
    T.check("stone reachable without shoring covers the solo day-1 quota too", S["stone"] >= solo, "%d >= %d" % (S["stone"], solo))
    T.log("stone per broken cell: %.1f" % per_cell)


def s_corn():
    me = T.pawn(0)
    need = S["targets"]["Hay"]
    for c in S["corn"]:
        if basket(me, "Hay") >= need:
            break
        me.set_actor_location(c.get_actor_location() + V(120, 0, 90), False, True)
        c.interact(T.pc(0))
        follow_corn_order(me)
        S["corn_picks"] += 1
    T.log("corn: %d cobs picked -> %d Hay in the stash (thief moles may take some)" % (S["corn_picks"], basket(me, "Hay")))


def s_fish():
    me = T.pawn(0)
    f = unreal.InventoryItemData()
    f.set_editor_property("item_id", "Fish")
    f.set_editor_property("display_name", "Balik")
    f.set_editor_property("category", unreal.ItemCategory.LEGAL_QUOTA)
    f.set_editor_property("quota_value", 1)
    f.set_editor_property("quantity", S["targets"]["Fish"])
    stash(me).add_legal_item(f)


def s_deliver():
    me = T.pawn(0)
    S["carried"] = {k: basket(me, k) for k in ("Wood", "Stone", "Hay", "Fish")}
    me.set_actor_location(S["box"].get_actor_location() + V(-150, 0, 100), False, True)
    S["box"].interact(T.pc(0))


def check():
    q = quotas()
    T.log("carried %s, quotas after delivery %s" % (S["carried"], q))
    for k in ("Wood", "Stone", "Hay", "Fish"):
        cur, tgt = q[k]
        T.check("%s quota full after delivery" % k, cur >= tgt, "%d/%d" % (cur, tgt))

    # time budget for two players, from the counts measured above
    b = S["box"].get_actor_location()
    d = lambda a: (a - b).length() * PATH_DETOUR / WALK
    t = S["trees"][:max(1, S.get("felled", 1))]
    tree_walk = sum((t[i + 1].get_actor_location() - t[i].get_actor_location()).length() for i in range(len(t) - 1)) * PATH_DETOUR / WALK
    hits_per_tree = S["chops"] / max(1, S.get("felled", 1))
    wood = d(t[0].get_actor_location()) + d(t[-1].get_actor_location()) + tree_walk + \
        S.get("felled", 0) * (BURST * 0.29 + max(0, hits_per_tree - BURST) * SWING_S if hits_per_tree <= BURST else 0) + \
        S["chops"] * SWING_S * 0.0 + S.get("felled", 0) * (1.25 + 3.0)
    wood = d(t[0].get_actor_location()) + d(t[-1].get_actor_location()) + tree_walk + S["chops"] * SWING_S + S.get("felled", 0) * (1.25 + 3.0)
    mine = 2 * d(grid().get_actor_location()) + 30.0 + S["carves"] * SWING_S       # 30 s: elevator down and up
    c = S["corn"][:S["corn_picks"]]
    corn_walk = sum((c[i + 1].get_actor_location() - c[i].get_actor_location()).length() for i in range(len(c) - 1)) * PATH_DETOUR / WALK
    corn = d(c[0].get_actor_location()) + d(c[-1].get_actor_location()) + corn_walk + S["corn_picks"] * 1.0
    fish = 2 * 25.0 + S["targets"]["Fish"] / FISH_QUOTA_SHARE * FISH_ATTEMPT_S        # 25 s: walk to the shore
    jobs = {"wood": wood, "stone": mine, "corn": corn, "fish": fish}
    T.log("estimated seconds per job (one player): %s" % {k: round(v) for k, v in jobs.items()})
    # two players: one takes wood + corn, the other stone + fish (or the best split)
    best = min(max(jobs[a] + jobs[b2], jobs[c2] + jobs[d2]) for a, b2, c2, d2 in
               (("wood", "corn", "stone", "fish"), ("wood", "fish", "stone", "corn"), ("wood", "stone", "corn", "fish")))
    T.log("two players, best split: %.0f s of a %.0f s day (%.0f%%)" % (best, DAY, 100 * best / DAY))
    T.check("two players fill the quota within one day (estimate)", best <= DAY, "%.0f s / %.0f s" % (best, DAY))
    T.log("spare time in the day: %.0f s (%.0f%%); pessimistic: walking only, no sprint, and this dig pattern hits more than a player needs" % (DAY - best, 100 * (DAY - best) / DAY))


steps = [(3.0, s_setup)] + [(0.2, s_wood_round), (2.0, pick_logs)] * 4 + \
        [(0.5, s_stone), (1.0, s_corn), (0.5, s_fish), (0.5, s_deliver), (1.0, check)]
T.run("f4_exit_quota", steps)
