#!/bin/bash
cd "$RIG_WORK/7288_adjust_mode/rvfix"
r() { n="$1"; shift; bash run_h.sh "$@" > "logs/h_$n.log" 2>&1 || echo "FAILED $n" >> logs/h_progress.txt; }
echo start > logs/h_progress.txt
for c in plain weights_nomod mod_nogroups locked shapekey linked subsurf mirror_subsurf override; do r h1_$c - h1_nondestructive.py $c; done
for c in weights_nomod mod_nogroups locked; do r h1_${c}_optin - h1_nondestructive.py $c optin; done
for m in pose intact sockets freeedit reopen; do r h2_$m - h2_rig.py $m; done
for m in guessref drops renamed leftout animated scaled twice steal; do r h3_$m - h3_robot.py $m; done
for s in light heavy female male; do for m in heat envelope_hold envelope_raw; do r h5_${s}_$m - h5_envelope.py $s $m; done; done
r h6 - h6_register.py
for s in light heavy female male; do r h4_$s - h4_rootfar.py $s; done
r h7_v4 - h7_sculpt.py v4
r h7_new - h7_sculpt.py new
r h8 - h8_snap.py
echo "DONE" >> logs/h_progress.txt
