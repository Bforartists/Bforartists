#!/bin/bash
# REVIEW wave 2: limits per map variant, erratic again with frame dumps
R=$PUPPET_WORK/variety/arp/review; S=$PUPPET_WORK/variety/arp/review/scripts/rvw_rev.py; FK=$PUPPET_WORK/variety/arp/review/rig/arp_light_fk_tester.blend
(bash $R/scripts/rr.sh lim_base $FK $S arp $R/results/limits limits tag=lim_base) &
for v in ankle80 spine2x neck2x clav2x wrist16 allwide spinesoft spinesoftwide; do (bash $R/scripts/rr.sh lim_$v $FK $S arp $R/results/limits limits tag=lim_$v map=$R/maps/arp_light_fk__$v.json) & done
(bash $R/scripts/rr.sh erratic2 $FK $S arp $R/results/erratic2 erratic tag=erratic2) &
wait; echo WAVE2 DONE
