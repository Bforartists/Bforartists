#!/bin/bash
# wave 3: near-straight-arm elbow pop mitigations through the kit's own tuning switches (env, PUPPET_TUNING=1): straight-arm stiffness (STRAIGHT_K) and soft reach (SOFT_REACH)
cd $PUPPET_WORK/kit/v5_3/review
S=$(pwd)/scripts/rvw.py; O=$(pwd)/out/elbow
H=T01,T02,T06,T07,T08,T13
for V in "sk10 PUPPET_STRAIGHT_K=10" "sk30 PUPPET_STRAIGHT_K=30" "sk100 PUPPET_STRAIGHT_K=100" "sr02 PUPPET_SOFT_REACH=0.02"; do
  set -- $V; T=$1; E=$2
  env PUPPET_TUNING=1 $E bash scripts/rr.sh e_${T}_p plain v53 $S $O tasks,cross only=$H,fwd,side,down tag=$T ver=v53$T exact=0 &
done
for K in plain rigify; do bash scripts/rr.sh f2_v53_$K $K v53 $S $PUPPET_WORK/kit/v5_3/review/out/fade fade tag=fade2 & done
bash scripts/rr.sh vx_p plain v53 $S $PUPPET_WORK/kit/v5_3/review/out/vx tasks only=T09,T12,T02 tag=vx &
bash scripts/rr.sh vx_r rigify v53 $S $PUPPET_WORK/kit/v5_3/review/out/vx tasks only=T12,T09 tag=vx &
bash scripts/rr.sh e_base_p plain v53 $S $O tasks,cross only=$H,fwd,side,down tag=base ver=v53base exact=0 &
wait
echo WAVE3_DONE
