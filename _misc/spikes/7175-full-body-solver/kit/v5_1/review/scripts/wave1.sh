#!/bin/bash
RV=$PUPPET_WORK/kit/v5_1/review; S=$RV/scripts/rv51.py; O=$RV/out/w1; cd $RV/scripts
for k in plain rigify; do
 ( ./run.sh ${k}_feel_a $k $S $O feel only=hand tag=feel_a ) &
 ( ./run.sh ${k}_feel_b $k $S $O feel only=elbow,foot,knee tag=feel_b ) &
 ( ./run.sh ${k}_feel_c $k $S $O feel only=hips,chest tag=feel_c ) &
 ( ./run.sh ${k}_feel_d $k $S $O feel only=head,shoulder,clavicle tag=feel_d ) &
 ( ./run.sh ${k}_valley $k $S $O valley tag=valley ) &
 ( ./run.sh ${k}_misc $k $S $O rebase,carry,change,touch tag=misc ) &
done
wait
echo W1A > $RV/logs/w1a_done.txt
for k in plain rigify; do
 ( ./run.sh ${k}_path $k $S $O path tag=path ) &
 ( ./run.sh ${k}_reach $k $S $O reach tag=reach ) &
 ( ./run.sh ${k}_stress $k $S $O stress tag=stress ) &
 ( ./run.sh ${k}_long $k $S $O long tag=long ) &
 ( ./run.sh ${k}_feel_old_a $k $S $O feel only=hand sol=old solvers=puppet,old tag=feel_old_a ) &
 ( ./run.sh ${k}_pics $k $S $O pics,s8n6 tag=pics ) &
done
wait
echo W1 DONE > $RV/logs/w1_done.txt
