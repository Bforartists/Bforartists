#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V62: the review's round-trip scripts (rt61 copy with the V62 measures): inside, outside, first, wholepose, multi, baked, stale, random (3 seeds) on the tentacle and the biped steps. Raw: tests/out/p62_rt_*, $LOGS/p62_rt_*.log
cd $S; R=$PUPPET_WORK/window/v6_3/review
for k in tentacle steps; do B=$SCN/$( [ $k = steps ] && echo biped_steps || echo tentacle_wall).blend
  for s in inside outside first wholepose multi baked stale; do bash $S/run1.sh $CODE $LB p62_rt_${k}_$s $B p62/rt62.py $k $s; done
  for seed in 1 2 3; do bash $S/run1.sh $CODE $LB p62_rt_${k}_random$seed $B p62/rt62.py $k random $seed; done
done
grep -h "RT61" $LOGS/p62_rt_*.log | cut -c1-600
