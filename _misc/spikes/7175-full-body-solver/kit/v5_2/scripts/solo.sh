#!/bin/bash
# V52: step time runs, ONE process at a time (nothing else of mine running): the window API step() for v5.1 (full solve) and v5.2 (anytime), slow / erratic / flick / jump paths, one 600 mm move, the budget test
W=$PUPPET_WORK/kit/v5_2
for k in plain rigify; do
  for v in "s51 $PUPPET_WORK/kit/v5_1/code" "s52 $W/code"; do set -- $v
    PUPPET_CODE=$2 bash $W/scripts/run.sh solofeel_$1_$k $k $W/scripts/rv51.py $W/out/solo_$1_$k feel "only=hand | 2,hips | 2,elbow | 2,foot | 1,chest | 2,head | 2" api=step tag=feel > /dev/null 2>&1
    PUPPET_CODE=$2 bash $W/scripts/run.sh solostress_$1_$k $k $W/scripts/rv51.py $W/out/solo_$1_$k stress api=step tag=stress > /dev/null 2>&1
  done
  PUPPET_CODE=$W/code bash $W/scripts/run.sh solo_budget_$k $k $W/scripts/rv51.py $W/out/solo_budget_$k budget,still tag=budget > /dev/null 2>&1
done
echo solo_done
