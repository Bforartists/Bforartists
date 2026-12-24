#!/bin/bash
# usage: live_run.sh <opengl|vulkan> <scenario> <blend relative to blend/> <tag>   (ONE window, waits for it)
W="$RIG_WORK/7394b_flat_hardening"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $1 -Script live_f.py -Tag $4 -Blend "$W/blend/$3" -Extra $2
grep -E "CHECK FAIL|RESULT|Traceback" "$W/logs/win_$4_$1.out.txt"; grep -E "CHECK PASS" "$W/logs/win_$4_$1.out.txt" | wc -l
