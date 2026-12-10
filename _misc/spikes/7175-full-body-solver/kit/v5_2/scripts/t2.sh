#!/bin/bash
# usage: t2.sh tag kind test "label prefixes comma separated" [env...]  : solver-only run with a label filter (quoted)
TG=$1; KD=$2; TS=$3; OP=$4; shift 4
env PUPPET_TUNING=1 "$@" bash $PUPPET_WORK/kit/v5_2/scripts/run.sh $TG $KD $PUPPET_WORK/kit/v5_2/scripts/rv51.py $PUPPET_WORK/kit/v5_2/out/$TG $TS so=1 "only=$OP"
