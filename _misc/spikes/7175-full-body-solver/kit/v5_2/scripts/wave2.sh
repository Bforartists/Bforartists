#!/bin/bash
RV=$PUPPET_WORK/kit/v5_1/review; S=$RV/scripts/rv51.py; O=$RV/out/w2; cd $RV/scripts
NL=$RV/code_noloose; V5=$PUPPET_WORK/kit/v5/code; V51=$PUPPET_WORK/kit/v5_1/code
for k in plain rigify; do
 ( ./run.sh ${k}_feel_old_b $k $S $O feel only=elbow,foot,knee sol=old solvers=puppet,old tag=feel_old_b ) &
 ( ./run.sh ${k}_feel_old_cd $k $S $O feel only=hips,chest,head,shoulder,clavicle sol=old solvers=puppet,old tag=feel_old_cd ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_feel_nl_ab $k $S $O feel only=hand,elbow,foot,knee tag=feel_nl_ab ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_feel_nl_cd $k $S $O feel only=hips,chest,head,shoulder,clavicle tag=feel_nl_cd ) &
 ( PUPPET_CODE=$V5 ./run.sh ${k}_oldeq_v5 $k $S $O oldeq tag=oldeq_v5 ) &
 ( PUPPET_V51=0 ./run.sh ${k}_oldeq_v51off $k $S $O oldeq tag=oldeq_v51off ) &
 ( ./run.sh ${k}_oldeq_v51 $k $S $O oldeq tag=oldeq_v51 ) &
done
wait
for k in plain rigify; do
 ( ./run.sh ${k}_rvp_harm $k $PUPPET_WORK/kit/v5_1/scripts/rvp.py $O harm tag=harm ) &
 ( ./run.sh ${k}_rvp_keyed $k $PUPPET_WORK/kit/v5_1/scripts/rvp.py $O keyed tag=keyed ) &
( ./run.sh ${k}_long2 $k $S $O long tag=long ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_long_nl $k $S $O long tag=long_nl ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_valley_nl $k $S $O valley tag=valley_nl ) &
done
wait
echo W2 DONE > $RV/logs/w2_done.txt
