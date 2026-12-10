#!/bin/bash
RV=$PUPPET_WORK/kit/v5_1/review; S=$RV/scripts/rv51.py; O=$RV/out/w3; cd $RV/scripts
NL=$RV/code_noloose
for k in plain rigify; do
 ( ./run.sh ${k}_knee $k $S $O knee tag=knee ) &
 ( ./run.sh ${k}_reachpic $k $S $O reachpic tag=reachpic ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_reach_nl $k $S $O reach only=nothing tag=reach_nl ) &
 ( PUPPET_CODE=$NL ./run.sh ${k}_path_nl $k $S $O path tag=path_nl ) &
done
( ./run.sh rigify_revisit_ht rigify $S $O revisit "case=head top" path=erratic tag=revisit_headtop ) &
( PUPPET_CODE=$NL ./run.sh rigify_revisit_ht_nl rigify $S $O revisit "case=head top" path=erratic tag=revisit_headtop_nl ) &
( ./run.sh rigify_revisit_hipsL rigify $S $O revisit "case=hips | 1 pin L" path=erratic tag=revisit_hipsL ) &
wait
echo W3 DONE > $RV/logs/w3_done.txt
