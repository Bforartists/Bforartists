#!/bin/bash
# usage: live.sh <backend> <script> <tag> <blend relative to blend/> [extra,args]   runs one live window in the background and waits for its result json
W="$RIG_WORK/7382_asset_entry"
rm -f "$W/results/live/$3_$1.json"
powershell -NoProfile -Command "Start-Process powershell -ArgumentList '-NoProfile','-File','$W/run_live.ps1','-Backend','$1','-Script','$2','-Tag','$3','-Blend','$W/blend/$4','-Extra','${5:-x}','-WinW','${6:-1300}' -WindowStyle Hidden"
for i in $(seq 1 90); do sleep 2; [ -f "$W/results/live/$3_$1.json" ] && break; done
sleep 3; cat "$W/logs/live_$3_$1.log"; grep -h "BFA_RIG" "$W/logs/win_$3_$1.out.txt"
