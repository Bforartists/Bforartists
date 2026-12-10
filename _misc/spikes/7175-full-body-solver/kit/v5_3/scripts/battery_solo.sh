#!/bin/bash
# solo timing battery: one process at a time (nothing else of mine running): tasks (16 x 2 routes) v5.2 and v5.3, both rigs; then settle (erratic cpu per event) v5.2 and v5.3
S=$PUPPET_WORK/kit/v5_3; cd $S/scripts; O=$S/out/solo; mkdir -p $O
for K in plain rigify; do for V in v52 v53; do bash rr.sh solo_${K}_$V $K $V $S/scripts/rv53r.py $O tasks tag=all; done; done
for K in plain rigify; do for V in v52 v53; do bash rr.sh solos_${K}_$V $K $V $S/scripts/rv53r.py $O settle tag=erratic; done; done
echo solo_done
