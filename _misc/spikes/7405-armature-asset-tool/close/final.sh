#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# final.sh: after the last add-on change: every headless set, every window set on both backends, the launcher's self-check. Results in logs/wrap_*.txt
cd "$(dirname "$0")" || exit 1
W="$(pwd -W)"; export PYTHONDONTWRITEBYTECODE=1; unset BFA_RIG_BASE
bash headless.sh wrap > logs/wrap_headless.txt 2>&1
export RV_ADDON="$W"
for t in t_split t_polish r2_rebend r2_reflat r2_mirror t_testdrop; do
  bash run_bfa.sh - tests/$t.py > logs/head_wrap/$t.log 2>&1
  echo "$t exit $? pass $(grep -ac 'RES PASS\|CHECK PASS' logs/head_wrap/$t.log) fail $(grep -ac 'RES FAIL\|CHECK FAIL' logs/head_wrap/$t.log) tb $(grep -ac Traceback logs/head_wrap/$t.log)" >> logs/wrap_headless.txt
done
mkdir -p userres_plain
BLENDER_USER_RESOURCES="$W/userres_plain" TEMP="$W/tmp" TMP="$W/tmp" "$BLENDER" -b -Y --factory-startup --python-exit-code 1 --python tests/plain_check.py > logs/head_wrap/plain.log 2>&1
echo "plain exit $? files $(grep -ac 'RES plain' logs/head_wrap/plain.log) not 0.0 mm: $(grep -a 'RES plain' logs/head_wrap/plain.log | grep -avc ' 0\.00')" >> logs/wrap_headless.txt
echo HDONE >> logs/wrap_headless.txt
: > logs/wrap_windows.txt
for b in opengl vulkan; do
  bash liveset.sh $b t r j n fl hdr rv1 rv2 rv3 rv4 rv5 >> logs/wrap_windows.txt 2>&1
  for s in close socket shelf depth bend guide polish my_more my_multi my_view my_flatlive r2_guide r2_rebend_live wrap_layout; do
    case $s in wrap_layout) sc=wrap_layout.py; tag=wl ;; r2_*|my_*) sc=$s.py; tag=$s ;; *) sc=live_$s.py; tag=$s ;; esac
    blend=blend/body3d.blend; [ $s = my_flatlive -o $s = close ] && blend=blend/simple/flat_image.blend
    log=logs/live_${tag}_$b.log; rm -f $log
    powershell -NoProfile -ExecutionPolicy Bypass -File "$W/run_live.ps1" -Backend $b -Script $sc -Tag $tag -Blend "$W/$blend" > logs/wrap_last_run.txt 2>&1
    grep -a 'REFUSED\|watchdog' logs/wrap_last_run.txt >> logs/wrap_windows.txt
    echo "== $s $b pass $(grep -ac 'CHECK PASS' $log) fail $(grep -ac 'CHECK FAIL' $log)" >> logs/wrap_windows.txt
    grep -a 'CHECK FAIL\|Traceback' $log | cut -c1-300 >> logs/wrap_windows.txt
  done
done
echo WDONE >> logs/wrap_windows.txt
: > logs/wrap_launch.txt
for b in opengl vulkan; do for s in body flat own; do
  powershell -NoProfile -ExecutionPolicy Bypass -File "$W/launch_user_window.ps1" -Backend $b -Subject $s -SelfCheck > tmp/l.txt 2>&1
  o=$(ls -t local/logs/user_${s}_${b}_*.out.txt | head -1); echo "$s $b $(grep 'exit code' tmp/l.txt) ready $(grep -c 'KIT READY' $o) tracebacks $(cat $o ${o/out.txt/err.txt} | grep -ac Traceback)" >> logs/wrap_launch.txt
done; done
echo LDONE >> logs/wrap_launch.txt
