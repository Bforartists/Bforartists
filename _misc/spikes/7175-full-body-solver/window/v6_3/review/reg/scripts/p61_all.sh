#!/bin/bash
# p61_all.sh <CODEDIR> <LABEL> : the p61 battery (run_item1, item2, rest, ca, nt, acc, misc, rm) on the code dir
export CODE=$1 LB=$2; . $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
D=$S/p61; cd $S
bash $BAT/run_item1.sh > $LOGS/run_item1.out 2>&1 &
bash $BAT/run_item2_p61.sh > $LOGS/run_item2.out 2>&1 &
bash $BAT/run_rest.sh > $LOGS/run_rest.out 2>&1 &
( for k in plain rigify tentacle; do R=$([ $k = plain ] && echo $RIGS/plain_A.blend || ([ $k = rigify ] && echo $RIGS/rigify__biped_light.blend || echo $SCN/tentacle_wall.blend)); P61_KIND=$k bash $S/run1.sh $CODE $LB p61_ca_$k $R $D/t4c_ctrlalt.py; done
  bash $S/run1.sh $CODE $LB p61_nt $SCN/biped_steps.blend $D/t4b_note.py
  for k in steps tentacle; do B=$([ $k = steps ] && echo biped_steps || echo tentacle_wall); P61_SCENE=$k bash $S/run1.sh $CODE $LB p61_rm_$k $SCN/$B.blend $D/t3g_remap.py; done ) > $LOGS/run_ca.out 2>&1 &
wait
bash $BAT/run_misc.sh > $LOGS/run_misc.out 2>&1 &
bash $BAT/run_acc.sh > $LOGS/run_acc.out 2>&1 &
wait
echo P61DONE
