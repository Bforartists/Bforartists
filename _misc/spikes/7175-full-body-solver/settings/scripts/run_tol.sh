#!/bin/bash
W=/d/bfa_spikes_work/7175-settings; cd $W
for tol in 1e-4 1e-5 1e-3; do
  for r in rigify bm_jack bm_jill; do
    TOL_FRAME=$tol TMO=1500 scripts/bf.sh tol_${tol}_$r code/harness.py $r after_wide stable $(cygpath -w $W/results/ordtol${tol}_$r.json) D1,D3,D5 1
  done
done
echo tol done
