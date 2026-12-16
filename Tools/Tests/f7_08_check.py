# F7-08 - reads the Insights export of test_f7_08_perf.py and checks that guard ticks and item drops do not
# show in the frame time. Run after:  Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_08_perf.py "F7_08_*"
# Usage: python f7_08_check.py <Saved/Traces/test_f7_08_perf> <report.txt>
import csv, os, sys

SRC, REPORT = sys.argv[1], sys.argv[2]
LINES, FAILS = [], []


def load(region):
    rows = {}
    with open(os.path.join(SRC, "stats_%s.csv" % region), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            name = r["Name"]
            if name not in rows or float(r["Incl"]) > float(rows[name]["Incl"]):
                rows[name] = r
    return rows


def frames(rows):
    return int(float(rows["FEngineLoop::Tick"]["Count"]))


def ms(v):
    return float(v) * 1000.0


def check(name, ok, detail):
    LINES.append("%s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILS.append(name)


every, interval, drops = load("F7_08_ScanEveryFrame"), load("F7_08_ScanInterval"), load("F7_08_Drops")
for label, rows in (("every frame (before F7-08)", every), ("0.2 s interval (F7-08)", interval)):
    n = frames(rows)
    frame_ms = ms(rows["FEngineLoop::Tick"]["I.Avg"])
    g = rows.get("RY_GuardTick")
    per_frame = ms(g["Incl"]) / n if g else 0.0
    LINES.append("guard scan %s: %d frames, frame %.2f ms; all guard ticks %.4f ms per frame (%.3f%% of the frame), longest one %.3f ms"
                 % (label, n, frame_ms, per_frame, 100.0 * per_frame / frame_ms, ms(g["I.Max"]) if g else 0.0))
n = frames(interval)
g = interval["RY_GuardTick"]
before = ms(every["RY_GuardTick"]["Incl"]) / frames(every)
after = ms(g["Incl"]) / n
check("guard ticks cost under 0.05 ms per frame", after < 0.05, "%.4f ms" % after)
check("the 0.2 s interval makes guard ticks cheaper than scanning every frame", after < before, "%.4f -> %.4f ms per frame" % (before, after))
check("no single guard tick over 0.5 ms", ms(g["I.Max"]) < 0.5, "max %.3f ms" % ms(g["I.Max"]))

p = drops.get("RY_PickupRefreshVisuals")
check("drop visuals were built (server and client)", p is not None and int(float(p["Count"])) >= 24, "count %s" % (p["Count"] if p else 0))
if p:
    check("building a drop's visuals never takes 0.5 ms", ms(p["I.Max"]) < 0.5, "max %.3f ms, avg %.3f ms" % (ms(p["I.Max"]), ms(p["I.Avg"])))
loads = {k: v for k, v in drops.items() if k.startswith("LinkerLoad") or k in ("ProcessLinkerLoadPackageSummary", "LoadPackage", "SyncLoad", "FlushAsyncLoading")}
total = sum(ms(v["Incl"]) for v in loads.values())
LINES.append("package loading while items dropped: %s" % ({k: "%d x, %.2f ms" % (int(float(v["Count"])), ms(v["Incl"])) for k, v in loads.items()} or "none"))
check("no package is loaded from disk while items drop (meshes are preloaded with the map)", total < 1.0, "%.3f ms in total" % total)
gt = drops.get("TickAsyncLoading GT")
check("async loading never takes a game thread frame over 1 ms while items drop", gt is None or ms(gt["I.Max"]) < 1.0,
      "max %.3f ms" % (ms(gt["I.Max"]) if gt else 0.0))
fd = drops["FEngineLoop::Tick"]
LINES.append("frames while dropping: %d, avg %.2f ms, longest %.2f ms" % (frames(drops), ms(fd["I.Avg"]), ms(fd["I.Max"])))

LINES.append("RESULT %s  (%d checks failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").write("\n".join(LINES) + "\n")
print("\n".join(LINES))
sys.exit(1 if FAILS else 0)
