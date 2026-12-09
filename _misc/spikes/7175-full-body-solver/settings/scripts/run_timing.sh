#!/bin/bash
# timing only: D1, no read-back, no mesh probe, 5 runs of 300 steps, one process at a time. min over runs of the per-run median is reported.
W=/d/bfa_spikes_work/7175-settings; cd $W
export NOPROBE=1 TOL_FRAME=1e-5
for r in rigify sky cartoon mixamo bm_meta bm_jack bm_jill doll_main mrb doll rain; do
  case $r in rain|mrb|doll|doll_lib) export BUILD=lite;; *) unset BUILD;; esac
  for cfg in "before spike" "after stable"; do
    set -- $cfg
    tag=T_$1
    TMO=2400 scripts/bf.sh ${tag}_$r code/harness.py $r $1 $2 $(cygpath -w $W/results/wb_${tag}_$r.json) D1 5
  done
done
echo timing done
