#!/bin/bash
# the 16 (+T17) tasks x 2 routes, window simulation, all three versions; per version both rigs at once, versions one after another
cd $PUPPET_WORK/kit/v5_3/review
S=$(pwd)/scripts/rvw.py; O=$(pwd)/out/tasks
for V in v53 v52 v51; do
  bash scripts/rr.sh t_${V}_p plain $V $S $O tasks t17=1 tag=all &
  bash scripts/rr.sh t_${V}_r rigify $V $S $O tasks t17=1 tag=all &
  wait
done
echo WAVE_DONE
