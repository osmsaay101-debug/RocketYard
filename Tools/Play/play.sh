#!/usr/bin/env bash
# play.sh <name> [seconds] <<< "python" : runs it in the game and prints the answer
D="$(cd "$(dirname "$0")/../.." && pwd)/Saved/Play/$1"; rm -f "$D/out.txt"; cat > "$D/cmd.tmp"; mv "$D/cmd.tmp" "$D/cmd.py"
for i in $(seq 1 $(( ${2:-60} * 5 ))); do [ -f "$D/out.txt" ] && { cat "$D/out.txt"; exit 0; }; sleep 0.2; done; echo "NO ANSWER after ${2:-60} s"; exit 1
