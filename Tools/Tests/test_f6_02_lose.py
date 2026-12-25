# F6-02 part C: the island can be lost, and both players get the end screen. 2 players.
#   F6_LOSE=quota    (default) the quota is missed 5 days in a row (DT_QuotaPenalty LoseStreak); the last warning comes first
#   F6_LOSE=solitary both prisoners are in the solitary cell at the same time
# Both: bMatchLost on both machines, the end screen with the reason on both screens, the clock stopped, the save deleted.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

G = unreal.GameplayStatics
MODE = os.environ.get("F6_LOSE", "quota")
S = {"seen": {0: [], 1: []}}
REASON = {"quota": "üst üste tutmadı", "solitary": "aynı anda hücrede"}[MODE]


def later(obj, cmd, delay=0.0):
    unreal.RYTestLibrary.call_later(obj, cmd, delay)


def gs(k=0):
    return G.get_game_state(T.world(k))


def saves():
    return unreal.RY_SaveSubsystem.get_save_subsystem(T.world(0))


def spawn(k):
    if k == 0:
        return T.pawn(0)
    n = T.pawn(1).player_state.get_player_name()
    return [a for a in T.actors(0, unreal.CH_Prisoner) if a != T.pawn(0) and a.player_state and a.player_state.get_player_name() == n][0]


def notices(k):
    stack = T.widget(k, "NoticeStack")
    out = []
    for border in (stack.get_all_children() if stack else []):
        for c in border.get_content().get_all_children():
            if isinstance(c, unreal.SizeBox) and isinstance(c.get_content(), unreal.TextBlock):
                out.append(str(c.get_content().get_text()))
    return out


def seen(k, part):
    for t in notices(k):
        if t not in S["seen"][k]:
            S["seen"][k].append(t)
    return any(part in t for t in S["seen"][k])


def advance():
    later(T.gm(), "AdvancePhase", 0.0)


def phase():
    return T.ename(gs().get_editor_property("current_phase"))


def end_window(k):
    w = T.pc(k).get_top_window()
    return w if w and w.get_class().get_name().startswith("WBP_MatchEnd") else None


def s_start():
    for g in T.actors(0, unreal.AI_GuardPatrol):
        g.set_actor_location(g.get_actor_location() + unreal.Vector(0, 40000, 0), False, True)
    T.gm().save_island_now()
    T.check("there is a save before losing", saves().has_save())


def one_missed_day(day):
    want = {"NIGHT": "night"}
    return [(0.2, advance), ("until", 4.0, lambda: phase() == "EVENING_BRIDGE_CHECK", "day %d evening" % day),
            (0.3, advance), ("until", 4.0, lambda: phase() == "NIGHT" or gs().get_editor_property("match_lost"), "day %d night" % day),
            (0.8, lambda: T.log("after day %d: streak %d, lost %s" % (day, gs().get_editor_property("quota_fail_streak"), gs().get_editor_property("match_lost"))))] + \
           ([("until", 4.0, lambda: seen(0, "SON UYARI") and seen(1, "SON UYARI"), "the last warning"), (0.2, c_warning)] if day == 4 else []) + \
           ([(0.2, advance), ("until", 5.0, lambda: gs().get_editor_property("current_day") == day + 1, "day %d" % (day + 1)), (0.5, lambda: None)] if day < 5 else [])


def c_warning():
    T.check("after 4 missed days both see the last warning", seen(0, "SON UYARI") and seen(1, "SON UYARI"))
    T.check("not lost yet after 4 days", not gs().get_editor_property("match_lost"))


def s_lock_both():
    for k in (0, 1):
        spawn(k).get_stash_component().set_editor_property("is_in_solitary_cell", True)


def s_lock_one():
    spawn(0).get_stash_component().set_editor_property("is_in_solitary_cell", True)


def c_not_yet():
    T.check("one prisoner in the cell does not lose the island", not gs().get_editor_property("match_lost"))


def lost_everywhere():
    return gs(0).get_editor_property("match_lost") and gs(1).get_editor_property("match_lost") and end_window(0) and end_window(1)


def c_lost():
    for k in (0, 1):
        w = end_window(k)
        reason = T.text(k, "Txt_ResultReason", w) if w else None
        title = T.text(k, "Txt_ResultTitle", w) if w else None
        T.check("%s: the end screen is up: %s | %s" % (T.side(k), title, reason), w is not None and REASON in (reason or ""))
        T.check("%s: the island is lost on its machine" % T.side(k), gs(k).get_editor_property("match_lost"))
    S["t"] = gs(0).get_phase_time_remaining()
    T.check("the save is deleted (a lost island is not loaded again)", not saves().has_save())
    T.shot(0, "lost_%s_host" % MODE)


def c_frozen():
    t = gs(0).get_phase_time_remaining()
    T.check("the clock stopped (%.1f s -> %.1f s)" % (S["t"], t), abs(t - S["t"]) < 0.05 and gs(0).get_editor_property("current_phase") == gs(1).get_editor_property("current_phase"))


if MODE == "quota":
    steps = [(3.0, s_start)]
    for d in range(1, 5):
        steps += one_missed_day(d)
    steps += one_missed_day(5)
else:
    steps = [(3.0, s_start), (0.2, s_lock_one), (2.5, c_not_yet), (0.2, s_lock_both)]
steps += [("until", 6.0, lost_everywhere, "both machines show the lost island"), (0.5, c_lost), (2.0, c_frozen)]
T.run("f6_02_lose_" + MODE, steps)
