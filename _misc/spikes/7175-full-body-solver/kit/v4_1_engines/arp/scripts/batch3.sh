#!/bin/bash
# own probe sections: v3 on the as-bone best map and the tester map; v41 on the read best map and the tester map
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
PAR=4
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 3; done; }
pr() { ver=$1; mp=$2; map=$3; sec=$4; N=${ver}_${mp}_pr_$sec; mkdir -p $W/results/$N
  if [ "$ver" = v3 ]; then export PUPPET_CODE=$V/v3/code; else export PUPPET_CODE=$V/v4_1/code; fi
  BLENDER_USER_RESOURCES=$W/userres_$N TEMP=$W/tmp TMP=$W/tmp "$BFA" -b --factory-startup -t 1 "$RIG" --python-exit-code 1 --python $W/scripts/pr.py -- $sec $W/maps/$map.json $W/results/$N > $W/logs/$N.log 2>&1; echo "exit $? $N"; }
for sec in loc yaw scale switch reach euler drags; do
 for spec in "v41 best arp__best_read" "v3 best arp__best_asbone" "v41 tester arp__tester" "v3 tester arp__tester"; do
  set -- $spec; wf; pr $1 $2 $3 $sec &
 done
done
wait; echo batch3 done
