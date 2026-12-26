#!/usr/bin/env bash
# G-187 - runs shots_g187.py in the game's own window. Usage: G187="now;day;night;ships;guard;time" bash Tools/Tests/run_shots_g187.sh
REPO="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
ENGINE="${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}"
export G187="${G187:-now;day;night;ships;guard}"
MSYS2_ARG_CONV_EXCL='*' "$ENGINE/Engine/Binaries/Win64/UnrealEditor.exe" "$REPO/RocketYard.uproject" "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -RenderOffscreen -windowed -ForceRes \
  -ResX=1600 -ResY=900 -nosound -nosplash -unattended -NoLiveCoding -abslog="$REPO/Saved/Logs/g187.log" "-ExecCmds=py $REPO/Tools/Tests/shots_g187.py"
cat "$REPO/Saved/PieTests/g187_${G187%%;*}/results.txt"
