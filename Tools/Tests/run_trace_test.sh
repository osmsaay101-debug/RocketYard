#!/usr/bin/env bash
# Rocket Yard - runs a PIE test with an Unreal Insights trace, then exports the game thread timer statistics
# of every timing region the test opened (URYTestLibrary::TraceRegion) to CSV files.
# Usage (repo root, Git Bash):  Tools/Tests/run_trace_test.sh Tools/Tests/test_f7_08_perf.py "F7_08_*"
# Output: Saved/Traces/<test name>/trace.utrace and stats_<region>.csv (times in seconds, as Insights writes them).
# PIE_PLAYERS, PIE_TIMEOUT and PIE_EXTRA_ARGS work as in run_pie_test.sh.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
NAME="$(basename "$1" .py)"
REGIONS="${2:-*}"
ENGINE="${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}"
OUT="$REPO/Saved/Traces/$NAME"
rm -rf "$OUT"; mkdir -p "$OUT"
PIE_EXTRA_ARGS="${PIE_EXTRA_ARGS:-} -trace=default,cpu,frame,loadtime,region -tracefile=$OUT/trace.utrace -statnamedevents" \
  bash "$REPO/Tools/Tests/run_pie_test.sh" "$1"
RC=$?
# Insights only runs the export when the command is quoted exactly like this (-Arg="..."), hence PowerShell
powershell -NoProfile -Command "\$a = '-OpenTraceFile=\"$OUT/trace.utrace\" -ABSLOG=\"$OUT/insights.log\" -AutoQuit -NoUI -ExecOnAnalysisCompleteCmd=\"TimingInsights.ExportTimerStatistics $OUT/stats_{region}.csv -threads=GameThread -region=$REGIONS\" -log'; Start-Process -FilePath '$ENGINE/Engine/Binaries/Win64/UnrealInsights.exe' -ArgumentList \$a -Wait"
ls "$OUT"/stats_*.csv >/dev/null 2>&1 || { echo "Insights exported nothing; see $OUT/insights.log"; exit 3; }
echo "TRACE $OUT"
exit $RC
