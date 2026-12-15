# F2-02 - HUD shows daily quota bars, phase name, tonight's boat and rocket stage on server and client.
# Steps: read the panel at start -> add 7 wood to the quota on the server (the call every drop-off box makes)
# and time how long the client bar takes -> deliver the first rocket part -> advance to evening, then night.
import os, sys, unreal
sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "Tests"))
import ry_pie as T

S = {}


def quotas():
    return list(T.gs(0).get_editor_property("daily_quotas"))


def row_ok(k, entry):
    rid = str(entry.resource_id)
    val = T.text(k, "Txt_QuotaValue_" + rid)
    bar = T.widget(k, "Bar_Quota_" + rid)
    want = "%d / %d" % (entry.current_amount, entry.target_amount)
    pct = entry.current_amount / float(entry.target_amount) if entry.target_amount else 0.0
    return val == want and bar is not None and abs(bar.get_editor_property("percent") - pct) < 0.01, "%s value=%r want=%r" % (rid, val, want)


def s_start():
    q = quotas()
    T.check("server has quota rows from DT_DailyQuotas", len(q) >= 4, ", ".join("%s:%d" % (e.resource_id, e.target_amount) for e in q))
    boat = str(T.gs(0).get_editor_property("active_night_boat_name"))
    for k in (0, 1):
        sd = T.side(k)
        for e in q:
            ok, d = row_ok(k, e)
            T.check("%s: quota row %s" % (sd, e.resource_id), ok, d)
            T.check("%s: quota label %s" % (sd, e.resource_id), T.text(k, "Txt_QuotaLabel_%s" % e.resource_id) == str(e.display_name),
                    repr(T.text(k, "Txt_QuotaLabel_%s" % e.resource_id)))
        T.check("%s: phase name" % sd, T.text(k, "Txt_PhaseName") == "GUNDUZ", repr(T.text(k, "Txt_PhaseName")))
        T.check("%s: timer still shown" % sd, ":" in (T.text(k, "Txt_PhaseTimer") or ""), repr(T.text(k, "Txt_PhaseTimer")))
        want = ("BU GECE: " + boat) if boat else "GECE TEKNESI: gece belli olur"
        T.check("%s: tonight's boat line" % sd, T.text(k, "Txt_ActiveNightBoat") == want, repr(T.text(k, "Txt_ActiveNightBoat")))
        T.check("%s: rocket stage" % sd, T.text(k, "Txt_RocketStage") == "ROKET 0/5: baslanmadi", repr(T.text(k, "Txt_RocketStage")))
        T.check("%s: rocket next part" % sd, (T.text(k, "Txt_RocketNext") or "").startswith("SONRAKI PARCA: 1."), repr(T.text(k, "Txt_RocketNext")))


def s_add_wood():
    S["wood_before"] = next(e.current_amount for e in quotas() if str(e.resource_id) == "Wood")
    T.gm().add_resource_to_quota("Wood", 7)
    T.log("server: AddResourceToQuota(Wood, 7)")


def client_wood_updated():
    v = T.text(1, "Txt_QuotaValue_Wood") or ""
    return v.startswith("%d /" % (S["wood_before"] + 7))


def s_after_wood():
    t = T.waited("client wood bar")
    T.check("client quota updates within 1 s of the drop-off", t is not None and t <= 1.0, "%.2f s" % (t if t is not None else -1))
    for k in (0, 1):
        e = next(e for e in quotas() if str(e.resource_id) == "Wood")
        ok, d = row_ok(k, e)
        T.check("%s: wood row after drop-off" % T.side(k), ok, d)


def s_rocket():
    sites = T.actors(0, unreal.RocketSiteBase)
    T.check("server has a rocket site", len(sites) > 0, "%d" % len(sites))
    if sites:
        ok = sites[0].deliver_rocket_part(T.pc(0), "RocketFrame")
        T.log("server: DeliverRocketPart(RocketFrame) -> %s" % ok)


def s_after_rocket():
    for k in (0, 1):
        sd = T.side(k)
        T.check("%s: rocket stage 1" % sd, (T.text(k, "Txt_RocketStage") or "").startswith("ROKET 1/5: 1."), repr(T.text(k, "Txt_RocketStage")))
        T.check("%s: rocket next part 2" % sd, (T.text(k, "Txt_RocketNext") or "").startswith("SONRAKI PARCA: 2."), repr(T.text(k, "Txt_RocketNext")))
        bar = T.widget(k, "Bar_RocketProgress")
        T.check("%s: rocket bar 20%%" % sd, bar is not None and abs(bar.get_editor_property("percent") - 0.2) < 0.01, "%.2f" % (bar.get_editor_property("percent") if bar else -1))
    T.gm().advance_phase()
    T.log("server: AdvancePhase")


def s_evening():
    for k in (0, 1):
        T.check("%s: phase name evening" % T.side(k), T.text(k, "Txt_PhaseName") == "AKSAM KONTROLU", repr(T.text(k, "Txt_PhaseName")))


def s_night():
    boat = str(T.gs(0).get_editor_property("active_night_boat_name"))
    for k in (0, 1):
        sd = T.side(k)
        T.check("%s: phase name night" % sd, T.text(k, "Txt_PhaseName") == "GECE", repr(T.text(k, "Txt_PhaseName")))
        T.check("%s: boat at the pier" % sd, T.text(k, "Txt_ActiveNightBoat") == "ISKELEDE: " + boat, repr(T.text(k, "Txt_ActiveNightBoat")))


T.run("f2_02_hud_status", [
    (3.0, s_start),
    (0.5, lambda: T.shot(0, "1_start")),
    (3.0, s_add_wood),
    ("until", 3.0, client_wood_updated, "client wood bar"),
    (0.2, s_after_wood),
    (0.5, lambda: T.shot(0, "2_after_wood_drop_off")),
    (3.0, s_rocket),
    (1.0, s_after_rocket),
    (2.0, s_evening),
    (0.5, lambda: T.shot(0, "3_evening")),
    (3.0, lambda: T.gm().advance_phase()),
    (2.0, s_night),
    (0.5, lambda: T.shot(0, "4_night")),
    (3.0, lambda: None),
])
