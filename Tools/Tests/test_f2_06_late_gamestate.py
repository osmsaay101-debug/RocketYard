# F2-06 - The client HUD shows the clock and the daily quota even when the GameState reaches the client late.
# Run with a laggy network (300 ms on every packet, both ways):
#   PIE_EXTRA_ARGS="-PktLag=300" Tools/Tests/run_pie_test.sh Tools/Tests/test_f2_06_late_gamestate.py
# The HUD retries the GameState every 0.25 s until it is there; the report logs how many retries it took.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


def quotas():
    return list(T.gs(0).get_editor_property("daily_quotas"))


def lagged():
    return "-pktlag=" in unreal.SystemLibrary.get_command_line().lower()


def s_start():
    T.check("test runs with network lag (-PktLag=300)", lagged(), unreal.SystemLibrary.get_command_line()[-120:])
    for k in (0, 1):
        h = T.hud(k)
        T.log("%s: HUD bound=%s after %d retries" % (T.side(k), h.is_bound_to_island_state(), h.get_island_state_bind_retries()))
    S["retries"] = T.hud(1).get_island_state_bind_retries()


def s_check():
    h = T.hud(1)
    T.check("client: HUD is bound to the GameState", h.is_bound_to_island_state())
    timer = T.text(1, "Txt_PhaseTimer") or ""
    T.check("client: clock is shown", ":" in timer and timer != "00:00", repr(timer))
    T.check("client: phase name is shown", T.text(1, "Txt_PhaseName") == "GÜNDÜZ", repr(T.text(1, "Txt_PhaseName")))
    q = quotas()
    T.check("server has quota rows", len(q) >= 4, str(len(q)))
    for e in q:
        rid = str(e.resource_id)
        want = "%d / %d" % (e.current_amount, e.target_amount)
        T.check("client: quota row %s" % rid, T.text(1, "Txt_QuotaValue_" + rid) == want, "%r want %r" % (T.text(1, "Txt_QuotaValue_" + rid), want))
    S["t0"] = T.text(1, "Txt_PhaseTimer")
    S["wood_before"] = next(e.current_amount for e in q if str(e.resource_id) == "Wood")
    T.gm().add_resource_to_quota("Wood", 5)


def client_wood_updated():
    return (T.text(1, "Txt_QuotaValue_Wood") or "").startswith("%d /" % (S["wood_before"] + 5))


def s_after():
    t = T.waited("client wood")
    T.check("client: quota keeps updating (and the lag is real: >= 0.3 s)", t is not None and t >= 0.3, "%.2f s" % (t if t is not None else -1))
    T.check("client: clock is running", T.text(1, "Txt_PhaseTimer") != S["t0"], "%r -> %r" % (S["t0"], T.text(1, "Txt_PhaseTimer")))
    T.shot(1, "client_hud_lagged")


# Part 2: force the late case on the client. The HUD is rebuilt while the world has no GameState yet, and the
# GameState shows up 1 s later, as it would on a slow join. The HUD must find it by itself.
def s_rebuild():
    unreal.RYTestLibrary.rebuild_widget_with_late_game_state(T.hud(1), 1.0)
    T.log("client: HUD rebuilt with no GameState, GameState back in 1 s")


def s_while_missing():
    h = T.hud(1)
    T.check("client: rebuilt HUD has no GameState yet", not h.is_bound_to_island_state())


def client_rebound():
    return T.hud(1).is_bound_to_island_state()


def s_rebound():
    h = T.hud(1)
    t = T.waited("client rebind")
    T.check("client: HUD binds to the late GameState by itself", h.is_bound_to_island_state() and h.get_island_state_bind_retries() > 0,
            "after %d retries, %.2f s" % (h.get_island_state_bind_retries(), t if t is not None else -1))
    timer = T.text(1, "Txt_PhaseTimer") or ""
    T.check("client: clock shown after the late GameState", ":" in timer and timer != "00:00", repr(timer))
    for e in quotas():
        rid = str(e.resource_id)
        want = "%d / %d" % (e.current_amount, e.target_amount)
        T.check("client: quota row %s after the late GameState" % rid, T.text(1, "Txt_QuotaValue_" + rid) == want,
                "%r want %r" % (T.text(1, "Txt_QuotaValue_" + rid), want))
    S["wood_before"] = next(e.current_amount for e in quotas() if str(e.resource_id) == "Wood")
    T.gm().add_resource_to_quota("Wood", 5)


def s_after_late():
    T.check("client: quota events still reach the rebuilt HUD", client_wood_updated(), repr(T.text(1, "Txt_QuotaValue_Wood")))
    T.shot(1, "client_hud_late_gamestate")


T.run("f2_06_late_gamestate", [(4.0, s_start), (0.5, s_check), ("until", 5.0, client_wood_updated, "client wood"),
                               (1.5, s_after), (0.5, s_rebuild), (0.4, s_while_missing),
                               ("until", 3.0, client_rebound, "client rebind"), (0.3, s_rebound), (2.0, s_after_late),
                               (1.0, lambda: None)])
