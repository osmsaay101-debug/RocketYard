#!/usr/bin/env bash
# run.sh <view> <frames> [step] : films a menu background out of the real game (full HD, 30 pictures a second), no window.
#   bash Tools/Menu/run.sh rocket 8 60     eight looks along the camera's way
#   bash Tools/Menu/run.sh rocket 510      the take; then loop.py and encode.py in Blender (see there)
# Pictures: $MENU_OUT (default Saved/Menu/<view>). Saves of the game go to Saved__menu: delete it afterwards.
T="$(cd "$(dirname "$0")" && pwd -W)"; REPO="$(cd "$T/../.." && pwd -W)"
export MENU_TOOLS="$T" MENU_JOB="$1" MENU_FRAMES="$2" MENU_STEP="${3:-1}" MENU_OUT="${MENU_OUT:-$REPO/Saved/Menu/$1}"; mkdir -p "$MENU_OUT"; rm -rf "$MENU_OUT"/*
MSYS2_ARG_CONV_EXCL='*' timeout 3000 "${UE_ROOT:-C:/Users/$USERNAME/Epic Games/UE_5.8}/Engine/Binaries/Win64/UnrealEditor.exe" "$REPO/RocketYard.uproject" "/Game/Maps/Main/Map_Island_Main?listen" -game -nosteam -RenderOffscreen \
  -windowed -ForceRes -ResX=1920 -ResY=1080 -nosound -nosplash -saveddirsuffix=_menu -unattended -NoLiveCoding -benchmark -fps=30 -abslog="$MENU_OUT/log.txt" "-ExecCmds=py $T/stage.py" </dev/null >/dev/null 2>&1
grep -E "VV|Fatal|Error: .*py" "$MENU_OUT/log.txt" | cut -c1-200 | tail -12
