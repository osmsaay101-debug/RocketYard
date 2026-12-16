# F6-04 - Phase timer & XRayFuseBox cooldown replicate only their server end timestamp (never per tick).
# Verifies:
#  1) Server and client get_phase_time_remaining() agree within <= 0.3s (also under PktLag=150).
#  2) Over 10s of normal play, client PhaseTimerRepCount does not increment (0 per-tick replications).
#  3) Admin freeze holds remaining time on both sides; unfreezing shifts PhaseEndServerTime cleanly.
#  4) XRayFuseBox cooldown replicates once on trigger, ticks down in sync on client (<= 0.3s), 0 per-tick reps.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}
V = unreal.Vector


def gs(w):
    return T.gs(w)


def fuse(w):
    return T.actors(w, unreal.XRayFuseBox)[0]


def s_start_10s():
    gs_s, gs_c = gs(0), gs(1)
    S["t0_s"] = float(gs_s.get_phase_time_remaining())
    S["t0_c"] = float(gs_c.get_phase_time_remaining())
    S["rep0"] = int(gs_c.get_editor_property("phase_timer_rep_count"))
    diff0 = abs(S["t0_s"] - S["t0_c"])
    T.check("initial phase clock agrees (<= 0.3s)", diff0 <= 0.3,
            "srv=%.2f cli=%.2f diff=%.3f" % (S["t0_s"], S["t0_c"], diff0))


def s_after_10s():
    gs_s, gs_c = gs(0), gs(1)
    t1_s = float(gs_s.get_phase_time_remaining())
    t1_c = float(gs_c.get_phase_time_remaining())
    rep1 = int(gs_c.get_editor_property("phase_timer_rep_count"))
    diff1 = abs(t1_s - t1_c)
    T.check("after 10s phase clock still agrees (<= 0.3s)", diff1 <= 0.3,
            "srv=%.2f cli=%.2f diff=%.3f" % (t1_s, t1_c, diff1))
    T.check("phase clock counted down ~10s on both sides",
            (S["t0_s"] - t1_s) >= 8.5 and (S["t0_c"] - t1_c) >= 8.5,
            "srv_drop=%.2f cli_drop=%.2f" % (S["t0_s"] - t1_s, S["t0_c"] - t1_c))
    T.check("0 GameState phase timer replications during 10s normal tick",
            (rep1 - S["rep0"]) == 0,
            "rep_before=%d rep_after=%d delta=%d" % (S["rep0"], rep1, rep1 - S["rep0"]))


def s_freeze():
    gs_s = gs(0)
    S["freeze_t"] = float(gs_s.get_phase_time_remaining())
    gs_s.set_phase_timer_frozen(True)


def s_check_frozen_and_unfreeze():
    gs_s, gs_c = gs(0), gs(1)
    tf_s = float(gs_s.get_phase_time_remaining())
    tf_c = float(gs_c.get_phase_time_remaining())
    T.check("frozen timer holds steady on server & client",
            abs(tf_s - S["freeze_t"]) < 0.25 and abs(tf_c - S["freeze_t"]) < 0.25,
            "expected=%.2f srv=%.2f cli=%.2f" % (S["freeze_t"], tf_s, tf_c))
    S["unfreeze_t"] = tf_s
    gs_s.set_phase_timer_frozen(False)


def s_check_unfrozen():
    gs_s, gs_c = gs(0), gs(1)
    tu_s = float(gs_s.get_phase_time_remaining())
    tu_c = float(gs_c.get_phase_time_remaining())
    drop = S["unfreeze_t"] - tu_s
    T.check("unfrozen timer resumes cleanly (does not jump/expire)",
            1.0 <= drop <= 3.0 and abs(tu_s - tu_c) <= 0.3,
            "before=%.2f srv=%.2f cli=%.2f drop=%.2f" % (S["unfreeze_t"], tu_s, tu_c, drop))


def s_fuse_trigger():
    fb_s = fuse(0)
    fb_s.set_cooldown_remaining(20.0)


def s_fuse_record():
    fb_s, fb_c = fuse(0), fuse(1)
    c_s = float(fb_s.get_cooldown_remaining())
    c_c = float(fb_c.get_cooldown_remaining())
    S["frep0"] = int(fb_c.get_editor_property("cooldown_rep_count"))
    S["fc0_c"] = c_c
    T.check("fuse cooldown replicates and agrees (<= 0.3s)",
            c_s > 15.0 and abs(c_s - c_c) <= 0.3,
            "srv=%.2f cli=%.2f diff=%.3f" % (c_s, c_c, abs(c_s - c_c)))


def s_fuse_after_3s():
    fb_s, fb_c = fuse(0), fuse(1)
    c_s = float(fb_s.get_cooldown_remaining())
    c_c = float(fb_c.get_cooldown_remaining())
    frep1 = int(fb_c.get_editor_property("cooldown_rep_count"))
    T.check("fuse cooldown ticks down on client with 0 extra reps",
            (S["fc0_c"] - c_c) >= 2.0 and abs(c_s - c_c) <= 0.3 and (frep1 - S["frep0"]) == 0,
            "srv=%.2f cli=%.2f rep_delta=%d" % (c_s, c_c, frep1 - S["frep0"]))


T.run("f6_04_timers", [
    (2.5, s_start_10s),
    (10.0, s_after_10s),
    (0.3, s_freeze),
    (2.0, s_check_frozen_and_unfreeze),
    (2.0, s_check_unfrozen),
    (0.3, s_fuse_trigger),
    (0.6, s_fuse_record),
    (3.0, s_fuse_after_3s),
])
