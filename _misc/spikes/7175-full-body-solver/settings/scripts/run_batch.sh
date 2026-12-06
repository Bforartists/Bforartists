#!/bin/bash
# usage: run_batch.sh <setting> <write mode> <tag> [drags] [repeats] [rigs...]
W=/d/bfa_spikes_work/7175-settings; cd $W
SET=$1; WM=$2; TAG=$3; DR=${4:-D1,D2,D3,D4,D5}; REP=${5:-1}; shift 5
RIGS=${@:-"rigify sky cartoon rain mrb mixamo bm_meta bm_jack bm_jill doll"}
for r in $RIGS; do export TOL_FRAME=${TOL_FRAME:-1e-5}
  case $r in rain|mrb|doll|doll_lib) export BUILD=lite;; *) unset BUILD;; esac
  TMO=2400 scripts/bf.sh ${TAG}_$r code/harness.py $r $SET $WM $(cygpath -w $W/results/wb_${TAG}_$r.json) $DR $REP
done
echo batch done
