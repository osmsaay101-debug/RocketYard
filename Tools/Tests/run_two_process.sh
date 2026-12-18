#!/usr/bin/env bash
# G-15 - Real network check closer to Steam than PIE: two separate game processes on this machine.
#   Process 1 opens the island as a listen server, process 2 joins it over 127.0.0.1 (NULL subsystem, -nosteam).
#   PASS when the server logs "Join succeeded", the client logs "Welcomed by server" and neither log has an
#   ensure, assert or fatal error. Logs go to Saved/TwoProc/. Real Steam P2P still needs two accounts and two machines.
E="${UE_EDITOR:-/c/Users/Taha/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
P="$ROOT/RocketYard.uproject"; L="$ROOT/Saved/TwoProc"; mkdir -p "$L"; rm -f "$L"/*.log
COMMON="-game -nosteam -windowed -ResX=640 -ResY=360 -nosound -log -unattended"
"$E" "$P" "/Game/Maps/Main/Map_Island_Main?listen" $COMMON -ABSLOG="$L/server.log" & sleep "${SERVER_WAIT:-60}"
"$E" "$P" 127.0.0.1 $COMMON -ABSLOG="$L/client.log" & sleep "${CLIENT_WAIT:-90}"
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor.exe'\" | Where-Object { \$_.CommandLine -like '*TwoProc*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force }"
J=$(grep -c "Join succeeded" "$L/server.log"); W=$(grep -c "Welcomed by server" "$L/client.log")
B=$(cat "$L"/*.log | grep -ciE "Ensure condition failed|Assertion failed|Fatal error|Unhandled Exception")
echo "server join succeeded: $J | client welcomed: $W | errors: $B"
[ "$J" -ge 1 ] && [ "$W" -ge 1 ] && [ "$B" -eq 0 ] && echo "RESULT PASS" || { echo "RESULT FAIL"; exit 1; }
