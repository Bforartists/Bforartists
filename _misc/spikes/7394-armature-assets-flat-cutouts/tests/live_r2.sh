#!/bin/bash
# usage: live_r2.sh <opengl|vulkan> [scenario ...]   the fix round's live scenarios, ONE window after the other
W="$(cd "$(dirname "$0")/.." && pwd -W)"; b=$1; shift
for s in ${@:-chain spine quad keep saved}; do
  case $s in chain|spine) f=simple/flat_image.blend;; quad) f=new/quadruped.blend;; keep) f=hard/plane_empties.blend;; saved) f=simple/flat_image.blend;; esac
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $b -Script live_r2.py -Tag r2_$s -Blend "$W/blend/$f" -Extra $s < /dev/null
  grep -E "CHECK|RESULT|Traceback|Error" "$W/logs/win_r2_${s}_$b.out.txt" | cut -c1-260
done
