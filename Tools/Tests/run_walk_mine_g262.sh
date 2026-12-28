#!/usr/bin/env bash
# G-261, G-262 - runs walk_mine_g262.py in the game without a window. Usage: G262="now;mouth;walk" [SIZE="1280 720"] bash Tools/Tests/run_walk_mine_g262.sh
REPO="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
ENGINE="${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}"
export G262="${G262:-now;mouth;walk}"
set -- ${SIZE:-1280 720}
MSYS2_ARG_CONV_EXCL='*' "$ENGINE/Engine/Binaries/Win64/UnrealEditor.exe" "$REPO/RocketYard.uproject" "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -RenderOffscreen -windowed -ForceRes \
  -ResX=$1 -ResY=$2 -nosound -nosplash -unattended -NoLiveCoding -abslog="$REPO/Saved/Logs/g262.log" "-ExecCmds=py $REPO/Tools/Tests/walk_mine_g262.py"
cat "$REPO/Saved/PieTests/g262_${G262%%;*}/results.txt"
