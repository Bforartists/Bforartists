#!/bin/bash
# static drag groups for v3 (as-bone map), v41 (read map), v41a (v4.1 code on the as-bone map, to separate code from map)
# and v41n (v4.1 with every puppet limit opened, diagnosis only)
RV=$PUPPET_WORK/kit/v4_1_engines/arp/review
PAR=3
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 2; done; }
for g in ${GRPS:-clean loc body animator tiny flip}; do
  wf; bash $RV/scripts/run.sh v41 v41_$g t_drag.py $g &
  wf; bash $RV/scripts/run.sh v3 v3_$g t_drag.py $g &
  wf; PUPPET_MAP=$PUPPET_WORK/kit/v4_1_engines/arp/maps/arp__best_asbone.json bash $RV/scripts/run.sh v41 v41a_$g t_drag.py $g &
  wf; PUPPET_DIAG=nolimits bash $RV/scripts/run.sh v41 v41n_$g t_drag.py $g &
done
wait; echo static done
