#!/bin/bash
# key tests with the one-line patched copy of rig_tests.py (quaternion control chosen for this rig)
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
export RTPY=$W/scripts/keyskit/rig_tests.py
PAR=4
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 3; done; }
for spec in "v41 best arp__best_read" "v3 best arp__best_asbone" "v41 tester arp__tester" "v3 tester arp__tester"; do
  set -- $spec; ver=$1; mp=$2; map=$3
  for t in touchkeys dragkeys repeat; do wf; rt $ver ${mp}_$t $map $t & done
done
wait; echo batch2 done
