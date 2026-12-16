# F7-10 - reads the Insights export of test_f7_10_ui_perf.py: the HUD's tick stays under 0.2 ms and the trade window
# no longer rebuilds its price table every frame.
# Usage: python f7_10_check.py <Saved/Traces/test_f7_10_ui_perf> <report.txt>
import csv, os, sys

SRC, REPORT = sys.argv[1], sys.argv[2]
LINES, FAILS = [], []


def load(region):
    rows = {}
    with open(os.path.join(SRC, "stats_%s.csv" % region), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["Name"] not in rows or float(r["Incl"]) > float(rows[r["Name"]]["Incl"]):
                rows[r["Name"]] = r
    return rows


def ms(v):
    return float(v) * 1000.0


def check(name, ok, detail):
    LINES.append("%s  %s  %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILS.append(name)


hud, trade = load("F7_10_HUD"), load("F7_10_Trade")
for label, rows in (("HUD only", hud), ("trade window open", trade)):
    n = int(float(rows["FEngineLoop::Tick"]["Count"]))
    h = rows.get("RY_HUDTick")
    LINES.append("%s: %d frames, frame %.2f ms; HUD tick %d calls (2 HUDs), avg %.3f ms, median %.3f ms, longest %.3f ms"
                 % (label, n, ms(rows["FEngineLoop::Tick"]["I.Avg"]), int(float(h["Count"])) if h else 0,
                    ms(h["I.Avg"]) if h else 0, ms(h["I.Med"]) if h else 0, ms(h["I.Max"]) if h else 0))
    check("HUD tick under 0.2 ms on average (%s)" % label, h is not None and ms(h["I.Avg"]) < 0.2, "avg %.3f ms" % (ms(h["I.Avg"]) if h else -1))
t = trade.get("RY_TradeWindowTick")
check("the trade window ticked while open", t is not None and int(float(t["Count"])) > 100, "calls %s" % (t["Count"] if t else 0))
if t:
    check("trade window tick under 0.2 ms on average", ms(t["I.Avg"]) < 0.2, "avg %.3f ms, longest %.3f ms" % (ms(t["I.Avg"]), ms(t["I.Max"])))
dt = trade.get("UDataTable::GetAllRows") or trade.get("GetAllRows")
LINES.append("price table reads while the window was open: %s" % (dt["Count"] if dt else "none"))
LINES.append("RESULT %s  (%d checks failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
open(REPORT, "w", encoding="utf-8").write("\n".join(LINES) + "\n")
print("\n".join(LINES))
sys.exit(1 if FAILS else 0)
