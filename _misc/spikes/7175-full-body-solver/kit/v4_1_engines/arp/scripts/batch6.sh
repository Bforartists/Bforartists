#!/bin/bash
# live_lengths on (v4.1 only), best map: own sections scale, drags, loc
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
export PUPPET_LIVE_LENGTHS=1 PUPPET_CODE=$V/v4_1/code
for sec in scale drags loc; do
 N=v41LL_best_pr_$sec; mkdir -p $W/results/$N
 BLENDER_USER_RESOURCES=$W/userres_$N TEMP=$W/tmp TMP=$W/tmp "$BFA" -b --factory-startup -t 1 "$RIG" --python-exit-code 1 --python $W/scripts/pr.py -- $sec $W/maps/arp__best_read.json $W/results/$N > $W/logs/$N.log 2>&1 &
done
wait; echo batch6 done
