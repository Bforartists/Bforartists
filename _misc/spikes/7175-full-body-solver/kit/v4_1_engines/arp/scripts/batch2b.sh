#!/bin/bash
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
export RTPY=$W/scripts/keyskit/rig_tests.py
PAR=4
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 3; done; }
for spec in "v41 best arp__best_read" "v41 tester arp__tester"; do
  set -- $spec; ver=$1; mp=$2; map=$3
  for t in touchkeys dragkeys repeat; do wf; rt $ver ${mp}_$t $map $t & done
done
wait; echo batch2b done
