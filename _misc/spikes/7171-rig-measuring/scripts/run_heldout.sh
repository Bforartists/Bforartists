#!/bin/bash
# runs the FROZEN measurer on the held-out rigs, one after another (each timed on its own)
W=/d/bfa_spikes_work/7171-measure
for k in cartoon bm_jack bm_jill mrb doll rain; do
  s=$(date +%s); TMO=3000 $W/scripts/run_one.sh heldF measure_frozen $k; e=$(date +%s); echo "$k wall $((e-s)) s" >> $W/logs/heldout_wall.txt
done
echo finished >> $W/logs/heldout_wall.txt
