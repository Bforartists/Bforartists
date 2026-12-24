#!/bin/bash
# lr.sh <backend> <scenario> <case> <tag> [extra,extra]   one window, waits for it
V="$(cd "$(dirname "$0")" && pwd -W)"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$V/run_live.ps1" -Backend $1 -Script live_r.py -Tag $4 -Blend "$V/../my/blend/$3.blend" -Extra "$2${5:+,$5}" | grep -E "watchdog|exit"
grep -E "CHECK|RESULT|STATE|Traceback|Error|error" "$V/logs/win_$4_$1.out.txt" | grep -v "intree swap" | cut -c1-420; grep -vE "Deprec|use_nodes" "$V/logs/win_$4_$1.err.txt" | head -20
