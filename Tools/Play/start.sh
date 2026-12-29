#!/usr/bin/env bash
# start.sh <name> [url] : starts the game for ry_play.py without a window; url: none = the main menu, 127.0.0.1 = joins as a guest
REPO="$(cd "$(dirname "$0")/../.." && pwd -W)"; export RYPLAY="$1"; mkdir -p "$REPO/Saved/Play/$1"; rm -f "$REPO/Saved/Play/$1"/{cmd.py,out.txt}
MSYS2_ARG_CONV_EXCL='*' "${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}/Engine/Binaries/Win64/UnrealEditor.exe" "$REPO/RocketYard.uproject" $2 -game -nosteam -RenderOffscreen -windowed -ForceRes -ResX=1280 -ResY=720 \
  -nosound -nosplash -unattended -NoLiveCoding $RYPLAY_ARGS -abslog="$REPO/Saved/Logs/play_$1.log" "-ExecCmds=py $REPO/Tools/Play/ry_play.py"
