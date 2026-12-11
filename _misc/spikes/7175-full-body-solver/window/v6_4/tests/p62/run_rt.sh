#!/bin/bash
# V62: the review's round-trip scripts (rt61 copy with the V62 measures): inside, outside, first, wholepose, multi, baked, stale, random (3 seeds) on the tentacle and the biped steps. Raw: tests/out/p62_rt_*, logs/p62_rt_*.log
cd $PUPPET_WORK/window/v6_4/tests; R=$PUPPET_WORK/window/v6_4/review
for k in tentacle steps; do B=../scenes/$( [ $k = steps ] && echo biped_steps || echo tentacle_wall).blend
  for s in inside outside first wholepose multi baked stale; do bash run60.sh p62_rt_${k}_$s $B p62/rt62.py $k $s; done
  for seed in 1 2 3; do bash run60.sh p62_rt_${k}_random$seed $B p62/rt62.py $k random $seed; done
done
grep -h "RT61" logs/p62_rt_*.log | cut -c1-600
