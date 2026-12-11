#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V61w item 3: accuracy / scrub order / playback / bake on four scenes. Raw: tests/out/p61_acc_*, $LOGS/p61_acc_*.log
cd $S; T=$S/p61/t3a_acc.py
P61_SCENE=tentacle bash $S/run1.sh $CODE $LB p61_acc_tentacle $SCN/tentacle_wall.blend $T
P61_SCENE=steps bash $S/run1.sh $CODE $LB p61_acc_steps $SCN/biped_steps.blend $T
P61_SCENE=blind_plain bash $S/run1.sh $CODE $LB p61_acc_blind_plain $RIGS/plain_A.blend $T
P61_SCENE=blind_rigify bash $S/run1.sh $CODE $LB p61_acc_blind_rigify $RIGS/rigify__biped_light.blend $T
P61_SCENE=sparse_plain bash $S/run1.sh $CODE $LB p61_acc_sparse $RIGS/plain_A.blend $T
grep -h "RV SCENE\|RV LIVE_ERR\|RV RAW_ERR\|RV SCRUB\|RV PLAYBACK\|RV BAKE \|RV BAKED_ERR\|RV LIVE_VS\|Traceback" $LOGS/p61_acc_*.log | cut -c1-420
