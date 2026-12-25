#!/bin/bash
# the fix round's own window scenarios on one backend, ONE window after the other:  live_fix.sh <backend> [scenario ...]
W="$(cd "$(dirname "$0")/.." && pwd -W)"; b=$1; shift
C="$W/../shared_input/cc0_cutouts/characters"
for s in ${@:-modes legs hips head}; do
  case $s in modes) f="$W/blend/simple/flat_image.blend";; legs) f="$C/real10/real10.blend";; hips) f="$C/real01/real01.blend";; head) f="$W/blend/new/quadruped.blend";; esac
  echo "== $s"; powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $b -Script live_fix.py -Tag fx_$s -Blend "$f" -Extra $s < /dev/null
  grep -E "CHECK FAIL|RESULT|Traceback|Error" "$W/logs/win_fx_${s}_$b.out.txt" | cut -c1-300; grep -c "CHECK PASS" "$W/logs/win_fx_${s}_$b.out.txt"
done
echo FIX END $b
