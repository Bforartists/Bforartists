#!/bin/bash
W=/d/bfa_spikes_work/7175-settings; cd $W
for wm in spike order fixed1 fixed2 fixed3 stable; do
  for r in rigify bm_jack bm_jill; do
    TMO=1500 scripts/bf.sh ord_${wm}_$r code/harness.py $r after_wide $wm $(cygpath -w $W/results/ord_${wm}_$r.json) D1,D3,D5 1
  done
done
echo order done
