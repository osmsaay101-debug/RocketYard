#!/usr/bin/env bash
# Rocket Yard - runs one 2 player PIE test (a file that uses Tools/Tests/ry_pie.py) and prints its report.
# Usage (repo root, Git Bash):  Tools/Tests/run_pie_test.sh Tools/Tests/test_f2_02_hud_status.py
# Engine path: UE_ROOT or the default "C:/Users/$USERNAME/Epic Games/UE_5.8".
# Extra editor arguments: PIE_EXTRA_ARGS, e.g. PIE_EXTRA_ARGS="-PktLag=300" for a laggy network (F2-06).
# PIE_SOUND=1 keeps the audio device on (the default is -nosound), for tests that record what is heard (F2-07).
# PIE_PLAYERS=3 starts 3 players (host + 2 clients) instead of 2 (F5 exit test).
# The editor runs off screen, so it counts as "in the background": throttling is turned off, or every frame lasts
# ~125 ms ("Use Less CPU when in Background") and frame-time tests (F4-02) measure noise (G-12).
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
TEST="$REPO/$1"
ENGINE="${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}"
NAME="$(basename "$1" .py)"
BEFORE="$(date +%s)"
export PIE_PLAYERS="${PIE_PLAYERS:-2}"
timeout "${PIE_TIMEOUT:-600}" "$ENGINE/Engine/Binaries/Win64/UnrealEditor.exe" "$REPO/RocketYard.uproject" \
  "-ExecCmds=py $TEST" ${PIE_EXTRA_ARGS:-} -RenderOffscreen -unattended -nop4 -nosplash $([ "${PIE_SOUND:-0}" = "1" ] || echo -nosound) \
  "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNetMode=PIE_ListenServer,[/Script/UnrealEd.LevelEditorPlaySettings]:PlayNumberOfClients=${PIE_PLAYERS:-2},[/Script/UnrealEd.LevelEditorPlaySettings]:RunUnderOneProcess=True,[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False"
DIR="$(ls -td "$REPO"/Saved/PieTests/*_"${NAME#test_}" "$REPO"/Saved/PieTests/*_"$NAME" 2>/dev/null | head -1)"
if [ -z "$DIR" ] || [ ! -f "$DIR/report.txt" ]; then
  echo "No report. Look for RYPIE and 'LogPython: Error' in Saved/Logs/RocketYard.log"; exit 2
fi
echo "DIR $DIR"
grep -E "PASS|FAIL|RESULT|error|exception|screenshots saved" "$DIR/report.txt"
grep -q "RESULT PASS" "$DIR/report.txt"
