#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V61w item 1: skin press -> drag through the window's own invoke/modal, four scenes (+ one with Auto key on). Raw: tests/out/p61_skin_*, $LOGS/p61_skin_*.log
cd $S; T=$S/p61/t1_skin.py
P61_KIND=plain bash $S/run1.sh $CODE $LB p61_skin_plain $RIGS/plain_A.blend $T
P61_KIND=plain P61_AK=1 bash $S/run1.sh $CODE $LB p61_skin_plain_ak $RIGS/plain_A.blend $T
P61_KIND=rigify bash $S/run1.sh $CODE $LB p61_skin_rigify $RIGS/rigify__biped_light.blend $T
P61_KIND=tentacle bash $S/run1.sh $CODE $LB p61_skin_tentacle $SCN/tentacle_wall.blend $T
P61_KIND=steps bash $S/run1.sh $CODE $LB p61_skin_steps $SCN/biped_steps.blend $T
grep -h "SKIN_RESULT" $LOGS/p61_skin_*.log
