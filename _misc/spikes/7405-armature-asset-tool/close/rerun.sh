#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# rerun.sh: the window sets whose expectations were adapted after the full run had passed them by
cd "$(dirname "$0")" || exit 1
W="$(pwd -W)"; export PYTHONDONTWRITEBYTECODE=1; export RV_ADDON="$W"
: > logs/rerun.txt
bash liveset.sh opengl t r rv2 rv3 rv4 >> logs/rerun.txt 2>&1
bash liveset.sh vulkan t rv4 >> logs/rerun.txt 2>&1
for s in "opengl close blend/simple/flat_image.blend live_close.py" "opengl my_flatlive blend/simple/flat_image.blend my_flatlive.py"; do set -- $s
  rm -f logs/live_$2_$1.log
  powershell -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $1 -Script $4 -Tag $2 -Blend "$W/$3" > logs/rerun_last.txt 2>&1
  echo "== $2 $1 pass $(grep -ac 'CHECK PASS' logs/live_$2_$1.log) fail $(grep -ac 'CHECK FAIL' logs/live_$2_$1.log)" >> logs/rerun.txt
  grep -a 'CHECK FAIL\|Traceback' logs/live_$2_$1.log | cut -c1-300 >> logs/rerun.txt
done
echo RDONE >> logs/rerun.txt
