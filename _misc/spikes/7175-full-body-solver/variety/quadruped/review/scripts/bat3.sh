#!/bin/bash
# battery 3 (after battery 2): long sessions with a hand-made FK start pose, do-no-harm + toggles on the auto2 map, carry on auto2
RV=$PUPPET_WORK/variety/quadruped/review; Q=$PUPPET_WORK/variety/quadruped
cd $RV
D=$RV/rigs/dog_plain.blend; H=$Q/maps/dog_plain.json; A2=$RV/maps/dog_auto2.json
scripts/run.sh s_hand $D $RV/scripts/qvw_r.py plain $RV/out/session_hand session map=$H tag=session
scripts/run.sh s_auto2 $D $RV/scripts/qvw_r.py auto $RV/out/session_auto2 session map=$A2 tag=session
scripts/run.sh h_auto2 $D $RV/scripts/qvw_r.py auto $RV/out/misc_auto2 harm,toggle,revisit map=$A2 tag=misc
scripts/run.sh c_auto2 $D $RV/scripts/qvw_r.py auto $RV/out/carry_auto2 carry map=$A2 tag=carry carry=rigid
echo BAT3_DONE
