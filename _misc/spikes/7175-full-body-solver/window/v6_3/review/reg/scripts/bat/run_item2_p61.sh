#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
cd $S; T=$S/p61/t2_pie.py
P61_KIND=plain bash $S/run1.sh $CODE $LB p61_pie_plain $RIGS/plain_A.blend $T
P61_KIND=rigify bash $S/run1.sh $CODE $LB p61_pie_rigify $RIGS/rigify__biped_light.blend $T
P61_KIND=tentacle bash $S/run1.sh $CODE $LB p61_pie_tentacle $SCN/tentacle_wall.blend $T
grep -h "PIE_RESULT" $LOGS/p61_pie_*.log
