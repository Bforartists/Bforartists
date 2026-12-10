#!/bin/bash
# wave 2: revisit / relmove / fade / cross / harm (v5.3 and v5.2), carry modes, twitch captures, window headless tests, elbow mitigation variants
cd $PUPPET_WORK/kit/v5_3/review
S=$(pwd)/scripts/rvw.py; O=$(pwd)/out
TH=$PUPPET_WORK/window/v5_3/code/tests_headless.py
bash scripts/rr.sh w_v53_p plain v53 $S $O/w2 revisit,relmove,cross,harm tag=w2 &
bash scripts/rr.sh w_v53_r rigify v53 $S $O/w2 revisit,relmove,cross,harm tag=w2 &
bash scripts/rr.sh f_v53_p plain v53 $S $O/fade fade tag=fade &
bash scripts/rr.sh f_v53_r rigify v53 $S $O/fade fade tag=fade &
bash scripts/rr.sh w_v52_p plain v52 $S $O/w2 revisit,relmove,harm tag=w2 &
bash scripts/rr.sh w_v52_r rigify v52 $S $O/w2 revisit,relmove,harm tag=w2 &
wait
for M in rigid hang room; do
  bash scripts/rr.sh c_${M}_p plain v53 $S $O/carry carry carry=$M tag=$M ver=v53_$M &
  bash scripts/rr.sh c_${M}_r rigify v53 $S $O/carry carry carry=$M tag=$M ver=v53_$M &
done
bash scripts/rr.sh f_v52_p plain v52 $S $O/fade fade fv=still tag=fade &
bash scripts/rr.sh f_v52_r rigify v52 $S $O/fade fade fv=still tag=fade &
wait
bash scripts/rr.sh tw_p plain v53 $S $O/twitch tasks only=T02,T09,T12,T13 captw=1 exact=0 tag=tw &
bash scripts/rr.sh tw_r rigify v53 $S $O/twitch tasks only=T02,T12,T13,T17 t17=1 captw=1 exact=0 tag=tw &
bash scripts/rr.sh th_p plain v53 $TH $O/window_headless &
bash scripts/rr.sh th_r rigify v53 $TH $O/window_headless &
wait
XM=$(pwd)/scripts/x_mem.py
bash scripts/rr.sh xm53_p plain v53 $XM $O/xmem &
bash scripts/rr.sh xm53_r rigify v53 $XM $O/xmem &
WIN_CODE=$PUPPET_WORK/window/v5_2/code bash scripts/rr.sh xm52_p plain v52 $XM $O/xmem &
WIN_CODE=$PUPPET_WORK/window/v5_2/code bash scripts/rr.sh xm52_r rigify v52 $XM $O/xmem &
wait
echo WAVE2_DONE
