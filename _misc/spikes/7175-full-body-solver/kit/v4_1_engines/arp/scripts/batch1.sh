#!/bin/bash
# kit's own rig-level tests: both versions, both maps. 4 at a time.
source $PUPPET_WORK/kit/v4_1_engines/arp/scripts/env.sh
PAR=4
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 3; done; }
for spec in "v41 best arp__best_read" "v3 best arp__best_asbone" "v41 tester arp__tester" "v3 tester arp__tester"; do
  set -- $spec; ver=$1; mp=$2; map=$3
  for t in touchkeys dragkeys repeat; do wf; rt $ver ${mp}_$t $map $t & done
done
for spec in "v41 tester arp__tester" "v3 tester arp__tester"; do
  set -- $spec; ver=$1; mp=$2; map=$3
  for t in touch pinned; do wf; rt $ver ${mp}_$t $map $t & done
done
wait; echo batch1 done
