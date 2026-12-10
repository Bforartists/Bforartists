#!/bin/bash
V=$PUPPET_WORK/variety/arp
B=$V/rig/arp_light_work.blend; S=$V/scripts/rvw_arp.py; R=$V/results
$V/scripts/rr.sh revisit $B $S arp $R/w2 revisit,relmove
$V/scripts/rr.sh cross $B $S arp $R/w2 cross
$V/scripts/rr.sh harm $B $S arp $R/w2 harm
for m in rigid hang room; do $V/scripts/rr.sh carry_$m $B $S arp $R/carry carry carry=$m tag=carry_$m; done
$V/scripts/rr.sh fade $B $S arp $R/fade fade fv=still,moving,release3,esc3
echo WAVE2 DONE
