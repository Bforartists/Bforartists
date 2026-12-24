#!/bin/bash
R=$RIG_WORK/7394_flat_cutouts/review; cd $R/live
until grep -q scdone selfcheck.log; do sleep 2; done
for s in front mesh clothes; do for b in opengl vulkan; do echo "== $s $b"; timeout 100 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w $R/sc/launch_user_window.ps1)" -Backend $b -Subject $s -SelfCheck < /dev/null 2>&1 | grep -E "watchdog|finished|rror"; done; done
export BFA_RIG_BASE=$RIG_WORK/7394_flat_cutouts
for b in opengl vulkan; do powershell.exe -NoProfile -ExecutionPolicy Bypass -File run_live.ps1 -Backend $b -Script live_h.py -Tag h_off | grep -E "watchdog|exit"; grep -hE "CHECK|RESULT|Trace|Error|SWAP" logs/win_h_off_$b.out.txt logs/win_h_off_$b.err.txt| cut -c1-300; done
export BFA_RIG_BASE=$RIG_WORK/7394_flat_cutouts/second_check/code_patched
for b in opengl vulkan; do bash lr.sh $b path face P_a_face; done
bash lr.sh opengl quad quadruped P_q_quad
echo sc2done
