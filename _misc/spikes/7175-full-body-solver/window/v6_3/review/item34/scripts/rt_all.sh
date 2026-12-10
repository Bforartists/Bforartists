#!/bin/bash
# rt_all.sh <prefix> [pre]: round trips puppet/normal/puppet, 3 at a time
V=$PUPPET_WORK/window/v6_3; W=$V/review/item34; T=$W/scripts; P=$1; SC=$V/scenes; cd $W
[ -n "$2" ] && export RT_PRE=1
for scn in "inside outside first" "multi wholepose random"; do
  for s in $scn; do $T/run.sh ${P}_rt_steps_$s $SC/biped_steps.blend $T/rt34.py steps $s 1 & done; wait
  for s in $scn; do $T/run.sh ${P}_rt_tent_$s $SC/tentacle_wall.blend $T/rt34.py tentacle $s 1 & done; wait
done
