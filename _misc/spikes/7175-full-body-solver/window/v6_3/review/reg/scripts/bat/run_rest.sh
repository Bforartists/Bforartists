#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V61w: rigify pole (4d), flip guard (4a), sidebar rows, ctrl/alt on dots (in item 1)
cd $S; D=$S/p61
bash $S/run1.sh $CODE $LB p61_rg $RIGS/rigify__biped_light.blend $D/t4d_rigify.py
P61_KIND=plain bash $S/run1.sh $CODE $LB p61_flip_plain $RIGS/plain_A.blend $D/t4a_flip.py
P61_KIND=rigify bash $S/run1.sh $CODE $LB p61_flip_rigify $RIGS/rigify__biped_light.blend $D/t4a_flip.py
bash $S/run1.sh $CODE $LB p61_pn $SCN/biped_steps.blend $D/t3f_panel.py
grep -h "RG_RESULT\|FLIP_RESULT\|PN_RESULT" $LOGS/p61_rg.log $LOGS/p61_flip_*.log $LOGS/p61_pn.log
