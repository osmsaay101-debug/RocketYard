#!/usr/bin/env bash
# sheet.sh <host|guest> <out> a,b,c,d
R="$(cd "$(dirname "$0")/../.." && pwd -W)"; powershell -NoProfile -ExecutionPolicy Bypass -File "$R/Tools/Play/sheet.ps1" -Dir "${R//\//\\}\\Saved\\Play\\$1" -Out "$2" -Names "$3"
