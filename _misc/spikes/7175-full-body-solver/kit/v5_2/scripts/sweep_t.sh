#!/bin/bash
# usage: sweep_t.sh tag kind only [env...]  (solver-only reach sweep)
TG=$1; KD=$2; ONLY=$3; shift 3
env PUPPET_TUNING=1 "$@" bash $PUPPET_WORK/kit/v5_2/scripts/run.sh $TG $KD $PUPPET_WORK/kit/v5_2/scripts/rv51.py $PUPPET_WORK/kit/v5_2/out/$TG reach only="$ONLY" so=1
