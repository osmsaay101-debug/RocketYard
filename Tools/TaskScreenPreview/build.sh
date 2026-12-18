#!/bin/bash
# Builds the offline preview of one task screen: build.sh <Game> [outdir]   (Game: Cooking LockPick Dice Smelting Mole Diamond)
# Same warnings as Unreal treats as errors (shadowed names), so a game that builds here builds in the editor module too.
set -e
GAME="$1"
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(cd "$HERE/../../Source/RocketYard" && pwd)"
OUT="${2:-$HERE/../../Intermediate/TaskScreenPreview}/$GAME"
mkdir -p "$OUT"
VS="C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC"
VC="$VS/$(ls "$VS" | tail -1)"
KIT="C:/Program Files (x86)/Windows Kits/10"
KV="$(ls "$KIT/Include" | tail -1)"
export INCLUDE="$VC/include;$KIT/Include/$KV/ucrt;$KIT/Include/$KV/um;$KIT/Include/$KV/shared"
export LIB="$VC/lib/x64;$KIT/Lib/$KV/ucrt/x64;$KIT/Lib/$KV/um/x64"
W() { cygpath -m "$1"; }
cd "$OUT"
MSYS2_ARG_CONV_EXCL='*' "$VC/bin/Hostx64/x64/cl.exe" /nologo /std:c++20 /O2 /EHsc /utf-8 /MP /W3 /we4456 /we4457 /we4458 /we4459 /wd4244 /wd4305 \
	"/I$(W "$SRC")" /DRYTEST_GAME=$GAME \
	"$(W "$HERE")/preview.cpp" "$(W "$SRC")/UI/TaskScreen/RYCanvas.cpp" "$(W "$SRC")/UI/TaskScreen/RYCanvasRender.cpp" \
	"$(W "$SRC")/UI/TaskScreen/RYTaskGame.cpp" "$(W "$SRC")/UI/TaskScreen/RYTask$GAME.cpp" "/Fe:$GAME.exe"
echo "$OUT/$GAME.exe"
