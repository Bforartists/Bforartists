#!/bin/bash
# extra tests: overshoot, limbmid, settle, harm52, toggles on both rigs and versions; limbmid also with the attach spring off and with a stiffer spine/hips (tuning env)
RV=$PUPPET_WORK/kit/v5_2/review; O=$RV/out/w2
for k in plain rigify; do for v in v51 v52; do
  bash $RV/scripts/rr.sh w2_${k}_${v}_over $k $v $RV/scripts/rv52r.py $O overshoot tag=over &
  bash $RV/scripts/rr.sh w2_${k}_${v}_lm $k $v $RV/scripts/rv52r.py $O limbmid tag=lm &
  bash $RV/scripts/rr.sh w2_${k}_${v}_set $k $v $RV/scripts/rv52r.py $O settle tag=set &
  bash $RV/scripts/rr.sh w2_${k}_${v}_harm $k $v $RV/scripts/rv52r.py $O harm52 tag=harm &
  bash $RV/scripts/rr.sh w2_${k}_${v}_tog $k $v $RV/scripts/rv52r.py $O toggles tag=tog &
done
  PUPPET_TUNING=1 PUPPET_ATT_W=0 bash $RV/scripts/rr.sh w2_${k}_attw0_lm $k v52 $RV/scripts/rv52r.py $O limbmid tag=lm ver=v52attw0 &
  PUPPET_TUNING=1 PUPPET_M_LO=3,300,3000,3000 bash $RV/scripts/rr.sh w2_${k}_mlo_lm $k v52 $RV/scripts/rv52r.py $O limbmid tag=lm ver=v52mlo &
  wait
done
echo wave2_done
