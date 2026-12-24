#!/bin/bash
# every earlier live set on one backend, ONE window after the other (each command waits for its window)
W="$(cd "$(dirname "$0")/.." && pwd -W)"; b=$1
bash "$W/tests/live_all.sh" $b
bash "$W/tests/live_r2.sh" $b
for a in "hdr10 1.0 1300 800" "hdr125 1.25 1300 800" "hdrnar 1.0 760 700"; do set -- $b $a
  echo "== header $2"; powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $b -Script live_hdr.py -Tag $2 -Blend "$W/blend/simple/flat_image.blend" -Extra $3 -WinW $4 -WinH $5 < /dev/null
  grep -E "CHECK FAIL|RESULT|Traceback" "$W/logs/win_$2_$b.out.txt" | cut -c1-260; grep -c "CHECK PASS" "$W/logs/win_$2_$b.out.txt"
done
echo SETS END $b
